#!/usr/bin/env python3
"""Generate patches/kn0me/display/src/bands_table.h: the band table and the tag lettering.

Ham bands: FCC rules, Region 2, Amateur Extra: 47 CFR 97.301, 97.303(h),
97.305(c), 97.307(f), 97.313, as of the 14 Jan 2026 amendment (91 FR 1430).
CB: 47 CFR 95.963 (channels), 95.931(a)(2) (channel 9).
Places to listen: the allocations of 47 CFR 2.106 (FCC online table), 73.702(f) (short wave broadcast, Region 2), 73.603 (TV), 87.173 (aviation), 95.1763 (GMRS; FRS shares 22 of its channels), 95.2763 (MURS);
174 MHz and up: 80.385, 90.715 (216-222), 87.173 (243.0, glide path 328.6-335.4, 960-1215, radar 1300-1350), NTIA's compendium (335.4-399.9, trunked radio from 380; 400.15-406;
1215-1240 and 1350-1390, radars), 95.2363 (608-614), 27.5 and 90.531 (600 and 700 MHz), 90.613, 22.857, 24.129, 22.531, 101.101 (806-960);
the US marine channels, ship and coast side (RadioReference's table); NOAA's seven weather channels; airband voice 118-136.975 MHz.
The limits of their names are for orientation only.

Lettering: Roboto (OFL) in the caption row's new letters (tools/dev/make_caption_row.py: capitals 14 rows
from row 3, the same weight and width), drawn 16 times larger and averaged.  16 levels, two per byte."""
import struct, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / 'patches/kn0me/display/src/bands_table.h'
DATA, PHONE, CW, WIDE, LOWP = 1, 2, 4, 8, 16        # what may be sent; WIDE = FM; LOWP = the 9.15 W ERP part of 60 m
CWD, ALL = CW | DATA, CW | DATA | PHONE | WIDE
HAM = [  # kHz, sorted
    ('160m', 1800, 2000, CW | DATA | PHONE),
    ('80m', 3500, 3600, CWD), ('80m', 3600, 4000, CW | PHONE),
    ('60m', 5330.6, 5333.4, CW | DATA | PHONE), ('60m', 5346.6, 5349.4, CW | DATA | PHONE),
    ('60m', 5351.5, 5366.5, CW | DATA | PHONE | LOWP),
    ('60m', 5371.6, 5374.4, CW | DATA | PHONE), ('60m', 5403.6, 5406.4, CW | DATA | PHONE),
    ('40m', 7000, 7125, CWD), ('40m', 7125, 7300, CW | PHONE),
    ('30m', 10100, 10150, CWD),
    ('20m', 14000, 14150, CWD), ('20m', 14150, 14350, CW | PHONE),
    ('17m', 18068, 18110, CWD), ('17m', 18110, 18168, CW | PHONE),
    ('15m', 21000, 21200, CWD), ('15m', 21200, 21450, CW | PHONE),
    ('12m', 24890, 24930, CWD), ('12m', 24930, 24990, CW | PHONE),
    ('10m', 28000, 28300, CWD), ('10m', 28300, 29000, CW | PHONE), ('10m', 29000, 29700, CW | PHONE | WIDE),
    ('6m', 50000, 50100, CW), ('6m', 50100, 54000, ALL),
    ('2m', 144000, 144100, CW), ('2m', 144100, 148000, ALL),
    ('1.25m', 222000, 225000, ALL),                  # 219-220 is for fixed digital message stations only: left out
    ('70cm', 420000, 450000, ALL)]
CB = [26965, 26975, 26985, 27005, 27015, 27025, 27035, 27055, 27065, 27075, 27085, 27105, 27115, 27125, 27135, 27155,
      27165, 27175, 27185, 27205, 27215, 27225, 27255, 27235, 27245] + list(range(27265, 27406, 10))
