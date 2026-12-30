/* Yaesu's busiest painters, rewritten: the same pixels with a fraction of the work.
 *
 * The framebuffers (0x60000000-0x603FFFFF) are mapped strongly ordered: no cache, no write merging, every store is a
 * bus cycle of its own, and an UNALIGNED word there is a fault.  (The emulator does not fault.)  So: words where Yaesu
 * wrote half-words, and only ever to word-aligned addresses.  Everything else (image, stacks, tables) is ordinary
 * cached memory.
 *
 *   flat scope's trace   image 0xC88EC  (hook_fast.S)   was one column at a time, 11 instructions a pixel
 *   AF-FFT, oscilloscope image 0xC8A00, 0xC83B0  (hook_fast.S)   the same loops
 *   3D scope's trace     image 0xC5E08                  was a search through 13 empty entries for every column
 *   sprite               image 0x62818                  was two divisions a pixel
 *   sprite, where black  image 0x24868                  the same
 *   filter's spectrum    image 0x247EC  (hook_fast.S)
 *   rectangle fill       image 0x625A0                  was half-words
 */
#include "stock.h"
#include "light.h"
#pragma GCC optimize("O2")
#define FAST __attribute__((target("arm"), used))

typedef void (*clear_t)(u16 *fb, int y, int x, int w, int h);
#define stock_clear ((clear_t)IMG(0x62504))        /* its hook (our damage marks) included */

void chaotic_flat_row(void *d, const void *h, u32 thr, u32 cc, int n8);        /* hook_fast.S: 8 n8 pixels */
void chaotic_osc_row(void *d, const void *lo, const void *hi, u32 r, u32 cc, int n4);      /* 4 n4 pixels */
void chaotic_fill_row(void *d, u32 cc, int n8);                               /* hook_fast.S: 8 n8 pixels */

/* The flat trace: pixel (i, t) lit where its height v[i] reaches row t from the top of h.  Row by row, two pixels an
 * instruction pair. */
static u16 heights[804] WORKROOM __attribute__((aligned(4)));                            /* the scope painters' work room (one task, one scope at a time): not on its stack */
void chaotic_grid_redo(u16 *dst);                                              /* scope_grid.c: a new GRID look */
/* PEAKS under the scope (spots.inc): while it is chosen, the three strongest carriers of the main scope's trace, as
 * screen x.  Found here, where the heights pass anyway: one pass over them per sweep, and nothing while it is not chosen. */
u8 chaotic_peak_on, chaotic_peak_n;
short chaotic_peak_x[3];
u32 chaotic_peak_seq;
/* The flat trace's last bottom row (y + rows) and the system tick it was painted at (hook_fast.S): the green RX marker's
 * line ends there (hook_marker.S, chaotic_green_line). */
u32 chaotic_trace_seen[2];
static void peaks(const u8 *v, int x, int w, int h)
{
    u32 sum = 0;
    for (int i = 0; i < w; i++) sum += v[i];
    int floor = (int)(sum / (u32)w), thr = floor + (h >> 3 > 6 ? h >> 3 : 6);     /* above the noise by an eighth of the scope */
    short px[3] = {0, 0, 0}; u8 ph[3] = {0, 0, 0}; int n = 0;
    for (int i = 6; i < w - 6; i++) {
        int a = v[i];
        if (a < thr || a < v[i - 1] || a <= v[i + 1]) continue;              /* a summit: its left-most column */
        int k = 2;
        while (k <= 6 && v[i - k] <= a && v[i + k] <= a) k++;
        if (k <= 6) continue;                                                /* not the highest within 6 columns */
        int j = 0;
        for (; j < n && !(px[j] > x + i - 24 && px[j] < x + i + 24); j++) {}
        if (j < n) { if (a > ph[j]) { ph[j] = (u8)a; px[j] = (short)(x + i); } continue; }   /* one per 24 px */
        if (n < 3) j = n++;
        else { j = ph[0] <= ph[1] && ph[0] <= ph[2] ? 0 : ph[1] <= ph[2] ? 1 : 2; if (ph[j] >= a) continue; }
        ph[j] = (u8)a; px[j] = (short)(x + i);
    }
    for (int j = 0; j < 3; j++) chaotic_peak_x[j] = px[j];
    chaotic_peak_n = (u8)n;
    chaotic_peak_seq++;
}
FAST void chaotic_flat(const u8 *v, u16 *dst, int w, int h, u32 c, int x)
{
    chaotic_grid_redo(dst);
    int odd = (u32)dst >> 1 & 1;
    u16 *H = heights + odd;                  /* H[odd] on a word as dst[odd] is */
    if (w <= 0) return;
    if (w > 800) w = 800;
    if (chaotic_peak_on && w >= 600) peaks(v, x, w, h);                  /* the main scope, single layout */
    for (int i = 0; i < w; i++) H[i] = v[i];
    int n8 = (w - odd) >> 3, rest = odd + (n8 << 3);
    u32 cc = (c & 0xFFFF) * 0x10001u;
    u32 top = LIGHT ? LT->sig(0, (int)LT->d, 0) : 0, foot = LIGHT ? LT->trace(0, (int)LT->d) : 0;
    for (int thr = h; thr > 0; thr--, dst += SCREEN_W) {
        if (LIGHT) c = LT->mixc(top, foot, (h - thr) * 31 / h), cc = (c & 0xFFFF) * 0x10001u;
        if (odd) dst[0] = H[0] >= thr ? (u16)c : 0;
        if (n8) chaotic_flat_row(dst + odd, H + odd, (u32)thr * 0x10001u, cc, n8);
        for (int i = rest; i < w; i++) dst[i] = H[i] >= thr ? (u16)c : 0;
    }
}

