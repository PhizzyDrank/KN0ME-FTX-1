/* The CB key of the BAND screen, in the grid's one empty cell, after 430
 *.  Drawn like Yaesu's band keys beside it.  MAIN says in the
 * frame's 0x13C, always 0 in stock, whether CB is the lit band (bit 5; Yaesu's
 * 70/GEN, its general coverage, is dark then) and whether the red frame is
 * round it (bit 4). */
#include "stock.h"
#include "light.h"

#define CB_X 525
#define CB_Y 359
#define KEY_DARK ((const void *)IMG(0xDD6E8))           /* a band key's picture, not lit */
#define KEY_LIT  ((const void *)IMG(0xDD6C8))           /* ... lit: the current band */
#define GEN_X 525                                       /* 70/GEN */
#define GEN_Y 289
#define KEY_W 110
#define KEY_H 50
#define CB_FLAGS (*(const volatile u8 *)(0x606E3CD4 + 0x13D))   /* of the frame being drawn; the mirror still has the one before */
typedef void (*key_sprite_t)(u16 *fb, int y, int x, const void *desc);

void chaotic_rd_band_sublabels(u16 *fb);
#define RD_LABEL_DY 4
static void label(u16 *fb, int x, int y, const char *t)
{
    u16 g[8]; int n = 0;
    while (*t && n < 8) g[n++] = (u8)*t++;
    draw_text(fb, g, n, 25, 25, 0xFFFF, fb[(y + 25) * SCREEN_W + x + 8] | (STYLED ? LIT_C : 0), x + 0x37, y + RD_LABEL_DY, 0, 0, 1);    /* white on the key */
}
typedef void (*frame_t)(u16 *fb, int y, int x, int w, int h, int t, u32 c);
#define frame ((frame_t)IMG(0x63480))                    /* Yaesu's lit-key frame: 3 px, 0xF980 */
int chaotic_cb_key(u16 *fb) {
    key_sprite_t spr = (key_sprite_t)IMG(0x62818);
    int flags = CB_FLAGS, cb = flags & 0x20;
    spr(fb, CB_Y, CB_X, cb ? KEY_LIT : KEY_DARK);
    label(fb, CB_X, CB_Y, "CB");
    if (cb) {
        fill_rect(fb, 0x18E4, GEN_Y, GEN_X, KEY_W, KEY_H);                                         /* the window's body under it */
        spr(fb, GEN_Y, GEN_X, KEY_DARK);
        label(fb, GEN_X, GEN_Y, "70/GEN");
    }
    if (flags & 0x10) frame(fb, CB_Y, CB_X, KEY_W, KEY_H, 3, 0xF980);
    chaotic_rd_band_sublabels(fb);
    return !!(flags & 0x10);
}

/* What the touch code searches for the BAND screen: Yaesu's 15 keys, ours, the
 * window (Yaesu's table at image 0xDD90C, one row longer). */
#define K(x, y, id) {x, y, 110, 50, id}
const u16 chaotic_band_keys[17][5] = {
    K(165, 149, 0x1100), K(285, 149, 0x1101), K(405, 149, 0x1102), K(525, 149, 0x1103),
    K(165, 219, 0x1104), K(285, 219, 0x1105), K(405, 219, 0x1106), K(525, 219, 0x1107),
    K(165, 289, 0x1108), K(285, 289, 0x1109), K(405, 289, 0x110A), K(525, 289, 0x110B),
    K(165, 359, 0x110C), K(285, 359, 0x110D), K(405, 359, 0x110E), K(CB_X, CB_Y, 0x110F),
    {158, 105, 484, 241, 0xFF},
};
