/* The big digits.  Yaesu keeps them as coverage masks (0-31 per pixel) and
 * tints them while drawing, with software floating point for every pixel.
 * This does the same sum in integers, and the tint may change from row to row.
 * Solid colours come out bit for bit as Yaesu's. */
#include "freq.h"
#define RGB5(q) ((u32)((q).r >> 3 << 11 | (q).g >> 2 << 5 | (q).b >> 3))

const color freq_palette[COLORS + MORE] = {
    /* 0-4 are the colours from before: Yaesu's three, teal, steel grey */
    { 0x633F, {  70, 215, 255 }, { 110,  70, 255 } },     /* blue:   cyan to violet */
    { 0xFFFF, { 255, 255, 255 }, { 110, 170, 255 } },     /* white:  to ice blue */
    { 0xFC00, { 255, 225,  60 }, { 255, 105,   0 } },     /* orange: from yellow.  Stays clear of TX red */
    { 0x05F6, { 150, 255, 130 }, {   0, 160, 200 } },     /* teal:   green to sea blue */
    { 0x9D98, { 225, 232, 240 }, {  90, 120, 170 } },     /* grey:   polished steel */
    { 0xFEE0, { 255, 240,  80 }, {  50, 200,  80 } },     /* yellow: to green */
    { 0x06A8, { 200, 255,  90 }, {   0, 150,  95 } },     /* green:  lime to forest */
    { 0x05FF, { 170, 250, 255 }, {   0, 105, 255 } },     /* sky:    to deep blue */
    { 0xAAFF, { 228, 205, 255 }, { 125,  50, 255 } },     /* violet: from lavender */
    { 0xD809, { 255,  45,  35 }, {  48,   0,   0 } },     /* ruby, solid; its gradient (19) red to black.  The solid's hue keeps it off TX red 0xF800, the gradient its shape */
    /* 10-14: their gradients change colour on the way, at freq_middle */
    { 0xF985, { 255, 225,  40 }, { 120,  60, 255 } },     /* red:    T-COLOR only, in pink's place; SUNSET, yellow, hot pink, violet */
    { 0xFBEC, { 255,  80, 190 }, {   0, 225, 255 } },     /* coral:  CANDY, pink, yellow, cyan */
    { 0xAFE5, { 170, 255,  60 }, { 190,  70, 255 } },     /* lime:   AURORA, lime, sea green, violet */
    { 0x8C72, { 250, 253, 255 }, { 255, 240, 200 } },     /* DARK; CHROME, sky to blue, a hard horizon, earth to light */
    { 0x07FF, {   0, 255, 255 }, { 255,  40, 220 } },     /* cyan:   NEON, cyan, blue, magenta */
};
static const rgb freq_dark[2][3] = {                      /* 20 and 21, in place of the solid colours 10 and 11 to black */
    { { 255,  60, 235 }, { 130,  40, 255 }, {  28,   8,  70 } },      /* PLASMA: magenta, violet, black */
    { { 255, 235,  60 }, { 255, 115,   0 }, {  46,  14,   0 } },      /* EMBER: gold, orange, black */
};
static const rgb freq_middle[MORE][2] = {                 /* end of the upper half, start of the lower */
    { { 255,  70, 130 }, { 255,  70, 130 } },
    { { 255, 235,  70 }, { 255, 235,  70 } },
    { {   0, 210, 190 }, {   0, 210, 190 } },
    { {  60, 130, 235 }, { 150,  85,  35 } },
    { {  90, 110, 255 }, {  90, 110, 255 } },
};

