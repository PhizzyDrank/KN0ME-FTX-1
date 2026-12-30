"""FREQUENCY COLOR in Yaesu's D-COLOR dialog: ten solid colours and a gradient of each, in a bigger box.

    .venv/bin/python tools/dev/make_freq_colors.py          # needs arm-none-eabi-gcc
    .venv/bin/python tools/dev/make_freq_colors.py --tint   # only the ICOM meters' tint table (src/tint_table.h)

Writes patches/kn0me/display/030_freq_colors.json and patches/kn0me/main/020_freq_colors.json.

The setting is MAIN's own byte 0x5008 (saved with the other settings): 0 blue, 1 white, 2 orange (stock),
3 teal, 4 grey, 5 yellow, 6 green, 7 sky, 8 violet, 9 ruby; 10-19 the same ten as gradients.
MAIN turns it into a 3-bit colour code per VFO (frame data 0xA6 / 0xF2): 0 white, 1 orange, 2 red (transmit),
3 blue, 4 dark grey (a VFO the stock code dims), 5 teal, 6 grey, and 7: "the setting is in frame data 0x87".

MAIN
 - Touch: the new tiles are widgets 0x55, 0x57 and 0xA0-0xAE, which point at the empty handler in MAIN's widget
   table (0xFFE96DB0).  They get small handlers that, like the stock ones, act on D-COLOR (popup 22) only; the
   dialog's handler (0xFFEEDB8F) stores the value through the path of COLOR-1..3 (0x51-0x53).
 - Setting -> code: the three "anything else is blue" branches call a stub; an unknown value is still blue.
 - Selector knob: the dialog's cursor runs 0-32 (stock 0-15): 12-31 the frequency colours, 32 BACK.
DISPLAY (patches/kn0me/display/freq/)
 - The digit painter (0x3F330), the colour lookup (0x3F090) and the painter's twelve sprite calls: gradients, and
   integer arithmetic in place of floating point for every pixel.
 - D-COLOR's painter (0x3A9D0) is replaced; its touch test (0xC6C90) reads our record table.
"""
import json, struct, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_main_meters import OP                                  # noqa: E402  (RX short branches)

H = bytes.fromhex
NEW = 0xA0                           # touch widgets of settings 5-19 (the display's ids are 0x1000 + these)
W_TEAL, W_GREY = 0x55, 0x57
NEW2 = 0x76                          # and of 20-29: 0x76-0x7F, free too
STYLES = 30
STYLE_BYTE = 0x87                    # frame data byte with the setting (after the meter block)


def stock_word(img, off, want):
    w = struct.unpack_from('<I', img, off)[0]
    assert w == want, f'0x{off:X}: {w:08X}, expected {want:08X}'


# ------------------------------------------------------------------ DISPLAY
BASE = 0x60400000
SRC = ROOT / 'patches/kn0me/display/freq'
BLOB = 0x2ADE00                      # top of SQ9PD V5's erased hole; the meter payload ends below (LIMIT there)
MORE, MORE_END = 0x2CF800, 0x2CFFF8  # scope.c: the end of V5's erased tail; its last word, 0x2CFFFC, is V5's (read)
AF, AF_END = 0x2B1000, 0x2B1688      # af.c and the dialog: erased, between .more2 and M-ALL's lamp picture (redesign_finish.py PANEL_HOME)
TILES, TILES_END = 0x1F1E34, 0x1F46D4    # the pixels of Yaesu's D-COLOR tile BLUE: nobody draws them now (dialog.c); the first of 121 KB, 0x1F1E30-0x2106A0
HOLE_END = 0x2AF300                  # the payload's read-only .more2 starts here (payload.ld); the hole ran to 0x2B435C
DIGIT_CALLS = (0x3EFB0, 0x3EFD8, 0x3EFF8, 0x3F024, 0x3F03C,                                # 0x3EF58: one size
               0x3F114, 0x3F13C, 0x3F164, 0x3F1A4, 0x3F1C8, 0x3F1F8, 0x3F210)             # 0x3F0C8: small Hz digits
CC = 'arm-none-eabi-'


