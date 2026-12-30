"""KN0ME-FTX-1: the clickable radio.

    python emulator/webui.py            # stock firmware
    python emulator/webui.py --sq9pd    # SQ9PD MAIN V40 + DISPLAY V35
    python emulator/webui.py --kn0me  # build/ from tools/kn0me_build.py: the stable version
then open http://localhost:8073

The Firmware menu in the window switches between them.  Each has its own saved
radio, and the app always starts with the stable one.

The Radio menu puts the radio on the SPA-1 amplifier (Optima, the default) or
takes it off (field unit).  MAIN notices by itself, as on the hardware.

The On the air buttons put a station on the frequency in focus: SSB, CW, AM, FM,
FT8, C4FM, DMR, NXDN, P25 (stations.py).  It stays there; pressed again it goes.

The radio is remembered between runs (session.py): quitting saves it and the next
start resumes it.  Reset Radio in the window forgets it and boots clean.

Both real firmwares run (DISPLAY on Unicorn, MAIN on the RX core in its own
process).  Inputs go in where the hardware puts them:
  main dial   -> MTU2 ch1 quadrature counter        (mouse wheel over the screen)
  knobs 1-4   -> IRQ0/2/4/6 + phase pins           (wheel over a knob, or < >)
  keys        -> 4x4 matrix + 4 direct key pins     (click; hold = long press)
  touch       -> XPT7603 on RIIC2 + PENIRQ (P1.3/IRQ3) (click/hold on the screen)
"""
import faulthandler, io, json, os, signal, sys, threading, time, queue
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / 'emulator'))
sys.path.insert(0, str(_ROOT / 'emulator/rxmain'))
from radio import Radio                                   # noqa: E402
from ftx1vm.devices.frontpanel import FrontPanel          # noqa: E402

PORT = 8073
SLICE_MS = 2.0
FRAME_EVERY_MS = 66.0

from controls import KEYS, booted                      # noqa: E402  (key map lives there)
import session                                         # noqa: E402
from stations import KINDS                             # noqa: E402


BUILD = _ROOT / 'build'
# what the window's Firmware menu offers: flag, name shown, files it needs
FIRMWARE = {
    'kn0me': ('--kn0me', 'KN0ME (stable)', (BUILD / 'display_kn0me.bin', BUILD / 'main_kn0me.bin')),
    'sq9pd': ('--sq9pd', 'SQ9PD Mod V5', ()),
    'stock': ('--stock', 'Yaesu stock', ()),
}


def available():
    return [fw for fw, (_, _, files) in FIRMWARE.items() if all(f.exists() for f in files)]


MIRROR = 0x60935BB4                    # DISPLAY's copy of MAIN's last state frame


