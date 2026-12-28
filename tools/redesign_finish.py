"""The redesign's sprite finish.

  * plain grey keys (the pop-ups' keys: MODE, BAND and the rest, image 0xDD6E8, and PRESET's 0xDD6D8): MACHINED,
    gunmetal with a lit top edge and a dark bottom line, white letters (no coloured stripe: too small on this screen);
  * the selected key (0xDD6C8) and every coloured tag (MAIN, SUB, VFO, RX, TXRX, M-ALL ...): BACKLIT LAMPS, a dark panel
    tinted with the colour, its letters lit in it; the TX marks dim (lit only on the air).

Every sprite keeps its size and place and is written over its own stock pixels (spans and pixel count no larger),
so it costs no flash. The pop-ups' label colours are immediates in nine painters; they follow the keys.

runs(img) -> [(image offset, old bytes, new bytes)] for tools/redesign.py."""
import struct
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / 'emulator/ftx1vm/fonts/Roboto-VF.ttf'
B = 0x60400000
K = 8
INDIGO, BLUE, GREEN, RED, AMBER, MIST = (104, 104, 255), (40, 120, 255), (40, 200, 90), (240, 50, 50), (255, 160, 30), (210, 214, 222)


GLOW_AMB, GLOW_INK = (255, 168, 0), (255, 196, 40)   # the glow's light and its letters: true amber, not peach; the memory tags (M-ALL ...) are lit in it too


