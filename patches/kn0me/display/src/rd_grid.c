/* The home screen on the two-column grid: left 4-310, right 314-796.
 *  - ATT row: Yaesu's four cells, 109 px from 1 to 437, its dark joined look
 *    (Yaesu's background columns, frame picture and dividers give way: calls 0x3E830, 0x3E854, 0x3E888);
 *  - filter picture: 314-796 (image 0xD91B8);
 *  - frequency (single): from 314, big digits 1 px closer and the big dot 2 px narrower, so the last digit still ends by 796 (its slant's edge on 796 itself: the area runs to the screen's edge, tools/redesign.py 0xD96E8).
 * Cells and areas are image data (tools/redesign.py, BYTES); the digit places and the ATT labels' offsets are RAM .data,
 * unpacked at boot, so they are set here, from chaotic_topbar, before the home screen is first drawn and
 * whenever something put them back. */
#include "light.h"

typedef void (*sprite_t)(u16 *fb, int y, int x, const void *desc);
#define sprite ((sprite_t)IMG(0x62818))
typedef void (*clear_t)(u16 *fb, int y, int x, int w, int h);
#define clear ((clear_t)IMG(0x62504))

#define RGB(r, g, b) ((u16)(((r) >> 3) << 11 | ((g) >> 2) << 5 | (b) >> 3))

static const short FREQ[22] = {314, 69, 373, 69, 432, 69, 509, 69, 568, 69, 627, 69,     /* pitch 59 (Yaesu's 60), the big dot */
                               698, 105, 730, 105, 762, 105, 491, 69, 687, 105};   /* 18. The last small 0
                                                                                    * inks one column past its cell: 763 left
                                                                                    * 796 uncleared */

void chaotic_rd_grid_ram(void)
{
    volatile short *f = (volatile short *)0x607C1508;
    if (f[0] != 314) for (int i = 0; i < 22; i++) f[i] = FREQ[i];
    volatile short *tag = (volatile short *)0x607C2954;          /* MAIN/SUB tag places per layout slot: from x 4 */
    for (int i = 0; i < 9; i++) if (tag[2 * i] == 0 && tag[2 * i + 1] < 40) tag[2 * i] = 4;
    volatile short *art = (volatile short *)0x607C4F50;          /* meter places: single (y 58) from x 4, the grid's edge */
    for (int i = 0; i < 2; i++) if (art[2 * i] == 2 && art[2 * i + 1] == 58) art[2 * i] = 4;
    /* MAIN/SUB stay at y 33, level with VFO and the memory tags beside them */
    volatile short *rx = (volatile short *)0x607C29D4;           /* dual: the SUB half's RX/TX tag under its MAIN/SUB tag */
    if (rx[0] == 0 && rx[1] == 61) rx[0] = 4;
    volatile short *name = (volatile short *)0x607C3AAC;         /* ... and the channel name's line beside it: its clear cut the tag's right edge off */
    if (name[0] == 48 && name[1] == 61) name[0] = 50;
    /* the mode box stays where Yaesu puts it (x 720): CLAR's offset runs to 716 */
}

/* 0x3E830: one column of the row's background (x = the first cell's x + 3 ... 436). Yaesu's look, once for the row
 *: its own background column (image 0xDCFD4, 69 px, dithered by 050) across the
 * four cells, a dark line where two cells meet */
#define ATT_COLUMN ((const u16 *)IMG(0xDCFD4))
#define ATT_LINE   0x0821
extern const u16 chaotic_rd_att_cells[3][4][5];
int chaotic_dv_joined(void);                                /* panel.inc */
/* Yaesu's rounded corners (as its frame picture has them): each corner's pixels darkened, 3 px radius.  x = the row's outermost column, d the way in;
 * round 0: square again, where a digital call's keys join the row (panel.inc) */
