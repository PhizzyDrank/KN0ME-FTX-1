/* FREQUENCY COLOR: the styles of the big frequency digits, the routine that
 * draws them, and Yaesu's D-COLOR dialog with room for them.
 * Built by tools/dev/make_freq_colors.py. */
#pragma once
#include "../src/stock.h"

#define COLORS      10                  /* the first ten; setting: 0-9 solid, 10-19 gradient of the same colour */
#define MORE        5                   /* and five: 20-24 fading to black, 25-29 gradients over three or four shades */
#define STYLES      (2 * (COLORS + MORE))
#define COLOR_OF(s) ((s) < 2 * COLORS ? (s) % COLORS : COLORS + ((s) - 2 * COLORS) % MORE)      /* freq_palette's entry */
#define GRADIENT(s) ((s) >= COLORS)
#define STYLE_BYTE  0x87                /* frame data byte with the setting, when a digit colour code is 7 */

typedef struct { u8 r, g, b; } rgb;
typedef struct { u16 solid; rgb top, bottom; } color;
extern const color freq_palette[COLORS + MORE];

/* the scope colours 13-16 (scope.c): shade i, 0 strong to 63 weak */
u32 scope_shade(int k, int i);
void scope_take(const u8 *now);              /* frame data 0x89 bits 2-3: CRIMSON, OCEAN (scope.c) */
void scope_trace(u32 c);
/* the audio windows (af.c): shade i of A-COLOR's setting c, 0 Yaesu's; and a frame's setting; its colours, 1-17 */
typedef struct { u16 shade[5], fill; char name[8]; } af_colour;
extern const af_colour af_pal[17];
u32 af_shade(int c, int i);
void af_take(u32 c);

/* y runs 0 .. h - 1 */
u32 freq_shade(int style, int y, int h);
