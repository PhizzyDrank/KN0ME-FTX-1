"""The padlock that takes the FUNC knob's function name in the status bar while LOCK is on: white, filled, a keyhole cut out.  Drawn 8x and scaled down; written as
16 levels of coverage to patches/kn0me/display/src/lock_icon.h, blended onto the bar by rd_status.c.

    .venv/bin/python tools/dev/make_lock_icon.py
"""
import pathlib
import numpy as np
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / 'patches/kn0me/display/src/lock_icon.h'
H, S = 18, 8


def padlock():
    W = int(H * 0.8) * S; h = H * S; im = Image.new('L', (W, h), 0); d = ImageDraw.Draw(im)
    t = int(2.2 * S)
    by0, by1 = int(h * 0.45), h - 1
    sw = int(W * 0.62); sx0 = (W - sw) // 2
    d.arc((sx0, 0, sx0 + sw, int(h * 0.62)), 180, 360, fill=255, width=t)
    d.rectangle((sx0, int(h * 0.31), sx0 + t, by0 + t), fill=255); d.rectangle((sx0 + sw - t, int(h * 0.31), sx0 + sw, by0 + t), fill=255)
    d.rounded_rectangle((0, by0, W - 1, by1), radius=int(2 * S), fill=255)
    cx, cy = W // 2, by0 + (by1 - by0) * 0.42; r = 1.7 * S
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=0); d.rectangle((cx - 0.8 * S, cy, cx + 0.8 * S, cy + 3.6 * S), fill=0)
    return np.asarray(im.resize((W // S, h // S), Image.LANCZOS))


a = (padlock().astype(int) * 15 + 127) // 255
h, w = a.shape
rows = ',\n'.join('    {' + ','.join('%d' % v for v in r) + '}' for r in a)
OUT.write_text(f'/* the LOCK padlock, {w} x {h}, coverage 0-15: tools/dev/make_lock_icon.py */\n#define LOCK_W {w}\n#define LOCK_H {h}\n'
               f'static const unsigned char LOCK_ICON[LOCK_H][LOCK_W] = {{\n{rows}\n}};\n')
print(f'{w} x {h} -> {OUT.relative_to(ROOT)}')
