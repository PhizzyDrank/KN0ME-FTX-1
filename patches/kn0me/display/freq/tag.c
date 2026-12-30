/* The memory tag in place of the frequency (frame byte 0xA7 bit 4: the painter
 * 0x3F330 then draws the tag from offset 0xDE, through 0x3F264, instead of the
 * digits).  Yaesu draws it about half the digits' height, in a fixed blue per
 * slot.  Here it fills the digit area, in the frequency colour and its gradient
 * (red while transmitting, like the digits), with Yaesu's own text engine; and
 * the small name above it, which would repeat the tag, shows the frequency. */
#include "freq.h"

#define TAG_BIT   0x10                  /* frame byte 0xA7 (the painter's r8): show the tag */
#define AREAS     ((const u16 *)*(const volatile u32 *)IMG(0x3FA08))   /* per slot: x, y, w, h, 0 */

u32 freq_tint(u32 code);
int freq_gradient(void);
extern u8 freq_style;

static u16 *at(u16 *fb, int x, int y) { return fb + y * SCREEN_W + x; }

static void wipe(u16 *fb, int x, int y, int w, int h)  /* not the stock clear: nothing to report */
{
    for (; h-- > 0; y++) { u16 *p = at(fb, x, y); for (int i = 0; i < w; i++) p[i] = 0; }
}

/* bounding box of what is drawn in (x, y, w, h); 0 = nothing */
static int ink(u16 *fb, int x, int y, int w, int h, int *bx, int *by, int *bw, int *bh)
{
    int x0 = x + w, y0 = y + h, x1 = -1, y1 = -1;
    for (int r = y; r < y + h; r++) {
        const u16 *p = at(fb, x, r);
        for (int i = 0; i < w; i++)
            if (p[i]) { if (x + i < x0) x0 = x + i; if (x + i > x1) x1 = x + i; if (r < y0) y0 = r; y1 = r; }
    }
    if (x1 < 0) return 0;
    *bx = x0; *by = y0; *bw = x1 - x0 + 1; *bh = y1 - y0 + 1;
    return 1;
}

/* a C4FM caller's glyph (src/scope_line.inc), through the first word of the meter payload: 38 rows, never another size; its width; fb 0: only that */
#define TAG_ROWS 38
#define TAG_GLYPH ((int (*)(u16 *, int, int, int))*(const u32 *)0x6069DB10u)

