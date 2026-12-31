/* FUNC -> CUSTOM -> LOOK: the page of the ten looks, a small home screen each, and
 * CUSTOMIZE, what one look is made of.  Part of func_list.c, in .light.  MAIN's half: tools/dev/make_main_look.py.  Its frame, cmd 0x37: page 5 LOOK, 6
 * CUSTOMIZE at 0x13A; the knob's place + 1; the look in use; the open cell, 1-9; then six bytes for each look as it would come up, or the live settings.
 * The small screens are drawn at their size from those six bytes, in that look's colours, whatever the style of the screen they stand on. */
#include "look_pages.h"
#include "look_art.h"
#define LP_ON(nf)  (F(nf, 0x13A) == 5 || F(nf, 0x13A) == 6)
#define MW 188
#define MH 112
#define WHITE_L (NAME_C)
extern u8 chaotic_tints; void chaotic_take(const u8 *f); u32 chaotic_text_color(int t);                        /* custom.c */
void lt_set_of(lset *own, int style, int text);       /* light.c */
static u8 lp_on;                                      /* the page on screen, 5 or 6 */
static u8 lp_tint LVAR = 0;                           /* chaotic_tints then: T-COLOR is on most of it */
static u8 lp[64] LVAR = {0};                          /* its bytes, from 0x13A on */
typedef struct { u8 f, d, a, t, g, m, r1, r2, s; } slot_t;

LCODE static slot_t slot(const u8 *v)
{
    slot_t o = { v[0] & 31, v[1] & 31, v[2] & 31, v[3] & 15, v[3] >> 4, v[1] >> 5 & 3, v[4] & 15, v[4] >> 4, v[5] & 15 };
    if (o.d > 17) o.d = 0;
    if (o.a > 17) o.a = 0;
    if (o.t > 14) o.t = 0;
    if (o.g > 8) o.g = 0;
    if (o.r1 > 14) o.r1 = 0;
    if (o.r2 > 14) o.r2 = 0;
    if (o.s >= LP_GROUNDS) o.s = 0;
    return o;
}
static inline u32 c565(lrgb c) { return 0 == ((c.r | c.g | c.b) >> 3) ? 1 : (u32)(c.r >> 3) << 11 | (u32)(c.g >> 2) << 5 | (u32)(c.b >> 3); }

