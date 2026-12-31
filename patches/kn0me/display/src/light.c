#include "light.h"
#pragma GCC optimize("O2")
#include "light_sets.h"
#define P565(r, g, b) ((u32)((r) >> 3) << 11 | (u32)((g) >> 2) << 5 | (u32)((b) >> 3))
static u32 mix565(u32 a, u32 b, int k);
static u32 page(int y), freqc(int, int, int), sigc(int, int, int), tracec(int, int), textc(int);
static void want(u32 n);
static u32 anyc(const lset *k, int what, int c, int i, int h);
__attribute__((section(".light.api"), used)) lapi lt_api = { 0, 0, page, freqc, sigc, want, tracec, 0, mix565, textc, anyc };
u8 lt_t LVAR = 0;
static u32 sc[256] LVAR = {0}, ic[256] LVAR = {0};            /* colours already worked out: key + 1 << 16 | value */
extern u8 chaotic_tints;
void chaotic_light_changed(void);                             /* custom.c */
LCODE void lt_forget(void) { for (volatile u32 *p = sc, *q = ic; p < sc + 256; ) *p++ = 0, *q++ = 0; }
/* a style that is mixed from T-COLOR: page, keys, bar and what is not lit */
static inline lrgb mixr(lrgb a, lrgb b, int k) { return (lrgb){ (u8)((a.r * (100 - k) + b.r * k) / 100), (u8)((a.g * (100 - k) + b.g * k) / 100), (u8)((a.b * (100 - k) + b.b * k) / 100) }; }
LCODE static void tinted(lset *t, const lset *s, int text)
{
    const u8 *a = (const u8 *)s; for (u8 *b = (u8 *)t, *e = b + sizeof *t; b < e; ) *b++ = *a++;
    u32 v = s->pool->text[text].ink; lrgb c = { (u8)((v >> 11) * 255 / 31), (u8)((v >> 5 & 63) * 255 / 63), (u8)((v & 31) * 255 / 31) }, w = s->key[0], k = mixr(w, c, 20);
    t->p0 = t->p1 = mixr(s->p0, c, 48); t->low = mixr(k, mixr(w, c, 60), 80); t->off = t->g1 = mixr(s->off, c, 12);
    for (int i = 0; i < 16; i++) t->key[i] = k, t->bar[i] = c;
    t->mid0 = t->mid1 = k; t->line = mixr(c, (lrgb){0, 0, 0}, 33);
}
LCODE static void want(u32 n)
{
    static lset own LVAR = {{0}}; static u8 own_t LVAR = 255;
    if (n > LSETS) n = 0;
    int tint = n && SETS[n - 1].tint;
    if (n == STYLED && (!tint || own_t == lt_t)) return;
    LT->set = n; LT->s = &SETS[n ? n - 1 : 0]; own_t = lt_t;
    if (tint) { tinted(&own, LT->s, lt_t); LT->s = &own; }
    lt_forget(); chaotic_light_changed();
}
static inline u32 rgbc(lrgb c)                        /* a near white never pink nor violet: 565 has more green than either */
{
    int r = c.r >> 3, g = c.g >> 2, b = c.b >> 3;
    if (r >= 30 && c.b - c.r < 12) { if (b > r) b = r; g = 2 * r + 1; }
    else if (r >= 25 && c.r <= c.g && b - r < 5) g = r + b + 1;
    r = r << 11 | g << 5 | b;
    return r ? (u32)r : 0x0020;                           /* 0 is see-through on the upper layers */
}
LCODE static u32 mix3(lrgb a, lrgb b, int k, int n, int d)    /* k of n from a to b; d: an ordered dither's step, 0-15, 8 none */
{
    int r = (a.r * (n - k) + b.r * k) * 16 / n, g = (a.g * (n - k) + b.g * k) * 16 / n, l = (a.b * (n - k) + b.b * k) * 16 / n;
    r = (r + d * 8) >> 7; g = (g + d * 4) >> 6; l = (l + d * 8) >> 7;
    if (r > 31) r = 31;
    if (g > 63) g = 63;
    if (r >= 25 && r <= 31 && l - r < 5 && a.r <= a.g && b.r <= b.g) { l = a.b - a.r < 10 && b.b - b.r < 10 ? r : r + (r < 30) + (r < 28); g = r + l + 1; if (g > 63) g = 63; }        /* a near white: never pink nor violet */
    r = r << 11 | g << 5 | (l > 31 ? 31 : l);
    return r ? (u32)r : 0x0020;
}
LCODE static u32 mix565(u32 a, u32 b, int k)
{
    u32 o = 0;
    o |= ((a >> 11) * (31 - k) + (b >> 11 & 31) * k) / 31 << 11;
    o |= ((a >> 5 & 63) * (31 - k) + (b >> 5 & 63) * k) / 31 << 5;
    return o | ((a & 31) * (31 - k) + (b & 31) * k) / 31;
}
LCODE static u32 page(int y) { return mix3(LT->s->p0, LT->s->p1, y < 0 ? 0 : y > 479 ? 479 : y, 479, 8); }
static const u8 BAYER[4][4] LDATA = {{0, 8, 2, 10}, {12, 4, 14, 6}, {3, 11, 1, 9}, {15, 7, 13, 5}};
LVAR u32 lt_canvas;                                 /* the numbers under the scope are drawn out of sight first (0x60445510): that strip, as a screen (hook_spots.S) */
LCODE int lt_ground(const u16 *fb) { u32 a = (u32)fb; return (a && a == lt_canvas) || a == 0x60177000u || a == 0x603C0000u - 420 * 1600; }      /* GR0, and the soft keys' copy (soft_row.c) */
LCODE static void grad_rect(u16 *fb, lrgb a, lrgb b, int y0, int n, int y, int x, int w, int h)
{
    for (; h > 0; h--, y++) {
        u16 *p = fb + y * SCREEN_W + x, c[4]; int k = y - y0; k = k < 0 ? 0 : k > n ? n : k;
        for (int i = 0; i < 4; i++) c[i] = (u16)mix3(a, b, k, n, BAYER[y & 3][(x + i) & 3]);
        for (int i = 0; i < w; i++) p[i] = c[i & 3];
    }
}
/* a window's ground: the light looks' starts well down the way from the keys' colour to the page's, or its upper keys melt into it */
#define WIN_UP (LIGHT ? 700 : 0)
LCODE void lt_page_rect(u16 *fb, int y, int x, int w, int h) { grad_rect(fb, LT->s->p0, LT->s->p1, 0, 479, y, x, w, h); }
LCODE u32 lt_key(int i, int h) { return rgbc(LT->s->key[i * 15 / (h > 1 ? h - 1 : 1)]); }
extern const u16 *chaotic_lamp(void);                         /* custom.c: the lit key's 32 shades */
#define SOME(c) ((c).r | (c).g | (c).b)
LCODE u32 lt_litkey(int i, int h)                 /* never 0: that lets the page through (TELETYPE's black) */
{
    if (!LIGHT) return chaotic_lamp()[14];
    u32 c = LT->s->glow ? SOME(LT->s->sel) ? rgbc(LT->s->sel) : LT->s->pool->text[lt_t].ink : LT->s->pool->text[lt_t].lit[i * 15 / (h > 1 ? h - 1 : 1)];
    return c ? c : 1;
}
LCODE int lt_glow(void) { return STYLED && LT->s->glow; }
const volatile u32 lt_opens LDATA = OPEN_SETS;
LCODE u32 lt_ground_at(int y) { return STYLED ? page(y) : 1; }
LCODE u32 lt_hd(int y)
{
    if (!OPEN) return STYLED ? lt_key(1, 16) ^ 0x0020 : 0x5B0D;
    u32 c = STYLED ? page(y) ^ 1 : 2;                       /* the page but for the last bit */
    return c ? c : 2;
}
LCODE void lt_open(u16 *fb, int y, int x, int w, int h)
{
    if (STYLED) { lt_page_rect(fb, y, x, w, h); return; }
    for (; h > 0; h--, y++) for (int i = 0; i < w; i++) fb[y * SCREEN_W + x + i] = 1;
}
LCODE void lt_rule(u16 *fb, int y, int x, int h)
{
    for (; h > 0; h--, y++) fb[y * SCREEN_W + x] = (u16)(STYLED ? mix565(page(y), rgbc(LT->s->label), 9) : 0x31A7);
}

