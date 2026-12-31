/* ---- a digital call's signal ---------------
 * How often each symbol level was received, as columns: four clean peaks are a good signal, a hill is noise.  Beside it how far the
 * symbols are from where they belong, as an error rate.  Single: two more keys of the ATT row: ERR and its figure, and the columns; in the filter window's place, which C4FM leaves
 * empty.  The row's own background, letters and T-COLOR; only the figure turns red, where speech breaks up.  Until then a black box with slanted
 * figures and a graph of the last half minute.  Dual: the columns, the same way, in the empty box beside that receiver's meter, bars and rate in the line above.
 * It stays as long as a receiver is in C4FM, empty between calls and on transmit; stacked has no
 * room.  Dual: at the receiver that hears a call, else at the one in focus if it is in C4FM, else at the other.
 * Three pictures, held to change as the meters are (style.c), saved: COLUMNS; CURVE, the same drawn as
 * the filter is in the other modes, a white line over a grey ramp; TRACKS, the columns laid on their side, one window after the other, running left.
 *
 * MAIN sends it in data 0x96-0xA0, in three parts (tools/dev/make_main_dv.py): 0x80 | receiver << 1 | half; 0x8000 | distance, 0 = not
 * measured yet; sixteen columns, 4 bits each (patches/kn0me/dmr/dmr-rx/level.h).  The third, 0x84 | receiver << 1: the caller's id in
 * place of the columns, for dv_line.
 * On the still layer (GR0): nobody else draws in either place there, and the stock filter painter wipes the moving one every tick. */
#define PN_COLS 32
#define PN_RED RGB(230, 40, 30)
#define PN_OFF RGB(34, 36, 42)
#define PN_MARK RGB(76, 78, 84)
#define PN_H 49                         /* the tallest column */
typedef struct { short x, y, w, h, cx, cy; u8 step; } pn_place_t;          /* its area; the first column's left and bottom; pitch */
static const pn_place_t PN_AT[4] = {{0, 0, 0, 0, 0, 0, 0}, {438, 146, 361, 69, 561, 205, 7}, {281, 147, 115, 67, 291, 205, 3}, {681, 147, 115, 67, 691, 205, 3}};
#define PN_KEY 547                      /* single: the seam between ERR's key and the columns' */
#define PN_ERR 492                      /* the middle of ERR's */
#define PN_TOP 146                      /* the row of keys, dual's box on the same rows: its background, a colour a row (rd_grid.c, ATT_COLUMN) */
#define PN_FACE ((const u16 *)IMG(0xDCFD4))
#define PN_SEAM 0x0821
#define PN_ROW fb_from_handle(*(volatile const u32 *)0x607C4BACu)      /* the ATT row's own layer (his painter, 0x3E7A8), above this one: AGC's right corners are square while ERR joins it */
static struct { u8 at, layout, seen, full, got[PN_COLS], shown[PN_COLS]; u16 col, amb, dist; char err[6]; u8 n, head, look; } pn;      /* n, head: TRACKS, windows kept and where the next one goes */
u8 chaotic_dv_look;                         /* 0 COLUMNS, 1 CURVE, 2 TRACKS */
#define PN_C __attribute__((section(".spots_dv"), noinline))
/* spare RAM, above the soft keys' copy (soft_row.c): written before it is read */
#define TR_H 52
#define TR_N 113                        /* windows in single, two pixels each: about 13 s; dual shows the last 49 */
#define TR_KEPT ((u8 (*)[TR_H])0x603E0000u)      /* a window: its shade a row, 0-15 */
#define TR_INK ((u16 (*)[16])0x603E2000u)        /* a shade's colour on the row's background */
#define CV_H ((short *)0x603E3000u)              /* CURVE: the line's height a pixel, in sixteenths; one more each side */
void chaotic_rd_att_edge(u16 *fb, int y, int x, int d, int round);          /* rd_grid.c */
void chaotic_fm_err(u16 *fb, int y, int x);                                 /* fm_boxes.c */
static u32 dv_src; static u8 dv_src_rx;        /* the caller's id, and the receiver it belongs to; 0 = none */
#define EXPANDED() (*(volatile u8 *)0x606C3C30)      /* SQ9PD's EXPAND in effect: single's scope takes this place, the layout stays 0 */
#define DV_METER_OFF() (!(FRAME(0x85) & 0x30))      /* DV METER on FUNC's CUSTOM page: no panel, and no word C4FM */
extern u16 chaotic_amber;

