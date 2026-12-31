/* KN0ME-FTX-1: the AGC key of the ATT row shows how far the AGC has the gain down: AGC, under it the setting's first letter
 * and right beside it the dB, as tall as the row's other values, the two centred as one under AGC, and a slim column at its right that fills from the top as the gain goes down, 66 dB in all.
 *
 * Data 0x30 (MAIN) and 0x31 (SUB), tools/dev/make_main_line.py: receiver << 7 | steps of 1.5 dB + 1, the deepest of a quarter of a second; 0 = the DSP
 * does not say (an older file): Yaesu's key.  Drawn by Yaesu's own painter of the row (hook_fm_boxes.S), so where he leaves the row alone (FUNC's list, a pick,
 * dual), this does too.  On the air it holds still. */
#include "light.h"
#define AGF_AT __attribute__((section(".rodata5")))
#include "agc_font.h"
#define RGB(r, g, b) ((u16)(((r) >> 3) << 11 | ((g) >> 2) << 5 | (b) >> 3))
#define T5 __attribute__((section(".text5"), noinline))
#define R5 __attribute__((section(".rodata5")))

#define stock_label ((void (*)(u16 *fb, int y, int x, const void *))IMG(0x62818))
void chaotic_value_sprite(u16 *fb, int y, int x, const void *s);            /* custom.c: T-COLOR */
int chaotic_any_tx(void);
extern u16 chaotic_amber;
#define NOW      ((const u8 *)0x606E3CD4u)                                  /* the frame being drawn; the mirror follows after it (custom.c) */
#define KEY_FACE ((const u16 *)IMG(0xDCFD4))                                /* the row's background, a colour a line (rd_grid.c) */
#define WORDS    (*(const void *const *const *const volatile *)0x607C2A68u) /* OFF, SLOW, FAST, MID, AUTO: the painter's own table */
#define FIGURE_C RGB(232, 233, 238)
#define UNLIT_C  RGB(52, 54, 58)
#define FACE(r)  (STYLED ? (u16)lt_key(r, 68) : KEY_FACE[r])
#define MIDDLE 49                                                           /* of AGC and the value: between the key's left edge and the column */
#define ROWS 50
#define FULL 44                                                             /* steps from the first row to the last: 66 dB; past it the column stays full, the figure goes on */

static u8 __attribute__((section(".data5"))) held[2] = {0, 0}, drawn[3] = {0, 0, 0}, wide[3] = {0, 0, 0};      /* a receiver's value; what each row shows, 0 Yaesu's key; the places its figure has, minus too */

/* the value for the row whose receiver's state is `state`: steps + 1, 0 = not known */
T5 static u8 value_of(const u8 *state)
{
    /* the painter gets the new frame, or the mirror when the row is only drawn again (T-COLOR, a layout): then the first may hold anything */
    int second = state == NOW + 0x4C || state == (const u8 *)MIRROR + 0x4C;
    const u8 *f = state - (second ? 0x4C : 0) + 1;                          /* its data */
    int sub = f[0] == 3 ? !second : f[0x21] >> 7;                           /* stacked: the first block is SUB; single: the receiver in focus */
    if (f[0] == 4 || f[0x7B] != 0xC5) return 0;
    if (!chaotic_any_tx()) { u8 v = f[0x30 + sub]; held[sub] = v >> 7 == sub ? v & 127 : 0; }
    return held[sub];
}
static int row_of(int y) { return y < 148 ? 0 : y < 250 ? 1 : 2; }
/* fm_boxes.c: 1 = the key shows this already */
T5 int chaotic_agc_same(const u16 *cells, const u8 *state) { return value_of(state) == drawn[row_of(cells[1])]; }

/* the figure, its right edge at `right`: there it stands still when a digit comes or goes */
T5 static void figure(u16 *fb, int y, int right, int db)
{
    int x = right, more = db > 0;
    do {
        int i = db ? db % 10 : more == 1 ? 10 : 0; const agf_t *g = &AGF[i];         /* the digits from the last on, then the minus */
        if (i == 10) more = 0;
        db /= 10; x -= g->adv;
        for (int r = 0; r < AGF_ROWS; r++) for (int j = 0; j < g->w; j++) {
            int k = g->at + r * g->w + j, a = AGF_PX[k >> 1] >> (k & 1 ? 4 : 0) & 15;
            if (!a) continue;
            u16 *q = fb + (y + r) * SCREEN_W + x + g->xoff + j; int p = *q, R = p >> 11, G = p >> 5 & 63, B = p & 31, c = (int)lt_i(FIGURE_C);
            *q = (u16)((R + ((c >> 11) - R) * a / 15) << 11 | (G + ((c >> 5 & 63) - G) * a / 15) << 5 | (B + ((c & 31) - B) * a / 15));
        }
    } while (db || more);
}
/* the whole key, on its own background.  0: Yaesu draws his */
T5 int chaotic_agc_key(u16 *fb, const u16 *c, const u8 *state)
{
    int v = value_of(state), x = c[0], y = c[1], set = state[0xEC] & 7, row = row_of(y), was = drawn[row];
    drawn[row] = (u8)v;
    if (!v && !was) return 0;
    if (OPEN) lt_open(fb, y, x + 1, 104, 69);
    else for (int r = 0; r < 69; r++) for (int i = 1; i < 105; i++) fb[(y + r) * SCREEN_W + x + i] = FACE(r);      /* not the row's rounded end */
    if (!v) return 0;
    if (set > 4) set = 4;
    stock_label(fb, y + 11, x + MIDDLE - 27, *(const void *const *)0x607C2A58u);
    if (!set) chaotic_value_sprite(fb, y + 38, x + MIDDLE - 31, WORDS[0]);           /* OFF: no figure, nothing lit */
    else {
        static const u8 FIRST[5] R5 = {0, 0, 1, 9, 0};                      /* where the first letter starts in SLOW, FAST, MID, AUTO; 15 wide at most */
        int db = (v - 1) * 3 / 2, n = db > 99 ? 4 : db > 9 ? 3 : db ? 2 : 1;
        /* the letter would hop about at 9 and 10, 99 and 100: more room at once, less only when well below */
        if (n > wide[row] || !db || db <= (wide[row] == 4 ? 96 : 7)) wide[row] = (u8)n;
        int left = x + MIDDLE - 10 - 7 * wide[row];                         /* letter 15, gap 5, 14 a place */
        int at = left + 1 - FIRST[set], cut = left + 16;
        chaotic_value_sprite(fb, y + 38, at, WORDS[set]);                   /* the row's own letter: the whole word, all but its first taken away */
        if (OPEN) lt_open(fb, y + 38, cut, at + 64 - cut, 24);
        else for (int r = 38; r < 62; r++) for (int i = cut; i < at + 64; i++) fb[(y + r) * SCREEN_W + i] = FACE(r);
        figure(fb, y + 39, left + 20 + 14 * n, db);
    }
    int lit = !set ? 0 : (v - 1) * ROWS / FULL;
    if (set && v > 1 && lit < 2) lit = 2;
    for (int i = 0; i < ROWS; i++) for (int j = 0; j < 4; j++)
        if ((i && i < ROWS - 1) || j % 3) fb[(y + 10 + i) * SCREEN_W + x + 97 + j] = (u16)(i < lit ? lt_i(chaotic_amber) : STYLED ? lt_s(0x5ACB) : UNLIT_C);      /* round ends */
    return 1;
}