/* one small home screen; x even: rows go out as words */
LCODE static void mini(u16 *fb, int x0, int y0, slot_t o)
{
    lset k; lt_set_of(&k, o.s, o.t);
    int light = o.s >= PALE;
    u16 sig[64], au[13], line[MW]; u32 (*mx)(u32, u32, int) = LT->mixc;
    u32 pane = c565(k.pane), label = c565(k.label), key = c565(k.key[8]), ink = light ? k.pool->text[o.t].ink : chaotic_text_color(o.t), ofs = c565(k.off), rule = mx(pane, label, 5);
    for (int i = 0; i < 64; i++) sig[i] = (u16)LT->colour(&k, 1, o.d, i, 0);
    for (int i = 0; i < 13; i++) au[i] = (u16)LT->colour(&k, 2, o.a, 4 + i * 3, 0);
    int flat = sig[2] == sig[50];                     /* one colour all the way: the waterfall has it by strength, as the radio's */
    u32 grid = o.g == 6 ? mx(pane, 0x2D9F, 14) : o.g == 7 ? mx(pane, 0xFC00, 14) : o.g == 8 ? mx(pane, sig[16], 14) : rule, seed = 0x1D872B41u;
    for (int y = 0; y < MH; y++) {
        u32 bg = y < 55 ? mx(c565(k.p0), c565(k.p1), y * 10 / 55) : pane;
        if (y < 7) bg = c565(k.bar[y * 2]);
        if (y >= 40 && y < 55 && !(lt_opens >> o.s & 1)) bg = key;
        for (int x = 0; x < MW; x++) line[x] = (u16)bg;
        if (y >= 9 && y < 37) {                       /* the frequency */
            const u8 *m = LA_DIGITS + (y - 9) * 50; u32 c = LT->colour(&k, 0, o.f, y - 9, 28);
            for (int x = 0; x < 100; x++) { int v = m[x >> 1] >> (x & 1 ? 0 : 4) & 15; if (v) line[84 + x] = (u16)mx(bg, c, v * 31 / 15); }
        }
        if (o.m == 1 && y >= 15 && y < 29) for (int i = 0; i < 60; i++) if (i % 5 < 4) line[6 + i] = (u16)(i < 35 ? label : ofs);
        if (o.m == 3) {
            static const u8 S9[2][13] LDATA = {{126,255,192,192,192,254,127,3,3,3,3,255,126},{126,255,195,195,195,255,127,3,3,3,3,255,126}};
            if (y >= 14 && y < 27) for (int d = 0; d < 2; d++) for (int i = 0; i < 8; i++) if (S9[d][y - 14] >> (7 - i) & 1) line[6 + 10 * d + i] = (u16)label;
            if (y >= 30 && y < 33) for (int i = 0; i < 64; i++) line[6 + i] = (u16)(i < 38 ? label : ofs);
        }
        if (o.m == 0 || o.m == 2) for (int x = 2; x < 78; x++) {      /* a needle's scale, or the band of ARC: circles round (40, 70) */
            int dx = x - 40, dy = 70 - y, r = dx * dx + dy * dy;
            if (dy < 26 || dy > 60 || dx * dx > 36 * 36) continue;
            if (o.m == 2) { if (r >= 50 * 50 && r < 56 * 56) line[x] = (u16)(dx < 10 ? label : ofs); }
            else if (r >= 55 * 55 && r < 57 * 57) line[x] = (u16)(dx > 16 ? 0xE0A3 : label);
            else if (dy < 58 && dy > 38 && dx + 4 >= (dy - 30) / 3 && dx + 4 < (dy - 30) / 3 + 2) line[x] = 0xE0A3;
        }
        if (y >= 43 && y < 46) for (int i = 0; i < 4; i++) for (int x = 0; x < 17; x++) line[8 + 27 * i + x] = (u16)label;
        if (y >= 48 && y < 52) for (int i = 0; i < 4; i++) for (int x = 0; x < 13; x++) line[9 + 27 * i + x] = (u16)ink;
        if (y >= 41 && y < 54) for (int i = 0; i < 64; i++) {         /* the received audio */
            int h = 13 - ((i - 26) * (i - 26) >> 7) - (i * 7 & 3); if (54 - y <= h) line[118 + i] = au[y - 41];
        }
        if (y >= 55 && y < 85) {
            int up = 85 - y;
            for (int x = 0; x < MW; x++) {
                int v = x % 47 == 46, h = up % 10 == 0, on = o.g == 0 ? v || h : o.g == 1 ? x == 93 || up == 10 : o.g == 2 ? up == 14 : o.g == 3 ? 0 : o.g == 4 ? v && up < 6 : o.g == 5 ? h && x < 170 : v || h;
                if (up <= LA_TRACE[x]) line[x] = sig[up >= LA_TRACE[x] - 1 ? 8 : 44 - up];
                else if (on) line[x] = (u16)grid;
            }
        }
        if (y >= 85) for (int x = 0; x < MW; x++) {
            seed = seed * 1664525u + 1013904223u;
            int v = LA_TRACE[x] * 2 + (int)(seed >> 28) - 2; v = 63 - (v < 0 ? 0 : v > 50 ? 50 : v); line[x] = flat ? (u16)mx(pane, sig[0], (63 - v) * 31 / 50) : sig[v];
        }
        u32 *p = (u32 *)(fb + (y0 + y) * SCREEN_W + x0);
        for (int x = 0; x < MW; x++) if (!line[x]) line[x] = 1;      /* 0 lets the page of a light style through */
        for (int x = 0; x < MW; x += 2) *p++ = line[x] | (u32)line[x + 1] << 16;
    }
}
/* the ring round the dial, on the dark of the radio's front */
LCODE static void ring(u16 *fb, int cx, int cy, int c)
{
    const u8 *m = LA_RING; u32 on = c == 3 ? 0x5ACB : LP_RING[c];
    for (int y = -9; y < 10; y++) { u16 *p = fb + (cy + y) * SCREEN_W + cx - 9; for (int x = 0; x < 19; x++, m++, p++) if (*m) *p = (u16)LT->mixc(LT->mixc(*p, 0x1082, (*m >> 4) * 31 / 15), on, (*m & 15) * (c == 3 ? 16 : 31) / 15); }
}
LCODE static void frame(u16 *fb, u32 c, int x, int y, int w, int h, int n)
{
    fill_rect(fb, c, y, x, w, n); fill_rect(fb, c, y + h - n, x, w, n); fill_rect(fb, c, y + n, x, n, h - 2 * n); fill_rect(fb, c, y + n, x + w - n, n, h - 2 * n);
}
LCODE static void word(u16 *fb, const char *s, int size, u32 c, u32 bg, int x, int y, int al)
{
    u16 o[34]; int n = utf(o, s, 34); draw_text(fb, o, n, size, size, c, bg, x, y, al, 0, 1);
}
/* a key's ground here: plain, or under the knob; its inks */
typedef struct { u32 bg, name, val; int full; } face_t;
LCODE static face_t face(int sel)
{
    int full = sel && lt_glow(); u32 w = ROW_INK | (STYLED ? LIT_C : 0);
    return (face_t){ full ? lt_litkey(24, 48) | LIT_C : sel ? ROW_SEL : ROW_BG, full ? w : NAME_C, full ? w : chaotic_amber, full };
}
/* a look: its small screen, name, ring colours; its frame while it is the one in use */
LCODE static void look_tile(u16 *fb, int x, int y, int h, const u8 *v, const char *name, int sel, int cur)
{
    face_t f = face(sel); slot_t o = slot(v);
    fill_rect(fb, f.bg, y, x, 196, h);
    mini(fb, x + 4, y + 4, o);
    word(fb, name, 19, f.name, f.bg, x + 8, y + 121, 1);
    ring(fb, x + 160, y + 130, o.r1); ring(fb, x + 181, y + 130, o.r2);
    if (cur) frame(fb, chaotic_amber, x, y, 196, h, 3);
    if (sel && !f.full) frame(fb, NAME_C, x + (cur ? 3 : 0), y + (cur ? 3 : 0), 196 - (cur ? 6 : 0), h - (cur ? 6 : 0), 1);
}
LCODE static void lk_cell(u16 *fb, int x, int y, const char *name, const char *val, int sel, int open)
{
    face_t f = face(sel || open); u32 w = ROW_INK | (STYLED ? LIT_C : 0);
    fill_rect(fb, f.bg, y, x, 196, 60);
    word(fb, val, 21, open ? w : f.val, f.bg, x + 10 + 14 * !!open, y + VAL_DY, 1);
    if (open) {
        int to = ink_end(fb, y + VAL_DY, y + 58, x + 24, x + 180, (u16)lt_s(f.bg));
        glow(fb, x, y, 196, 60); arrow(fb, x + 10, y + VAL_DY + 8, 1); arrow(fb, to + 13, y + VAL_DY + 8, -1);
        word(fb, val, 21, w, shade(GLOW_AT(VAL_DY + 8, 60), 8), x + 24, y + VAL_DY, 1);
        f.bg = shade(GLOW_AT(NAME_DY + 8, 60), 8); f.name = w;
    }
    word(fb, name, 21, f.name, f.bg, x + 10, y + NAME_DY, 1);
    if ((sel && !f.full) || open) fill_rect(fb, chaotic_amber, y, x, 4, 60);
}
#define CX(n) (2 + 200 * (n))
LCODE static void look_page(u16 *fb, const u8 *d, int all)
{
    int cur = d[1] - 1, was = lp[1] - 1;
    for (int i = 0; i <= LP_LOOKS; i++) {
        int x = CX(i % 4), y = 36 + 148 * (i / 4), s = i == cur, me = i == d[2], same = !all && s == (i == was) && (i == LP_LOOKS ? d[2] == lp[2] : me == (i == lp[2]));
        const u8 *v = d + 4 + 6 * i;
        if (i < LP_LOOKS) for (int k = 0; k < 6 && same; k++) same = v[k] == lp[4 + 6 * i + k];
        if (same) continue;
        if (i < LP_LOOKS) { look_tile(fb, x, y, 144, v, LN_LOOK[i], s, me); continue; }
        face_t f = face(s); fill_rect(fb, f.bg, y, x, 396, 144);
        for (int j = 0; j < 3; j++) { int at = y + 48 + 24 * j, k = x + 30 + (j == 0 ? 27 : j == 1 ? 63 : 40); fill_rect(fb, HEAD_C, at - 1, x + 30, 91, 2); fill_rect(fb, f.val, at - 8, k - 4, 9, 17); }
        word(fb, "CUSTOMIZE", 24, f.name, f.bg, x + 150, y + 50, 1); word(fb, LN_LOOK[d[2]], 21, f.val, f.bg, x + 150, y + 82, 1);
        if (s && !f.full) frame(fb, NAME_C, x, y, 396, 144, 1);
    }
}
LCODE static const char *cell_name(slot_t o, int i)
{
    int p = o.s >= PALE;
    return i == 0 ? RN_F[p][o.f] : i == 1 ? RN_T[p][o.t] : i == 2 ? RN_D[p][o.d] : i == 3 ? RN_A[p][o.a] : i == 4 ? RN_G[o.g] : i == 5 ? LN_METER[o.m] : LN_RING[i == 6 ? o.r1 : o.r2];
}
LCODE static void look_head(u16 *fb, const char *s, int y) { word(fb, s, 15, HEAD_C, BG, 8, y, 1); }
LCODE static void customize_page(u16 *fb, const u8 *d, int all)
{
    slot_t o = slot(d + 4), w = slot(lp + 4); int cur = d[1] - 1, was = lp[1] - 1, p = o.s >= PALE, live = 0;
    for (int k = 0; k < 6; k++) live |= d[4 + k] != lp[4 + k];
    if (all) { look_head(fb, "BACKGROUND", 37); look_head(fb, "ACCENT: ALL THE COLORS AT ONCE", 137); look_head(fb, "ONE BY ONE", 199); }
    for (int i = 0; i < LP_PLACES; i++) {
        int s = i == cur, moved = all || s != (i == was);
        if (i < LP_GROUNDS) {
            if (!moved && (i == o.s) == (i == w.s) && !(i == 7 && live)) continue;
            int x = 2 + 133 * (i % 6), y = 56 + 40 * (i / 6); lset k; lt_set_of(&k, i, o.t);
            u32 pg = c565(k.p0) | LIT_C, ky = c565(k.key[8]) | LIT_C;
            fill_rect(fb, pg, y, x, 131, 36); fill_rect(fb, ky, y + 4, x + 4, 123, 28);
            word(fb, LN_GROUND[i], 15, c565(k.label) | LIT_C, ky, x + 65, y + 10, 0);
            if (i == o.s) frame(fb, chaotic_amber, x, y, 131, 36, 3); else frame(fb, RULE, x, y, 131, 36, 1);
            if (s) frame(fb, NAME_C, x + 3 * (i == o.s), y + 3 * (i == o.s), 131 - 6 * (i == o.s), 36 - 6 * (i == o.s), 2);
        } else if (i < LP_GROUNDS + LP_ACCENTS) {
            int n = i - LP_GROUNDS; const u8 *a = LP_ACC[n][p], *b = LP_ACC[n][w.s >= PALE];
            int on = o.f == a[0] && o.t == a[1] && o.d == a[2] && o.a == a[3], on_was = w.f == b[0] && w.t == b[1] && w.d == b[2] && w.a == b[3];
            if (!moved && on == on_was) continue;
            int x = 2 + 80 * n, y = 156;
            fill_rect(fb, BG, y, x, 76, 36); fill_rect(fb, LP_SWATCH[n] | LIT_C, y + 5 * (s || on), x + 5 * (s || on), 76 - 10 * (s || on), 36 - 10 * (s || on));
            if (s || on) frame(fb, s ? NAME_C : chaotic_amber, x, y, 76, 36, s ? 3 : 2);
        } else if (i < LP_DEF) {
            int n = i - LP_CELL0, open = d[3] == n + 1; const char *v = cell_name(o, n);
            if (!moved && open == (lp[3] == n + 1) && v == cell_name(w, n)) continue;
            lk_cell(fb, CX(n % 3), 218 + 66 * (n / 3), LN_CELL[n], v, s, open);
        } else if (moved) {
            face_t f = face(s); int x = i == LP_DEF ? 2 : 602;
            fill_rect(fb, f.bg, 416, x, 196, 60); word(fb, i == LP_DEF ? "DEFAULT" : "BACK", 21, f.name, f.bg, x + 98, 436, 0);
            if (s && !f.full) fill_rect(fb, chaotic_amber, 416, x, 4, 60);
        }
    }
    if (all || live) look_tile(fb, 602, 218, 144, d + 4, LN_LOOK[d[2] < LP_LOOKS ? d[2] : 0], 0, 0);
}
/* the status bar's word on these pages: LOOK, or the look CUSTOMIZE is about; not the function the FUNC knob has got meanwhile (rd_status.c) */
LCODE int chaotic_look_word(u16 *g)
{
    return !lp_on ? 0 : utf(g, lp_on == 5 ? "LOOK" : LN_LOOK[lp[2] < LP_LOOKS ? lp[2] : 0], 16);
}
LCODE static void lp_paint(const u8 *nf, int all)
{
    chaotic_take(nf);
    u16 *fb = fb_from_handle(METER_FB_HANDLE); u8 d[64];
    for (int i = 0; i < 64; i++) d[i] = F(nf, 0x13A + i);
    if (d[2] >= LP_LOOKS) d[2] = 0;
    if (all || lp_on != d[0] || lp_tint != chaotic_tints) { all = 1; fill_rect(fb, BG, 30, 0, SCREEN_W, 450); }
    int word_on = !all && lp[0] == d[0] && lp[2] == d[2]; lp_tint = chaotic_tints; lp_on = d[0];
    if (d[0] == 5) look_page(fb, d, all); else customize_page(fb, d, all);
    for (int i = 0; i < 64; i++) lp[i] = d[i];
    if (!word_on) ((void (*)(const u8 *))IMG(0x3DEA4))(nf);
}
LCODE static void lp_touch(int x, int y)
{
    int n = -1, c = x / 200, r;
    if (lp_on == 5) { r = (y - 34) / 148; if (y >= 34 && r < 3) { n = 4 * r + c; if (n > LP_LOOKS) n = LP_LOOKS; n += LP_PLACES; } }
    else if (y < 54) ;
    else if (y < 134) n = x / 133 > 5 ? -1 : x / 133 + 6 * (y >= 94);
    else if (y >= 154 && y < 194) n = LP_GROUNDS + x / 80;
    else if (y >= 216 && y < 414) { n = LP_CELL0 + c + 3 * ((y - 216) / 66); if (c > 2 || n >= LP_DEF) n = -1; }      /* the ninth place is empty */
    else if (y >= 414) n = c == 0 ? LP_DEF : c == 3 ? LP_DEF + 1 : -1;
    chaotic_pmg_took = 1;
    if (n >= 0) { chaotic_send_raw(1, LP_W + n, 0); chaotic_send_raw(0, LP_W + n, 0); }
}
/* CUSTOM's own tile: the look in use, three rows high */
#define FL_LOOK 0x96
#define LOOK_H3 198
static u8 lk_live[6] LVAR = {0};
LCODE static int lk_take(const u8 *nf)                /* the settings every frame carries, as a slot; 1: changed */
{
    if (F(nf, 0) == 4 || F(nf, 0x7B) != 0xC5) return 0;
    int x = F(nf, 0x89) >> 2 & 3, d = x ? 15 + x : F(nf, 6) & 15, g = (F(nf, 0x89) & 3) | (F(nf, 0x86) >> 5 & 1) << 2 | (F(nf, 0x88) >> 3 & 1) << 3, ch = 0;
    u8 v[6] = { F(nf, 0x87) & 31, (u8)(d | (F(nf, 0x85) & 3) << 5), F(nf, 0x86) & 31, (u8)(F(nf, 0x89) >> 4 | g << 4), 0, (u8)((F(nf, 0x85) >> 2 & 3) | (F(nf, 0x87) >> 5 & 3) << 2) };
    for (int i = 0; i < 6; i++) { ch |= lk_live[i] != v[i]; lk_live[i] = v[i]; }
    return ch;
}
LCODE static void lk_row(u16 *fb, const struct fl_e *e, const u8 *v, int st)
{
    int y = EY(e) + 3, x = e->x + 2; face_t f = face(st & 2); u16 o[12]; int n = value(v, o);
    fill_rect(fb, f.bg, y, x, 196, LOOK_H3 - 6);
    mini(fb, x + 4, y + 4, slot(lk_live));
    word(fb, "LOOK", FL_SIZE, f.name, f.bg, x + 10, y + 130, 1);
    draw_text(fb, o, n, FL_SIZE, FL_SIZE, f.val, f.bg, x + 10, y + 155, 1, 0, 1);
    if (st & 2 && !f.full) fill_rect(fb, chaotic_amber, y, x, 4, LOOK_H3 - 6);
}
