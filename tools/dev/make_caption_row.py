#!/usr/bin/env python3
"""Build patches/kn0me/display/060_caption_row.json: the scope's caption row, new letters.

Yaesu's routine at image 0x2511C draws the row from 24 sprites: PROC, KEYER, MONI, BK-IN (FRAME(0x21) bits 5, 4, 3, 2),
the scope mode (CENTER, CURSOR, FIX), the sweep speed (FINE1-3, FAST1-2, STOP), "SPAN" and the span (1 kHz-1000 kHz).
They keep their descriptors, boxes and places; only the letters change: upright Roboto (emulator/ftx1vm/fonts, OFL),
as the approved mockups: white for what is on and for values, grey for the scope
mode and the SPAN caption, the soft keys' amber for STOP; PROC, KEYER, MONI and BK-IN, drawn packed by bands.c, white as
FINE 3.  Each new picture is written into the old one's own run
and pixel arrays (it needs no more of either), so the patch takes no new room and the stock code draws it as before.

    .venv/bin/python tools/dev/make_caption_row.py [--sheet FILE] [--out FILE]
"""
import json, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
IMG = (ROOT / 'firmware/decoded/display_sq9pd_v5.bin').read_bytes()
FONT = ROOT / 'emulator/ftx1vm/fonts/Roboto-VF.ttf'
OUT = ROOT / 'patches/kn0me/display/060_caption_row.json'
BASE, K = 0x60400000, 16                               # K: oversampling
CAP, TOP, WEIGHT, WIDTH = 14, 3, 560, 80               # cap height in rows, its first row; Roboto's axes
WHITE, GREY, AMBER = (255, 255, 255), (156, 154, 173), (245, 150, 40)   # C_WHITE, C_GREY, C_AMB (look.h)
GLOW = 'glow'                                          # the header tags' amber glow (tools/redesign_finish.py: glow)

# descriptor (image address), text, colour, where in the box: Yaesu's boxes and places stay
LEFT, RIGHT = 'left', 'right'
SPRITES = [
    (0x604DCE60, 'PROC', WHITE, LEFT), (0x604DCE20, 'KEYER', WHITE, LEFT),            # Yaesu's x 65, 121; bands.c packs them
    (0x604DCE30, 'MONI', WHITE, LEFT), (0x604DCE00, 'BK-IN', WHITE, LEFT),            # Yaesu's x 188, 293
    (0x60594810, 'CENTER', GREY, LEFT), (0x60594F98, 'CURSOR', GREY, LEFT), (0x6059525C, 'FIX', GREY, LEFT),   # x 512
    (0x6069C8B8, 'FINE 1', WHITE, LEFT), (0x6069CD88, 'FINE 2', WHITE, LEFT), (0x6069D2D8, 'FINE 3', WHITE, LEFT),
    (0x6059909C, 'FAST 1', WHITE, LEFT), (0x60599604, 'FAST 2', WHITE, LEFT), (0x6059AC3C, 'STOP', AMBER, LEFT),  # x 592
    (0x604DCE90, 'SPAN', GREY, LEFT),                                                                  # x 662: its value's caption
    *((a, f'{v} kHz', WHITE, LEFT) for a, v in zip(                                                  # x 718
        (0x605969D4, 0x60597AF0, 0x60598BB8, 0x605965F0, 0x6059768C, 0x60598770, 0x605960BC, 0x605970D8, 0x605981D8, 0x60595A38),
        (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000))),
]
# a picture that needs more runs or pixels than the old one had goes here: blank in SQ9PD V5, between the D-COLOR
# tables (tools/dev/make_freq_colors.py, up to 0x2AF5FC today) and the spot table (0x2B2000, tools/build_display_payload.py)
EXTRA, EXTRA_END = 0x2B1688, 0x2B1688                 # above it: M-ALL's panel (tools/redesign_finish.py PANEL_HOME)
PAD = 2                                                # from the box's edge
# The four indicators' boxes are Yaesu's condensed letters wide (MONI: 40 px); the routine clears each with its own
# "mov r3, #width" before drawing it, and the row is empty between them (KEYER ends at 178, MONI starts at 188, BK-IN
# at 293, the band tag at 367).  Those widths grow; the descriptor's w with them.
# The other three are cleared as wide as the first picture of their table (CENTER, FINE1, 1 kHz): all of a table grow
# alike, into the row's gaps (mode 512 to the speed at 592, speed to SPAN at 662, the span to the screen's edge).
GROUP_W = {**dict.fromkeys((0x60594810, 0x60594F98, 0x6059525C), 76),
           **dict.fromkeys((0x6069C8B8, 0x6069CD88, 0x6069D2D8, 0x6059909C, 0x60599604, 0x6059AC3C), 66),
           **dict.fromkeys((0x605969D4, 0x60597AF0, 0x60598BB8, 0x605965F0, 0x6059768C, 0x60598770, 0x605960BC,
                            0x605970D8, 0x605981D8, 0x60595A38), 80)}
