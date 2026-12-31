"""Front-panel controls by name, and booted radios from a cached snapshot.

    from controls import booted, Panel
    r = booted()                  # SQ9PD radio, ~8 s into its life, in < 1 s
    p = Panel(r)
    p.tap(750, 45); p.key('PAGE'); p.dial(+10); p.knob(1, -3); r.run(500)

Snapshots (emulator/snaps/) are named by a hash of the two firmware images
and rebuilt automatically when any emulator source file is newer.
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / 'rxmain'))

import snapshot                                     # noqa: E402  (before any Board)
from radio import Radio                             # noqa: E402
from ftx1vm.devices.frontpanel import FrontPanel    # noqa: E402

FW = ROOT / 'firmware/decoded'
IMAGES = {
    'sq9pd': (FW / 'display_sq9pd_v5.bin', FW / 'main_sq9pd_v5.bin'),          # SQ9PD Mod V5 (current base)
    'sq9pd_v4': (FW / 'display_sq9pd_v35.bin', FW / 'main_sq9pd_v40.bin'),    # SQ9PD V40/V35 (previous base)
    'stock': (FW / 'display.bin', FW / 'main.bin'),
}
BOOT_MS = 10000         # past the post-boot MAIN<-DISPLAY data pulls (0x4F frames end ~9.1 s);
                        # input during them is answered up to ~2 s late

# (matrix/direct pin, key code seen by MAIN, label); '?' = function not confirmed.
# QMB and MT: the DISPLAY's recovery-mode key scan (0xB58) accepts exactly
# matrix keys (0,2)+(2,1)+(3,1), and the hardware-verified recovery combo is
# QMB + V/M + MT, with V/M already known to be (2,1).
KEYS = [
    (('m', 0, 3), 0x0C, 'MAIN/SUB'), (('m', 2, 1), 0x06, 'V/M'), (('m', 1, 2), 0x09, 'CLAR'),
    (('m', 3, 2), 0x0B, 'FINE'), (('m', 1, 0), 0x01, 'S-DX'), (('m', 1, 3), 0x00, 'PAGE'),
    (('m', 3, 1), 0x07, 'MT'), (('m', 1, 1), 0x05, 'SPAN?'), (('d', 0), 0x20, 'SCOPE?'),
    (('d', 1), 0x21, 'VOL/SQL'), (('d', 3), 0x23, 'VOL/RF-G'), (('d', 2), 0x22, 'FUNC'),
    (('m', 0, 0), 0x00, 'K00'), (('m', 0, 1), 0x04, 'MODE'), (('m', 0, 2), 0x08, 'QMB'),
    (('m', 2, 0), 0x02, 'PMG'), (('m', 2, 2), 0x0A, 'K0A'), (('m', 3, 0), 0x03, 'BAND'),
]
RECOVERY_COMBO = ('QMB', 'V/M', 'MT')
KEY_BY_NAME = {label.rstrip('?'): pin for pin, _, label in KEYS}
KEY_BY_NAME.update(K02=KEY_BY_NAME['PMG'], K03=KEY_BY_NAME['BAND'], K04=KEY_BY_NAME['MODE'])   # their old names


def _newest_source():
    files = list(HERE.rglob('*.py')) + list(HERE.rglob('*.so')) + list(HERE.rglob('*.dylib'))
    return max(f.stat().st_mtime for f in files if 'snaps' not in f.parts and '__pycache__' not in f.parts)


def register(name, display, main=None):
    """Make a firmware pair bootable by name (main defaults to SQ9PD V40)."""
    IMAGES[name] = (Path(display), Path(main) if main else IMAGES['sq9pd'][1])


# A radio's first power-up comes up in the first look, CLASSIC.  Tests start from the plain set, the settings as they were before there
# were looks (DARK, amber, white digits, RAINBOW, the needle; CLASSIC is the same): the screens they know.  first=True: the first power-up as it is
LOOK_AT, PLAIN = 0x5099, ((0x5098, 0), (0x5008, 0), (0x5007, 0), (0x4A9E, 0), (0x4AE2, 0), (0x4AA5, 0), (0x4B5D, 0), (0x4B5F, 2), (0x4E95, 0x80))


def plain(r):
    """The plain set in place of the look this radio is in."""
    r.ram(writes=PLAIN)


def booted(fw='sq9pd', two_core=True, fresh=False, quiet=False, supply=None, first=False):
    r = _booted(fw, two_core, fresh, quiet, supply, first)
    return r


def _booted(fw, two_core, fresh, quiet, supply, first=False):
    """A radio BOOT_MS into its life.  Loaded from emulator/snaps/<fw>.snap
    when that is newer than the firmware and the emulator sources.
    supply: volts at MAIN's supply input from power-up (default 13.8, DC).  Below 13 V MAIN runs on its
    battery, the field configuration; that gets its own snapshot."""
    disp, main = IMAGES[fw]
    snaps = HERE / 'snaps'
    snaps.mkdir(exist_ok=True)
    import hashlib, re
    h = hashlib.sha256(disp.read_bytes() + main.read_bytes()).hexdigest()[:12]
    tag = (f'_bat{round(supply * 1000)}' if supply is not None else '') + ('-first' if first else '') + ('' if two_core else '-1core')
    path = snaps / f'{fw}-{h}{tag}.snap'                  # keyed by firmware content
    newest = _newest_source()
    if not fresh and path.exists() and path.stat().st_mtime > newest:
        return snapshot.load(path)
    if not quiet:
        print(f'[snap] booting {fw}{f" on {supply} V" if supply is not None else ""} for {BOOT_MS / 1000:.0f} s '
              'of radio time (cached afterwards)...', flush=True)
    r = Radio(display_image=str(disp), main_image=str(main), two_core=two_core)
    if supply is not None:
        r.supply(supply)                                  # before MAIN's first instruction: it reads it at power-up
    if os.environ.get('WORKROOM_COLD'):                   # RAM as the radio may find it at power-up: not zero
        import random; r.disp.core.uc.mem_write(0x606D0000, random.Random(5).randbytes(0xC000))
    left, has = BOOT_MS, lambda: r.ram([LOOK_AT])[0] & 0xF0 == 0xA0
    while not first and left > 0 and not has(): r.run(20); left -= 20     # MAIN's first look: the plain set in its place at once
    if left > 0 and not first: plain(r)
    r.run(left)
    mine = re.compile(re.escape(fw) + '-[0-9a-f]{12}' + re.escape(tag) + r'\.snap')
    for old in snaps.glob(f'{fw}-*.snap'):
        if mine.fullmatch(old.name):
            old.unlink()                                  # one snapshot per firmware name and supply
    tmp = path.with_suffix(f'.{os.getpid()}.tmp')
    snapshot.save(r, tmp)
    os.replace(tmp, path)
    return r


class Panel:
    """Named front-panel actions.  Each action advances radio time itself so
    a sequence of them is deterministic."""

    def __init__(self, radio):
        self.r = radio
        self.fp = FrontPanel(radio.disp)

    def run(self, ms):
        self.r.run(ms)

    def tap(self, x, y, hold_ms=150, after_ms=600):
        self.fp.touch(x, y)
        self.r.run(hold_ms)
        self.fp.untouch()
        self.r.run(after_ms)

    # FUNC as a grouped list (func_list.c): its places, read from the header the payload is built from.  Tabs (CUSTOM, ALL MODES, VOICE,
    # CW, FM/C4FM) and MAIN's pages (0-3): VOICE and CW share MAIN's page 2; "page" below is always MAIN's
    def _fl(self):
        if not hasattr(Panel, '_FL'):
            import re
            h = (Path(__file__).resolve().parents[1] / 'patches/kn0me/display/src/func_list.h').read_text()
            nums = lambda name: [int(v) for v in re.search(name + r'\[\d*\] = \{([^}]*)\}', h).group(1).split(',')]
            W, H = nums('FL_W'), nums('FL_H')
            e = [(k, i, x, 2 * y2, W[wi], H[k]) for i, y2, x, wi, k in
                 (tuple(int(v, 0) for v in m) for m in re.findall(r'\{(0x[0-9A-F]+), (\d+), (\d+), (\d+), \d+, (\d+)\}', h))]
            st = [int(v) for v in re.search(r'FL_START\[\d+\] = \{([^}]*)\}', h).group(1).split(',')]
            Panel._FLP = [int(v) for v in re.search(r'FL_PAGE\[\d+\] = \{([^}]*)\}', h).group(1).split(',')]
            Panel._FL = [e[st[k]:st[k + 1]] for k in range(len(st) - 1)]
        return Panel._FL

    def _main_page(self): return self.r.disp.core.uc.mem_read(0x60935BB4 + 0x13B, 1)[0]
    def _open_func(self):
        if self.r.disp.core.uc.mem_read(0x60935BB4, 1)[0] == 0x37 and self._main_page() in (5, 6): self.key('FUNC', hold_ms=1500, after_ms=900)      # LOOK's pages have no tabs
        if self.r.disp.core.uc.mem_read(0x60935BB4, 1)[0] != 0x37: self.key('FUNC'); self.r.run(600)   # the list comes with the next frame

    def func_tab(self, t, after_ms=600):
        """FUNC open on tab t (0 CUSTOM, 1 ALL MODES, 2 VOICE, 3 CW, 4 FM/C4FM), by a tap on it."""
        fl = self._fl(); self._open_func()
        shared = Panel._FLP.count(Panel._FLP[t]) > 1
        for _ in range(3):
            if self._main_page() == Panel._FLP[t] and not shared: break
            kind, i, x, y, w, h = fl[t][0]
            self.tap(x + w // 2, y + h // 2, after_ms=after_ms)
            if shared and self._main_page() == Panel._FLP[t]: break

    def func_page(self, n, after_ms=600):
        """FUNC open on MAIN's page n (0 CUSTOM, 1 ALL MODES, 2 VOICE and CW, 3 FM/C4FM): its first tab."""
        self._fl(); self.func_tab(Panel._FLP.index(n), after_ms)

    def _tab_of(self, fid, page=None):
        for t, es in enumerate(self._fl()):
            if page is not None and Panel._FLP[t] != page: continue
            for kind, i, x, y, w, h in es:
                if kind in (2, 3) and i == fid: return t, (x + w // 2, y + h // 2)
        raise KeyError(f'function 0x{fid:02X} is not on FUNC page {page}')

    def func_xy(self, fid, page=None):
        """The middle of function fid's row (or key) on FUNC (on MAIN's page, if given)."""
        return self._tab_of(fid, page)[1]

    def func_group(self, fid, after_ms=300):
        """FUNC open on the tab of function fid, without a FUNC press while FUNC is up."""
        t, _xy = self._tab_of(fid)
        if self._main_page() != Panel._FLP[t] or Panel._FLP.count(Panel._FLP[t]) > 1: self.func_tab(t, after_ms)

    def func_tap(self, fid, after_ms=600, page=None):
        """A tap on function fid's row (or key), its tab first when another is in front (on MAIN's page, if given)."""
        if fid in self.CELL: return self.look_cell(fid, after_ms)
        t, (x, y) = self._tab_of(fid, page)
        self._open_func()
        if self._main_page() != Panel._FLP[t] or Panel._FLP.count(Panel._FLP[t]) > 1: self.func_tab(t)
        return self.tap(x, y, after_ms=after_ms)

    # LOOK and its CUSTOMIZE page: the colour settings that had rows of their own.  By function id: the cell's number
    CELL = {0x90: 0, 0x91: 1, 3: 2, 0x9A: 3, 0x98: 4, 0x92: 6, 0x93: 7}
    DIALOGS = (0x90, 0x91, 3, 0x9A)
    def look_page(self, customize=False, after_ms=600):
        """FUNC, CUSTOM, LOOK's tile (and CUSTOMIZE)."""
        self.func_tab(0); self.func_tap(0x96, after_ms=after_ms)
        if customize: self.tap(600, 400, after_ms=after_ms)
    def look_xy(self, k):
        """The middle of CUSTOMIZE's cell k (0 FREQ ... 7 RING MEMORY)."""
        return 100 + 200 * (k % 3), 247 + 66 * (k // 3)
    def look_cell(self, fid, after_ms=600):
        """Function fid's cell on CUSTOMIZE tapped: open, and the FUNC knob's.  The four colours: then their dialog too, home and FUNC held."""
        self.look_page(True); self.tap(*self.look_xy(self.CELL[fid]), after_ms=after_ms)
        if fid in self.DIALOGS: self.key('FUNC', hold_ms=1500, after_ms=900); self.key('FUNC', hold_ms=1500, after_ms=after_ms)

    # the CUSTOM page's grid cells as the tests knew them (0-27, row by row), and the SETUP keys by their grid x
    OLD_CUSTOM = [0x3F, 3, 0x90, 0x91, 0x9A, 0x92, 0x93, 5, 0x94, 4, 0x96, 0x97, 0x9D, None, 0x98, 0x99, 0, 1, 2, 0x9B, 0x9C, 0x9E, 0x9F]
    SETUP_KEYS = {172: 0x30, 170: 0x30, 173: 0x30, 285: 0x31, 400: 0x32, 515: 0x33, 630: 0x34, 745: 0x88}

    def custom(self, cell=None, after_ms=500):
        """FUNC's CUSTOM page, and a tap on what was its cell (0-27, row by row) if given."""
        self.func_page(0)
        if cell is not None: self.func_tap(self.OLD_CUSTOM[cell], after_ms=after_ms)

    def setup_key(self, x, after_ms=600):
        """One of SETUP's six keys on FUNC (ALL MODES), named by the x its grid cell had (172 RADIO ... 745 APRS)."""
        self.func_tap(self.SETUP_KEYS[x], after_ms=after_ms)

    def key(self, name, hold_ms=120, after_ms=600):
        pin = KEY_BY_NAME[name.rstrip('?')]
        self.fp.press(pin)
        self.r.run(hold_ms)
        self.fp.release(pin)
        self.r.run(after_ms)

    def dial(self, clicks, after_ms=400):
        self.fp.turn_dial(clicks)
        self.r.run(after_ms)

    def knob(self, n, clicks, after_ms=400):
        for _ in range(abs(clicks)):
            self.fp.step(n, 1 if clicks > 0 else -1)
            self.r.run(20)
        self.r.run(after_ms)

    def shot(self):
        return self.r.disp.composite()
