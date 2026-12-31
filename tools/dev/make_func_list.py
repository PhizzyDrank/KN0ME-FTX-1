"""FUNC's pages as a grouped list.

One table, GROUPS, says what each page holds, in order, under which heading, by which name.  It feeds both halves:
  - MAIN: make_main_custom.py builds its PAGES (the cells MAIN sends, the knob's walk, the tap handlers) from it, in list order;
  - DISPLAY: this script writes patches/kn0me/display/src/func_list.h, the places of the tabs, headings, rows and keys
    (func_list.c draws them and answers their taps).
The names are full words where they fit at the normal size, a short word where not.  Yaesu's label table (cells of his, the status bar's word, the banner) is not touched.

    .venv/bin/python tools/dev/make_func_list.py [-v]"""
import itertools, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / 'patches/kn0me/display/src/func_list.h'

KEY = 'key'                                         # a group drawn as a strip of keys along the bottom
WIDE = 'wide'                                       # a group whose rows are two columns wide
# Full screen with ALL MODES: five tabs, each a list of
# columns, each column a list of groups; a page of MAIN's can hold two tabs (TAB_PAGE): VOICE and CW share MAIN's page 2
TABS = ['CUSTOM', 'ALL MODES', 'VOICE', 'CW', 'FM/C4FM']
TAB_PAGE = [0, 1, 2, 2, 3]
COLS = [
    [[('', [(0x96, 'LOOK')])],                              # one tile, three rows high: all that was STYLE, THEME, the colours, GRID and the ring's is behind it
     [('SCOPE', [(0, 'LEVEL'), (1, 'PEAK'), (2, 'MARKER'), (0x99, 'SPOTS')])],
     [('EXTRAS', [(0x9B, 'VISUALIZER'), (0x9E, 'WIDGET'), (0x9F, 'GLYPH')])],              # EXTRAS, not PICTURES.  WIDGET: the picture in the caption row (scope_line.inc)
     [('SCREEN', [(5, 'BACKLIGHT'), (4, 'CONTRAST'), (0x97, 'MEMORY'), (0x94, 'RING DIMMER')])]],      # CONTRAST: the whole screen's
    [[('RECEIVE', [(0x42, 'ATTENUATOR'), (0x43, 'PREAMP'), (0x44, 'AGC')]), (None, WIDE, [(0x1A, 'PARK FUNCTION KNOB')])],      # PARK FUNC: no room for a heading over a fourth row
     [('NOISE', [(0x49, 'BLANKER'), (0x4A, 'REDUCTION'), (0x36, 'NOTCH')])],
     [('TRANSMIT', [(0x0E, 'RF POWER'), (0x48, 'MOX'), (0x2D, 'TX WATCH')])],
     [('ANTENNA', [(0x41, 'ANTENNA'), (0x2B, 'TUNER'), (0x82, 'TUNE'), (0x8C, 'SWR SCAN')])],
     [('SETUP', KEY, [(0x30, 'RADIO'), (0x31, 'CW'), (0x32, 'OPERATION'), (0x33, 'DISPLAY'), (0x34, 'EXTENSION'), (0x88, 'APRS')])]],
    [[('MICROPHONE', [(0x07, 'MIC GAIN'), (0x08, 'MIC EQ'), (0x09, 'PROCESSOR'), (0x0A, 'AMC LEVEL'), (0x0F, 'MONITOR')])],      # MONITOR here, not under TRANSMIT
     [('VOX', [(0x47, 'VOX'), (0x0B, 'GAIN'), (0x0C, 'DELAY')])],
     [('TEST', WIDE, [(0x46, 'MIC TEST')])]],                               # its picture under it: mic_tick in func_list.c
    [[('KEYER', [(0x10, 'KEYER'), (0x12, 'SPEED'), (0x13, 'PITCH')])],
     [('BREAK-IN', [(0x11, 'BREAK-IN'), (0x14, 'DELAY')])],
     [('TUNING', [(0x4C, 'CW SPOT'), (0x4B, 'ZERO-IN')]), ('DECODER', [(0x19, 'DECODER')])],
     [('MEMORY KEYER', [(0x16, 'MESSAGE'), (0x17, 'RECORD'), (0x18, 'PLAY')])]],
    [[('REPEATER', [(0x80, 'STEP'), (0x62, 'SHIFT'), (0x63, 'REVERSE'), (0x6A, 'HOME')])],
     [('C4FM', [(0x6D, 'DG-ID TX'), (0x6E, 'DG-ID RX'), (0x5E, 'WIRES-X'), (0x9C, 'DV METER')])],           # DV METER: the C4FM panel's switch
     [('TONE', [(0x68, 'SQUELCH'), (0x67, 'FREQ'), (0x69, 'DCS CODE'), (0x6C, 'TONE CALL'), (0x7F, 'DTMF')])],
     [('APRS', [(0x65, 'STATIONS'), (0x66, 'MESSAGES'), (0x83, 'BEACON'), (0x84, 'SEND BEACON')])]]]
TAB_GROUPS = [[g for col in t for g in col] for t in COLS]
GROUPS = [[g for t, q in zip(TAB_GROUPS, TAB_PAGE) if q == p for g in t] for p in range(4)]      # MAIN's pages, in list order
ALIAS = {0x43: 0x45}                                 # the same row under another id: IPO is AMP on VHF/UHF (MAIN's IPO painter)

