#include "level.h"
lvl *lvl_now;
/* out[0] = 0x8000 | mean distance (1024 = outer level), out[1..8] = the columns, 4 bits each, lowest level first in the low bits, the tallest 15 */
int32_t lvl_add(int32_t w,int32_t lev){
    int32_t a=w<0?-w:w,e=a>lev*2/3?a-lev:a-lev/3;if(e<0)e=-e;
    e=e*1024/lev;if(e>4096)e=4096;
    lvl *l=lvl_now;if(!l)return e;
    uint32_t i=(uint32_t)(w*12+lev*33/2)/(uint32_t)lev;              /* below -4: wraps to a large number */
    l->err+=e;l->n++;
    if(i<LVL_BINS&&++l->h[i]>=LVL_FULL){
        volatile uint16_t *o=l->out;uint32_t v=0;*o++=0x8000|l->err/l->n;
        for(i=0;i<LVL_BINS;i++){v=v>>4|(uint32_t)(l->h[i]>>3)<<12;l->h[i]>>=1;if((i&3)==3)*o++=v;}
        l->err>>=1;l->n>>=1;                                       /* half of it stays: the next window is full in half the time */
    }
    return e;
}