WWV, NAV, AIR, EMERG, SHIP, WX, FRS, MURS = 'WWV', 'AIR NAV', 'AIRBAND', 'AIR EMERG', 'MARINE', 'NOAA WX', 'FRS/GMRS', 'MURS'
HFAIR, MILAIR, MIL, NDB, LAND, FED, TV, RC = 'HF AIR', 'MIL AIR', 'MILITARY', 'NDB', 'LAND MOBILE', 'FEDERAL', 'TV', 'R/C'
CELL, PUB, AIRGND, LINK, PAGE, RADAR = 'CELLULAR', 'PUB SAFETY', 'AIR-GROUND', 'LINKS', 'PAGING', 'RADAR'
GREY, LISTEN, LIMIT = 'K_GREY', 'K_LISTEN', 'K_LIMIT'
def some(name, *r): return [(a, b, name, LISTEN) for a, b in r]
def grey(name, *r): return [(a, b, name, GREY) for a, b in r]        # a tag, nothing on the strip
# places to listen: kHz, the tag's word and its colour
NAMES = sorted(
    some('2200m', (135.7, 137.8)) + some('630m', (472, 479)) +                                    # ham bands, but the radio does not send there
    some(NDB, (190, 435), (510, 530)) + some('AM BCST', (530, 1705)) + some('FM BCST', (88000, 108000)) +
    # short wave: wider than 73.702(f) where stations are on the air: WRMI 5850, 7570-7780, WINB 9265, WRMI 9955, WWCR 12160
    some('SW 49m', (5800, 6200)) + some('SW 41m', (7300, 7800)) + some('SW 31m', (9250, 9995)) + some('SW 25m', (11500, 12170)) +
    some('SW 22m', (13570, 13870)) + some('SW 19m', (15100, 15800)) + some('SW 16m', (17480, 17900)) + some('SW 15m', (18900, 19020)) +
    some('SW 13m', (21450, 21850)) + some('SW 11m', (25670, 26100)) +
    some(WWV, *((k - 5, k + 5) for k in (2500, 5000, 10000, 15000, 20000))) +
    # aeronautical mobile (R), the airliners' oceanic channels, and (OR), the military's: 47 CFR 2.106
    some(HFAIR, (2850, 3025), (3400, 3500), (4650, 4700), (5450, 5680), (6525, 6685), (8815, 8965), (10005, 10100), (11275, 11400),
         (13260, 13360), (17900, 17970), (21924, 22000)) +
    some(MILAIR, (3025, 3155), (4700, 4750), (5680, 5730), (6685, 6765), (8965, 9040), (11175, 11275), (13200, 13260), (15010, 15100),
         (17970, 18030), (23200, 23350)) +
    some(SHIP, (479, 510), (2065, 2107), (2170, 2194), (4063, 4438), (6200, 6525), (8100, 8815), (12230, 13200), (16360, 17410), (18780, 18900),
         (19680, 19800), (22000, 22855), (25070, 25210), (26100, 26175)) +
    grey('LOW BAND', (30000, 50000)) + grey(TV, (54000, 72000), (76000, 88000)) + grey(RC, (72000, 73000), (75400, 76000)) +
    grey(NAV, (74800, 75200), (108000, 117975)) +
    some(AIR, (117975, 121487.5), (121512.5, 137000)) + [(121487.5, 121512.5, EMERG, LIMIT)] +
    some(MIL, (138000, 144000), (148000, 150800)) + some('RAIL', (160200, 161572.5)) +
    some(MURS, (151812, 151948), (154562, 154608)) + some(SHIP, (156037.5, 156787.5), (156812.5, 157437.5), (161587.5, 162037.5)) +
    [(156787.5, 156812.5, SHIP + ' 16', LIMIT)] + some(WX, (162387.5, 162562.5)) + some(FRS, (462537.5, 462737.5), (467537.5, 467737.5)) +
    grey(LAND, (150800, 151812), (151948, 154562), (154608, 156037.5), (157437.5, 160200), (173200, 173400), (450000, 462537.5),
         (462737.5, 467537.5), (467737.5, 470000)) +
    grey(FED, (162037.5, 162387.5), (162562.5, 173200), (173400, 174000), (406100, 420000)) + [(406000, 406100, 'EPIRB', LIMIT)] +
    # 174-400 and 470-1392 MHz, where MAIN's wide receive goes; 33cm and 23cm are ham bands, but the radio does not send there; it does on 1.25m (HAM)
    grey(TV, (174000, 216000), (470000, 608000)) + grey(LAND, (216000, 222000), (896000, 901000), (935000, 940000)) +
    some('33cm', (902000, 928000)) + some('23cm', (1240000, 1300000)) +
    some(MILAIR, (225000, 242987.5), (243012.5, 328600), (335400, 380000)) + [(242987.5, 243012.5, EMERG, LIMIT)] +
    grey(NAV, (328600, 335400), (960000, 1215000)) + grey(FED, (380000, 399900)) + grey('SAT/WX', (399900, 406000)) + grey('RADIO ASTRO', (608000, 614000)) +
    grey(CELL, (614000, 769000), (775000, 799000), (805000, 806000)) + grey(PUB, (769000, 775000), (799000, 805000), (806000, 824000), (851000, 869000)) +
    grey(AIRGND, (849000, 851000), (894000, 896000)) + grey(PAGE, (901000, 902000), (929000, 932000), (940000, 941000)) +
    grey(LINK, (928000, 929000), (932000, 935000), (941000, 960000)) + grey(RADAR, (1215000, 1240000), (1300000, 1390000)))
