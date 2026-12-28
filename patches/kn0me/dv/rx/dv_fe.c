#include "dv.h"
#include "../../dmr/dmr-rx/level.h"
#include "nxdn_filter.h"
#define OPAQUE(v) __asm__("":"+r"(v))                               /* keeps the compiler off the MAC16 accumulator, see build_dsp.py */
#define BARRIER() __asm__ volatile("":::"memory")
#define Y(i) f->y[(i)&(DV_RING-1)]
#define SPS 20
#if defined(__GNUC__)&&!defined(__clang__)
#define SMALL __attribute__((optimize("Os")))     /* runs once a frame, or as fast this way */
#else
#define SMALL
#endif
static const int8_t NS[10]={-3,1,-3,3,-3,-3,3,3,-1,3};             /* NXDN frame sync word */
#define P25S 0xFB30A0u                                             /* P25 sync, 1 = +3, first symbol first */
static inline int pop(uint32_t v){v-=v>>1&0x55555555;v=(v&0x33333333)+(v>>2&0x33333333);v=(v+(v>>4))&0x0F0F0F0F;return v*0x01010101u>>24;}
#define TURN 8738                                                  /* a whole turn within one P25 symbol (4800 Hz), as Y() has it: a phase-shift
                                                                    * transmitter (CQPSK, simulcast sites) passes near zero and may go round the other way */