class Rig:
    def __init__(self, fw='stock'):
        # starts from the cached boot snapshot (emulator/snaps/), ~10 s in
        if FIRMWARE[fw][2]:
            from controls import register
            register(fw, *map(str, FIRMWARE[fw][2]))
        self.fw, self.key = fw, session._key(fw)
        self.owner = session.claim()                      # False: another emulator has the state
        self.r, settings = session.resume(fw, self.key) if self.owner and '--fresh' not in sys.argv else (None, None)
        resumed = self.r is not None
        if not resumed:
            self.r = booted(fw, fresh='--fresh' in sys.argv, first=True)
            if settings:
                session.apply(self.r, fw, settings)
        print('[state]', 'resumed the saved radio' if resumed else
              'booted, saved settings put back' if settings else 'booted clean', flush=True)
        self.stop, self.stopped = threading.Event(), threading.Event()
        self.sig = '--no-signals' not in sys.argv
        self.r.signals(self.sig)                          # meter stand-in (rxmain/signals.py)
        self.r.scope(self.sig)                            # made-up spectrum (scope_feed.py)
        self.tx = False
        saved = self.r.optima_on if resumed else (settings or {}).get('optima')
        self.optima = True if saved is None else saved
        if self.r.optima_on != self.optima:
            self.r.optima(self.optima)
        self.r.disp.bus.by_name['port'].rtc.set_wall_clock()  # radio clock = this computer's
        self.fp = FrontPanel(self.r.disp)
        self.q = queue.Queue()
        self.png = b''
        self.lock = threading.Lock()
        self.emu_ms = 0.0
        self.speed = 0.0
        self.turbo = '--turbo' in sys.argv        # off: never faster than the real radio
        self.held = {}
        self.cat = None
        if '--no-cat' not in sys.argv:                     # CAT on TCP 4533 + a serial device
            from catbridge import CatBridge
            self.cat = CatBridge(lambda d: self.q.put({'t': 'cat', 'data': d}))

    def loop(self):
        t_wall0 = time.time(); last_frame = -1e9; spd_t, spd_ms = time.time(), 0.0
        while not self.stop.is_set():
            while not self.q.empty():
                self.apply(self.q.get())
            self.r.run(SLICE_MS)
            self.emu_ms += SLICE_MS
            if self.cat is not None:
                self.cat.deliver(self.r.cat_read())
            ahead = self.emu_ms / 1000 - (time.time() - t_wall0)
            if self.turbo:                             # as fast as the host can; resync, so
                t_wall0 = time.time() - self.emu_ms / 1000   # leaving turbo does not sleep
            elif ahead > 0.005:
                time.sleep(ahead)                      # never faster than the real radio
            elif ahead < -0.25:
                t_wall0 = time.time() - self.emu_ms / 1000   # fell behind: don't sprint to catch up
            if self.emu_ms - last_frame >= FRAME_EVERY_MS:
                last_frame = self.emu_ms
                self.follow_tx()
                buf = io.BytesIO()
                self.r.disp.composite().save(buf, 'PNG', compress_level=1)
                with self.lock:
                    self.png = buf.getvalue()
            now = time.time()
            if now - spd_t >= 1.0:
                self.speed = (self.emu_ms - spd_ms) / 1000 / (now - spd_t)
                spd_t, spd_ms = now, self.emu_ms
                session.trim(self.r)
        self.stopped.set()

    def save(self):
        """Stop the radio and remember it."""
        self.stop.set()
        if not self.owner or not self.stopped.wait(5):
            print('[state] not saved', flush=True)
            return
        try:
            session.save(self.r, self.fw, self.key)
            print('[state] saved', flush=True)
        except Exception as e:
            print(f'[state] not saved: {e!r}', flush=True)

    def follow_tx(self):
        """No PA here: when the radio shows a VFO transmitting (MOX), switch
        the meter stand-in to transmit readings, and back."""
        if not self.sig:
            return
        m = bytes(self.r.disp.core.uc.mem_read(MIRROR + 1 + 0xA6, 0x4D))
        tx = (m[0] & 7) == 2 or (m[0x4C] & 7) == 2        # digit colour code 2 = red
        if tx != self.tx:
            self.tx = tx
            self.r.signals(True, tx)

    def station(self):
        """The station on the air and what it needs to be heard, for the window."""
        s = getattr(self.r, '_stations', None)
        return (s.kind, s.words()) if s is not None else (None, '')

    def apply(self, ev):
        k = ev.get('t')
        if k == 'ptt':                        # the radio's own CAT TX command, through MAIN
            self.r.cat_write(b'TX1;' if ev.get('on') else b'TX0;')
            return
        if k == 'rig':                        # field unit, or on the SPA-1
            self.optima = ev.get('to') == 'optima'
            self.r.optima(self.optima)
            return
        if k == 'station':                    # a station on the frequency in focus, or none
            self.r.station(ev.get('kind') if ev.get('kind') in KINDS else None)
            return
        if k == 'cat':
            self.r.cat_write(ev['data'])
            return
        if k == 'turbo':                      # GUI speed: real time (default) or as fast as it goes
            self.turbo = bool(ev.get('on'))
            return
        if k == 'dial':
            self.fp.turn_dial(int(ev['n']))
        elif k == 'knob':
            for _ in range(abs(int(ev['n']))):
                self.fp.step(int(ev['id']), 1 if ev['n'] > 0 else -1)
                self.r.run(3)                          # let each edge's interrupt run
        elif k == 'key':
            key = tuple(KEYS[int(ev['i'])][0])
            (self.fp.press if ev['down'] else self.fp.release)(key)
        elif k == 'touch':
            if ev.get('down'):
                self.fp.touch(max(0, min(799, int(ev['x']))), max(0, min(479, int(ev['y']))))
            else:
                self.fp.untouch()


