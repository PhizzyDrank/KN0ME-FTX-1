/* The radio about itself, on SETUP's VERSION page: the two rows
 * MAIN leaves empty.
 *   FLASH         16 MB+, BANK 1     how much of the flash chip can be seen, and the bank this firmware runs from
 *   BLANK SPACE   3.18 + 3.18 MB     blank (0xFF) behind the image in bank 1 and in bank 2
 *                 and, small under it, where what is not blank stands, in KB from the bank's start (the image ends at 2880): two pieces
 *                 of each bank and how many more; pieces less than 64 KB apart (one block of the chip) count as one
 * It only reads: Yaesu keeps the display board's flash readable at 0x18000000 while the radio runs (its font is there, 0x18004000).
 * No command goes to the chip and no register of its controller is touched, so not its maker's number either.
 * Banks at 0x400000 and 0xA00000, 6 MB each (image 0x15B88, 0x15AA8); the image is 0x2D0000 long.
 * 6.4 MB are read a little in every turn of the main loop while the page is open, 16 KB or until the 10 ms clock moves, whichever
 * comes first; meanwhile the second row counts up.  Once read, it is kept until power-off. */
#include "stock.h"

#define T5       __attribute__((section(".text5"), noinline))
#define R5       __attribute__((section(".rodata5")))
#define FLASH    ((const volatile u32 *)0x18000000u)
#define AT(o)    (FLASH + (o) / 4)
#define IMAGE    0x2D0000u
#define BANK     0x600000u
#define TAIL     (BANK - IMAGE)
#define KB       256                                   /* words */
#define BANK_NOW (*(volatile const u32 *)0x608BF7C8u)  /* Yaesu's: 1 or 2, set at power-up from the bootloader's note */
#define SETUP_FB (*(volatile const u32 *)0x607C4BB0u)
#define FRAME_AT ((volatile const u8 *)0x60935BB4u)

#define D5 __attribute__((section(".data5")))
u8 chaotic_info_on D5 = 0;         /* the page is up */
static u8 shown D5 = 0;          /* the percentage on it */
static u32 done D5 = 0, kb[2] D5 = { 0, 0 };         /* KB read; of them blank, in each bank */
static u16 used[2][2][2] D5 = { { { 0 } } }, pieces[2] D5 = { 0, 0 }, last[2] D5 = { 0, 0 };     /* not blank: first and last KB of the first two pieces; how many; the last KB */

T5 static int empty(const volatile u8 *frame, int k)      /* a row MAIN leaves empty: ours */
{
    for (int i = 0; i < 30; i++) { u8 c = frame[0x1BD + 30 * k + i]; if (!c) return 1; if (c != ' ') return 0; }
    return 1;
}

/* does the chip start again after 8 MB?  1 yes, 0 no; two places that are both blank say nothing */
T5 static int wraps(void)
{
    static const u32 at[4] R5 = { 0, 0x4000, 0x400000, 0x200000 };
    for (int k = 0; k < 4; k++)
        for (int i = 0; i < 64; i++) if (AT(at[k])[i] != AT(at[k] + 0x800000)[i]) return 0;
    return 1;
}

T5 static int put(u16 *g, int n, const char *s) { while (*s) g[n++] = (u8)*s++; return n; }
T5 static int num(u16 *g, int n, u32 v, int digits)
{
    u32 d = digits == 4 ? 1000 : digits == 3 ? 100 : digits == 2 ? 10 : 1;
    for (; d; d /= 10) g[n++] = (u16)('0' + v / d % 10);
    return n;
}
T5 static int mb(u16 *g, int n, u32 k)                 /* 3264 KB -> 3.18, never rounded up */
{
    u32 v = k * 25 >> 8;
    n = num(g, n, v / 100, 1); g[n++] = '.';
    return num(g, n, v % 100, 2);
}

T5 static void line(u16 *fb, int k, const char *name, const u16 *g, int n, int up)
{
    enum { TOP = 28, DY = 56, X = 284 };
    int y = TOP + k * DY, ty = y + DY / 2 - 10 - up;
    u16 s[12];
    fill_rect(fb, 0x0862, y, X, SCREEN_W - X, DY);                               /* rd_setup.c's WELL */
    draw_text(fb, s, put(s, 0, name), 25, 25, 0xFFFF, 0, 302, ty, 1, 0, 1);
    draw_text(fb, g, n, 25, 25, 0xB5B7, 0, SCREEN_W - 16, ty, 4, 0, 1);          /* ... GREY */
    if (k < 6) fill_rect(fb, 0x2145, y + DY - 1, X + 16, SCREEN_W - X - 32, 1);  /* ... RULE */
}

