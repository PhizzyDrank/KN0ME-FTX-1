"""The ten looks of FUNC -> CUSTOM -> LOOK, what CUSTOMIZE offers, for both halves (make_main_look.py, make_look_pages.py).
A look = background (STYLE's number), F-, T-, D-, A-COLOR, GRID, the ring's two colours, METER LOOK.  The digital meter's picture is no look's: FM/C4FM, DV METER.  The factory's: one family of colour,
no gradients.  But for two digits: NIXIE F-COLOR 12 AMBER FADE, DARKROOM 19 RED FADE; and a grid of its own for each: GRID's number, QUIET only on CERAMIC.
METER LOOK by look too: 0 needle, 1 LED, 2 ARC, 3 DIGITS; CERAMIC as it was.
CLASSIC: the colours the radio had before there were looks, and the needle."""
#        name        style  F   T   D   A  GRID  VFO MEM  meters
LOOKS = [('CLASSIC',    0, (0,  0,  0,  0), 0,  0,  2, 0),
         ('PHOSPHOR',   3, (6,  4, 14, 11), 5,  1,  9, 1),
         ('ABYSS',      2, (3,  1, 17, 12), 8,  5,  8, 2),
         ('HORNET',     4, (5,  3, 12,  9), 3,  6, 13, 1),
         ('DARKROOM',   0, (19, 10, 16, 6), 8,  4,  4, 2),
         ('NIXIE',      0, (12, 0,  4,  8), 7, 13, 13, 3),
         ('CERAMIC',    8, (1, 14, 11, 11), 1,  2, 12, 1),
         ('TUNDRA',     5, (12, 9,  1,  1), 6,  0,  8, 0),
         ('TELETYPE',  10, (1, 14, 11, 11), 4,  2, 12, 3),
         ('BLISS',     11, (1, 14,  8,  8), 2,  8,  1, 2)]
# the backgrounds by STYLE's number, as CUSTOMIZE calls them
GROUNDS = ['BLACKOUT', 'MIDNIGHT', 'LAKE', 'GUNMETAL', 'TARMAC', 'TUNDRA', 'OVERCAST', 'TINT', 'CERAMIC', 'GREYLINE', 'TELETYPE', 'BLISS']
# F, T, D, A of each accent, on a dark ground and on a light one
ACCENTS = [('ORANGE', (2, 0, 4, 8), (8, 11, 5, 5)), ('RED', (30, 10, 16, 6), (30, 7, 4, 4)), ('YELLOW', (5, 3, 12, 9), (1, 12, 6, 6)),
           ('LIME', (31, 12, 14, 10), (31, 4, 7, 7)), ('GREEN', (6, 4, 14, 11), (5, 3, 8, 8)), ('TEAL', (3, 1, 10, 12), (4, 2, 9, 9)),
           ('SKY', (7, 5, 9, 1), (0, 8, 0, 0)), ('BLUE', (0, 8, 17, 2), (3, 1, 1, 1)), ('VIOLET', (8, 6, 8, 3), (6, 6, 3, 3)),
           ('WHITE', (1, 9, 3, 17), (1, 14, 11, 11))]
# from a dark ground to a light one, or back: that ground's own F, T, D, A (the look's that stands on it, else the plain set of its kind)
def ground_set(n, pale): return next((c for _n, s, c, *_r in LOOKS if s == n), (1, 14, 11, 11) if n >= pale else (1, 9, 3, 17)) if n else (1, 9, 3, 17)
CELLS = ['FREQ', 'TEXT', 'SCOPE', 'AUDIO', 'GRID', 'METERS', 'RING VFO', 'RING MEMORY']
def pack(x):
    _n, s, (f, t, d, a), g, v, m, look = x
    return bytes([0x80 | f, d | look << 5, a, t | g << 4, v | m << 4, s])
SIZE = 6
