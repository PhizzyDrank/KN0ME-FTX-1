/* COLOR-13 to 16 of D-COLOR: NEON, DARK (VOLT's place), TOXIC, PLASMA.
 * One of Yaesu's scope colours is three pictures: two for the 3D scope (19 KB) and the waterfall's strip, 64 shades from
 * strong to weak.  Ours have a strip only, worked out from nine shades when the colour is picked, where Yaesu's first
 * COLOR-11 lies unused (SQ9PD's points at COLOR-1's); the 3D scope takes the pictures of the nearest of Yaesu's. */
#include "freq.h"

#define FAR    __attribute__((section(".more")))
#define ARM    __attribute__((section(".more"), target("arm")))        /* Yaesu's `b` and `bl` come straight here */
#define YAESUS 12
#define STRIP  ((u16 *)IMG(0x2827BC))
#define PICTURE ((const void *)IMG(0x28283C))                           /* { 1, 64, STRIP } */
#define STRIPS ((const void **)IMG(0x2753D4))                           /* his table: the strip of each colour */
#define TRACE  (*(volatile u16 *)0x607C3FE8u)

static const struct { u16 shade[9], trace; u8 like; } own[6] __attribute__((section(".more.data"))) = {      /* weak to strong */
    { { 0x0000, 0x39C0, 0x9C80, 0xFF40, 0xFF82, 0xFFA5, 0xFFC7, 0xFFD3, 0xFFFF }, 0xFF6C, 4 },
    { { 0x0000, 0x0861, 0x18E3, 0x2965, 0x39E7, 0x528A, 0x6B4D, 0x8C71, 0xB596 }, 0x7BCF, 3 },      /* DARK, graphite */
    { { 0x0000, 0x11E0, 0x3CC0, 0x77E0, 0x97E0, 0xB7E0, 0xD7E8, 0xEFF2, 0xFFFF }, 0xA7E9, 10 },
    { { 0x0000, 0x280D, 0x48BB, 0x32DF, 0x063F, 0x3799, 0x8FF3, 0xE7F2, 0xFFFF }, 0x7F1F, 9 },
    { { 0x0000, 0x4000, 0x8000, 0xB800, 0xE000, 0xF8A2, 0xFA28, 0xFB8E, 0xFDF7 }, 0xFB2C, 11 },      /* CRIMSON */
    { { 0x0002, 0x0111, 0x023B, 0x037D, 0x04DD, 0x05FB, 0x06FC, 0x7FDE, 0xEFFF }, 0x5F3D, 10 } };    /* OCEAN */
/* The tiles of his twelve in D-COLOR's dialog, bottom to top: within a step of 1/31 of his pictures, which took 121 KB */
static const u16 his[YAESUS][9] __attribute__((section(".tiles"))) = {
    { 0x0029, 0x001A, 0x059E, 0x07FF, 0x0FC3, 0xFFE0, 0xFEE0, 0xFC00, 0xF980 }, /* RAINBOW */
    { 0x381F, 0x381F, 0x381F, 0x381F, 0x381F, 0x381F, 0x381F, 0x381F, 0x381F }, /* BLUE */
    { 0x633F, 0x633F, 0x633F, 0x633F, 0x633F, 0x633F, 0x633F, 0x633F, 0x633F }, /* LAVENDER */
    { 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF }, /* WHITE */
    { 0xFB20, 0xFB20, 0xFB20, 0xFB20, 0xFB20, 0xFB20, 0xFB20, 0xFB20, 0xFB20 }, /* ORANGE */
    { 0x6B1F, 0x6ADD, 0x7A9A, 0x8256, 0x91F3, 0xA18F, 0xB12B, 0xC0A7, 0xD042 }, /* DUSK */
    { 0xD042, 0xC0A7, 0xB12B, 0xA18F, 0x91F3, 0x8257, 0x7A9A, 0x72DD, 0x631F }, /* DAWN */
    { 0x6AFF, 0x7A7E, 0x8A1D, 0x919C, 0xA15B, 0xA8FA, 0xB09A, 0xB859, 0xC019 }, /* ORCHID */
    { 0xC019, 0xB859, 0xB09A, 0xA8FA, 0xA13B, 0x919C, 0x821D, 0x7A7E, 0x6ADF }, /* VIOLET */
    { 0xC6BF, 0xB67F, 0xA61F, 0x95BF, 0x7D5F, 0x64FF, 0x4C7F, 0x2BFF, 0x0B7F }, /* GLACIER */
    { 0x07E3, 0x07E7, 0x07EC, 0x07F1, 0x07F6, 0x07FC, 0x079F, 0x049F, 0x019F }, /* AURORA */
    { 0xFDE0, 0xFD20, 0xFC80, 0xFBC0, 0xFB20, 0xFA60, 0xF9C0, 0xF900, 0xF860 }, /* FIRE */
};
static u8 extra;                         /* 0, or 1 CRIMSON, 2 OCEAN: frame data 0x89 bits 2-3; data 6 then carries the colour it borrows from */

__attribute__((section(".tiles.text"), noinline)) u32 scope_shade(int k, int i) { return LIGHT ? LT->sig(0, k + YAESUS, i) : scope_dark(k, i); }
FAR u32 scope_dark(int k, int i)                                       /* i = 0 (strong) to 63; k below 0: a tile of his, -12 to -1 */
{
    const u16 *a = (k < 0 ? his[YAESUS + k] : own[k].shade) + ((63 - i) >> 3);
    u32 n = (63 - i) & 7, out = 0;
    for (int s = 0; s < 3; s++) {
        static const u8 at[3] __attribute__((section(".more.data"))) = { 0, 5, 11 };
        u32 m = s == 1 ? 63 : 31;
        out |= (((a[0] >> at[s] & m) * (8 - n) + (a[1] >> at[s] & m) * n + 4) >> 3) << at[s];
    }
    return out;
}