/* A row of the AF-FFT (MULTI), as the flat trace with a colour a row; thr = rows - row.  Its heights are widened on the first. */
FAST void chaotic_af_row(const u8 *v, u16 *d, int w, int thr, u32 c, int row)
{
    int odd = (u32)d >> 1 & 1;
    u16 *H = heights + odd;
    if (w <= 0) return;
    if (w > 800) w = 800;
    if (!row) for (int i = 0; i < w; i++) H[i] = v[i];
    int n8 = (w - odd) >> 3;
    if (odd) d[0] = H[0] >= thr ? (u16)c : 0;
    if (n8) chaotic_flat_row(d + odd, H + odd, (u32)thr * 0x10001u, (c & 0xFFFF) * 0x10001u, n8);
    for (int i = odd + (n8 << 3); i < w; i++) d[i] = H[i] >= thr ? (u16)c : 0;
}

/* The oscilloscope (MULTI): v holds a high and a low for each column; lit from low to high, rows counted from 1.  Written
 * over in place, row by row, as Yaesu's: never blank in between. */
FAST void chaotic_osc(const u8 *v, u16 *d, int w, int rows, u32 c)
{
    int odd = (u32)d >> 1 & 1;
    if (w <= 0) return;
    if (w > 400) w = 400;
    u16 *lo = heights + odd, *hi = lo + 402;
    for (int i = 0; i < w; i++) { hi[i] = v[2 * i]; lo[i] = v[2 * i + 1]; }
    int n4 = (w - odd) >> 2;
    for (int r = 1; r <= rows; r++, d += SCREEN_W) {
        if (odd) d[0] = lo[0] <= r && r <= hi[0] ? (u16)c : 0;
        if (n4) chaotic_osc_row(d + odd, lo + odd, hi + odd, (u32)r * 0x10001u, (c & 0xFFFF) * 0x10001u, n4);
        for (int i = odd + (n4 << 2); i < w; i++) d[i] = lo[i] <= r && r <= hi[i] ? (u16)c : 0;
    }
}

/* One trace of the 3D scope, from its height down to its foot or the first pixel already drawn (a nearer trace).  Two
 * palettes: the second inside the spans of the list (count, then {x, width} pairs, moved by off).  Yaesu walked the
 * list for every column; its entries are empty but for a few seconds' worth, so they are sorted out once. */
typedef struct { u16 w, h; const u16 *px; } pal_t;
typedef struct { int n; struct { u16 x, w; } e[]; } spans_t;
FAST void chaotic_trace3d(u16 *fb, int y, int x, int w, int H, const u8 *v, const pal_t *a, int col, const pal_t *b, const spans_t *l, int off)
{
    u16 (*pal)[240] = (u16 (*)[240])heights;
    int n = a->h, lo[32], hi[32], k = 0;
    if (H > 240) H = 240;                           /* as many as Yaesu's own arrays held; it asks for 149 at most */
    if (n > H) n = H;                               /* only rows above the foot are drawn */
    for (int i = 0; i < n; i++) {
        int at = (a->h - H + i) * a->w + col;
        pal[0][i] = a->px[at]; pal[1][i] = b->px[at];
        if (LIGHT) { pal[0][i] = (u16)lt_rise(i, n); pal[1][i] = (u16)LT->mixc(pal[0][i], 0xFFFF, 8); }
    }
    for (int i = 0; i < l->n && k < 32; i++) if (l->e[i].w) { lo[k] = l->e[i].x + off; hi[k] = lo[k] + l->e[i].w; k++; }
    u16 *top = fb + y * SCREEN_W + x;
    for (int i = 0; i < w; i++, top++) {
        int r = H - v[i], in = 0;
        if (r >= H) continue;
        if (r < 0) r = 0;
        u16 *p = top + r * SCREEN_W;
        if (*p) continue;
        for (int j = 0; j < k; j++) if (x + i >= lo[j] && x + i < hi[j]) { in = 1; break; }
        const u16 *c = pal[in] + r, *end = pal[in] + H;
        do { *p = *c++; p += SCREEN_W; } while (c < end && !*p);
    }
}

