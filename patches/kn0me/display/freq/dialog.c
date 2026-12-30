/* D-COLOR (popup 22), in place of the stock painter 0x3A9D0, in four modes (frame data 0x13C, bits 4-7, from MAIN:
 * tools/dev/make_main_custom.py):
 *   0 D-COLOR  the scope's colours: Yaesu's twelve and our six (scope.c)
 *   1 F-COLOR  the frequency: ten solid colours and, below each, its gradient; then five that fade to black and five
 *              gradients of several colours
 *   2 T-COLOR  the value text: the fifteen solid colours
 *   3 A-COLOR  the audio windows' (af.c): Yaesu's own, then sixteen of its own with their names, then WHITE
 *   4 THEME    presets of F-, T-, D-, A-COLOR and GRID (MAIN sets them): each tile "14.2" in Yaesu's small digits and its
 *              frequency colour, under it a strip of its scope colour and one of its audio colour
 * The cursor counts the mode's own tiles from 0; after the last come DEFAULT (the mode's factory colour) and BACK. */
#pragma GCC optimize("Os")                /* drawn by hand, not while tuning: small before fast */
#include "freq.h"

typedef struct { u16 w, h; u32 n; const void *runs; const u16 *px; } sprite;
typedef void (*sprite_t)(u16 *fb, int y, int x, const sprite *s);
typedef void (*frame_t)(u16 *fb, int y, int x, int w, int h, int thick, u32 color);
typedef void (*mark_t)(u16 *fb, int y, int x, int w, int h, int thick);
#define draw_sprite  ((sprite_t)IMG(0x62818))
#define draw_frame   ((frame_t)IMG(0x63480))
#define draw_mark    ((mark_t)IMG(0x63588))     /* the cursor's orange frame */
#define DIALOG_FB    (*(volatile const u32 *)0x607C4BB0u)
#define SCOPE_TICK   ((const sprite *const *)0x607C38A0u)
#define BACK_FACE    ((const sprite *)IMG(0xDCCA4))
#define WHITE_TICK   SCOPE_TICK[3]

#define YAESUS   12                      /* his scope colours; every tile is drawn from scope.c's shades, his pictures (0x1F1E30-0x2106A0) are not used */
#define SCOPES   18                      /* 17, 18: CRIMSON, OCEAN (scope.c) */
#define AUDIOS   18                      /* A-COLOR: ORIGINAL, sixteen, WHITE */
#define THEMES   18                      /* THEME */

/* Touch records { x, y, w, h, widget }: the layout itself, so that a tile is
 * always where its touch is.  Filled in when the dialog opens: the modes share the place.
 * The stock search adds 36 to x for record 32 (a special case of another screen): it stays empty. */
typedef struct { u16 x, y, w, h, id; } rec;
#define RECS     35
#define BOX_X    1                       /* the frame runs along the screen edge */
#define BOX_Y    217                     /* over the whole FUNC grid and the caption row (its letters start at y 219), under the ATT row (to 214) */
#define BOX_W    798
#define BOX_H    263
rec freq_touch[RECS] = { [RECS - 1] = { BOX_X, BOX_Y, BOX_W, BOX_H, 255 } };
static const u8 scope_id[YAESUS] = { 0x45, 0x46, 0x47, 0x48, 0x49, 0x4A, 0x4B, 0x4C, 0x4D, 0x4E, 0x4F, 0x54 };
static const u8 tiles[5] = { SCOPES, STYLES, COLORS + MORE, AUDIOS, THEMES };
#define FAR __attribute__((section(".af")))          /* the blob is full (freq.ld) */
#define MORE_FN __attribute__((section(".tiles.text"), noinline))      /* and .af nearly: THEME's tiles go above scope.c */

FAR static void layout(int mode)
{
    int n = tiles[mode];
    for (int i = 0; i < RECS - 1; i++) {
        rec *t = &freq_touch[i];
        *t = (rec){ 0, 0, 0, 0, 0x1FF };
        if (i == n) *t = (rec){ 688, 311, 104, 60, 0x1080 };                           /* DEFAULT */
        else if (i == n + 1) *t = (rec){ 688, 384, 104, 60, 0x1056 };                  /* BACK */
        else if (i < n && !mode) *t = (rec){ 12 + 110 * (i % 6), BOX_Y + 40 + 73 * (i / 6), 104, 50,
                                             0x1000 + (i < YAESUS ? scope_id[i] : 0xA0 + i - 5) };      /* ours: F-COLOR's of the same number */
        else if (i < n) {
            *t = (rec){ 14 + 66 * (i % COLORS), BOX_Y + 41 + 73 * (i / COLORS), 62, 66,
                        0x1000 + (i < 3 ? 0x51 + i : i == 3 ? 0x55 : i == 4 ? 0x57 : i < 20 ? 0xA0 + i - 5 : 0x76 + i - 20) };
            /* T-COLOR has names: rows of five. In one row of ten YELLOW ran into GREEN */
            if (mode >= 3) t->x = 12 + 110 * (i % 6), t->y = BOX_Y + 40 + 73 * (i / 6), t->w = 104, t->h = 50;
            if (mode == 2) t->x = 14 + 134 * (i % 5), t->y = BOX_Y + 42 + 72 * (i / 5), t->w = 124, t->h = 46;
        }
    }
}

