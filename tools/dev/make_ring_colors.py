"""Dial ring LEDs: 14 colours for VMI COLOR VFO and VMI COLOR MEMORY (stock: 3).

    .venv/bin/python tools/dev/make_ring_colors.py

Writes patches/kn0me/main/030_ring_colors.json.
A mix lights two or three LED lines at once, which the stock firmware never
does; the LED circuit has not been checked for it.

The ring is four on/off lines.  MAIN's LED routine (0xFFED1906) turns each
saved setting into a bit (8 blue, 2 green, 4 white, 1 red) and the DISPLAY
copies the bits to its pins, in any combination.  So only MAIN changes:
 - the two compare chains value -> bits become one table, with the mixes;
 - the menu text table, moved to blank flash with eight names more;
 - the shown length (6 letters, now 8), option count, knob limit and record limit (CAT) of both items.
Values 0-3 keep their meaning; on an unpatched MAIN, 4-11 leave the ring dark.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FLASH = 0xFFE80000
TABLE = 0xFFF8C300                   # blank flash after SQ9PD V5's own records (15 KB free there)
LIMIT = 0xFFF90000
BLUE, WHITE, GREEN, RED = 8, 4, 2, 1
OPTIONS = [('BLUE', BLUE), ('GREEN', GREEN), ('WHITE', WHITE), ('NONE', 0),             # stock, in stock order
           ('RED', RED),
           ('CYAN', BLUE | GREEN), ('YELLOW', RED | GREEN), ('MAGENTA', RED | BLUE),    # two lines
           ('SKY', BLUE | WHITE), ('MINT', GREEN | WHITE), ('PINK', RED | WHITE),
           ('LAVENDER', RED | BLUE | WHITE),                                            # three lines
           ('PEARL', RED | GREEN | BLUE), ('WARM', RED | GREEN | WHITE), ('ICE', GREEN | BLUE | WHITE)]   # three more.  All four
                                                                                # lines is the one left: 16 values do not fit the 4-bit count
H = bytes.fromhex


def build(img):
    runs, n = [], len(OPTIONS)
    assert n <= 15 and len({b for _, b in OPTIONS}) == n        # count, limit and length are 4-bit immediates
    def run(at, old, new):
        old = H(old); assert len(old) == len(new), hex(at)
        got = img[at - FLASH:at - FLASH + len(old)]
        assert got == old, f'{at:X}: {got.hex()}'
        runs.append([at, old, new])
    bits = bytes(b for _, b in OPTIONS) + b'\0'                  # one entry more: any unknown value is dark, as stock
    text_at = TABLE + len(bits)
    text = b''.join(s.encode().ljust(21) for s, _ in OPTIONS)    # the menu's fixed field
    stock = 0xFFE88008 - FLASH
    assert text[:84] == img[stock:stock + 84]
    # value -> bits: 11[r0] VFO, 10[r0] memory
    look = lambda ld, st: H(ld) + H('fd7451') + bytes([n]) + H('fec1e1') + H(st)        # movu.b x[r0], r1 ; min #n, r1 ;
    code = H('fbe2') + TABLE.to_bytes(4, 'little') + look('b289', '8289') + look('b281', '8281')   # movu.b [r1, r14], r1 ; mov.b r1, x[r0]
    old = ('b289612120126111126101210f3c0b082e0d3c0b02083c0b040c3c0b00'
           'b281612120126111126101210f3c0a082e0d3c0a02083c0a040c3c0a00')
    size = len(old) // 2
    run(0xFFED19C1, old, (code + bytes([0x2E, size - len(code)])).ljust(size, b'\x03'))            # bra.b past the rest
    longest = max(len(s) for s, _ in OPTIONS)
    for at in (0xFFF0EC96, 0xFFF0ED16):                          # menu text: mov.l #length, r2 ; mov.l #count, r4 ; mov.l #table, r5
        run(at, '6662' '6644' 'fb5e0880e8', bytes([0x66, longest << 4 | 2, 0x66, n << 4 | 4]) + H('fb5e') + (text_at & 0xFFFFFF).to_bytes(3, 'little'))
    for at in (0xFFF1336E, 0xFFF13381):                          # knob: mov.l #last, r2
        run(at, '6632', bytes([0x66, (n - 1) << 4 | 2]))
    for at in (0xFFF22D91, 0xFFF22E01):                          # item record: mov.w #last, 42[r0]
        run(at, '3d8503', H('3d85') + bytes([n - 1]))
    blob = bits + text
    assert TABLE + len(blob) <= LIMIT
    run(TABLE, 'ff' * len(blob), blob)
    return runs


if __name__ == '__main__':
    runs = build((ROOT / 'firmware/decoded/main_sq9pd_v5.bin').read_bytes())
    patch = {'name': 'VFO IND COLOR: 14 dial ring colours (MAIN)',
             'description': 'VMI COLOR VFO and VMI COLOR MEMORY get red and ten mixes (values 4-14); a mix lights two or three of '
                            'the ring\'s LED lines. '
                            'Built by tools/dev/make_ring_colors.py.',
             'runs': [['0x%08X' % a, o.hex(), n.hex()] for a, o, n in runs]}
    out = ROOT / 'patches/kn0me/main/030_ring_colors.json'
    out.write_text(json.dumps(patch, indent=1) + '\n')
    print(f'{len(runs)} runs, {sum(len(n) for _, _, n in runs)} bytes, table at 0x{TABLE:X}: ' + ', '.join(s for s, _ in OPTIONS))