static u32 pn_f(int y) { return OPEN ? lt_ground_at(y) : STYLED ? lt_key(y - PN_TOP, 68) : PN_FACE[y - PN_TOP]; }       /* a key's ground in row y */
static void pn_fill(u16 *fb, int c, int x, int y, int w, int h)          /* not the stock fill: black there is the stock clear */
{
    if (STYLED && !(c & LIT_C)) {
        if (!c) { lt_page_rect(fb, y, x, w, h); return; }
        c = (int)(c == PN_MARK ? lt_ofs() : lt_i((u32)c));
    }
    for (; h > 0; h--, y++) for (int i = 0; i < w; i++) fb[y * SCREEN_W + x + i] = (u16)c;
}
static void pn_face(u16 *fb, int x, int y, int w, int h) { if (OPEN) lt_open(fb, y, x, w, h); else for (; h > 0; h--, y++) pn_fill(fb, (int)(pn_f(y) | LIT_C), x, y, w, 1); }
static void pn_area(u16 *fb, const pn_place_t *p, int face)             /* all of it: the keys' face, or black.  Dual: up to the box's frame, clear of its round corners */
{
    if (STYLED) lt_page_rect(fb, p->y, p->x, p->w, p->h);
    if (OPEN && face) { lt_open(fb, p->y, p->x, p->w, p->h); return; }
    if (STYLED && !face) return;
    for (int r = 0; r < p->h; r++) {
        int e = r < p->h - 1 - r ? r : p->h - 1 - r, in = p->step == 7 || e > 1 ? 0 : e ? 1 : 2;
        pn_fill(fb, face ? (int)(pn_f(p->y + r) | LIT_C) : 0, p->x + in, p->y + r, p->w - 2 * in, 1);
    }
}
static int pn_lit(void) { int d = pn.dist >> 3; return !d ? 0 : d >= 181 ? 1 : d <= 55 ? 15 : (190 - d) / 9; }     /* of 15 */
static int pn_red(void) { return pn.dist && pn_lit() < 4; }                /* speech breaks up from here on */
/* distance -> bit errors: measured on DMR, NXDN and P25 with noise, and on Fusion, whose symbols Yaesu's own receiver takes
 *; not counted on the air */
