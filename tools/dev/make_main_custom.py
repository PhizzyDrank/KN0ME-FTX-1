"""FUNC's four pages, MAIN's half.  Writes patches/kn0me/main/080_custom_page.json.

RAM 0x5060 is the page: 0 CUSTOM (ours, the settings of the look), 1 RX/TX, 2 CW, 3 FM/C4FM; 0x5061 the cursor, 1-28 (1 = the
page cell).  PAGES below says what is where, each function once; one table serves the painter, the knob's walk
and its press.  Yaesu's handlers, his CAT commands and his press table name their cell in a byte: patched to the new places.
A tap on the page cell goes one page on, round.  Ours are ids 0x90-0x94 and 0x96-0x9C, empty in both chips' tables:
  F-COLOR, T-COLOR, A-COLOR   Yaesu's D-COLOR dialog (popup 22) in another mode: RAM DMODE 0 scope, 1 frequency, 2 text, 3 audio windows, sent in
                     the dialog's frame data 0x13C.  Cursor 0..n-1 the tiles, n DEFAULT, n+1 BACK, in every mode.
  the others         Yaesu's value banner.  It goes by popup number = id + 30; 33 (D-COLOR's, which opens 22 instead) is
                     free and serves all of ours; which one is open is the FUNC knob's function byte, 0x524B, as in stock.
A value steps by the item's own menu knob routine, with the direction in MAIN's menu block (as tools/dev/main_default.py).

    .venv/bin/python tools/dev/make_main_custom.py [-v]"""
import json, pathlib, struct, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/dev'))
from make_ring_colors import OPTIONS as RINGS                            # noqa: E402
H = bytes.fromhex
OUT = ROOT / 'patches/kn0me/main/080_custom_page.json'
BASE, FLASH = 0xFFF91400, 0xFFE80000                # blank flash after 070

SCOPES = 18                                         # D-COLOR: Yaesu's twelve and ours; 4 bits of frame data 6, and for 17-18 data 0x89 bits 2-3
AUDIOS = 18                                         # A-COLOR's tiles: ORIGINAL, sixteen, WHITE
SCOPE_NAMES = ['RAINBOW', 'BLUE', 'LAVENDER', 'WHITE', 'ORANGE', 'DUSK', 'DAWN', 'ORCHID', 'VIOLET', 'GLACIER', 'AURORA', 'FIRE',
               'NEON', 'DARK', 'TOXIC', 'PLASMA', 'CRIMSON', 'OCEAN']   # their names
TEXT_COLOR = 0x4A9E                                 # T-COLOR: 0 AMBER ... a byte of the saved settings nobody uses
AUDIO_COLOR = 0x4AE2                                # A-COLOR: 0 Yaesu's own, 1-16 its own colours (freq/af.c), 17 WHITE; another such byte.  Bit 7: AF BARS; bit 6: DV METER off
FROMG = 0x85FF34                                    # our RAM: FUNC's screen byte (8 = the grid) when a colour dialog opened
BARS = 0x85FF33                                     # our RAM: that bit while the knob turns it
DMODE, SPOTS = 0x85FF32, 0x4E94                     # our RAM (make_main_boxes.py): the dialog's mode; SCOPE SPOTS, saved
AMMETER, SCOPE_GRID = 0x4B22, 0x4AA5
FREQ, SCOPE = 0x5008, 0x5007                        # FREQUENCY COLOR, D-COLOR
PAGE, CURSOR, FUNC = 0x5060, 0x5061, 5201 + 15866
BUF = 112064                                        # the frame being built, command byte first
CTX0, CTXE, CTXM = 0x83B1D0, 0x83B1E0, 0x83B1D4     # Yaesu's pointers to the screen block
SCREEN, POPUP, DCUR, K_DIR, FRESH = 202, 138614, 139225, 0x21FD6, 139200
BEEP, POP_TIME, POP_ARM, SAVE_IN = 0xFFEA65FD, 0xFFF3050F, 0xFFF305E1, 0xFFF307FB
MARKER = 0x5006                                      # D-MARKER: Yaesu's 0 OFF, 1 ON; 2 = in VFO only, not on a memory channel; an older MAIN shows 2 as OFF
ACTIVE, VFO_MEM = 0xFFEC6639, 5201 + 15856           # (2): the receiver in focus, the scope's; per receiver 1 VFO, 2 memory, 3 MT
BANNER, KNOB_STEP, MEM_GET = 0xFFEEC631, 0xFFF08039, 0xFFF881A1
POP_CLOSE = 0xFFEEB0CC                               # a value box open (popup 30-141)?  Closes it at once
KEYS, NOTHING = 0xFFE96DB0, 0xFFEF465C
PMG = {n: 0xFFF98000 + 4 * i for i, n in enumerate(('FRAME', 'KNOB', 'PRESS'))}     # make_main_pmg.py, ENTRY
TAPS = 48                                           # tap handlers' cursor bytes found by hand too
EMPTY = 0xFFEE160F                                  # painter of an empty cell

NAMES = ['BLUE', 'WHITE', 'AMBER', 'TEAL', 'STEEL', 'YELLOW', 'GREEN', 'SKY', 'VIOLET', 'RUBY']     # freq_palette's order
MORE = ['RED', 'CORAL', 'LIME', 'DARK', 'CYAN']                        # 10-14 there; F-COLOR's 20-24 fade to black, and 25-29 are the gradients
FADES = ['SUNSET', 'CANDY', 'AURORA', 'CHROME', 'NEON']
TEXTS = [NAMES[(k + 2) % 10] for k in range(10)] + MORE      # T-COLOR's saved value: 0 is AMBER, the factory byte; 10-14 as they are
W_TAB = 0x0EA                                        # FUNC list's tabs: 0x0EA + page, a tap straight to that page
W_DEFAULT = 0x080                                    # the dialogs' DEFAULT key, a widget nobody uses (dialog.c)
F_COLOR, T_COLOR, A_COLOR, VISUAL, DV_METER = 0x90, 0x91, 0x9A, 0x9B, 0x9C    # 0x95 is taken: Yaesu has a handler for it
THEME = 0x9D
LINE_ID = 0x9E                                       # the picture in the scope's caption row: bits 4-7 of AMMETER's byte (make_main_line.py)
GLYPH = 0x9F                                         # beside the call sign of its CALL: a saved byte of its own (make_main_line.py); the names in make_glyphs.py
LINES = ['YAESU', 'BAND MAP', 'NAMES', 'OUTBOUND', 'LIGHT', 'CALL', 'AGC', 'NONE']     # scope_line.inc, SL_
MIC_TEST, MICT = 0x46, 0x85FF35                      # VOICE's MIC TEST, an id free in both chips' tables; our RAM: 1 while it is on, never saved
# THEME: F-COLOR, T-COLOR (its saved value), D-COLOR, A-COLOR (bits 0-4), GRID at once.  freq/dialog.c has F, D and A
# of each for its tiles.  The cell shows the preset all five match, else MIXED
THEMES = [('YAESU', 0, 0, 0, 0, 0), ('RED', 19, 10, 16, 6, 1), ('ICE', 11, 5, 9, 1, 1), ('AMBER', 12, 0, 4, 8, 3), ('NEON', 29, 14, 12, 4, 2),
          ('PLASMA', 20, 6, 15, 3, 2), ('FOREST', 16, 12, 14, 11, 1), ('OCEAN', 13, 1, 17, 12, 1), ('SUNSET', 25, 11, 6, 14, 2),
          ('EMBER', 21, 0, 11, 7, 1), ('CANDY', 26, 11, 7, 5, 2), ('AURORA', 27, 14, 10, 15, 2), ('CHROME', 28, 9, 3, 17, 3),
          ('NIGHT', 14, 2, 5, 13, 1), ('TOXIC', 22, 12, 14, 10, 2), ('MIDNIGHT', 10, 8, 1, 2, 1), ('ARCTIC', 24, 14, 9, 1, 3),
          ('DARK', 23, 13, 13, 13, 1)]
NT = len(THEMES)
assert NT <= 18 and len({t[1:] for t in THEMES}) == NT and all(len(t[0]) <= 8 for t in THEMES)      # the dialog's places; the banner's 8 letters
#        id    names                              value       knob routine (None: ours)
from make_glyphs import NAMES as GLYPHS                         # noqa: E402
from make_main_line import GLYPH_AT                              # noqa: E402
# PARK FUNC: the FUNC knob at home does nothing.  A function as any other: the knob's byte is this id.  Tapped again, the
# function it had is back (our RAM, cleared at power-up by make_main_dv.py, MENU: then D-LEVEL).  An id free in both chips' tables.  On the soft keys too: BUTTONS
# A tap parks it, the next one frees it.  Parked, the knob wakes
# for a function picked on a key or in the list as long as that is lit (its name in the status bar), then PTICK puts it back
PARK, PARKED, AWAKE, HOLD, HELD_ON, T_PARK = 0x1A, 0x85FF36, 0x85FF37, 0x4E92, 0xA5, 0xA3       # HOLD: SCOPE LINE's of 23d and 23e (0-5 there), so a mark; the timer
T_START, T_DONE, LIT_MS, BOX_MS = 0xFFEA517C, 0xFFEA51F5, 5000, 200                         # lit after the pick ; after its value box has gone
BUTTONS, NB = 0xFFF88B8C, 72                                     # BUTTON SETUP's functions by number (SQ9PD), ours after them
GRIDS = ['YAESU', 'QUIET', 'HORIZON', 'OPEN', 'RULER', 'LADDER', 'BLUEPRNT', 'AMBER', 'WATER']      # scope_grid.c
# F-COLOR in the value banner, which has 8 letters (Yaesu's frame): BLU FADE ....
SHORT = dict(BLUE='BLU', WHITE='WHT', AMBER='AMB', TEAL='TEL', STEEL='STL', YELLOW='YEL', GREEN='GRN', SKY='SKY', VIOLET='VIO', RUBY='RUB',
             LIME='LIM', MINT='MNT', CYAN='CYN')