PAGE = r'''<!doctype html><html><head><meta charset="utf-8"><title>KN0ME-FTX-1</title>
<style>
body{background:#111;color:#ccc;font:14px -apple-system,Helvetica,sans-serif;margin:16px}
#scr{width:800px;height:480px;image-rendering:pixelated;border:6px solid #222;border-radius:8px;cursor:crosshair;display:block;touch-action:none}
.row{display:flex;gap:6px;flex-wrap:wrap;margin:10px 0;max-width:812px}
button{background:#2a2a2a;color:#eee;border:1px solid #444;border-radius:6px;padding:8px 10px;min-width:72px;font-size:13px}
button:active{background:#4a6}
#scr.panel{filter:url(#panel);border-color:#040404}
#ptt{min-width:160px;font-weight:600;letter-spacing:1px}
#ptt.on,#lock.on{background:#c22;border-color:#f44;color:#fff}
#air button.on{background:#2a6b3f;border-color:#4a6;color:#fff}
#air>span{align-self:center;color:#888;font-size:13px}
#airs{color:#9c9;font-size:13px;min-height:17px}
.knob{display:flex;align-items:center;gap:4px;background:#1b1b1b;border:1px solid #333;border-radius:8px;padding:4px 8px;cursor:ns-resize}
#st{color:#888;font-size:12px}
select{background:#2a2a2a;color:#eee;border:1px solid #444;border-radius:6px;padding:8px 10px;font-size:13px}
</style></head><body>
<!-- the radio's own LCD lifts the middle tones: read off photos of five light styles, 40 shows as 80, 80 as 127, 115 as 166, 160 as 205,
     205 as 235; a phone's own tone curve is in there too, so it is near, not exact.  The picture the emulator makes is not touched. -->
<svg width="0" height="0" style="position:absolute"><filter id="panel" color-interpolation-filters="sRGB"><feComponentTransfer>
<feFuncR type="table" tableValues="0.078 0.126 0.182 0.298 0.364 0.423 0.482 0.538 0.594 0.650 0.693 0.737 0.780 0.819 0.852 0.886 0.919 0.940 0.960 0.980 1.000"/>
<feFuncG type="table" tableValues="0.078 0.126 0.182 0.298 0.364 0.423 0.482 0.538 0.594 0.650 0.693 0.737 0.780 0.819 0.852 0.886 0.919 0.940 0.960 0.980 1.000"/>
<feFuncB type="table" tableValues="0.078 0.126 0.182 0.298 0.364 0.423 0.482 0.538 0.594 0.650 0.693 0.737 0.780 0.819 0.852 0.886 0.919 0.940 0.960 0.980 1.000"/>
</feComponentTransfer></filter></svg>
<img id="scr" title="click = touch · mouse wheel = main dial" draggable="false">
<div class="row" id="keys"></div>
<div class="row" id="knobs"></div>
<div class="row"><button id="ptt" title="hold to transmit (or hold the space bar)">PTT</button>
<button id="lock" title="click to latch transmit on, click again to stop">TX LOCK</button></div>
<div class="row" id="air" title="puts a station on the frequency you are on; press it again to take it off"><span>On the air</span></div>
<div id="airs"></div>
<div class="row"><select id="fw" title="saves this radio and starts the other one"></select>
<select id="rig" title="Optima: on the SPA-1 amplifier, 100 W. Field: the radio alone, 6 W (10 W on external power)">
<option value="optima">Radio: Optima (SPA-1)</option><option value="field">Radio: Field</option></select>
<select id="turbo" title="Real time: taps, long presses and meters behave as on the radio. Turbo: as fast as this Mac can run it">
<option value="0">Speed: Real time</option><option value="1">Speed: Turbo</option></select>
<select id="lcd" title="Radio's LCD: the colors about as the radio's own screen shows them, washed out as it is. Exact: as the firmware sends them">
<option value="0">Screen: Exact colors</option><option value="1">Screen: Radio's LCD</option></select></div>
<div id="st"></div>
<div class="row" id="appbar" style="display:none"><button id="quit">Quit KN0ME-FTX-1</button>
<button id="reset" title="forget the saved state and boot the radio clean">Reset Radio</button></div>
<script>
const keys = __KEYS__;
const FW = __FW__, fwNow = __FWNOW__, fwSel = document.getElementById('fw');
FW.forEach(([v, n]) => fwSel.add(new Option('Firmware: ' + n, v, v == fwNow, v == fwNow)));
fwSel.onchange = async () => { const to = fwSel.value; fwSel.disabled = true;
  document.getElementById('st').textContent = 'Switching firmware…';
  try { await fetch('/firmware', {method:'POST', body: to}); } catch(e) {}
  const wait = async () => { try { const s = await (await fetch('/status')).json(); if (s.id == to) return location.reload(); } catch(e) {}
    setTimeout(wait, 300); }; wait(); };
const post = o => fetch('/input', {method:'POST', body: JSON.stringify(o)});
const rig = document.getElementById('rig'); let rigAt = 0;
rig.onchange = () => { rigAt = Date.now(); post({t:'rig', to: rig.value}); rig.blur(); };
const turbo = document.getElementById('turbo'); let turboAt = 0;
turbo.onchange = () => { turboAt = Date.now(); post({t:'turbo', on: turbo.value == '1'}); turbo.blur(); };
const lcd = document.getElementById('lcd'), lcdSet = () => document.getElementById('scr').classList.toggle('panel', lcd.value == '1');
try { lcd.value = localStorage.getItem('lcd') == '1' ? '1' : '0'; } catch(e) {}
lcdSet(); lcd.onchange = () => { lcdSet(); try { localStorage.setItem('lcd', lcd.value); } catch(e) {} lcd.blur(); };
const KINDS = __KINDS__, air = document.getElementById('air'); let airNow = null, airAt = 0;
const airSet = k => { airNow = k; for (const b of air.querySelectorAll('button')) { const on = b.dataset.kind == k;
  b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); } };
KINDS.forEach(([k, n]) => { const b = document.createElement('button'); b.textContent = n; b.dataset.kind = k;
  b.onclick = () => { airAt = Date.now(); airSet(airNow == k ? null : k); post({t:'station', kind: airNow}); b.blur(); }; air.appendChild(b); });
const kd = document.getElementById('keys');
keys.forEach((k, i) => { const b = document.createElement('button'); b.textContent = k;
  b.onpointerdown = e => { b.setPointerCapture(e.pointerId); post({t:'key', i, down:true}); };
  b.onpointerup = () => post({t:'key', i, down:false}); kd.appendChild(b); });
const kn = document.getElementById('knobs');
for (let id = 1; id <= 4; id++) { const d = document.createElement('div'); d.className = 'knob';
  d.innerHTML = `<button>&lsaquo;</button><span>${id == 1 ? 'Knob 1 (SUB)' : 'Knob ' + id}</span><button>&rsaquo;</button>`;
  const [l, , r] = d.children; l.onclick = () => post({t:'knob', id, n:-1}); r.onclick = () => post({t:'knob', id, n:1});
  d.onwheel = e => { e.preventDefault(); post({t:'knob', id, n: e.deltaY < 0 ? 1 : -1}); }; kn.appendChild(d); }
const dial = document.createElement('div'); dial.className = 'knob';
dial.innerHTML = '<button>&laquo;</button><span>Main dial</span><button>&raquo;</button>';
dial.children[0].onclick = () => post({t:'dial', n:-4}); dial.children[2].onclick = () => post({t:'dial', n:4});
kn.appendChild(dial);
const scr = document.getElementById('scr');
scr.onwheel = e => { e.preventDefault(); post({t:'dial', n: Math.max(-40, Math.min(40, Math.round(-e.deltaY / 10))) || (e.deltaY < 0 ? 1 : -1)}); };
const at = e => ({x: Math.round(e.offsetX * 800 / scr.clientWidth), y: Math.round(e.offsetY * 480 / scr.clientHeight)});
let pen = false;
scr.onpointerdown = e => { e.preventDefault(); scr.setPointerCapture(e.pointerId); pen = true; post({t:'touch', down:true, ...at(e)}); };
scr.onpointermove = e => { if (pen && e.buttons) post({t:'touch', down:true, ...at(e)}); };
scr.onpointerup = scr.onpointercancel = () => { if (pen) { pen = false; post({t:'touch', down:false}); } };
async function frame(){ try { const r = await fetch('/frame?' + Date.now()); const b = await r.blob();
  const u = URL.createObjectURL(b); scr.onload = () => URL.revokeObjectURL(u); scr.src = u; } catch(e) {}
  setTimeout(frame, 70); }
async function stat(){ try { const s = await (await fetch('/status')).json();
  if (s.app) document.getElementById('appbar').style.display = 'flex';
  rig.disabled = s.booting; if (s.rig && Date.now() - rigAt > 2000) rig.value = s.rig;
  if (Date.now() - airAt > 2000) airSet(s.station); document.getElementById('airs').textContent = s.words || '';
  if (Date.now() - turboAt > 2000) turbo.value = s.turbo ? '1' : '0';
  document.getElementById('st').textContent = s.booting
    ? 'Booting the radio… (a few seconds; after an emulator update the first boot takes ~10 s)'
    : `radio time ${(s.ms/1000).toFixed(1)} s · speed ${(s.speed*100).toFixed(0)}% of real time · ${s.fw}`; } catch(e) {
  document.getElementById('st').textContent = 'Emulator stopped. You can close this window.'; }
  setTimeout(stat, 1000); }
document.getElementById('quit').onclick = async () => { try { await fetch('/quit', {method:'POST'}); } catch(e) {}
  document.body.innerHTML = '<p style="margin:40px">KN0ME-FTX-1 has quit. You can close this window.</p>'; window.close(); };
document.getElementById('reset').onclick = () => { if (confirm('Forget the saved radio state and boot clean?')) fetch('/reset', {method:'POST'}).catch(() => {}); };
// PTT: hold the button or the space bar; TX LOCK latches.  Sends CAT TX1;/TX0;
const ptt = document.getElementById('ptt'), lock = document.getElementById('lock');
let held = false, latched = false;
const txSet = () => { const on = held || latched; ptt.classList.toggle('on', on); lock.classList.toggle('on', latched);
  post({t:'ptt', on}); };
ptt.onpointerdown = e => { ptt.setPointerCapture(e.pointerId); held = true; txSet(); };
ptt.onpointerup = ptt.onpointercancel = () => { if (held) { held = false; txSet(); } };
lock.onclick = () => { latched = !latched; txSet(); };
document.addEventListener('keydown', e => { if (e.code == 'Space' && !e.repeat && e.target == document.body) { e.preventDefault(); held = true; txSet(); } });
document.addEventListener('keyup', e => { if (e.code == 'Space' && held) { e.preventDefault(); held = false; txSet(); } });
window.addEventListener('blur', () => { if (held) { held = false; txSet(); } });
frame(); stat();
// App mode: tell the emulator when this window goes away (a reload comes straight back).
window.addEventListener('pagehide', () => navigator.sendBeacon('/bye'));
</script></body></html>'''


