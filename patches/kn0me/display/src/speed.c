/* FAST3 and FAST4 in the scope's SPEED.
 * The display draws a turn every 33 ms and made one waterfall line a turn at the most; FAST1 and FAST2 are fast because each line stands on two rows.
 * Here a turn makes three or four lines, each on one row, so nothing is stretched: every spectrum that came since the last turn (Yaesu kept the
 * newest and threw the others away), and between two of them, where there are fewer than rows, what lies between.
 * The numbers: 0-4 FINE1 ... FAST2, 5 STOP, 6 FAST3, 7 FAST4, in MAIN's byte, its frames, CAT and the touch codes (tools/dev/make_main_speed.py). */
#include "stock.h"
#include "speed_sprites.h"

#define WCODE  __attribute__((section(".light.text"), noinline))
#define WDATA  __attribute__((section(".light.data")))
#define WCONST __attribute__((section(".light.rodata"), used))
#define S      ((u8 *)0x609682C0)                              /* his scope object */
#define N      200                                             /* 800 levels of a spectrum, in words */
#define NEWEST ((const volatile u32 *)(S + 0x87F8))            /* ... the one that came last, upside down */
#define SLOT   ((u32 *)(S + 0x15DB8) + N * (*(u32 *)(S + 0x19C8C) % 20))      /* ... and the turn's, as the trace has it */
#define QUEUE  ((volatile u32 (*)[N])0x603B2000u)              /* the last eight that came: in the spare RAM, read only after it was written */
#define DOUBLE (*(volatile u8 *)0x6069C4E0)                    /* SQ9PD: each line on two rows */
#define his_block ((void (*)(const u8 *))0x60461394)
#define his_speed ((void (*)(u32))0x60444610)
#define his_line  ((void (*)(u8 *, int, int))0x604C1044)       /* the turn's levels -> a line of the waterfall */
#define his_place ((int (*)(u32 *))0x6069C5B0)                 /* SQ9PD: the span's number, -1 not known ; the frequency on the left */

static volatile u32 came WDATA;                                /* spectra since power-up, counted while FAST3 or FAST4 is on */
static u32 taken WDATA, at WDATA, hz WDATA, before[N] WDATA, now[N] WDATA;
static int span WDATA;
static volatile u8 lines WDATA;                                /* a turn's: 3, 4; 0 Yaesu's way */

/* the speed changed (0x3C9B4) */
WCODE void chaotic_wf_speed(u32 v)
{
    lines = 0;
    his_speed(v > 5 ? 4 : v);                                  /* FAST2's divider: a line with every turn */
    if (v > 5) { DOUBLE = 0; at = TICK - 100; lines = (u8)(v - 3); }
}

/* a spectrum has come (the DMA's interrupt, 0x4500C) */
WCODE void chaotic_wf_block(const u8 *b)
{
    his_block(b);
    if (!lines) return;
    volatile u32 *q = QUEUE[came & 7];
    for (int i = 0; i < N; i++) q[i] = ~NEWEST[i];
    came++;
}

/* a turn's line (0x614BC, all four painters of the flat scope) */
WCODE void chaotic_wf_line(int div)
{
    int n = lines;
    if (!n || S[0x87DC] || S[0x87DD] || S[0x87DE] || *(volatile u8 *)0x607C07CD) { his_line(S, div, 0); return; }      /* his own conditions: it stands still */
    u32 *to = SLOT, f = 0, c = came, k = c - taken;
    int sp = his_place(&f), same = TICK - at < 10 && sp == span && f == hz;        /* tuned, or away for a while: nothing between the two */
    taken = c; at = TICK; span = sp; hz = f;
    if (k > (u32)n) k = (u32)n;
    if (!same && k > 1) k = 1;
    for (int i = 0; i < N; i++) now[i] = to[i];
    const volatile u32 *p[5];
    p[0] = before;
    for (u32 i = 1; i <= k; i++) p[i] = QUEUE[(c - k + i - 1) & 7];
    if (!k) k = 1;
    p[k] = now;                                                /* the last is what the trace shows */
    for (u32 seg = 1, row = 0; seg <= k; seg++) {              /* each that came has a row of its own; the rows left over stand before it, mixed */
        u32 end = seg * (u32)n / k, rows = end - row;
        const volatile u32 *a = p[seg - 1], *b = p[seg];
        for (u32 i = 1; i <= rows; i++) {
            u32 w = i * 256 / rows;
            if (i == rows || !same) for (int j = 0; j < N; j++) to[j] = b[j];
            else for (int j = 0; j < N; j++) {
                u32 u = a[j], v = b[j];                        /* four levels at once */
                u32 lo = (u & 0xFF00FF) * (256 - w) + (v & 0xFF00FF) * w, hi = (u >> 8 & 0xFF00FF) * (256 - w) + (v >> 8 & 0xFF00FF) * w;
                to[j] = (lo >> 8 & 0xFF00FF) | (hi & 0xFF00FF00);
            }
            his_line(S, div, 0);
        }
        row = end;
    }
    for (int i = 0; i < N; i++) before[i] = now[i];
}

/* the words above the scope, by number (0x25800) */
WCONST const void *const chaotic_speed_cap[8] = {
    (void *)0x6069C8B8, (void *)0x6069CD88, (void *)0x6069D2D8, (void *)0x6059909C, (void *)0x60599604, (void *)0x6059AC3C, &speed_fast3, &speed_fast4 };
/* SPEED's pick: its keys' names (0x3A17C) and places (0x3A178, 0xC6D30), by number; then the window and Yaesu's last, as his table 0xDDB28 has them */
WCONST const char *const chaotic_speed_name[8] = { "FINE1", "FINE2", "FINE3", "FAST1", "FAST2", "STOP ", "FAST3", "FAST4" };
WCONST const u16 chaotic_speed_keys[10][5] = {
    { 165, 259, 110, 50, 0x1040 }, { 285, 259, 110, 50, 0x1041 }, { 405, 259, 110, 50, 0x1042 }, { 525, 259, 110, 50, 0x1043 },
    { 165, 329, 110, 50, 0x1044 }, { 525, 329, 110, 50, 0x1050 }, { 285, 329, 110, 50, 0x1046 }, { 405, 329, 110, 50, 0x1047 },
    { 158, 215, 484, 171, 0xFF }, { 0, 10, 18, 16, 0 } };