T5 static int percent(void) { return (int)(done * 100 / (2 * TAIL / 1024)); }

T5 static void row(u16 *fb, int k)
{
    static const char FL[] R5 = "FLASH", BS[] R5 = "BLANK SPACE", S16[] R5 = "16 MB+, BANK ", S8[] R5 = "8 MB, BANK ",
                      PLUS[] R5 = " + ", MB[] R5 = " MB", CH[] R5 = "CHECKING ", NB[] R5 = "USED KB";
    u16 g[80]; int n;
    if (k == 5) {
        u32 b = BANK_NOW;
        n = put(g, 0, wraps() ? S8 : S16);
        g[n++] = b == 1 || b == 2 ? (u16)('0' + b) : '?';
        line(fb, 5, FL, g, n, 0);
        return;
    }
    if (done < 2 * TAIL / 1024) { n = num(g, put(g, 0, CH), (u32)percent(), 2); g[n++] = '%'; }
    else n = put(g, mb(g, put(g, mb(g, 0, kb[0]), PLUS), kb[1]), MB);
    int two = done == 2 * TAIL / 1024 && pieces[0] + pieces[1];
    line(fb, 6, BS, g, n, two ? 9 : 0);
    if (!two) return;
    n = put(g, 0, NB);
    for (int b = 0; b < 2; b++) {
        g[n++] = ' '; g[n++] = ' '; g[n++] = (u16)('1' + b); g[n++] = ':'; g[n++] = ' ';
        if (!pieces[b]) g[n++] = '-';
        for (int i = 0; i < 2 && i < pieces[b]; i++) {
            if (i) { g[n++] = ','; g[n++] = ' '; }
            n = num(g, n, IMAGE / 1024 + used[b][i][0], 4); g[n++] = '-'; n = num(g, n, IMAGE / 1024 + used[b][i][1], 4);
        }
        if (pieces[b] > 2) { u32 m = pieces[b] - 2u; g[n++] = ' '; g[n++] = '+'; n = num(g, n, m, m > 9 ? 2 : 1); }
    }
    draw_text(fb, g, n, 16, 16, 0xB5B7, 0, 302, 28 + 6 * 56 + 34, 1, 0, 1);
}

/* 0x3015C: the ground of one of VERSION's rows, which Yaesu draws when it changes; the last two are ours, drawn with it.
 * The mirror follows only after the page: the frame being drawn is on Yaesu's stack (rd_setup.c, on_back). */
T5 void chaotic_rd_m_ver(u16 *fb, u32 c, int y, int x, int w, int h)
{
    int k = (y - 47) / 56;                                                       /* rd_setup.c's VER_Y0, CAT_DY */
    if (k >= 5 && empty((const volatile u8 *)0x606E3CD4u, k)) { row(fb, k); shown = (u8)percent(); chaotic_info_on = 1; }
    else fill_rect(fb, 0x0862, y - 47 + 28, 284, SCREEN_W - 284, 56);
}

/* the main loop's top (hook_flip.S), only while chaotic_info_on */
T5 void chaotic_info_turn(void)
{
    if (FRAME_AT[0] != 0x40 || FRAME_AT[0x13B] != 1) { chaotic_info_on = 0; return; }
    u32 t = TICK;
    for (int i = 0; i < 16 && done < 2 * TAIL / 1024 && TICK == t; i++, done++) {
        int b = done >= TAIL / 1024;
        const volatile u32 *p = AT(0x400000 + IMAGE + b * IMAGE) + done * KB;    /* bank 2's tail is an image further on */
        u32 v = ~0u;
        for (int j = 0; j < KB; j += 8) v &= p[j] & p[j+1] & p[j+2] & p[j+3] & p[j+4] & p[j+5] & p[j+6] & p[j+7];
        if (v == ~0u) { kb[b]++; continue; }
        u32 at = done - b * (TAIL / 1024);
        if (!pieces[b] || at - last[b] > 64) { if (pieces[b] < 2) used[b][pieces[b]][0] = (u16)at; pieces[b]++; }
        if (pieces[b] <= 2) used[b][pieces[b] - 1][1] = (u16)at;
        last[b] = (u16)at;
    }
    if (percent() == shown) return;
    shown = (u8)percent();
    if (empty(FRAME_AT, 6)) row(fb_from_handle(SETUP_FB), 6);
}