def serve(rig, fw, fwname):
    page = PAGE.replace('__KEYS__', json.dumps([k[2] for k in KEYS])) \
               .replace('__KINDS__', json.dumps([(k, v[0]) for k, v in KINDS.items()])) \
               .replace('__FWNOW__', json.dumps(fw)) \
               .replace('__FW__', json.dumps([(f, FIRMWARE[f][1]) for f in available()])).encode()

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, ctype, body):
            self.send_response(code); self.send_header('Content-Type', ctype)
            self.send_header('Cache-Control', 'no-store'); self.send_header('Content-Length', str(len(body)))
            self.end_headers(); self.wfile.write(body)

        def do_GET(self):
            if self.path == '/':
                self._send(200, 'text/html; charset=utf-8', page)
            elif self.path.startswith('/frame'):
                SEEN[0] = time.time()
                if rig.r is None:
                    self._send(503, 'text/plain', b'booting')
                    return
                with rig.lock:
                    png = rig.png
                self._send(200, 'image/png', png)
            elif self.path == '/status':
                SEEN[0] = time.time()
                kind, words = (None, '') if rig.r is None else rig.station()
                st = dict(station=kind, words=words, ms=rig.emu_ms, speed=rig.speed, fw=fwname, id=fw, app=APP_MODE, booting=rig.r is None,
                          rig=None if rig.r is None else 'optima' if rig.optima else 'field',
                          turbo=bool(getattr(rig, 'turbo', False)))
                self._send(200, 'application/json', json.dumps(st).encode())
            else:
                self._send(404, 'text/plain', b'not found')

        def do_POST(self):
            if self.path == '/quit' and APP_MODE:
                self._send(200, 'application/json', b'{}')
                leave(rig, 'quit from the window')
            if self.path == '/reset' and rig.r is not None:
                self._send(200, 'application/json', b'{}')
                leave(rig, 'reset from the window', reset=True)
            if self.path == '/firmware':
                to = self.rfile.read(min(int(self.headers.get('Content-Length', 0)), 40)).decode('ascii', 'replace')
                ok = to in available() and to != fw and rig.r is not None
                self._send(200 if ok else 409, 'application/json', b'{}')
                if ok:
                    leave(rig, f'switching to {to}', switch=to)
                return
            if self.path == '/bye':
                BYE[0] = time.time()
                self._send(200, 'application/json', b'{}')
                return
            if self.path == '/input':
                n = int(self.headers.get('Content-Length', 0))
                rig.q.put(json.loads(self.rfile.read(n) or b'{}'))
                self._send(200, 'application/json', b'{}')
            else:
                self._send(404, 'text/plain', b'not found')

    srv = ThreadingHTTPServer(('127.0.0.1', PORT), H)
    print(f'KN0ME-FTX-1 radio: open http://localhost:{PORT}   (Ctrl-C to quit)', flush=True)
    return srv


