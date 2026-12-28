/* FUNC grid: the PAGE cell shows dots for the pages, and an unavailable
 * cell shows its name only, in grey. Both replace one stock draw_text call (bl, by the build). */
#include "stock.h"

int chaotic_amber_text(u16 *fb, const u16 *g, int n, int size, int line, u32 fg, u32 bg, int x, int y, int a, int b, int align);     /* custom.c: T-COLOR */

#define GREY 0x8410        /* the painter's colour for a cell that is unavailable (cell byte bit 7) */

/* 0x38928: "PAGE n/3" in the white PAGE cell.  With the CUSTOM page in front the numbers no longer say anything:
 * four dots, the open page's lit.  n = 0 is ours, 1-3 Yaesu's. */
int chaotic_rd_func_page(u16 *fb, const u16 *g, int n, int size, int line, u32 fg, u32 bg,
                         int x, int y, int a, int b, int align)
{
    static const u8 w[9] = {3, 7, 7, 9, 9, 9, 7, 7, 3};
    int cur = (n >= 6) ? g[5] - '0' : 1;
    for (int i = 0; i < 4; i++)                      /* 9 px, 20 apart, about the cell's middle */
        for (int k = 0; k < 9; k++) fill_rect(fb, i == cur ? fg : 0x52AA, y + 4 + k, x - 30 + i * 20 - w[k] / 2, w[k], 1);
    return 0;
}

/* 0x3968C: a cell's value. Not drawn when the cell is unavailable. */
int chaotic_rd_func_value(u16 *fb, const u16 *g, int n, int size, int line, u32 fg, u32 bg,
                          int x, int y, int a, int b, int align)
{
    if (fg == GREY) return 0;
    return chaotic_amber_text(fb, g, n, size, line, fg, bg, x, y, a, b, align);
}
