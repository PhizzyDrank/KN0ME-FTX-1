/* KN0ME-FTX-1: BCLO and LEVEL in the ATT / IPO / DNF / AGC row
 * where the stock painter (image 0x3E794) would draw ATT and DNF in grey.
 * MAIN's half is tools/dev/make_main_boxes.py.
 *
 * MAIN's AGC byte, FRAME(0xEB + 0x4C*block): bit 3 the ATT box is BCLO, bits 4-7 the DNF box: 0 Yaesu's, 12 LEVEL OFF,
 * 13 LEVEL ON (the voice leveler, patches/kn0me/dv/level).  BCLO on (one switch for the radio) is bit 3 of data 0xA1,
 * beside SPOTS.  Both picks are Yaesu's own OFF / ON. */
#include "stock.h"
#include "fm_box_sprites.h"

#define sprite ((void (*)(u16 *fb, int y, int x, const ysprite_t *))IMG(0x62818))
void chaotic_value_sprite(u16 *fb, int y, int x, const ysprite_t *s);      /* custom.c: T-COLOR */
#define V_OFF ((const ysprite_t *)0x605C503C)
#define V_ON  ((const ysprite_t *)0x605C548C)
#define LEVEL_OFF 12

/* ---- the boxes */
static u8 bclo_drawn = 0xFF;             /* BCLO's switch as the boxes show it */
int chaotic_agc_key(u16 *fb, const u16 *cell, const u8 *state);              /* agc_key.c */
int chaotic_agc_same(const u16 *cells, const u8 *state);
static int bclo_on(void) { return METER_BLOCK() && FRAME(0xA1) & 8; }

/* The painter calls this for each box it repaints, after it has wiped it.
 * cells: the row's boxes, {x, y, w, h, widget} each; state: the frame + 0x4C * block.
 * 1 = drawn here. */
int chaotic_fm_box(u16 *fb, const u16 *cells, const u8 *state, int item)
{
    u32 b = state[0xEC];
    cells += item * 5;
    if (item == 3) return chaotic_agc_key(fb, cells, state);
    if (item == 0) {
        if (!(b & 8)) return 0;
        bclo_drawn = (u8)bclo_on();
        sprite(fb, cells[1] + 11, cells[0] + 27, &fm_bclo);
        chaotic_value_sprite(fb, cells[1] + 38, cells[0] + 23, bclo_drawn ? V_ON : V_OFF);
        return 1;
    }
    if (item != 2) return 0;
    u32 c = b >> 4;
    if (c < LEVEL_OFF) return 0;
    static const ysprite_t *const word[5] = { &fm_l, &fm_e, &fm_v, &fm_e, &fm_l };
    for (int i = 0, x = cells[0] + 23; i < 5; x += word[i++]->w + 2) sprite(fb, cells[1] + 11, x, word[i]);
    chaotic_value_sprite(fb, cells[1] + 38, cells[0] + 23, c > LEVEL_OFF ? V_ON : V_OFF);
    return 1;
}
/* the word ERR on a digital call's key (panel.inc), as the labels beside it */
void chaotic_fm_err(u16 *fb, int y, int x) { sprite(fb, y, x, &fm_e); sprite(fb, y, x + fm_e.w + 2, &fm_r); sprite(fb, y, x + fm_e.w + fm_r.w + 4, &fm_r); }
/* the box hook at 0x3E9B8: 1 = this box is as it was (Yaesu's test, the AGC byte and the one before it, plus BCLO's switch; AGC's: and the gain) */
int chaotic_fm_box_same(const u8 *now, const u8 *last, int item, const u16 *cells)
{
    if (item == 3 && !chaotic_agc_same(cells, now)) return 0;
    if (now[235] != last[235] || now[236] != last[236]) return 0;
    return !(now[236] & 8) || bclo_on() == bclo_drawn;
}