APP_MODE = '--app' in sys.argv      # launched by KN0ME-FTX-1.app: quit button, stop when the window goes
SEEN = [None]                       # last time a window asked for anything
BYE = [None]                        # last time a window said it was closing


_leaving = threading.Lock()
SAVE_LIMIT_S = 15                   # a save takes about a second


def leave(rig, why, reset=False, switch=None):
    """Save the radio and exit; with reset=True forget it and start over; with
    switch=<firmware> save it and start that one instead."""
    if not _leaving.acquire(blocking=False):
        time.sleep(3600)                  # another thread is already on it and will exit
    print(why, flush=True)
    if rig.srv is not None:
        rig.srv.shutdown()
        rig.srv.server_close()            # a new window must start a new emulator, not find this one
    if reset:
        rig.stop.set()
        rig.stopped.wait(5)
        if rig.owner:
            session.forget(rig.fw)
        os.execv(sys.executable, [sys.executable] + sys.argv)      # same process: the launcher keeps waiting on it

    def go():
        if switch:
            flags = {f for f, _, _ in FIRMWARE.values()} | {'--fresh'}
            os.execv(sys.executable, [sys.executable] + [a for a in sys.argv if a not in flags] + [FIRMWARE[switch][0]])
        # Leave without the interpreter's normal teardown: freeing the engine
        # can segfault.  The MAIN subprocess sees its socket close and exits.
        os._exit(0)

    def stuck():
        # once a save never ended: the process lived on without a
        # window, holding the CAT port and the saved state
        print(f'[state] not saved: still saving after {SAVE_LIMIT_S} s, giving up.  It was here:', flush=True)
        faulthandler.dump_traceback()
        go()

    if rig.r is not None:
        limit = threading.Timer(SAVE_LIMIT_S, stuck)
        limit.daemon = True
        limit.start()
        rig.save()
        limit.cancel()
    go()