FAR static void text(u16 *fb, const char *s, int size, u32 fg, u32 bg, int x, int y)
{
    u16 w[20]; int n = 0;
    while (s[n]) { w[n] = (u8)s[n]; n++; }
    draw_text(fb, w, n, size, size, fg, bg, x, y, 0, 0, 1);
}

/* light tiles and dark ones, digits and slopes: a dark tick with a white edge round it reads on all */
__attribute__((section(".tiles.text"), noinline)) static void light_tick(u16 *fb, const rec *t, const sprite *k)
{
    const u16 *s = k->px;
    for (int pass = 0; pass < 2; pass++) for (int y = -2; y < k->h + 2; y++) for (int x = -2; x < k->w + 2; x++) {
        int a = 63, n = pass ? 0 : 2;
        for (int j = y - n; j <= y + n; j++) for (int i = x - n; i <= x + n; i++)
            if (j >= 0 && j < k->h && i >= 0 && i < k->w && (s[j * k->w + i] >> 5 & 63) < a) a = s[j * k->w + i] >> 5 & 63;
        u16 *p = fb + (t->y + (t->h - k->h) / 2 + y) * SCREEN_W + t->x + (t->w - k->w) / 2 + x;
        if (a < 63) *p = (u16)LT->mixc(*p, pass ? LT->s->label.r >> 3 << 11 | LT->s->label.g >> 2 << 5 | LT->s->label.b >> 3 : 0xFFFF, (63 - a) / 2);
    }
}
FAR static void tick(u16 *fb, const rec *t)                    /* Yaesu's tick, off his white tile, darkening what is under it */
{
    const sprite *k = WHITE_TICK;
    const u16 *s = k->px;
    if (LIGHT) { light_tick(fb, t, k); return; }
    for (int y = 0; y < k->h; y++) {
        u16 *p = fb + (t->y + (t->h - k->h) / 2 + y) * SCREEN_W + t->x + (t->w - k->w) / 2;
        for (int x = 0; x < k->w; x++, p++) {
            u32 a = *s++ >> 5 & 63, c = *p;
            if (a < 63) *p = ((c >> 11) * a / 63) << 11 | ((c >> 5 & 63) * a / 63) << 5 | ((c & 31) * a / 63) | 0x0020;
        }
    }
}

u32 freq_tile_shade(int style, int y, int h);
MORE_FN static void freq_tile(u16 *fb, const rec *t, int i, int solid, int on, int cursor)       /* i = the style, freq_shade() */
{
    int e = cursor ? 6 : 3;                                     /* black between the cursor's frame and the colour */
    int h = t->h - 6, w = t->w - 2 * e;
    fill_rect(fb, 0x0020, t->y, t->x, t->w, t->h);             /* the stock tiles' black edge */
    if (solid || i < COLORS) fill_rect(fb, (LIGHT && !solid ? LT->freq(i, 0, 1) : LIGHT ? LT->textc(i) : freq_palette[i].solid) | LIT_C, t->y + e, t->x + e, w, t->h - 2 * e);
    else for (int y = e - 3; y < h + 3 - e; y++)
        fill_rect(fb, freq_tile_shade(i, y, h) | LIT_C, t->y + 3 + y, t->x + e, w, 1);
    if (on) tick(fb, t);
    if (cursor) draw_mark(fb, t->y, t->x, t->w, t->h, 3);
}

/* THEME's presets: F-COLOR, D-COLOR, A-COLOR, as make_main_custom.py THEMES; their names */
static const u8 theme[THEMES][3] __attribute__((section(".more.data"))) = {
    {  0,  0,  0 },
    { 19, 16,  6 },
    { 11,  9,  1 },
    { 12,  4,  8 },
    { 29, 12,  4 },
    { 20, 15,  3 },
    { 16, 14, 11 },
    { 13, 17, 12 },
    { 25,  6, 14 },
    { 21, 11,  7 },
    { 26,  7,  5 },
    { 27, 10, 15 },
    { 28,  3, 17 },
    { 14,  5, 13 },
    { 22, 14, 10 },
    { 10,  1,  2 },
    { 24,  9,  1 },
    { 23, 13, 13 } };
