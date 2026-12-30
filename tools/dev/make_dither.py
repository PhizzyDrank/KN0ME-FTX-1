"""Build patches/kn0me/display/050_dither.json: Yaesu's banded gradient pictures, dithered.

    .venv/bin/python tools/dev/make_dither.py            # the patch
    .venv/bin/python tools/dev/make_dither.py --sheet    # and build/dither_sheet.png: every picture it changes, before / after

The screen is RGB565: 32 shades of grey.  Yaesu stored its key and box pictures already cut to those
shades, so a slope from light to dark is a stack of flat stripes, one shade each, 2-3 rows tall.  Here,
once, at build time, each such stretch is rebuilt as the smooth slope through the middle of its stripes
and put back into RGB565 with a 4x4 ordered dither.  Same picture, same size, same format, drawn by
Yaesu's own sprite routine: no cost on the radio.

What counts as a stretch, per colour channel and column: at least MIN_LEN rows in which the value only
ever moves one level at a time and in one direction, through at least 3 levels, with stripes 1.5 rows
tall or more on average.  Outlines, text, icons and anything that already changes every row stay as
they are, byte for byte.  A picture is touched only if such stretches make up FRACTION of it, and only
boxes MIN_W wide or more: in icons (APRS symbols, check boxes) the shading is part of the drawing.  Strips one
pixel wide, which the stock code stamps column by column (the soft-key bar), get a dither by rows only (STRIP).
"""
import json, pathlib, struct, sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / 'firmware/decoded/display_sq9pd_v5.bin'
OUT = ROOT / 'patches/kn0me/display/050_dither.json'
B = 0x60400000
HEADER_END = 0x2B40                  # the boot header is never touched (recovery key scan)
MIN_LEN, MIN_LEVELS, MIN_STRIPE, FRACTION, MIN_PIXELS, MIN_W = 10, 3, 1.5, 0.25, 200, 60
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0 + 1 / 32   # thresholds 1/32 .. 31/32
STRIP = np.array([0, 4, 2, 6, 1, 5, 3, 7]) / 8.0 + 1 / 16    # one pixel wide, stamped across the screen (the soft-key bar): rows only
TOPS = (31, 63, 31)
# Pictures also made darker, by this factor.  The live spectrum is drawn first and the
# picture only onto black (0x24868), so the spectrum keeps its own shades.
DIM = {'0xD95CC': 0.5}               # the filter window's ramp: one column, stamped across the passband

img = SRC.read_bytes()
E = B + len(img)


def descriptor(d):
    """{w, h, runs, pixels} at image offset d: (w, h, runs array, pixel offset, pixel count), or None"""
    w, h, n, runs, pix = struct.unpack_from('<HHIII', img, d)
    if not (1 <= w <= 800 and 1 <= h <= 480 and 0 < n <= w * h and B <= runs < E and B <= pix < E and runs % 2 == 0 and pix % 2 == 0):
        return None
    if runs - B + 4 * n > len(img): return None
    rs = np.frombuffer(img, '<u2', 2 * n, runs - B).reshape(-1, 2).astype(np.int64)
    if (rs[:, 0] + rs[:, 1] > w * h).any() or (np.diff(rs[:, 0]) <= 0).any(): return None
    tot = int(rs[:, 1].sum())
    if tot == 0 or pix - B + 2 * tot > len(img): return None
    return w, h, rs, pix - B, tot


def picture(w, h, rs, off, tot):
    """(h, w) array of RGB565 values, -1 where transparent; and the flat index of each stored pixel"""
    a = np.full(h * w, -1, np.int64)
    idx = np.concatenate([np.arange(s, s + l) for s, l in rs])
    a[idx] = np.frombuffer(img, '<u2', tot, off)
    return a.reshape(h, w), idx