__attribute__((section(".tiles.api"), used)) const struct { u32 (*freq)(int, int, int), (*scope)(int, int), (*audio)(int, int); } darks = { freq_dark_shade, scope_dark, af_dark };      /* src/light.c */
__attribute__((section(".tiles.text"), noinline)) u32 freq_shade(int style, int y, int h)          /* a digit's: the setting, 0-31 */
{
    return LIGHT ? LT->freq(style, y, h) : freq_dark_shade(style, y, h);
}
/* a tile of a dialog: 30 on are not the setting's there */
__attribute__((section(".tiles.text"), noinline)) u32 freq_tile_shade(int style, int y, int h)
{
    if (style < STYLES) return freq_shade(style, y, h);
    {                      /* a tile of D-COLOR's (STYLES + 1 to 18; Yaesu's twelve whole) or A-COLOR's (STYLES, then STYLES + 20 + c): down to the dim end, not the black */
        int c = style - STYLES, i = y * (c && c < 13 ? 64 : 46) / h;
        return c > 20 || !c ? af_shade(c ? c - 20 : 0, i) : scope_shade(c - 13, i);
    }
}
u32 freq_dark_shade(int style, int y, int h)
{
    int i = COLOR_OF(style);
    const color *c = &freq_palette[i];
    if (!GRADIENT(style) || h < 4) return c->solid;
    if (style >= 2 * COLORS + 2 && style < 2 * COLORS + MORE) {      /* to black, slow at first for the small Hz digits.
                                                            * It ends at a tenth: at 0 the decimal point was gone */
        int n = (h - 1) * (h - 1), l = 256 - 230 * y * y / n;
        u32 s = c->solid;
        return (s >> 11) * l >> 8 << 11 | ((s >> 5 & 63) * l >> 8) << 5 | (s & 31) * l >> 8;
    }
    const rgb *a = &c->top, *b = &c->bottom;
    if (i >= COLORS) {                                    /* two halves */
        const rgb *m = freq_middle[i - COLORS];
        if (style < 2 * COLORS + 2) a = freq_dark[style - 2 * COLORS], b = a + 2, m = a + 1;
        int up = h / 2;
        if (y < up) b = m, h = up;
        else a = style < 2 * COLORS + 2 ? m : m + 1, y -= up, h -= up;
    }
    int n = h - 1;
#define MIX(f) ((a->f * (n - y) + b->f * y) / n)
    return (MIX(r) >> 3) << 11 | (MIX(g) >> 2) << 5 | MIX(b) >> 3;
}

/* Set by the hook on the digit painter (0x3F330) from the frame it is drawing. */
u8 freq_style;                          /* that frame's setting */
static u32 drawn[10];                    /* per slot: the setting it was last drawn with */
static u8 special;                      /* the digits about to be drawn have code 7: use freq_style */

/* now = the frame (command byte first).  Returns the painter's force flag. */
u32 freq_digits_begin(const u8 *now, u32 force, u32 slot)
{
    u32 s = now[1 + STYLE_BYTE] & 31;            /* bits 5-7: the scope line's (scope_line.inc) */
    if (now[1] != 4 && (u8)(now[0] - 0x43) > 2 && now[0x7C] == 0xC5) af_take(now[0x87]), scope_take(now);     /* METER_BLOCK(), and data 0x86; data 0x89 */
    freq_style = s;
    u32 key = freq_style | (STYLED ? STYLED << 5 | LT->page(0) << 16 : 0);       /* the style too, and its page, which the digits' edges are mixed with */
    if (slot < sizeof drawn / 4 && drawn[slot] != key) { drawn[slot] = key; force = 1; }
    return force;
}

/* colour code -> RGB565, in place of 0x3F090 */
u32 freq_tint(u32 code)
{
    static const u16 tint[7] = { 0xFFFF, 0xFC00, 0xF800, 0x633F, 0x8410, 0x05F6, 0x9D98 };
    code &= 7;
    if (LIGHT) {
        static const u8 of[7] __attribute__((section(".tiles"))) = { 1, 2, 0, 0, 0, 3, 4 };
        special = code == 7;
        return code == 2 ? RGB5(LT->s->air) : code == 4 ? RGB5(LT->s->rest) : LT->freq(special ? freq_style : of[code], 0, 1);
    }
    special = code == 7;
    return special ? freq_palette[COLOR_OF(freq_style)].solid : tint[code];
}

typedef struct { u16 w, h; u32 n; const u16 *runs; const u8 *cover; } mask;
#define STOCK_TINT  IMG(0x628B8)
typedef void (*tint_t)(u16 *fb, int y, int x, const mask *m, u32 colour);
typedef u32 (*blend_t)(u32 full, u32 under, u32 cover, u32 colour);
#define stock_blend ((blend_t)IMG(0x238F0))

/* 1 GHz and up: Yaesu's painter gets all ten digits and leaves the first one out.  Here it stands small at the top left
 * of the others, no point under it, in Yaesu's own small digits; all moved a little to the right where the line fills its place.  The unfocused VFO's
 * line is small itself: an ordinary "1." before it */