LCODE static u32 hues(int r, int g, int b, int mx, int mn, int ink)       /* a colour, not a grey */
{
    if (!LIGHT) return P565(r, g, b);                           /* a dark page: the radio's own colours */
    if (r > g && g > b && g * 4 > r && g * 100 < r * 80 && b * 100 < r * 38) {      /* the value orange and its shades: T-COLOR's */
        u32 t = LT->s->pool->text[lt_t].ink;
        return ink || mx > 200 ? t : mix565(t, rgbc(LT->s->pane), 31 - mx * 31 / 200);
    }
    if (r > 60 && r > 3 * g && r > 3 * b) return ink || r > 200 ? rgbc(LT->s->mark) : mix565(rgbc(LT->s->mark), rgbc(LT->s->pane), 31 - r * 31 / 200);
    if (!ink && mx < 76) { int d = mx - mn; lrgb h = LT->s->hue; return P565(h.r - (mx - r) * 40 / (d + 8), h.g - (mx - g) * 40 / (d + 8), h.b - (mx - b) * 40 / (d + 8)); }     /* unlit */
    int l = (r * 77 + g * 150 + b * 29) >> 8, want = 88;
    r -= mn / 2; g -= mn / 2; b -= mn / 2; l -= mn / 2;
    if (l > want) { r = r * want / l; g = g * want / l; b = b * want / l; }
    return P565(r, g, b);
}
static u32 tintf LVAR = 0;
LCODE void lt_tint(u32 f) { f &= 31; if (f == tintf) return; tintf = f; lt_forget(); chaotic_tints++; }
LCODE static u32 surf(u32 c)
{
    if ((c | 1) == 0xA555) return freqc((int)tintf, 7, 10);
    const lset *s = LT->s;
    if (c == 0xA556) return rgbc(s->off);
    int r = (c >> 11) * 255 / 31, g = (c >> 5 & 63) * 255 / 63, b = (c & 31) * 255 / 31, mx = r > g ? r : g, mn = r < g ? r : g;
    if (b > mx) mx = b;
    if (b < mn) mn = b;
    if (mx > 40 && mx - mn > 22 + mx / 6) return hues(r, g, b, mx, mn, 0);
    if (mx < 14) return rgbc(s->low);
    if (mx < 40) return lt_key(8, 16);
    if (mx < 80) return mix3(s->mid0, s->mid1, mx - 14, 66, 8);
    if (mx < 91) return rgbc(s->off);
    if (mx < 110) return rgbc(s->line);                         /* a mark that is there but not lit: never white on a pale ground */
    if (mx < 150) return mix3(s->g1, s->koff, mx - 110, 40, 8);
    return mx > 224 ? rgbc(s->label) : mix3(s->koff, s->label, mx - 150, 75, 8);
}
LCODE static u32 inkc(u32 c)
{
    if ((c | 1) == 0xA555) return freqc((int)tintf, 7, 10);
    const lset *s = LT->s;
    int r = (c >> 11) * 255 / 31, g = (c >> 5 & 63) * 255 / 63, b = (c & 31) * 255 / 31, mx = r > g ? r : g, mn = r < g ? r : g;
    if (b > mx) mx = b;
    if (b < mn) mn = b;
    if (mx - mn > 22 + mx / 6) return hues(r, g, b, mx, mn, 1);
    if (mx < 40) return LIGHT ? 0xFFFF : c;                     /* dark letters stand on a lit key */
    if (!LIGHT && mx >= 128 && mx <= 215) return mx < 176 ? mix3(s->koff, s->dim, mx - 128, 48, 8) : mix3(s->dim, s->label, mx - 176, 40, 8);
    if (mx < 128) return mix3(s->g2, s->koff, mx - 40, 88, 8);
    return mx > 215 ? rgbc(s->label) : mix3(s->koff, s->label, mx - 128, 88, 8);
}
static inline u32 cached(u32 *t, u32 c, u32 (*f)(u32))
{
    u32 *e = &t[(c ^ c >> 7) & 255];
    if (*e >> 16 != c || !*e) { u32 v = f(c); *e = c << 16 | (v ? v : 1); }
    return *e & 0xFFFF;
}
LCODE u32 lt_s(u32 c) { if (!STYLED) return c; if (c & LIT_C) return c & 0xFFFF; c &= 0xFFFF; return c ? cached(sc, c, surf) : 0; }
LCODE u32 lt_i(u32 c) { if (!STYLED) return c; if (c & LIT_C) return c & 0xFFFF; c &= 0xFFFF; return cached(ic, c, inkc); }