def stretches(v):
    """[(start, end)] of banded one-level-at-a-time runs in column v (-1 = transparent)"""
    out, n, i = [], len(v), 0
    while i < n:
        if v[i] < 0: i += 1; continue
        j, sign = i, 0
        while j + 1 < n and v[j + 1] >= 0:
            d = int(v[j + 1] - v[j])
            if abs(d) > 1 or (d and sign and d != sign): break
            if d: sign = d
            j += 1
        seg = v[i:j + 1]; levels = len(set(seg.tolist()))
        if j - i + 1 >= MIN_LEN and levels >= MIN_LEVELS and (j - i + 1) / levels >= MIN_STRIPE:
            out.append((i, j + 1))
        turn = j + 1 < n and v[j + 1] >= 0 and abs(int(v[j + 1] - v[j])) == 1     # it turned (a highlight, then the slope down):
        k = j
        while turn and k > i and v[k - 1] == v[j]: k -= 1                          # the next one starts with this last stripe
        nxt = k if turn and k > i else j + 1
        if out and nxt < out[-1][1]: out[-1] = (out[-1][0], nxt)                    # stripes belong to one slope only
        i = nxt if nxt > i else i + 1
    return out


def smooth(seg):
    """float levels: straight lines through the middles of the stripes"""
    cs, vs, k = [], [], 0
    while k < len(seg):
        m = k
        while m + 1 < len(seg) and seg[m + 1] == seg[k]: m += 1
        cs.append((k + m) / 2); vs.append(float(seg[k])); k = m + 1
    x = np.arange(len(seg), dtype=float)
    return np.interp(x, cs, vs)                              # past the first and last middles: flat, never beyond Yaesu's own range


def dither(a, k=1.0):
    """the dithered picture (same shape), each channel times k, and the share of opaque pixels that are in banded stretches"""
    h, w = a.shape
    yy, xx = np.mgrid[0:h, 0:w]; t = STRIP[yy % 8] if w == 1 else BAYER[yy % 4, xx % 4]
    ch = [(a >> 11) & 31, (a >> 5) & 63, a & 31]
    out, ramp = [np.floor(c * k + .5).astype(np.int64) for c in ch], np.zeros(a.shape, bool)
    for c, o, top in zip(ch, out, TOPS):
        cc = np.where(a < 0, -1, c)
        for x in range(w):
            for s, e in stretches(cc[:, x]):
                f = smooth(cc[s:e, x])
                o[s:e, x] = np.clip(np.floor(f * k + t[s:e, x]), 0, top)
                ramp[s:e, x] = True
    new = (out[0] << 11) | (out[1] << 5) | out[2]
    new[a < 0] = -1
    op = (a >= 0).sum()
    return new, ramp.sum() / op if op else 0, int(ramp.sum())


# Blocks the stock code copies raw, with no descriptor (image 0x6247C: pixels row by row, w x h given by the
# caller).  Found by touring the screens with that routine hooked: {offset: (w, h, where)}.
RAW = {
    0xDD1F0: (1, 60, 'the soft-key bar: each key, column by column (0x3E16C, 0x3E220)'),
    0xDCFD4: (1, 69, 'the ATT / IPO / DNF / AGC row in the single layout, column by column (0x3E830)'),
}


def candidates():
    """(name, w, h, pixel offset, picture, flat index of each stored pixel): every picture with a descriptor, then RAW"""
    seen = set()
    for d in range(HEADER_END, len(img) - 16, 2):
        s = descriptor(d)
        if not s or s[3] in seen or s[3] in RAW: continue    # RAW decides for its own blocks
        seen.add(s[3])
        w, h, rs, off, tot = s
        a, idx = picture(w, h, rs, off, tot)
        yield f'0x{d:X}', w, h, off, a, idx
    for off, (w, h, _) in RAW.items():
        if off in seen: continue
        a = np.frombuffer(img, '<u2', w * h, off).astype(np.int64).reshape(h, w)
        yield f'raw 0x{off:X}', w, h, off, a, np.arange(w * h)