def sh(*cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode: sys.exit(f'{cmd}\n{r.stdout}{r.stderr}')
    return r.stdout


def compile_():
    out = ROOT / 'build/payload/freq'
    out.mkdir(parents=True, exist_ok=True)
    flags = ['-mcpu=cortex-a9', '-mthumb', '-mfloat-abi=soft', '-O2', '-ffreestanding', '-mno-unaligned-access', '-fno-zero-initialized-in-bss',
             '-fno-common', '-fno-tree-loop-distribute-patterns', '-Wall', '-Werror']
    src = [*sorted(SRC.glob('*.c')), *sorted(SRC.glob('*.S')), SRC.parent / 'src/hook_div.S']      # Yaesu's division, as the meter payload
    elf = out / 'freq.elf'
    sh(CC + 'gcc', *flags, '-nostdlib', '-T', SRC / 'freq.ld', *src, '-Wl,-e,freq_painter_hook', '-o', elf)
    sh(CC + 'objcopy', '-O', 'binary', '-j', '.payload', elf, out / 'freq.bin')
    sh(CC + 'objcopy', '-O', 'binary', '-j', '.more', elf, out / 'more.bin')
    sh(CC + 'objcopy', '-O', 'binary', '-j', '.af', elf, out / 'af.bin')
    sh(CC + 'objcopy', '-O', 'binary', '-j', '.tiles', elf, out / 'tiles.bin')
    sym = {}
    for line in sh(CC + 'nm', elf).splitlines():
        p = line.split()
        if len(p) == 3: sym[p[2]] = int(p[0], 16)
    return (out / 'freq.bin').read_bytes(), (out / 'more.bin').read_bytes(), (out / 'af.bin').read_bytes(), (out / 'tiles.bin').read_bytes(), sym


def display():
    img = (ROOT / 'firmware/decoded/display_sq9pd_v5.bin').read_bytes()
    blob, more, af, tiles, sym = compile_()
    ld = (SRC / 'freq.ld').read_text() if 'SRC' in globals() else (ROOT / 'patches/kn0me/display/freq/freq.ld').read_text()
    for name, at in (('hole', BLOB), ('more', MORE), ('af', AF), ('tiles', TILES)):          # linked where it is written (it was not, and the display hung at power-up)
        assert f'{name} (rwx) : ORIGIN = 0x{0x60400000 + at:X}' in ld, f'freq.ld: {name} is not at 0x{at:X}'
    assert BLOB + len(blob) <= HOLE_END, len(blob)
    assert img[BLOB:BLOB + len(blob)] == b'\xff' * len(blob)
    runs = []
    word = lambda off, old, new: (stock_word(img, off, old), runs.append([off, struct.pack('<I', old), struct.pack('<I', new)]))
    def jump(off, old, to):                          # ldr pc, [pc, #-4] ; .word to
        assert img[off:off + 8] == H(old), img[off:off + 8].hex()
        runs.append([off, H(old), struct.pack('<2I', 0xE51FF004, sym[to])])
    branch = lambda at, to: 0xEB000000 | ((to - BASE - at - 8) >> 2 & 0xFFFFFF)
    jump(0x3F330, 'ff4f2de9' '0060a0e1', 'freq_painter_hook')      # push {r0-r11, lr} ; mov r6, r0
    jump(0x3EF58, 'f04f2de9' '0090a0e1', 'freq_line_one')          # push {r4-r11, lr} ; mov r9, r0: 1 GHz and up
    jump(0x3F0C8, 'ff4f2de9' '0070a0e1', 'freq_line_two')          # push {r0-r11, lr} ; mov r7, r0
    # the numbers under the scope: ten digits, a point before the tenth (1 GHz and up)
    word(0x3D20C, 0xE3540006, 0xE3A00F49)            # cmp r4, #6 -> mov r0, #0x124: bits 2, 5, 8
    word(0x3D210, 0x13540003, 0xE1B00430)            # cmpne r4, #3 -> lsrs r0, r0, r4: C = bit r4 - 1; before the first digit C is clear (r4 < 10)
    word(0x3D214, 0x1A000008, 0x3A000008)            # bne -> bcc
    word(0x3D284, 0x13540009, 0x1354000A)            # nine digits -> ten
    jump(0x3F090, '070000e2' '010050e3', 'freq_tint_hook')         # and r0, r0, #7 ; cmp r0, #1
    jump(0x3A9D0, 'f04f2de9' '0080a0e1', 'freq_dialog_hook')       # push {r4-r11, lr} ; mov r8, r0
    for at, to in ((0x3F6A0, 'freq_tag_hook'), (0x3F93C, 'freq_name_cmp_hook'), (0x3F9D4, 'freq_name_draw_hook')):
        runs.append([at, img[at:at + 4], struct.pack('<I', branch(at, sym[to]))])     # the tag (tag.c)
    for at in DIGIT_CALLS:
        word(at, branch(at, BASE + 0x628B8), branch(at, sym['freq_digit_hook']))
    n = struct.unpack_from('<5H', blob, sym['freq_touch'] - BASE - BLOB + 10 * 34)
    assert n[4] == 255                               # the box itself comes last
    word(0xC6C98, 0xE3A03011, 0xE3A03000 | 35)       # 17 -> 35 records
    word(0xC6D20, 0x604DD5B6, sym['freq_touch'])
    runs.append([BLOB, b'\xff' * len(blob), blob])
    runs.append([MORE, b'\xff' * len(more), more])
    assert MORE + len(more) <= MORE_END and img[MORE:MORE + len(more)] == b'\xff' * len(more), len(more)
    runs.append([AF, b'\xff' * len(af), af])
    assert AF + len(af) <= AF_END and img[AF:AF + len(af)] == b'\xff' * len(af), len(af)
    assert 0 < len(tiles) <= TILES_END - TILES, len(tiles)
    runs.append([TILES, img[TILES:TILES + len(tiles)], tiles])
    word(0xC89FC, 0xE3A03000, branch(0xC89FC, sym['af_bar_hook']))          # A-COLOR (af.c)
    word(0xC83AC, 0xE300065F, branch(0xC83AC, sym['af_osc_hook']))
    word(0xC08EC, branch(0xC08EC, BASE + 0xCD7DC), branch(0xC08EC, sym['af_table']))
    # the scope's colours 13-16 (scope.c)
    assert struct.unpack_from('<HHI', img, 0x28283C) == (1, 64, BASE + 0x2827BC) and struct.unpack_from('<I', img, 0x2753D4 + 40)[0] == BASE + 0x28294C
    word(0x410BC, 0xE350000B, 0xE350000F)            # frame data 6, bits 0-3: at most 11 -> 15
    word(0x410C0, 0x83A0000B, 0x83A0000F)
    word(0xC921C, 0xE350000C, 0xE3500010)            # ... and its check of every state frame (NAK 15 03)
    word(0xC8F10, 0xE350000B, 0xE350000F)            # ... and of the dialog's
    branch_to = lambda at, to: 0xEA000000 | ((to - BASE - at - 8) >> 2 & 0xFFFFFF)
    word(0x61390, branch_to(0x61390, BASE + 0xC0C0C), branch_to(0x61390, sym['scope_colour']))
    word(0x4460C, branch_to(0x4460C, BASE + 0xC7F38), branch_to(0x4460C, sym['scope_trace']))
    # the table from a signal's level to its shade (0xCD8A4) starts all black: below the floor, start from the weakest
    # shade instead, or VOLT's purple is peppered with black.  Same thirteen instructions, in another order.
    old = struct.unpack_from('<13I', img, 0xCD8A8)
    assert old == (0xE1A04000, 0xE3A00000, 0xE1A07001, 0xE1A01000, 0xE0842080, 0xE2800001, 0xE3500C01, 0xE1C210B0, 0xBAFFFFFA, 0xE5D45200, 0xE5D40201, 0xE59FB09C, 0xE5978004), [hex(x) for x in old]
    new = (old[0], old[2], 0xE5918004, old[1], 0xE1D817BE, *old[4:11], old[11] - 4)        # ldr r8, [r1, #4] ; ldrh r1, [r8, #126]
    runs.append([0xCD8A8, struct.pack('<13I', *old), struct.pack('<13I', *new)])
    return runs, len(blob), (len(more), len(af))


# --------------------------------------------------------------------- MAIN
FLASH = 0xFFE80000
STUB = 0xFFF8F800                    # blank flash, above the ring colours (0xFFF8C300) and the FM boxes (0xFFF8C500)
FRAME = 111740 + 1                   # MAIN's state block under construction: data byte 0
CODE_STUB = [                        # r14 = setting (not 0-2), r1 = flags with the code bits clear
    ('', H('614e')), ('bgtu', 'new'),                # cmp #4, r14
    ('', H('4be1')), ('', H('6221')),                # add r14, r1 ; add #2, r1            3 -> 5, 4 -> 6
    ('bra', 'set'),
    ('new:', b''), ('', H('755e') + bytes([STYLES + 1])), ('bgtu', 'blue'),      # cmp #31, r14: RED and LIME too, which have no tile
    ('', H('fbf2') + (FRAME + STYLE_BYTE).to_bytes(4, 'little')), ('', H('c3fe')),   # mov.l #.., r15 ; mov.b r14, [r15]
    ('', H('6571')), ('bra', 'set'),                 # or #7, r1
    ('blue:', b''), ('', H('6531')),                 # or #3, r1                           as stock
    ('set:', b''), ('', H('8689')), ('', H('02')),   # mov.b r1, 27[r0] (the caller's 23[r0]) ; rts
]
TOUCH_STUB = [                       # r1 = widget, not 0x51-0x53
    ('', H('755156')), ('beq', 'back'),              # cmp #0x56, r1
    ('', bytes([0x75, 0x51, W_TEAL])), ('beq', 'teal'),      # cmp #W_TEAL, r1
    ('', bytes([0x75, 0x51, W_GREY])), ('beq', 'grey'),      # cmp #W_GREY, r1
    ('', bytes([0x75, 0x51, NEW2 + STYLES - 21])), ('bgtu', 'first'),            # cmp #0x7F, r1
    ('', H('7211') + (20 - NEW2 & 0xFFFF).to_bytes(2, 'little')),                # add #20 - NEW2, r1, r1
    ('', H('755114')), ('bnc', 'none'), ('', bytes([0x75, 0x51, STYLES - 1])), ('bgtu', 'none'), ('bra.a', 0xFFEEDB79),
    ('first:', b''), ('', H('7211') + (5 - NEW & 0xFFFF).to_bytes(2, 'little')),                  # add #5 - NEW, r1, r1
    ('', H('6151')), ('bnc', 'none'),                # cmp #5, r1 ; bltu
    ('', H('755113')), ('bgtu', 'none'),             # cmp #19, r1 (widgets below NEW wrap to large values)
    ('bra.a', 0xFFEEDB79),                           # stock: store r1, close
    ('grey:', b''), ('', H('6641')), ('bra.a', 0xFFEEDB79),
    ('teal:', b''), ('', H('6631')), ('bra.a', 0xFFEEDB79),
    ('back:', b''), ('bra.a', 0xFFEEDB94),
    ('none:', b''), ('bra.a', 0xFFEEDBD2),
]
EMPTY = 0xFFEF465C                   # MAIN's do-nothing widget handler
WIDGETS = 0xFFE96DB0                 # handler table, by widget
WRAPPER = [                          # r2 = widget, r1 = 0 on the report the stock wrappers act on
    ('', H('6101')), ('bne', 'ret'),                             # cmp #0, r1
    ('', H('fbe2d0b18300')), ('', H('ecee')),                    # mov.l #0x83B1D0, r14 ; mov.l [r14], r14
    ('', H('fbfe761d02')), ('', H('fecefe')),                    # mov.l #0x21D76, r15 ; movu.b [r14, r15], r14
    ('', H('755e16')), ('bne', 'ret'),                           # cmp #22, r14: D-COLOR open?
    ('', H('ef21')), ('bra.a', 0xFFEEE205),                      # mov.l r2, r1 ; stock dispatcher
    ('ret:', b''), ('', H('02')),
]


def far(op, at, to):                 # bsr.a 05 / bra.a 04, 24-bit displacement
    d = to - at
    assert -(1 << 23) <= d < (1 << 23)
    return bytes([op]) + (d & 0xFFFFFF).to_bytes(3, 'little')


def assemble(prog, base):
    ops = dict(OP, bgtu=0x24)
    size = lambda k, v: 0 if k.endswith(':') else 4 if k == 'bra.a' else 2 if k in ops else len(v)
    labels, pc = {}, base
    for k, v in prog:
        if k.endswith(':'): labels[k[:-1]] = pc
        pc += size(k, v)
    out, pc = bytearray(), base
    for k, v in prog:
        if k == 'bra.a': out += far(4, pc, v)
        elif k in ops: out += bytes([ops[k], labels[v] - pc & 0xFF])
        elif not k.endswith(':'): out += v
        pc += size(k, v)
    return bytes(out)


def main_():
    img = (ROOT / 'firmware/decoded/main_sq9pd_v5.bin').read_bytes()
    runs = []
    def run(at, old, new):
        old = H(old); assert len(old) == len(new), hex(at)
        assert img[at - FLASH:at - FLASH + len(old)] == old, f'{at:X}: {img[at - FLASH:at - FLASH + len(old)].hex()}'
        runs.append([at, old, new])
    code = assemble(CODE_STUB, STUB)
    touch_at = STUB + (len(code) + 3 & ~3)
    touch = assemble(TOUCH_STUB, touch_at)
    for at in (0xFFED9652, 0xFFEDA1A8, 0xFFEDA21C):  # or #3, r1 ; mov.b r1, 23[r0]
        run(at, '65318589', far(5, at, STUB))
    run(0xFFEEDB8F, '7551562140', far(4, 0xFFEEDB8F, touch_at) + H('03'))     # cmp #0x56, r1 ; bne
    # cursor: mov.w [r0], r1 ; if r1 > 15 then 15 ; store  ->  min #32, r1 ; mov.b r1, [r14] ; bra
    run(0xFFF2D04C, 'dc0161f12b07f8e40f2e28c00e2e24',
        H('dc01') + H('fd7451') + bytes([12 + STYLES]) + H('c3e1') + bytes([0x2E, 0xFFF2D07D - 0xFFF2D054]) + H('03' * 5))
    # press: positions 12-14 select -> 12-31 (value = position - 12)
    run(0xFFEF18FB, '61ee2a06f806010c', bytes([0x75, 0x5E, 11 + STYLES]) + bytes([0x2A, 0xFFEF1928 - 0xFFEF18FE])
        + bytes([0x2E, 0xFFEF190C - 0xFFEF1900]) + H('03'))
    blob = code.ljust(touch_at - STUB, b'\x03') + touch
    wrapper = STUB + len(blob)
    blob += assemble(WRAPPER, wrapper)
    for w in (W_TEAL, W_GREY, *range(NEW, NEW + 15), *range(NEW2, NEW2 + STYLES - 20)):
        at = STUB + len(blob)
        run(WIDGETS + 4 * w, EMPTY.to_bytes(4, 'little').hex(), at.to_bytes(4, 'little'))
        blob += bytes([0x75, 0x42, w]) + far(4, at + 3, wrapper)     # mov.l #w, r2 ; bra.a wrapper
    assert STUB + len(blob) <= 0xFFF90000
    run(STUB, 'ff' * len(blob), blob)
    return runs, len(blob)


# ------------------------------------------------------------------ the meters' tint
TINT_H = ROOT / 'patches/kn0me/display/src/tint_table.h'
ICE = (110, 170, 255)                # white digits: the far end of white's gradient


def rgb565(r, g, b): return (r >> 3) << 11 | (g >> 2) << 5 | b >> 3
def unpack(c): return ((c >> 11) * 255 + 15) // 31, ((c >> 5 & 63) * 255 + 31) // 63, ((c & 31) * 255 + 15) // 31


def tint_table():
    """The ICOM meters' colour past S9, per freq_palette entry (and PLASMA): figures (ticks, scale numbers, the hairline and ARC
    band, DIGITS' +dB), lit and unlit LED segments.  Each entry's solid colour (a gradient's too: an end can be
    near white or black); blue's row is Yaesu's scale blue and the LED look's own, so default screens keep every pixel."""
    import re
    src = (SRC / 'digits.c').read_text()
    body = src[src.index('freq_palette[COLORS + MORE] = {'):]
    body = body[:body.index('};')]
    pal = re.findall(r'\{ 0x([0-9A-F]{4}), \{ *(\d+), *(\d+), *(\d+) \}', body)
    solid = [int(m[0], 16) for m in pal]
    assert len(solid) == 15 and solid[0] == 0x633F, solid
    dark = src[src.index('freq_dark[2][3] = {'):]
    plasma = tuple(map(int, re.search(r'\{ \{ *(\d+), *(\d+), *(\d+) \}', dark).groups()))     # freq_dark[0][0]
    # entry 10's solid is a red (0xF985), an alarm past S9: SUNSET and PLASMA take their gradient's top colour instead
    #.  SUNSET (25) in row 10, PLASMA (20) in row 15 of its own
    top = {10: tuple(map(int, pal[10][1:])), 15: plasma}
    rows = []
    for i, c in enumerate(solid + [None]):
        if i == 0: rows.append((0x633F, 0x7D5F, 0x1906)); continue          # Yaesu's blue, C_SKY, C_UNLIT9
        f = ICE if i == 1 else top[i] if i in top else unpack(c)
        lit = tuple(round(v + (255 - v) * 0.25) for v in f)                  # a step lighter, as C_SKY is over C_BLUE
        off = tuple(round(v * 0.2) for v in lit)                             # unlit: a fifth, as C_UNLIT9 is of C_SKY
        rows.append((rgb565(*f), rgb565(*lit), rgb565(*off)))
    names = ('blue', 'white: ice blue', 'orange', 'teal', 'grey', 'yellow', 'green', 'sky', 'violet', 'ruby',
             'SUNSET: its top, yellow', 'EMBER, CANDY', 'lime, AURORA', 'dark, CHROME', 'cyan, NEON', 'PLASMA: its top, magenta')
    lines = [f'    {{0x{a:04X}, 0x{b:04X}, 0x{c:04X}}},     /* {n} */' for (a, b, c), n in zip(rows, names)]
    TINT_H.write_text('/* Built by tools/dev/make_freq_colors.py from freq_palette (freq/digits.c): the ICOM meters past S9 follow\n'
                      ' * the VFO\'s digit colour.  Per entry: figures, lit, unlit. */\n'
                      '#define TINT_OF(s) ((s) == 30 ? 9 : (s) == 31 ? 12 : (s) == 20 ? 15 : (s) < 20 ? (s) % 10 : 10 + ((s) - 20) % 5)      /* freq.h COLOR_OF, but PLASMA a row of its own */\n'
                      'static const u16 TINT[16][3] = {\n' + '\n'.join(lines) + '\n};\n')
    return rows


def write(path, name, desc, runs, fmt):
    p = {'name': name, 'description': desc + ' Built by tools/dev/make_freq_colors.py.',
         'runs': [[fmt % a, o.hex(), n.hex()] for a, o, n in runs]}
    path.write_text(json.dumps(p, indent=1) + '\n')


if __name__ == '__main__':
    tint_table()
    if sys.argv[1:] == ['--tint']: sys.exit(print(f'wrote {TINT_H.relative_to(ROOT)}'))
    d, n, x = display()
    write(ROOT / 'patches/kn0me/display/030_freq_colors.json', 'FREQUENCY COLOR: ten colours and their gradients (DISPLAY)',
          'The big digits are drawn by our own routine (integer arithmetic, one shade per row), and the D-COLOR dialog is a '
          'bigger box with ten solid colours and ten gradients. Colour code 7 means: the setting is in frame data 0x87.', d, '0x%X')
    m, k = main_()
    write(ROOT / 'patches/kn0me/main/020_freq_colors.json', 'FREQUENCY COLOR: ten colours and their gradients (MAIN)',
          'Setting 0x5008 takes 0-19 from touch widgets and the selector knob. 3 and 4 (teal, grey) go out as colour codes 5 '
          'and 6, 5-19 as code 7 with the setting in frame data 0x87; any other unknown value is blue, as stock.', m, '0x%08X')
    print(f'DISPLAY {len(d)} runs, {n} of {HOLE_END - BLOB} bytes at 0x{BLOB:X}, {x[0]} of {MORE_END - MORE} at 0x{MORE:X}, {x[1]} of {AF_END - AF} at 0x{AF:X}; MAIN {len(m)} runs, {k} bytes at 0x{STUB:X}')
