/* What is on for one receiver, beside its mode key, in every layout: a box with NB and DNR as icons, a box with the APRS
 * beacon, the tone mode and +-, faced and joined as the mode and width keys are.  Until then words: beside the band tag in single, packed
 * against the mode key in dual, two rows in the middle in stacked.  Single: rd_filter.c puts them left of the width and shift keys.
 * Dual and stacked: here, from Yaesu's tag routine (hook_lamps.S) in the refresh that changes them, and every UI tick, where somebody cut them. */
#include "light.h"
#define R3 __attribute__((section(".text3")))
#define RD3 __attribute__((section(".rodata3")))
#define static static RD3
#include "icons.h"
#undef static
void chaotic_tag_off(u16 *fb);                              /* bands.c */
void chaotic_key_seam(u16 *fb, int x, int y, int w);        /* rd_filter.c: a face, its seam on the right */
int chaotic_tf_text(u16 *fb, int x, int y, const char *s, u32 c), chaotic_tf_w(const char *s);      /* bands.c: the band tag's letters */

R3 int chaotic_icon_w(int i) { return IC[i].w; }
R3 void chaotic_icon(u16 *fb, int i, int x, int y, u32 c)       /* onto what is there; a store per lit pixel */
{
    const u8 *q = IC_PX + IC[i].at;
    int w = IC[i].w;
    c = lt_i(c);
    for (int k = 0; k < 16 * w; k++) {
        int a = q[k >> 1] >> (k & 1 ? 4 : 0) & 15;
        if (!a) continue;
        u16 *p = &fb[(y + k / w) * SCREEN_W + x + k % w];
        int b = a == 15 ? 0 : (int)lt_bg(*p, y + k / w), r = b >> 11, g = b >> 5 & 63, l = b & 31;
        *p = (u16)(r + ((int)(c >> 11) - r) * a / 15) << 11 | (u16)(g + ((int)(c >> 5 & 63) - g) * a / 15) << 5 | (u16)(l + ((int)(c & 31) - l) * a / 15);
    }
}

#define KEY_H 22
#define PAD 5
#define IN_GAP 8                                                /* between two things in one box: 4 stood too close on the radio; a key for each was too much */
RD3 static const char MODEM[2][4] = {"A12", "A96"};
/* the tag byte: bit 6 NB, 7 DNR; bits 4-5 the APRS beacon (1 AUTO, 2 SMART), 0-2 ENC, TSQ, DCS, PR, RTN (icons) or the APRS modem A12, A96 (words), 3 +- */
R3 static int bcn_ic(int t) { t = t >> 4 & 3; return t == 1 || t == 2 ? IC_AUTO + t - 1 : -1; }
R3 static int mode_w(int m) { return m > 5 ? chaotic_tf_w(MODEM[m - 6]) : chaotic_icon_w(IC_ENC + m - 1); }
/* Bits 8-11 and 12-15: NB's and DNR's level (chaotic_lv), said after the icon where there is room */
#define LV_GAP 3
R3 static const char *lv_txt(char *b, int v) { char *p = b; if (v > 9) { *p++ = '1'; v -= 10; } *p++ = (char)('0' + v); *p = 0; return b; }
R3 static int lv_w(int v) { char b[4]; return v ? LV_GAP + chaotic_tf_w(lv_txt(b, v)) : 0; }
/* a box is as wide as what is in it, each with a gap after it, the last one's given back; nothing in it: 0 */
#define BOX(w) ((w) ? (w) - IN_GAP + 2 * PAD + 1 : 0)
R3 static int noise_w(int t)
{
    int w = (t & 0x40 ? chaotic_icon_w(IC_NB) + lv_w(t >> 8 & 15) + IN_GAP : 0) + (t & 0x80 ? chaotic_icon_w(IC_DNR) + lv_w(t >> 12 & 15) + IN_GAP : 0);
    return BOX(w);
}
R3 static int tone_w(int t)
{
    int w = (bcn_ic(t) >= 0 ? chaotic_icon_w(bcn_ic(t)) + IN_GAP : 0) + (t & 7 ? mode_w(t & 7) + IN_GAP : 0) + (t & 8 ? chaotic_icon_w(IC_PM) + IN_GAP : 0);
    return BOX(w);
}
R3 static int one(u16 *fb, int i, int x, int y, int v)          /* an icon, its level after it; where the next one starts */
{
    char b[4];
    chaotic_icon(fb, i, x, y + 3, 0xFFFF); x += chaotic_icon_w(i);
    if (v) chaotic_tf_text(fb, x + LV_GAP, y + 1, lv_txt(b, v), 0xFFFF);
    return x + lv_w(v) + IN_GAP;
}
R3 static int fit(int tags, int x1, int min) { return x1 - noise_w(tags) - tone_w(tags) < min ? tags & 0xFF : tags; }      /* no room for all: first the levels go */
/* how far left the boxes reach from x1; one that would pass min is left out, the tone's first */
R3 int chaotic_strip_x(int tags, int x1, int min)
{
    tags = fit(tags, x1, min);
    int n = noise_w(tags), t = tone_w(tags);
    if (x1 - n - t < min) t = 0;
    return x1 - t - n < min ? x1 : x1 - n - t;
}
R3 void chaotic_strip_put(u16 *fb, int tags, int x1, int y, int min)
{
    tags = fit(tags, x1, min);
    int n = noise_w(tags), x = chaotic_strip_x(tags, x1, min), t = x1 - x - n;
    if (x == x1) return;
    if (n) {
        chaotic_key_seam(fb, x, y, n);
        int p = x + PAD;
        if (tags & 0x40) p = one(fb, IC_NB, p, y, tags >> 8 & 15);
        if (tags & 0x80) one(fb, IC_DNR, p, y, tags >> 12 & 15);
        x += n;
    }
    if (t <= 0) return;
    chaotic_key_seam(fb, x, y, t);
    int m = tags & 7; x += PAD;
    if (bcn_ic(tags) >= 0) x = one(fb, bcn_ic(tags), x, y, 0);
    if (m > 5) { chaotic_tf_text(fb, x, y + 1, MODEM[m - 6], 0xFFFF); x += mode_w(m) + IN_GAP; }
    else if (m) x = one(fb, IC_ENC + m - 1, x, y, 0);
    if (tags & 8) one(fb, IC_PM, x, y, 0);
}

