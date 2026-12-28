/* P25 Phase 1 (TIA-102.BAAA-A): network ID, header, link control, encryption sync, IMBE frames. */
#include "dv.h"
#include <string.h>
static int sym(int d){return d+d/35;}                              /* data dibit -> symbol: a status symbol after every 35 */
static uint32_t get(const uint8_t *q,int bit,int n){uint32_t v=0;for(;n--;bit++){int s=q[sym(bit>>1)];v=v<<1|(bit&1?s&1:s>>1);}return v;}

/* ---- GF(64), x^6+x+1, and Reed-Solomon with roots a^1 .. a^r, n symbols, first symbol = highest power */
static uint8_t ex[126],lg[64];
static void gf(void){if(ex[0])return;int v=1;for(int i=0;i<63;i++){lg[v]=i;ex[i+63]=v;ex[i]=v;v<<=1;if(v&64)v^=0x43;}}
static uint8_t mul(uint8_t a,uint8_t b){return a&&b?ex[lg[a]+lg[b]]:0;}
static uint8_t dv(uint8_t a,uint8_t b){return a?ex[lg[a]+63-lg[b]]:0;}
static int rs(uint8_t *c,int n,int r){                             /* corrects r/2 symbols; returns how many, or -1 */
    uint8_t s[22],L[23]={1},B[23]={1},T[23],W[22];int l=0,m=1,any=0;uint8_t b=1;gf();
    for(int j=1;j<=r;j++){uint8_t v=0;for(int i=0;i<n;i++)v=mul(v,ex[j])^c[i];s[j-1]=v;any|=v;}
    if(!any)return 0;
    for(int k=0;k<r;k++){
        uint8_t d=s[k];for(int i=1;i<=l;i++)d^=mul(L[i],s[k-i]);
        if(!d){m++;continue;}
        memcpy(T,L,23);uint8_t q=dv(d,b);for(int i=m;i<=r;i++)L[i]^=mul(q,B[i-m]);
        if(2*l<=k){l=k+1-l;memcpy(B,T,23);b=d;m=1;}else m++;
    }
    if(l>r/2)return -1;
    for(int i=0;i<r;i++){W[i]=0;for(int j=0;j<=i&&j<=l;j++)W[i]^=mul(L[j],s[i-j]);}
    int f=0;
    for(int p=0;p<n;p++){                                          /* position with power p: X = a^p */
        int xi=(63-p)%63;uint8_t v=0,d=0,o=0;
        for(int i=l;i>=0;i--)v=mul(v,ex[xi])^L[i];
        if(v)continue;
        for(int i=r-1;i>=0;i--)o=mul(o,ex[xi])^W[i];
        for(int i=1;i<=l;i+=2)d^=mul(L[i],ex[xi*(i-1)%63]);
        if(!d)return -1;
        c[n-1-p]^=dv(o,d);f++;
    }
    return f==l?f:-1;
}
/* ---- network ID: BCH (63,16,23) plus parity. Its generator has the roots a^1 .. a^22, so the Reed-Solomon decoder above reads it too:
 * 11 wrong bits are corrected, and only data units of a voice call are accepted */
static int nid(p25_rx *p,uint32_t hi,uint32_t lo){                 /* returns distance, sets duid and nac */
    uint8_t c[63];int e,par=lo&1;uint32_t w=0;
    for(int i=0;i<63;i++)c[i]=(i<32?hi>>(31-i):lo>>(63-i))&1;
    if((e=rs(c,63,22))<0)return -1;
    for(int i=0;i<63;i++){if(c[i]>1)return -1;par^=c[i];if(i<16)w=w<<1|c[i];}
    e+=par;if(e>11||!(0x94A9>>(w&15)&1))return -1;                  /* data units 0, 3, 5, 7, 10, 12, 15 */
    p->duid=w&15;p->nac=w>>4;return e;
}
static const uint8_t HP[6]={0xE,0xD,0xB,0x7,0x3,0xC};              /* short Hamming (10,6,3), Table 5-4 */
static uint8_t ham10(uint32_t w){
    uint32_t d=w>>4,p=w&15;for(int i=0;i<6;i++)if(d>>(5-i)&1)p^=HP[i];
    for(int i=0;i<6;i++)if(p==HP[i])d^=32u>>i;
    return d;
}
static uint32_t gol(uint32_t d){                                   /* (24,12,8) */
    uint32_t w=d<<11,r=w;for(int i=22;i>=11;i--)if(r>>i&1)r^=0xC75u<<(i-11);
    w=(w|r)<<1;return w|(dv_pop(w)&1);
}