def watchdog(rig):
    """App mode: stop once the window is gone.

    The page says goodbye when it closes; if nothing polls within 5 s after
    that (a reload polls again at once), we stop.  As a fallback, stop after
    10 minutes without any poll.  (Browsers slow down timers in hidden or
    minimised windows, so silence alone is not proof the window was closed:
    a 15 s silence rule killed the emulator in a backgrounded window.)"""
    start = time.time()
    while True:
        time.sleep(1)
        now, last, bye = time.time(), SEEN[0], BYE[0]
        if bye is not None and now - bye > 5 and (last is None or last < bye):
            leave(rig, 'window closed: stopping')
        if (last is None and now - start > 300) or (last is not None and now - last > 600):
            leave(rig, 'no window for 10 minutes: stopping')


if __name__ == '__main__':
    fw = next((f for f, (flag, _, _) in FIRMWARE.items() if flag in sys.argv), 'stock')
    if fw not in available():
        sys.exit(f'{FIRMWARE[fw][1]} is not built: run tools/kn0me_build.py')
    fwname = FIRMWARE[fw][1]
    rig = Rig.__new__(Rig)                 # the page can load while the radio boots
    rig.r, rig.emu_ms, rig.speed, rig.png, rig.lock, rig.srv = None, 0.0, 0.0, b'', threading.Lock(), None
    signal.signal(signal.SIGTERM, signal.default_int_handler)      # logout, kill: same as Ctrl-C
    srv = rig.srv = serve(rig, fw, fwname)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    if APP_MODE:
        threading.Thread(target=watchdog, args=(rig,), daemon=True).start()
    try:
        ready = Rig(fw)
        rig.__dict__.update(ready.__dict__)
        threading.Thread(target=rig.loop, daemon=True).start()
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass
    leave(rig, 'bye')