void chaotic_rd_att_edge(u16 *fb, int y, int x, int d, int round)
{
    static const u8 A[3][3] = {{0, 3, 13}, {3, 16, 16}, {13, 16, 16}};   /* sixteenths kept, from the corner in */
    for (int r = 0; r < 3; r++) for (int i = 0; i < 3; i++) for (int b = 0; b < 2; b++) {
        int k = round ? A[r][i] : 16, yy = b ? 68 - r : r; u32 c = ATT_COLUMN[yy];
        if (STYLED) { fb[(y + yy) * SCREEN_W + x + d * i] = (u16)LT->mixc(LT->page(y + yy), lt_key(yy, 68), k * 31 / 16); continue; }
        fb[(y + yy) * SCREEN_W + x + d * i] = (u16)((((c >> 11) * k >> 4) << 11) | ((((c >> 5) & 63) * k >> 4) << 5) | ((c & 31) * k >> 4));
    }
}
void chaotic_rd_att_bg(u16 *fb, int y, int x, const void *desc)
{
    const u16 (*cells)[5] = 0;
    for (int k = 0; k < 3; k++)
        if (chaotic_rd_att_cells[k][0][1] == y && chaotic_rd_att_cells[k][0][0] + 3 == x) cells = chaotic_rd_att_cells[k];
    if (!cells) return;
    int x0 = cells[0][0], x1 = cells[3][0] + cells[3][2];
    fill_rect(fb, 0, y, 0, 440, 69);
    if (OPEN) {
        lt_open(fb, y, 1, 436, 69);
        for (int i = 1; i < 4; i++) lt_rule(fb, y + 7, cells[i][0], 55);
        return;
    }
    for (int i = 0; i < 69; i++) fill_rect(fb, STYLED ? lt_key(i, 68) | LIT_C : ATT_COLUMN[i], y + i, x0, x1 - x0, 1);
    for (int i = 1; i < 4; i++) fill_rect(fb, STYLED ? lt_s(ATT_LINE) | LIT_C : ATT_LINE, y, cells[i][0], 1, 69);
    chaotic_rd_att_edge(fb, y, x0, 1, 1); chaotic_rd_att_edge(fb, y, x1 - 1, -1, !(y == 146 && chaotic_dv_joined()));
}

void chaotic_rd_att_wipe(u16 *fb, int y, int x, const u16 *px, int w, int h)      /* 0x3EA24: a column of a cell, before its new words */
{
    if (OPEN) lt_open(fb, y, x, w, h);
    else ((void (*)(u16 *, int, int, const u16 *, int, int))IMG(0x6247C))(fb, y, x, px, w, h);
}
void chaotic_rd_att_none(void) {}

/* the cells as tools/redesign.py writes them at 0xDD05E (kept here to find the row by its y) */
const u16 chaotic_rd_att_cells[3][4][5] = {
    {{1, 146, 109, 79, 0x101A}, {110, 146, 109, 79, 0x101B}, {219, 146, 109, 79, 0x101C}, {328, 146, 109, 79, 0x101D}},
    {{1, 150, 109, 79, 0x101A}, {110, 150, 109, 79, 0x101B}, {219, 150, 109, 79, 0x101C}, {328, 150, 109, 79, 0x101D}},
    {{1, 346, 109, 79, 0x105A}, {110, 346, 109, 79, 0x105B}, {219, 346, 109, 79, 0x105C}, {328, 346, 109, 79, 0x105D}},
};

/* The mode box (painter 0x3FF..0x403E0; places RAM 0x607C3B4C): where Yaesu puts it at x 720 (76 px), a raised
 * tag, in every layout (in stacked Yaesu's 90-px art at 706, its box from 720). It was 712-796 in single and stacked
 * once, but CLAR's offset ("0Hz", "+1.230kHz") runs to x 716 there and was drawn into it. Text centred. */
