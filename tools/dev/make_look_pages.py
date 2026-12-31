#!/usr/bin/env python3
"""DISPLAY's tables of the LOOK and CUSTOMIZE pages (src/look_pages.h).

    .venv/bin/python -P tools/dev/make_look_pages.py              # names, places' codes, accents: from tools/light/looks.py
    .venv/bin/python -P tools/dev/make_look_pages.py --art PNG    # and src/look_art.h, the small home screens' digits and trace, from a
                                                                    capture of the single layout on 14.250.000 on the background MIDNIGHT with a signal
"""
import sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]; SRC = ROOT / 'patches/kn0me/display/src'
sys.path[:0] = [str(ROOT / 'tools/light'), str(ROOT / 'tools/dev')]
import looks, make_main_look as M
RINGS = [(60,90,255),(40,220,60),(240,240,240),(0,0,0),(255,40,30),(0,220,230),(255,225,0),(255,40,220),(80,170,255),(90,245,170),(255,120,180),(180,150,255),(255,230,235),(255,190,110),(190,230,255)]
RING_NAMES = ['BLUE','GREEN','WHITE','NONE','RED','CYAN','YELLOW','MAGENTA','SKY','MINT','PINK','LAVENDER','PEARL','WARM','ICE']
SWATCH = dict(ORANGE=(255,130,0), RED=(255,48,40), YELLOW=(255,214,0), LIME=(150,255,40), GREEN=(30,220,90), TEAL=(0,190,175), SKY=(0,190,255), BLUE=(90,100,255), VIOLET=(180,90,255), WHITE=(245,245,245))
q = lambda c: (c[0] >> 3) << 11 | (c[1] >> 2) << 5 | c[2] >> 3
S = lambda v: '{' + ','.join(f'"{x}"' for x in v) + '}'
def main():
    L = ['/* Built by tools/dev/make_look_pages.py: do not edit. */', f'#define LP_W 0x{0x1000 + M.W:X}      /* touch codes: + the place on CUSTOMIZE, + {M.PLACES} the looks, + {M.CODES - 1} CUSTOMIZE itself */',
         f'#define LP_LOOKS {len(looks.LOOKS)}', f'#define LP_GROUNDS {len(looks.GROUNDS)}', f'#define LP_ACCENTS {len(looks.ACCENTS)}', f'#define LP_PLACES {M.PLACES}', f'#define LP_CELL0 {M.C_CELL}      /* CUSTOMIZE: the first cell, DEFAULT; then BACK */', f'#define LP_DEF {M.C_DEF}',
         f'static const char LN_LOOK[][12] LDATA = {S(x[0] for x in looks.LOOKS)};', f'static const char LN_GROUND[][12] LDATA = {S(looks.GROUNDS)};',
         f'static const char LN_CELL[][12] LDATA = {S(looks.CELLS)};', f'static const char LN_RING[][12] LDATA = {S(RING_NAMES)};',
         'static const char LN_METER[][12] LDATA = {"NEEDLE","LED","ARC","DIGITS"};',
         'static const u16 LP_RING[] LDATA = {' + ','.join(f'0x{q(c):04X}' for c in RINGS) + '};      /* 3 NONE: an empty ring */',
         'static const u16 LP_SWATCH[] LDATA = {' + ','.join(f'0x{q(SWATCH[n]):04X}' for n, *_ in looks.ACCENTS) + '};',
         'static const u8 LP_ACC[][2][4] LDATA = {' + ','.join('{{%s},{%s}}' % (','.join(map(str, d)), ','.join(map(str, l))) for _n, d, l in looks.ACCENTS) + '};      /* F, T, D, A: dark ground, light ground */']
    (SRC / 'look_pages.h').write_text('\n'.join(L) + '\n')
    if '--art' in sys.argv: art(sys.argv[sys.argv.index('--art') + 1])
def art(path):
    import numpy as np
    from PIL import Image
    a = np.asarray(Image.open(path).convert('RGB')).astype(int)
    d, bg = a[64:146, 390:686], a[64:146, 330:331]; al = np.clip(np.abs(d - bg).sum(2) / 140., 0, 1)
    m = np.asarray(Image.fromarray((al * 255).astype('uint8')).resize((100, 28), Image.LANCZOS)).astype(int) * 15 // 255
    t = a[262:317, 306:494].max(2); t = [max((55 - y for y in range(55) if (t[y:, x] > 90).mean() > .8), default=1) for x in range(188)]
    top = max(t); t = [max(1, round(v * 27 / top)) for v in t]
    r = np.hypot(*np.mgrid[-9:10, -9:10]); cov = lambda v: (np.clip(v, 0, 1) * 15).round().astype(int)
    disc, ring = cov(9.5 - r), np.minimum(cov(6.5 - r), cov(r - 3.2))
    P = lambda name, v: f'static const u8 {name}[] LDATA = {{\n' + '\n'.join('    ' + ''.join(f'{x},' for x in v[i:i + 40]) for i in range(0, len(v), 40)) + '\n};'
    nib = lambda z: [int(z[i]) << 4 | int(z[i + 1]) for i in range(0, len(z), 2)]
    (SRC / 'look_art.h').write_text('/* Built by tools/dev/make_look_pages.py --art: do not edit.  The small home screens: digits 100 x 28 (16 levels, two a byte), the trace\'s height by column,\n'
        ' * a ring and the disc under it, 19 x 19 */\n' + '\n'.join([P('LA_DIGITS', nib(m.ravel())), P('LA_TRACE', t), P('LA_RING', (disc * 16 + ring).ravel().tolist())]) + '\n')
    print('trace', min(t), max(t), sorted(t)[94])
main()