F_MORE = ['RED', 'LIME']                             # 30, 31: solid, palette's 10 and 12; no tile in the dialog, which has 30
F_SHORT = NAMES + [SHORT[n] + ' FADE' for n in NAMES[:9]] + ['RED FADE', 'PLASMA', 'EMBER', 'LIM DARK', 'DARK', 'CYN DARK'] + FADES + F_MORE
D_MARKER = 2                                         # Yaesu's too; its knob, at home and in its banner, is ours
D_COLOR = 3                                          # Yaesu's: a tap opens his dialog; the FUNC knob at home steps it here, as ours
sys.path.insert(0, str(ROOT / 'tools/light'))
import make_main_pmg as P                            # noqa: E402  its spelling of single instructions
import make_main_visual as V                         # noqa: E402
import sets as LIGHT                                 # noqa: E402  the light theme sets (tools/light/sets.py): names, presets
STYLE_AT = 0x5098                                    # the style, 0-9: a saved byte no code of Yaesu's names (trial: not proved on the radio)
import make_main_look as L                            # noqa: E402  LOOK and CUSTOMIZE: the third piece's second half
from make_main_look import LOOK_AT, SLOTS             # noqa: E402  saved: which look, and what each was left with
SET = 0x96                                           # LOOK, once STYLE.  AMMETER itself is in SETUP now (make_main_boxes.py)
SETS = ['DARK'] + [s['name'] for s in LIGHT.STYLES]; assert len(SETS) == len(L.GROUNDS) <= 16      # STYLE's: a look's background
PALE = LIGHT.PALE                                    # the first light one
AMPS = ['TX ONLY', 'ALWAYS', 'TX DIGIT', 'ON DIGIT']    # AMMETER, bits 0-1 of its byte: bit 0 on receive too, bit 1 the figure without its gauge
ITEMS = [(D_COLOR, SCOPE_NAMES, SCOPE, 'KDC'),
         (F_COLOR, NAMES + [n + ' FADE' for n in NAMES[:9]] + ['RED FADE'] + ['PLASMA', 'EMBER'] + ['LIME DARK', 'DARK', 'CYAN DARK'] + FADES + F_MORE, FREQ, 'KFC'),
         (T_COLOR, TEXTS, TEXT_COLOR, 'KTC'),
         (A_COLOR, ['ORIGINAL', 'ICE', 'COBALT', 'VIOLET', 'MAGENTA', 'ROSE', 'RED', 'FIRE', 'AMBER', 'GOLD', 'LIME', 'EMERALD', 'TEAL', 'DARK',
                   'INFERNO', 'VIRIDIS', 'RAINBOW', 'WHITE'], AUDIO_COLOR, 'KAC'),          # freq/af.c's own
         (VISUAL, V.NAMES, AUDIO_COLOR, V.KNOB), (DV_METER, ['OFF', 'ON'], AUDIO_COLOR, 'KDV'),
         (0x92, [n for n, _ in RINGS], 0x4B5D, 0xFFF13364),
         (0x93, [n for n, _ in RINGS], 0x4B5F, 0xFFF13377),
         (0x94, [str(n) for n in range(21)], 0x4B4A, 0xFFF1322B),        # LED DIMMER
         (SET, [x[0] for x in L.LOOKS], LOOK_AT, 'KST'),
         (0x97, ['FREQ', 'NAME'], 0, 0xFFF881E6),                         # SQ9PD's MEM DISPLAY
         (0x98, GRIDS, SCOPE_GRID, 'KGR'),
         (0x99, ['OFF', 'ON', 'LICENSE', 'FREQ', 'PEAKS', 'YAESU'], SPOTS, 'KSP'),
         (THEME, [t[0] for t in THEMES] + ['MIXED'], FREQ, 'KTH'),
         (LINE_ID, LINES, AMMETER, 'KLN'), (GLYPH, ['OFF'] + [str(k) for k in range(1, len(GLYPHS))], GLYPH_AT, 'KGL')]       # its number: the display draws the glyph for it
# A value has a line of its own in FUNC's list, so the cells have the full names; the banner on the home screen has 8 letters:
# F-COLOR's short names there (F_SHORT, list NF).  F-COLOR opens a dialog from the list, so its row never shows the banner's text
CELLS = [(i, names) for i, names, *_r in ITEMS]


def row_names():
    """The same names for DISPLAY, dark ones then the pale styles': with a value open in FUNC's list MAIN's frame has no cells, and a step of STYLE or THEME changes other rows too (func_list.c)."""
    by = dict(CELLS); pale = LIGHT.NAMES(LIGHT.POOL); short = lambda v: '{' + ','.join('"%s"' % n for n in v) + '}'
    kinds = [(F_COLOR, 32, 'F'), (T_COLOR, 15, 'T'), (D_COLOR, SCOPES, 'D'), (A_COLOR, AUDIOS, 'A')]
    out = ['/* Built by tools/dev/make_main_custom.py. */']
    for i, n, k in kinds:
        assert len(by[i]) == len(pale[k]) == n, (k, len(by[i]), len(pale[k])); out.append('static const char RN_%s[2][%d][12] LDATA = {%s,\n %s};' % (k, n, short(by[i]), short(pale[k])))
    assert all(len(p) == NT for p in (THEMES, LIGHT.POOL['themes'])); out.append('static const char RN_G[%d][12] LDATA = %s;' % (len(GRIDS), short(GRIDS)))
    out.append('static const struct { char n[12]; u8 v[5]; } RN_TH[2][%d] LDATA = {%s};' % (NT, ',\n '.join('{' + ','.join('{"%s",{%d,%d,%d,%d,%d}}' % t for t in p) + '}' for p in (THEMES, LIGHT.POOL['themes']))))
    (ROOT / 'patches/kn0me/display/src/row_names.h').write_text('\n'.join(out) + '\n')
assert 5201 + 14073 == 0x4B4A
# the pages, row by row: ids.  FWD 3E, BACK 3D, the page cell 3F
_ = 0xFF
OLD_PAGES = [
    [0x3F, 3, F_COLOR, T_COLOR, A_COLOR, 0x92, 0x93,     # D-COLOR F-COLOR T-COLOR A-COLOR, RING VFO RING MEM
     5, 0x94, 4, 0x96, 0x97, THEME, _,                   # DIMMER, LED DIM, D-CONTRAST, AMMETER, MEM DISP, THEME
     0x98, 0x99, 0, 1, 2, VISUAL, DV_METER,             # GRID, SPOTS, D-LEVEL, D-PEAK, D-MARKER, VISUALIZER (AF BARS' id), DV METER
     LINE_ID, GLYPH, MIC_TEST, _, _, _, 0x3E],
    [0x3F, 0x42, 0x43, 0x44, 0x49, 0x4A, 0x36,           # receive: ATT, IPO (AMP), AGC, NB, DNR, DNF
     0x0E, 0x07, 0x08, 0x09, 0x0A, 0x0F, 0x2D,           # transmit: RF POWER, MIC GAIN, MIC EQ, PROC, AMC LEVEL, MONI LEVEL, TXW
     0x48, 0x47, 0x0B, 0x0C, 0x41, 0x2B, 0x82,           # MOX, VOX, VOX GAIN, VOX DELAY, ANT, TUNER, ANT TUNE
     0x3D, 0x8C, PARK, _, _, _, 0x3E],                   # SWR SCAN, PARK FUNC
    [0x3F, 0x10, 0x12, 0x13, 0x11, 0x14, _,              # KEYER, CW SPEED, CW PITCH, BK-IN, BK-DELAY
     0x4C, 0x4B, 0x19, _, _, _, _,                       # CW SPOT, ZIN, DECODE
     0x16, 0x17, 0x18, _, _, _, _,                       # MESSAGE, RECORD, PLAY
     0x3D, _, _, _, _, _, 0x3E],
    [0x3F, 0x80, 0x62, 0x63, 0x6A, _, _,                 # CH STEP, RPT SHIFT, REV, HOME
     0x68, 0x67, 0x69, 0x6C, 0x7F, _, _,                 # SQL TYPE, TONE FREQ, DCS, T-CALL, DTMF
     0x6D, 0x6E, 0x5E, 0x65, 0x66, 0x83, 0x84,           # DG-ID TX, RX, HRI MODE, APRS S.LIST, M.LIST, BEACON, BCN-TX
     0x3D, 0x30, 0x31, 0x32, 0x33, 0x34, 0x88]]          # SETUP: RADIO, CW, OPERATION, DISPLAY, EXTENSION, APRS
from make_func_list import PAGES, CW_CURSOR                    # noqa: E402  the grouped list's order; OLD_PAGES the grid's
IN_LOOK = {D_COLOR, F_COLOR, T_COLOR, A_COLOR, 0x92, 0x93, 0x98, THEME}      # in CUSTOMIZE instead; THEME is what a look and an accent are
assert {i for x in PAGES for i in x} | IN_LOOK == {i for x in OLD_PAGES for i in x}, 'the list and LOOK must hold what the grid held'
PLACE = {i: (p, c) for p, ids in enumerate(PAGES) for c, i in enumerate(ids) if i not in (_, 0x3D, 0x3E, 0x3F)}
assert all(len(x) == 28 for x in PAGES) and sum(i not in (_, 0x3D, 0x3E, 0x3F) for x in PAGES for i in x) == len(PLACE), 'a cell twice'
PLACE[D_COLOR] = PLACE[SET]      # Yaesu's, and he has its place written in his handlers: LOOK's now
# Yaesu's painter of each , from his page lists at 0xFFEE13B2, 0xFFEE1485, 0xFFEE154A
PAINT = {i: 0xFFEE0000 | a for i, a in {
    0x3F: 0x1652, 0x3E: 0x16F7, 0x3D: 0x1695, _: 0x160F, 0: 0x25F0, 1: 0x2621, 2: 0x2652, 3: 0x26B9, 4: 0x2712, 5: 0x2743,
    0x48: 0x2166, 0x42: 0x17DC, 0x36: 0x18A5, 0x44: 0x1906, 0x08: 0x27DC, 0x09: 0x287C, 0x82: 0x2E3C, 0x2B: 0x2013, 
    0x49: 0x21BD, 0x4A: 0x21F7, 0x41: 0x1759, 0x2D: 0x2DD9, 0x0E: 0x2A1C, 0x07: 0x2774, 0x0A: 0x28E4, 0x47: 0x20B1, 0x0B: 0x294C,
    0x0C: 0x29B4, 0x0F: 0x2A4D, 0x10: 0x2A7E, 0x11: 0x2B2D, 0x12: 0x2BDE, 0x13: 0x2C3C, 0x14: 0x2C9A, 0x4B: 0x226D, 0x4C: 0x22DC,
    0x16: 0x2CF8, 0x18: 0x2DAC, 0x17: 0x2D57, 0x7F: 0x2533, 0x6C: 0x1F72, 0x62: 0x25A4, 0x63: 0x1CB4, 0x6D: 0x1A55, 0x6E: 0x1AFA,
    0x5E: 0x19B0, 0x65: 0x1B9E, 0x66: 0x1BE1, 0x83: 0x2E84, 0x84: 0x2EF7, 0x80: 0x237D, 0x68: 0x1DD6, 0x67: 0x1D29, 0x69: 0x1E8D,
    0x6A: 0x1F2F, 0x30: 0x2F6A, 0x31: 0x2F97, 0x32: 0x2FC4, 0x33: 0x2FF1, 0x34: 0x301E, 0x88: 0x304B}.items()}
PAINT.update({PARK: 'PARKC', MIC_TEST: 'MICC', 0x43: 'IPO', 0x19: 'DEC', 0x8C: 'SWR', 3: 'DCOL'})      # D-COLOR: its name, not Yaesu's number
PRESS = 0xFFE96A00                                  # Yaesu's functions: word 0x500 | id, cell, page, id, tap handler; 12 bytes each
IS_AMP, HAS_DEC, HAS_SWR = 0xFFEE54BD, 0xFFF88C18, 0xFFF10C45     # VHF/UHF: AMP, not IPO; SQ9PD's DECODE and SWR SCAN at hand: 1

COND = {'beq': 0, 'bne': 1, 'bgeu': 2, 'bltu': 3, 'bgtu': 4, 'bleu': 5, 'bge': 8, 'blt': 9, 'bgt': 10, 'ble': 11, 'bra': 14}
INV = {'beq': 'bne', 'bne': 'beq', 'bltu': 'bgeu', 'bgeu': 'bltu', 'blt': 'bge', 'bge': 'blt', 'bgt': 'ble', 'ble': 'bgt', 'bleu': 'bgtu', 'bgtu': 'bleu'}
def b(h): return ('', H(h))
def li(r, v): return ('li%d' % r, v)                # mov.l #imm32 or label, r
def call(v): return ('bsr', v)
def jump(v): return ('jmp', v)
def lab(n): return (n + ':', None)
def ld(r, addr): return [li(14, addr), ('', bytes([0x58, 0xE0 | r]))]       # movu.b [addr], r     (r14 used)
def st(addr, r): return [li(14, addr), ('', bytes([0xC3, 0xE0 | r]))]       # mov.b r, [addr]
def ctx(p, off, r, store=False):                                            # movu.b [[p] + off], r / mov.b r, ...    (r14, r15 used)
    return [li(14, p), b('ecee'), li(15, off), ('', bytes([0xFE, 0x0E, 0xF0 | r]) if store else bytes([0xFE, 0xCE, 0xF0 | r]))]
