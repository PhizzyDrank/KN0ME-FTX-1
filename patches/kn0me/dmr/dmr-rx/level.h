/* How cleanly the symbols arrive, for the display's panel: how often each level was received, and how far it was from where it belongs.
 * One of these per receiver (dv/dsp/glue.c); the sample side points lvl_now at it before it runs a front end.  Null: not measured. */
#ifndef LEVEL_H
#define LEVEL_H
#include <stdint.h>
#define LVL_BINS 32                                /* a quarter of a level unit each: -4 .. +3.75, the symbols at 4, 12, 20, 28 */
#define LVL_FULL 120                               /* a window ends when the tallest column gets here: about 500 symbols of a clean signal the first time, 250 after that: half of each window stays in the next */
typedef struct { uint8_t h[LVL_BINS]; uint32_t err; uint16_t n; volatile uint16_t *out; } lvl;
extern lvl *lvl_now;
int32_t lvl_add(int32_t w, int32_t lev);           /* w: sample less the offset, lev: the outer symbol's.  Returns its distance from the nearest symbol, 1024 = lev */
#endif