WIDER = {0x604DCE60: (0x252B4, 54), 0x604DCE20: (0x252F0, 64), 0x604DCE30: (0x25278, 60), 0x604DCE00: (0x25240, 66),
         0x604DCE90: (0x253DC, 54)}                    # SPAN, to the span's box at 718


def font(size):
    f = ImageFont.truetype(str(FONT), size); f.set_variation_by_axes([WEIGHT, WIDTH]); return f


def cover(text, w, h, align):
    """coverage 0..1, h x w: capitals CAP rows high from row TOP"""
    f = font(1000); b = f.getbbox('H'); f = font(1000 * CAP * K / (b[3] - b[1]))
    top = f.getbbox('H')[1]; x0, _, x1, _ = f.getbbox(text)
    tw = (x1 - x0) / K
    if tw > w - PAD: raise SystemExit(f'{text!r} is {tw:.1f} px, its box {w}')
    left = PAD if align == LEFT else w - PAD - tw
    im = Image.new('L', (w * K, h * K))
    ImageDraw.Draw(im).text((round(left * K) - x0, TOP * K - top), text, font=f, fill=255)
    a = np.asarray(im).reshape(h, K, w, K).mean((1, 3)) / 255
    return np.round(a * 15) / 15


def finish():
    import importlib.util
    spec = importlib.util.spec_from_file_location('rf', ROOT / 'tools/redesign_finish.py')
    rf = importlib.util.module_from_spec(spec); spec.loader.exec_module(rf); return rf
def shades(pix): f = finish().shade; return [f(v) for v in pix]