def imm(r, v): return ('', bytes([0x66, v << 4 | r]) if v < 16 else bytes([0x75, 0x40 | r, v]))



prog = [
    # ---- the grid's frame: which page (r1)
    lab('PG'), call('PAINT0'), b('6701'),                                                   # rtsd #4
    lab('E1'), *ld(1, PAGE), call(0xFFEE1334), call('LFR'), jump(0xFFEE12CF),
    lab('E2'), *ld(1, PAGE), call(0xFFEE1334), call('LFR'), jump(0xFFEE1321),

    lab('PAINT0'), b('6e69'), b('ef12'), b('751270'), b('75111c'),                          # pushm r6-r9 ; r2 = 112 * page, r1 = 28 * page
    li(7, 'PTRS'), b('4b27'), li(8, 'IDS'), b('4b18'), b('fb6a3e01'),                       # r6 = 318, the first cell's place
    lab('p1'), b('ec7e'), b('ef61'), b('610e'), ('beq', 'p2'), b('7f1e'), ('bra', 'p3'),    # r14 = its painter, r1 = place ; jsr r14
    lab('p2'), b('5882'), call('CELL'),                                                     # ours
    lab('p3'), b('6247'), b('6218'), b('62e6'), b('7606c602'), ('bne', 'p1'), b('6f69'), b('02'),       # 318 + 14 * 28 = 710
    lab('IPO'), b('7ea1'), call(IS_AMP), b('6101'), b('7eb1'), ('bne', 'ip'), jump(0xFFEE1831), lab('ip'), jump(0xFFEE186B),
    # SQ9PD's SWR SCAN (0xFFEE4E82) and DECODE (0xFFF88C2E) write to a fixed cell: the same at any place r1
    lab('SWR'), b('7ea1'), call(EMPTY), call(HAS_SWR), b('7eb2'), li(14, BUF), b('4b2e'), jump(0xFFF01663),
    # D-COLOR (Yaesu's cell, id 3): as ours, its name in 12 characters, by Yaesu's setting
    lab('DCOL'), b('7ea6'), li(14, BUF), b('4b1e'), b('f8e400'), b('f9e40103'), b('71e602'), *ld(1, SCOPE),
    b('755111'), ('bleu', 'dc1'), b('6601'), lab('dc1'), call('LD3'), b('63c1'), b('4b12'), b('ef61'), b('66c3'), b('7f8f'), b('7eb6'), b('02'),
    # frame data 6, low nibble (0xFFED7C05): 17 and 18, CRIMSON and OCEAN, send the colour whose 3D pictures they borrow (FIRE, AURORA);
    # data 0x89 bits 2-3 say which (make_main_meters.py; DISPLAY: freq/scope.c).  r14 only: r15 and r1 are the builder's
    lab('SC6'), li(14, SCOPE), b('58ee'), b('755e10'), ('bltu', 'sc9'), ('bne', 'sc1'), imm(14, 11), ('bra', 'sc9'), lab('sc1'), imm(14, 10),
    lab('sc9'), b('64fe'), b('02'),
    lab('DEC'), b('7ea1'), call(EMPTY), call(HAS_DEC), b('7eb2'), li(14, BUF), b('4b2e'), b('fd74d101'), b('fc0711'), b('76218000'),
    b('c3e1'), b('f9e40119'), b('02'),
    # MIC TEST's cell: r1 = its place.  Grey in CW, as MIC GAIN's (0xFFEE2774), and off then
    lab('MICC'), b('7ea6'), b('ef16'), call('MICG'), li(14, BUF), b('4b6e'), b('f8e400'), b('f9e401%02x' % MIC_TEST), b('71e602'), b('6101'), ('beq', 'mc1'),
    b('f8e480'), li(14, MICT), b('f8e400'),
    lab('mc1'), *ld(1, MICT), b('6111'), ('beq', 'mc2'), b('6601'),
    lab('mc2'), li(2, 'MTN'), b('63c1'), b('4b12'), b('ef61'), b('66c3'), b('7f8f'), b('7eb6'), b('02'),
    # -> r1 = 1 in CW (no microphone)
    lab('MICG'), imm(1, 2), call(ACTIVE), call(0xFFEC670F), b('6021'), b('6121'), ('bltu', 'mg1'), b('6601'), b('02'), lab('mg1'), b('6611'), b('02'),
    # ... tapped, or pressed with the knob on it: on or off at once, no banner
    lab('MTOG'), call('MICG'), b('6101'), ('bne', 'mt9'), li(14, MICT), b('58e1'), b('6411'), b('fd74d101'), b('c3e1'), b('6611'), jump(BEEP), lab('mt9'), b('02'),
    # the IF DSP's register 9 (0xFFEC05E8, 14[r0] here): bits 12-15 and 8-11 say what goes out for the two receivers' audio windows, 3 and 4 the
    # receivers, 2 the microphone after gain and EQ (hifi.bin 0x22D7E0, 0x22F700).  Only while FUNC's list is up on VOICE's page; else MIC TEST ends
    lab('MROUTE'), *ld(1, MICT), b('6101'), ('beq', 'mr9'), b('6111'), ('bne', 'mr8'), *ctx(CTX0, SCREEN, 1), b('6181'), ('bne', 'mr8'), *ld(1, PAGE), b('6121'), ('bne', 'mr8'),
    *ld(1, CURSOR), b('7551%02x' % CW_CURSOR), ('bgeu', 'mr8'),                              # the knob walked on to the CW tab, on the same page
    b('f909070022'), ('bra', 'mr9'), lab('mr8'), li(14, MICT), b('f8e400'),
    lab('mr9'), b('6651'), jump(ACTIVE),
    # one of our cells: r1 = its place, r2 = id
    lab('CELL'), li(14, BUF), b('4b1e'), b('f8e400'), b('c7e201'), b('ef21'), b('71e202'), jump('TEXT'),    # 0 = not grey, the id, the text
    # r1 = id, r2 = where: its value's name, 12 characters, zeros after it
    lab('TEXT'), b('7ea6'), b('ef26'), call('VALUE'), b('610e'), ('beq', 't9'),
    call('LNAM'), b('63c1'), b('4b12'), b('ef61'), b('66c3'), b('7f8f'),                      # r2 = names + 12 * value ; smovf
    lab('t9'), b('7eb6'), b('02'),
    # the same for the banner: F-COLOR's short names
    lab('BTXT'), b('7551%02x' % VISUAL), ('bne', 'u0'), jump('BTV'), lab('u0'), b('7551%02x' % F_COLOR), ('beq', 'u1'), jump('TEXT'),
    lab('u1'), b('7ea6'), b('ef26'), call('VALUE'), call('LNF'), b('63c1'), b('4b12'), b('ef61'), b('66c3'), b('7f8f'), b('7eb6'), b('02'),
    # r1 = id -> r14 = its record (0: not ours)
    lab('FIND'), li(14, 'TABLE'),
    lab('f1'), b('58ef'), b('471f'), ('beq', 'f9'), b('71ee10'), b('755fff'), ('bne', 'f1'), b('660e'),
    lab('f9'), b('02'),
    # r1 = id -> r1 = its value, r14 = its record
    lab('VALUE'), call('FIND'), b('610e'), ('beq', 'v9'), b('ede101'), b('6101'), ('bne', 'v1'),
    b('7eae'), call(MEM_GET), b('7ebe'), ('bra', 'v2'),                                        # no address: MEM DISPLAY
    lab('v1'), b('5811'), b('58ef'), b('755f%02x' % SET), ('beq', 'v0'), b('755f%02x' % A_COLOR), ('bne', 'v3'), b('75211f'),        # three in one byte: the colour ...
    lab('v3'), b('755f%02x' % VISUAL), ('bne', 'v4'), b('7eae'), call(V.GET), b('7ebe'), ('bra', 'v2'),      # make_main_visual.py
    lab('v4'), b('755f%02x' % DV_METER), ('bne', 'v5'), b('6861'), b('6411'), b('fd74d101'), ('bra', 'v2'),     # ... and not bit 6: the digital call's panel
    lab('v5'), b('755f%02x' % THEME), ('bne', 'v6'), call('THEMEV'), ('bra', 'v2'),                         # THEME: the preset that matches, else MIXED
    lab('v6'),                                           # AMMETER is bits 0-1 ...
    lab('v7'), b('755f%02x' % LINE_ID), ('bne', 'v2'), b('6841'), ('bra', 'v2'), lab('v0'), b('64f1'),                                              # ... and SCOPE LINE's picture the high half
    lab('v2'), b('59ef01'), b('47f1'), ('bltu', 'v9'), b('6601'),                           # an unknown value shows the first
    lab('v9'), b('02'),

    # -> r1 = the preset all five settings match, NT if none (MIXED); r14 kept
    lab('THEMEV'), b('6e25'), b('7eae'), call('THT'), b('6601'),
    lab('tv1'), *ld(3, FREQ), b('5824'), b('4734'), ('bne', 'tv8'),
    *ld(3, TEXT_COLOR), b('592401'), b('4734'), ('bne', 'tv8'),
    *ld(3, SCOPE), b('592402'), b('4734'), ('bne', 'tv8'),
    *ld(3, AUDIO_COLOR), b('75231f'), b('592403'), b('4734'), ('bne', 'tv8'),
    *ld(3, SCOPE_GRID), b('592404'), b('4734'), ('beq', 'tv9'),
    lab('tv8'), b('6252'), b('6211'), b('7551%02x' % NT), ('bltu', 'tv1'),
    lab('tv9'), b('7ebe'), b('6f25'), b('02'),
    # r1 = a preset: its five settings (A-COLOR's bits 6 and 7 stay)
    lab('APPLY'), b('ef13'), b('6c21'), b('4b31'), call('THT'), b('4b12'),
    b('5823'), *st(FREQ, 3), b('592301'), *st(TEXT_COLOR, 3), b('592302'), *st(SCOPE, 3),
    b('592303'), *ld(4, AUDIO_COLOR), b('7524e0'), b('5734'), *st(AUDIO_COLOR, 4), b('592304'), *st(SCOPE_GRID, 3), b('02'),
    # the FUNC knob on THEME, in the banner: the next preset, applied at once; from MIXED the first
    lab('KTH'), imm(1, THEME), call('VALUE'), b('7551%02x' % NT), ('bgeu', 'kt1'),
    *st(BARS, 1), li(3, BARS), imm(2, NT - 1), b('6601'), call(KNOB_STEP), *ld(1, BARS), ('bra', 'kt2'),
    lab('kt1'), b('6601'),
    lab('kt2'), jump('APPLY'),
    # ---- a tap: r1 = 0 on the report to act on, r2 = the id
    lab('TAP'), b('6101'), ('bne', 'a9'), jump('TAP2'),
    lab('a9'), b('02'),
    # r1 = id: the cursor to its cell on the page in front (DV METER is on FM/C4FM's)
    lab('SETCUR'), *ld(5, PAGE), b('75151c'), li(14, 'IDS'), b('4b5e'), b('6605'),
    lab('c1'), b('58ef'), b('6215'), b('621e'), b('471f'), ('beq', 'c2'), b('75551d'), ('bltu', 'c1'), b('02'),
    lab('c2'), li(14, CURSOR), b('c3e5'), b('02'),
    # r1 = id: open it
    lab('ACTL'), jump('LOPEN'), lab('ACT'), b('7551%02x' % SET), ('beq', 'ACTL'), b('7551%02x' % PARK), ('beq', 'PACT'), b('7551%02x' % MIC_TEST), ('beq', 'MACT'), b('7551%02x' % THEME), ('beq', 'OPEN'), b('7551%02x' % F_COLOR), ('beq', 'OPEN'), b('7551%02x' % T_COLOR), ('beq', 'OPEN'), b('7551%02x' % A_COLOR), ('beq', 'OPEN'),
    *st(FUNC, 1), li(14, 0x3C91E), b('f8e400'), b('6631'), call(BANNER),                     # the banner of id 3: popup 33
    b('6611'), call(BEEP), b('6615'), *ctx(CTX0, FRESH, 5, True), b('02'),
    # the dialog in mode 1, 2 or 3; Yaesu's routine (0xFFEF2A49) with ours around it
    lab('OPEN'), call('WAS'), b('7ea6'), b('ef16'), b('6612'), b('7551%02x' % F_COLOR), ('beq', 'o1'), b('6622'), b('7551%02x' % T_COLOR), ('beq', 'o1'), b('6632'), b('7551%02x' % A_COLOR), ('beq', 'o1'), b('6642'),
    lab('o1'), *st(DMODE, 2), li(14, 5201), call(0xFFEF2A4F),
    b('ef61'), *st(FUNC, 1), b('ef61'), call('PICKED'), *ctx(CTX0, DCUR, 1, True), b('7eb6'), b('02'),
    # r1 = id of a colour -> the palette's number of what is picked
    lab('PICKED'), b('7ea1'), call('VALUE'), b('7eb2'), b('7552%02x' % T_COLOR), ('bne', 'i8'),
    b('61a1'), ('bgeu', 'i9'), b('6221'), b('61a1'), ('bltu', 'i9'), b('60a1'), ('bra', 'i9'),              # 10-14 as they are
    lab('i8'), b('7552%02x' % F_COLOR), ('bne', 'i9'), b('75511e'), ('bltu', 'i9'), imm(1, 19),     # F-COLOR 30 and 31, DARKROOM's red and lime, have no tile: it opens on RED FADE, not on DEFAULT or BACK
    lab('i9'), b('02'),
    lab('OPEN0'), call('WAS'), li(14, DMODE), b('f8e400'), li(14, 5201), jump(0xFFEF2A4F),               # Yaesu's D-COLOR, from the grid ...
    lab('OPENK'), call('WAS'), li(14, DMODE), b('f8e400'), jump(POP_TIME),                                # ... and from the FUNC knob

    # ---- the dialog's frame: data 0x13C the mode << 4, 0x13E what is picked
    lab('DFRAME'), *ld(1, DMODE), b('7ea1'), b('6121'), ('beq', 'r2'), b('6131'), ('beq', 'r4'), b('6141'), ('beq', 'r5'), *ld(1, FREQ), ('bra', 'r3'),
    lab('r4'), *ld(1, AUDIO_COLOR), b('75211f'), ('bra', 'r3'),
    lab('r5'), imm(1, THEME), call('VALUE'), ('bra', 'r3'),          # THEME: NT (MIXED) ticks none
    lab('r2'), imm(1, T_COLOR), call('PICKED'),
    lab('r3'), li(14, BUF), b('cbe13f01'), b('7eb1'), b('6c41'), b('cbe13d01'), b('02'),   # mode << 4: DISPLAY wants the low nibble 0
    # how many tiles: r5
    lab('COUNT'), *ld(5, DMODE), b('6125'), ('beq', 'n2'), b('6115'), ('beq', 'n1'), b('6135'), ('beq', 'n3'), b('6145'), ('beq', 'n4'), imm(5, SCOPES), b('02'),
    lab('n4'), imm(5, NT), b('02'),
    lab('n3'), imm(5, AUDIOS), b('02'),
    lab('n1'), imm(5, 30), b('02'), lab('n2'), imm(5, 15), b('02'),
    # the knob: r1 = direction, signed byte
    lab('DKNOB'), b('6e67'), b('ef16'), b('6d86'), call('COUNT'), b('ef57'), b('6217'), *ctx(CTXE, DCUR, 1),
    b('6106'), ('ble', 'e1'), b('4771'), ('bgeu', 'e3'), b('6211'), ('bra', 'e3'),
    lab('e1'), ('beq', 'e3'), b('6101'), ('beq', 'e3'), b('6011'),
    lab('e3'), *ctx(CTXE, DCUR, 1, True), imm(1, 22), call(POP_TIME), call(POP_ARM), b('6f67'), b('02'),
    # the knob pressed: the tile under the cursor, DEFAULT or BACK; then Yaesu's way out
    lab('DPRESS'), call('COUNT'), *ctx(CTX0, DCUR, 1), b('4751'), ('bltu', 'h0'), ('bne', 'hb'), call('DFAC'), lab('h0'),
    *ld(5, DMODE), b('6105'), ('bne', 'h1'), *st(SCOPE, 1), ('bra', 'h9'),
    lab('h1'), call('STORE'),
    lab('h9'), jump(0xFFEF1928),
    lab('hb'), call(0xFFEF19AA), call('GBACK'), b('6702'),                                  # BACK: Yaesu's way out (0xFFEF1928), then the grid
    # ---- BACK: to the FUNC grid when the dialog was opened from it, else home as before
    lab('WAS'), b('7eaf'), li(14, CTX0), b('ecee'), b('59eeca'), li(15, FROMG), b('c3fe'), b('7ebf'), b('02'),   # FROMG = screen byte 202; r15 kept
    lab('BBACK'), call(0xFFEEE205),                                                            # its tap (0x1056, Yaesu's handler 0xFFEF6FF4): his key, then
    lab('GBACK'), *ld(1, FROMG), b('6605'), *st(FROMG, 5), b('755108'), ('bne', 'gb9'),
    *ctx(CTX0, POPUP, 1), b('755116'), ('beq', 'gb9'),                                        # still open: refused
    li(14, CTX0), b('ecee'), b('59eeca'), b('610e'), ('bne', 'gb9'),                          # something else is up
    b('6601'), call(0xFFF5F251), call(0xFFEED781), call(0xFFEF3B3D), call(0xFFEF0B9E),         # what the FUNC key does at home (0xFFEFEC88)
    li(14, CTX0), b('ecee'), b('f9e4ca08'), b('6605'), *ctx(CTX0, 138618, 5, True), b('6621'), call(0xFFF0986C),
    lab('gb9'), b('02'),
    lab('DFAC'), *ld(1, DMODE), b('6121'), ('beq', 'h2'), b('6601'), lab('h2'), b('02'),       # r1 = the mode's factory tile: AMBER is T-COLOR's third
    # a tap on DEFAULT is one on that tile, for the same dispatcher (make_freq_colors.py, WRAPPER)
    lab('DTAP'), b('6101'), ('bne', 'h3'), li(14, CTX0), b('ecee'), li(15, POPUP), b('fecefe'), b('755e16'), ('bne', 'h3'),
    *ld(1, DMODE), b('6101'), ('bne', 'h4'), imm(1, 0x45), jump(0xFFEEE205),
    lab('h4'), call('DFAC'), b('7211' '5100'), jump(0xFFEEE205), lab('h3'), b('02'),
    # r1 = the palette's number picked, by tap or knob
    lab('STORE'), *ld(5, DMODE), b('6125'), ('beq', 'g1'), b('6105'), ('beq', 'g0'), b('6135'), ('beq', 'g4'), b('6145'), ('beq', 'g5'), *st(FREQ, 1), ('bra', 'g2'),
    lab('g5'), call('APPLY'), ('bra', 'g2'),
    lab('g4'), *ld(5, AUDIO_COLOR), b('7525e0'), b('5715'), b('c3e5'), ('bra', 'g2'),         # and #-32, r5 ; or r1, r5: bits 6 and 7 stay
    lab('g0'), *st(SCOPE, 1), ('bra', 'g2'),                                                  # a tap on COLOR-13 to 16: F-COLOR's widgets
    lab('g1'), b('61a1'), ('bgeu', 'g3'), b('6281'), b('61a1'), ('bltu', 'g3'), b('60a1'), lab('g3'), *st(TEXT_COLOR, 1),
    lab('g2'), b('fb1ab80b'), jump(SAVE_IN),                                                  # saved in 3 s, as a menu item

    # ---- D-MARKER: the scope frame's marker bit (0xFFED7B43; r1 = 1 on, 0 off), and what a tap or the knob's press does (0xFFEF2A0A)
    lab('DMK'), *ld(1, MARKER), b('6121'), ('bne', 'dm9'), imm(1, 2), call(ACTIVE), li(14, VFO_MEM), b('4be1'), b('5811'), b('6111'), ('beq', 'dm9'), b('6601'),
    lab('dm9'), b('02'),
    lab('DMT'), *ld(1, MARKER), b('6211'), b('6131'), ('bltu', 'dt1'), b('6601'), lab('dt1'), *st(MARKER, 1), jump(0xFFEF2A30),       # OFF, ON, VFO, OFF

    # ---- the banner's text: r14 = the popup, 6[r0] the place (0xFFEDD70C)
    lab('BTEXT'), b('755e21'), ('beq', 'b1'), b('755e9e'), ('beq', 'b0'), jump(0xFFEDD712), lab('b0'), jump(0xFFEDD9FD),
    lab('b1'), b('6e67'), b('7100f0'), b('5d010f'), li(7, BUF), b('4b17'),                    # 16 bytes of stack ; 30[r0] = the caller's 6[r0]
    *ld(1, FUNC), li(14, BUF), b('cbe13c01'), b('ef02'), call('BTXT'),
    b('ef0e'), b('6603'), lab('b3'), b('58ef'), b('610f'), ('beq', 'b4'), b('621e'), b('6213'), b('6183'), ('bne', 'b3'),
    lab('b4'), b('6681'), b('4331'), b('4b71'), b('ef02'), b('7f8f'),                         # to the right in 8, as Yaesu's OFF
    b('710010'), b('6f67'), b('6702'),
    # ---- the FUNC knob: in the banner (0xFFF2D1D4), and at home (0xFFF2D3D2)
    lab('BKNOB'), b('b089'), b('755120'), ('beq', 'j3'), b('755121'), ('bne', 'j1'), *ld(1, FUNC), b('8882'), call('STEP'), b('6701'),
    lab('j3'), imm(1, D_MARKER), b('8882'), call('STEP'), b('6701'),                          # D-MARKER's own banner (FUNC held): Yaesu left its knob out
    lab('j1'), jump('BK2'),
    lab('HKNOB'), b('b189'), b('7551%02x' % PARK), ('bne', 'hk1'), b('6702'), lab('hk1'), b('61%x1' % D_MARKER), ('beq', 'l0'), b('6181'), ('beq', 'l8'), call('FIND'), b('610e'), ('beq', 'l1'), lab('l0'), b('8982'), call('STEP'), b('6702'),
    lab('l1'), jump('HK2'),
    lab('l8'), imm(1, 38), *ctx(CTXE, POPUP, 1, True), b('8981'), call(0xFFF2DDB7), b('6702'),        # MIC EQ: his banner, popup 38, whose knob is his own
    # r1 = id, r2 = direction: one step, and the banner up again
    lab('STEP'), b('6e67'), b('ef16'), b('ef27'), b('6d87'),
    b('61%x6' % D_MARKER), imm(1, 33), ('bne', 's0'), imm(1, 30 + D_MARKER), lab('s0'), *ctx(CTXE, POPUP, 1, True), call(POP_TIME), call(POP_ARM), b('fb1ab80b'), call(SAVE_IN),
    b('6601'), b('6107'), ('bgt', 's1'), b('6611'), lab('s1'), *ctx(CTXM, K_DIR, 1, True),   # 0 up, 1 down
    b('61%x6' % D_MARKER), ('bne', 's2'), li(3, MARKER), imm(2, 2), b('6601'), call(KNOB_STEP), ('bra', 's9'),       # OFF, ON, VFO
    lab('s2'), b('ef61'), call('FIND'), b('610e'), ('beq', 's9'), b('ede103'), b('7f11'), ('bra', 's9'),
    lab('s9'), b('6f67'), b('02'),
    # three settings in AMMETER's byte: r1 = id, r2 = its last value -> the stepped value in r2, the byte in r1
    lab('KAB'), b('7ea2'), call('VALUE'), *st(BARS, 1), b('7eb2'), li(3, BARS), b('6601'), call(KNOB_STEP), *ld(2, BARS), *ld(1, AMMETER), b('02'),
    lab('KLN'), imm(1, LINE_ID), imm(2, len(LINES) - 1), call('KAB'), b('6c42'), b('752103'),
    lab('ka1'), b('5721'), b('c3e1'), b('02'),                                                # or r2, r1 ; mov.b r1, [r14]: AMMETER
    lab('KGL'), li(3, GLYPH_AT), imm(2, len(GLYPHS) - 1), b('6601'), jump(KNOB_STEP),
    lab('KGR'), li(3, SCOPE_GRID), imm(2, len(GRIDS) - 1), b('6601'), jump(KNOB_STEP),
    # the colours: in the order of their dialog's tiles, and they stop at both ends as the others
    lab('KDC'), li(3, SCOPE), imm(2, SCOPES - 1), b('6601'), jump(KNOB_STEP),
    lab('KFC'), li(3, FREQ), imm(2, len(F_SHORT) - 1), b('6601'), jump(KNOB_STEP),
    lab('KTC'), imm(1, T_COLOR), call('PICKED'), *st(BARS, 1), li(3, BARS), imm(2, 14), b('6601'), call(KNOB_STEP),
    *ld(1, BARS), b('61a1'), ('bgeu', 'kt9'), b('6281'), b('61a1'), ('bltu', 'kt9'), b('60a1'),     # the tile back to the setting (as STORE)
    lab('kt9'), *st(TEXT_COLOR, 1), b('02'),
    lab('KAC'), *ld(1, AUDIO_COLOR), b('75211f'), *st(BARS, 1), li(3, BARS), imm(2, AUDIOS - 1), b('6601'), call(KNOB_STEP),
    *ld(2, BARS), *ld(1, AUDIO_COLOR), b('7521e0'), b('5721'), b('c3e1'), b('02'),       # and #-32, r1 ; or r2, r1: bits 6 and 7 stay
    lab('KSP'), li(3, SPOTS), b('6652'), b('6601'), jump(KNOB_STEP),
    lab('KDV'), imm(1, DV_METER), call('VALUE'), *st(BARS, 1), li(3, BARS), b('6612'), b('6601'), call(KNOB_STEP),
    *ld(2, BARS), b('fd74d201'), b('6c62'), *ld(1, AUDIO_COLOR), b('7521bf'), b('5721'), b('c3e1'), b('02'),      # xor #1, shll #6, r2 ; and #~64, r1

    # ---- the knob over the grid (0xFFF2E5C9): 6[r0] = the new cell, 7[r0] the direction, +-1
    lab('GKNOB'), b('8989'), call('LKN'), b('6101'), ('beq', 'kz'), b('6702'), lab('kz'), b('898a'), call('SWROW'), b('6101'), ('beq', 'k0'), b('6702'), lab('k0'),     # PMG's picker, a page of this screen (make_main_pmg.py)
    li(14, PAGE), b('58ef'), b('8981'), b('6121'), ('bge', 'k1'),
    b('6621'), b('610f'), ('beq', 'k7'), b('601f'), b('c3ef'), imm(1, 28), ('bra', 'k7'),      # before the first: the page before, its last
    lab('k1'), b('75511d'), ('blt', 'k2'), imm(1, 28), b('613f'), ('beq', 'k7'), b('621f'), b('c3ef'), b('6621'), ('bra', 'k7'),
    lab('k2'), b('eff5'), b('75151c'), li(2, 'IDS0'), b('4b25'),                              # r5 = the page's ids, by cursor
    lab('k3'), b('fec15f'), b('755fff'), ('beq', 'k6'),
    b('755f8c'), ('bne', 'k4'), b('7ea1'), b('7ea5'), call(HAS_SWR), ('bra', 'k5'),            # SQ9PD's two are passed over when not at hand
    lab('k4'), b('755f19'), ('bne', 'k7'), b('7ea1'), b('7ea5'), call(HAS_DEC),
    lab('k5'), b('6111'), b('7eb5'), b('7eb1'), ('beq', 'k7'),
    lab('k6'), b('898a'), b('4b21'), ('bra', 'k3'),                                          # over the empty cells
    lab('k7'), b('c70106'), jump(0xFFF2E780),
    # the knob pressed on the grid (0xFFF88039; the 12 bytes of stack are taken)
    lab('GPRESS'), call('LPR'), b('6101'), ('bne', 'm9'), *ld(1, PAGE), b('75111c'), li(5, 'IDS0'), b('4b15'), *ld(1, CURSOR), b('fec151'),
    b('75513e'), ('beq', 'm2'), b('75513d'), ('beq', 'm4'), b('75513f'), ('beq', 'm9'), b('7551ff'), ('beq', 'm9'),
    b('755188'), ('beq', 'm5'), b('7551%02x' % MIC_TEST), ('beq', 'm8'), b('7551%02x' % PARK), ('beq', 'm8'), b('755190'), ('bgeu', 'm3'), b('755143'), ('bne', 'm1'),
    call(IS_AMP), b('6111'), imm(1, 0x43), ('bne', 'm1'), imm(1, 0x45),
    lab('m1'), b('72110005'), call(0xFFEF1BA9), b('6703'),                                    # Yaesu's: his dispatcher
    lab('m3'), call('FIND'), b('610e'), ('beq', 'm9'), b('58e1'), lab('m8'), call('ACT'), lab('m9'), b('6703'),
    lab('m5'), imm(1, 10), call(0xFFEEF934), b('6703'),                                      # APRS SETTING, as Yaesu's last cell
    lab('m4'), call(0xFFEE4DF7), ('bra', 'm6'), lab('m2'), call(0xFFEE4DD7),                  # BACK, FWD
    lab('m6'), li(14, CURSOR), b('f8e402'), b('6703'),
    # FUNC held at home (0xFFF05E85): Yaesu opens popup 30 + the knob's function.  His ids end at 0x84; ours came out above every popup he
    # paints, and no screen frame went out again until V/M, BAND, MODE or a tap on the scope.  Ours: the dialog (ACT) or the banner, as a tap on their row
    lab('LONG'), b('b209'), b('7551%02x' % PARK), ('beq', 'lg3'), b('7ea1'), call('FIND'), b('7eb1'), b('610e'), ('bne', 'lg1'), b('71111e'), jump(0xFFF05E8A),
    lab('lg1'), *[x for i in (F_COLOR, T_COLOR, A_COLOR, THEME) for x in (b('7551%02x' % i), ('beq', 'lg2'))], imm(1, 33), jump(0xFFF05E8A),     # the banner, by his own way
    lab('lg2'), call('ACT'), lab('lg3'), jump(0xFFF05EA8),
    # which touches count on the air (0xFFEC8FA5, his list by widget at 0xFFEC9C7F): his PAGE key's do, 0xFE and 0xFF.  Our tabs (0xEA-0xEE) stand
    # (and the reports of METER LOOK, 0x4C5 on: the meter is held on the air too; behind them LOOK's and CUSTOMIZE's)
    # in its place, so they do too; without them MOX, keyed on the list, was out of a finger's reach from every other tab
    lab('AIR'), b('721e16ff'), b('615e'), ('bltu', 'ai1'), b('721e02ff'), b('612e'), ('bltu', 'ai1'), b('721e3bfb'), b('755e%02x' % (L.W + L.CODES - 0x4C5)), ('bltu', 'ai1'), jump(0xFFEC9CD9), lab('ai1'), jump(0xFFEC9E45),
    # a tap on the page cell: one page on, round
    lab('PTAP'), b('6101'), ('bne', 'q9'), li(14, CTX0), b('ecee'), b('59eeca'), b('618e'), ('bne', 'q9'),
    li(14, PAGE), b('58e1'), b('6211'), b('6431'), b('c3e1'), b('f9e40102'),
    b('6611'), jump(BEEP), lab('q9'), b('02'),
    # a tab of the FUNC list (func_list.c): r2 = its page, r3 the cursor.  As PTAP, but to that page at once: one frame, no pages between
    lab('TTAP'), b('6101'), ('bne', 'q9'), li(14, CTX0), b('ecee'), b('59eeca'), b('618e'), ('bne', 'q9'),
    b('6e23'), call('PCLOSE'), b('6f23'),                                                     # a value open in its row (func_list.c): done with it
    li(14, PAGE), b('c3e2'), b('c7e301'), li(14, MICT), b('f8e400'), b('6611'), jump(BEEP),       # another tab: MIC TEST ends
]
for n in range(4): prog += [lab('TAB%d' % n), b('66%d2' % n), b('6623'), jump('TTAP')]          # its first row
prog += [lab('TAB4'), b('6622'), imm(3, CW_CURSOR), jump('TTAP')]                              # CW, on page 2 after VOICE (make_func_list.py)
for i in [MIC_TEST, PARK] + [i for i, *_ in ITEMS[1:]]: prog += [lab('TAP%02X' % i), b('7542%02x' % i), jump('TAP')]      # D-COLOR's tap is Yaesu's

