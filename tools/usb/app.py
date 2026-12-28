#!/usr/bin/env python3
"""The FTX-1 USB window: memories, settings, live control and sound.  A page on this Mac only, and the USB work behind it (radio_usb.py).

    .venv/bin/python tools/usb/app.py [--port N]        # prints its address; FTX-1 USB.app opens it"""
import argparse, http.server, json, re, secrets, subprocess, sys, threading, time, urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cat                                                        # noqa: E402
import filters                                                    # noqa: E402
import radio_usb as usb                                           # noqa: E402
import settings                                                   # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SAVES = ROOT / 'backups'


class App:
    """One radio, one working copy of its memory, one job at a time."""
    connect = staticmethod(usb.connect)                           # the test puts the emulated radio here
    HOLD = 1.2                                                    # seconds without a word from the page before a transmission is ended

    def __init__(self, saves=SAVES):
        self.saves, self.lock, self.seen = Path(saves), threading.RLock(), time.monotonic()
        self.job = self.step = self.error = self.plan = self.result = None
        self.done = self.all = 0
        self.ready = None                                         # (id, now, then, port) waiting for "Write"
        self.work = self.base = None                              # the working copy; what it was when it came from the radio
        self.name = self.main = None
        self.past, self.rev = [], 0
        self.live, self.live_port, self.transmit, self.keyed = None, None, False, 0
        self.filters = None                                       # the filters' calibration, once read: shown, never kept in a file

    def state(self):
        files = sorted((p.name for p in self.saves.glob('*') if p.suffix in ('.ftx1', '.csv')), reverse=True) \
            if self.saves.is_dir() else []
        doc = None if self.work is None else {'name': self.name, 'radio': self.base is not None, 'undo': len(self.past),
                                              'damage': self.damage, 'edited': bool(self.past)}
        return {'ports': usb.ports(), 'job': self.job, 'step': self.step, 'done': self.done, 'all': self.all, 'rev': self.rev, 'doc': doc,
                'error': self.error, 'plan': self.plan, 'result': self.result, 'files': files[:60], 'folder': str(self.saves),
                'live': self.live_port, 'transmit': self.transmit, 'filters': self.filters}

    # ---- the working copy
    def take(self, img, name, main, base):
        self.work, self.name, self.main, self.base, self.past = bytes(img), name, main, base, []
        self.damage = len(usb.stamps(self.work)[0])
        self.rev += 1

    def document(self):
        with self.lock:
            img = self.work
            if img is None:
                return {'rev': self.rev, 'channels': [], 'settings': []}
            return {'rev': self.rev, 'channels': [c | {'n': usb.number(c['Location'])} for c in usb.channels(img)],
                    'settings': [settings.get(img, i) for i in settings.ITEMS]}

    def edit(self, d):
        """One change by hand.  Returns what to say about it; ValueError or Trouble when it can't be done."""
        with self.lock:
            if self.job:
                raise ValueError('wait until the radio is done')
            if self.work is None:
                raise ValueError('read the radio or open a backup first')
            op, notes = d.get('op'), []
            if op == 'undo':
                if self.past:
                    self.work = self.past.pop()
                    self.damage = len(usb.stamps(self.work)[0])
                    self.rev += 1
                return []
            out = bytearray(self.work)
            if op == 'channel':
                n = usb.number(str(d['n']))
                if not n:
                    raise ValueError('channels are 1 to 999 and P-01L to P-50U')
                if d.get('new') and usb.bit(out, usb.EXISTS, n):
                    raise ValueError(f'channel {usb.label(n)} is taken')
                usb.put(out, n, {str(k): str(v) for k, v in d['line'].items()})
            elif op == 'remove':
                for n in d['channels']:
                    usb.put(out, int(n), {'Frequency': ''})
            elif op == 'arrange':
                usb.arrange(out, [(int(a), int(b)) for a, b in d['pairs'] if 1 <= int(b) <= usb.COUNT])
            elif op == 'setting':
                i = settings.ITEMS[int(d['id'])]
                settings.put(out, i, i['factory'] if d.get('factory') and i['kind'] == 'pick' else d['value'])
            elif op == 'repair':
                fixed, notes = usb.repair(self.work)
                out = bytearray(fixed)
            elif op == 'list':
                fixed, notes = usb.from_csv(d['raw'], self.work)
                out = bytearray(fixed)
            else:
                raise ValueError('unknown')
            if bytes(out) != self.work:
                self.past = (self.past + [self.work])[-100:]
                self.work = bytes(out)
                if op == 'repair':
                    self.damage = 0
                self.rev += 1
            return notes

    def open(self, name, raw):
        if name.lower().endswith('.csv'):
            return self.edit({'op': 'list', 'raw': raw})
        img, about = usb.unpack(raw)
        with self.lock:
            if self.job:
                raise ValueError('wait until the radio is done')
            self.take(img, name, about['main'], None)
        return []

    # ---- work on the radio
    def start(self, name, work, *args):
        with self.lock:
            if self.job:
                return
            self.job, self.step, self.done, self.all = name, 'Looking for the radio', 0, 0
            self.error = self.result = self.plan = None
        self.hang_up()                                            # the port is the job's now

        def run():
            try:
                work(*args)
            except usb.Trouble as e:
                self.error = str(e)
            except OSError as e:
                self.error = f'The USB connection broke off ({e.strerror or e}).'
            except Exception as e:                                # a bug of ours: say so, and leave a trace in the log
                import traceback
                traceback.print_exc()
                self.error = f'Something went wrong here: {e!r}'
            finally:
                self.job = None
        threading.Thread(target=run, daemon=True).start()

    def progress(self, done, all_):
        self.done, self.all = done, all_

    def keep(self, img, main, note=''):
        self.saves.mkdir(parents=True, exist_ok=True)
        stem = time.strftime('%Y-%m-%d %H.%M.%S') + note
        for end, data in (('.ftx1', usb.pack(img, main)), ('.csv', usb.to_csv(img))):
            (self.saves / (stem + end)).write_bytes(data)
        return stem

    def fetch(self, port):
        link = self.connect(port)
        try:
            self.step = 'Reading the radio'
            return link.image(self.progress), link.version()
        finally:
            link.wire.close()

    def read(self, port):
        img, main = self.fetch(port)
        with self.lock:
            self.take(img, 'the radio, ' + time.strftime('%H:%M'), main, img)
        self.result = {'what': 'read', 'name': self.keep(img, main), 'channels': len(usb.channels(img))}

    def read_filters(self, port):
        self.filters = None
        link = self.connect(port)
        try:
            self.step = 'Reading the filter numbers'
            self.filters = filters.read(link)
        except ValueError as e:
            raise usb.Trouble('The radio gave two different answers. Read again.') from e
        finally:
            link.wire.close()

    def check(self, port, parts):
        """Read the radio, keep that, and work out what writing the working copy would change."""
        self.ready = None
        work, base, main0 = self.work, self.base, self.main
        now, main = self.fetch(port)
        notes = []
        if base is not None:
            then = usb.patch(now, base, work)                     # only what was edited: newer changes on the radio stay
        else:
            then = usb.merge(now, work, parts)
        if main0 != main:
            notes.append(f'The backup is from MAIN firmware {main0}, the radio has {main}. '
                         'Settings can land in the wrong place between versions: write the memories only.')
        kept = self.keep(now, main, ' before loading')
        changed = settings.changes(now, then)
        plan = usb.summary(now, then) | {'notes': notes, 'kept': kept, 'id': secrets.token_hex(8),
                                         'list': [f'{g}, {n}: {a or "empty"} \u2192 {b or "empty"}' for g, n, a, b in changed[:40]], 'named': len(changed)}
        self.ready = (plan['id'], now, then, port)
        self.plan = plan

    def load(self, plan):
        if not self.ready or plan != self.ready[0]:
            raise usb.Trouble('That check is out of date. Press "Write to the radio" again.')
        _, now, then, port = self.ready
        self.ready = None
        link = self.connect(port)
        try:
            self.step = 'Writing to the radio, keep it on'
            usb.load(link, now, then, self.progress)
        except (usb.Trouble, OSError) as e:
            raise usb.Trouble(f'{getattr(e, "strerror", None) or e} Writing stopped part way. Do it again; '
                              'or open the copy kept "before loading" and write that to go back.') from e
        finally:
            link.wire.close()
        with self.lock:
            self.take(then, 'the radio, ' + time.strftime('%H:%M'), self.main, then)
        self.result = {'what': 'loaded'}

    # ---- live
    def call(self, port):
        with self.lock:
            if self.job:
                raise ValueError('wait until the radio is done')
            if self.live and self.live_port == port:
                return
            self.hang_up()
            self.live, self.live_port = self.connect(port), port

    def hang_up(self):
        with self.lock:
            if self.live:
                try:
                    if self.keyed:
                        self.live.wire.write(b'TX0;')
                    self.live.wire.close()
                except (OSError, usb.Trouble):
                    pass
            self.live, self.live_port, self.keyed, self.transmit = None, None, 0, False

    def talk(self, cmds):
        """Send commands; the answer to each (None: it has none, "?": refused)."""
        with self.lock:
            if not self.live:
                raise ValueError('not connected')
            out = []
            try:
                for c in cmds[:60]:
                    no = cat.allowed(c, self.transmit)
                    if no:
                        raise ValueError(no)
                    reads = c in cat.READS or c[2:-1].isdigit() and c[:2] + ';' not in cat.READS and c[:2] in ('MR', 'MT', 'EX')
                    if reads:
                        out.append(self.live.ask(c, 0.5))
                    else:
                        out.append(self.live.tell(c))
                    if c[:2] in ('TX', 'MX') and len(c) > 3:
                        self.keyed = 0 if c[2] == '0' else time.monotonic()
            except (OSError, usb.Trouble) as e:
                self.hang_up()
                raise ValueError(f'the radio is gone ({getattr(e, "strerror", None) or e})') from e
            return out

    def allow(self, on):
        with self.lock:
            if not on and self.keyed:
                self.talk(['TX0;', 'MX0;'])
            self.transmit = bool(on and self.live)

    def watch(self):
        """Ends a transmission when the page stops renewing it: closed, asleep or hung."""
        while True:
            time.sleep(0.2)
            if self.keyed and time.monotonic() - self.keyed > self.HOLD:
                with self.lock:
                    if self.live and self.keyed and time.monotonic() - self.keyed > self.HOLD:
                        try:
                            self.talk(['TX0;', 'MX0;'])
                        except ValueError:
                            pass
                        self.keyed = 0