def glow(text, w, h):
    """rgb565 values and alpha (0..255), h x w flattened: the header tags' glow (amber letters, soft amber light around
    them, no panel), left in the box at PAD"""
    rf = finish()
    size = 18                                          # as tall as the header's glow letters (18 rows, size = h)
    ww = int(np.ceil(rf.font(size).getlength(text) / rf.K)) + 4    # rf.font is K times larger
    W, H = ww * rf.K, 18 * rf.K
    im = Image.new('RGBA', (W, H))
    g = rf.text(W, H, text, size, rf.GLOW_AMB, 2).filter(ImageFilter.GaussianBlur(1.4 * rf.K)); im.alpha_composite(g); im.alpha_composite(g)
    im.alpha_composite(rf.text(W, H, text, size, rf.GLOW_INK, 2))
    pic = Image.new('RGBA', (w, h)); pic.alpha_composite(im.resize((ww, 18), Image.BOX), (PAD - 2, 0))
    a = np.asarray(pic).reshape(h * w, 4).astype(int)
    rgb = [rf.dith565(tuple(c * q[3] // 255 for c in q[:3]), i % w, i // w) for i, q in enumerate(a)]
    return np.array(rgb), a[:, 3], ww + PAD - 2


def rgb565(c, v):
    return round(c[0] * v * 31 / 255) << 11 | round(c[1] * v * 63 / 255) << 5 | round(c[2] * v * 31 / 255)


def descriptor(a):
    w, h, n, sp, px = struct.unpack_from('<HHIII', IMG, a - BASE)
    return w, h, n, sp - BASE, px - BASE, sum(struct.unpack_from('<HH', IMG, sp - BASE + 4 * i)[1] for i in range(n))


def runs_of(v, budget):
    """opaque runs over the flattened picture; gaps of black merged while there are more runs than budget"""
    on = np.concatenate([[0], v > 0, [0]]).astype(int)
    lo, hi = list(np.nonzero(np.diff(on) == 1)[0]), list(np.nonzero(np.diff(on) == -1)[0])
    rs = [[s, e] for s, e in zip(lo, hi)]
    while len(rs) > budget:                            # merge the smallest gap: it draws black over the row's black
        g = min(range(len(rs) - 1), key=lambda i: rs[i + 1][0] - rs[i][1])
        rs[g][1] = rs.pop(g + 1)[1]
    return rs


def main():
    global OUT
    if '--out' in sys.argv: OUT = Path(sys.argv[sys.argv.index('--out') + 1]).resolve()
    out, sheet, used, extra = [], [], [], EXTRA
    for a, text, colour, align in SPRITES:
        w, h, n, sp, px, tot = descriptor(a)
        if a in WIDER:
            at, w = WIDER[a]
            old = IMG[at:at + 4]; assert old[1:] == bytes.fromhex('30a0e3') and old[0] < w, old.hex()   # mov r3, #old
            out.append([f'0x{at:X}', old[:1].hex(), bytes([w]).hex()])
        w = GROUP_W.get(a, w)
        if colour == GLOW:                             # the faintest light goes first until it fits the old arrays
            val, alpha, _ = glow(text, w, h)
            for cut in range(8, 256, 4):
                flat = np.where(alpha >= cut, 1, 0); rs = runs_of(flat, 10 ** 6)
                if len(rs) <= n and sum(e - s for s, e in rs) <= tot: break
            pix = [int(val[i]) if alpha[i] >= cut else 0 for s, e in rs for i in range(s, e)]
        else:
            cov = cover(text, w, h, align)
            for cut in range(4):                       # its faintest edge goes first until it fits the old arrays (MONI: 1 or 2 of 15)
                flat = np.where(cov.flatten() * 15 > cut + .5, cov.flatten(), 0) if cut else cov.flatten(); rs = runs_of(flat, n)
                if sum(e - s for s, e in rs) <= tot: break
            pix = [rgb565(colour, flat[i]) for s, e in rs for i in range(s, e)]
        if colour in (GLOW, AMBER): pix = shades(pix)  # they follow T-COLOR (tools/redesign_finish.py: shades)
        sp_b = b''.join(struct.pack('<HH', s, e - s) for s, e in rs); px_b = struct.pack(f'<{len(pix)}H', *pix)
        if len(rs) <= n and len(pix) <= tot:           # in the old picture's own arrays
            new_sp, new_px = sp_b + IMG[sp + 4 * len(rs):sp + 4 * n], px_b + IMG[px + 2 * len(pix):px + 2 * tot]
            new_d = struct.pack('<HHI', w, h, len(rs)); where = 'own'
        else:                                          # too big for them: in the blank room below the spot table
            sp, px = extra, extra + len(sp_b); extra = (px + len(px_b) + 3) & ~3
            assert extra <= EXTRA_END and IMG[sp:extra] == b'\xff' * (extra - sp), hex(extra)
            new_sp, new_px = sp_b, px_b; where = f'0x{sp:X}'
            new_d = struct.pack('<HHIII', w, h, len(rs), sp + BASE, px + BASE)
        used.append((text, len(rs), n, len(pix), tot, where))
        for off, new in ((a - BASE, new_d), (sp, new_sp), (px, new_px)):
            old = IMG[off:off + len(new)]
            i = 0                                      # one run per changed stretch
            while i < len(new):
                if old[i] == new[i]: i += 1; continue
                j = i
                while j < len(new) and (old[j] != new[j] or old[j:j + 8] != new[j:j + 8]): j += 1
                out.append([f'0x{off + i:X}', old[i:j].hex(), new[i:j].hex()])
                i = j
        sheet.append((text, w, h, rs, pix))
    OUT.write_text(json.dumps({
        'name': 'Caption row letters (DISPLAY)',
        'description': "The scope caption row's 24 sprites (PROC, KEYER, MONI, BK-IN, scope mode, sweep speed, SPAN and the span) "
                       'redrawn in upright Roboto: white for PROC, KEYER, MONI, BK-IN and for values, grey for the scope '
                       "mode and SPAN, amber for STOP. Same descriptors, boxes and places; each picture written into the old one's own arrays. "
                       'Built by tools/dev/make_caption_row.py.',
        'runs': out}, indent=1) + '\n')
    speeds()
    for t, r, n, p, tot, wh in used: print(f'{t:8} runs {r:3}/{n:3}  pixels {p:4}/{tot:4}  {wh}')
    print(f'{len(out)} runs -> {OUT}')
    if '--sheet' in sys.argv: contact(sheet, sys.argv[sys.argv.index('--sheet') + 1])


def speeds():
    """FAST 3 and FAST 4, which Yaesu has not (speed.c): pictures of our own, as FAST 1's"""
    out = ['/* FAST 3 and FAST 4 for the row above the scope.  Built by tools/dev/make_caption_row.py. */',
           'typedef struct { u16 w, h; u32 n; const u16 *runs, *pixels; } speed_pic;']
    for k in '34':
        w, h, *_ = descriptor(0x6059909C); w = GROUP_W[0x6059909C]; cov = cover('FAST ' + k, w, h, LEFT).flatten(); rs = runs_of(cov, 10 ** 6)
        a = [v for s, e in rs for v in (s, e - s)]; px = [rgb565(WHITE, cov[i]) for s, e in rs for i in range(s, e)]
        lst = lambda v: '\n'.join('    ' + ', '.join('0x%X' % x for x in v[i:i + 24]) + ',' for i in range(0, len(v), 24))
        sec = '__attribute__((section(".light.rodata")))'
        out += [f'static const u16 fast{k}_runs[] {sec} = {{\n{lst(a)}\n}};', f'static const u16 fast{k}_px[] {sec} = {{\n{lst(px)}\n}};',
                f'static const speed_pic speed_fast{k} {sec} = {{ {w}, {h}, {len(rs)}, fast{k}_runs, fast{k}_px }};']
    (ROOT / 'patches/kn0me/display/src/speed_sprites.h').write_text('\n'.join(out) + '\n')


def contact(sheet, path):
    rows = []
    for text, w, h, rs, pix in sheet:
        v = np.zeros(w * h, np.int64); k = 0
        for s, e in rs: v[s:e] = pix[k:k + e - s]; k += e - s
        v = v.reshape(h, w)
        rows.append(np.stack([(v >> 11) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31], -1).astype(np.uint8))
    W = max(r.shape[1] for r in rows) + 8
    im = np.zeros((sum(r.shape[0] + 4 for r in rows), W, 3), np.uint8); y = 0
    for r in rows: im[y:y + r.shape[0], 4:4 + r.shape[1]] = r; y += r.shape[0] + 4
    Image.fromarray(im).resize((W * 4, im.shape[0] * 4), Image.NEAREST).save(path)


if __name__ == '__main__':
    main()
