#!/usr/bin/env python3
"""Build patches/kn0me/display/070_multi_captions.json: MULTI's audio window captions in the caption row's colours: grey for what a window is, white for its value, as CENTER / FINE 3 / SPAN.

Yaesu's MULTI painter draws them with the stock text routine (0x23D64), the colour an immediate (`movw rd, #0x633F`,
the old blue) just before each call:

    0x3CBF4  OSCILLOSCOPE        (drawn at 0x3CC30)   caption: grey
    0x3CCDC  "10" and "ms/Div"   (0x3CD14, 0x3CDDC)   value: white (one register for both)
    0x3CE90  AF-FFT              (0x3CED4)            caption: grey
    0x3CFC4  ATT                 (0x3CFE4)            caption: grey
    0x3D084  "10dB"              (0x3D0B8)            value: white

Only the immediates change: no hook, nothing more to do at run time. The text stays in Yaesu's font.

    .venv/bin/python tools/dev/make_multi_captions.py
"""
import json, struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IMG = (ROOT / 'firmware/decoded/display_sq9pd_v5.bin').read_bytes()
OUT = ROOT / 'patches/kn0me/display/070_multi_captions.json'
BLUE, GREY, WHITE = 0x633F, 0x9CD5, 0xFFFF             # Yaesu's blue; C_GREY, C_WHITE (icom_meters.c, make_caption_row.py)
SITES = [(0x3CBF4, GREY, 'OSCILLOSCOPE'), (0x3CCDC, WHITE, 'the time per division'), (0x3CE90, GREY, 'AF-FFT'),
         (0x3CFC4, GREY, 'ATT'), (0x3D084, WHITE, 'the attenuation')]


def movw(word, imm):
    return word & 0xFFF0F000 | (imm >> 12) << 16 | imm & 0xFFF


runs = []
for at, colour, what in SITES:
    old = struct.unpack_from('<I', IMG, at)[0]
    assert old & 0x0FF00000 == 0x03000000 and (old >> 4 & 0xF000 | old & 0xFFF) == BLUE, f'0x{at:X}: not movw #0x633F'
    runs.append(['0x%X' % at, struct.pack('<I', old).hex(), struct.pack('<I', movw(old, colour)).hex()])
OUT.write_text(json.dumps({'name': 'MULTI captions',
                           'description': 'MULTI: OSCILLOSCOPE, AF-FFT and ATT grey, their values white, as the caption row '
                                          '(tools/dev/make_multi_captions.py)',
                           'runs': runs}, indent=1) + '\n')
print('wrote', OUT.relative_to(ROOT), len(runs), 'runs')
