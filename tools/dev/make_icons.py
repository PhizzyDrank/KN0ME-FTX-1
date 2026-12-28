#!/usr/bin/env python3
"""The indicators' icons: PROC, KEYER, MONI, BK-IN above the scope, NB, DNR beside the mode key, the same six in
FUNC's rows, and the APRS beacon, +- and the tone modes.  Drawn here as outlines at the size they have on the radio, 16 rows, 16 samples a pixel each way, and written as 4-bit coverage to src/icons.h.

    .venv/bin/python tools/dev/make_icons.py [--sheet FILE]"""
import math, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'patches/kn0me/display/src/icons.h'
K, H = 16, 16


class A:
    def __init__(s, w): s.w = w; s.im = Image.new('L', (w * K, H * K)); s.d = ImageDraw.Draw(s.im)
    def line(s, t, *p):
        q = [(x * K, y * K) for x, y in p]; s.d.line(q, fill=255, width=round(t * K), joint='curve')
        for x, y in (q[0], q[-1]): r = t * K / 2; s.d.ellipse((x - r, y - r, x + r, y + r), fill=255)
        return s
    def rect(s, x, y, X, Y, k=0): s.d.rounded_rectangle((x * K, y * K, X * K - 1, Y * K - 1), k * K, fill=255); return s
    def disc(s, cx, cy, r): s.d.ellipse(((cx - r) * K, (cy - r) * K, (cx + r) * K, (cy + r) * K), fill=255); return s
    def arc(s, cx, cy, r, a, b, t): s.d.arc(((cx - r) * K, (cy - r) * K, (cx + r) * K, (cy + r) * K), a, b, fill=255, width=round(t * K)); return s
    def poly(s, *p): s.d.polygon([(x * K, y * K) for x, y in p], fill=255); return s
    def out(s): return np.round(np.asarray(s.im, float).reshape(H, K, s.w, K).mean((1, 3)) / 17).astype(int)


def proc():                                               # a microphone, more of it
    return A(20).rect(2, 1, 7, 9, 2.5).arc(4.5, 6.5, 4.4, 0, 180, 1.5).rect(3.8, 10.5, 5.2, 13.5).rect(1.5, 13, 7.5, 14.5) \
        .rect(11.5, 6.9, 19.5, 9.1).rect(14.4, 4, 16.6, 12).out()
def keyer(): return A(25).rect(0, 6, 8, 10, 1).disc(12.5, 8, 2.1).rect(17, 6, 25, 10, 1).out()          # dash dot dash
def moni(): return A(17).arc(8.5, 8.5, 7, 180, 360, 1.7).rect(0.7, 8, 5, 14.5, 1.2).rect(12, 8, 16.3, 14.5, 1.2).out()      # headphones
def bkin():                                               # out and in
    return A(17).poly((4.5, 1), (9, 6), (0, 6)).rect(3.5, 5.5, 5.5, 14.5).poly((12.5, 15), (8, 10), (17, 10)).rect(11.5, 1.5, 13.5, 10.5).out()
def glint(a, cx, cy, r, gap):                             # four points with hollow sides, its middle on a pixel's middle; `gap` clear round it
    def pts(r):
        t = [(0, -r), (r, 0), (0, r), (-r, 0), (0, -r)]
        return [((cx + (1 - i / 12) ** 2 * x + (i / 12) ** 2 * X) * K, (cy + (1 - i / 12) ** 2 * y + (i / 12) ** 2 * Y) * K) for (x, y), (X, Y) in zip(t, t[1:]) for i in range(12)]
    a.d.polygon(pts(r + gap * 2.2), fill=0); a.d.ellipse(((cx - gap - 1) * K, (cy - gap - 1) * K, (cx + gap + 1) * K, (cy + gap + 1) * K), fill=0)
    a.d.polygon(pts(r), fill=255); return a.rect(cx - .5, cy - r + 1, cx + .5, cy + r - 1).rect(cx - r + 1, cy - .5, cx + r - 1, cy + .5)
def nb():                                                 # a bolt, struck through
    a = A(16).poly((10, .4), (2.8, 9.1), (7, 9.1), (5.2, 15.6), (13, 6.5), (8.6, 6.5))
    a.d.line([(1 * K, 2.4 * K), (15 * K, 13.6 * K)], fill=0, width=round(4.8 * K)); return a.line(1.9, (1.4, 2.7), (14.6, 13.3)).out()