static int slice(int32_t v,int32_t th){return v>th?1:v>0?0:v>-th?2:3;}
SMALL void dv_fe_init(dv_fe *f,int mode){                           /* f is all zero */
    f->mode=mode;f->len=mode==DV_P25?864:192;f->klen=mode==DV_P25?24:10;f->raw=mode==DV_P25;
}
/* fit of the sync ending at sample m: 0..1024, whatever the level and frequency offset */
static int32_t fit(const int32_t *x,int K,int32_t *dc,int32_t *lev){
    int32_t sy=0,sc=0;uint32_t e=0,g;int32_t a;
    if(K==24){
        int32_t sp=0,sm=0;for(int i=0;i<24;i++){int32_t v=x[i];if(P25S>>(23-i)&1)sp+=v;else sm+=v;}
        sp/=11;sm/=13;*dc=(sp+sm)/2;*lev=a=(sp-sm)/2;if(a<800)return 0;
        for(int i=0;i<24;i++){int32_t v=x[i]-(P25S>>(23-i)&1?sp:sm);v>>=5;e+=(uint32_t)(v*v);}
        g=24u*((uint32_t)(a*a)>>10);
    }else{
        for(int i=0;i<10;i++){int32_t v=x[i];sy+=v;sc+=v*NS[i];}
        *dc=sy/10;*lev=3*sc/74;a=*lev;if(a<800)return 0;
        for(int i=0;i<10;i++){int32_t v=x[i]-*dc-a*NS[i]/3;v>>=5;e+=(uint32_t)(v*v);}
        g=((uint32_t)(a*a)>>10)*74u/9;
    }
    return e>=g?0:1024-(int32_t)(e/(g/1024+1));
}
static int32_t quality(dv_fe *f,uint32_t m,int turns,int32_t *dc,int32_t *lev){
    int32_t x[24];int K=f->klen;uint32_t b=m-(uint32_t)(K-1)*SPS;for(int i=0;i<K;i++)x[i]=Y(b+i*SPS);
    if(turns)for(int i=0;i<24;i++){if(P25S>>(23-i)&1){if(x[i]<-TURN/8)x[i]+=TURN;}else if(x[i]>TURN/8)x[i]-=TURN;}
    return fit(x,K,dc,lev);
}
SMALL static int post(dv_fe *f,int flags){
    if(f->jw-f->jr>=DV_JOBS)return 0;
    dv_job *j=&f->job[f->jw%DV_JOBS];j->buf=f->buf;j->upto=f->pos;j->flags=flags;
    j->bad=f->nerr?(uint16_t)((uint32_t)f->err/f->nerr):0;f->err=0;f->nerr=0;BARRIER();f->jw++;return 1;
}
static void start(dv_fe *f,int pos,int flags){f->buf=(f->buf+1)%DV_BUFS;f->pos=pos;f->flags=DV_FIRST|flags;f->err=0;f->nerr=0;}
SMALL static void found(dv_fe *f){
    int32_t off=0;int near=0;
    if(f->active&&f->pos==f->klen){off=(int32_t)(f->peak_n+SPS-f->next);near=off>=-4&&off<=4;}
    if(near){                                                      /* the sync we expected: follow its timing and level */
        f->good+=f->good<3;f->miss=0;f->flags&=~DV_BLIND;
        f->next+=off;f->dc=(f->dc+f->pdc)/2;f->lev=(f->lev+f->plev)/2;return;
    }
    if(f->drop){f->drop=0;f->good=0;}
    if(f->mode!=DV_P25&&f->active&&f->good>=2&&(!f->miss||f->pos<=f->klen))return;   /* 20-bit sync: a good lock is not moved by a stray match */
    start(f,f->klen,0);f->active=1;f->good=1;f->miss=0;f->next=f->peak_n+SPS;f->dc=f->pdc;f->lev=f->plev;
}
static int sample(dv_fe *f,int32_t v){
    uint32_t m=f->n;int q=0;int32_t dc,lev,g=0;
    Y(m)=v>32767?32767:v<-32768?-32768:v;f->n=m+1;
    int want=f->mode==DV_P25?780:870;                              /* looser where a sync is due */
    if(f->active&&f->pos>=f->klen-1&&f->pos<=f->klen&&f->good){int32_t d=(int32_t)(f->next-m)-(f->pos==f->klen?SPS:0);if(d>=-4&&d<=4)want=f->mode==DV_P25?512:600;}
    if(f->mode==DV_P25){
        uint32_t ph=m%SPS;f->sr[ph]=(f->sr[ph]<<1|(v>0))&0xFFFFFF;
        if(pop(f->sr[ph]^P25S)<=3)g=quality(f,m,f->raw&&(!f->active||f->tsdu||want<780),&dc,&lev);   /* inside a voice call a turn is forgiven only where a sync is due: speech can look like one */
    }else{
        uint32_t b=m-9*SPS;int32_t c=3*(Y(b+60)-Y(b)-Y(b+40)-Y(b+80)-Y(b+100)+Y(b+120)+Y(b+140)+Y(b+180))+Y(b+20)-Y(b+160);
        if(c>74*800/3)g=quality(f,m,0,&dc,&lev);
    }
    if(g>want&&g>f->peak&&!(f->raw&&!f->peak&&f->active&&m-f->peak_n<17)){f->peak=g;f->peak_n=m;f->pdc=dc;f->plev=lev;}
    if(f->active&&m==f->next){
        int32_t w=Y(m)-f->dc;if(f->raw){int32_t t=f->lev*7/5;if(w>t)w-=TURN;else if(w<-t)w+=TURN;}
        int s=slice(w,f->lev*2/3);
        f->q[f->buf][f->pos++]=s;f->next+=SPS;f->err+=lvl_add(w,f->lev);f->nerr++;
        int k=f->pos%36;
        if(f->pos>=48&&k==(f->mode==DV_P25?0:12)){q+=post(f,f->flags);f->flags=0;}
        if(f->pos>=(f->tsdu?360:f->len)){
            if(++f->miss>(f->mode==DV_P25?2:4)){f->active=0;f->good=0;q+=post(f,DV_LOST);}
            else start(f,0,DV_BLIND);
        }
    }
    if(f->peak>0&&m-f->peak_n>=8){found(f);f->peak=0;}
    return q;
}
int dv_fe_block(dv_fe *f,const int16_t *x,int n){
    int q=0;
    if(f->mode==DV_NXDN48){                                        /* every second sample, through the narrow filter */
        int m=n/2;int16_t *h=f->hist;
        for(int i=0;i<m&&i<16;i++)h[DV_TAPS-1+i]=x[2*i];
        for(int i=0;i<m&&i<16;i++){
            const int16_t *a=h+i,*b=h+i+DV_TAPS-1;int32_t s=a[80];OPAQUE(s);s*=NF[80];
            for(int k=0;k<80;k++)s+=NF[k]*(*a+++*b--);
            q+=sample(f,s>>15);
        }
        for(int i=0;i<DV_TAPS-1;i++)h[i]=h[i+m];
        return q;
    }
    for(int i=0;i<n;i++){
        uint32_t k=f->bn++;int32_t v=x[i];f->bx[k&31]=v;
        if(f->mode==DV_P25){f->box+=v-f->bx[(k-20)&31];if(k<20)f->box=k?f->box:v;q+=sample(f,f->raw?f->box/5:f->box/20);}
        else{int32_t c=f->bx[(k-10)&31];OPAQUE(c);q+=sample(f,(25736*c-4676*(v+f->bx[(k-20)&31]))>>14);}   /* x/sin x */
    }
    return q;
}
/* ---- AUTO. R(m) is raw sample m; times are raw sample numbers */
#define R(i) y[(i)&(DV_RAW-1)]
SMALL int dv_pop(uint32_t v){return pop(v);}
SMALL static int32_t nf(const int16_t *y,uint32_t r){                    /* the narrow filter, newest input r. Every 4th tap will do: nothing is left above 3 kHz */
    int32_t s=R(r-160);OPAQUE(s);s*=NF[80];for(int k=0;k<80;k+=4){int32_t c=R(r-2*k)+R(r-320+2*k);OPAQUE(c);s+=NF[k]*c;}
    return s>>13;
}
SMALL static int top(dv_peak *p,uint32_t m,int32_t g,int32_t want,int32_t dc,int32_t lev,uint32_t wait){   /* 1 once a peak is over */
    if(g>want&&g>p->pk){p->pk=g;p->pn=m;p->dc=dc;p->lev=lev;}
    if(!p->pk||m-p->pn<wait)return 0;
    p->pk=0;return 1;
}
SMALL static int twice(uint32_t *h,uint32_t m,uint32_t gap){             /* was there a sync exactly one frame ago? */
    int r=0;for(int i=0;i<4;i++)r|=m-h[i]-gap+8<=16;
    for(int i=3;i;i--)h[i]=h[i-1];
    h[0]=m;return r;
}
SMALL __attribute__((noinline)) static int32_t corr(const int32_t *x){return 3*(x[3]-x[0]-x[2]-x[4]-x[5]+x[6]+x[7]+x[9])+x[1]-x[8];}
SMALL int dv_scan_block(dv_scan *s,const int16_t *y,uint32_t n,int k,const uint32_t *sr){
    int32_t x[24],dc=0,lev=0,g;int r=0;
    for(uint32_t m=n-k;m!=n;m+=2){                                  /* every second sample: the timing is followed later */
        g=0;
        if(dv_pop((sr[(m-10)%SPS]^~P25S)&0xFFFFFF)<=3){               /* sr: 1 = minus */
            for(int i=0;i<24;i++){int32_t v=0;uint32_t b=m-460+20*i;for(int t=2;t<20;t+=4)v+=R(b-t);x[i]=v/5;}
            g=fit(x,24,&dc,&lev);
        }
        if(top(&s->p[2],m,g,780,dc,lev,8))r=DV_P25;
        uint32_t b=m-190;g=0;for(int i=0;i<10;i++)x[i]=R(b+20*i);
        if(corr(x)>74*500/3){
            for(int i=0;i<10;i++){int32_t c=x[i];OPAQUE(c);x[i]=(25736*c-4676*(R(b+20*i+10)+R(b+20*i-10)))>>14;}
            g=fit(x,10,&dc,&lev);
        }
        if(top(&s->p[1],m,g,870,dc,lev,8)&&twice(s->hit[1],s->p[1].pn,192*20)&&!r)r=DV_NXDN96;
        if((m&7)!=6)continue;
        uint32_t q=s->nn++;s->z[q&63]=nf(y,m);g=0;
        for(int i=0;i<10;i++)x[i]=s->z[(q-45+5*i)&63];
        if(corr(x)>74*500/3)g=fit(x,10,&dc,&lev);
        if(top(&s->p[0],m,g,700,dc,lev,16)&&twice(s->hit[0],s->p[0].pn,192*40)&&!r){
            dv_peak *p=&s->p[0];uint32_t c=p->pn;                  /* now the exact place: the middle, then 4 and 2 samples to either side */
            for(int j=0,d=4;j<5;j++){
                uint32_t t=j?j&1?c-d:c+d:c;for(int i=0;i<10;i++)x[i]=nf(y,t-360+40*i);
                g=fit(x,10,&dc,&lev);if(g>p->pk){p->pk=g;p->pn=t;p->dc=dc;p->lev=lev;}
                if(j==2){c=p->pn;d=2;}
            }
            if(p->pk>870)r=DV_NXDN48;
            p->pk=0;
        }
    }
    return r;
}
SMALL void dv_lock(dv_fe *f,int mode,const dv_scan *s,const int16_t *y,uint32_t n){
    const dv_peak *p=&s->p[mode-DV_NXDN48];int32_t box=0;uint32_t *w;
    for(int i=0;i<DV_TAPS-1;i++)f->hist[i]=R(n-2*(uint32_t)(DV_TAPS-1-i));
    for(int i=0;i<32;i++){f->bx[i]=R(n-32+i);if(i>=12)box+=f->bx[i];}
    for(w=(uint32_t*)f;w<(uint32_t*)f->q;w++)*w=0;                 /* y may be gone from here on */
    for(w=(uint32_t*)f->job;w<(uint32_t*)f->bx;w++)*w=0;
    f->mode=mode;f->len=mode==DV_P25?864:192;f->klen=mode==DV_P25?24:10;
    f->bn=32;f->box=box;f->n=DV_RING;
    f->peak_n=mode==DV_NXDN48?DV_RING-1-(n-2-p->pn)/2:DV_RING-(n-p->pn);f->pdc=p->dc;f->plev=p->lev;found(f);
}
SMALL void dv_rx_init(dv_rx *d,int mode,dv_sink sink,void *ctx){
    uint8_t *p=(uint8_t*)d;for(unsigned i=0;i<sizeof *d;i++)p[i]=0;d->mode=mode;d->sink=sink;d->ctx=ctx;
}
SMALL void dv_work(dv_fe *f,dv_rx *d){
    while(f->jr!=f->jw){
        BARRIER();dv_job *j=&f->job[f->jr%DV_JOBS];
        if(d->mode==DV_P25){p25_piece(d,f->q[j->buf],j);f->tsdu=d->u.p.duid==7;}else nxdn_piece(d,f->q[j->buf],j);
        if(d->over){d->over=0;f->drop=1;}                          /* call released: take the next sync wherever it is */
        BARRIER();f->jr++;
    }
}