static void emit(dv_rx *d,int type,const uint8_t *bits){
    dv_event e={.type=type,.bits=bits};
#ifndef __XTENSA__                                                 /* the radio's glue.c reads p25_rx itself */
    const p25_rx *p=&d->u.p;e.group=p->group;e.enc=p->clear==2;e.id=p->nac;e.src=p->src;e.dst=p->dst;
#endif
    d->sink(d->ctx,&e);
}
static void end(dv_rx *d){p25_rx *p=&d->u.p;if(p->in_call)emit(d,DV_EV_END,0);p->in_call=0;p->clear=0;p->src=p->dst=0;p->next_duid=0;}
static void alg(dv_rx *d,uint32_t a){d->u.p.clear=a==0x80?1:2;}    /* $80 = not encrypted */
static void lc(dv_rx *d,const uint8_t *h){
    p25_rx *p=&d->u.p;uint8_t b[9];uint32_t s,t;
    for(int i=0;i<3;i++){uint32_t v=h[4*i]<<18|h[4*i+1]<<12|h[4*i+2]<<6|h[4*i+3];b[3*i]=v>>16;b[3*i+1]=v>>8;b[3*i+2]=v;}
    s=b[6]<<16|b[7]<<8|b[8];
    if(b[0]==0)t=b[4]<<8|b[5];else if(b[0]==3)t=b[3]<<16|b[4]<<8|b[5];else return;
    if(p->in_call&&p->src==s&&p->dst==t)return;
    p->src=s;p->dst=t;p->group=b[0]==0;p->in_call=1;emit(d,DV_EV_CALL,0);
}
/* ---- control channel (data unit 7): up to three blocks of 98 dibits, rate 1/2 trellis and interleaved (BAAA-A 7), 80 bits + CRC-CCITT */
static const uint8_t TP[16]={2,10,7,15,14,6,11,3,13,5,8,0,1,9,4,12};   /* Table 7-3: point -> two dibits; then Table 7-2 */
static const uint8_t TT[4][4]={{0,15,12,3},{4,11,8,7},{13,2,1,14},{9,6,5,10}};
static int tsbk(const uint8_t *q,int k,uint8_t *o){                /* 1 = good, o = 10 bytes */
    uint8_t c[4]={0,99,99,99},n[4],from[49],w[13];uint32_t r=0;
    for(int i=0;i<49;i++){
        int a=i&3,at=56+98*k+2*(a?13+12*(a-1)+(i>>2):i>>2),v=q[sym(at)]<<2|q[sym(at+1)],f=0;
        for(int d=0;d<4;d++){
            int b=255,p=0;for(int s=0;s<4;s++){int e=TP[TT[s][d]]^v;e=c[s]+(e&1)+(e>>1&1)+(e>>2&1)+(e>>3);if(e<b){b=e;p=s;}}
            n[d]=b;f|=p<<(2*d);
        }
        for(int d=0;d<4;d++)c[d]=n[d];
        from[i]=f;
    }
    int s=from[48]&3;for(int i=0;i<13;i++)w[i]=0;                   /* the 49th dibit is 0 */
    for(int i=47;i>=0;i--){w[i>>2]|=s<<(6-2*(i&3));s=from[i]>>(2*s)&3;}
    for(int i=0;i<96;i++){r=r<<1|((i<80?w[i>>3]:w[i>>3]^255)>>(7-(i&7))&1);if(r>>16)r^=0x11021;}
    if(r&0xFFFF)return 0;
    for(int i=0;i<10;i++)o[i]=w[i];
    return 1;
}
static void grant(p25_rx *p,uint32_t tg,uint32_t src,int enc){      /* one assignment at a time, each for a second at least; then three without a word of it */
    if(!tg)return;
    if(tg!=p->tg){if(p->tg&&(uint16_t)(p->tick-p->since)<40)return;p->tg=tg;p->gsrc=0;p->genc=0;p->since=p->tick;}
    p->last=p->tick;if(src){p->gsrc=src;p->genc=enc;}
}
static void ctl_block(dv_rx *d,const uint8_t *q,int k){
    p25_rx *p=&d->u.p;uint8_t b[10];p->tick++;
    if(p->tg&&(uint16_t)(p->tick-p->last)>120)p->tg=0;
    if(!tsbk(q,k,b))return;
    p->ctl=1;if(b[0]&0x40||b[1])return;                            /* encrypted, or a maker's own */
#define W(i) ((uint32_t)b[i]<<8|b[(i)+1])
    switch(b[0]&63){
        case 0x00:grant(p,W(5),W(7)<<8|b[9],b[2]>>6&1);break;      /* options, channel, group, caller */
        case 0x02:grant(p,W(4),0,0);grant(p,W(8),0,0);break;       /* channel, group, twice */
        case 0x03:grant(p,W(8),0,0);break;                         /* options, -, channel, channel, group */
        case 0x3A:p->sys=W(3)&0xFFF;break;                         /* site status: area, system */
        case 0x3B:p->sys=W(5)&0xFFF;break;                         /* network status: area, WACN (20), system (12) */
    }
#undef W
#ifndef __XTENSA__
    {dv_event e={.type=DV_EV_CTL,.bits=b,.id=p->nac,.enc=p->genc,.dst=p->tg,.src=p->tg?p->gsrc:p->sys};d->sink(d->ctx,&e);}
#endif
}
/* where things are in a logical link data unit, in data bits from its start */
static const uint16_t VC[9]={112,256,440,624,808,992,1176,1360,1536};
static const uint16_t HW[6]={400,584,768,952,1136,1320};
void p25_piece(dv_rx *d,const uint8_t *q,const dv_job *j){
    p25_rx *p=&d->u.p;
    if(j->flags&DV_LOST){end(d);p->have_nid=0;p->ctl=0;p->tg=0;return;}
    if(j->flags&DV_FIRST){p->have_nid&=1;p->after=0;p->dead=0;p->vnext=0;d->frames++;}
    int bits=2*(j->upto-j->upto/36);
    if(!p->after){                                                 /* network ID: needs symbol 56 */
        if(bits<112)return;
        uint32_t hi=get(q,48,32),lo=get(q,80,32);p->after=1;
        if(nid(p,hi,lo)<0){                                        /* unreadable: carry on only inside a call */
            if(p->next_duid)p->duid=p->next_duid;else{p->dead=1;return;}
        }else{p->have_nid=1;d->ok+=d->ok<255;}
        p->next_duid=p->duid==5?10:p->duid==10||p->duid==0?5:0;
        if(p->duid==3||p->duid==15){end(d);p->dead=1;}             /* terminators; the long one only repeats link control */
        if(p->duid==12)p->dead=1;
        if(p->duid==7)end(d);else p->ctl=0,p->tg=0;
    }
    if(p->dead)return;
    if(p->duid==7){while(p->vnext<3&&bits>=2*(154+98*p->vnext)){int k=p->vnext++;ctl_block(d,q,k);}return;}
    if(p->duid==0){                                                /* header: 36 Golay (18,6,8) words, RS (36,20,17) */
        if(bits<760||p->after==2)return;
        uint8_t c[36];uint32_t t[64];p->after=2;for(int i=0;i<64;i++)t[i]=gol(i);
        for(int i=0;i<36;i++){uint32_t w=get(q,112+18*i,18);int bd=99;for(int k=0;k<64;k++){int x=dv_pop(t[k]^w);if(x<bd){bd=x;c[i]=k;}}}
        if(rs(c,36,16)<0)return;
        alg(d,(c[13]&15)<<4|c[14]>>2);                             /* MI 72, MFID 8, then ALGID: bits 80-87 */
        if(p->clear==1){uint32_t t=(c[17]&15)<<12|c[18]<<6|c[19];if(t){p->src=0;p->dst=t;p->group=1;p->in_call=1;emit(d,DV_EV_CALL,0);}}
        return;
    }
    while(p->vnext<9&&bits>=VC[p->vnext]+144){
        int k=p->vnext++;
        if(k==7){                                                  /* all 24 short Hamming words are in: LC or ES */
            uint8_t c[24];for(int i=0;i<24;i++)c[i]=ham10(get(q,HW[i/4]+10*(i%4),10));
            if(p->duid==10){if(rs(c,24,8)>=0)alg(d,c[12]<<2|c[13]>>4);}
            else if(rs(c,24,12)>=0)lc(d,c);
        }
        if(p->clear!=1||j->bad>DV_BADLIM)continue;                 /* silent until known to be in the clear */
        uint8_t v[144];for(int i=0;i<72;i++){int s=q[sym(VC[k]/2+i)];v[2*i]=s>>1;v[2*i+1]=s&1;}
        emit(d,DV_EV_VOICE,v);
    }
}