/* the icon that is a FUNC row's legend, -1 none; first: its value's first letter, BEACON: 2 = SMART */
R3 int chaotic_row_icon(int id, int first)
{
    RD3 static const u8 OF[6] = {0x09, 0x10, 0x0F, 0x11, 0x49, 0x4A};      /* icons.h's first six: PROCESSOR, KEYER, MONITOR, BREAK-IN, BLANKER, NOISE RED. */
    for (int i = 0; i < 6; i++) if (OF[i] == id) return i;
    if (id == 0x68) return first == 'E' ? IC_ENC : first == 'D' ? IC_DCS : first == 'P' ? IC_PR : first == 'R' ? IC_RTN : IC_TSQ;      /* SQUELCH; OFF: TSQ's, grey */
    return id == 0x83 ? first == 2 ? IC_SMART : IC_AUTO : id == 0x62 ? IC_PM : -1;      /* BEACON; SHIFT */
}

/* ---- dual (its two halves' mode keys at x 320 and 720) and stacked (720, one over the other) */
#define HD_LIT (STYLED ? HD_LIT_L : 0x5B0D)                                           /* a face's top highlight row (rd_filter.c) */
static struct { u8 on, layout; u16 tags; short x, x1, y, min; } sd[3];      /* left / upper, right / lower; 2: single */
R3 int chaotic_strip_left(int x)       /* the left edge of our boxes when they stand at x in the upper header, else 0 (rd_filter.c, stale) */
{
    int f = FRAME(0), k = f == 2 ? 1 : f == 3 ? 0 : 2;
    return sd[k].on && sd[k].layout == (k == 2 ? 0 : f) && x >= sd[k].x && x < sd[k].x1 ? sd[k].x : 0;
}
R3 static int cut(const u16 *fb, int k)                         /* somebody cleared part of them: the top highlight row and a lower one at a few places */
{
    if (sd[k].x == sd[k].x1) return 0;
    const u16 *r = fb + (sd[k].y + 1) * SCREEN_W, *q = r + 17 * SCREEN_W;
    if (sd[k].layout == 2 && sd[k].x < 190 + 400 * k && !q[190 + 400 * k]) return 1;      /* Yaesu's clear of the memory X, 186-195, falls between them */
    for (int i = 0, n = sd[k].x1 - sd[k].x; i < 5; i++) {
        int x = sd[k].x + 3 + (n - 8) * i / 4;
        if ((r[x] != HD_LIT && r[x + 4] != HD_LIT) || !q[x]) return 1;     /* a seam between two boxes is not a cut */
    }
    return 0;
}
R3 static void put_at(u16 *fb, int k, int layout, int tags, int x1, int y, int min)
{
    int same = sd[k].on && sd[k].layout == layout && sd[k].y == y;
    if (same && sd[k].tags == tags && sd[k].x1 == x1 && sd[k].min == min && !cut(fb, k)) return;
    int x = chaotic_strip_x(tags, x1, min), from = same && sd[k].x < x ? sd[k].x : x, to = same && sd[k].x1 > x1 ? sd[k].x1 : x1;
    sd[k].on = 1; sd[k].layout = (u8)layout; sd[k].tags = (u16)tags; sd[k].x = (short)x; sd[k].x1 = (short)x1; sd[k].y = (short)y; sd[k].min = (short)min;
    if (x > from) fill_rect(fb, 0, y, from, x - from, KEY_H);
    if (to > x1 && layout) fill_rect(fb, 0, y, x1, to - x1, KEY_H);
    chaotic_strip_put(fb, tags, x1, y, min);
}
R3 static void side(u16 *fb, int k, int layout, int tags, int clar, int min)
{
    if (layout == 2) put_at(fb, k, 2, tags, 320 + 400 * k, 32, min);
    else put_at(fb, k, 3, tags, clar ? 524 : 720, 32 + 199 * k, min);       /* CLAR's words start at 529 */
}
R3 void chaotic_strip_single(u16 *fb, int tags, int x1, int min) { sd[0].on = sd[1].on = 0; put_at(fb, 2, 0, tags, x1, 32, min); }     /* right of x1: rd_filter.c's */
int chaotic_row_end(const u8 *f, int slot);                     /* mem_row.c: the memory channel's number, X and name end there */
#define BLK(slot, swap) (slot_block(slot, swap) & 1)
#define FIRST(f, slot) (chaotic_row_end(f, slot) + 4)
R3 int chaotic_strip_from(int slot)                             /* our boxes' left edge in a slot's header, 800 with none (mem_row.c wipes up to it) */
{
    int k = slot < 2 ? 2 : slot & 1;
    return sd[k].on && sd[k].layout == (slot < 2 ? 0 : slot > 7 ? 3 : 2) && sd[k].x < sd[k].x1 ? sd[k].x : 800;
}
/* NB's and DNR's level of the receiver a slot shows, for bits 8-15 of the tags: data 0x2A SUB, 0x2B MAIN (tools/dev/make_main_line.py) */
int chaotic_lv(const volatile u8 *f, int slot) { return f[0x2A + (slot < 2 ? !(f[0x21] >> 7) : BLK(slot, 0))] << 8; }
const u8 *chaotic_nb;                                           /* the frame being drawn, at the slot's block (hook_lamps.S) */
int chaotic_lv_new(int slot) { return chaotic_lv(chaotic_nb + 1 - 0x4C * (slot < 2 ? 0 : BLK(slot, 0)), slot); }
/* from the tag routine: the new frame's tag byte and memory channel, not in the mirror yet */
R3 void chaotic_dual_tags(u16 *fb, int tags, const u8 *f, int slot)
{
    int k = slot & 1, layout = slot > 7 ? 3 : 2; tags |= chaotic_lv_new(slot);
    chaotic_tag_off(fb);                                        /* the single layout's band tag, before ours: it takes off every pixel that is still its own */
    side(fb, k, layout, tags, layout == 3 && sd[k].layout == 3 && sd[k].x1 == 524, FIRST(f, slot));
}
R3 void chaotic_dual_heal(u16 *fb, const u8 *f, int slot) { int k = slot & 1; if (sd[k].on) side(fb, k, sd[k].layout, sd[k].tags, sd[k].x1 == 524, FIRST(f, slot)); }
R3 void chaotic_strip_tick(u16 *fb, int layout)
{
    if (layout != 2 && layout != 3) { sd[0].on = sd[1].on = 0; return; }
    sd[2].on = 0;
    if (layout == 2 && fb[33 * SCREEN_W + 330] != HD_LIT) return;      /* his keys are not up yet: the last screen */
    for (int k = 0; k < 2; k++) {
        int b = 0x4C * BLK((layout == 3 ? 8 : 2) + k, FRAME(0xA3) & 0x80), slot = (layout == 3 ? 8 : 2) + k;
        if (fb[((layout == 2 ? 32 : 32 + 199 * k) + 1) * SCREEN_W + (layout == 2 ? 320 + 400 * k : 720) + 10] != HD_LIT) continue;     /* no mode key: a pop-up, or he is not done */
        side(fb, k, layout, FRAME(0xC7 + b) | chaotic_lv(&FRAME(0), slot), FRAME(0xC4 + b) & 3, FIRST((const u8 *)&FRAME(0) - 1 + b, slot));
    }
}
/* before Yaesu's CLAR painter (hook_lamps.S; nf = the new frame, one byte ahead of FRAME): stacked's words need the place the boxes have.  1 = not
 * his at all: in single CLAR is said in the row above the scope (bands.c) */
R3 int chaotic_clar_first(const u8 *nf, int slot)
{
    if (slot < 2) return 1;
    if (slot < 8 || slot > 9) return 0;
    int k = slot & 1, on = nf[1 + 0xC4 + 0x4C * BLK(slot, nf[1 + 0xA3] & 0x80)] & 3;
    if (on && sd[k].on && sd[k].layout == 3 && sd[k].x1 == 720) side(fb_from_handle(METER_FB_HANDLE), k, 3, sd[k].tags, 1, sd[k].min);
    return 0;
}
/* The small name's line (0x3F994): Yaesu clears twelve characters' room.  In our headers the name is mem_row.c's, nothing of his to clear (slots 4 and 7: x 404, 402) */
R3 void chaotic_name_clear(u16 *fb, int y, int x, int w, int h) { if (x > 400 && x < 405) ((void (*)(u16 *, int, int, int, int))IMG(0x62504))(fb, y, x, w, h); }
