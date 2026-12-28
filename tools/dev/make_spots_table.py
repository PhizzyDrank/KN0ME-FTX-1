#!/usr/bin/env python3
"""Generate patches/kn0me/display/src/spots_table.h: the places of note under the scope's ribbon, and their lettering.

Spots are where activity shows on the scope, not dial settings: an FT8 dial of 14.074 USB gives 14.0742-14.0770.
Frequencies: the usual published ones for Region 2 (WSJT-X defaults for FT8/FT4/WSPR, JS8Call's, the
NCDXF/IARU beacon list, the common QRP, SSTV, AM and calling frequencies; the ARRL band plan on 6 m, 2 m and 70 cm).
For orientation only.

Lettering: Roboto (OFL), heavy and narrow, capitals 9 px high in 10 rows; 16 levels, two per byte."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'patches/kn0me/display/src/spots_table.h'
DATA, VOICE, CW, BEACON, OTHER, LISTEN = range(6)  # bands.c's blue, green, teal, amber; white: the other receiver; violet: not ham

U, L = 1, -1                                         # sideband of the dial frequency
def usb(khz, lo=200, hi=3000): return (khz * 1000 + lo, khz * 1000 + hi)
def lsb(khz, lo=200, hi=3000): return (khz * 1000 - hi, khz * 1000 - lo)
def mid(khz, half): return (khz * 1000 - half, khz * 1000 + half)

S = []
def add(name, kind, ranges): S.extend((round(a), round(b), name, kind) for a, b in ranges)
add('FT8', DATA, [usb(k) for k in (1840, 3573, 7074, 10136, 14074, 18100, 21074, 24915, 28074, 50313, 144174, 432174)])
add('FT4', DATA, [usb(k) for k in (3575, 7047.5, 10140, 14080, 18104, 21140, 24919, 28180, 50318, 144170)])
add('JS8', DATA, [usb(k) for k in (3578, 7078, 10130, 14078, 21078, 28078)])
add('WSPR', DATA, [usb(k, 1400, 1600) for k in (1836.6, 3568.6, 7038.6, 10138.7, 14095.6, 18104.6, 21094.6, 24924.6, 28124.6, 50293, 144489)])
add('PSK', DATA, [usb(k, 500, 2500) for k in (3580, 7070, 10142, 14070, 21070, 24920, 28120)])
add('SSTV', VOICE, [lsb(3845, 1100, 2300), lsb(7171, 1100, 2300)] + [usb(k, 1100, 2300) for k in (14230, 21340, 28680)])
add('QRP', CW, [mid(k, 300) for k in (1810, 3560, 7030, 10106, 14060, 21060, 24906, 28060)])
add('QRP', VOICE, [lsb(3985), lsb(7285), usb(14285), usb(21385), usb(28385)])
add('AM', VOICE, [mid(3885, 4000), mid(7290, 4000), (29000000, 29200000)])
add('IOTA', VOICE, [usb(14260)])
add('MMSN', VOICE, [usb(14300)])                     # Maritime Mobile Service Net
add('APRS', DATA, [mid(144390, 6000)])
# beyond ham: only what is on the air day in, day out at a fixed frequency (no satellites, no balloons, no schedules)
add('WWV', LISTEN, [mid(k, 5000) for k in (2500, 5000, 10000, 15000, 20000, 25000)])
add('CHU', LISTEN, [mid(k, 3000) for k in (3330, 7850, 14670)])
add('WWVB', LISTEN, [mid(60, 300)]); add('JJY', LISTEN, [mid(40, 300)]); add('BPC', LISTEN, [mid(68.5, 300)]); add('DCF77', LISTEN, [mid(77.5, 300)])
add('NAVTEX', LISTEN, [mid(490, 300), mid(518, 300)])
add('DISTRESS', LISTEN, [mid(2182, 3000)])
add('DSC', LISTEN, [mid(k, 300) for k in (2187.5, 4207.5, 6312, 8414.5, 12577, 16804.5)] + [mid(156525, 6000)])
add('VOLMET', LISTEN, [usb(k) for k in (6604, 10051, 13270)])                  # New York
add('HFGCS', LISTEN, [usb(k) for k in (4724, 8992, 11175, 15016)])
add('WEFAX', LISTEN, [mid(k, 500) for k in (4235, 6340.5, 9110, 12750,          # Boston NMF; New Orleans NMG; Pt Reyes NMC
                                              4317.9, 8503.9, 12789.9, 4346, 8682, 12786, 17151.2, 22527)])
add('GUARD', LISTEN, [mid(121500, 8000), mid(243000, 8000)])
add('ACARS', LISTEN, [mid(k, 8000) for k in (129125, 130025, 131550)])
add('CH16', LISTEN, [mid(156800, 6000)])
add('WX', LISTEN, [mid(162400 + 25 * k, 6000) for k in range(7)])
add('AIS', LISTEN, [mid(161975, 8000), mid(162025, 8000)])
add('UNICOM', LISTEN, [(122692000, 123083000)])                                 # small airports and aircraft among themselves: 122.7-123.075 (47 CFR 87.173)
add('VCALL', LISTEN, [mid(155752.5, 6000)]); add('UCALL', LISTEN, [mid(453212.5, 6000)])      # interoperability calling channels, VCALL10 and UCALL40 (CISA, NIFOG)
add('EPIRB', LISTEN, [(406000000, 406100000)])                                  # emergency beacons
add('WWCR', LISTEN, [mid(4840, 5000)])                                          # every night, outside the broadcast bands
add('ISM', LISTEN, [(433050000, 434790000)])
add('CALL', VOICE, [usb(50125), usb(144200), mid(52525, 6000), mid(29600, 6000), mid(146520, 6000), mid(446000, 6000),
                    mid(223500, 6000), mid(927500, 6000), mid(1294500, 6000)])
# the ARRL band plan on 6 m, 2 m and 70 cm (arrl.org/band-plan), where the FCC leaves everything to every mode: segments, MHz.
# Placed last, so FT8, CALL, APRS ... keep their names.  70 cm: ATV runs 438-444 under the plan, shown to 442 where RPT starts.
SEG = {'CW': CW, 'EME': CW, 'BCN': BEACON, 'SSB': VOICE, 'DX': VOICE, 'PAC DX': VOICE, 'ALL MODE': VOICE, 'SIMPLEX': VOICE,
       'RPT IN': VOICE, 'RPT OUT': VOICE, 'RPT': VOICE, 'SHARED': VOICE, 'ATV': VOICE, 'MISC': VOICE,
       'DIGITAL': DATA, 'RC': DATA, 'LINKS': DATA, 'LINEAR': DATA, 'SAT': DATA}
PLAN = [(50.0, 50.06, 'CW'), (50.06, 50.08, 'BCN'), (50.08, 50.1, 'CW'), (50.1, 50.125, 'DX'), (50.125, 50.3, 'SSB'),
        (50.3, 50.6, 'ALL MODE'), (50.6, 50.8, 'DIGITAL'), (50.8, 51.0, 'RC'), (51.0, 51.1, 'PAC DX'), (51.12, 51.48, 'RPT IN'),
        (51.5, 51.6, 'SIMPLEX'), (51.62, 51.98, 'RPT OUT'), (52.0, 52.48, 'RPT IN'), (52.5, 52.98, 'RPT OUT'),
        (53.0, 53.48, 'RPT IN'), (53.5, 53.98, 'RPT OUT'),
        (144.0, 144.05, 'EME'), (144.05, 144.1, 'CW'), (144.1, 144.275, 'SSB'), (144.275, 144.3, 'BCN'), (144.3, 144.5, 'SAT'),
        (144.5, 144.6, 'LINEAR'), (144.6, 144.9, 'RPT IN'), (144.9, 145.1, 'SIMPLEX'), (145.1, 145.2, 'LINEAR'),
        (145.2, 145.5, 'RPT OUT'), (145.5, 145.8, 'MISC'), (145.8, 146.0, 'SAT'), (146.01, 146.37, 'RPT IN'),
        (146.4, 146.58, 'SIMPLEX'), (146.61, 147.39, 'RPT OUT'), (147.42, 147.57, 'SIMPLEX'), (147.6, 147.99, 'RPT IN'),
        (420.0, 432.0, 'ATV'), (432.0, 432.07, 'EME'), (432.07, 432.1, 'CW'), (432.1, 432.3, 'SSB'), (432.3, 432.4, 'BCN'),
        (432.4, 433.0, 'SSB'), (433.0, 435.0, 'LINKS'), (435.0, 438.0, 'SAT'), (438.0, 442.0, 'ATV'), (442.0, 445.0, 'RPT'),
        (445.0, 447.0, 'SHARED'), (447.0, 450.0, 'RPT')]
assert all(a[1] <= b[0] for a, b in zip(PLAN, PLAN[1:]))
for a, b, n in PLAN: add(n, SEG[n], [(a * 1e6, b * 1e6)])
# placed in this order where names would collide (after the other receiver and the beacons)
PRIO = {'FT8': 0, 'CALL': 0, 'SSTV': 1, 'FT4': 1, 'WSPR': 2, 'QRP': 2, 'AM': 2, 'MMSN': 2, 'IOTA': 3, 'JS8': 3, 'PSK': 3,
        'APRS': 0, 'WWV': 0, 'WWVB': 0, 'NAVTEX': 0, 'DISTRESS': 0, 'GUARD': 0, 'CH16': 0, 'CHU': 1, 'JJY': 1, 'DCF77': 1, 'ACARS': 1,
        'VOLMET': 1, 'HFGCS': 1, 'WEFAX': 1, 'AIS': 1, 'WX': 1, 'BPC': 2, 'EPIRB': 0, 'UNICOM': 1, 'VCALL': 1, 'UCALL': 1, 'WWCR': 1, 'DSC': 2, 'ISM': 2, **{n: 4 for n in SEG}}
S.sort(key=lambda s: (PRIO[s[2]], s[0]))

# NCDXF/IARU beacons: 18 stations, 10 s each, a 3-minute cycle from the full hour; on each next band one slot later
BEACON_KHZ = [14100, 18110, 21150, 24930, 28200]
CALLS = ['4U1UN', 'VE8AT', 'W6WX', 'KH6RS', 'ZL6B', 'VK6RBP', 'JA2IGY', 'RR9O', 'VR2B', '4S7B', 'ZS6DN', '5Z4B', '4X6TU', 'OH2B',
         'CS3B', 'LU4AA', 'OA4B', 'YV5B']
OTHERS = ['SUB', 'MAIN']

NAMES = sorted({n for *_, n, _ in S} | set(CALLS) | set(OTHERS))
CHARS = sorted(set(''.join(NAMES)) - {' '} | set('0.'))     # 0 and the dot: FREQ and PEAKS (spots.inc)
ROWS = 10
f = None
for size in range(6, 20):
    f = ImageFont.truetype(str(ROOT / 'emulator/ftx1vm/fonts/Roboto-VF.ttf'), size)
    f.set_variation_by_axes([700, 85])
    b = f.getbbox('H')
    if b[3] - b[1] >= 9: break
data, rec = [], []
for ch in CHARS:
    im = Image.new('L', (30, ROWS))
    ImageDraw.Draw(im).text((4, -b[1]), ch, font=f, fill=255)
    a = np.round(np.asarray(im).astype(float) / 17).astype(int)
    cols = np.nonzero(a.max(0))[0]
    x0, gw = cols[0], cols[-1] - cols[0] + 1
    flat = list(a[:, x0:x0 + gw].flatten()); flat += [0] * (len(flat) % 2)
    rec.append(f"{{'{ch}', {gw}, {round(f.getlength(ch))}, {x0 - 4}, {len(data)}}}")
    data += [flat[i] | flat[i + 1] << 4 for i in range(0, len(flat), 2)]

out = ['/* generated by tools/dev/make_spots_table.py */',
       'typedef struct { u32 lo, hi; u8 name, kind; } spot_t;',
       f'enum {{ SP_DATA, SP_VOICE, SP_CW, SP_BEACON, SP_OTHER, SP_LISTEN }};',
       f'#define SP_ROWS {ROWS}', f'#define SP_SPACE {round(f.getlength(" "))}',
       'typedef struct { char ch; u8 w, adv; s8 xoff; u16 at; } spfont_t;',
       '#define SPOTDATA __attribute__((section(".spots")))      /* above the D-COLOR tables: tools/build_display_payload.py */',
       'static const char SP_NAMES[] SPOTDATA = "' + '\\000'.join(NAMES) + '";',
       'static const u16 SP_AT[] SPOTDATA = {' + ', '.join(str(sum(len(m) + 1 for m in NAMES[:i])) for i in range(len(NAMES))) + '};',
       '#define SP_NAME(i) (SP_NAMES + SP_AT[i])',
       f'#define SP_FIRST_CALL {NAMES.index(CALLS[0])}',
       'static const u8 SP_CALLS[] SPOTDATA = {' + ', '.join(str(NAMES.index(c)) for c in CALLS) + '};',
       f'#define SP_SUB {NAMES.index("SUB")}', f'#define SP_MAIN {NAMES.index("MAIN")}',
       'static const u32 SP_BEACON_KHZ[] SPOTDATA = {' + ', '.join(map(str, BEACON_KHZ)) + '};',
       'static const spot_t SPOT[] SPOTDATA = {' + ', '.join(f'{{{a}, {b_}, {NAMES.index(n)}, {k}}}' for a, b_, n, k in S) + '};',
       'static const spfont_t SF[] __attribute__((section(".rodata5"))) = {' + ', '.join(rec) + '};',
       'static const u8 SF_PX[] __attribute__((section(".rodata3"))) = {' + ','.join(map(str, data)) + '};']
OUT.write_text('\n'.join(out) + '\n')
print(f'wrote {OUT.relative_to(ROOT)}: {len(S)} spots, {len(NAMES)} names, {len(CHARS)} glyphs, {len(data)} bytes of lettering (Roboto {size} px)')
