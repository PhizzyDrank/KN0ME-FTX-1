/* LEVEL. No float unit in this compiler, and none needed: a float's bits are its logarithm already, exponent first, straight lines between
 * the powers of two (0.3 dB off at most). LOG = bits >> 15 is 256 steps for a doubling of the power, 85 a dB. */
#include "leveler.h"
#define DB(x) ((int)((x)*85.04))
#define N 48
#define ONE 0x3F800000
#define LOG0 (127<<8)                              /* power 1 */
#define TARGET DB(-20)                             /* where a voice goes: rms while it speaks, full scale 1 */
#define FLOOR  DB(-46)                             /* below it nobody speaks */
#define DOWN   DB(-15)                             /* the most it turns a loud one down; up: on */
#define TOP    DB(-2)                              /* peaks stay below, just under Yaesu's own FM limiter */
static int lim(int v,int a,int b){return v<a?a:v>b?b:v;}
void lev_block(lev_t *s,uint32_t *x,int on,int muted){
    int was=s->gain,g=0;
    if(!was){                                        /* it was off, or this is power-up: nobody heard yet */
        s->lev=TARGET;s->env=DB(-90);s->fresh=0;s->quiet=200;if(!on)return;      /* off: not a sample touched */
    }
    if(on){
        uint32_t pk=0;for(int i=0;i<N;i++){uint32_t v=x[i]<<1;if(v>pk)pk=v;}
        int l=(int)(lev_power(x)>>15)-LOG0-1428;          /* mean square: / 48 */
        l=lim(l,DB(-90),DB(6));
        s->env+=l>s->env?(l-s->env+1)>>1:-((s->env-l+15)>>4);   /* syllables: up in 8 ms, down in 60 */
        if(muted||s->env<FLOOR){if(s->quiet<200)s->quiet++;}
        else{
            if(s->quiet>=50){s->fresh=120;}              /* 0.2 s of nothing: maybe somebody else now, so listen quickly for half a second */
            s->quiet=0;
            int d=s->env-s->lev;
            if(s->fresh){s->fresh--;s->lev+=d>0?(d+3)>>2:-((-d+31)>>5);}
            else if(d>0)s->lev+=(d+31)>>5;                /* louder: 0.13 s */
            else if(d>-DB(20))s->lev-=lim(-d>>7,0,3);      /* quieter: at most 9 dB a second, so not between words */
            else s->lev-=1;                              /* far below: a pause, or somebody much weaker */
        }
        g=was;
        if(!s->quiet){int w=lim(TARGET-s->lev,DOWN,on);g+=w>g?(w-g+7)>>3:-((g-w+7)>>3);}
        int p=((int)(pk>>1)-ONE)>>14;                     /* the peak, as a power */
        if(p+g>TOP)g=TOP-p;                              /* at once: this block has not been heard yet */
        if(!g)g=1;                                       /* 0 is off */
    }
    s->gain=g;
    lev_apply(x,ONE+was*16384,ONE+g*16384);
}
