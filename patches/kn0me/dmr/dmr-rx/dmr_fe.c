#include "dmr_rx.h"
#include "level.h"
#ifdef DV_PROBE
#define COUNT(x) x
#else
#define COUNT(x)
#endif
/* Sample side and task side share one core: only the compiler must be kept from moving job contents past the counters. */
#define BARRIER() __asm__ volatile("":::"memory")
/* Signs of the 24 sync symbols, voice form (1 = minus). Every sync symbol is +-3, so signs are enough. Data sync is the complement. */
/* 755FD7DF75F7 (repeater), 7F7D5DD57DFD (mobile), 5D577F7757FF and 7DFFD5F55D5F (direct, slot 1 and 2): every second bit */
static const uint32_t pat[4]={0x439B4D,0x76286E,0x21751F,0x6F8C23};
static inline int pop(uint32_t v){v-=v>>1&0x55555555;v=(v&0x33333333)+(v>>2&0x33333333);v=(v+(v>>4))&0x0F0F0F0F;return v*0x01010101u>>24;}
#define Y(i) f->y[(i)&(FE_RING-1)]
static int slice(int32_t v,int32_t dc,int32_t th){v-=dc;return v>th?1:v>0?0:v>-th?2:3;}
/* how well the 24 samples ending at n match a sync: 0..1024, independent of level and frequency offset */
static int32_t quality(dmr_fe *f,uint32_t n,uint32_t p,int32_t *dc,int32_t *lev){
    int32_t sp=0,sm=0;uint32_t e=0,den;int np=0;
    for(int i=0;i<24;i++){int32_t v=Y(n-460+20*i);if(p>>(23-i)&1)sm+=v;else{sp+=v;np++;}}
    sp/=np;sm/=24-np;*dc=(sp+sm)/2;*lev=(sp-sm)/2;
    if(*lev<800)return 0;
    den=24u*((uint32_t)(*lev**lev)>>10);
    for(int i=0;i<24;i++){int32_t v=Y(n-460+20*i)-(p>>(23-i)&1?sm:sp);e+=(uint32_t)(v*v)>>10;if(e>den)return 0;}
    return 1024-(int32_t)(e/(den/1024+1));
}
#if defined(__GNUC__)&&!defined(__clang__)
#define SMALL __attribute__((optimize("Os")))     /* runs once a burst */
#else
#define SMALL
#endif
SMALL static void found(dmr_fe *f){
    uint32_t end=f->peak_n+54*20;int k;COUNT(f->syncs++;)
    for(k=0;k<2;k++)if(f->t[k].live){int32_t x=(int32_t)(end-f->t[k].end);if(x>-40&&x<40)break;}
    int open=0;
    if(k==2){
        int i=f->peak_p&3;
        if(i>=2)k=i-2;else if(i==1)k=0;
        else{uint8_t c[12];for(int j=0;j<12;j++)c[j]=slice(Y(f->peak_n-(89-j)*20),f->dc,f->lev*2/3);k=dmr_cach_slot(c);if(k<0)return;}
        if(f->t[k].live&&f->t[k].miss<2)return;             /* a healthy slot is not moved by a stray match */
        open=1;f->t[k].live=1;f->t[k].miss=0;
    }
    f->t[k].end=end;f->t[k].dc=f->dc;f->t[k].lev=f->lev;f->t[k].miss=0;
    if(open)f->t[k].live=2;                                 /* tell the task to start this slot afresh */
}
int dmr_fe_block(dmr_fe *f,const int16_t *x,int n){
    int q=0;
    for(int j=0;j<n;j++){
        uint32_t m=f->n,ph=m%20;Y(m)=x[j];f->sr[ph]=(f->sr[ph]<<1|(x[j]<0))&0xFFFFFF;f->n=m+1;
        for(int i=0;i<4;i++){
            uint32_t w=f->sr[ph]^pat[i];int c=pop(w);if(c>2&&c<22)continue;
            int32_t dc,lev,g=quality(f,m,c>2?~pat[i]&0xFFFFFF:pat[i],&dc,&lev);
            if(g>819&&g>f->peak){f->peak=g;f->peak_n=m;f->dc=dc;f->lev=lev;f->peak_p=i;}
        }
        if(f->peak>0&&m-f->peak_n>=10){found(f);f->peak=0;}
        for(int k=0;k<2;k++)if(f->t[k].live&&m==f->t[k].end+2){
            uint32_t e=f->t[k].end;
            if(f->jw-f->jr<FE_JOBS){dmr_job *o=&f->job[f->jw%FE_JOBS];o->slot=k;o->open=f->t[k].live==2;f->t[k].live=1;
                for(int i=0;i<132;i++){
                    int32_t w=Y(e-(131-i)*20)-f->t[k].dc;o->q[i>>2]=o->q[i>>2]<<2|slice(w,0,f->t[k].lev*2/3);lvl_add(w,f->t[k].lev);}
                uint32_t c=0;for(int i=132;i<144;i++)c|=(uint32_t)slice(Y(e-i*20),f->t[k].dc,f->t[k].lev*2/3)<<2*(i-132);
                o->cach=c;BARRIER();f->jw++;q++;}
            f->t[k].end=e+288*20;if(++f->t[k].miss>18)f->t[k].live=0;
        }
    }
    return q;
}
SMALL void dmr_fe_work(dmr_fe *f,dmr_rx *d){
    while(f->jr!=f->jw){BARRIER();dmr_job *o=&f->job[f->jr%FE_JOBS];uint8_t q[132];for(int i=0;i<132;i++)q[i]=o->q[i>>2]>>(6-2*(i&3))&3;
        if(o->open)dmr_rx_open(d,o->slot);
        dmr_rx_cach(d,o->cach);dmr_rx_burst(d,o->slot,q);BARRIER();f->jr++;}
}