#define MODE_X1 706              /* 90-px art (stacked), its box from 720 too */
#define TAG_X   720
#define TAG_W   76
#define TAG_H   22
/* the header keys' face: as dark as the other keys */
void chaotic_rd_face(u16 *fb, int y, int x, int w, int h)
{
    for (int i = 0; i < h; i++) {
        int k = i * 256 / (h - 1), in = (i == 0 || i == h - 1) ? 2 : (i == 1 || i == h - 2) ? 1 : 0;
        u16 c = RGB(56 - (38 * k >> 8), 58 - (39 * k >> 8), 65 - (43 * k >> 8));
        if (i == 1) c = RGB(92, 96, 106);
        if (STYLED) { fill_rect(fb, (i == 1 ? HD_LIT(y + 1) : lt_key(i, h)) | LIT_C, y + i, x + in, w - 2 * in, 1); continue; }
        fill_rect(fb, c, y + i, x + in, w - 2 * in, 1);
    }
}
/* a header box: a key, or open on the page */
void chaotic_rd_open(u16 *fb, int y, int x, int w, int h)
{
    if (!OPEN) { chaotic_rd_face(fb, y, x, w, h); return; }
    lt_open(fb, y, x, w, h);
    fill_rect(fb, HD_LIT(y + 1) | LIT_C, y + 1, x + 1, w - 2, 1);
}
void chaotic_rd_mode_box(u16 *fb, int y, int x, const void *desc)
{
    int x0 = x == MODE_X1 ? TAG_X : x, w = TAG_W;                     /* dual: where Yaesu has them */
    chaotic_rd_open(fb, y, x0, w, TAG_H);
}
/* the outlined black keys of Yaesu's lists and pop-ups (memory list, APRS, MESSAGE ...): the same face, any height (fast.c) */
void chaotic_key_face(u16 *fb, int y, int x, int w, int h)
{
    for (int i = 0; i < h; i++) {
        int k = i * 256 / (h - 1), in = (i == 0 || i == h - 1) ? 2 : (i == 1 || i == h - 2) ? 1 : 0;
        if (STYLED) { fill_rect(fb, lt_key(i, h) | LIT_C, y + i, x + in, w - 2 * in, 1); continue; }
        fill_rect(fb, i ? RGB(56 - (38 * k >> 8), 58 - (39 * k >> 8), 65 - (43 * k >> 8)) : RGB(92, 96, 106), y + i, x + in, w - 2 * in, 1);
    }
}

void chaotic_rd_mode_clear(u16 *fb, int y, int x, int w, int h)
{
    if (x == MODE_X1 && w == 10) w = TAG_X - MODE_X1;
    clear(fb, y, x, w, h);
}

int chaotic_rd_mode_text(u16 *fb, const u16 *g, int n, int size, int line, int fg, int bg, int x, int y, int al, int a6, int a7)
{
    if (x == MODE_X1 + 0x2E || x == TAG_X + 0x26) x = TAG_X + TAG_W / 2;
    bg = !OPEN ? RGB(28, 32, 36) : STYLED ? (int)(lt_ground_at(y) | LIT_C) : 0;                                                     /* the tag's middle: the edges are mixed with it */
    return draw_text(fb, g, n, size, line, fg, bg, x, y, al, a6, a7);
}

/* The filter window (painter 0x26570), single layout: one window over the grid's right column, 314-796,
 * without Yaesu's outline; Yaesu's picture and live spectrum in it, as stock. */
void chaotic_rd_filt_fill(u16 *fb, u32 c, int y, int x, int w, int h)
{
    if (x == 440 && y == 146) { fill_rect(fb, c, y, 440, 796 - 440, h); return; }
    fill_rect(fb, c, y, x, w, h);
}

void chaotic_rd_filt_frame(u16 *fb, int y, int x, const void *desc)
{
    if (x == 440 && y == 146) return;          /* one window: the width is written into the picture (rd_filter.c) */
    sprite(fb, y, x, desc);
}

/* the filter panel's tabs (SHIFT, WIDTH, NOTCH, CONTOUR; 0x26970): the chosen one lighter, with a bar in T-COLOR, not an orange block */
#define TAB_LIT 0x2966
extern u16 chaotic_amber;
void chaotic_filt_tab(u16 *fb, u32 c, int y, int x, int w, int h)
{
    fill_rect(fb, c, y, x, w, h);
    if (c == TAB_LIT) fill_rect(fb, chaotic_amber, y + h - 6, x + 10, w - 20, 3);
}
