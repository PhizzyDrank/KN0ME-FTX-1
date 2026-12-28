#include "dmr_rx.h"
#include <string.h>
#define VMASK 0xAAAAAAAAAAAAull                /* data sync = voice sync with every sign flipped */
static const uint64_t VS[4]={0x755FD7DF75F7ull,0x7F7D5DD57DFDull,0x5D577F7757FFull,0x7DFFD5F55D5Full}; /* BS, MS, direct TS1, TS2 */
static int pop64(uint64_t v){int c=0;while(v){v&=v-1;c++;}return c;}
static uint32_t rem(uint32_t v,uint32_t g,int deg,int top){for(int i=top;i>=deg;i--)if(v>>i&1)v^=g<<(i-deg);return v;}
static uint32_t par(uint32_t v){v^=v>>16;v^=v>>8;v^=v>>4;return 0x6996>>(v&15)&1;}
static uint32_t golay20(uint32_t d){uint32_t w=d<<11;w|=rem(w,0xC75,11,18);return w<<1|par(w);}
static uint32_t qr16(uint32_t d){uint32_t w=d<<8;w|=rem(w,0x139,8,14);return w<<1|par(w);}
static int nearest(uint32_t w,uint32_t(*enc)(uint32_t),int n,int max){
    int b=-1,bd=max+1;
    for(int i=0;i<n;i++){int x=pop64(w^enc(i));if(x<bd){bd=x;b=i;}}
    return b;
}
/* Hamming parity columns, in codeword order, derived from the generator x^4+x+1 */
static uint32_t ham_syn(const uint8_t *b,int st,int k){    /* k data bits then 4 parity bits */
    uint32_t w=0;for(int i=0;i<k;i++)w=w<<1|b[i*st];
    uint32_t p=rem(w<<4,0x13,4,k+3),q=0;for(int i=0;i<4;i++)q=q<<1|b[(k+i)*st];
    return p^q;
}
static int ham_fix(uint8_t *b,int st,int k){
    uint32_t s=ham_syn(b,st,k);if(!s)return 0;
    for(int i=0;i<4;i++)if(s==(8u>>i)){b[(k+i)*st]^=1;return 1;}
    for(int i=0;i<k;i++)if(rem(1u<<(k-1-i+4),0x13,4,k+3)==s){b[i*st]^=1;return 1;}
    return -1;
}
static uint8_t gm(uint8_t a,uint8_t b){uint8_t r=0;while(b){if(b&1)r^=a;a=a<<1^(a&128?0x1D:0);b>>=1;}return r;}
static int rs129(uint8_t *c){                              /* corrects one byte */
    uint8_t s[3]={0,0,0},a[3]={2,4,8};
    for(int j=0;j<3;j++)for(int i=0;i<12;i++)s[j]=gm(s[j],a[j])^c[i];
    if(!(s[0]|s[1]|s[2]))return 0;
    for(int p=0;p<12;p++){                                 /* error e at power p: s_j = e*a_j^p */
        uint8_t x=1;for(int i=0;i<p;i++)x=gm(x,2);
        for(int e=1;e<256;e++){uint8_t v=gm(e,x);if(v!=s[0])continue;
            if(gm(v,x)==s[1]&&gm(gm(v,x),x)==s[2]){c[11-p]^=e;return 1;}}
    }
    return -1;
}
static int bptc(const uint8_t *tx,uint8_t *out96){
    uint8_t m[196];for(int a=0;a<196;a++)m[a]=tx[a*181%196];
    for(int it=0;it<5;it++){int f=0;
        for(int c=0;c<15;c++)f|=ham_fix(m+1+c,15,9);
        for(int r=0;r<9;r++)f|=ham_fix(m+1+r*15,1,11);
        if(!f)break;}
    for(int r=0;r<9;r++)if(ham_syn(m+1+r*15,1,11))return -1;
    int k=0;for(int r=0;r<9;r++)for(int c=r?0:3;c<11;c++)out96[k++]=m[1+r*15+c];
    return 0;
}
static int emb_lc(const uint32_t *raw,uint8_t *lc9){
    uint8_t m[8][16],b[72];int k=0;
    for(int i=0;i<128;i++)m[i%8][i/8]=raw[i/32]>>(31-i%32)&1;
    for(int r=0;r<7;r++){ham_fix(m[r],1,11);if(ham_syn(m[r],1,11))return -1;}
    for(int c=0;c<16;c++){int x=0;for(int r=0;r<8;r++)x^=m[r][c];if(x&&c<11)return -1;}
    for(int r=0;r<7;r++)for(int c=0;c<(r<2?11:10);c++)b[k++]=m[r][c];
    int cs=0,sum=0;for(int r=2;r<7;r++)cs=cs<<1|m[r][10];
    memset(lc9,0,9);for(int i=0;i<72;i++)lc9[i/8]|=b[i]<<(7-i%8);
    for(int i=0;i<9;i++)sum+=lc9[i];
    return sum%31==cs?0:-1;
}
static void emit(dmr_rx *d,int k,int type,dmr_event *e){
    e->type=type;e->slot=k;
#ifndef __XTENSA__                                 /* the radio's glue.c reads the slot itself */
    const dmr_slot *s=&d->s[k];e->cc=s->cc;e->flco=s->flco;e->fid=s->fid;e->opts=s->opts;e->src=s->src;e->dst=s->dst;
#endif
    if(d->want_slots>>k&1)d->sink(d->ctx,e);
}
static void set_lc(dmr_rx *d,int k,const uint8_t *l){
    dmr_slot *s=&d->s[k];dmr_event e;
    uint32_t dst=l[3]<<16|l[4]<<8|l[5],src=l[6]<<16|l[7]<<8|l[8];
    if((l[0]&0x3F)!=0&&(l[0]&0x3F)!=3)return;              /* group or private voice only */
    if(s->have&&dst==s->dst&&src==s->src&&s->opts==l[2])return;
    s->have=1;s->flco=l[0]&0x3F;s->fid=l[1];s->opts=l[2];s->dst=dst;s->src=src;emit(d,k,DMR_EV_CALL,&e);
}
/* ---- control channels: who the system is, and the voice calls it assigns */
static void ident(dmr_trk *t,int type,uint32_t net,uint32_t site){t->type=type;t->net=net;t->site=site;t->known=1;}
static void syscode(dmr_trk *t,int type,uint32_t s){      /* 14 bits: how big the network is, then its number and the site's, split accordingly */
    static const uint8_t W[4]={3,5,8,10};int w=W[s>>12&3];ident(t,type,(s&0xFFF)>>w,s&((1u<<w)-1));
}
static void grant(dmr_trk *t,uint32_t tg,uint32_t src,int slot){      /* a call stays a second at least (33), and goes 3 s after its last mention (100) */
    if(!tg)return;
    if(tg!=t->tg){if(t->tg&&(uint16_t)(t->tick-t->since)<33)return;t->tg=tg;t->since=t->tick;}
    t->src=src;t->slot=slot;t->last=t->tick;
}
static void csbk(dmr_trk *t,const uint8_t *b){
    int op=b[0]&63,fid=b[1];uint32_t a=b[4]<<16|b[5]<<8|b[6],z=b[7]<<16|b[8]<<8|b[9],s=(b[5]<<8|b[6])>>2;
    if(fid==0){
        if(b[0]&64)return;                                 /* protected */
        if(op==25||op==40)syscode(t,t->type==TRK_CAPMAX||t->type==TRK_HYTERA?t->type:TRK_T3,s);
        else if(op==48||op==49||op==50||op==53){if(!t->type)t->type=TRK_T3;grant(t,a,z,b[3]>>3&1);}
    }else if(fid==6){
        if(t->type!=TRK_CON){t->type=TRK_CON;t->known=0;}
        if(op==3)grant(t,b[5]<<16|b[6]<<8|b[7],b[2]<<16|b[3]<<8|b[4],b[8]>>3&1);
    }else if(fid==16){
        if(op==25)syscode(t,TRK_CAPMAX,s);else if((op==59||op==62)&&t->type!=TRK_CAP){t->type=TRK_CAP;t->known=0;}
    }else if(fid==0x68||fid==8){
        if(op==25&&fid==0x68)syscode(t,TRK_HYTERA,s);else if((op==10||op==11)&&t->type!=TRK_XPT){t->type=TRK_XPT;t->known=0;}
    }
}
/* the short message in four pieces of 17 bits before four bursts: three Hamming (17,12) rows and one of column parity, read down the columns */
void dmr_rx_cach(dmr_rx *d,uint32_t c){
    static const uint8_t at[7]={0,4,8,12,14,18,22};dmr_trk *t=&d->trk;uint32_t h=0,p=0,R[4]={0,0,0,0};int w,j=0;
    for(int i=0;i<24;i++){uint32_t b=c>>(23-i)&1;if(j<7&&i==at[j]){h=h<<1|b;j++;}else p=p<<1|b;}
    for(w=0;w<16;w++)if(pop64((w<<3|rem(w<<3,11,3,6))^h)<=1)break;
    if(w==16){t->n=0;return;}
    w&=3;if(w==1)t->n=0;else if(!w||!t->n||t->n>3){t->n=0;return;}
    t->part[t->n++]=p;if(w!=2)return;
    w=t->n;t->n=0;if(w!=4)return;
    for(int i=0;i<68;i++)R[i&3]=R[i&3]<<1|(t->part[i/17]>>(16-i%17)&1);
    for(int r=0;r<3;r++){uint32_t s=rem(R[r],0x25,5,16);if(s){int i=0;while(i<17&&rem(1u<<i,0x25,5,16)!=s)i++;if(i==17)return;R[r]^=1u<<i;}}
    if(pop64(R[0]^R[1]^R[2]^R[3])>1)return;
    uint32_t l=(R[0]>>5)<<16|(R[1]>>5)<<4|R[2]>>13,crc=0;    /* 28 bits, then their CRC */
    for(int i=27;i>=0;i--){crc=crc<<1^(l>>i&1)<<8;if(crc&256)crc^=0x107;}
    if((crc&255)!=(R[2]>>5&255))return;
    int o=l>>24;uint32_t key=o<<24;
    if(o==2||o==3)key|=l>>10&0x3FFF;else if(o==9||o==10)key|=l>>4&0xFFFFF;else if(o==15)key|=l>>3&7;else if(o!=8)return;
    if(key!=t->key){t->key=key;return;}
    if(o==2||o==3)syscode(t,t->type==TRK_CAPMAX||t->type==TRK_HYTERA?t->type:TRK_T3,key&0x3FFF);
    else if(o==9||o==10)ident(t,TRK_CON,key>>8&0xFFF,key&255);
    else if(o==15)ident(t,TRK_CAP,0,key&7);
    else{t->type=TRK_XPT;t->known=0;}
}
void dmr_rx_burst(dmr_rx *d,int k,const uint8_t *q132){
    dmr_trk *t=&d->trk;t->tick+=d->s[!k].live?1:2;if(t->tg&&(uint16_t)(t->tick-t->last)>100)t->tg=0;
    dmr_slot *s=&d->s[k];uint8_t b[264];uint64_t sy=0;dmr_event e;
    for(int i=0;i<132;i++){int q=q132[i];b[2*i]=q>>1;b[2*i+1]=q&1;}
    for(int i=0;i<48;i++)sy=sy<<1|b[108+i];
    int kind=0;for(int i=0;i<4;i++){if(pop64(sy^VS[i])<=4)kind=1;if(pop64(sy^VS[i]^VMASK)<=4)kind=2;}
    if(kind==2){
        uint32_t w=0;for(int i=0;i<10;i++)w=w<<1|b[98+i];for(int i=0;i<10;i++)w=w<<1|b[156+i];
        int st=nearest(w,golay20,256,3);s->miss=0;s->idx=255;
        if(st<0)return;
        s->cc=st>>4;
        int t=st&15;if(t<1||t>4)return;                    /* voice header, terminator, control block, the first of several */
        uint8_t tx[196],i96[96],by[12]={0};
        memcpy(tx,b,98);memcpy(tx+98,b+166,98);
        if(bptc(tx,i96))return;
        for(int i=0;i<96;i++)by[i/8]|=i96[i]<<(7-i%8);
        if(t>2){
            uint32_t r=0;for(int i=0;i<80;i++){r=r<<1^(uint32_t)i96[i]<<16;if(r&0x10000)r^=0x11021;}
            if(((r^0xFFFF^(t==3?0xA5A5:0xAAAA))&0xFFFF)==(uint32_t)(by[10]<<8|by[11]))csbk(&d->trk,by);
            return;
        }
        for(int i=9;i<12;i++)by[i]^=t==1?0x96:0x99;
        if(rs129(by)<0)return;
        if(t==1)set_lc(d,k,by);else{if(s->have)emit(d,k,DMR_EV_END,&e);s->have=0;}
        return;
    }
    if(kind==1){s->idx=0;s->miss=0;s->got=0;}
    else{
        if(s->idx<5)s->idx++;else{s->idx=255;if(++s->miss>6){s->live=0;if(s->have)emit(d,k,DMR_EV_END,&e);s->have=0;}return;}
        uint32_t w=0;for(int i=0;i<8;i++)w=w<<1|b[108+i];for(int i=0;i<8;i++)w=w<<1|b[148+i];
        int em=nearest(w,qr16,128,2);
        if(em>=0){s->cc=em>>3;
            if(s->idx<=4){uint32_t v=0;for(int i=0;i<32;i++)v=v<<1|b[116+i];s->emb[s->idx-1]=v;s->got|=1<<(s->idx-1);}
            if(s->idx==4&&s->got==15){uint8_t l[9];if(!emb_lc(s->emb,l))set_lc(d,k,l);}
        }else return;                            /* unreadable burst: skip its voice, so a lost signal ends quickly */
    }
    if(!s->have)return; /* silent until call data is known */
    if(s->opts&0x40)return;                                /* encrypted: stay silent */
    memcpy(e.frame[0],b,72);memcpy(e.frame[1],b+72,36);memcpy(e.frame[1]+36,b+156,36);memcpy(e.frame[2],b+192,72);
    emit(d,k,DMR_EV_VOICE,&e);
}
void dmr_rx_init(dmr_rx *d,uint8_t slots,dmr_sink sink,void *ctx){
    d->want_slots=slots;d->sink=sink;d->ctx=ctx;d->s[0].idx=d->s[1].idx=255;
}
void dmr_rx_open(dmr_rx *d,int k){
    if(d->s[k].live||!d->s[!k].live)memset(&d->trk,0,sizeof d->trk);      /* another signal */
    memset(&d->s[k],0,sizeof(dmr_slot));d->s[k].idx=255;d->s[k].live=1;d->s[k].cc=255;}
int dmr_cach_slot(const uint8_t *q12){                     /* 0/1, or -1 if unreadable */
    static const uint8_t at[7]={0,4,8,12,14,18,22};uint32_t t=0;
    for(int j=0;j<7;j++){int z=q12[at[j]/2];t=t<<1|(at[j]&1?z&1:z>>1);}
    for(int w=0;w<16;w++){uint32_t cw=w<<3|rem(w<<3,11,3,6);if(pop64(cw^t)<=1)return w>>2&1;}
    return -1;
}