/* Yaesu's sprite: {w, h, number of runs, runs {first pixel, length}, pixels}.  A run may go over the right edge. */
typedef struct { u16 w, h; u32 n; const u16 (*run)[2]; const u16 *px; } sprite_t;
FAST void chaotic_sprite(u16 *fb, int y, int x, const sprite_t *s)
{
    if (s == (const sprite_t *)IMG(0xDCCA4) || s == (const sprite_t *)IMG(0xDD9EC) || s == (const sprite_t *)IMG(0xDCCC4) || s == (const sprite_t *)IMG(0x13A37C)) {
        void chaotic_key_face(u16 *fb, int y, int x, int w, int h);
        chaotic_key_face(fb, y, x, s->w, s->h); return;            /* a key's outline: the whole key (rd_grid.c) */
    }
    if (STYLED) { lt_sprite(fb, y, x, s, 0); return; }
    u16 *org = fb + y * SCREEN_W + x;
    const u16 *px = s->px;
    const int W = s->w;
    int row = 0, base = 0;                          /* row's first pixel: runs come in order, so it only steps on */
    for (u32 i = 0, n = s->n; i < n; i++) {
        int at = s->run[i][0], len = s->run[i][1];
        if (at < base) row = base = 0;
        while (at - base >= W) { base += W; row++; }
        while (len > 0) {
            int cx = at - base, m = W - cx;
            if (m > len) m = len;
            u16 *d = org + row * SCREEN_W + cx;
            if (m >= 8) { stock_copy(d, px, (u32)m * 2); px += m; }
            else for (int j = m; j; j--) *d++ = *px++;
            at += m; len -= m;
            if (at - base >= W) { base += W; row++; }
        }
    }
}
/* the same, but only onto black.  Mostly the passband over the scope: 75 to 150 sprites one pixel wide, side by side */
FAST void chaotic_sprite_under(u16 *fb, int y, int x, const sprite_t *s)
{
    if (STYLED) { lt_sprite(fb, y, x, s, 1); return; }
    const u16 *px = s->px;
    u16 *d = fb + y * SCREEN_W + x;                 /* the row being filled */
    const int W = s->w;
    int base = 0;
    for (u32 i = 0, n = s->n; i < n; i++) {
        int at = s->run[i][0], len = s->run[i][1];
        if (at < base) { base = 0; d = fb + y * SCREEN_W + x; }
        while (at - base >= W) { base += W; d += SCREEN_W; }
        if (W == 1) {
            base += len;
            for (; len > 0; len--, d += SCREEN_W, px++) if (!*d) *d = *px;
            continue;
        }
        for (int cx = at - base; len > 0; len--, px++) {
            if (!d[cx]) d[cx] = *px;
            if (++cx == W) { cx = 0; base += W; d += SCREEN_W; }
        }
    }
}

/* The live spectrum in the filter's picture: column i lit from its height v[i] down, onto black only, a colour a row
 * (c); step 2 takes every other height. */
int chaotic_vis_trace(const u8 *v, u16 *d, int w, int rows, const u16 *c, int step);
FAST void chaotic_filter_trace(const u8 *v, u16 *d, int w, int rows, const u16 *c, int step)
{
    if (chaotic_vis_trace(v, d, w, rows, c, step)) return;      /* VISUALIZER (visual.inc) */
    int top = 0;                                    /* the tallest column: the rows above it are empty */
    for (int i = 0; i < w; i++) if (v[i * step] > top) top = v[i * step];
    if (top < rows) { d += (rows - top) * SCREEN_W; c += rows - top; rows = top; }
    for (int thr = rows; thr > 0; thr--, d += SCREEN_W, c++) {
        const u8 *p = v; u16 *q = d, *end = d + w; const u16 ink = *c;
        for (; q < end; q++, p += step) if (*p >= thr && !*q) *q = ink;
    }
}

FAST void chaotic_fill(u16 *fb, u32 c, int y, int x, int w, int h)
{
    if (!c) { stock_clear(fb, y, x, w, h); return; }
    if (STYLED) { lt_fill(fb, c, y, x, w, h); return; }
    if (w <= 0) return;
    u16 *d = fb + y * SCREEN_W + x;
    int odd = (u32)d >> 1 & 1, n8 = (w - odd) >> 3, rest = odd + (n8 << 3);
    u32 cc = (c & 0xFFFF) * 0x10001u;
    for (; h > 0; h--, d += SCREEN_W) {
        if (odd) d[0] = (u16)c;
        if (n8) chaotic_fill_row(d + odd, cc, n8);
        for (int i = rest; i < w; i++) d[i] = (u16)c;
    }
}