LCODE static u32 bar_at(int y) { return rgbc(LT->s->bar[y * 15 / 28 > 15 ? 15 : y * 15 / 28]); }
LCODE u32 lt_pane(void) { return rgbc(LT->s->pane); }
LCODE u32 lt_ofs(void) { return rgbc(LT->s->off); }
/* a bar whose letters are not the label's colour: everything on it is that ink, the weaker the nearer to the bar */
LCODE static int inked(void) { return STYLED && (LT->s->barink.r != LT->s->label.r || LT->s->barink.g != LT->s->label.g); }
LCODE u32 lt_ib(u32 c)
{
    if (!inked() || c & LIT_C) return lt_i(c);
    int r = c >> 11 & 31, g = c >> 6 & 31, b = c & 31, m = r > g ? r : g; if (b > m) m = b;
    return mix565(bar_at(14), rgbc(LT->s->barink), m > 25 ? 31 : m > 11 ? m + 5 : m + 3);
}
LCODE u32 lt_ofb(void) { return inked() ? mix565(bar_at(14), rgbc(LT->s->barink), 11) : lt_ofs(); }
LCODE u32 lt_bar(int y) { return STYLED ? bar_at(y) : 0x18E4; }
/* a rectangle's fill; c is dark's */
LCODE void lt_fill(u16 *fb, u32 c, int y, int x, int w, int h)
{
    if (w <= 0 || h <= 0) return;
    if (!(c & LIT_C)) {
        c &= 0xFFFF;
        int r = c >> 11, g = c >> 5 & 63, b = c & 31;
        if (y < 30 && y + h <= 31 && (c == 0x18E4 || c == 0x3186)) {               /* the top bar */
            for (; h > 0; h--, y++) { u16 *p = fb + y * SCREEN_W + x; u32 v = y >= 29 ? rgbc(LT->s->line) : bar_at(y); for (int i = 0; i < w; i++) p[i] = (u16)v; }
            return;
        }
        if (r < 2 && g < 4 && b < 2 && (h >= 4 && w >= 24)) {               /* bare ground: see-through stays that on the upper layers */
            if (c || lt_ground(fb)) { lt_page_rect(fb, y, x, w, h); return; }
        } else if (!c && lt_ground(fb)) { lt_page_rect(fb, y, x, w, h); return; }          /* a screen's ground */
        if (w >= 100 && h >= 60 && c == 0x18E4) { grad_rect(fb, LT->s->pane, LT->s->p0, -WIN_UP, 479 + WIN_UP, y, x, w, h); return; }      /* a window's */
        int dim = (r > 1 || g > 3 || b > 1) && r < 14 && b < 14 && g < 28 && (r > g / 2 ? r : g / 2) - b < 3;      /* a dark grey: a segment not lit, a track, a rule; a wide one is a surface */
        if (y < 29 && y + h <= 31 && inked()) c = lt_ib(c);
        else c = dim && w <= 24 ? rgbc(LT->s->off) : dim && h <= 3 && w >= 40 ? rgbc(LT->s->off) : lt_s(c);
    }
    for (; h > 0; h--, y++) { u16 *p = fb + y * SCREEN_W + x; for (int i = 0; i < w; i++) p[i] = (u16)c; }
}