static const char theme_name[THEMES][9] __attribute__((section(".tiles"))) = { "YAESU", "RED", "ICE", "AMBER", "NEON", "PLASMA", "FOREST", "OCEAN", "SUNSET", "EMBER", "CANDY", "AURORA", "CHROME", "NIGHT", "TOXIC", "MIDNIGHT", "ARCTIC", "DARK" };
typedef struct { u16 w, h; u32 n; const u16 *runs; const u8 *cover; } mask;      /* Yaesu's digits, as freq_digit's */
#define SMALL_DIGITS ((const mask *const *)0x607C1254u)     /* the 35 x 36 set: 0-9, 12 the point */
#define STRIPS       ((const u8 *const *)IMG(0x2753D4))    /* his scope colours: { u16 1, 64; the shades, strong to weak } each */

MORE_FN static void theme_digit(u16 *fb, int y, int x, int end, const mask *m, int style)      /* nothing at end or right of it */
{
    const u16 *run = m->runs;
    const u8 *a = m->cover;
    u32 w = m->w;
    for (u32 n = m->n; n--; run += 2) {
        u32 row = run[0] / w, col = run[0] - row * w, left = run[1];
        while (left) {
            u32 k = w - col;
            if (k > left) k = left;
            left -= k;
            u32 c = freq_shade(style, (int)row, m->h);
            u16 *p = fb + (y + (int)row) * SCREEN_W + x + (int)col;
            for (int at = x + (int)col; k--; p++, at++) {
                u32 v = *a++, o = *p;
                if (at >= end) continue;
                if (v >= 31) *p = (u16)c;
                else if (v) {
#define MIXC(s, m) ((((o >> s & m) * (31 - v) + (c >> s & m) * v) / 31) << s)
                    *p = (u16)(MIXC(11, 31) | MIXC(5, 63) | MIXC(0, 31));
                }
            }
            row++; col = 0;
        }
    }
}

MORE_FN static void theme_tile(u16 *fb, const rec *t, int k, int on, int cursor)
{
    static const signed char at[4] = { -1, 21, 51, 61 };       /* "14.2", fitted (3 px between digits, 2 around the point), centred */
    static const u8 digit[4] = { 1, 4, 12, 2 };
    const u8 *p = LIGHT ? &LT->s->pool->theme[k].f : theme[k];
    fill_rect(fb, 0x0020, t->y, t->x, t->w, t->h);             /* not 0: on this layer 0 lets the page show through */
    for (int j = 0; j < 4; j++) theme_digit(fb, t->y + 1, t->x + at[j], t->x + t->w, SMALL_DIGITS[digit[j]], p[0]);
    for (int x = 0; x < t->w; x++) {
        int i = 63 - x * 63 / (t->w - 1);                       /* weak on the left, strong on the right */
        u32 s = p[1] < YAESUS && !LIGHT ? (*(const u16 *const *)(STRIPS[p[1]] + 4))[i] : scope_shade(p[1] - YAESUS, i);
        fill_rect(fb, s | LIT_C, t->y + 39, t->x + x, 1, 7);
        fill_rect(fb, (p[2] == AUDIOS - 1 && !LIGHT ? 0xFFFF : af_shade(p[2], x * 45 / (t->w - 1))) | LIT_C, t->y + 46, t->x + x, 1, 4);
    }
    if (on) tick(fb, t);
    if (cursor) draw_mark(fb, t->y, t->x, t->w, t->h, 3);
}

FAR static void key(u16 *fb, const rec *t, const char *word, int size, int cursor, u32 ink)     /* DEFAULT, BACK; ink = T-COLOR */
{
    fill_rect(fb, 0x3186, t->y, t->x, 104, 60);
    fill_rect(fb, 0x0821, t->y + 2, t->x + 2, 100, 56);
    draw_sprite(fb, t->y, t->x, BACK_FACE);                       /* its middle: 0x2125, for the letters' edges */
    text(fb, word, size, ink, 0x2125, t->x + 52, t->y + 32 - size / 2);
    if (cursor) draw_mark(fb, t->y, t->x, 104, 60, 3);
}

