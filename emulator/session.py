"""Remember the GUI radio between runs.  Only webui.py uses this: tests and
tools always start from the clean boot snapshot (controls.booted).

On quit, emulator/state/ gets two files per firmware name:
  <fw>.snap   the whole radio (snapshot.py); it resumes exactly where it stopped
  <fw>.json   what to set by hand when the snapshot can't be used: both
              frequencies and modes, the active side, the screen layout, the
              meter style, and field unit or Optima

The snapshot holds the firmware's code and our Python objects, so it is used
only with the same firmware, emulator sources and Python.  After a rebuild the
radio boots normally and the settings go back in through its own CAT commands
and its MAIN/SUB key.  (MAIN's own settings memory is not modelled.)
"""
import fcntl
import hashlib
import json
import os
import sys
import time

import snapshot
from controls import HERE, IMAGES, ROOT, Panel, _newest_source

STATE = HERE / 'state'
FRAME = 0x60935BB5                        # DISPLAY's copy of MAIN's last state frame, data byte 0
LAYOUTS = (0, 2, 3)                       # single, side by side, stacked: one MAIN/SUB press apart
ASK = ('FA', 'FB', 'MD0', 'MD1', 'VS')    # CAT: MAIN/SUB frequency, MAIN/SUB mode, active side
PAYLOADS = {'kn0me': 'patches/kn0me/display/020_icom_meters.json'}
_lock = None


def _key(fw):
    disp, main = IMAGES[fw]
    return dict(firmware=hashlib.sha256(disp.read_bytes() + main.read_bytes()).hexdigest(),
                sources=_newest_source(), python=sys.version)


def claim(wait_s=10):
    """One emulator owns the state at a time.  A window opened right after a
    quit waits here until the old one has finished writing."""
    global _lock
    STATE.mkdir(exist_ok=True)
    _lock = open(STATE / 'lock', 'w')
    end = time.time() + wait_s
    while True:
        try:
            fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            if time.time() > end:
                return False
            time.sleep(0.05)


def _write(path, data):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_bytes(data)
    os.replace(tmp, path)


def _ask(r, cmd):
    r.cat_read()
    r.cat_write(f'{cmd};'.encode())
    for _ in range(20):
        r.run(20)
        got = r.cat_read().decode('ascii', 'replace')
        if got.endswith(';'):
            return got if got.startswith(cmd) else None
    return None


def _layout(r):
    return r.disp.core.uc.mem_read(FRAME, 1)[0]


def trim(r):
    """The link logs are for tests; in a long session they only grow."""
    r.p2m.clear()
    r.m2p.clear()


def save(r, fw, key):
    """`key` is _key(fw) from when this radio started, so a snapshot made by
    older code than what is on disk now is never resumed."""
    p = Panel(r)
    p.fp.release()                        # nothing held, not transmitting
    p.fp.untouch()
    r.cat_write(b'TX0;MX0;')
    r.run(300)
    settings = dict(layout=_layout(r), cat=[a for a in (_ask(r, c) for c in ASK) if a],
                    rtc_free=r.disp.bus.by_name['port'].rtc.free,
                    optima=r.optima_on)
    trim(r)
    (STATE / f'{fw}.json').unlink(missing_ok=True)      # never pair a new snapshot with an old key
    snapshot.save(r, STATE / f'{fw}.snap.tmp')
    os.replace(STATE / f'{fw}.snap.tmp', STATE / f'{fw}.snap')
    _write(STATE / f'{fw}.json', json.dumps(dict(key=key, settings=settings), indent=1).encode())


def forget(fw):
    for ext in ('snap', 'json'):
        (STATE / f'{fw}.{ext}').unlink(missing_ok=True)


def resume(fw, key):
    """(radio or None, settings or None) as saved by save()."""
    try:
        d = json.loads((STATE / f'{fw}.json').read_text())
        settings = d['settings']
    except (OSError, ValueError, KeyError):
        return None, None
    if d.get('key') != key:
        return None, settings
    try:
        return snapshot.load(STATE / f'{fw}.snap'), settings
    except Exception as e:                # unreadable: boot instead
        print(f'[state] could not resume ({e!r}); booting', flush=True)
        return None, settings


def apply(r, fw, settings):
    """Put `settings` into a freshly booted radio."""
    for cmd in settings.get('cat', []):
        r.cat_write(cmd.encode())
        r.run(150)
    want = settings.get('layout')
    p = Panel(r)
    for _ in range(len(LAYOUTS)):
        if want not in LAYOUTS or _layout(r) == want:
            break
        p.key('MAIN/SUB')
        p.run(600)
    free = settings.get('rtc_free', 0)
    if fw in PAYLOADS and free & 0xC0 == 0xC0:
        # style.c: 0b11kkkpps, s style, pp peak mode, kkk look (look.h)
        sym = json.loads((ROOT / PAYLOADS[fw]).read_text())['symbols']
        r.disp.bus.by_name['port'].rtc.free = free
        uc = r.disp.core.uc                              # the boot snapshot has already read the RTC
        uc.mem_write(int(sym['chaotic_meter_style'], 16), bytes([free & 1]))
        uc.mem_write(int(sym['chaotic_peak_mode'], 16), bytes([free >> 1 & 3]))
        if 'chaotic_look' in sym and free >> 3 & 7 < 5:
            uc.mem_write(int(sym['chaotic_look'], 16), bytes([free >> 3 & 7]))
