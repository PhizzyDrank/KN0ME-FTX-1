"""Build tools/usb/menu.json: every saved setting, where it is in the EEPROM and what each value is called.

    .venv/bin/python -P tools/dev/make_usb_menu.py          # needs build/; run it again after adding a menu item

The list is MAIN's own (0x8233E8, 60 bytes an item, count at 0x3F49A) and so are the words: each item's formatter is called
in the emulated MAIN with every value the item can take.  It marks the factory value (bit 7), which checks the address."""
import json, pathlib, struct, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'emulator'), str(ROOT / 'tools/dev')]
from controls import booted, register                             # noqa: E402
from make_main_custom import ITEMS, AMPS, LINES, GLYPHS, GLYPH_AT, GRIDS, F_COLOR, T_COLOR, A_COLOR, TEXT_COLOR, AUDIO_COLOR, FREQ   # noqa: E402
import make_main_visual as V                                                    # noqa: E402
from make_main_boxes import AMMETER, SCOPE_GRID, SPOTS, LOOKS, LOOK_NAMES, PIC_NAMES                   # noqa: E402

RAM, LO, HI = 5201, 273, 28886
MAIN = (ROOT / 'build/main_kn0me.bin').read_bytes()
words = lambda at, size, n: [MAIN[at + size * k:at + size * (k + 1)].decode('latin1').strip(' \0') for k in range(n)]
MENUS, GROUPS = words(0x6468, 20, 9), words(0x6544, 13, 45)
# SQ9PD's settings, kept behind letters of his own: (letters, where, the byte with nothing set, divide by, number of values, the bits around it)
HIS = {'MEMORY DISPLAY': ('MEM', 33859, 0, 1, 2), 'CLOCK FORMAT': ('C2L', 33866, 0, 1, 2), 'SCOPE PEAK HOLD': ('C2L', 33866, 0, 2, 5),
       'WATERFALL AVERAGING': ('C2L', 33866, 0, 10, 4), 'WATERFALL PEAK HOLD': ('C2L', 33866, 0, 40, 3), 'SWAP FINE/FAST': ('SF', 33871, 0, 1, 2),
       'SCOPE PEAK TYPE': ('SPT', 33890, 0xB0, 1, 4), 'GHOST MODE': ('GHO', 33880, 8, 1, 4), 'GHOST TIME': ('GHO', 33880, 8, 4, 16),
       'GHOST COLOR': ('GHO', 33880, 8, 64, 4), 'GHOST SOURCE': ('', 33885, 0xA0, 1, 2), 'PROGRESSIVE TUNING': ('PT', 33916, 1, 1, 4)}

register('kn0me', ROOT / 'build/display_kn0me.bin', ROOT / 'build/main_kn0me.bin')
cpu = booted('kn0me', two_core=False, quiet=True).main.cpu; L = cpu.lib
rd = lambda a, n: bytes(L.rxc_read8(a + i) for i in range(n))
def put(a, b): [L.rxc_write8(a + i, x) for i, x in enumerate(b)]
STACK, OUT, BACK = 0x85F000, 0x85F800, 0x85F7F0
put(BACK, b'\x2e\x00')                                             # bra.b to itself
cpu.set_reg('psw', cpu.reg('psw') & ~0x10000)                      # no interrupts from here on
cpu.run(1)


def says(formatter):
    """(text, is it the factory's) for the value that is in RAM now"""
    put(OUT, bytes(64)); put(STACK, BACK.to_bytes(4, 'little'))
    cpu.set_reg(0, STACK); cpu.set_reg(1, OUT); cpu.set_reg('pc', formatter)
    for _ in range(6):
        cpu.run(1500)
        if cpu.reg('pc') == BACK:
            o = rd(OUT, 48)
            return o[24:45].split(b'\0')[0].decode('latin1').strip(), o[0] >> 7
    raise SystemExit(f'formatter {formatter:08X} does not come back')