def main():
    runs, changed, sheet = [], [], []
    for d, w, h, off, a, idx in candidates():
        if 0x1F46E0 <= off < 0x2106A0: continue             # Yaesu's D-COLOR tiles, shown by nobody: light.c has their place
        tot = len(idx)
        if h < MIN_LEN or 1 < w < MIN_W: continue       # icons (APRS symbols, check boxes): their shading is art
        new, share, n = dither(a, DIM.get(d, 1.0))
        if (share < FRACTION and not d.startswith('raw')) or n < (MIN_LEN if w == 1 else MIN_PIXELS): continue   # raw: picked by hand
        old_px = np.frombuffer(img, '<u2', tot, off).astype(np.int64)
        new_px = new.reshape(-1)[idx]
        if (new_px == old_px).all(): continue
        if off < HEADER_END: raise SystemExit(f'picture at 0x{off:X} lies in the boot header')
        changed.append((d, w, h, off, int((new_px != old_px).sum())))
        sheet.append((d, a, new))
        ob, nb = old_px.astype('<u2').tobytes(), new_px.astype('<u2').tobytes()
        i = 0                                                # one run per changed stretch of bytes (gaps under 16 bytes merged)
        while i < len(ob):
            if ob[i] == nb[i]: i += 1; continue
            j = i
            while j < len(ob) and (ob[j] != nb[j] or ob[j:j + 16] != nb[j:j + 16]): j += 1
            runs.append([f'0x{off + i:X}', ob[i:j].hex(), nb[i:j].hex()])
            i = j
    # the redesign repaints some of these pictures itself (tools/redesign.py): its runs win, patch files may not overlap
    sys.path.insert(0, str(ROOT / 'tools'))
    import redesign
    theirs = [(at, at + len(o)) for at, o, _ in redesign.sprite_runs(img)]
    kept = [r for r in runs if not any(a < int(r[0], 16) + len(r[1]) // 2 and int(r[0], 16) < b for a, b in theirs)]
    print(f'{len(runs) - len(kept)} runs left to the redesign\'s own pictures')
    runs = kept
    total = sum(c[4] for c in changed)
    OUT.write_text(json.dumps({
        'name': 'Dithered gradients (DISPLAY)',
        'description': f"Yaesu's banded gradient pictures (keys, boxes, frames: {len(changed)} pictures, {total} pixels) "
                       'rebuilt as smooth slopes with a 4x4 ordered dither, at build time. Same pictures, same size. '
                       'Built by tools/dev/make_dither.py.',
        'pictures': [[d, w, h, f'0x{off:X}', n] for d, w, h, off, n in changed],
        'runs': runs}, indent=1) + '\n')
    print(f'{len(changed)} pictures, {total} pixels, {len(runs)} runs -> {OUT.relative_to(ROOT)}')
    if '--sheet' in sys.argv: contact(sheet)


def rgb(a):
    r, g, b = (a >> 11) & 31, (a >> 5) & 63, a & 31
    o = np.stack([r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2], -1).astype(np.uint8)
    o[a < 0] = (90, 0, 90)
    return o


def contact(sheet):
    from PIL import Image, ImageDraw
    rows, x, y, rh, W = [], 4, 4, 0, 1800
    place = []
    for d, a, new in sheet:
        h, w = a.shape; pw = max(2 * w + 6, 90)
        if x + pw > W: x, y, rh = 4, y + rh + 16, 0
        place.append((x, y, d, a, new)); x += pw + 12; rh = max(rh, h)
    im = Image.new('RGB', (W, y + rh + 20), (40, 40, 40)); dr = ImageDraw.Draw(im)
    for x, y, d, a, new in place:
        w = a.shape[1]
        im.paste(Image.fromarray(rgb(a)), (x, y + 12)); im.paste(Image.fromarray(rgb(new)), (x + w + 6, y + 12))
        dr.text((x, y), d, fill='yellow')
    p = ROOT / 'build/dither_sheet.png'; p.parent.mkdir(exist_ok=True); im.save(p); print('wrote', p)


if __name__ == '__main__':
    main()