# their channels on the strip instead of the whole stretch: first, step, how many, Hz each side
CHAN = [(151820, 60, 3, 4000, LISTEN), (154570, 30, 2, 8000, LISTEN),
        (156050, 0, 1, 8000, LISTEN), (156175, 0, 1, 8000, LISTEN), (156250, 25, 21, 8000, LISTEN), (156800, 0, 1, 8000, LIMIT),
        (156850, 25, 24, 8000, LISTEN), (161600, 0, 1, 8000, LISTEN), (161800, 25, 10, 8000, LISTEN),
        (162400, 25, 7, 8000, LISTEN), (462550, 12.5, 15, 4000, LISTEN), (467550, 12.5, 15, 4000, LISTEN)]
CHARS = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ/mc%.kd+-z'
TF_TOP = 2
ROWS = 17                        # the stock code clears from the row's 18th line down

assert len(CB) == 40 and all(a[2] <= b[1] for a, b in zip(HAM, HAM[1:])) and all(a[1] <= b[0] for a, b in zip(NAMES, NAMES[1:]))
def strip(a, b, c): return c != GREY and not any(a * 1000 <= f * 1000 < b * 1000 for f, *_ in CHAN)
bands = list(dict.fromkeys(b for b, *_ in HAM))
hz = lambda k: f'{round(k * 1000)}u'
out = ['/* generated by tools/dev/make_bands_table.py: do not edit */', '#pragma once', '#define TABLE3 __attribute__((section(".rodata3")))      /* payload.ld: MORE3, outside the payload\'s own hole */',
       'enum { M_DATA = 1, M_PHONE = 2, M_CW = 4, M_WIDE = 8, M_LOWP = 16 };',
       f'enum {{ BAND_60M = {bands.index("60m")} }};',
       'typedef struct { u32 lo, hi; u8 band, may; } seg_t;',
       'typedef struct { u32 lo, hi; const char *name; u8 colour, strip; } name_t;      /* strip: the whole stretch shows on it */',
       'typedef struct { u32 first; u16 step, half; u8 n, colour; } chan_t;',
       'static const char *const BAND_NAME[] = {' + ', '.join(f'"{b}"' for b in bands) + '};',
       'static const seg_t HAM[] TABLE3 = {'] + [f'    {{{hz(a)}, {hz(b)}, {bands.index(n)}, {m}}},   /* {n} */' for n, a, b, m in HAM] + ['};',
       'static const u16 CB_KHZ[40] = {' + ','.join(map(str, CB)) + '};   /* channel k + 1 */',
       'static const name_t NAMES[] __attribute__((section(".rodata5"))) = {      /* payload.ld: MORE5 */'] + [f'    {{{hz(a)}, {hz(b)}, "{n}", {c}, {int(strip(a, b, c))}}},' for a, b, n, c in NAMES] + ['};',
       'static const chan_t CHAN[] TABLE3 = {   /* steps and halves in Hz */'] + [f'    {{{hz(f)}, {round(s * 1000)}, {d}, {n}, {c}}},' for f, s, n, d, c in CHAN] + ['};']