static void pn_rate(char *t)
{
    static const u8 DE[2][2][11] = {{{75, 84, 93, 102, 112, 122, 130, 145, 160, 175, 190}, {0, 1, 2, 4, 8, 13, 20, 32, 60, 80, 100}},
                                    {{62, 70, 78, 86, 93, 102, 112, 123, 131, 145, 160}, {0, 1, 2, 4, 6, 14, 20, 36, 50, 80, 100}}};
    const u8 (*T)[11] = DE[FRAME(0x8B + 6 * (pn.seen >> 1 & 1)) >> 5 == 5], *D = T[0], *E = T[1];
    int d = pn.dist >> 3, i = 0, e;
    if (!d) { *t = 0; return; }
    while (i < 11 && d > D[i]) i++;
    if (i == 11) { put(t, "HIGH"); return; }
    e = i ? E[i - 1] + (E[i] - E[i - 1]) * (d - D[i - 1]) / (D[i] - D[i - 1]) : 0;
    if (e > 99) e = 99;
    t[0] = (char)('0' + e / 10); t[1] = '.'; t[2] = (char)('0' + e % 10); t[3] = '%'; t[4] = 0;
}
static void pn_column(u16 *fb, const pn_place_t *p, int i)
{
    int h = pn.got[i] * PN_H / 15, w = p->step - 1, x = p->cx + i * p->step;
    pn_face(fb, x, p->cy - PN_H, w, PN_H - h);
    if ((i & 7) == 4) pn_fill(fb, PN_MARK, x + w / 2, p->cy - PN_H, 1, PN_H - h);      /* where a symbol belongs */
    pn_fill(fb, chaotic_amber, x, p->cy - h, w, h);
    pn.shown[i] = pn.got[i];
}
static u16 pn_mix(u32 bg, u32 c, int a)                                  /* a of 256 */
{
    int r = bg >> 11, g = bg >> 5 & 63, b = bg & 31;
    return (u16)((r + (((int)(c >> 11) - r) * a >> 8)) << 11 | (g + (((int)(c >> 5 & 63) - g) * a >> 8)) << 5 | (b + (((int)(c & 31) - b) * a >> 8)));
}
PN_C static void pn_curve(u16 *fb, const pn_place_t *p)
{
    int st = p->step, w = PN_COLS * st - 1, top = 1, big = 0;
    short *h = CV_H + 1;
    u16 ramp[PN_H + 2], face[PN_H + 2];
    for (int i = 0; i < PN_COLS; i++) if (pn.got[i] > big) big = pn.got[i];
    for (int i = 0; i < w; i++) {                                         /* a smooth line through the columns ... */
        int c = i / st, t = 2 * (i % st) + 1, d = 2 * st, a = c ? pn.got[c - 1] : pn.got[0], b = pn.got[c], e = c < PN_COLS - 1 ? pn.got[c + 1] : b;
        h[i] = (short)(((d - t) * (d - t) * a + (d * d + 2 * t * (d - t)) * b + t * t * e) * 8 / (d * d));
        if (h[i] > top) top = h[i];
    }
    for (int i = 0; i < w; i++) h[i] = (short)(h[i] * (big * (PN_H - 2) * 16 / 15) / top);      /* ... as tall as the tallest */
    h[-1] = h[0]; h[w] = h[w - 1];
    for (int y = 0; y < PN_H + 2; y++) { face[y] = (u16)pn_f(p->cy - 1 - y); ramp[y] = pn_mix(face[y], lt_i(RGB(150, 152, 158)), y * 3); }
    for (int i = 0; i < w; i++) {
        int a = (h[i - 1] + h[i]) / 2, b = (h[i] + h[i + 1]) / 2, lo = (a < b ? a : b) - 6, hi = (a < b ? b : a) + 20;      /* the line: 1.6 px, longer where it is steep; its foot on the base line */
        u16 *q = fb + (p->cy - 1) * SCREEN_W + p->cx + i;
        for (int y = 0; y < PN_H + 2; y++, q -= SCREEN_W) {
            int s = 16 * y, k = (hi < s + 16 ? hi : s + 16) - (lo > s ? lo : s);
            u32 g = s < lo ? ramp[y] : face[y];
            *q = k > 0 ? pn_mix(g, lt_i(0xFFFF), k * 16) : (u16)g;
        }
    }
}
__attribute__((section(".text1"), noinline)) static void tr_keep(void)                                           /* a window is whole: its columns as rows */
{
    u8 *q = TR_KEPT[pn.head];
    for (int y = 0; y < TR_H; y++) {                                      /* row y from the bottom, between two columns */
        int v = (2 * y + 1) * 256 * PN_COLS / (2 * TR_H) - 128, c = v < 0 ? 0 : v >> 8, f = v < 0 ? 0 : v & 255, b = pn.got[c < PN_COLS - 1 ? c + 1 : c];
        q[y] = (u8)((pn.got[c] * (256 - f) + b * f + 128) >> 8);
    }
    pn.head = (u8)(pn.head + 1 == TR_N ? 0 : pn.head + 1);
    if (pn.n < TR_N) pn.n++;
}
PN_C static void pn_tracks(u16 *fb, const pn_place_t *p, int full)
{
    int n = p->step == 7 ? TR_N : 49, x = p->cx - 1, bot = p->cy + 2, has = pn.n < n ? pn.n : n;      /* x is even: whole words */
    if (full) for (int y = 0; y < TR_H; y++) for (int a = 0; a < 16; a++) TR_INK[y][a] = pn_mix(pn_f(bot - y), lt_i(chaotic_amber), a * (a + 8) * 190 >> 8);
    for (int y = 0; y < TR_H; y++) {
        volatile u32 *q = (volatile u32 *)(fb + (bot - y) * SCREEN_W + x);
        int k = pn.head - has;
        if (k < 0) k += TR_N;
        u32 none = y == 7 || y == 20 || y == 33 || y == 46 ? (STYLED ? lt_ofs() : PN_MARK) : TR_INK[y][0];      /* where a symbol belongs, while there is nothing yet */
        for (int i = n - has; i > 0; i--) *q++ = none | none << 16;
        for (int i = has; i > 0; i--) { u32 c = TR_INK[y][TR_KEPT[k][y]]; *q++ = c | c << 16; if (++k == TR_N) k = 0; }
    }
}
#include "visual.inc"
int chaotic_dv_widget(int id) { return pn.at && id == (pn.at == 1 ? 0x1011 : 0x1041 + 16 * pn.at); }      /* style.c: Yaesu's touch code for the place the panel has */
int chaotic_dv_code(void) { return pn.look > 2 ? 6 + chaotic_vis : 4 + chaotic_dv_look; }      /* make_main_boxes.py, LOOKS ; make_main_visual.py, W_SHOWN */
void chaotic_dv_next(void) { if (pn.look > 2) chaotic_vis = (u8)(chaotic_vis % V_FILTER + 1); else chaotic_dv_look = (u8)(chaotic_dv_look > 1 ? 0 : chaotic_dv_look + 1); pn.full = 1; }
static void pn_take(int s)                                               /* a new part */
{
    int q = FRAME(0x97) | FRAME(0x98) << 8, d = (q & 0x7FFF) << 3;
    pn.seen = (u8)s;
    if (s & 4) return;                                                   /* the caller: below */
    for (int i = 0; i < 16; i++) pn.got[(s & 1) * 16 + i] = q ? FRAME(0x99 + i / 2) >> 4 * (i & 1) & 15 : 0;
    if (d > 4000) d = 4000;
    if (q && s & 1) tr_keep();
    if (!q) pn.dist = 0;
    else if (!pn.dist) pn.dist = (u16)d;
    else pn.dist = (u16)(pn.dist + (d - pn.dist) / 4);
}
void chaotic_dv_damage(int x, int y, int w, int h)                       /* Yaesu clears there: all of it again */
{
    const pn_place_t *p = &PN_AT[pn.at];
    if (pn.at && x < p->x + p->w && p->x - 4 < x + w && y < p->y + p->h && p->y < y + h) pn.full = 1;
}
int chaotic_dv_joined(void) { return pn.at == 1; }                       /* rd_grid.c: the row is drawn again meanwhile */
int chaotic_dv_covers(int x)                                            /* Yaesu's live spectrum, on the layer above, starts at x: is the panel there? */
{
    return pn.at && x >= PN_AT[pn.at].x && x < PN_AT[pn.at].x + PN_AT[pn.at].w;
}
static int pn_join(u16 *fb, const pn_place_t *p)                          /* one row with the ATT keys; the seam's colour */
{
    if (OPEN) { lt_open(fb, PN_TOP, 437, 1, 69); lt_rule(fb, PN_TOP + 7, 437, 55); return 0; }
    int seam = STYLED ? (int)(lt_s(PN_SEAM) | LIT_C) : PN_SEAM;
    chaotic_rd_att_edge(PN_ROW, PN_TOP, 436, -1, 0); chaotic_rd_att_edge(fb, PN_TOP, p->x + p->w - 1, -1, 1);
    pn_fill(fb, seam, 437, PN_TOP, 1, p->h);
    return seam;
}
void chaotic_dv_panel(void)                                              /* every UI tick, from the meter routine */
{
    int layout = FRAME(0), s = FRAME(0x96), k = s >> 1 & 1, at = 0, heard = 0, vis = 0;
    if (METER_BLOCK()) vis_sync();
    if (METER_BLOCK() && !DV_METER_OFF()) {
        heard = s & 0x80 && FRAME(0x8B + 6 * k) >> 5 && dv_mode(k) && !chaotic_any_tx();
        if (!heard) { k = FRAME(0x21) >> 7; if (layout == 2 && !dv_mode(k)) k ^= 1; }
        if (dv_mode(k)) at = layout == 2 ? 3 - k : !(layout & ~8) && !EXPANDED();
    }
    if (!at && METER_BLOCK() && !(layout & ~8) && !EXPANDED() && chaotic_vis && vis_flat()) { at = 1; vis = chaotic_vis; }
    if (!METER_BLOCK() || !(s & 0x80)) dv_src = 0;
    else if (s & 4) { dv_src = FRAME(0x99) | FRAME(0x9A) << 8 | (u32)FRAME(0x9B) << 16 | (u32)FRAME(0x9C) << 24; dv_src_rx = (u8)k; }
    if (!at && !pn.at) return;
    u16 *fb = fb_from_handle(GR0_HANDLE);
    const pn_place_t *p = &PN_AT[pn.at];
    if (at != pn.at || layout != pn.layout) {
        if (pn.at && layout == pn.layout && !EXPANDED()) { pn_area(fb, p, 0); if (pn.at == 1) { pn_fill(fb, 0, 437, PN_TOP, 1, p->h); if (!OPEN) chaotic_rd_att_edge(PN_ROW, PN_TOP, 436, -1, 1); } }      /* on a layout change, and for EXPAND, Yaesu clears: his dial or the taller scope may be there already */
        u8 *z = (u8 *)&pn;
        for (unsigned i = 0; i < sizeof pn; i++) z[i] = 0;
        pn.at = (u8)at; pn.layout = (u8)layout; pn.full = 1;
        if (!at) return;
        p = &PN_AT[at];
    }
    if (vis) {
        u32 key = vis_colours();
        int full = pn.full || pn.look != 2 + vis || key != vs_key;
        pn.look = (u8)(2 + vis); vs_key = key; pn.full = 0;
        if (full) { pn_area(fb, p, 1); pn_join(fb, p); }
        vis_panel(fb, vis, full);
        return;
    }
    int full = pn.full || chaotic_dv_look != pn.look;                    /* the look is MAIN's byte too (style.c) */
    pn.look = chaotic_dv_look;
    if (!heard) {                                                        /* empty */
        if (pn.seen) { pn.seen = 0; pn.dist = 0; pn.n = 0; for (int i = 0; i < PN_COLS; i++) pn.got[i] = 0; }
        else if (!full) return;
    } else if (s != pn.seen) pn_take(s);
    else if (!full) return;                                              /* nothing new */
    int look = chaotic_dv_look;
    u16 col = pn_red() ? PN_RED : chaotic_amber;
    if ((u16)lt_i(chaotic_amber) != pn.amb) full = 1;
    pn.amb = (u16)lt_i(chaotic_amber); pn.full = 0;
    if (full) {
        pn_area(fb, p, 1);
        if (!look) pn_fill(fb, RGB(96, 98, 106), p->cx, p->cy + 1, PN_COLS * p->step - 1, 1);
        pn.err[0] = 1;
        if (at == 1) {
            int seam = pn_join(fb, p); if (OPEN) lt_rule(fb, PN_TOP + 7, PN_KEY, 55); else pn_fill(fb, seam, PN_KEY, PN_TOP, 1, p->h);
            chaotic_fm_err(fb, PN_TOP + 11, PN_ERR - 18);
        }
    }
    if (look == 1) pn_curve(fb, p);
    else if (look) { if (full || !(s & 4)) pn_tracks(fb, p, full); }
    else for (int i = 0; i < PN_COLS; i++) if (full || pn.got[i] != pn.shown[i]) pn_column(fb, p, i);
    if (at != 1) return;
    char t[10];
    pn_rate(t);
    if (!t[0]) put(t, "--");                                             /* nothing heard */
    int same = col == pn.col;
    for (int i = 0; i < 5; i++) { if (t[i] != pn.err[i]) same = 0; pn.err[i] = t[i]; if (!t[i]) break; }
    pn.col = col;
    if (same && !full) return;
    pn_face(fb, PN_KEY - 109, PN_TOP + 32, 108, 34);
    u16 o[5]; int n = 0;
    while (n < 5 && t[n]) { o[n] = (u8)t[n]; n++; }
    draw_text(fb, o, n, 25, 25, col, STYLED ? pn_f(PN_TOP + 48) | LIT_C : 0, PN_ERR, PN_TOP + 40, 0, 0, 1);       /* the soft keys' letters, as tall as OFF and AUTO beside it */
}
static void dv_bars(void)                                               /* dual: five bars and the rate, after the talkgroup */
{
    char t[6];
    int n = (pn_lit() + 2) / 3;
    u16 c = pn_red() ? PN_RED : C_WHITE;
    pn_rate(t);
    int near = dl.gap < 6, w = near ? 34 + dl.gap : 46;                 /* a line that is short of room (bands.c, dv_dmr) */
    if (!pn.at || !t[0] || dl.x + w + 2 + (dl.bare ? 0 : dv_w("ERR")) + dv_w("HIGH") > dl.end) return;
    if (!dl.dry) for (int i = 0; i < 5; i++) pn_fill(dl.fb, i < n ? c : PN_OFF, dl.x + (near ? 0 : 4) + 7 * i, dl.y + 3, 5, 13);
    dl.x += w;
    if (!dl.bare) { dv_word("ERR", 0x9CD3); dl.x += dl.pair - dl.gap; }
    dv_word(dl.dry ? "HIGH" : t, c);      /* measured at its widest: the line does not move with the rate */
}
