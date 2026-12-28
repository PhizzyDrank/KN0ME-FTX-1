/* NXDN traffic and direct channels (TS 1-A v1.3): LICH, SACCH, FACCH1, voice. 4800 and 9600 bit/s frames are the same. */
#include "dv.h"
#include <string.h>
/* scrambler x^9+x^4+1, start 0x0E4, one bit per symbol from the LICH on: 1 turns the symbol's sign */
static uint8_t scr[24];
static void scr_init(void){if(scr[0]|scr[1])return;uint32_t r=0xE4;for(int i=0;i<182;i++){scr[i>>3]|=(r&1)<<(i&7);r=r>>1|((r^r>>4)&1)<<8;}}
static int dib(const uint8_t *q,int s){int i=s-10;return q[s]^((scr[i>>3]>>(i&7)&1)<<1);}
static int bit(const uint8_t *q,int b){int s=dib(q,b>>1);return b&1?s&1:s>>1;}
static int crc(const uint8_t *b,int n,int w,uint32_t poly){        /* 0 when the n bits and the w check bits after them agree */
    uint32_t r=(1u<<w)-1,t=1u<<(w-1),m=(1u<<w)-1,c=0;
    for(int i=0;i<n;i++){int f=((r&t)!=0)^b[i];r=r<<1&m;if(f)r^=poly;}
    for(int i=0;i<w;i++)c=c<<1|b[n+i];
    return r!=c;
}
/* convolutional code K=5, G1 = 1+D^3+D^4, G2 = 1+D+D^2+D^4; c: 0, 1 or 2 = erased; returns bit errors seen */
static int viterbi(const uint8_t *c,int n,uint8_t *out){
    uint16_t m[16],t[16],h[96];for(int i=0;i<16;i++)m[i]=i?1000:0;
    for(int k=0;k<n;k++){                                          /* state: last four bits, newest in bit 3 */
        uint16_t w=0;
        for(int s=0;s<16;s++){
            int b=s>>3,d[2];
            for(int x=0;x<2;x++){
                int p=(s<<1&15)|x,g1=b^(p>>1&1)^(p&1),g2=b^(p>>3)^(p>>2&1)^(p&1);
                d[x]=m[p]+(c[2*k]<2&&c[2*k]!=g1)+(c[2*k+1]<2&&c[2*k+1]!=g2);
            }
            int x=d[1]<d[0];t[s]=d[x];w|=x<<s;
        }
        memcpy(m,t,sizeof m);h[k]=w;
    }
    int s=0;for(int k=n-1;k>=0;k--){out[k]=s>>3;s=(s<<1&15)|(h[k]>>s&1);}
    return m[0];
}
static int sacch(const uint8_t *q,uint8_t *b){                     /* 60 bits at 36: 5 rows of 12, read by column */
    uint8_t c[72];int k=0;
    for(int i=0;i<72;i++){if(i%12==5||i%12==11){c[i]=2;continue;}c[i]=bit(q,36+k%12*5+k/12);k++;}
    viterbi(c,36,b);return crc(b,26,6,0x27);
}
static int facch(const uint8_t *q,int at,uint8_t *b){              /* 144 bits: 9 rows of 16 */
    uint8_t c[192];int k=0;
    for(int i=0;i<192;i++){if(i%4==1){c[i]=2;continue;}c[i]=bit(q,at+k%16*9+k/16);k++;}
    viterbi(c,96,b);return crc(b,80,12,0x80F);
}
static void emit(dv_rx *d,int type,const uint8_t *bits){
    const nxdn_rx *p=&d->u.n;dv_event e={.type=type,.half=!p->efr,.bits=bits};
#ifndef __XTENSA__                                                 /* the radio's glue.c reads nxdn_rx itself */
    e.group=p->group;e.enc=p->cipher!=0;e.id=p->ran;e.src=p->src;e.dst=p->dst;
#endif
    d->sink(d->ctx,&e);
}
static void end(dv_rx *d){nxdn_rx *p=&d->u.n;if(p->have)emit(d,DV_EV_END,0);p->have=0;p->got=0;p->src=p->dst=0;}
static void message(dv_rx *d,const uint8_t *o){                    /* layer 3 message, octets */
    nxdn_rx *p=&d->u.n;int t=o[0]&63;
    if(t==8||t==7||t==0x11){end(d);d->over=1;return;}              /* transmission release, disconnect */
    if(t!=1)return;
    uint32_t s=o[3]<<8|o[4],g=o[5]<<8|o[6];uint8_t cy=o[7]>>6,ef=(o[2]&7)==3&&d->mode==DV_NXDN96,gr=o[2]>>5<3;
    if(p->have&&p->src==s&&p->dst==g&&p->cipher==cy&&p->efr==ef)return;
    p->src=s;p->dst=g;p->cipher=cy;p->efr=ef;p->group=gr;p->have=1;emit(d,DV_EV_CALL,0);
}
static void octets(const uint8_t *b,int n,uint8_t *o){for(int i=0;i<n;i++){o[i]=0;for(int k=0;k<8;k++)o[i]=o[i]<<1|b[8*i+k];}}
void nxdn_piece(dv_rx *d,const uint8_t *q,const dv_job *j){
    nxdn_rx *p=&d->u.n;uint8_t b[96],o[10];
    if(j->flags&DV_LOST){end(d);p->last_voice=0;return;}
    if(j->flags&DV_FIRST){scr_init();p->vnext=0;p->have_lich=0;p->dead=0;d->frames++;}
    if(p->dead||j->upto<48)return;
    if(!p->have_lich){
        int l=0;for(int i=0;i<8;i++)l=l<<1|dib(q,10+i)>>1;
        p->have_lich=1;
        if((l>>7^l>>6^l>>5^l>>4^l)&1){if(p->last_voice)p->lich=p->last_voice;else{p->dead=1;return;}}
        else p->lich=l;
        int rf=p->lich>>6,fc=p->lich>>4&3;
        if(!rf||fc==1||fc==3){p->dead=1;p->last_voice=0;return;}   /* control channel, data, idle */
        p->last_voice=(p->lich>>2&3)==3?p->lich:0;
        if(!sacch(q,b)){
            d->ok+=d->ok<255;
            int st=b[0]<<1|b[1];p->ran=0;for(int i=2;i<8;i++)p->ran=p->ran<<1|b[i];
            if(fc==2){                                             /* a quarter of a 72-bit message */
                int k=3-st;if(!k)p->got=0;
                for(int i=0;i<18;i++){int a=18*k+i;uint8_t t=128>>(a&7);if(b[8+i])p->sa[a>>3]|=t;else p->sa[a>>3]&=~t;}
                p->got|=1<<k;if(p->got==15){message(d,p->sa);p->got=0;}
            }
        }else p->got=0;
    }
    int steal=p->lich>>2&3;                                        /* bit 1: first half is voice, bit 0: second half is voice */
    while(p->vnext<4&&j->upto>=84+36*p->vnext){
        int k=p->vnext,hv=k<2?steal>>1:steal&1;
        if(!hv){
            if(k&1&&!facch(q,96+72*(k-1),b)){octets(b,10,o);message(d,o);}
            p->vnext++;continue;
        }
        if(p->efr&&!(k&1)){if(j->upto<120+36*k)return;k++;p->vnext++;}
        p->vnext++;
        if(!p->have||p->cipher||j->bad>DV_BADLIM)continue;         /* silent until the call data says it is in the clear */
        uint8_t v[144];int n=p->efr?144:72,at=p->efr?96+72*(k-1):96+72*k;
        for(int i=0;i<n;i++)v[i]=bit(q,at+i);
        emit(d,DV_EV_VOICE,v);
    }
}
