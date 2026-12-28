"""What the boxes beside the mode key and the row above the scope must look like, worked out apart from the firmware's C (src/strip.c, bands.c): 565 pictures."""
import re, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / 'tools/dev'))
from make_icons import ICONS                             # noqa: E402
IC = {n[3:]: np.array(a) for n, a in ICONS}
TB = (ROOT / 'patches/kn0me/display/src/bands_table.h').read_text()
PX = [int(x) for x in re.search(r'TF_PX\[\d*\] = \{(.*?)\}', TB, re.S)[1].replace('\n', ' ').split(',') if x.strip()]
TF = {c: tuple(map(int, v.split(','))) for c, v in re.findall(r"\{'(.)', ([\d, -]+)\}", TB)}      # w, advance, x offset, place
rgb = lambda c: (c >> 11, c >> 5 & 63, c & 31)
c565 = lambda r, g, b: r >> 3 << 11 | g >> 2 << 5 | b >> 3
def face(w, h, seam):                                    # rounded: 0 where the screen shows
    im = np.zeros((h, w), int)
    for i in range(h):
        k = i * 256 // (h - 1); n = {0: 2, h - 1: 2, 1: 1, h - 2: 1}.get(i, 0)
        im[i, n:w - 1 if seam else w - n] = c565(92, 96, 106) if i == 1 else c565(56 - (38 * k >> 8), 58 - (39 * k >> 8), 65 - (43 * k >> 8))
    if seam: im[:, -1] = 0x0821
    return im
def lay(im, x, y, cov, c):
    for (j, i), a in np.ndenumerate(cov):
        if a:
            b = rgb(im[y + j, x + i]); v = [(p * a + q * (15 - a)) // 15 for p, q in zip(rgb(c), b)]
            im[y + j, x + i] = v[0] << 11 | v[1] << 5 | v[2]
def text_w(s): return sum(TF[c][1] if c in TF else 5 for c in s)
def text(im, x, y, s, c):
    for ch in s:
        if ch not in TF: x += 5; continue
        w, adv, xo, at = TF[ch]; cov = np.array([PX[(at * 1) + (i >> 1)] >> (4 if i & 1 else 0) & 15 for i in range(15 * w)]).reshape(15, w)
        lay(im, x + xo, y + 2, cov, c); x += adv
    return x
MODE = (None, IC['ENC'], IC['TSQ'], IC['DCS'], IC['PR'], IC['RTN'], 'A12', 'A96')
def header(tags, room=10 ** 6, lv=0):                    # NB / DNR's box and the tone's, 22 rows; lv: NB's level | DNR's << 4; no room: the levels go, then the tone
    num = lambda v: [(str(v), 3)] if v else []           # its level, 3 px after an icon; two things in a box stand 8 px apart
    noise = [q for n, b, v in (('NB', 0x40, lv & 15), ('DNR', 0x80, lv >> 4)) if tags & b for q in [(IC[n], 8), *num(v)]]
    bcn = tags >> 4 & 3; tone = [(IC['AUTO' if bcn == 1 else 'SMART'], 8)] if bcn in (1, 2) else []
    if tags & 7: tone.append((MODE[tags & 7], 8))
    if tags & 8: tone.append((IC['PM'], 8))
    out = []
    for parts in (noise, tone):
        if not parts: out.append(np.zeros((22, 0), int)); continue
        W = [text_w(p) if isinstance(p, str) else p.shape[1] for p, _ in parts]; im = face(sum(W) + sum(g for _, g in parts[1:]) + 11, 22, True); x = 5
        for i, ((p, g), w) in enumerate(zip(parts, W)):
            if i: x += g
            text(im, x, 1, p, 0xFFFF) if isinstance(p, str) else lay(im, x, 3, p, 0xFFFF)
            x += w
        out.append(im)
    n, t = out
    if lv and n.shape[1] + t.shape[1] > room: return header(tags, room)
    if n.shape[1] + t.shape[1] > room: t = t[:, :0]
    return np.concatenate([n[:, :0] if n.shape[1] > room else n, t], 1)
def caption(bits, clar=0, ofs=0, amber=0xFC00, lv=(0, 0, 0)):          # above the scope, from x 4, 19 rows: the icons, CLAR, plain on black
    im = np.zeros((19, 400), int); x = 0
    for n, b in (('PROC', 0x20), ('KEYER', 0x10), ('MONI', 8), ('BKIN', 4)):
        if not bits & b: continue
        lay(im, x, 2, IC[n], 0xFFFF); x += IC[n].shape[1]; v = 0 if clar or n == 'BKIN' else lv[('PROC', 'KEYER', 'MONI').index(n)]
        if v: x = text(im, x + 3, 0, str(v), 0xFFFF)
        x += 9
    if x: x += 3
    if clar: text(im, text(im, x, 0, ('', 'CLAR RX', 'CLAR TX', 'CLAR RXTX')[clar], 0xAD55) + 6, 0, (f'{ofs:+d}' if ofs else '0') + ' Hz', amber)
    return im
