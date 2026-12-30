/* A-COLOR: the colours of the two audio windows, AF-FFT with its waterfall and the OSCILLOSCOPE (MULTI), and the spectrum in the
 * filter's picture.  0 = Yaesu's own, 1-16 = its own colours (af_pal, below), 17 = WHITE; a
 * setting of its own, sent by MAIN in frame data 0x86, with two bits of VISUALIZER's in 6 and 7.  Yaesu's painters read their shades from the image, which runs
 * from RAM: they are written once per change, nothing is added while drawing but two loads per row (hook.S).
 * Its own sixteen:
 * five shades each, weak to strong, from near black through the colour to near white, and the filter's flat fill, which the
 * OSCILLOSCOPE takes too. */
#include "freq.h"

#define FAR     __attribute__((section(".af"), noinline))
#define FILTER  ((u16 *)IMG(0xD90C0))           /* the filter's spectrum by row, from the top: 44 shades */
#define FALL    ((u16 *)IMG(0xD2808))           /* the AF waterfall, strong to weak: 32 shades */
#define RING    ((u16 *)0x609253B4u)             /* the AF-FFT's waterfall: 86 lines of 391 pixels (scope.c, ring_colour) */
#define TABLE   ((u16 *)0x60924E8Cu)            /* ... by level, worked out by his 0xCD7DC */
#define WHITE   17

u16 af_bars[40] __attribute__((section(".af.data")));   /* the AF-FFT's bars by row, from the top */
u16 af_osc __attribute__((section(".af.data"))) = 0x065F;
static u16 his[44 + 32] __attribute__((section(".af.data")));
static u8 shown __attribute__((section(".af.data"))) = 255;             /* 255: nothing yet */

const af_colour af_pal[WHITE] __attribute__((section(".more.data"))) = {
    { { 0x0022, 0x014D, 0x04BC, 0x5EFF, 0xE7DF }, 0x047B, "ICE" },
    { { 0x0023, 0x08F1, 0x2ADF, 0x855F, 0xEF9F }, 0x2ADE, "COBALT" },
    { { 0x0803, 0x304F, 0x81FC, 0xCCBF, 0xF75F }, 0x79FB, "VIOLET" },
    { { 0x1002, 0x600C, 0xD959, 0xFC7E, 0xFF5F }, 0xC957, "MAGENTA" },
    { { 0x1001, 0x6846, 0xE1EF, 0xFCB6, 0xFF5E }, 0xD9EF, "ROSE" },
    { { 0x1000, 0x7800, 0xE8E3, 0xFC0D, 0xFF5C }, 0xD8E3, "RED" },
    { { 0x1000, 0x9040, 0xFB60, 0xFEE7, 0xFFFB }, 0xF320, "FIRE" },
    { { 0x1040, 0x79E0, 0xFD00, 0xFEAD, 0xFFBB }, 0xFCC0, "AMBER" },
    { { 0x0860, 0x6AC0, 0xF642, 0xFF8F, 0xFFFC }, 0xEE02, "GOLD" },
    { { 0x0060, 0x2B20, 0x8720, 0xCFED, 0xF7FC }, 0x7EE0, "LIME" },
    { { 0x0060, 0x02C5, 0x064C, 0x6FF5, 0xE7FE }, 0x05EB, "EMERALD" },
    { { 0x0061, 0x028B, 0x05F7, 0x67DE, 0xE7FF }, 0x05B6, "TEAL" },
    { { 0x0000, 0x10A2, 0x2945, 0x4A49, 0x738E }, 0x4A49, "DARK" },
    { { 0x0000, 0x504D, 0xC98A, 0xFCA2, 0xFFD5 }, 0xE2C6, "INFERNO" },
    { { 0x2807, 0x2A31, 0x1CB1, 0x6E8A, 0xFF25 }, 0x1CB1, "VIRIDIS" },
    { { 0x0007, 0x02DF, 0x0731, 0xFF20, 0xF940 }, 0x03DF, "RAINBOW" },
    { { 0x0000, 0x4208, 0x8C71, 0xD69A, 0xFFFF }, 0xFFFF, "WHITE" }
};

__attribute__((section(".tiles.text"), noinline)) u32 af_shade(int c, int i) { return LIGHT ? LT->sig(1, c, i) : af_dark(c, i); }
FAR u32 af_dark(int c, int i)                  /* c = the setting; i = 0 (strong) to 63 */
{
    if (!c) return his[44 + i / 2];
    const u16 *a = &af_pal[c - 1].shade[(63 - i) >> 4];
    u32 n = (63 - i) & 15, out = 0;
    for (int s = 0; s < 16; s += 5 + (s == 5)) {                        /* blue, green, red */
        u32 m = s == 5 ? 63 : 31;
        out |= (((a[0] >> s & m) * (16 - n) + (a[1] >> s & m) * n + 8) >> 4) << s;
    }
    return out;
}

/* in place of his call (0xC08EC) too: levels under the floor get the weakest shade, not his navy */
__attribute__((section(".af"), noinline, target("arm"))) void af_table(u16 *t)          /* his `bl` comes straight here */
{
    ((void (*)(u16 *))IMG(0xCD7DC))(t);
    if (!LIGHT && (shown == 0 || shown == 255)) { no_hole(t, 0x100); return; }
    for (int i = 0; i <= 0x81; i++) t[i] = (u16)af_shade(shown, 63);
    for (int i = 0xFB; i < 0x100; i++) t[i] = FALL[0];
    no_hole(t, 0x100);
}

__attribute__((section(".tiles.text"), noinline)) static void lit(int c)          /* a light set's own */
{
    for (int i = 0; i < 44; i++) FILTER[i] = (u16)LT->sig(1, c, 6 + i * 48 / 44);
    for (int i = 0; i < 32; i++) FALL[i] = (u16)LT->sig(1, c, 2 * i);
    for (int i = 0; i < 40; i++) af_bars[i] = (u16)LT->sig(1, c, i * 34 / 40);
    af_osc = (u16)LT->trace(1, c);
}

/* c = data 0x86 of a frame with our block: from the digit painter's hook, before anything of this frame is drawn */
FAR void af_take(u32 c)
{
    c &= 0x1F;                                                          /* bits 6, 7: VISUALIZER's, display/src/visual.inc */
    if (c > WHITE) c = 0;
    static u8 lset_was __attribute__((section(".af.data")));
    if (c == shown && lset_was == STYLED) return;
    lset_was = (u8)STYLED;
    if (shown == 255) {
        for (int i = 0; i < 44; i++) his[i] = FILTER[i];
        for (int i = 0; i < 32; i++) his[44 + i] = FALL[i];
    }
    shown = (u8)c;
    u32 f = c ? af_pal[c - 1].fill : 0x065F;                            /* the filter's: one flat colour under its white outline */
    for (int i = 0; i < 44; i++) FILTER[i] = c ? (u16)f : his[i];
    for (int i = 0; i < 32; i++) FALL[i] = c ? (u16)af_shade((int)c, 2 * i) : his[44 + i];
    for (int i = 0; i < 40; i++) af_bars[i] = c == WHITE ? 0xFFFF : c ? (u16)af_shade((int)c, i < 29 ? 2 + i * 38 / 29 : 40) : 0x529B;
    af_osc = (u16)f;
    if (LIGHT) lit((int)c);
    ring_keep(TABLE, 1); af_table(TABLE); ring_colour(TABLE, 1, RING, RING + 86 * 391);
}
