/* FREQUENCY COLOR: the styles of the big frequency digits, the routine that
 * draws them, and Yaesu's D-COLOR dialog with room for them.
 * Built by tools/dev/make_freq_colors.py. */
#pragma once
#include "../src/light.h"

#define COLORS      10                  /* the first ten; setting: 0-9 solid, 10-19 gradient of the same colour */
#define MORE        5                   /* and five: 20-24 fading to black, 25-29 gradients over three or four shades */
#define STYLES      (2 * (COLORS + MORE))
#define SOLIDS      2                   /* and two solid ones, 30 RED, 31 LIME; no tiles: 30 on are other things in the dialogs */
#define COLOR_OF(s) ((s) == STYLES + 1 ? COLORS + 2 : (s) < 2 * COLORS ? (s) % COLORS : COLORS + ((s) - 2 * COLORS) % MORE)      /* freq_palette's entry */
#define GRADIENT(s) ((s) >= COLORS && (s) != STYLES && (s) != STYLES + 1)
#define STYLE_BYTE  0x87                /* frame data byte with the setting, when a digit colour code is 7 */

typedef struct { u8 r, g, b; } rgb;
typedef struct { u16 solid; rgb top, bottom; } color;
extern const color freq_palette[COLORS + MORE];

/* the scope colours 13-16 (scope.c): shade i, 0 strong to 63 weak */
u32 scope_shade(int k, int i), scope_dark(int k, int i);        /* _dark: the radio's own, whatever the style */
void scope_take(const u8 *now);              /* frame data 0x89 bits 2-3: CRIMSON, OCEAN (scope.c) */
void scope_trace(u32 c);
void ring_keep(const u16 *table, int tables);                                      /* a waterfall's old lines in the new colour at once (scope.c) */
void ring_colour(const u16 *table, int tables, u16 *first, const u16 *last);
/* the audio windows (af.c): shade i of A-COLOR's setting c, 0 Yaesu's; and a frame's setting; its colours, 1-17 */
typedef struct { u16 shade[5], fill; char name[8]; } af_colour;
extern const af_colour af_pal[17];
u32 af_shade(int c, int i), af_dark(int c, int i);
void af_take(u32 c);

/* y runs 0 .. h - 1 */
u32 freq_shade(int style, int y, int h), freq_dark_shade(int style, int y, int h);
void no_hole(unsigned short *table, int n);      /* scope.c */