/* ---- pictures ---- */
typedef struct { u16 w, h; u32 n; const u16 (*run)[2]; const u16 *px; } spr;
/* a frame: next to nothing of its area is drawn */
LCODE static int frame_of(const spr *s) { u32 n = 0; if (s->w >= 60 && s->h <= 4) return 1; if (s->w < 60 || s->h < 40 || s->n < 1) return 0; for (u32 i = 0; i < s->n; i++) n += s->run[i][1]; return n * 12 < (u32)s->w * s->h; }
LCODE static int lamp_at(u32 p) { const u16 *l = chaotic_lamp(); for (int k = 1; k < 32; k++) if (l[k] == p) return k; return 0; }
static struct { const spr *s; u8 glyph, top, lit; } known[128] LVAR = {{0}};
LCODE static int maxc(u32 p) { int r = p >> 11, g = p >> 6 & 31, b = p & 31; return r > g ? r > b ? r : b : g > b ? g : b; }
/* letters and marks over nothing (their edges run to black), or something with a face of its own */
LCODE static int is_glyph(const spr *s, int *top)
{
    unsigned k = ((u32)s >> 2 ^ (u32)s >> 9) & 127;
    if (known[k].s != s) {
        int all = 0, dark = 0, t = 1; const u16 *p = s->px;
        for (u32 i = 0; i < s->n; i++) for (int m = s->run[i][1]; m; m--, p++) { int v = maxc(*p); if (!v) continue; all++; if (v < 11) dark++; if (v > t) t = v; }
        int n = 0, of = 0; u32 all_n = 0;
        for (u32 i = 0; i < s->n; i++) all_n += s->run[i][1];
        for (u32 i = 0; i < all_n; i += 1 + all_n / 97) if (s->px[i] && s->px[i] != 0xFFFF) { of++; n += lamp_at(s->px[i]) != 0; }
        known[k].lit = (u8)(of > 8 && n * 10 > of * 9);
        if (s->w == 356) dark = 0, t = 31;             /* the filter's picture: an outline and a veil */
        known[k].s = s; known[k].glyph = (u8)(dark * 100 < all * 42 && t > 12); known[k].top = (u8)t;
    }
    *top = known[k].top;
    return known[k].lit ? 2 : known[k].glyph;
}
static u32 art(u32 p);
LCODE static int near(u32 a, u32 b) { int r = (int)(a >> 11) - (int)(b >> 11), g = (int)(a >> 5 & 63) - (int)(b >> 5 & 63), l = (int)(a & 31) - (int)(b & 31); return r * r < 5 && g * g < 17 && l * l < 5; }
LCODE void lt_soft_rules(u16 *fb, int lo, int hi)            /* Yaesu's keys leave one column of page between them; on a white page nobody sees it */
{
    if (!(RULED_SETS >> LT->set & 1)) return;
    for (int x = 133; x < SCREEN_W; x += 133) if (x >= lo && x < hi)
        for (int y = 420; y < 480; y++) { u16 *p = fb + y * SCREEN_W + x; if (near(*p, page(y))) *p = (u16)rgbc(LT->s->low); }
}
LCODE static int onkey(u32 l, u32 pg, int row)               /* is this pixel a key's face?  row: in an open ATT row the page is */
{
    if (!l) return 0;
    if (row && OPEN && near(l, pg)) return 1;
    if (LIGHT && l >> 11 > 25 && (l & 31) > 25) return 1;
    return l == lt_s(0x0821) || near(l, lt_key(8, 16)) || l == rgbc(LT->s->mid1);
}
LCODE void lt_sprite(u16 *fb, int y, int x, const void *desc, int under)
{
    const spr *s = desc; const u16 *px = s->px; int top, glyph = is_glyph(s, &top), gnd = lt_ground(fb);
    int small = x > 0 && s->w <= 130 && s->h <= 40, was = -1, g0 = 0;
    int line = !under && !glyph && frame_of(s), bar = y < 28 && y + s->h <= 31 && inked();
    for (u32 i = 0; i < s->n; i++) {
        int at = s->run[i][0], row = at / s->w, col = at - row * s->w;
        for (int m = s->run[i][1]; m > 0; m--, px++) {
            u16 *d = fb + (y + row) * SCREEN_W + x + col; u32 p = *px, pg = page(y + row);
            if (!under || !*d || (gnd && maxc(*d ^ pg) < 3)) {
                if (!p) *d = gnd ? (u16)pg : 0;
                else if (glyph == 2 && !LIGHT) *d = (u16)p;                /* the radio's own, in T-COLOR */
                else if (glyph == 2) {                           /* the lit key and its words */
                    int k = lamp_at(p); u32 face = small ? fb[(y + row) * SCREEN_W + x - 1] : lt_litkey(row, s->h);
                    if (small && maxc(face) > 28) face = lt_litkey(7, 16);
                    *d = (u16)(p == 0xFFFF || k > 20 ? LT->mixc(face, 0xFFFF, p == 0xFFFF ? 31 : (k - 20) * 31 / 11) : face);
                }
                else if (!glyph) {
                    u32 l = small ? fb[(y + row) * SCREEN_W + x - 1] : 0; int v = maxc(p);
                    if (row != was) { was = row; g0 = v < 13 ? v : 12; }
                    if (onkey(l, pg, x < 440 && s->h <= 26 && ((y >= 150 && y < 200) || (y >= 350 && y < 400)))) {                      /* a word with its own dark ground: on the key it stands on */
                        u32 r = p >> 11, g = p >> 5 & 63, b = p & 31;
                        r = r * (u32)top / (u32)(v ? v : 1); g = g * (u32)top / (u32)(v ? v : 1); b = b * (u32)top / (u32)(v ? v : 1);
                        if (r > 31) r = 31;
                        if (g > 63) g = 63;
                        if (b > 31) b = 31;
                        *d = (u16)(v <= g0 + 1 || top <= g0 ? l : mix565(l, lt_i(r << 11 | g << 5 | b), v >= top ? 31 : (v - g0) * 31 / (top - g0)));
                    } else {                                                 /* a key's own slope: the style's */
                        int lo = (int)(p >> 11), e = (int)(p & 31); if (e < lo) lo = e;
                        if (under && v - lo < 4 && !LIGHT) *d = (u16)mix565(pg, rgbc(LT->s->label), v);
                        else if (under && v - lo < 4) *d = (u16)(v < 13 ? mix565(pg, rgbc(LT->s->pane), v > 6 ? 31 : v * 31 / 6) : mix565(rgbc(LT->s->pane), rgbc(LT->s->label), v));      /* the filter's curve: its fill runs out into the page, its edge is the outline's */
                        else if (line && v - lo < 4 && v < 16) *d = (u16)mix565(pg, rgbc(LT->s->line), v > 5 ? 31 : v * 6);
                        else if (small && v < 2 && (l == pg || !l || row == 0)) *d = gnd ? (u16)pg : 0;          /* its own black ground, on the page */
                        else *d = (u16)(v >= 2 && v < 11 && v - lo < 4 ? lt_key(row, s->h) : (row < 2 ? v < 15 : s->h >= 30 && row >= s->h - 2 && v < 26) && v - lo < 4 ? lt_key(8, 16) : art(p));
                    }
                }
                else {
                    int k = maxc(p) * 31 / top; u32 r = p >> 11, g = p >> 5 & 63, b = p & 31, v = (u32)maxc(p);
                    if (v) { r = r * (u32)top / v; g = g * (u32)top / v; b = b * (u32)top / v; if (r > 31) r = 31; if (g > 63) g = 63; if (b > 31) b = 31; }
                    u32 c = bar ? lt_ib(r << 11 | g << 5 | b) : lt_i(r << 11 | g << 5 | b);
                    *d = (u16)(k >= 30 ? c : mix565(*d && !under ? *d : pg, c, k));
                }
            }
            if (++col == s->w) col = 0, row++;
        }
    }
}
/* 0x629B4, his painter of pictures over 65535 pixels (runs of two words; the 3D scope's cage, APRS's): 1 = done here.  Greys as a tint of the page */
LCODE __attribute__((used)) int lt_runs(u16 *fb, int y, int x, const spr *s)
{
    if (!STYLED) return 0;
    const u32 (*run)[2] = (const void *)s->run; const u16 *px = s->px;
    for (u32 i = 0; i < s->n; i++) {
        int row = (int)run[i][0] / s->w, col = (int)run[i][0] - row * s->w;
        for (u32 m = run[i][1]; m; m--, px++) {
            u32 p = *px, r = p >> 11, g = p >> 6 & 31, b = p & 31, hi = r > b ? r : b, lo = r < b ? r : b; if (g > hi) hi = g;
            fb[(y + row) * SCREEN_W + x + col] = (u16)(hi - lo > 5 ? lt_s(p) : mix565(page(y + row), rgbc(LT->s->label), (int)hi));
            if (++col == s->w) col = 0, row++;
        }
    }
    return 1;
}
/* the 3D scope: a trace's colour i rows under the top of n, never so pale that its foot is lost on the page */
LCODE u32 lt_rise(int i, int n) { return LT->sig(0, (int)LT->d, i * 44 / (n > 0 ? n : 1)); }
LCODE __attribute__((used)) void lt_front3d(u16 *a, u16 *b, int n)
{
    if (LIGHT) for (int i = 0; i < n && i < 240; i++) { a[i] = (u16)lt_rise(i, n); b[i] = (u16)mix565(a[i], rgbc(LT->s->label), 8); }
}
/* 0x63860: w x h of one colour where nothing is yet */
LCODE __attribute__((used)) void chaotic_filt_line(u16 *fb, u32 y, u32 x, u32 w, u32 h, u32 c)
{
    if (STYLED) c = rgbc(LT->s->label);
    for (; h; h--, y++) for (u32 i = 0; i < w; i++) { u16 *p = fb + y * SCREEN_W + x + i; if (!*p) *p = (u16)c; }
}
/* 0x6247C, a raw block: w x h pixels */
/* a picture's: the slopes Yaesu's keys are painted with are the key's one tone (GLACIER's lift is too small to see) */
LCODE static u32 art(u32 p)
{
    int r = (int)(p >> 11), g = (int)(p >> 6 & 31), b = (int)(p & 31), mx = r > g ? r : g, mn = r < g ? r : g;
    if (b > mx) mx = b;
    if (b < mn) mn = b;
    return mx > 1 && mx < 12 && mx - mn < 4 ? lt_key(8, 16) : lt_s(p);
}
LCODE __attribute__((used)) int lt_block(u16 *fb, int y, int x, const u16 *px, int w, int h)
{
    if (!STYLED) return 0;
    int gnd = lt_ground(fb), own = (u32)px < 0x60400000u || (u32)px >= 0x606D0000u;       /* worked out by the firmware in the set's own colours: as it is */
    if (own) { for (int j = 0; j < h; j++) for (int i = 0; i < w; i++) fb[(y + j) * SCREEN_W + x + i] = *px++; return 1; }
    for (int j = 0; j < h; j++) for (int i = 0; i < w; i++, px++)
            fb[(y + j) * SCREEN_W + x + i] = (u16)(*px ? art(*px) : gnd ? page(y + j) : 0);
    return 1;
}
/* 0x62504, a clear: the page on the lowest layer */
LCODE __attribute__((used)) int lt_clear(u16 *fb, int y, int x, int w, int h)
{
    if (!STYLED || !lt_ground(fb)) return 0;
    lt_page_rect(fb, y, x, w, h);
    return 1;
}
/* 0x23D64, a text: a[1] its ink, a[2] what its edges are mixed with, a[4] its top; a[-1] who asked, a[-14] the buffer.
 * Yaesu's FIRMWARE UPDATE screens (0xC1E58-0xC5AA4) stand on the menu layer, black in every style: white below their title as he has it */