# The indicators' pictures hold only these 32 shades, dark to lit, so DISPLAY can recolour them in place when T-COLOR changes
# and find its way back (custom.c, shades(): the same sum).
def shades(c=0xFC00):
    top, out = (31, 63, 31), [1]                         # what the letters lighten towards; 1 = black that covers
    if c == 0xFC00: c, top = 0xFD40, (31, 74, 23)        # GLOW_AMB, and letters in GLOW_INK
    for i in range(1, 32):
        k, e = min(i, 27), max(i, 27) - 27
        v = [x * k // 27 for x in (c >> 11, c >> 5 & 63, c & 31)]
        v = [x + (t - x) * e // 18 for x, t in zip(v, top)]
        v = want = v[0] << 11 | v[1] << 5 | v[2]; d = 0
        while v == 0 or v in out: d += 1; v = want ^ d
        out.append(v)
    return out
SHADES = shades()
# The menus' lit keys (KEY_SEL, PICK_SEL, KB_CAPS, the picks' lit labels, their tile and its names) in 32 shades of T-COLOR,
# recoloured in place like the indicators (custom.c, lamp_shades(): the same sum). 1-20 the lamp, 21-31 on to the letters.
def lamp_shades(c=0xFC00):
    if c == 0xFC00: c = 0xFD40
    r, g, b = c >> 11, c >> 5 & 63, c & 31
    m, out = min(256, 38 * 256 * 16 // (r * 10 + g * 10 + b * 4)), [1]
    for i in range(1, 32):
        k, e = min(i, 20), max(i, 20) - 20
        v = [x * m * k // 5120 for x in (r, g, b)]
        v = [x + ((q + t) // 5 - x) * e // 11 for x, q, t in zip(v, (r, g, b), (124, 252, 124))]
        v = want = v[0] << 11 | v[1] << 5 | v[2]; d = 0
        while v == 0 or v in out: d += 1; v = want ^ d
        out.append(v)
    return out
LAMP, LAMP_FG = lamp_shades(), 0xFFDE                   # LAMP_FG: the lit key's label, for custom.c's chaotic_key_text
def lamp_at(rgb, x, y, a=0):
    """a pixel of the blue lamp -> its shade: brightness by its blue, dithered; a = how much of it is letter"""
    v = 1 + rgb[2] * 19 / 225; v += (31 - v) * a
    return LAMP[max(1, min(31, int(v + (BAYER[(y & 3) * 4 + (x & 3)] + .5) / 16)))]
def shade(v):
    """rgb565 -> the nearest of them"""
    if v < 2: return v
    p = lambda q: ((q >> 11) * 2, q >> 5 & 63, (q & 31) * 2)
    return min(SHADES, key=lambda q: sum((x - y) ** 2 for x, y in zip(p(v), p(q))))


def mix(a, b, t): return tuple(round(x + (y - x) * t) for x, y in zip(a, b))
def rgb565(c): return (c[0] >> 3) << 11 | (c[1] >> 2) << 5 | c[2] >> 3
BAYER = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)
def dith565(c, x, y):
    """rgb565 with a 4x4 ordered dither: a slope in 32 levels without stripes"""
    t = (BAYER[(y & 3) * 4 + (x & 3)] + .5) / 16
    r, g, b = (min(31, int(c[0] * 31 / 255 + t)), min(63, int(c[1] * 63 / 255 + t)), min(31, int(c[2] * 31 / 255 + t)))
    return r << 11 | g << 5 | b


def read(img, o):
    w, h, n, sp, px = struct.unpack_from('<HHIII', img, o)
    s = struct.unpack_from(f'<{2 * n}H', img, sp - B)
    cov = []
    for a, c in zip(s[::2], s[1::2]): cov += range(a, a + c)
    return w, h, n, sp, px, cov


def font(size, wdth=90):
    f = ImageFont.truetype(str(FONT), round(size * K)); f.set_variation_by_axes([700, wdth]); return f


def text(W, H, t, size, col, room, track=0):
    """t centred in W x H; condensed (width axis 90 -> 75), then smaller, until it fits W less room px; track: px between
    letters (negative: tighter)"""
    im = Image.new('RGBA', (W, H)); d = ImageDraw.Draw(im); wd = 90
    f = font(size, wd)
    def width(f): return d.textlength(t, font=f) + track * K * (len(t) - 1) if track else d.textlength(t, font=f)
    while width(f) > W - room * K:
        wd -= 4
        if wd < 75: size -= .5; wd = 75
        f = font(size, wd)
    top, bottom = f.getbbox('H', anchor='ls')[1::2]               # the capitals centred, whatever the word (MAIN and
    y = (H - top - bottom) / 2 + K / 2                             # VFO sat 1 px apart)
    if not track:
        d.text((W / 2, y), t, font=f, fill=col + (255,), anchor='ms'); return im
    x = (W - width(f)) / 2
    for c in t: d.text((x, y), c, font=f, fill=col + (255,), anchor='ls'); x += d.textlength(c, font=f) + track * K
    return im


def ramp(W, H, stops):
    im = Image.new('RGBA', (W, H)); d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / max(1, H - 1)
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t0 <= t <= t1: d.line([(0, y), (W, y)], fill=mix(c0, c1, (t - t0) / max(1e-6, t1 - t0)) + (255,)); break
    return im


def shape(W, H, r):
    m = Image.new('L', (W, H)); ImageDraw.Draw(m).rounded_rectangle([0, 0, W - 1, H - 1], r, 255); return m


def edges(im, W, H, r, top, bottom):
    d = ImageDraw.Draw(im)
    d.line([(r, K // 2), (W - r, K // 2)], fill=top, width=K)
    d.line([(r, H - K // 2), (W - r, H - K // 2)], fill=bottom, width=K)


# ---- the two finishes, drawn K times larger -------------------------------------------------------------------
# darker than the first finish: near Yaesu's own dark keys on the home screen (58 -> 14), still machined
GUN = [(0, (60, 62, 69)), (.12, (48, 50, 56)), (1, (17, 18, 21))]
LIT_EDGE, DARK_EDGE = (92, 96, 106, 255), (4, 4, 6, 255)


def machined(w, h, label=None):
    W, H, r = w * K, h * K, 4 * K
    im = Image.new('RGBA', (W, H)); im.paste(ramp(W, H, GUN), (0, 0), shape(W, H, r))
    edges(im, W, H, r, LIT_EDGE, DARK_EDGE)
    if label: im.alpha_composite(text(W, H, label, h * .7, (255, 255, 255), 5))
    return im.resize((w, h), Image.BOX)


def lamp(w, h, c, label=None, lit=True, glow_only=False):
    """dark panel tinted with c; label lit in c, or, without one, a soft light in the middle (a key's label goes on top)"""
    W, H, r = w * K, h * K, 4 * K if h > 30 else 3 * K
    tint = mix((10, 10, 13), c, (.26 if label else .42) if lit else .12)
    im = Image.new('RGBA', (W, H)); im.paste(ramp(W, H, [(0, mix(tint, (255, 255, 255), .06)), (1, mix(tint, (0, 0, 0), .35))]), (0, 0), shape(W, H, r))
    if not label and lit:                                    # backlight bleeding through behind the label
        g = Image.new('RGBA', (W, H)); ImageDraw.Draw(g).ellipse([W * .12, H * .22, W * .88, H * .78], fill=c + (170,))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(H * .16)))
        im.putalpha(shape(W, H, r))
    edges(im, W, H, r, (96, 98, 108, 170), DARK_EDGE)
    if label:
        ink = (GLOW_INK if c == GLOW_AMB else mix(c, (255, 255, 255), .5)) if lit else mix(c, tint, .45)   # amber: not peach
        t = text(W, H, label, h * .95, ink, 3)
        if lit:
            g = text(W, H, label, h * .95, c, 3).filter(ImageFilter.GaussianBlur(2.2 * K))
            im.alpha_composite(g); im.alpha_composite(g)
        im.alpha_composite(t)
    return im.resize((w, h), Image.BOX)


# Yaesu drew M-ALL, MT and HOME as outlines (600-970 of 1210 pixels stored): too few for a panel. Each gets a full
# 55 x 22 picture of its own in erased flash (spans, then pixels: 2424 bytes) and its descriptor points there, so it is
# a lamp like MAIN and VFO. M-ALL at the top of the caption row's
# spare room (tools/dev/make_caption_row.py EXTRA_END), MT and HOME at the top of the spot table's (build_display_payload.py
# SPOTS_END, payload.ld SPOTS).
PANEL_HOME = {0x1A0418: 0x2B1688, 0x19EA7C: 0x2B39E4, 0x19D8EC: 0x2B306C}


def panel(img, o, pic):
    """runs: the whole picture at PANEL_HOME[o] (one span), the descriptor pointed at it"""
    w, h = struct.unpack_from('<HH', img, o)
    at = PANEL_HOME[o]; px = pic.convert('RGBA').load()
    vals = [dith565(tuple(x * px[i % w, i // w][3] // 255 for x in px[i % w, i // w][:3]), i % w, i // w) or 1 for i in range(w * h)]
    blob = struct.pack('<2H', 0, w * h) + struct.pack(f'<{w * h}H', *vals)
    assert img[at:at + len(blob)] == b'\xff' * len(blob), f'0x{at:X}: not erased'
    desc = struct.pack('<III', 1, B + at, B + at + 4)
    return [(at, bytes(img[at:at + len(blob)]), blob), (o + 4, bytes(img[o + 4:o + 16]), desc)]


WHITE = (255, 255, 255)                                  # header words: coverage only; DISPLAY puts them on their keys, white, grey or red
                                                         # (icom_meters.c, chaotic_tag)
# ---- what gets which ------------------------------------------------------------------------------------------
TAGS = [(0x19E1F0, 'MAIN', WHITE), (0x1F0E5C, 'MAIN', WHITE), (0x1A9794, 'SUB', WHITE), (0x1F15C0, 'SUB', WHITE),
        (0x1AA918, 'VFO', WHITE), (0x1A5854, 'RX', WHITE), (0x1A8508, 'RX', WHITE), (0x19D25C, 'EMG', WHITE)]
TAGS += [(o, t, WHITE) for o, t in ((0x1A0418, 'M-ALL'), (0x19F404, 'M'), (0x19FD8C, 'M-AIR'), (0x1A0DA0, 'M-GEN'), (0x1A1728, 'M-GRP'),
         (0x1A20B0, 'M-UHF'), (0x1A2A38, 'M-VHF'), (0x1A33C0, 'OTHER'), (0x1AC5B0, 'M-HF'), (0x1ABC28, '50MHz'), (0x19BF4C, 'A-FM'),
         (0x19C8D4, 'C4FM'), (0x1A8E90, 'SSB/CW'), (0x1AB2A0, 'WX'), (0x19B5C4, '5'), (0x19EA7C, 'MT'), (0x1A3D48, 'PMG'))]
TAGS += [(o, t, WHITE) for o, t in ((0x1A46D0, 'PMS'), (0x1A5058, 'QMB'), (0x19D8EC, 'HOME'))]
DIM_TAGS = [(0x1A6050, 'TXRX', WHITE), (0x1A72AC, 'TXRX', WHITE), (0x1A9F90, 'TX', WHITE)]
KEY, KEY_SEL, KEY_PRESET = 0xDD6E8, 0xDD6C8, 0xDD6D8
FUNC_TILE = 0xD9774
PAGE_TILE = 0xD97A4                                      # FUNC's PAGE cell: was white
# Yaesu's three greys (110 x 50) are one picture now, so PRESET and PAGE show KEY's: their records point at its spans and pixels.
# Their own pixels are nobody's: 0x2185B8-0x21B0AC and 0x12C658-0x12F14A, 21.9 KB.
SAME = {KEY_PRESET: KEY, PAGE_TILE: KEY}

# The pick pop-ups (ATT, IPO, DNF, AGC ... tapped): keys 107 x 60, light 0xDCFC4 and blue 0xDCFB4 when chosen, each with a
# 64 x 22 label picture at +21, +19, already blended onto Yaesu's key. The painter (0x3C100) takes them from five tables
# of {label, label chosen, third} built at power-up (RAM 0x607C2AA4); these are their contents.
KB_KEYS = (0xD9980, 0xD9930, 0xD9970)                    # the keyboard's key outlines (66, 102, 138 x 73): machined edges
KB_CAPS = 0xD9940                                        # Caps on: a blue lamp
PICK, PICK_SEL, PICK_DX, PICK_DY = 0xDCFC4, 0xDCFB4, 21, 19
PICK_LABELS = (0x1B6168, 0x1B954C, 0x1BA8F4, 0x1BB1F8, 0x1B6F6C, 0x1B7DAC, 0x1B8AA8, 0x1B9EFC, 0x1BBDE8)
PICK_LABELS_SEL = (0x1B99DC, 0x1BADA8, 0x1BB648, 0x1B6804, 0x1B76D4, 0x1B8484, 0x1B90BC, 0x1BA41C, 0x1BC588)
# The tile over the finger while a pick shows what was chosen: 107 x 104, the name (100 x 30, the tables' third column) at +3, +6, already
# blended onto Yaesu's blue.  T-COLOR's like the lit key: its light behind the name, Yaesu's outline kept.
TILE, TILE_DX, TILE_DY = 0xDCFA4, 3, 6
TILE_WORDS = (0x1BD1C0, 0x1BDF98, 0x1BEC18, 0x1BF73C, 0x1BFF60, 0x1C0934, 0x1C1184, 0x1C1938, 0x1C26B4)
# Yaesu's header tags (routine 0x3FE38, 18 px tall), drawn by Yaesu in the dual and stacked layouts and by topbar.c in the
# Id/Vd strip: amber glow letters in place, no panel. Each word keeps its own
# width, left-aligned as Yaesu has it in the tone words' 40 px boxes.
# The header's words for what is on: the caption row's letters, white, no glow; the ring
# and +- as thin signs as tall as they are; dual's and stacked's shift squares as a dark key with a white sign.  None follows T-COLOR.
WORDS = ((0xDCE50, 'NB'), (0xDCE10, 'DNR'), (0x230A1C, 'ENC'), (0x2305F0, 'TSQ'), (0x22FB0C, 'DCS'), (0x22FDE4, 'PR'),
         (0x230204, 'RTN'), (0x230DB0, 'A12'), (0x231224, 'A96'))
RINGS = ((0xDEFA4, True), (0xDF0A8, False))              # with its dot, without
PLUSMINUS, SHIFT = 0xDDB80, ((0xDCDE0, True), (0xDCDF0, False))     # +-; the squares + and -, 17 x 17
WORD_CAP, WORD_TOP = 14, 2                               # capitals: rows, the first one in the 18-row box
COLUMNS = {0xDD1F0: 60, 0xDCFD4: 69}                    # the soft-key bar and the single layout's ATT row: one column each,
                                                         # stamped across the screen (raw blocks)


def column(n):
    """the machined profile, one pixel wide: lit top edge, gunmetal slope, dark bottom line; dithered by rows"""
    out = []
    for y in range(n):
        if y == 0: c = LIT_EDGE[:3]
        elif y == n - 1: c = DARK_EDGE[:3]
        else:
            t = (y - 1) / (n - 3)
            c = next(mix(c0, c1, (t - t0) / (t1 - t0)) for (t0, c0), (t1, c1) in zip(GUN, GUN[1:]) if t0 <= t <= t1)
        out.append(dith565(c, y * 3, y) or 1)
    return out


def word(w, h, c, t):
    """a header tag: the word alone, on black"""
    W, H = w * K, h * K
    im = Image.new('RGBA', (W, H), (0, 0, 0, 255)); im.alpha_composite(text(W, H, t, h * .9, c, 9))
    return im.resize((w, h), Image.BOX)


def pictures():
    out = {}
    for o, t, c in TAGS + DIM_TAGS: out[o] = lambda w, h, t=t, c=c: word(w, h, c, t)
    out[KEY] = machined
    out[KEY_SEL] = lambda w, h: lamp(w, h, BLUE)
    out[FUNC_TILE] = machined
    out[PICK] = machined
    for o in KB_KEYS: out[o] = machined
    out[KB_CAPS] = lambda w, h: lamp(w, h, BLUE)
    out[PICK_SEL] = lambda w, h: lamp(w, h, BLUE)
    return out


def write(img, o, pic, clip, union=True, dith=dith565):
    """the picture over the sprite's own pixels; (offset, old, new) runs"""
    w, h, n, sp, pp, cov = read(img, o)
    px = pic.convert('RGBA').load()
    ours = {i for i in range(w * h) if px[i % w, i // w][3] >= 8}
    keep = sorted(set(cov) if clip else set(cov) | ours if union else ours)
    vals = []
    for i in keep:
        r, g, b, a = px[i % w, i // w]
        v = dith(tuple(x * a // 255 for x in (r, g, b)), i % w, i // w)
        vals.append(v or 1)                                       # 0 is see-through
    spans = []
    for i in keep:
        if spans and spans[-1][0] + spans[-1][1] == i: spans[-1][1] += 1
        else: spans.append([i, 1])
    assert len(spans) <= n and len(vals) <= len(cov), f'0x{o:X}: {len(spans)}/{n} spans, {len(vals)}/{len(cov)} px'
    S = b''.join(struct.pack('<2H', *s) for s in spans); P = struct.pack(f'<{len(vals)}H', *vals)
    runs = [(sp - B, bytes(img[sp - B:sp - B + len(S)]), S), (pp - B, bytes(img[pp - B:pp - B + len(P)]), P)]
    if len(spans) != n: runs.append((o + 4, bytes(img[o + 4:o + 8]), struct.pack('<I', len(spans))))
    return runs


def colour_at(pic, x, y):
    r, g, b, a = pic.convert('RGBA').getpixel((x, y)); return rgb565((r * a // 255, g * a // 255, b * a // 255))


def movw(cond, rd, imm):
    return struct.pack('<I', cond << 28 | 0x03000000 | (imm >> 12) << 16 | rd << 12 | imm & 0xFFF)


# The nine pop-up painters that draw 0xDD6E8 keys (MODE, BAND and others), found by their label colours: a grey key's
# label near black (0x0821) on 0x8410, the selected key's white on blue (0x1F). PRESET (MODE): white on 0x3186.
KEY_FG = (0x3A048, 0x3A4EC, 0x3A5B4, 0x3A6E0, 0x3A908, 0x3B9A0, 0x3BC10, 0x3BEE8, 0x3C314)
KEY_BG = (0x3A04C, 0x3A4F4, 0x3A5BC, 0x3A6E8, 0x3A910, 0x3B9A8, 0x3BC18, 0x3BEEC, 0x3C31C)
SEL_FG = (0x3A034, 0x3A4D4, 0x3A5A4, 0x3A6C8, 0x3A8F8, 0x3B990, 0x3BC00, 0x3BE88, 0x3C2FC)
SEL_BG = (0x3A03C, 0x3A4E4, 0x3A5AC, 0x3A6D8, 0x3A904, 0x3B99C, 0x3BC0C, 0x3BE90, 0x3C30C)
PRESET_BG = 0x3BEE4


def labels(img, key_bg, sel_fg, sel_bg):
    runs = []
    def put(at, imm_was, imm):
        u = struct.unpack_from('<I', img, at)[0]
        if u & 0x0FF00000 == 0x03000000: was = u >> 4 & 0xF000 | u & 0xFFF          # movw
        else: assert u & 0x0FFF0F00 == 0x03A00000; was = u & 0xFF                   # mov #imm8
        assert was == imm_was, f'0x{at:X}: 0x{was:X}'
        runs.append((at, bytes(img[at:at + 4]), movw(u >> 28, u >> 12 & 15, imm)))
    for at in KEY_FG: put(at, 0x0821, 0xFFFF)
    for at in KEY_BG: put(at, 0x8410, key_bg)
    for at in SEL_FG: put(at, 0xFFFF, sel_fg)
    for at in SEL_BG: put(at, 0x1F, sel_bg)
    put(PRESET_BG, 0x3186, key_bg)
    put(0x38900, 0xFFFF, key_bg)                                 # FUNC's PAGE cell: white letters on gunmetal
    put(0x38908, 0x0821, 0xFFFF)
    put(0x29BEC, 0x0821, key_bg)                                 # keyboard letters: on the machined face
    return runs


# The top bar, darker: Yaesu's 0x3186 becomes TOP_BG where the
# bar is filled (0x40CE8, Thumb), D-LEVEL's box and letters (tools/redesign.py's BYTES 0x3DEE8, 0x3DFEC), and around the SD tag (0xDDC40),
# whose outer edge pixels are blended again onto the new grey. rd_status.c, rd_setup.c, make_bar_font.py follow it.
TOP_BG, TOP_WAS = 0x18E4, 0x3186
SD_TAG = 0xDDC40


def topbar(img):
    runs = []
    at = 0x40CE8                                                  # Thumb movw r0, #imm16
    h1, h2 = struct.unpack_from('<HH', img, at)
    imm = (h1 & 15) << 12 | (h1 >> 10 & 1) << 11 | (h2 >> 12 & 7) << 8 | h2 & 0xFF
    assert h1 & 0xFBF0 == 0xF240 and imm == TOP_WAS, hex(at)
    v = TOP_BG
    runs.append((at, bytes(img[at:at + 4]), struct.pack('<HH', 0xF240 | (v >> 11 & 1) << 10 | v >> 12, (v >> 8 & 7) << 12 | (h2 & 0x0F00) | v & 0xFF)))
    w, h, n, sp, pp, cov = read(img, SD_TAG)
    px = list(struct.unpack_from(f'<{len(cov)}H', img, pp - B)); on = set(cov)
    def rgb(c): return ((c >> 11) * 255 // 31, (c >> 5 & 63) * 255 // 63, (c & 31) * 255 // 31)
    old, new = rgb(TOP_WAS), rgb(TOP_BG)
    for i, k in enumerate(cov):
        y, x = divmod(k, w)
        edge = any(not (0 <= yy < h and 0 <= xx < w) or yy * w + xx not in on for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)))
        c = rgb(px[i])
        if px[i] == TOP_WAS: px[i] = TOP_BG
        elif edge and c[1] > old[1]:
            a = (c[1] - old[1]) / (255 - old[1])
            px[i] = rgb565(tuple(round(a * 255 + (1 - a) * q) for q in new))
    P = struct.pack(f'<{len(px)}H', *px)
    runs.append((pp - B, bytes(img[pp - B:pp - B + len(P)]), P))
    return runs


def bare(img, o, w, h):
    """M-ALL, MT, HOME were outlines in Yaesu's art: as many pixels as that, so the lamp's letters and their glow on
    black, no panel; the faintest glow goes first until it fits"""
    t, c = next((t, c) for q, t, c in TAGS if q == o)
    W, H = w * K, h * K
    im = Image.new('RGBA', (W, H))
    # 1 px shorter than MAIN's letters, tighter spacing, 2-3 px each side
    R, size, tr = 8, h * .9, 0
    ink = c
    im.alpha_composite(text(W, H, t, size, ink, R, tr))
    im = im.resize((w, h), Image.BOX)
    _, _, n, _, _, cov = read(img, o)
    for cut in range(8, 256, 4):
        px = im.load(); keep = [i for i in range(w * h) if px[i % w, i // w][3] >= cut]
        spans = sum(1 for i in keep if i - 1 not in keep)
        if len(keep) <= len(cov) and spans <= n: break
    out = im.copy(); px = out.load()
    for i in range(w * h):
        if px[i % w, i // w][3] < cut: px[i % w, i // w] = (0, 0, 0, 0)
    return out


def white(k):
    """coverage 0-1 -> white, its blue one step below its red: no grey of Yaesu's has that, so taking a word off again pixel by
    pixel (bands.c, spr_ours) leaves a memory number drawn over it whole"""
    r = round(31 * k); return r << 11 | round(63 * k) << 5 | max(r - 1, 0)


def plain(img, o, cov, width, solid=False):
    """a picture from its coverage (rows of 0-1) in the sprite's own arrays, `width` columns wide: the faintest edge goes first until
    it fits.  solid: from a row's first pixel to its last in one span, black between"""
    w, h, n, sp, pp, old = read(img, o)
    flat = [c for r in cov for c in (r + [0] * width)[:width]]
    for cut in range(1, 12):
        on = [i for i, c in enumerate(flat) if c * 15 >= cut]
        if solid: on = [i for y in range(h) for row in [[i for i in on if i // width == y]] if row for i in range(row[0], row[-1] + 1)]
        spans = []
        for i in on:
            if spans and sum(spans[-1]) == i: spans[-1][1] += 1
            else: spans.append([i, 1])
        while len(spans) > n:                                # the smallest gap filled with black: it lands on the header's black
            g = min(range(len(spans) - 1), key=lambda j: spans[j + 1][0] - sum(spans[j]))
            spans[g][1] = sum(spans.pop(g + 1)) - spans[g][0]
        on = [i for a, c in spans for i in range(a, a + c)]
        if len(on) <= len(old): break
    else: raise AssertionError(f'0x{o:X} does not fit: {len(spans)}/{n} spans, {len(on)}/{len(old)} px')
    S = b''.join(struct.pack('<2H', *s) for s in spans); P = struct.pack(f'<{len(on)}H', *((white(flat[i]) if flat[i] * 15 >= cut else 0) or 1 for i in on))
    D = struct.pack('<HHI', width, h, len(spans))
    if cut > 3: print(f'  0x{o:X}: edges under {cut}/15 left out')
    return [(a, bytes(img[a:a + len(b)]), b) for a, b in ((o, D), (sp - B, S), (pp - B, P))]


def cells(im, k=16):                                     # an L picture k times too large -> coverage
    im = im.resize((im.width // k, im.height // k), Image.BOX); p = im.load()
    return [[p[x, y] / 255 for x in range(im.width)] for y in range(im.height)]


def header_words(img):
    out, k = [], 16
    def face(size):
        f = ImageFont.truetype(str(FONT), size); f.set_variation_by_axes([560, 80]); return f      # make_caption_row.py's
    b = face(1000).getbbox('H'); f = face(1000 * WORD_CAP * k / (b[3] - b[1])); top = f.getbbox('H')[1]
    for o, t in WORDS:
        x0, _, x1, _ = f.getbbox(t); w = -(-(x1 - x0) // k)
        im = Image.new('L', (w * k, 18 * k)); ImageDraw.Draw(im).text((-x0, WORD_TOP * k - top), t, font=f, fill=255)
        out += plain(img, o, cells(im), w)
    for o, dot in RINGS:
        im = Image.new('L', (11 * k, 18 * k)); d = ImageDraw.Draw(im); y = (WORD_TOP + 1.5) * k
        d.ellipse([0, y, 11 * k - 1, y + 11 * k - 1], outline=255, width=round(1.7 * k))
        if dot: d.ellipse([3.7 * k, y + 3.7 * k, 7.3 * k - 1, y + 7.3 * k - 1], fill=255)
        out += plain(img, o, cells(im), 11, solid=True)
    pm = [[0.] * 9 for _ in range(18)]
    for y, x in [(y, x) for y in (5, 6, 12, 13) for x in range(8)] + [(y, x) for y in range(2, 10) for x in (3, 4)]: pm[y][x] = 1.
    out += plain(img, PLUSMINUS, pm, 8, solid=True)
    for o, plus in SHIFT:                                    # the header keys' face (rd_grid.c, chaotic_rd_face), 17 x 17
        px = []
        for y in range(17):
            q = y * 256 // 16; inset = 2 if y in (0, 16) else 1 if y in (1, 15) else 0
            c = (92, 96, 106) if y == 1 else (56 - (38 * q >> 8), 58 - (39 * q >> 8), 65 - (43 * q >> 8))
            for x in range(17):
                sign = 7 <= y <= 9 and 3 <= x <= 13 or plus and 7 <= x <= 9 and 3 <= y <= 13
                px.append(0xFFFF if sign else 1 if x < inset or x >= 17 - inset else rgb565(c))
        *_, pp, old = read(img, o); assert len(old) == 289
        P = struct.pack('<289H', *px); out.append((pp - B, bytes(img[pp - B:pp - B + 578]), P))
    return [r for r in out if r[1] != r[2]]



def recoloured(img, o, fn):
    """the same pixels, each colour through fn(r, g, b) -> rgb: one run"""
    w, h, n, sp, pp, cov = read(img, o)
    old = struct.unpack_from(f'<{len(cov)}H', img, pp - B)
    def rgb(c): return ((c >> 11) * 255 // 31, (c >> 5 & 63) * 255 // 63, (c & 31) * 255 // 31)
    P = struct.pack(f'<{len(cov)}H', *((dith565(fn(*rgb(c)), i % w, i // w) or 1) for i, c in zip(cov, old)))
    return (pp - B, bytes(img[pp - B:pp - B + len(P)]), P)


# Pictures of Yaesu's in a colour of their own -> greys, or T-COLOR's amber for "CLAR RX" (custom.c recolours it as it is drawn).
CLAR_WORDS = (0xEFC58, 0xF0238, 0xF0790)
ROW_BOXES = (0xD952C, 0x1391D8, 0x139F2C, 0xDD0D8)       # a list row's outline
FILT_WORDS = (0xF31A0, 0xF430C, 0xF4D70, 0xF692C, 0xF7390, 0xF8A9C, 0xF9500, 0xF9A18, 0xFA47C, 0xFAAA4)        # the filter panel's tabs: on ...
FILT_OFF = (0xF2224, 0xF3C04, 0xF57D4, 0xF7DF4, 0xFB508)                                               # ... off, chosen (on a block)
LIT_TAB = (41, 44, 49)
def neutral(img):
    out = [recoloured(img, o, lambda r, g, b: (r, r * 129 // 255, 0)) for o in CLAR_WORDS]
    out += [recoloured(img, o, lambda r, g, b: tuple(max(r, g, b) * c // 132 for c in (44, 47, 54))) for o in ROW_BOXES]
    for o in FILT_WORDS + FILT_OFF:
        full = len(read(img, o)[5]) == 88 * 15; ink = (255, 255, 255) if o in FILT_WORDS else (150, 152, 160); top = 255 if o in FILT_WORDS else 132
        out.append(recoloured(img, o, lambda r, g, b: mix(ink, LIT_TAB, min(1, r / top)) if full else mix((0, 0, 0), ink, min(1, r / top))))
    out.append(recoloured(img, 0xD959C, lambda r, g, b: (60, 63, 70)))                  # the line over them
    out.append(recoloured(img, 0xD9158, lambda r, g, b: tuple(r * c // 255 for c in (210, 214, 222))))     # the filter picture's marker
    return out



def relabel(img, o, key_old, key_new, ink=None):
    """a label picture blended on Yaesu's key: its coverage (green channel against the key under it), lit again in ink
    over our key; same pixels, so in place"""
    w, h, n, sp, pp, cov = read(img, o)
    old = struct.unpack_from(f'<{len(cov)}H', img, pp - B)
    kw, kh, _, ksp, kpp, kcov = read(img, key_old); kpx = dict(zip(kcov, struct.unpack_from(f'<{len(kcov)}H', img, kpp - B)))
    new_px = key_new.convert('RGB').load()
    gs = [v >> 5 & 63 for v in old]
    def under(i): return kpx.get((i // w + PICK_DY) * kw + i % w + PICK_DX, 0) >> 5 & 63
    far = max(gs, key=lambda g: abs(g - 32))               # the text's own level: the one furthest from mid-grey
    vals = []
    for i, v in zip(cov, old):
        bg = under(i); a = 0 if far == bg else max(0, min(1, (bg - (v >> 5 & 63)) / (bg - far)))
        x, y = i % w + PICK_DX, i // w + PICK_DY
        vals.append(dith565(mix(new_px[x, y], ink, a), x, y) or 1 if ink else lamp_at(new_px[x, y], x, y, a))
    P = struct.pack(f'<{len(vals)}H', *vals)
    return (pp - B, bytes(img[pp - B:pp - B + len(P)]), P)


def tile(img):
    """the picks' tile and its names in the lamp's shades: same pixels, in place.  Yaesu's blue has no red and his white has all of it,
    so a pixel's red is how much of it is outline or letter"""
    w, h, *_ = read(img, TILE); W, H = w * K, h * K
    tint = mix((10, 10, 13), BLUE, .42)
    im = ramp(W, H, [(0, mix(tint, (255, 255, 255), .06)), (1, mix(tint, (0, 0, 0), .35))])
    g = Image.new('RGBA', (W, H)); y = (TILE_DY + 15) * K
    ImageDraw.Draw(g).ellipse([W * .12, y - 17 * K, W * .88, y + 17 * K], fill=BLUE + (170,))
    im.alpha_composite(g.filter(ImageFilter.GaussianBlur(9.6 * K)))
    under = im.resize((w, h), Image.BOX).convert('RGB').load(); out = []
    for o, dx, dy in [(TILE, 0, 0)] + [(o, TILE_DX, TILE_DY) for o in TILE_WORDS]:
        ow, _, _, _, pp, cov = read(img, o)
        old = struct.unpack_from(f'<{len(cov)}H', img, pp - B)
        P = struct.pack(f'<{len(cov)}H', *(lamp_at(under[i % ow + dx, i // ow + dy], i % ow + dx, i // ow + dy, (v >> 11) / 31) for i, v in zip(cov, old)))
        out.append((pp - B, bytes(img[pp - B:pp - B + len(P)]), P))
    return out


def runs(img):
    pics = pictures()
    out, seen = [], set()
    drawn = {}
    for o, fn in pics.items():
        w, h, *_ = read(img, o)
        pic = fn(w, h)
        outline = o not in (KEY, KEY_SEL, FUNC_TILE, PICK, PICK_SEL, KB_CAPS) + KB_KEYS and len(read(img, o)[5]) < w * h
        if o in PANEL_HOME:                                       # an outline in Yaesu's art: a whole picture elsewhere
            drawn[o] = pic; out += panel(img, o, pic); continue
        if outline: pic = bare(img, o, w, h)                      # a stock tag drawn as an outline: no room for a panel
        drawn[o] = pic
        for at, old, new in write(img, o, pic, clip=o in (KEY, KEY_SEL, FUNC_TILE, PICK, PICK_SEL, KB_CAPS) + KB_KEYS, union=not outline,
                                  dith=lamp_at if o in (KEY_SEL, PICK_SEL, KB_CAPS) else dith565):
            if at in seen or old == new: continue
            seen.add(at); out.append((at, old, new))
    for o, like in SAME.items():
        assert read(img, o)[:3] == read(img, like)[:3] and read(img, o)[5] == read(img, like)[5], f'0x{o:X} is not shaped as 0x{like:X}'
        out.append((o + 8, bytes(img[o + 8:o + 16]), bytes(img[like + 8:like + 16])))
    w, h, *_ = read(img, KEY)
    key_bg = colour_at(drawn[KEY], w // 2, h // 2)
    sel_bg, sel_fg = LAMP[14], LAMP_FG
    out += header_words(img)
    out += labels(img, key_bg, sel_fg, sel_bg)
    out += [r for r in neutral(img) if r[1] != r[2]]
    out += topbar(img)
    w, h, *_ = read(img, PICK)
    pk, pks = machined(w, h), lamp(w, h, BLUE)
    out += [relabel(img, o, PICK, pk, (255, 255, 255)) for o in PICK_LABELS]
    out += [relabel(img, o, PICK_SEL, pks) for o in PICK_LABELS_SEL]
    out += tile(img)
    # COLUMNS stay Yaesu's dark ones: the main screen has the original darker, joined buttons
    return out, drawn


if __name__ == '__main__':                                       # a picture of the finish, twice the size
    img = (ROOT / 'build/display_kn0me.bin').read_bytes()
    r, drawn = runs(img)
    print(len(r), 'runs')
    sheet = Image.new('RGB', (1200, 300), (0, 0, 0)); x, y = 10, 10
    for o, pic in drawn.items():
        p = pic.convert('RGB').resize((pic.width * 2, pic.height * 2), Image.NEAREST)
        if x + p.width > 1190: x, y = 10, y + 110
        sheet.paste(p, (x, y)); x += p.width + 10
    sheet.save(ROOT / 'build/redesign_finish.png')
