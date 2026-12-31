/* The grid behind the flat scope's trace, in nine looks: GRID on FUNC's
 * CUSTOM page, sent by MAIN in data 0x89 bits 0-1, 0x86 bit 5 and 0x88 bit 3.
 *   0 YAESU    Yaesu's own lines: hook_grid.S never gets here
 *   1 QUIET    the same lines, all one dark grey
 *   2 HORIZON  a glow rising from the trace's foot, the lines faint in it
 *   3 OPEN     no lines: the top edge, and a short tick where each vertical was
 *   4 RULER    no lines: a ruler hanging from the top edge, tenths and hundredths of the span
 *   5 LADDER   the level lines only, brighter toward the floor
 *   6 BLUEPRNT a navy field, steel-blue lines, a dot every 8 px
 *   7 AMBER    QUIET's lines in a dim amber
 *   8 WATER    QUIET's lines in a deep shade of the waterfall's own colour (D-COLOR)
 * Yaesu's grid painter (0x3D618) draws verticals, then horizontals, then the white foot, on GR0, under the layer the
 * trace is drawn on, and only when the screen is drawn anew.  So this costs nothing while the trace runs (in EXPAND,
 * one pixel looked at per update).  A new look, by the FUNC knob at home,
 * paints the grid again at the next update of the trace, with what the painter was last given (chaotic_grid_paint). */
#include "light.h"

#define RGB(r, g, b) ((u32)((r) >> 3 << 11 | (g) >> 2 << 5 | (b) >> 3))
#define QUIET   RGB(40, 42, 48)
#define MARK    RGB(110, 114, 124)
#define LINE_X0 4
#define LINE_X1 794

#define AMBER   RGB(96, 58, 12)
#define RTICK    RGB(80, 84, 92)
#define MAJOR   RGB(120, 124, 134)
#define NAVY    RGB(2, 10, 26)
#define DOT     RGB(16, 36, 66)
#define STEEL   RGB(34, 66, 112)
#define STRIP   ((const u16 *)IMG(0x2827BC))        /* the waterfall's 64 shades when D-COLOR is one of ours (freq/scope.c) */
#define STRIPS  ((const u16 *const *)IMG(0x2753D4)) /* Yaesu's: the strip of each colour, { w, h, pixels } */

u8 chaotic_grid_look;                    /* the last one MAIN sent: the PMG page's frames carry none */
static u16 top, mark; static u8 rows;          /* the grid's first row and height, from the first vertical: EXPAND's lines start 7 px lower */
static u16 water;                              /* WATER's colour, worked out as the grid is painted */
static u16 sig, sent;                          /* look and colour: a change paints the grid again */
static u8 again, painted;                      /* to be painted again; the painter's arguments are known */
static int args[5];                            /* its last ones for the flat scope (kind 0, or 1 in MULTI) */
static u16 *trace, *gfb;                       /* where the trace's first update after that painting drew; the grid's layer */

/* light: a pane, and the darker a line the brighter it was */
LCODE static u32 lc(u32 c)
{
    if (!STYLED) return c;
    if (c == NAVY) return lt_pane() | LIT_C;
    if (!LIGHT && chaotic_grid_look == 8) return c | LIT_C;          /* a dark style: the waterfall's shade as it is */
    static const u8 K[11] LDATA = {0, 4, 6, 8, 10, 12, 13, 14, 16, 17, 19};
    int r = (c >> 11) * 8, g = (c >> 5 & 63) * 4, b = (c & 31) * 8, m = r > g ? r : g, k = chaotic_grid_look;
    if (b > m) m = b;
    m = m > 159 ? 10 : m >> 4;
    return LT->mixc(lt_pane(), k == 6 ? RGB(24, 84, 186) : k == 7 ? RGB(196, 92, 0) : k == 8 || (k == 2 && LIGHT) ? LT->trace(0, (int)LT->d) : lt_i(0xFFFF), K[m]) | LIT_C;
}
/* c * k / 256 each, ordered dither (4x4 Bayer), as bands.c's */
static u16 glow(int x, int y, int t, int line)
{
    static const u8 bayer[16] = {0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5};
    static const u8 lo[3] = {2, 2, 3}, up[3] = {36, 40, 51}, ink[3] = {120, 124, 140};
    int d = bayer[(y & 3) << 2 | (x & 3)], c[3];
    for (int i = 0; i < 3; i++) {
        int v = lo[i] * 256 + up[i] * t;                         /* 8.8 */
        v += (ink[i] * 256 - v) * line >> 8;
        c[i] = i == 1 ? (v + d * 64) >> 10 : (v + d * 128) >> 11;
    }
    return (u16)lc((u32)(c[0] << 11 | c[1] << 5 | c[2]));
}