LCODE __attribute__((used)) void lt_text(u32 *a)
{
    if (!STYLED || (a[-1] - 0x604C1E58u < 0x3C4Cu && (int)a[4] >= 28 && !lt_ground((const u16 *)a[-14]))) { a[1] &= 0xFFFF; a[2] &= 0xFFFF; return; }
    int y = (int)a[4], lit = !(a[1] & LIT_C) && a[1] == 0xFFFF && 0;
    a[1] = lit ? 0xFFFF : y < 28 ? lt_ib(a[1]) : lt_i(a[1]);
    if (a[2] & LIT_C) a[2] &= 0xFFFF;
    else if (a[2] < 2 || (a[2] < 0x1000 && (a[2] & 0x7FF) < 0x82 && (a[2] & 31) < 3)) a[2] = page(y + (int)a[0] / 2);
    else if (a[2] == 0x18E4 && y >= 28) a[2] = mix3(LT->s->pane, LT->s->p0, y + (int)a[0] / 2 + WIN_UP, 479 + WIN_UP, 8);        /* a window's */
    else if (a[2] == 0x18E4 || a[2] == 0x3186) a[2] = y < 28 ? bar_at(14) : lt_s(a[2]);
    else a[2] = lt_s(a[2]);
}

/* ---- the settings' colours ---- */
LCODE static u32 stops(const lrgb *c, int n, int k, int of)
{
    if (n < 2 || of < 1) return rgbc(c[0]);
    if (k >= of) return rgbc(c[n - 1]);
    int at = k * (n - 1), j = at / of;
    return mix3(c[j], c[j + 1], at - j * of, of, 8);
}
LCODE static u32 freqc(int s, int y, int h) { const lfreq *f = &LT->s->pool->freq[s & 31]; return stops(f->c, f->n, y, h - 1); }
LCODE static u32 sig_of(const lset *k, int audio, int c, int i)
{
    const lsig *d = &(audio ? k->pool->audio : k->pool->scope)[c < 0 || c > 17 ? 0 : c]; int v = 63 - i;                   /* v 0 weak */
    if (v < 14) return mix3(k->pane, d->c[0], v, 14, 8);
    return stops(d->c, d->n, v - 14, 49);
}
LCODE static u32 sigc(int audio, int c, int i) { return sig_of(LT->s, audio, c, i); }
/* any style's colours, for the small screens of the LOOK page (look_page.inc).  DARK is not among SETS: the radio's own */
LCODE void lt_set_of(lset *o, int style, int text)
{
    static const lset dark LDATA = { {0,0,0}, {0,0,0}, {0,0,0}, {{22,22,25},{22,22,25},{22,22,25},{22,22,25},{22,22,25},{22,22,25},{22,22,25},{22,22,25},{22,22,25},{22,22,25},{22,22,25},{22,22,25},{22,22,25},{22,22,25},{22,22,25},{22,22,25}},
        {{24,28,32},{24,28,32},{24,28,32},{24,28,32},{24,28,32},{24,28,32},{24,28,32},{24,28,32},{24,28,32},{24,28,32},{24,28,32},{24,28,32},{24,28,32},{24,28,32},{24,28,32},{24,28,32}},
        .label = {226,226,228}, .off = {48,48,52} };
    const lset *s = style > 0 && style <= LSETS ? &SETS[style - 1] : &dark;
    if (s->tint) { tinted(o, s, text); return; }
    const u8 *a = (const u8 *)s; for (u8 *b = (u8 *)o, *e = b + sizeof *o; b < e; ) *b++ = *a++;
}
typedef struct { u32 (*freq)(int, int, int), (*scope)(int, int), (*audio)(int, int); } darks;
#define DARKS ((const darks *)0x605F1E34u)                    /* freq/digits.c: the radio's own shades, in a light style too */
LCODE static u32 anyc(const lset *k, int what, int c, int i, int h)
{
    if (k->pool) return what ? sig_of(k, what == 2, c, i) : stops(k->pool->freq[c & 31].c, k->pool->freq[c & 31].n, i, h - 1);
    return what == 0 ? DARKS->freq(c, i, h) : what == 1 ? DARKS->scope(c - 12, i) : DARKS->audio(c, i);
}
LCODE static u32 tracec(int audio, int c) { return rgbc((audio ? LT->s->pool->audio : LT->s->pool->scope)[c < 0 || c > 17 ? 0 : c].trace); }
LCODE static u32 textc(int tile) { return LT->s->pool->text[tile < 10 ? (tile + 8) % 10 : tile].ink; }