typedef struct { u8 mode, pick, cursor; } state;
static state get(const u8 *f)                   /* f = frame, command byte first */
{
    state s = { f[0x13D] < 0x50 ? f[0x13D] >> 4 : 0, f[0x13F], f[0x13E] };
    if (!s.mode) s.pick = f[0x13C] & 31;
    int n = tiles[s.mode];
    if (s.pick >= n) s.pick = s.mode == 4 ? 0xFF : s.mode ? 0 : n - 1;      /* as MAIN shows an unknown setting; THEME's MIXED: none */
    if (s.cursor > n + 1) s.cursor = (u8)(n + 1);
    return s;
}

/* D-COLOR's names */
static const char scope_name[SCOPES][9] __attribute__((section(".tiles"))) = {
    "RAINBOW", "BLUE", "LAVENDER", "WHITE", "ORANGE", "DUSK", "DAWN", "ORCHID", "VIOLET", "GLACIER", "AURORA", "FIRE",
    "NEON", "DARK", "TOXIC", "PLASMA", "CRIMSON", "OCEAN" };

void freq_dialog(const u8 *now, const u8 *before, int force)
{
    static const char title[5][16] = { "SCOPE COLOR", "FREQUENCY COLOR", "TEXT COLOR", "AUDIO COLOR", "THEME" };
    static const char name[COLORS + MORE][8] = { "BLUE", "WHITE", "AMBER", "TEAL", "STEEL", "YELLOW", "GREEN", "SKY", "VIOLET", "RUBY",
                                                  "RED", "CORAL", "LIME", "DARK", "CYAN" };
    u16 *fb = fb_from_handle(DIALOG_FB);
    state n = get(now), b = get(before);
    int count = tiles[n.mode], all = force || now[0x13B] != before[0x13B] || n.mode != b.mode;
    if (all) {
        layout(n.mode);
        fill_rect(fb, 0x18E4, BOX_Y, BOX_X, BOX_W, BOX_H);
        fill_rect(fb, 0x3186, BOX_Y + 6, BOX_X + 6, BOX_W - 12, 28);
        draw_frame(fb, BOX_Y - 1, BOX_X - 1, BOX_W + 2, BOX_H + 1, 3, 0x0821);
        text(fb, title[n.mode], 25, 0xFFFF, 0x3186, 400, BOX_Y + 9);
        for (int i = 0; i < count; i++) {
            const rec *t = &freq_touch[i];
            if (n.mode == 2) text(fb, LIGHT ? LT->s->pool->text[i < 10 ? (i + 8) % 10 : i].name : name[i], 18, LIGHT ? 0xFFFF : freq_palette[i].solid, 0x18E4, t->x + 62, t->y + 49);
            if (n.mode == 1 || n.mode == 2) continue;
            if (n.mode == 4) { text(fb, LIGHT ? LT->s->pool->theme[i].name : theme_name[i], 18, 0xFFFF, 0x18E4, t->x + 52, t->y + 55); continue; }
            int v = i + !n.mode;
            text(fb, LIGHT ? (n.mode == 3 ? LT->s->pool->audio : LT->s->pool->scope)[i].name : !v ? "ORIGINAL" : n.mode == 3 ? af_pal[v - 1].name : scope_name[v - 1], 18, 0xFFFF, 0x18E4, t->x + 52, t->y + 55);
        }
    }
    /* only what changed: a click of the knob repaints two tiles */
    for (int i = 0; i <= count + 1; i++) {
        int on = n.pick == i, cur = n.cursor == i;
        if (!all && on == (b.pick == i) && cur == (b.cursor == i)) continue;
        int ink = now[0x8A] >> 4;                       /* T-COLOR: 0 AMBER ... 9 WHITE, then as in the palette */
        if (i >= count) key(fb, &freq_touch[i], i == count ? "DEFAULT" : "BACK", i == count ? 18 : 25, cur, LIGHT ? 0xFC00 : freq_palette[ink < COLORS ? (ink + 2) % COLORS : ink < COLORS + MORE ? ink : 2].solid);
        else if (n.mode == 4) theme_tile(fb, &freq_touch[i], i, on, cur);
        else if (n.mode == 1 || n.mode == 2) freq_tile(fb, &freq_touch[i], i, n.mode == 2, on, cur);
        else {
            int c = i + !n.mode;                        /* COLOR-c; 0 the audio windows' original */
            if (n.mode && c == AUDIOS - 1 && !LIGHT) freq_tile(fb, &freq_touch[i], 1, 1, on, cur);      /* A-COLOR's WHITE, flat */
            else if (n.mode) freq_tile(fb, &freq_touch[i], STYLES + (c ? 20 + c : 0), 0, on, cur);    /* A-COLOR's own */
            else freq_tile(fb, &freq_touch[i], STYLES + c, 0, on, cur);
        }
    }
}
