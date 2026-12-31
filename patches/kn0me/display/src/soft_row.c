/* The soft keys, painted out of sight.  They are on GR0, the one layer without a second buffer: Yaesu's painter (0x3E040) puts the bare
 * row there, then key after key, then the words, on the glass, some 15 ms and more each time a menu opens or closes, a page turns or a value
 * steps.  Now it paints a copy in spare RAM and the finished keys go
 * over in one piece, only the columns of those that changed.  Hooks: its one fb_from_handle (0x3E050) and its one exit (0x3E608), hook_lamps.S.
 * */
#include "light.h"
#define ROW_Y 420
#define ROW_H 60
#define KEYS  6
#define KEY_W 133
#define COPY  ((u16 *)0x603C0000u)          /* 96,000 bytes above Yaesu's last use (0x603B0C40) of the picture RAM; nobody touches 0x603B1000-0x60400000 */
static short lo, hi;                        /* columns being painted there; hi 0: none */

static void move(u16 *to, const u16 *from) { for (int y = 0; y < ROW_H; y++) stock_copy(to + y * SCREEN_W + lo, from + y * SCREEN_W + lo, (u32)(hi - lo) * 2); }

u16 *chaotic_row_open(const u8 *now, const u8 *old, int all)       /* two of MAIN's frames: 0x24 the key in focus, 0x25 + 14k key k's state, function, value */
{
    u16 *fb = fb_from_handle(GR0_HANDLE);
    lo = all ? 0 : SCREEN_W; hi = all ? SCREEN_W : 0;
    if (!all) for (int k = 0; k < KEYS; k++) {
        int new_focus = now[0x24] != old[0x24] && (now[0x24] == k + 1 || old[0x24] == k + 1), n = 0;
        while (n < 14 && now[0x25 + 14 * k + n] == old[0x25 + 14 * k + n]) n++;
        if (n == 14 && !new_focus) continue;
        int a = k * KEY_W - 8, b = a + KEY_W + 16;                  /* its edges, whole blocks of 16 for the copy */
        a = a < 0 ? 0 : a & ~15; b = (b + 15) & ~15; if (b > SCREEN_W) b = SCREEN_W;
        if (a < lo) lo = (short)a;
        if (b > hi) hi = (short)b;
    }
    if (!hi) return fb;
    move(COPY, fb + ROW_Y * SCREEN_W);
    return COPY - ROW_Y * SCREEN_W;
}
void chaotic_row_close(void)
{
    if (hi) lt_soft_rules(COPY - ROW_Y * SCREEN_W, lo, hi);
    if (hi) move(fb_from_handle(GR0_HANDLE) + ROW_Y * SCREEN_W, COPY);
    hi = 0;
}