# MAIN's cells: 0 the page cell, 21 BACK (not on the first page), 27 FWD (not on the last); the list fills 1-20, then 22-26,
# rows first, then keys (the SETUP keys are cells like the others: they sit on page 1 now, where FWD keeps cell 27)
_ = 0xFF
def cells(page):
    c = [_] * 28; c[0] = 0x3F
    if page: c[21 if page < 3 else 27] = 0x3D           # the last page's last cell is never empty: MAIN's knob walks empty cells to it (make_main_custom.py GKNOB)
    if page < 3: c[27] = 0x3E
    rows = [i for g in GROUPS[page] if g[1] != KEY for i, _n in g[-1]] + [i for g in GROUPS[page] if g[1] == KEY for i, _n in g[-1]]
    free = [k for k in range(1, 28) if c[k] == _]
    assert len(rows) <= len(free)
    for i, k in zip(rows, free): c[k] = i
    return c
PAGES = [cells(p) for p in range(4)]
# the CW tab's first row: MAIN's cursor there (cell + 1) when it is tapped (make_main_custom.py, TAB4)
CW_CURSOR = PAGES[2].index(TAB_GROUPS[3][0][-1][0][0]) + 1

# ---- DISPLAY's places: the whole screen below the top bar (y 30-479); MAIN's home screen is not drawn while the list is up (func_list.c)
TOP, TAB_H, BOTTOM, HEAD, RH, COL_W, TAB_W = 32, 64, 479, 20, 66, 200, 160
Y0, GAP = TOP + TAB_H + 4, 8
K_TAB, K_HEAD, K_ROW, K_KEY = 0, 1, 2, 3

def layout(t):
    e = []
    for c, col in enumerate(COLS[t]):
        if col[0][1] == KEY:                          # a strip of keys along the bottom, as tall as a row
            h, _k, items = col[0]; ky = BOTTOM + 1 - RH - 2
            e.append((K_HEAD, 0, h, 0, ky - HEAD, 800, HEAD))
            w = 800 // len(items)
            for k, (i, n) in enumerate(items): e.append((K_KEY, i, n, k * w, ky, w if k < len(items) - 1 else 800 - k * w, RH))
            continue
        x, y = c * COL_W, Y0
        for h, *how, items in col:
            w = COL_W * (2 if how else 1)
            if h == '': y += HEAD                            # no heading, its room kept
            elif h: e.append((K_HEAD, 0, h, x, y, w, HEAD)); y += HEAD
            else: y += GAP                               # a row on its own: set off by a gap
            for i, n in items: e.append((K_ROW, i, n, x, y, w, RH)); y += RH
    return e

def main():
    names, off, ents, starts = [], {}, [], []
    def name(s):
        if s not in off: off[s] = sum(len(t) + 1 for t in names); names.append(s)
        return off[s]
    for t in range(len(TABS)):
        e = layout(t)
        starts.append(len(ents))
        ents.append((K_TAB, t, name(TABS[t]), t * TAB_W, TOP, TAB_W, TAB_H))
        ents += [(k, i, name(n), x, y, w, h) for k, i, n, x, y, w, h in e]
        if '-v' in sys.argv: print(f'tab {t} {TABS[t]}: MAIN page {TAB_PAGE[t]}, {sum(1 for x in e if x[0] == K_ROW)} rows')
    starts.append(len(ents))
    for k, i, _n, x, y, w, h in ents: assert TOP <= y and y + h <= BOTTOM + 1 and x + w <= 800, (k, i, x, y, w, h)
    blob = b''.join(s.encode('ascii') + b'\0' for s in names)
    # six bytes an entry: y is always even, the height follows from the kind, the width is one of a few
    widths = sorted({e[5] for e in ents}); assert len(widths) <= 8 and all(not e[4] & 1 and e[2] < 1024 for e in ents)
    assert all(e[6] == {K_TAB: TAB_H, K_HEAD: HEAD, K_ROW: RH, K_KEY: RH}[e[0]] for e in ents)
    L = ['/* Generated by tools/dev/make_func_list.py: do not edit. FUNC as a grouped list (func_list.c). */',
         f'#define FL_TOP {TOP}', f'#define FL_BOTTOM {BOTTOM}', f'#define FL_TAB_H {TAB_H}', f'#define FL_NT {len(TABS)}',
         f'#define FL_CW_CURSOR {CW_CURSOR}',
         f'enum {{ FL_TAB = {K_TAB}, FL_HEAD = {K_HEAD}, FL_ROW = {K_ROW}, FL_KEY = {K_KEY} }};',
         'struct fl_e { u8 id, y2; u16 x : 10, wi : 3; u16 name : 10, kind : 2; };                      /* y2: half of y */',
         f'static const u16 FL_W[] = {{' + ', '.join(map(str, widths)) + '};',
         f'static const u8 FL_H[] = {{{TAB_H}, {HEAD}, {RH}, {RH}}};     /* by kind */',
         'static const struct fl_e FL_E[] = {']
    L += [f'    {{0x{i:02X}, {y // 2}, {x}, {widths.index(w)}, {n}, {k}}},' for k, i, n, x, y, w, h in ents]
    L += ['};', 'static const u8 FL_ALIAS[][2] = {' + ', '.join(f'{{0x{a:02X}, 0x{b:02X}}}' for a, b in ALIAS.items()) + '};',
          f'static const u8 FL_START[{len(TABS) + 1}] = {{' + ', '.join(map(str, starts)) + '};',
          f'static const u8 FL_PAGE[{len(TABS)}] = {{' + ', '.join(map(str, TAB_PAGE)) + '};     /* MAIN\'s page of each tab */',
          'static const char FL_NAMES[] =']
    for k in range(0, len(names), 6): L.append('    ' + ' '.join('"' + t + '\\0"' for t in names[k:k + 6]))
    L[-1] += ';'
    OUT.write_text('\n'.join(L) + '\n')
    print(f'{OUT.relative_to(ROOT)}: {len(ents)} entries, {len(blob)} bytes of names')

if __name__ == '__main__':
    main()