out, odd = [], []
n = int.from_bytes(rd(0x3F49A, 2), 'little')
for k in range(n):
    q = rd(0x8233E8 + 60 * k, 60)
    menu, group, row = q[3:6]
    name = q[6:27].rstrip(b'\0 ').decode()
    f, _, _, lo, hi, _, at = struct.unpack('<3IhhII', q[28:52]); size = q[55]
    if group == 20 and menu == 3 or at == 0 or name in ('RADIO ID', 'CALLSIGN (APRS)', 'BLUETOOTH') or not (RAM + LO <= at < RAM + HI):
        continue                                                   # FUNC's old pages; actions; not saved, or kept elsewhere
    where = 'SQ9PD' if menu == 3 and group in (21, 22) else GROUPS[group]
    item = {'menu': MENUS[menu], 'group': where, 'name': name, 'at': at - RAM}
    if group < 44: item['ex'] = f'{menu + 1:02d}{group - min(x[4] for x in (rd(0x8233E8 + 60 * j, 60) for j in range(n)) if x[3] == menu) + 1:02d}{row + 1:02d}'
    if lo == hi == 0:
        kind = 'hz' if 'PRESET FREQ' in name else 'lat' if 'LATITUDE' in name else 'lon' if 'LONGITUDE' in name else 'text'
        size = {'hz': 4, 'lat': 17, 'lon': 17}.get(kind, size)
        out.append(item | {'kind': kind, 'size': size, 'factory': rd(at, size).decode('latin1')})
        continue
    if name == 'TIME ZONE': lo, hi = 0, 52                         # half hours from -12.0
    if hi < lo: hi &= 0xFFFF
    if name == 'FM DIAL STEP': hi = 6                              # SQ9PD's knob goes there, his record says 3
    if name in HIS:
        tag, t, base, div, count = HIS[name]; at = RAM + 0 + (t - RAM) + len(tag)
        item |= {'at': at - RAM, 'tag': tag, 'base': base, 'div': div, 'mod': count}
        keep = rd(t, len(tag) + 1); put(t, tag.encode())
        store = lambda v: put(at, bytes([base - base // div % count * div + v * div]))
        restore = lambda: put(t, keep)
    else:
        wide = hi > 255; keep = rd(at, 2)
        if wide: item['wide'] = 1
        store = (lambda v: put(at, struct.pack('>H', v))) if wide else (lambda v: put(at, bytes([v & 255])))
        restore = lambda: put(at, keep)
        now = int.from_bytes(keep[:2 if wide else 1], 'big', signed=lo < 0)
    texts, factory = [], None
    if lo > 0:
        store(hi)
        if says(f)[0].startswith('ERR'): lo, hi = 0, hi - lo       # APRS's: kept from 0, shown from the limit
    for v in range(lo, hi + 1):
        store(v); text, flag = says(f)
        if text in texts: break                                    # the limit is looser than the list: past its end
        texts.append(text)
        if flag: factory = v
    restore()
    if name not in HIS and now != factory: odd.append(f'{name}: factory {factory}, in RAM {now}')
    if lo + len(texts) - 1 != hi: odd.append(f'{where} {name}: {len(texts)} values up to {texts[-1]}, limit {hi}')
    if any('ERR' in t for t in texts): odd.append(f'{where} {name}: ERR')
    out.append(item | {'kind': 'pick', 'first': lo, 'texts': texts, 'factory': factory})

words_of = {i: names for i, names, _, _ in ITEMS}                  # the CUSTOM page's, no menu items
for name, at, names, more in (('D-COLOR', 0x5007, ['RAINBOW', 'BLUE', 'LAVENDER', 'WHITE', 'ORANGE', 'DUSK', 'DAWN', 'ORCHID', 'VIOLET', 'GLACIER', 'AURORA', 'FIRE', 'NEON', 'DARK', 'TOXIC', 'PLASMA', 'CRIMSON', 'OCEAN'], {}),
                              ('F-COLOR', FREQ, words_of[F_COLOR], {}), ('T-COLOR', TEXT_COLOR, words_of[T_COLOR], {}),
                              ('A-COLOR', AUDIO_COLOR, words_of[A_COLOR], {'div': 1, 'mod': 32, 'base': 0, 'tag': ''}),
                              ('VISUALIZER', V.AT, ['FACTORY', *V.NAMES], {'div': 1, 'mod': 256, 'base': 0, 'tag': ''}),      # 0: never chosen, FILTER
                              ('DV METER', AUDIO_COLOR, ['ON', 'OFF'], {'div': 64, 'mod': 2, 'base': 0, 'tag': ''}),
                              ('AMMETER', AMMETER, AMPS, {'div': 1, 'mod': 4, 'base': 0, 'tag': ''}),
                              ('SCOPE LINE', AMMETER, LINES, dict(div=16, mod=16, base=0, tag='')),
                              ('CALL GLYPH', GLYPH_AT, GLYPHS, {}),
                              ('METER LOOK', LOOKS, [w.decode() for w in LOOK_NAMES], {'group': 'METER', 'div': 1, 'mod': 16, 'base': 128, 'mark': 128, 'tag': ''}),
                              ('C4FM PICTURE', LOOKS, [w.decode() for w in PIC_NAMES], {'group': 'METER', 'div': 16, 'mod': 8, 'base': 128, 'mark': 128, 'tag': ''}),
                              ('SCOPE GRID', SCOPE_GRID, GRIDS, {}), ('SPOTS', SPOTS, ['OFF', 'ON', 'LICENSE', 'FREQ', 'PEAKS', 'YAESU'], {})):
    out.append({'menu': 'DISPLAY SETTING', 'group': 'CUSTOM PAGE', 'name': name, 'at': at - RAM, 'kind': 'pick', 'first': 0, 'texts': names,
                'factory': 0 if name != 'D-COLOR' else rd(at, 1)[0], **more})
lists = []
for i in out:
    if 'texts' in i:
        t = i.pop('texts')
        if t not in lists: lists.append(t)
        i['list'] = lists.index(t)
(ROOT / 'tools/usb/menu.json').write_text(json.dumps({'lists': lists, 'items': out}, separators=(',', ':')).replace('},{', '},\n{') + '\n')
print(len(out), 'settings,', len(lists), 'lists of words'); print(*odd, sep='\n')