def facts():
    """What never changes: the settings with their words, the modes and tones, the CAT commands."""
    keys = ('menu', 'group', 'name', 'kind', 'first', 'factory', 'list', 'size', 'ex')
    return {'items': [{k: i[k] for k in keys if k in i} for i in settings.ITEMS], 'lists': settings.LISTS, 'modes': list(usb.MODES.values()),
            'shifts': list(usb.SHIFT.values()), 'tones': list(usb.TONE.values()), 'ctcss': [f'{t:.1f}' for t in usb.CTCSS],
            'dcs': [f'{c:03d}' for c in usb.DCS], 'receiver': cat.RECEIVER, 'radio': cat.RADIO, 'catmodes': cat.MODES, 'commands': cat.COMMANDS}


def handler(app, page, token, host):
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def reply(self, body, kind='application/json', code=200):
            if not isinstance(body, bytes):
                body = json.dumps(body).encode()
            self.send_response(code)
            for k, v in (('Content-Type', kind), ('Content-Length', str(len(body))), ('Cache-Control', 'no-store')):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def ours(self):
            """Only the page itself may talk to the radio: no other site, no other name for this address."""
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            return self.headers.get('Host') == host() and secrets.compare_digest(q.get('t', [''])[0], token)

        def do_GET(self):
            path = urllib.parse.urlsplit(self.path).path
            if not self.ours():
                return self.reply(b'no', 'text/plain', 403)
            app.seen = time.monotonic()
            if path == '/':
                return self.reply(page, 'text/html; charset=utf-8')
            made = {'/state': app.state, '/doc': app.document, '/facts': facts}.get(path)
            self.reply(made() if made else {}, code=200 if made else 404)

        def do_POST(self):
            size = int(self.headers.get('Content-Length') or 0)
            raw = self.rfile.read(min(size, 64 << 20))
            if not self.ours():
                return self.reply(b'no', 'text/plain', 403)
            app.seen = time.monotonic()
            u = urllib.parse.urlsplit(self.path)
            q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
            try:
                self.reply({'ok': True, 'say': self.act(u.path, q, raw)})
            except (ValueError, usb.Trouble) as e:
                self.reply({'ok': False, 'why': str(e)})
            except (KeyError, TypeError, IndexError):
                self.reply({'ok': False, 'why': 'unknown'}, code=400)

        def act(self, path, q, raw):
            port = q.get('port', '')
            if path in ('/read', '/check', '/live', '/filters') and port not in usb.ports():
                raise ValueError('That USB port is gone. Is the cable in and the radio on?')
            if path == '/read':
                app.start('read', app.read, port)
            elif path == '/filters':
                app.start('filters', app.read_filters, port)
            elif path == '/check':
                if app.work is None:
                    raise ValueError('read the radio or open a backup first')
                app.start('check', app.check, port, [p for p in q.get('parts', '').split(',') if p in usb.PARTS])
            elif path == '/load':
                app.start('load', app.load, q.get('plan'))
            elif path == '/forget':
                app.plan = app.result = app.error = app.ready = None
            elif path == '/open':
                name = q.get('name', '')
                if not raw:                                       # one of the saved files, by name
                    f = app.saves / name
                    if not re.fullmatch(r'[\w .-]+\.(ftx1|csv)', name) or not f.is_file():
                        raise ValueError('That file is empty or gone.')
                    raw = f.read_bytes()
                return app.open(name, raw)
            elif path == '/edit':
                d = json.loads(raw)
                if d.get('op') == 'list':
                    raise ValueError('unknown')
                return app.edit(d)
            elif path == '/save':
                if app.work is None:
                    raise ValueError('read the radio or open a backup first')
                return app.keep(app.work, app.main, ' edited' if app.past else '')
            elif path == '/sound':                                # a recording made by the page
                if raw[:4] != b'RIFF' or raw[8:12] != b'WAVE':
                    raise ValueError('not a recording')
                app.saves.mkdir(parents=True, exist_ok=True)
                name = time.strftime('%Y-%m-%d %H.%M.%S') + '.wav'
                (app.saves / name).write_bytes(raw)
                return name
            elif path == '/live':
                app.call(port)
            elif path == '/hangup':
                app.hang_up()
            elif path == '/cat':
                return app.talk([str(c) for c in json.loads(raw)])
            elif path == '/transmit':
                app.allow(q.get('on') == '1')
            elif path == '/folder':
                app.saves.mkdir(parents=True, exist_ok=True)
                subprocess.run(['open', str(app.saves)])
            elif path == '/bye':
                app.hang_up()
                app.seen = time.monotonic() - 170                 # a reload comes back within 10 s
            else:
                raise KeyError(path)
    return H


def serve(app, port=0):
    token = secrets.token_urlsafe(16)
    page = (Path(__file__).parent / 'page.html').read_bytes()
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', port), handler(app, page, token, lambda: host))
    srv.daemon_threads = True
    threading.Thread(target=app.watch, daemon=True).start()
    host = f'127.0.0.1:{srv.server_port}'
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f'http://{host}/?t={token}'


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=0)
    app = App()
    srv, url = serve(app, ap.parse_args().port)
    print(url, flush=True)
    while app.job or time.monotonic() - app.seen < 180:           # stop once the window is closed
        time.sleep(1)