def dnr():                                                # a clean wave, a glint on its crest: polished
    a = A(22).line(2, *[(1 + t / 40 * 20, 9.2 - 5.2 * math.sin(t / 40 * 2 * math.pi)) for t in range(41)]); return glint(a, 6.5, 4.5, 4.5, 1.2).out()
# the tone modes
def fork(a): return a.line(1.5, (1, 1.5), (1, 7)).line(1.5, (7, 1.5), (7, 7)).arc(4, 6.8, 3.75, 0, 180, 1.5).rect(3.2, 10, 4.8, 15, .5)      # a tuning fork: a tone
def lock(a, x): return a.rect(x, 7.5, x + 9, 15, 1.2).arc(x + 4.5, 5, 3.2, 180, 360, 1.5).rect(x + 1.3, 5, x + 2.8, 8).rect(x + 6.2, 5, x + 7.7, 8)
def enc(): return fork(A(18)).poly((14, 2), (17.5, 7), (10.5, 7)).rect(13.1, 6.5, 14.9, 14).out()        # the tone goes out
def tsq(): return lock(fork(A(20)), 10.5).out()                                                          # the tone opens it
def dcs(): return lock(A(27).line(1.6, (.8, 12.5), (.8, 3.5), (4, 3.5), (4, 12.5), (7, 12.5), (7, 3.5), (12, 3.5), (12, 12.5), (14.5, 12.5)), 17.5).out()     # the code opens it
def pr(): return A(20).rect(0, 5.5, 4, 10.5, .6).poly((2.5, 8), (8.5, 1.8), (8.5, 14.2)).line(1.7, (12.5, 5), (19, 11.5)).line(1.7, (19, 5), (12.5, 11.5)).out()      # muted while the idle tone is there
def rtn(): return fork(A(24)).rect(10.5, 7.5, 19.5, 15, 1.2).arc(20.2, 5.2, 2.9, 180, 360, 1.5).rect(16.55, 5, 18.05, 8).out()       # open when the tone stops
def beacon(auto):                                         # APRS beacon: AUTO two waves, SMART one (Yaesu's ring with and without a dot)
    a = A(19 if auto else 13); c = 9.5 if auto else 6.5; a.disc(c, 6, 2).rect(c - .8, 7, c + .8, 15)
    for r in (5, 8.2) if auto else (5,): a.arc(c, 6, r, 140, 220, 1.5).arc(c, 6, r, -40, 40, 1.5)
    return a.out()
def pm(): return A(8).rect(0, 4, 8, 6).rect(3, 1, 5, 9).rect(0, 11, 8, 13).out()


ICONS = [('IC_PROC', proc()), ('IC_KEYER', keyer()), ('IC_MONI', moni()), ('IC_BKIN', bkin()), ('IC_NB', nb()), ('IC_DNR', dnr()),
         ('IC_AUTO', beacon(True)), ('IC_SMART', beacon(False)), ('IC_PM', pm()),
         ('IC_ENC', enc()), ('IC_TSQ', tsq()), ('IC_DCS', dcs()), ('IC_PR', pr()), ('IC_RTN', rtn())]      # the last five in the tag byte's order


def main():
    px, rows = [], []
    for n, a in ICONS:
        rows.append(f'{{{len(px) // 2}, {a.shape[1]}}}')
        v = [int(x) for x in a.ravel()]; v += [0] * (len(v) & 1)
        px += v
    data = [px[i] | px[i + 1] << 4 for i in range(0, len(px), 2)]
    OUT.write_text('/* Generated by tools/dev/make_icons.py: do not edit.  4-bit coverage, 16 rows, two pixels a byte, the left one low. */\n'
                   f'enum {{ {", ".join(n for n, _ in ICONS)}, IC_NONE }};\n'
                   f'static const struct {{ u16 at; u8 w; }} IC[] = {{{", ".join(rows)}}};\n'
                   f'static const u8 IC_PX[{len(data)}] = {{\n' + '\n'.join('    ' + ', '.join(map(str, data[i:i + 32])) + ',' for i in range(0, len(data), 32)) + '\n};\n')
    print(f'wrote {OUT.relative_to(ROOT)}: {len(ICONS)} icons, {len(data)} bytes')
    if '--sheet' in sys.argv:
        im = Image.new('L', (sum(a.shape[1] + 8 for _, a in ICONS), 24)); x = 4
        for _, a in ICONS: im.paste(Image.fromarray((a * 17).astype('u1')), (x, 4)); x += a.shape[1] + 8
        im.save(sys.argv[sys.argv.index('--sheet') + 1])


if __name__ == '__main__': main()
