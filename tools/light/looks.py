"""The ten looks of FUNC -> CUSTOM -> LOOK, what CUSTOMIZE offers, for both halves (make_main_look.py, make_look_pages.py).
A look = background (STYLE's number), F-, T-, D-, A-COLOR, GRID, the ring's two colours, METER LOOK, C4FM PICTURE.  The factory's: one family of colour, LED
meters, the QUIET grid, no gradients."""
#        name        style  F   T   D   A  GRID  VFO MEM  meters C4FM
LOOKS = [('MIDNIGHT',   1, (1,  9,  3, 17), 1, 14,  2, 1, 0),
         ('PHOSPHOR',   3, (6,  4, 14, 11), 1,  1,  9, 1, 0),
         ('ABYSS',      2, (3,  1, 17, 12), 1,  5,  8, 1, 0),
         ('HORNET',     4, (5,  3, 12,  9), 1,  6, 13, 1, 0),
         ('DARKROOM',   0, (30, 10, 16, 6), 1,  4,  4, 1, 0),
         ('NIXIE',      0, (2,  0,  4,  8), 1, 13, 13, 1, 0),
         ('CERAMIC',    8, (1, 14, 11, 11), 1,  2, 12, 1, 0),
         ('TUNDRA',     5, (2,  1,  1,  1), 1,  0,  8, 1, 0),
         ('TELETYPE',  10, (1, 14, 11, 11), 1,  2, 12, 1, 0),
         ('BLISS',     11, (1, 14,  8,  8), 1,  8,  1, 1, 0)]
# the backgrounds by STYLE's number, as CUSTOMIZE calls them
GROUNDS = ['BLACKOUT', 'MIDNIGHT', 'LAKE', 'GUNMETAL', 'TARMAC', 'TUNDRA', 'OVERCAST', 'TINT', 'CERAMIC', 'GREYLINE', 'TELETYPE', 'BLISS']
# F, T, D, A of each accent, on a dark ground and on a light one
ACCENTS = [('ORANGE', (2, 0, 4, 8), (8, 11, 5, 5)), ('RED', (30, 10, 16, 6), (30, 7, 4, 4)), ('YELLOW', (5, 3, 12, 9), (1, 12, 6, 6)),
           ('LIME', (31, 12, 14, 10), (31, 4, 7, 7)), ('GREEN', (6, 4, 14, 11), (5, 3, 8, 8)), ('TEAL', (3, 1, 10, 12), (4, 2, 9, 9)),
           ('SKY', (7, 5, 9, 1), (0, 8, 0, 0)), ('BLUE', (0, 8, 17, 2), (3, 1, 1, 1)), ('VIOLET', (8, 6, 8, 3), (6, 6, 3, 3)),
           ('WHITE', (1, 9, 3, 17), (1, 14, 11, 11))]
# from a dark ground to a light one, or back: that ground's own F, T, D, A (the look's that stands on it, else the plain set of its kind)
def ground_set(n, pale): return next((c for _n, s, c, *_r in LOOKS if s == n), (1, 14, 11, 11) if n >= pale else (1, 9, 3, 17)) if n else (1, 9, 3, 17)
CELLS = ['FREQ', 'TEXT', 'SCOPE', 'AUDIO', 'GRID', 'METERS', 'RING VFO', 'RING MEMORY', 'C4FM METER']
def pack(x):
    _n, s, (f, t, d, a), g, v, m, look, pic = x
    return bytes([0x80 | f, d | look << 5, a | pic << 5, t | g << 4, v | m << 4, s])
SIZE = 6