# FUNC's list shows a value box's value in the function's row, so its rows are tapped while one is
# open.  Second piece, in blank flash of its own: the first is full
BASE2 = 0xFFF93600
# Every row of FUNC's list that has a value is set by the knob too.  Yaesu's switches that only a tap turned over: up is on, down off.  Not MOX: a nudge of the knob would key the transmitter; nor TUNER
SWITCHES = [0x47, 0x63, 0x4C, 0x2D, 0x41]      # VOX, REVERSE, CW SPOT, TX WATCH, ANTENNA (1, 2): each opens his box, popup 30 + id, whose knob he left out.  Not TUNER
STEP_ID, TAP_VOX, DISPATCH, MODE_OF, ANT_OF = 0x80, 0xFFEFB8B2, 0xFFEF1BA9, 0xFFEC670F, 0xFFEC6B9B
# BACKLIGHT below 0.  His value stays 0-20 (0x500A) and gives 24-44 % (table at 0xFFE85C94);
# with it at 0, DARK is 1 more step down of DARK_STEP: 18 %.  No lower: at 12 % the light went out on a real radio.  Our RAM, cleared at power-up: never saved, so the radio always comes up at 0 or brighter
DIMMER, DARK, DARKEST, DARK_STEP, FULL_0 = 0x500A, 0x85FFF9, 1, 6, 24
assert FULL_0 - DARKEST * DARK_STEP >= 18
LIVE, T_LIVE = 0x85FF39, 0x96       # our RAM: the row of ours a tap or press left live (MIC TEST, PARK), 2.8 s as his boxes
sw = lambda n, ids, to: [x for i in ids for x in (b('75%s%02x' % (n, i)), ('beq', to))]
prog2 = [
    jump('PTICK'),                                    # PARK_TICK: make_main_boxes.py calls the piece's first address for every state frame
    # Yaesu's opening of a box (BANNER): with one open the next waited until its time was up, 2.8 s.  On the list the open one goes at once
    lab('BOPEN'), b('60408089'), li(14, CTX0), b('ecee'), b('59eeca'), b('618e'), ('bne', 'bo9'), call('PCLOSE'), lab('bo9'), jump(BANNER + 4),
    # his closing of a box knows popups 30 to 141; STEP's is 158: with it open the next row or tab was dead for its time
    lab('PCLOSE'), call(POP_CLOSE), *ctx(CTX0, POPUP, 1), b('75519e'), ('beq', 'pc1'), b('02'), lab('pc1'), jump(0xFFF303C8),
    # one of our rows tapped: r2 = the id.  Its value open already: one step on, from the last back to the first; else as before
    lab('TAP2'), *ctx(CTX0, POPUP, 1), b('755121'), ('bne', 'tp1'), *ld(1, FUNC), b('4712'), ('bne', 'tp1'), b('7552%02x' % SET), ('bne', 'AGAIN'),
    lab('tp1'), b('7ea2'), b('ef21'), call('SETCUR'), b('7eb1'), jump('ACT'),
    lab('AGAIN'), b('6e68'), b('ef26'), b('ef61'), call('VALUE'), b('ef17'), b('ef61'), b('6612'), call('STEP'), b('ef61'), call('VALUE'),
    b('4717'), ('bne', 'ag9'), b('754840'),                                                    # the last one: 64 steps down (they stop at the first)
    lab('ag1'), b('ef61'), b('fb26ff'), call('STEP'), b('6018'), ('bne', 'ag1'),
    lab('ag9'), b('6611'), call(BEEP), b('6f68'), b('02'),
    # PARK FUNC: on or off, by a tap, or a press with the list's knob on it; a value open on the home screen goes first.  The function's byte before HOLD: PTICK takes PARK without HOLD for parked
    lab('PTOG'), call('PCLOSE'), *ld(1, HOLD), b('7551%02x' % HELD_ON), ('beq', 'pt1'), *ld(1, FUNC), *st(PARKED, 1), imm(1, PARK), *st(FUNC, 1), imm(1, HELD_ON), ('bra', 'pt2'),
    lab('pt1'), *ld(1, PARKED), *st(FUNC, 1), b('6601'), lab('pt2'), *st(HOLD, 1), b('fb1ab80b'), call(SAVE_IN), b('6611'), jump(BEEP),
    # one click of the knob on one of his switches: r1 = id, r2 = direction.  Turned over by his own press, only if it is not what the knob asks for
    lab('SWSTEP'), b('6e67'), b('ef16'), b('6102'), ('bgt', 'ss1'), b('6607'), ('bra', 'ss2'), lab('ss1'), b('6617'),
    lab('ss2'), call('SWSTATE'), b('4771'), ('beq', 'ss9'),
    b('ef61'), b('72110005'), call(DISPATCH),
    lab('ss9'), b('ef61'), b('71111e'), lab('BOXON'), *ctx(CTXE, POPUP, 1, True), call(POP_TIME), call(POP_ARM), b('6f67'), b('02'),
    # r1 = id -> r1 = 1 on (ANTENNA: 2), 0 off
    lab('SWSTATE'), b('755147'), ('beq', 'sv1'), b('755141'), ('beq', 'sv2'), b('755163'), ('beq', 'sv3'), b('75514c'), ('beq', 'sv4'),
    *ctx(CTX0, 139365, 1), b('02'), lab('sv1'), *ld(1, 5201 + 15336), b('02'), lab('sv3'), *ctx(CTX0, 139369, 1), b('02'), lab('sv4'), *ctx(CTX0, 139199, 1), b('02'),
    lab('sv2'), imm(1, 2), call(ACTIVE), call(ANT_OF), b('6101'), ('beq', 'sv7'), lab('sv6'), b('6611'), lab('sv7'), b('02'),
    # STEP: the step of the mode in focus, as SETUP's CHANNEL STEP, AM's and FM's (his painter's choice, 0xFFEE23B7).  At home the knob on it tunes, as before
    lab('STPS'), b('6e67'), b('ef26'), b('6601'), b('6106'), ('bgt', 'st1'), b('6611'), lab('st1'), *ctx(CTXM, K_DIR, 1, True),
    imm(1, 2), call(ACTIVE), call(MODE_OF), li(3, 5201 + 14023), imm(2, 5), b('6141'), ('beq', 'st3'), b('6151'), ('beq', 'st3'),
    li(3, 5201 + 14024), b('6161'), ('beq', 'st3'), b('6171'), ('beq', 'st3'), b('61a1'), ('beq', 'st3'), b('61b1'), ('beq', 'st3'), b('755110'), ('bgeu', 'st3'),
    li(3, 5201 + 14022), imm(2, 3), lab('st3'), b('6601'), call(KNOB_STEP), b('fb1ab80b'), call(SAVE_IN), imm(1, STEP_ID + 30), jump('BOXON'),
    # the knob in his boxes and at home, where his own lists of them go on
    lab('BK2'), *sw('51', [i + 30 for i in SWITCHES], 'bk4'), b('75519e'), ('beq', 'bk5'), b('75518d'), ('beq', 'bk6'), jump(0xFFF2D1DC), lab('bk6'), jump(0xFFF2D37D),
    lab('bk4'), b('7111e2'), b('8882'), call('SWSTEP'), b('6701'), lab('bk5'), b('8882'), call('STPS'), b('6701'),
    lab('HK2'), *sw('51', SWITCHES, 'hk4'), b('75516f'), ('beq', 'hk5'), jump(0xFFF2D3DA), lab('hk5'), jump(0xFFF2D552),
    lab('hk4'), b('8982'), call('SWSTEP'), b('6702'),
    # -> r14 = the steps below 0, 0 when his value is not 0 (r14 only)
    lab('DARKBY'), li(14, DIMMER), b('58ee'), b('610e'), ('bne', 'da0'), li(14, DARK), b('58ee'), b('61%xe' % (DARKEST + 1)), ('bltu', 'da9'), lab('da0'), b('660e'), lab('da9'), b('02'),
    # frame data 0x13D, the backlight's drive in %: his table's, or ours.  He sends the table's first in one state of the screen (0xFFEDEA6E): not brighter than ours
    lab('DIMF'), call('DARKBY'), b('610e'), ('bne', 'df1'), li(14, DIMMER - 15289), jump(0xFFEDEA8A),
    lab('DIMF0'), call('DARKBY'), lab('df1'), b('63%xe' % DARK_STEP), b('7e1e'), b('71ee%02x' % FULL_0), jump(0xFFEDEA97),
    # its text (his formatter: r1 = the length, the text at 198220)
    lab('DIMT'), call('DARKBY'), b('610e'), ('bne', 'dt5'), li(14, DIMMER - 15289), jump(0xFFEDE61B),
    lab('dt5'), b('71ee30'), li(3, 198220), b('f8342d'), b('c73e01'), b('6621'), jump(0xFFEDE62A),
    # its knob: 3[r0] = the step, signed.  r1 = the place from -1, 0-21
    lab('DIMK'), call('DARKBY'), b('efe2'), *ld(1, DIMMER), b('4321'), b('62%x1' % DARKEST), b('06090103'), b('6101'), ('bge', 'dk1'), b('6601'),
    lab('dk1'), imm(3, 20 + DARKEST), b('4731'), ('ble', 'dk2'), b('ef31'), lab('dk2'), b('6602'), b('60%x1' % DARKEST), ('bge', 'dk3'), b('ef12'), b('7e12'), b('6601'),
    lab('dk3'), *st(DARK, 2), *st(DIMMER, 1), jump(0xFFF2D984),
    # CAT's DA: 0-20 as ever, and 0 is 0
    lab('DIMC'), li(14, DARK), b('f8e400'), li(14, DIMMER - 15289), jump(0xFFEAF9BB),
    # VOX tapped: he closed the list; now as its press, which leaves it open, its value in its row
    lab('TAPV'), b('6101'), ('bne', 'tx1'), li(14, 0x3C91E), b('f8e401'), lab('tx1'), jump(TAP_VOX),
    # ours without a box: live for as long as one would be
    lab('MACT'), call('GOLIVE'), jump('MTOG'), lab('PACT'), call('GOLIVE'), jump('PTOG'),
    lab('GOLIVE'), *st(LIVE, 1), imm(1, T_LIVE), b('fb2af00a'), jump(T_START),
    # the list's knob, r2 = direction: r1 = 1 when it was for the live row, and not to go to the next one
    lab('SWROW'), *ld(1, PAGE), b('75111c'), li(5, 'IDS0'), b('4b15'), *ld(1, CURSOR), b('fec151'), *ld(5, LIVE), b('4715'), ('bne', 'sr0'), b('6105'), ('beq', 'sr0'),
    b('6e67'), b('ef16'), b('ef27'), imm(1, T_LIVE), call(T_DONE), b('6101'), ('bne', 'sr9'), b('ef61'), call('GOLIVE'),
    b('7556%02x' % PARK), ('beq', 'sr2'), *ld(1, MICT), b('6107'), ('bgt', 'sr1'), b('6101'), ('beq', 'sr8'), call('MTOG'), ('bra', 'sr8'),
    lab('sr1'), b('6101'), ('bne', 'sr8'), call('MTOG'), ('bra', 'sr8'),
    lab('sr2'), call('PON'), b('6107'), ('bgt', 'sr3'), b('6111'), ('beq', 'sr8'), ('bra', 'sr4'), lab('sr3'), b('6131'), ('beq', 'sr8'),
    lab('sr4'), call('PTOG'),
    lab('sr8'), b('6611'), b('6f67'), b('02'), lab('sr9'), b('6f67'), lab('sr0'), b('6601'), b('02'),
    lab('PTICK'), call('LKTICK'), *ld(5, FUNC), *ld(1, HOLD), b('7551%02x' % HELD_ON), ('beq', 'pk1'), b('7555%02x' % PARK), ('bne', 'pk9'), imm(1, HELD_ON), *st(HOLD, 1),
    lab('pk1'), b('7555%02x' % PARK), ('beq', 'pk8'),
    *ctx(CTX0, POPUP, 1), b('fb2a') , b(BOX_MS.to_bytes(2, 'little').hex()), b('7551ff'), ('beq', 'pk6'), b('75515e'), ('bne', 'pk7'), lab('pk6'),    # its box is open (94: Yaesu's own, there all the time on the air)
    b('fb2a'), b(LIT_MS.to_bytes(2, 'little').hex()), li(14, CTX0), b('ecee'), b('59eeca'), b('610e'), ('bne', 'pk7'),     # the list, a menu
    *ld(1, AWAKE), b('4751'), ('bne', 'pk7'),                                                  # picked just now
    imm(1, T_PARK), call(T_DONE), b('6101'), ('beq', 'pk9'), imm(5, PARK), *st(FUNC, 5),
    lab('pk8'), *st(AWAKE, 5), lab('pk9'), b('02'),
    lab('pk7'), *st(AWAKE, 5), imm(1, T_PARK), jump(T_START),
    lab('PON'), *ld(1, HOLD), b('7551%02x' % HELD_ON), ('beq', 'po2'), b('6611'), b('02'),
    lab('po2'), b('6631'), b('02'),       # -> r1 = 1 free, 3 parked: the value's one letter, for which the display has a picture (custom.c, func_list.c)
    # the soft key in focus, a byte of the frame Yaesu draws his frame round the key for (0xFFED8C72, -> r14): parked for good, the key whose function
    # is awake is lit, that is when the knob turns something
    lab('FOCUS'), li(14, 0x83B1C0), b('ecee'), li(15, 139315), b('fecefe'), b('610e'), ('bne', 'fo9'),
    *ld(1, HOLD), b('7551%02x' % HELD_ON), b('660e'), ('bne', 'fo9'), *ld(1, FUNC), b('7551%02x' % PARK), b('660e'), ('beq', 'fo9'),
    li(15, 112861), b('6605'), lab('fo1'), b('58fe'), b('621f'), b('6215'), b('471e'), ('beq', 'fo8'), b('6165'), ('bne', 'fo1'), b('6605'),
    lab('fo8'), b('ef5e'), lab('fo9'), b('02'),
    # its cell in the list: r1 = its place
    lab('PARKC'), b('7ea6'), b('ef16'), li(14, BUF), b('4b6e'), b('f8e400'), b('f9e401%02x' % PARK), b('71e602'),
    call('PON'), li(2, 'PKN'), b('63c1'), b('4b12'), b('ef61'), b('66c3'), b('7f8f'), b('7eb6'), b('02'),
    lab('PKN'), b(b''.join(bytes([k]).ljust(12, b'\0') for k in range(4)).hex()),
    # its soft key's second line: r1 = the id, r2 = 11 letters to write (0: only asked), r3 = 1 there if it can be used now
    lab('SKEY'), b('7551%02x' % PARK), ('beq', 'sk1'), b('7551%02x' % LINE_ID), ('beq', 'sk5'), jump(0xFFF89A00),
    # WIDGET's: the picture's name
    lab('sk5'), b('6102'), ('beq', 'sk9'), b('6e68'), b('ef26'), b('6103'), ('beq', 'sk6'), b('f83401'), lab('sk6'), imm(1, LINE_ID), call('VALUE'), li(2, 'N%02X' % LINE_ID),
    b('63c1'), b('4b12'), b('ef61'), b('66b3'), b('7f8f'), ('bra', 'sk4'),
    lab('sk1'), b('6102'), ('beq', 'sk9'), b('6e68'), b('ef26'), b('ef37'), b('ef21'), b('6602'), b('66b3'), b('7f88'),
    b('6107'), ('beq', 'sk2'), b('f87401'), lab('sk2'), call('PON'), b('c361'), lab('sk4'), b('6f68'), lab('sk9'), b('6611'), b('02'),
    # ... tapped: his search for the function's record (0xFFF01906, r1 = the id) knows ours too
    lab('SKPR'), b('7551%02x' % PARK), ('beq', 'sp1'), b('7551%02x' % LINE_ID), ('beq', 'sp2'), jump(0xFFF0DC51), lab('sp1'), li(1, 'SKREC'), b('02'), lab('sp2'), li(1, 'SKREC2'), b('02'),
    # ... a tap on it: the next picture, from the last back to the first, no box and the FUNC knob left as it is
    lab('WNEXT'), b('6101'), ('bne', 'wn9'), call('PCLOSE'), imm(1, LINE_ID), call('VALUE'), b('6211'), b('61%x1' % len(LINES)), ('bltu', 'wn1'), b('6601'), lab('wn1'), b('6c41'),
    *ld(2, AMMETER), b('75220f'), b('5712'), *st(AMMETER, 2), b('fb1ab80b'), call(SAVE_IN), b('6611'), jump(BEEP), lab('wn9'), b('02'),
    lab('BTNS'), b((ROOT / 'firmware/decoded/main_sq9pd_v5.bin').read_bytes()[BUTTONS - FLASH:][:NB].hex() + '%02x%02x' % (PARK, LINE_ID)),
]
# Third piece: the theme sets, their names and presets, in blank flash after PMG (make_main_pmg.py); about 1.2 KB a set
BASE3 = 0xFFFB0000
prog3 = [
    lab('NF'), b(b''.join(n.encode().ljust(12, b'\0') for n in F_SHORT).hex()),               # the banner's names of F-COLOR, 12 bytes each
    lab('N%02X' % F_COLOR), b(b''.join(n.encode().ljust(12, b'\0') for n in ITEMS[1][1]).hex()),
    # the banner's text of VISUALIZER: BTXT's r1, r2
    lab('BTV'), b('7ea6'), b('ef26'), call('VALUE'), b('63c1'), li(2, 'NVB'), b('4b12'), b('ef61'), b('66c3'), b('7f8f'), b('7eb6'), b('02'),
    lab('N%02X' % VISUAL), b(b''.join(n.encode().ljust(12, b'\0') for n in V.NAMES).hex()), lab('NVB'), b(b''.join(n.encode().ljust(12, b'\0') for n in V.BANNER).hex()),
    # ---- theme sets.  r14 = one of our records -> r2 = its names in the set in use (r1, r14 kept)
    lab('LNAM'), b('ede202'), b('58e4'), li(15, STYLE_AT), b('58f3'), b('61%x3' % PALE), ('bltu', 'ln9'), b('6643'), li(15, 'LMAP'),
    lab('ln1'), b('ecf5'), b('4754'), ('beq', 'ln2'), b('71ff10'), b('7555ff'), ('bne', 'ln1'), lab('ln9'), b('02'), lab('ln2'), b('4b3f'), b('ecf2'), b('02'),
    lab('LNF'), call('LNAM'), li(15, STYLE_AT), b('58f3'), b('61%x3' % PALE), ('bgeu', 'ln9'), li(2, 'NF'), b('02'),
    lab('LD3'), li(14, 'ID3'), jump('LNAM'), lab('ID3'), b('0300000000000000'), ('ptr', 'N03'),
    lab('THT'), li(15, STYLE_AT), b('58ff'), li(2, 'THEMES'), b('61%xf' % PALE), ('bltu', 'th1'), b('722260'+'00'), lab('th1'), b('02'),       # the dark ones' presets, then the light ones', 96 bytes each
    *L.program(sys.modules[__name__]),
    lab('THEMES'), b(b''.join(bytes(v for t in x for v in t[1:]).ljust(96, b'\0') for x in [THEMES, LIGHT.POOL['themes']]).hex()),
    lab('LMAP'), *[x for i, k in ((D_COLOR, 'D'), (F_COLOR, 'F'), (T_COLOR, 'T'), (A_COLOR, 'A'), (THEME, 'TH'))
                   for x in (b('%02x000000' % i), *[('ptr', 'L%d%s' % (0, k)) for n in range(3)])], b('ff000000'),
    *[x for n, s in enumerate([LIGHT.POOL]) for k, v in LIGHT.NAMES(s).items()
      for x in (lab('L%d%s' % (n, k)), b(b''.join(w.encode().ljust(12, b'\0') for w in v + ['MIXED'] * (k == 'TH')).hex()))],
]