#define SMALL_DIGITS ((const mask *const *)0x607C1254)      /* 35 x 36; 12 = the point */
#define GIGA __attribute__((section(".tiles.text"), noinline))
static const struct { u16 x; u8 by; } giga_shift[] __attribute__((section(".tiles"))) = { { 314, 3 }, { 306, 2 }, { 405, 14 }, { 5, 14 }, { 410, 10 } };       /* single, stacked, dual MAIN, SUB, slots 6 and 7 */
static u8 giga, shift, stood;           /* this line has the 1; its shift; bit k: it stood at giga_shift[k] */
void freq_digit(u16 *fb, int y, int x, const mask *m, u32 colour, const u16 *pos, const mask *const *tab);

/* before a line is drawn: its five bytes of digits, its places */
GIGA void freq_giga(const u8 *bcd, const u16 *pos)
{
    u32 k = 0;
    while (k < 5 && giga_shift[k].x != pos[0]) k++;
    giga = *bcd >> 4 == 1; shift = giga && k < 5 ? giga_shift[k].by : 0;
    if (giga && !(stood >> k & 1)) giga = 3, stood |= 1 << k;               /* new here */
    else if (giga) ;
    else if (stood >> k & 1) giga = 2, shift = 0, stood &= ~(1 << k);
}
GIGA static void giga_draw(u16 *fb, u32 colour, const u16 *pos, const mask *const *tab)
{
    int was = giga, x = pos[0] + shift, y = pos[1], tall = tab[0]->h, low = y + tall - 36;
    giga = 0; shift = 0;
    if (was != 1 && tall == 72) fill_rect(fb_from_handle(GR0_HANDLE), 0, y - 4, 300, 14, tall + 8), fill_rect(fb, 0, y - 4, 300, 14, tall + 8);        /* Yaesu's clear, once: the meter beside it draws itself again, narrower or as before */
    if (tall > 36) for (int j = 0; j < tall; j++) for (int i = x - 16; i < pos[0]; i++) if (i >= 0) fb[(y + j) * SCREEN_W + i] = 0;      /* left of what Yaesu clears */
    if (was != 2) {
        if (tall == 36) freq_digit(fb, low, x - 11, SMALL_DIGITS[12], colour, pos, tab);
        freq_digit(fb, y, tall > 36 ? x - 28 + (tall - 36) / 5 : x - 43, SMALL_DIGITS[1], colour, pos, tab);
    }
    shift = (u8)(x - pos[0]);
}

/* pos[1] = the line's top; tab[0] = the line's large 0.  The small Hz digits
 * stand on the same baseline, so they get the lower part of the same shades. */
void freq_digit(u16 *fb, int y, int x, const mask *m, u32 colour, const u16 *pos, const mask *const *tab)
{
    if (*(const volatile u32 *)STOCK_TINT != 0xE92D4FF8) {      /* another patch hooked the stock routine: leave it to it */
        ((tint_t)STOCK_TINT)(fb, y, x, m, colour);
        return;
    }
    if (giga) giga_draw(fb, colour, pos, tab);
    x += shift;
    int top = pos[1], tall = tab[0]->h, grad = special && GRADIENT(freq_style);
    const u16 *run = m->runs;
    const u8 *a = m->cover;
    u32 w = m->w;
    u16 *org = fb + y * SCREEN_W + x;
    for (u32 n = m->n; n--; run += 2) {
        u32 row = run[0] / w, col = run[0] - row * w, left = run[1];
        while (left) {
            u32 k = w - col;
            if (k > left) k = left;
            left -= k;
            u32 c = colour;
            if (grad) {
                int at = y + (int)row - top;
                c = freq_shade(freq_style, at < 0 ? 0 : at >= tall ? tall - 1 : at, tall);
            }
            u32 r = c >> 11, g = c >> 5 & 63, b = c & 31;
            u16 *p = org + row * SCREEN_W + col;
            for (; k--; p++) {
                u32 v = *a++;
                if (v >= 31) *p = c;
                else if (!v) continue;
                else if (STYLED) *p = LT->mixc(*p ? *p : LT->page(y + (int)row), c, (int)v);
                else if (*p) *p = stock_blend(31, *p, v, c);    /* the neighbour's edge */
                else {
#define PART(q) ((q) * v * 2115 >> 16)                          /* / 31 */
                    *p = PART(r) << 11 | PART(g) << 5 | PART(b);
                }
            }
            row++; col = 0;
        }
    }
}

/* after freq_tint: is it a gradient? */
int freq_gradient(void) { return special && GRADIENT(freq_style); }