/* in place of 0x3F264(tag, slot, ...): tag = 13 ASCII bytes, code = the painter's r8 */
__attribute__((optimize("Os"))) void freq_tag(const u8 *tag, u32 slot, u32 code, u16 *fb)
{
    if (slot >= 10) return;
    const u16 *a = AREAS + 5 * slot;
    int x = a[0], y = a[1], w = a[2], h = a[3], n = 0;
    if (x + w > SCREEN_W) w = SCREEN_W - x;  /* slot 5's runs past the edge: no wrap into the next row */
    if (w < 16 || h < 8) return;
    u16 g[13];
    int gl = tag[12] & 0x80 ? tag[12] & 63 : 0;     /* MAIN: the caller sends a glyph (make_main_c4fm_glyph.py); it takes the place of Yaesu's '>' */
    if (gl) tag++;
    for (int i = 0; i < (gl ? 11 : 13) && tag[i]; i++) g[i] = tag[i], n = i + 1;
    while (n && g[n - 1] == ' ') n--;
    if (!n) return;

    int bx, by, bw, bh;
    int t = w >= 300 ? 20 : 12;              /* trial size, small enough that 13 letters fit the area: measured, then scaled */
    draw_text(fb, g, n, t, t, 0xFFFF | LIT_C, LIT_C, x + 2, y + 2, 1, 0, 1);
    int seen = ink(fb, x, y, w, h, &bx, &by, &bw, &bh);
    wipe(fb, x, y, w, h);
    if (!seen) return;
    int dx = bx - (x + 2), dy = by - (y + 2);
    int gw = gl && h >= TAG_ROWS ? TAG_GLYPH(0, gl, 0, 0) : 0;
    if (gw) gw += 12;                        /* and the gap to the call */
    int s = t * (w - (w < 400 && !gw ? w / 10 : 8) - gw) / bw, sh = t * (h - 6) / bh;   /* dual: a tenth clear between the two */
    if (sh < s) s = sh;
    if (s > 199) s = 199;
    if (s < 12) s = 12;
    int tw = gw + bw * s / t, th = bh * s / t, x0 = x + (w - tw) / 2, y0 = y + (h - th) / 2;
    if (gw) TAG_GLYPH(fb, gl, x0, y + (h - TAG_ROWS) / 2);
    draw_text(fb, g, n, s, s, 0xFFFF | LIT_C, LIT_C, x0 + gw - dx * s / t, y0 - dy * s / t, 1, 0, 1);

    /* the engine drew white over black: green is the cover.  Tint it as freq_digit tints the digits */
    u32 c = freq_tint(code & 7);
    int grad = freq_gradient();
    if (!ink(fb, x, y, w, h, &bx, &by, &bw, &bh)) return;
    for (int r = 0; r < bh; r++) {
        u32 k = grad ? freq_shade(freq_style, r, bh) : c, R = k >> 11, G = k >> 5 & 63, B = k & 31;
        u16 *p = at(fb, bx, by + r);
        for (int i = 0; i < bw; i++) {
            u32 v = (p[i] >> 5 & 63) >> 1;
            if (!v) { p[i] = 0; continue; }
#define PART(q) ((q) * v * 2115 >> 16)                          /* / 31 */
            p[i] = STYLED ? (u16)LT->mixc(LT->page(by + r), k, (int)v) : v >= 31 ? (u16)k : (u16)(PART(R) << 11 | PART(G) << 5 | PART(B));
        }
    }
}

/* ---- the small name above: with the tag in the big place, the frequency ---- */

/* the painter's 5 BCD bytes, its leading zeros blank (F) as it makes them before drawing */
static void norm(u8 *o, const u8 *d)
{
    int lead = 1;
    for (int i = 0; i < 10; i++) {
        u32 v = d[i >> 1] >> (i & 1 ? 0 : 4) & 15;
        if (lead && (v == 0 || v == 15)) v = 15; else lead = 0;
        o[i] = (u8)v;
    }
}
/* per slot: the small spot shows the frequency (a named memory channel). At the start of this payload, 0x606ADE00:
 * bands.c hides the band tag there, which would sit on that line. */
__attribute__((section(".shared"))) u8 tagged[12];

/* in place of the painter's name compare (0x3F93C: new, old, 26): new and old
 * are its copies of the name; 8 bytes below the new one are the new digits,
 * 0x40 above the old one the old digits.  Not 0: draw the small spot again. */
__attribute__((section(".tiles.text"), noinline)) int freq_name_cmp(const u8 *now, const u8 *before, u32 len, u32 code, u32 slot)
{
    int differ = 0;
    for (u32 i = 0; i < len; i++) differ |= now[i] != before[i];
    int tag = !!(code & TAG_BIT);
    if (slot < 10) {
        if (tagged[slot] != tag) { tagged[slot] = (u8)tag; differ = 1; }
        if (tag) {
            u8 p[10], q[10];
            norm(p, now - 8); norm(q, before + 0x40);
            for (int i = 0; i < 10; i++) differ |= p[i] != q[i];
        }
    }
    return differ;
}

/* the small spot's text with the tag shown: the frequency, "446.000.000", into the name's copy */
__attribute__((optimize("Os"), section(".af"))) void freq_name_text(u16 *name, u32 code)
{
    if (!(code & TAG_BIT)) return;
    u8 d[10];
    norm(d, (const u8 *)name - 8);
    int n = 0;
    for (int i = 0; i < 10; i++) {
        if (d[i] == 15) continue;
        if (n && (i == 4 || i == 7)) name[n++] = '.';
        name[n++] = (u16)('0' + d[i]);
    }
    for (int i = n; i < 12; i++) name[i] = ' ';
}