def image():
    data = bytearray(); at = {}
    size = lambda k, v: 0 if k.endswith(':') else len(v) if k == '' else 6 if k[:2] == 'li' else 4 if k in ('bsr', 'jmp', 'ptr') else 5
    def short(rows, n=12): return b''.join(x.encode().ljust(n, b'\0') for x in rows)
    names = [k for x in (prog, prog2, prog3) for k, _ in x if k.endswith(':')]; assert len(names) == len(set(names)), 'a label twice: %s' % {k for k in names if names.count(k) > 1}
    labels, pc = {}, BASE                             # every branch in its long form: the page is not a hot path
    for k, v in prog:
        if k.endswith(':'): labels[k[:-1]] = pc
        pc += size(k, v)
    base2 = pc + 3 & ~3
    pc = BASE2
    for k, v in prog2:
        if k.endswith(':'): labels[k[:-1]] = pc
        pc += size(k, v)
    pc = BASE3
    for k, v in prog3:
        if k.endswith(':'): labels[k[:-1]] = pc
        pc += size(k, v)
    def put(name, blob):
        while len(data) & 3: data.append(0)
        labels[name] = base2 + len(data); data.extend(blob)
    for i, names in CELLS:
        assert all(len(n) < 12 for n in names); 'N%02X' % i in labels or put('N%02X' % i, short(names))      # AMMETER's are in the second piece
    assert len(F_SHORT) == len(ITEMS[1][1]) and all(len(n) <= 8 for i, x in CELLS for n in (F_SHORT if i == F_COLOR else V.BANNER if i == VISUAL else x))      # the banner's
    put('IDS', bytes(i for ids in PAGES for i in ids)); labels['IDS0'] = labels['IDS'] - 1      # by cursor, 1-28
    put('PTRS', b''.join(struct.pack('<I', labels[f] if isinstance(f, str) else f) for ids in PAGES for f in (PAINT.get(i, 0) for i in ids)))
    rec = b''
    for i, names, addr, knob in ITEMS:
        rec += struct.pack('<BBHIII', i, len(names), 0, addr, labels['N%02X' % i], labels[knob] if isinstance(knob, str) else knob or 0)
    put('SCNAME', b''.join(b'%2d' % (k + 1) for k in range(SCOPES)))
    assert len(SCOPE_NAMES) == SCOPES and all(len(n) < 12 for n in SCOPE_NAMES)
    put('DMN', b'OFFON VFOOFF')                         # D-MARKER's values, three letters each, for his cell and his banner
    put('TABLE', rec + b'\xff' * 4)
    put('SKREC', struct.pack('<HBBII', 0x500 | PARK, 0, 0, PARK, labels['TAP%02X' % PARK]))
    put('SKREC2', struct.pack('<HBBII', 0x500 | LINE_ID, 0, 0, LINE_ID, labels['WNEXT']))
    put('MTN', short(['OFF', 'ON']))
    def emit(prog, base):
        out = bytearray()
        for k, v in prog:
            pc = base + len(out)
            if k.endswith(':'): continue
            to = labels[v] if isinstance(v, str) else v
            if k == '': out += v
            elif k[:2] == 'li': out += bytes([0xFB, int(k[2:]) << 4 | 2]) + struct.pack('<I', to)
            elif k in ('bsr', 'jmp'): out += bytes([5 if k == 'bsr' else 4]) + (to - pc & 0xFFFFFF).to_bytes(3, 'little')
            elif k == 'ptr': out += struct.pack('<I', to)
            elif k != 'bra' and k not in COND: raise KeyError(k)
            elif not -32768 <= to - pc - 2 < 32766: raise SystemExit(f'{k} {v} at 0x{pc:X}: too far, jump() from a place near by')      # was cut to 16 bits without a word
            elif k == 'bra': out += bytes([0x38]) + (to - pc & 0xFFFF).to_bytes(2, 'little') + b'\x03\x03'
            else: out += bytes([0x20 | COND[INV[k]], 5, 0x38]) + (to - pc - 2 & 0xFFFF).to_bytes(2, 'little')
        return bytes(out)
    out = emit(prog, BASE)
    assert BASE + len(out) <= base2
    return out.ljust(base2 - BASE, b'\x03') + bytes(data), labels, emit(prog2, BASE2), emit(prog3, BASE3)