/* columns x0 to x1 of row y: the dither repeats every 4, so four colours do */
static void glow_row(u16 *fb, int y, int x0, int x1, int t, int line)
{
    u16 *p = fb + y * SCREEN_W, c[4];
    for (int x = 0; x < 4; x++) c[x] = glow(x, y, t, line);
    for (int x = x0; x < x1; x++) p[x] = c[x & 3];
}

/* D-COLOR as Yaesu's setter has it: data 6, and data 0x89 bits 2-3 for CRIMSON and OCEAN (freq/scope.c) */
static int dcolor(void) { int c = FRAME(6) & 15; return FRAME(0x89) >> 2 & 3 ? 16 : c; }

/* a deep shade of the waterfall's colour, no brighter than 104 in any channel */
static u16 water_colour(void)
{
    int c = dcolor();
    const u16 *s = c >= 12 ? STRIP : (const u16 *)((const u32 *)STRIPS[c])[1];
    u32 v = s[52], r = (v >> 11) << 3, g = (v >> 5 & 63) << 2, b = (v & 31) << 3, m = r > g ? r : g;
    if (b > m) m = b;
    if (m > 104) { r = r * 104 / m; g = g * 104 / m; b = b * 104 / m; }
    return (u16)RGB(r, g, b);
}

void chaotic_grid_look_tick(void)
{
    if (!METER_BLOCK()) return;
    int k = (FRAME(0x89) & 3) | (FRAME(0x86) >> 5 & 1) << 2 | (FRAME(0x88) >> 3 & 1) << 3;
    chaotic_grid_look = (u8)(k > 8 ? 0 : k);
    if (STYLED && !chaotic_grid_look) chaotic_grid_look = 9;        /* Yaesu's own, on the pane */
    u16 n = (u16)(chaotic_grid_look | (chaotic_grid_look == 8 || (chaotic_grid_look == 2 && LIGHT) ? dcolor() << 4 : 0) | STYLED << 9);
    if (n != sig) { if (sent) again = 1; sig = n; }
    sent = 1;
}

/* Yaesu's two calls of the painter that draw the flat scope's grid (0x3DD24, 0x3DD9C; tools/redesign.py CALLS) */
typedef int (*grid_paint_t)(int kind, int y, int x, int size, int unused);
#define grid_paint ((grid_paint_t)IMG(0x3D618))
int chaotic_grid_paint(int k, int y, int x, int size, int u)
{
    if (k <= 1) { args[0] = k; args[1] = y; args[2] = x; args[3] = size; args[4] = u; painted = 1; trace = 0; again = 0; }
    return grid_paint(k, y, x, size, u);
}

/* Yaesu's painter draws over what is there: the old look goes first (HORIZON's glow stayed under OPEN) */
static void wipe(void)
{
    if (gfb && rows) fill_rect(gfb, 0, top, LINE_X0, LINE_X1 + 1 - LINE_X0, rows);
}

