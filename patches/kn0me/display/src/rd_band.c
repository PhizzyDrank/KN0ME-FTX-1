/* BAND screen: a second line under each key, the band in metres.
 * Called from chaotic_cb_key, after the stock painter has drawn its 15 keys and we drew CB.
 * The stock labels are moved up by the build (0x3BC98: +0x10 -> +RD_LABEL_DY). */
#include "light.h"
#include "fm_box_sprites.h"

extern const u16 chaotic_band_keys[17][5];
const u16 *chaotic_lamp(void);                          /* T-COLOR's lit key, 32 shades (custom.c) */

static const char *const SUB[16] = {
    "160 m", "80 m", "60 m", "40 m", "30 m", "20 m", "17 m", "15 m",
    "12 m", "10 m", "6 m", "4 m", "118-137", "2 m", "70 cm", "11 m",
};

void chaotic_rd_band_sublabels(u16 *fb)
{
    const ysprite_t *s = (const ysprite_t *)IMG(0xDD6C8);         /* the lit key; its pixel at 8, 38, in runs */
    u32 at = 38 * s->w + 8, k = 0; u16 lit_px = 0;
    for (u32 j = 0; j < s->n; k += s->spans[2 * j + 1], j++)
        if (at - s->spans[2 * j] < s->spans[2 * j + 1]) lit_px = s->px[k + at - s->spans[2 * j]];
    for (int i = 0; i < 16; i++) {
        int x = chaotic_band_keys[i][0], y = chaotic_band_keys[i][1];
        u16 bg = fb[(y + 38) * SCREEN_W + x + 8];                 /* the key's own colour there */
        int lit = bg == (LIGHT ? lt_litkey(38, s->h) : lit_px);                                   /* the lit key's own pixel there: the current band */
        u16 g[8]; int n = 0;
        for (const char *s = SUB[i]; *s && n < 8; s++) g[n++] = (u8)*s;
        draw_text(fb, g, n, 17, 17, lit ? LIGHT ? 0xFFFF | LIT_C : chaotic_lamp()[28] : 0x9CF3, bg | (STYLED ? LIT_C : 0), x + 0x37, y + 30, 0, 0, 1);
    }
}
