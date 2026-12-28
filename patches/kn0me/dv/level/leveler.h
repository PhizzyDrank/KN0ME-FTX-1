/* LEVEL: everyone's voice at the same loudness, in FM and C4FM. One block of 48 samples at 12 kHz (4 ms) per receiver. */
#pragma once
#include <stdint.h>
typedef struct { int16_t lev, env, gain, quiet, fresh; } lev_t;      /* all of it zero at power-up; logarithms in 1/85 dB */
#define LEV_FM   1020                              /* the most it turns a weak voice up: 12 dB, for the hiss under it comes up too */
#define LEV_C4FM 1531                              /* 18 dB: no hiss there, and the codec makes quiet voices quieter still */
/* on: one of these, or 0 = LEVEL is off for this receiver or its mode is not one it works in; muted: its squelch is shut. x: 48 floats, in place. */
void lev_block(lev_t *s,uint32_t *x,int on,int muted);
/* leveler.S (on the Mac: test/): sum of the squares as a float's bits; x[i] *= g, g += step, both floats' bits */
uint32_t lev_power(const uint32_t *x);
void lev_apply(uint32_t *x,uint32_t g,uint32_t to);