/* from the flat trace (fast.c), before it draws at dst: the grid again, if the look changed and this is the scope it was painted for */
void chaotic_grid_redo(u16 *dst)
{
    if (!trace) trace = dst;
    if (!again || !painted || dst != trace) return;
    again = 0;
    wipe();
    grid_paint(args[0], args[1], args[2], args[3], args[4]);
}

/* one vertical: n is its number */
void chaotic_grid_v(u16 *fb, int y, int x, int h, int n)
{
    int k = chaotic_grid_look;
    if (!n) { top = (u16)y; mark = (u16)x; rows = (u8)h; gfb = fb; if (k == 8) water = water_colour(); if (STYLED) fill_rect(fb, lt_pane() | LIT_C, y, LINE_X0, LINE_X1 + 1 - LINE_X0, h); }
    if (k == 9) { fill_rect(fb, lc(RTICK), y, x, 1, h); return; }
    if (k == 1 || k >= 7) { fill_rect(fb, lc(k == 1 ? QUIET : k == 7 ? AMBER : water), y, x, 1, h); return; }
    if (k == 3) { fill_rect(fb, lc(MARK), y + 1, x, 1, 4); return; }
    if (k == 5) return;
    if (k == 4) {
        if (!n)
            for (int i = 0; i <= 100; i++) {
                int t = i % 10 ? i % 5 ? 3 : 7 : 12;
                fill_rect(fb, lc(i % 10 ? RTICK : MAJOR), y, LINE_X0 + i * (LINE_X1 - LINE_X0) / 100, 1, t < h ? t : h);
            }
        return;
    }
    if (k == 6) {
        if (!n) {
            fill_rect(fb, lc(NAVY), y, LINE_X0, LINE_X1 + 1 - LINE_X0, h);
            for (int r = 0; r < h; r += 8)
                for (int c = LINE_X0; c <= LINE_X1; c += 8) fb[(y + r) * SCREEN_W + c] = (u16)lc(DOT);
        }
        fill_rect(fb, lc(STEEL), y, x, 1, h);
        return;
    }
    for (int r = 0; r < h; r++) {
        int t = r * r * 256 / (h * h);
        if (!n) glow_row(fb, y + r, LINE_X0, LINE_X1 + 1, t, 0);
        fb[(y + r) * SCREEN_W + x] = glow(x, y + r, t, 41);
    }
}

/* one horizontal: n is its number */
void chaotic_grid_h(u16 *fb, int y, int x, int w, int n)
{
    int k = chaotic_grid_look;
    if (k == 9) { fill_rect(fb, lc(RTICK), y, x, w, 1); return; }
    if (k == 1 || k >= 6) { fill_rect(fb, lc(k == 1 ? QUIET : k == 6 ? STEEL : k == 7 ? AMBER : water), y, x, w, 1); return; }
    if (k == 3 || k == 4) { if (!n) fill_rect(fb, lc(k == 3 ? QUIET : RTICK), top, x, w, 1); return; }
    if (k == 5) {
        int r = rows ? (y - top) * 256 / rows : 0;
        fill_rect(fb, lc(RGB(30 + 42 * r / 256, 32 + 44 * r / 256, 38 + 50 * r / 256)), y, x, w, 1);
        return;
    }
    int r = y - top;
    glow_row(fb, y, x, x + w, r * r * 256 / (rows * rows), 72);
}

/* EXPAND, with every update of the trace (y = its top row): the ATT row's clear wipes the part of GR0 the taller grid
 * grew into.  SQ9PD draws its own grid over the trace every time instead; ours is painted again when it is gone */
void chaotic_grid_over(u16 *fb, int y)
{
    (void)fb;
    if (y != 0xA6) return;
    int at = (y + (chaotic_grid_look == 5 ? 0 : 1)) * SCREEN_W + mark;     /* LADDER has no vertical: its top line */
    if (top == y && fb_from_handle(GR0_HANDLE)[at] && !again) return;
    if (again) wipe();
    again = 0; grid_paint(0, 0xEB, 1, 1, 0);
}