def main(show=False):
    code, at, code2, code3 = image()
    v5 = (ROOT / 'firmware/decoded/main_sq9pd_v5.bin').read_bytes()
    runs = []
    def site(addr, old, label, op=4):                 # bra.a (4) or bsr.a (5), then nops
        old = H(old); assert v5[addr - FLASH:addr - FLASH + len(old)] == old, hex(addr)
        runs.append(['0x%08X' % addr, old.hex(), (bytes([op]) + (at[label] - addr & 0xFFFFFF).to_bytes(3, 'little')).ljust(len(old), b'\x03').hex()])
    site(0xFFEE1396, '61312013', 'PG')
    site(0xFFEE12A7, 'fbe251140000', 'E1'); site(0xFFEE12F9, 'fbe251140000', 'E2')
    site(0xFFEDD4E1, 'fbf251140000cafeb73b3f01', 'DFRAME', 5)
    site(0xFFED7C05, '5aeeb63b64fe', 'SC6', 5)
    site(0xFFEF2A49, 'fbe251140000', 'OPEN0')
    old = v5[0xFFF2D8EA - FLASH:][:7]; assert old[:3] == H('754116')
    runs.append(['0xFFF2D8EA', old.hex(), (old[:3] + b'\x05' + (at['OPENK'] - 0xFFF2D8ED & 0xFFFFFF).to_bytes(3, 'little')).hex()])
    site(0xFFEF7015, '05f071ff', 'BBACK', 5)              # BACK's tap
    site(0xFFF2D01F, '60408089', 'DKNOB'); site(0xFFEF18C7, 'fbe2d0b18300', 'DPRESS')
    site(0xFFEEDB79, 'fbe251140000cbe1b73b', 'STORE', 5)
    site(BANNER, '60408089', 'BOPEN')
    site(0xFFEDD70C, '755e9e3aee02', 'BTEXT')
    site(0xFFF2D1D4, 'b08975518d', 'BKNOB'); site(0xFFF2D3D2, 'b18975516f', 'HKNOB')
    site(0xFFF2E5C9, '898161112a3e', 'GKNOB')
    site(0xFFF88039, '048a9af6', 'GPRESS')
    site(0xFFF05E85, 'b20971111e', 'LONG')
    site(0xFFEC9CCE, '721e02ff612e2205386f01', 'AIR')
    word = lambda addr, old, new: runs.append(['0x%08X' % addr, struct.pack('<I', old).hex(), struct.pack('<I', new).hex()])
    site(0xFFED8C72, 'fbe2c0b18300eceefbfe332002fecefe', 'FOCUS', 5); site(0xFFF880DB, '04765bf8', 'SKPR'); site(0xFFF88D3D, '04c30c00', 'SKEY')                  # a soft key's value line
    word(0xFFF0CFF7, BUTTONS, at['BTNS'])                 # BUTTON SETUP: two more functions, the last (73 PARK FUNC, 74 WIDGET)
    runs.append(['0xFFF10FC5', '%06x' % int.from_bytes((BUTTONS & 0xFFFFFF).to_bytes(3, 'little'), 'big'), (at['BTNS'] & 0xFFFFFF).to_bytes(3, 'little').hex()])
    for a in (0xFFF0C7F6, 0xFFF0CFEE, 0xFFF0D03E):        # how many are known: the saved ones checked, the key's function, the item's text
        assert v5[a - FLASH] == 0x75; runs.append(['0x%08X' % (a + 2), '%02x' % NB, '%02x' % (NB + 2)])
    runs.append(['0xFFF0D0B9', '%02x' % (NB - 1), '%02x' % (NB + 1)])                          # the item's knob: the highest
    runs.append(['0xFFEE2703', '625ce8ff', struct.pack('<I', at['SCNAME']).hex()])      # D-COLOR's value in its cell: Yaesu's table has 12
    runs.append(['0xFFEB685E', '61a1', '61f1'])                                        # CAT SS03: COLOR-12 to 16 too (b-F)
    site(0xFFED7B43, '5ae1b53b', 'DMK', 5); site(0xFFEF2A0A, 'fbe251140000', 'DMT')
    for a in (0xFFEE2699, 0xFFEE5116):                    # his cell, his banner: the value itself (and #3), not '1 or else 0'; the names
        assert v5[a - FLASH:a - FLASH + 10] == H('611e1d3c03010c3c0300') and v5[a + 14 - FLASH:a + 20 - FLASH] == H('fbe2505ae8ff')
        runs.append(['0x%08X' % a, '611e1d3c03010c3c0300', '643ec70e030303030303'])
        runs.append(['0x%08X' % (a + 16), '505ae8ff', struct.pack('<I', at['DMN']).hex()])
    runs.append(['0xFFEB67DC', '6111', '6121'])                                        # CAT SS02: 0-2
    for i in [MIC_TEST, PARK] + [i for i, *_ in ITEMS[1:]]: word(KEYS + 4 * (0x500 + i), NOTHING, at['TAP%02X' % i])
    for n in range(L.CODES): word(KEYS + 4 * (L.W + n), NOTHING, at['LT%d' % n])
    word(KEYS + 4 * 0x547, TAP_VOX, at['TAPV'])
    site(0xFFEDEA84, 'fbe251140000', 'DIMF'); site(0xFFEDEA72, 'fbe2c0b50100', 'DIMF0'); site(0xFFEDE615, 'fbe251140000', 'DIMT')      # BACKLIGHT below 0
    site(0xFFF2D9C5, 'fbe251140000', 'DIMK'); site(0xFFEAF9B5, 'fbe251140000', 'DIMC')
    assert list(v5[0xFFE85C94 - FLASH:][:21]) == list(range(FULL_0, FULL_0 + 21))
    site(0xFFEC05E8, '6651054f6000', 'MROUTE', 5)
    word(KEYS + 4 * 0x0D5, NOTHING, at['PTAP']); word(KEYS + 4 * W_DEFAULT, NOTHING, at['DTAP'])
    for n in range(5): word(KEYS + 4 * (W_TAB + n), NOTHING, at['TAB%d' % n])
    # Yaesu's functions at their new places.  The press table first: it tells where each was
    def byte(addr, old, new):
        assert v5[addr - FLASH] == old, hex(addr)
        if old != new: runs.append(['0x%08X' % addr, '%02x' % old, '%02x' % new])
    was, handler, a = {}, [], PRESS
    while v5[a - FLASH] | v5[a + 1 - FLASH] << 8 != 0x5FF:
        ev, cell, page = struct.unpack_from('<HBB', v5, a - FLASH); i = 0x43 if ev == 0x545 else ev & 0xFF
        if cell and i in PLACE:
            was.setdefault((page, cell), i); handler.append((struct.unpack_from('<I', v5, KEYS + 4 * ev - FLASH)[0], cell, i))
            byte(a + 2, cell, PLACE[i][1] + 1); byte(a + 3, page, PLACE[i][0])
        a += 12
    # 'mov.b #cell, 15376[r14]': the CAT commands' (a page before it), then the tap handlers' (each after its handler's start)
    cat = taps = 0; o = v5.find(H('fae4103c'))
    while o >= 0:
        addr, cell = o + FLASH, v5[o + 4]
        if v5[o - 0x0B:o - 7] == H('fae40f3c'):
            i = was[v5[o - 7], cell]; byte(addr - 7, v5[o - 7], PLACE[i][0]); byte(addr + 4, cell, PLACE[i][1] + 1); cat += 1
        elif addr not in (0xFFEF1B05, 0xFFEF1B22):      # his knob press on BACK and FWD: not used now
            at_h, i = max((h, i) for h, c, i in handler if c == cell and h < addr); assert addr - at_h < 0x400, hex(addr)
            byte(addr + 4, cell, PLACE[i][1] + 1); taps += 1
        o = v5.find(H('fae4103c'), o + 1)
    assert (cat, taps) == (15, TAPS), (cat, taps)
    for addr, i, c in ((0xFFF88021, 0x8C, 17), (0xFFF88E69, 0x19, 18)):      # SQ9PD's own look at page and cursor: SWR SCAN, DECODE
        old = v5[addr - FLASH]; assert old == 0x61
        byte(addr + 1, v5[addr + 1 - FLASH], PLACE[i][0] << 4 | 0xF); assert v5[addr + 7 - FLASH:][:2] == H('750f'); byte(addr + 9, c, PLACE[i][1] + 1)
    byte(0xFFEE4E02, 0x2E, 0x1E)                      # BACK from page 1 too ...
    byte(0xFFEE16A1, 0x11, 0x01)                      # ... so it is grey on page 0, not 1
    k = 0xFFE8DFD1 - FLASH                            # banner time class by popup - 30: 33 stays up as long as D-LEVEL's
    runs.append(['0x%08X' % (k + 3 + FLASH), v5[k + 3:k + 4].hex(), v5[k:k + 1].hex()])
    for a, o, _ in runs: assert v5[int(a, 16) - FLASH:][:len(o) // 2].hex() == o, a
    assert v5[BASE - FLASH:][:len(code)] == b'\xff' * len(code)
    runs.append(['0x%08X' % BASE, 'ff' * len(code), code.hex()])
    assert v5[BASE2 - FLASH:][:len(code2)] == b'\xff' * len(code2)
    runs.append(['0x%08X' % BASE2, 'ff' * len(code2), code2.hex()])
    assert v5[BASE3 - FLASH:][:len(code3)] == b'\xff' * len(code3); runs.append(['0x%08X' % BASE3, 'ff' * len(code3), code3.hex()])
    row_names(); OUT.write_text(json.dumps({'name': "FUNC's four pages: CUSTOM and Yaesu's three in order, F-COLOR and T-COLOR (MAIN)",
        'description': 'A page before page 1 of the FUNC grid with the settings of the look; D-COLOR split into D-COLOR (scope), F-COLOR (frequency) and '
                       'T-COLOR (amber text). Built by tools/dev/make_main_custom.py.', 'runs': runs}, indent=1) + '\n')
    assert BASE + len(code) <= 0xFFF93100, 'into the band lookup (make_main_band.py)'
    assert BASE2 + len(code2) <= 0xFFF94000, 'into the safe save (make_main_safe.py)'
    assert BASE3 + len(code3) <= 0xFFFBF000, 'into the display line (make_main_line.py)'
    print(len(code), 'bytes ->', OUT.relative_to(ROOT), 'ends 0x%08X' % (BASE + len(code)))
    if show:
        import ctypes as C
        sys.path.insert(0, str(ROOT / 'emulator/rxmain')); from rxcpu import RXCPU
        cpu = RXCPU(); buf = cpu.map(BASE & ~0xFFF, 0x3000); C.memmove(C.addressof(buf) + (BASE & 0xFFF), code, len(code))
        names = {v: k for k, v in at.items()}; pc = BASE
        while pc < min(at['N90'], BASE + 4000):
            if pc in names: print(names[pc] + ':')
            l = cpu.dis(pc, 1); print(l); pc += len(l.split()[1]) // 2


if __name__ == '__main__': main('-v' in sys.argv)