# --- lettering ---------------------------------------------------------------
img = (ROOT / 'firmware/decoded/display_sq9pd_v5.bin').read_bytes()
sys.path.insert(0, str(HERE))
from make_caption_row import CAP, TOP, K, font                  # the row's letters
f = font(1000); b = f.getbbox('H'); f = font(1000 * CAP * K / (b[3] - b[1])); top = f.getbbox('H')[1]
assert TOP + CAP <= ROWS
data, rec = [], []
def cells(ch, rows=ROWS):
    im = Image.new('L', (40 * K, rows * K)); ImageDraw.Draw(im).text((4 * K, TOP * K - top), ch, font=f, fill=255)
    return np.round(np.asarray(im).reshape(rows, K, 40, K).mean((1, 3)) / 17).astype(int)
def q_inside():                  # Q's tail hangs below the last row, and without it Q is an O: the tail as a stroke through the bowl's lower right
    a = cells('O'); rows = np.nonzero(a.max(1) > 7)[0]; cols = np.nonzero(a.max(0) > 7)[0]; lo, r = rows[-1], cols[-1]
    for k in range(6): y = lo - 5 + k; x = r - 5 + k; a[y, x] = a[y, x + 1] = 15
    return a
for ch in CHARS + ' ':
    a = q_inside() if ch == 'Q' else cells(ch)
    if ch == ' ': continue
    cols = np.nonzero(np.maximum(a, cells(ch)).max(0))[0]
    x0, gw = cols[0], cols[-1] - cols[0] + 1
    assert not a[:TF_TOP].any()
    flat = list(a[TF_TOP:, x0:x0 + gw].flatten())
    flat += [0] * (len(flat) % 2)
    rec.append(f"{{'{ch}', {gw}, {round(f.getlength(ch) / K)}, {x0 - 4}, {len(data)}}}")
    data += [flat[i] | flat[i + 1] << 4 for i in range(0, len(flat), 2)]
out += [f'#define TAG_ROWS {ROWS}', f'#define TF_TOP {TF_TOP}                       /* rows above the letters, not stored */', f'#define SPACE_ADV {round(f.getlength(" ") / K)}',
        'typedef struct { char ch; u8 w, adv; s8 xoff; u16 at; } tagfont_t;',
        'static const tagfont_t TF[] __attribute__((section(".rodata5"))) = {' + ', '.join(rec) + '};',
        'static const u8 TF_PX[] = {' + ','.join(map(str, data)) + '};']
OUT.write_text('\n'.join(out) + '\n')
print('wrote', OUT.relative_to(ROOT), len(data), 'bytes of lettering')
# the rest of ASCII, for a memory channel's name (mem_row.c): rows more, for the tails of g, j, p, q, y
NROWS, data, rec = 21, [], []
for ch in map(chr, range(33, 127)):
    if ch in CHARS: continue
    a = cells(ch, NROWS); cols, ys = np.nonzero(a.max(0))[0], np.nonzero(a.max(1))[0]; x0, gw, y0, gh = cols[0], cols[-1] - cols[0] + 1, ys[0], ys[-1] - ys[0] + 1
    flat = list(a[y0:y0 + gh, x0:x0 + gw].flatten()); flat += [0] * (len(flat) % 2)
    rec.append(f"{{{ord(ch)}, {gw}, {round(f.getlength(ch) / K)}, {x0 - 4}, {y0}, {gh}, {len(data)}}}")
    data += [flat[i] | flat[i + 1] << 4 for i in range(0, len(flat), 2)]
NAMES_H = OUT.with_name('names_font.h')
NAMES_H.write_text('/* generated by tools/dev/make_bands_table.py: do not edit */\ntypedef struct { char ch; u8 w, adv; s8 xoff; u8 top, h; u16 at; } namefont_t;     /* top: rows above it, not stored */\nstatic const namefont_t NF[] __attribute__((section(".spots_names"))) = {%s};\nstatic const u8 NF_PX[] FAR2 = {%s};\n' % (', '.join(rec), ','.join(map(str, data))))
print('wrote', NAMES_H.relative_to(ROOT), len(data) + 8 * len(rec), 'bytes')