/* Both waterfalls keep their lines as pixels, in rings of which Yaesu copies what shows to the glass on every turn: the flat scope's 213 lines (SQ9PD's
 * time marks lie right behind them, from 0x609D5290), the AF-FFT's 86.  A new colour reached the lines drawn after it only, the old ones scrolled
 * out.  So every pixel of a ring goes from its shade in the table before to the
 * shade of the same level now, once per change; what is in no table (a mark) stays.
 * ring_keep(table, k) before the change, ring_colour(table, k, first, last) after it: 256 shades by level, at each of k tables 0x202 bytes apart. */
#define HASH(c) (((c) ^ (c) >> 7) & 255)
static u16 was[2][256] __attribute__((section(".tiles.ram")));
static u32 to[256] __attribute__((section(".tiles.ram")));              /* old shade | new << 16; 0: free */

__attribute__((section(".tiles.text"), noinline)) void ring_keep(const u16 *table, int tables)
{
    for (int k = 0; k < tables; k++, table += 0x101) for (int i = 0; i < 256; i++) was[k][i] = table[i];
}
__attribute__((section(".tiles.text"), noinline)) void ring_colour(const u16 *table, int tables, u16 *p, const u16 *end)
{
    u32 n = 0, h, same = 1, black = 0x10000;                             /* the new shade of 0, whose entry could look free */
    for (int i = 0; i < 256; i++) to[i] = 0;
    for (int k = 0; k < tables; k++, table += 0x101) for (int i = 0; i < 256; i++) {    /* from the weakest: where two levels had one shade, the weaker is far more common */
        u32 a = was[k][i], b = table[i];
        same &= a == b;
        if (!a) { if (black > 0xFFFF) black = b; continue; }
        for (h = HASH(a); to[h] && (to[h] & 0xFFFF) != a; h = (h + 1) & 255) ;
        if (!to[h] && n < 160) { to[h] = a | b << 16; n++; }
    }
    if (same) return;
    u32 last = 0x10000, now = 0;
    for (; p < end; p++) {
        u32 a = *p;
        if (a != last) {
            last = now = a;
            if (!a) { if (black <= 0xFFFF) now = black; }
            else
            for (h = HASH(a); to[h]; h = (h + 1) & 255) if ((to[h] & 0xFFFF) == a) { now = to[h] >> 16; break; }
        }
        *p = (u16)now;
    }
}

/* the waterfalls lie on a layer where 0 is "nothing here": in a style the page would show through the weakest shade, brighter than a signal */
__attribute__((section(".tiles.text"), noinline)) void no_hole(u16 *t, int n) { if (STYLED) for (int i = 0; i < n; i++) if (!t[i]) t[i] = 0x0020; }

static void colour(void *scope, u32 c, u32 d);
/* for 0xC0C0C(scope, colour, colour), from 0x61390 */
ARM void scope_colour(void *scope, u32 c, u32 d)
{
    u16 *table = (u16 *)((u8 *)scope + 0x2E06), *ring = (u16 *)((u8 *)scope + 0x19C90);        /* by level; the second table is the lit passband's */
    ring_keep(table, 2); colour(scope, c, d); ring_colour(table, 2, ring, ring + 213 * 800);
}

FAR static void colour(void *scope, u32 c, u32 d)
{
    void (*stock)(void *, u32, u32) = (void (*)(void *, u32, u32))IMG(0xC0C0C);
    u32 like;
    if (LIGHT) {
        LT->d = c = extra ? 15 + extra : c;
        for (int i = 0; i < 64; i++) STRIP[i] = (u16)LT->sig(0, (int)c, i);
        like = 3; goto lend;
    }
    if (extra) c = 3 + extra;
    else if (c < YAESUS) { stock(scope, c, d); goto out; }
    else c -= YAESUS;
    for (int i = 0; i < 64; i++) STRIP[i] = (u16)scope_shade((int)c, i);
    like = own[c].like;
lend:;
    const void *his = STRIPS[like];
    STRIPS[like] = PICTURE; stock(scope, like, like); STRIPS[like] = his;       /* the scope keeps the address it was given */
out:
    no_hole((u16 *)((u8 *)scope + 0x2E06), 2 * 0x101);
}

/* for 0xC7F38(colour), from 0x4460C: the colour of the flat scope's trace */
ARM void scope_trace(u32 c)
{
    if (LIGHT) TRACE = (u16)LT->trace(0, (int)(extra ? 15 + extra : c));
    else if (extra) TRACE = own[3 + extra].trace;
    else if (c < YAESUS) ((void (*)(u32))IMG(0xC7F38))(c);
    else TRACE = own[c - YAESUS].trace;
}

/* every frame with our block (from the digit painter's hook): CRIMSON and OCEAN share data 6 with the colour whose 3D pictures they borrow,
 * so Yaesu does not set the scope again when only data 0x89 changes: run his steps (0x41238-0x41258) once more then */
ARM void scope_take(const u8 *now)
{
    u32 e = now[0x8A] >> 2 & 3;
    if (e > 2) e = 0;
    static u8 lset_was;
    if (e == extra && lset_was == STYLED) return;
    extra = (u8)e; lset_was = (u8)STYLED;
    u8 a = 0, b = 0;
    ((void (*)(u32, u8 *, u8 *))IMG(0x410B8))(now[7], &a, &b);
    ((void (*)(u32, u32))IMG(0x61384))(a, b);
    ((void (*)(u32))IMG(0x4460C))(a);
}
