/* Joins the DMR, NXDN and P25 decoders to Yaesu's DSP program (IFDSP V01-10), one mode at a time per receiver.
 * Every stock address used is listed here. Three hooks are in ../../dmr/dsp/hook.S, the fourth is lev_hook below. */
#include "../../dmr/dmr-rx/dmr_rx.h"
#include "../rx/dv.h"
#include "../../dmr/dmr-rx/level.h"
#include "../level/leveler.h"
#ifdef DV_TEST
#include "../test/auto_mac.h"                       /* the same code on the Mac: test/auto_test.py */
#else
#define FN(a,t) ((t)(a))
#define IS_RX(k,h) ((h)==*(volatile uint32_t*)(RX_STATE+176*(k)+24))
#define RX_STATE   0x24BCE0u                       /* demodulator state, 176 bytes per receiver; +24 = its pulse filter */
#define QUEUE_POST FN(0x223EA8u,void(*)(uint32_t)) /* interrupt-side post to the frame task */
#define VOICE_DEC  FN(0x21CE40u,int(*)(const void*,const uint16_t*,uint32_t,void*,int16_t*,uint32_t,uint32_t*))
#define SPEECH_PUT FN(0x229DBCu,void(*)(uint32_t,const int16_t*)) /* 160 samples at 8 kHz into the receiver's speech ring */
/* DSP register r lives at 0x20070000 + 2r; the ARM side clears them all at boot. 0x0D50 (second receiver 0x1D50) is used by nobody.
 * A menu item in MAIN can write 0xD500 | slots << 4 | mode there. Anything without the 0xD5 leaves the build's own setting. */
#define MODE_REG(k) (*(volatile uint16_t*)(0x20070000u+2*(0x0D50u+0x1000u*(k))))
/* Bits 6 and 7 of the same word (always 0x0D50's): LEVEL for the first and the second receiver. */
/* What is being heard goes out in the registers after it, for MAIN to read:
 * +1 mode (5 = Fusion) << 13 | encrypted << 12 | id (DMR: slot 1 or 2 << 4 | colour code; slot 0 = no call | kind of trunked system (dmr_rx.h, TRK_) << 6 | 1 << 9: the called id is 0x80000000 | site << 16 | network, NXDN: RAN, P25: NAC); 0 = nothing.  +2, +3 called id, low and high half.  +15, +16 caller's.
 * +6: 0x8000 | how far the symbols are from where they belong, 0 = not measured; +7 .. +14: how often each level came (level.h) */
#define REPORT(k) ((volatile uint16_t*)(0x20070000u+2*(0x0D50u+0x1000u*(k))))
#define FUS_LOCKED(k) (*(volatile uint16_t*)(0x27AEE2u+28*(k))==1)  /* Yaesu's search for Fusion's sync, 28 bytes per receiver, +2: 1 = in sync */
#endif
#define DMR_MSG 0x444u
#define FUSION (5u<<13)
#ifndef DV_SETTING
#error "DV_SETTING: slots << 4 | mode"
#endif
/* slot: DMR slot playing, 255 free.  cur: what was asked for; run: the decoder at work, which AUTO changes; busy: the task is in it.
 * fus: audio blocks until Fusion counts as gone */
typedef struct { uint8_t slot, idle, fresh, ch, cur, asked, run, scc, sure; volatile uint8_t busy; uint16_t wait, quiet, fus; lvl lv; dv_scan scan;
    union { struct { dmr_fe fe; dmr_rx rx; } dmr; struct { uint8_t pad[sizeof(int16_t)*DV_RAW-__builtin_offsetof(dv_fe,bx)]; dv_fe fe; dv_rx rx; } dv; } u; } rx_t;
/* dv_lock copies the newest raw samples out of dmr.fe.y before it clears anything: their new place must be behind that ring */
_Static_assert(__builtin_offsetof(rx_t,u.dv.fe.bx)-__builtin_offsetof(rx_t,u)>=sizeof(int16_t)*DV_RAW&&FE_RING==DV_RAW,"raw ring overlaps");
static rx_t rx[2];
int16_t dmr_pcm[64];                               /* filter samples on their way to the front end */
int16_t dmr_raw[64];                               /* the same 32 samples before that filter, x 4096: P25 picked by hand (control channels, CQPSK) */
#ifdef DV_PROBE                                    /* a test build (build_dsp.py --probe): what each link of the chain does, instead of the caller's id */
static struct { uint8_t voice, ok; uint16_t top, n; } pb[2];
#define PROBE(x) x
#else
#define PROBE(x)
#endif
static uint32_t ready __attribute__((section(".data"))) = 0;   /* .data is copied at boot; .bss is not cleared by anyone */
extern uint32_t block_bss[],block_bss_end[];       /* from block.ld */
#define BARRIER() __asm__ volatile("":::"memory")

static int wanted(int k){
    uint32_t v=MODE_REG(k);if(v>>8!=0xD5)v=MODE_REG(0);if(v>>8!=0xD5)v=DV_SETTING;
    v&=0x3F;return (v&15)>DV_AUTO?DV_OFF:(int)v;
}
static void play(rx_t *r,int mode,int n,const uint8_t *b){
    uint8_t hdr[8]={mode,r->ch,r->fresh,0,0,0,0,0},st[8];uint16_t bits[144];int16_t speech[160];
    for(int i=0;i<n;i++)bits[i]=b[i];
    PROBE(pb[r->ch].voice++;)
    if(VOICE_DEC(hdr,bits,2*n,st,speech,sizeof speech,0)){SPEECH_PUT(r->ch,speech);r->fresh=0;PROBE(pb[r->ch].ok++;)}
}
static void dmr_ev(void *c,const dmr_event *e){
    rx_t *r=c;
    if(e->type==DMR_EV_END){if(r->slot==e->slot)r->slot=255;return;}
    if(e->type!=DMR_EV_VOICE)return;
    if(r->slot!=e->slot){
        if(r->slot!=255&&++r->idle<12)return;      /* the other slot is being heard; free it after 12 bursts without voice */
        r->slot=e->slot;r->fresh=1;
    }
    r->idle=0;for(int f=0;f<3;f++)play(r,1,72,e->frame[f]);
}
static void dv_ev(void *c,const dv_event *e){
    rx_t *r=c;
    if(e->type==DV_EV_CALL){if(!r->slot)r->fresh=1;r->slot=1;}
    else if(e->type==DV_EV_END)r->slot=0;
    else play(r,e->half?1:2,e->half?72:144,e->bits);
}
/* AUTO, sample side: DMR listens, and beside it the search for the other syncs, which takes over in the interrupt that finds one */
static int auto_block(rx_t *r,const int16_t *x,int n){
    int q=0;
    for(;n>0;x+=8,n-=8){
        if(r->run!=DV_DMR){
            dv_fe *f=&r->u.dv.fe;const dv_rx *d=&r->u.dv.rx;
            q+=dv_fe_block(f,x,n);
            if(f->active&&(d->ok||d->frames<4))r->quiet=0;
            else if((r->quiet+=1)>300||f->active){r->quiet=0;r->cur=254;}    /* 100 ms without a sync, or never a good frame: search again */
            return q;
        }
        dmr_fe *f=&r->u.dmr.fe;q+=dmr_fe_block(f,x,8);
        if((f->t[0].live&&f->t[0].miss<2)||(f->t[1].live&&f->t[1].miss<2)||r->busy||f->jr!=f->jw)continue;
        int m=dv_scan_block(&r->scan,f->y,f->n,8,f->sr);
        if(m){dv_lock(&r->u.dv.fe,m,&r->scan,f->y,f->n);dv_rx_init(&r->u.dv.rx,m,dv_ev,r);r->slot=0;r->fresh=1;r->run=m;}
    }
    return q;
}
static int heard(const rx_t *r){return r->run==DV_DMR?r->u.dmr.fe.t[0].live|r->u.dmr.fe.t[1].live:r->u.dv.fe.active;}
static void report(rx_t *r){
    uint32_t v=0,dst=0,src=0;
    if(heard(r)){
        if(r->run==DV_DMR){
            int k=r->slot;if(k>1)k=r->u.dmr.rx.s[1].have||!r->u.dmr.fe.t[0].live;
            const dmr_slot *s=&r->u.dmr.rx.s[k];
            if(s->cc<16){if(s->cc!=r->scc){r->scc=s->cc;r->sure=0;}else if(r->sure<3)r->sure++;}
            const dmr_trk *t=&r->u.dmr.rx.trk;
            if(s->have||r->sure==3){
                v=1u<<13|(s->have?k+1:0)<<4|r->scc|(uint32_t)t->type<<6;
                if(s->have){v|=(s->opts&0x40)<<6;dst=s->dst;src=s->src;}
                else if(t->tg){v|=(t->slot+1)<<4;dst=t->tg;src=t->src;}              /* a call its control channel just assigned */
                else if(t->known){v|=1u<<9;dst=0x80000000u|(uint32_t)t->site<<16|t->net;}
            }
        }else{
            const dv_rx *d=&r->u.dv.rx;
            if(d->ok>1){
                if(r->run==DV_P25){v=d->u.p.nac|(d->u.p.clear==2)<<12;if(d->u.p.ctl){v=d->u.p.nac|(d->u.p.tg&&d->u.p.genc)<<12;dst=d->u.p.tg;src=dst?d->u.p.gsrc:d->u.p.sys;}else if(d->u.p.in_call)dst=d->u.p.dst,src=d->u.p.src;}
                else{v=d->u.n.ran|(d->u.n.have&&d->u.n.cipher)<<12;if(d->u.n.have)dst=d->u.n.dst,src=d->u.n.src;}
                v|=(uint32_t)r->run<<13;
            }
        }
    }
    if(!v&&r->fus)return;                          /* Fusion's */
    volatile uint16_t *o=REPORT(r-rx);o[2]=dst;o[3]=dst>>16;o[15]=src;o[16]=src>>16;o[1]=v;if(!v)o[6]=0;
}
/* sample side: audio interrupt. A new mode is set up by the task, never here. */
void dmr_samples(uint32_t filter,int n){
    if(!ready){
        for(uint32_t *p=block_bss;p<block_bss_end;)*p++=0;   /* all of it: the decoders have statics of their own */
        for(int k=0;k<2;k++)rx[k].ch=k,rx[k].lv.out=REPORT(k)+6;
        ready=1;
    }
    for(int k=0;k<2;k++)if(IS_RX(k,filter)){
        rx_t *r=&rx[k];int w=wanted(k),q=0;
        if(r->fus&&!--r->fus&&REPORT(k)[1]==FUSION)REPORT(k)[1]=REPORT(k)[6]=0;
        if(w!=r->cur){if(!r->wait--){r->wait=255;r->asked=1;QUEUE_POST(DMR_MSG);}return;}   /* ask again now and then */
        if(!(w&15))return;
#ifdef DV_PROBE
        {   /* REPORT + 4: top level of the last 43 ms / 128, syncs; + 5: voice frames asked of the codec, frames it gave */
            for(int i=0;i<n;i+=8){int v=dmr_pcm[i];if(v<0)v=-v;if(v>pb[k].top)pb[k].top=v;}
            if(!(++pb[k].n&127)){REPORT(k)[4]=(pb[k].top>>7)<<8|(uint8_t)(r->run==DV_DMR?r->u.dmr.fe.syncs:r->u.dv.rx.frames);REPORT(k)[5]=pb[k].voice<<8|pb[k].ok;pb[k].top=0;}
        }
#endif
        lvl_now=&r->lv;
        if((w&15)==DV_AUTO)q=auto_block(r,dmr_pcm,n);
        else if(r->run==DV_DMR)q=dmr_fe_block(&r->u.dmr.fe,dmr_pcm,n);else q=dv_fe_block(&r->u.dv.fe,r->u.dv.fe.raw?dmr_raw:dmr_pcm,n);
        if(!heard(r)&&!r->fus)REPORT(k)[1]=0;
        if(q)QUEUE_POST(DMR_MSG);
        return;
    }
}
/* every Fusion symbol (outer level 0.3) just after Yaesu's own routine took it, in the same interrupt, whatever the mode: the panel measures it too.
 * He only tells that the sync is found; that it is lost, or that no symbols come any more, shows 85 ms later (fus) */
void fus_symbol(uint32_t k,int32_t w){
    rx_t *r=&rx[k];volatile uint16_t *o=REPORT(k);
    if(!ready||!FUS_LOCKED(k)||((r->cur&15)&&heard(r)))return;
    if(o[1]!=FUSION){o[2]=o[3]=o[6]=o[15]=o[16]=0;o[1]=FUSION;}
    r->fus=255;lvl_now=&r->lv;lvl_add(w,4915);
}
/* task side: Yaesu's frame task */
void dmr_task(void){
    for(int k=0;k<2;k++){
        rx_t *r=&rx[k];int w=wanted(k);
        if(r->asked){
            r->asked=0;
            if(w!=r->cur){
                r->cur=255;BARRIER();              /* the sample side keeps out from here */
                for(uint32_t *p=(uint32_t*)&r->scan;p<(uint32_t*)(r+1);)*p++=0;
                r->idle=0;r->fresh=1;r->wait=0;r->quiet=0;r->sure=0;r->run=(w&15)==DV_AUTO?DV_DMR:w&15;REPORT(k)[1]=0;
                if(r->run==DV_DMR){r->slot=255;dmr_rx_init(&r->u.dmr.rx,w>>4?w>>4:3,dmr_ev,r);}
                else if(r->run){r->slot=0;dv_fe_init(&r->u.dv.fe,r->run);dv_rx_init(&r->u.dv.rx,r->run,dv_ev,r);}
                BARRIER();r->cur=w;
            }
            continue;
        }
        if(r->cur==255||!(r->cur&15))continue;
        r->busy=1;BARRIER();                       /* from here on AUTO does not change the decoder */
        if(r->run==DV_DMR)dmr_fe_work(&r->u.dmr.fe,&r->u.dmr.rx);else dv_work(&r->u.dv.fe,&r->u.dv.rx);
        report(r);BARRIER();r->busy=0;
    }
}
#ifndef DV_TEST
/* LEVEL (../level). 0x2223AE: stock `call8 0x22DF2C` (receiver + 1, in, out: his limiter), last in each receiver's own 12 kHz chain, after DNR and
 * before the mix, the volume, USB and the audio windows. Both buffers are the same one there. */
#define LIMITER    FN(0x22DF2Cu,void(*)(uint32_t,uint32_t*,uint32_t*))
#define DEMOD(k)   (*(volatile uint16_t*)(0x2A09C8u+2*(k)))         /* 9 FM, 10 C4FM */
#define MUTE       (*(volatile uint16_t*)0x20070020u)              /* register 0x0010, MAIN's: bit 4 the first receiver, bit 5 the second */
static lev_t lev[2] __attribute__((section(".data"))) = {{0,0,0,0,0}};   /* boot copies it: in FM alone nothing ever clears .bss */
void lev_hook(uint32_t n,uint32_t *in,uint32_t *out){
    uint32_t k=n-1,v=MODE_REG(0),m=DEMOD(k);
    lev_block(&lev[k],in,v>>8!=0xD5||!(v>>(6+k)&1)?0:m==9?LEV_FM:m==10?LEV_C4FM:0,MUTE>>(4+k)&1);
    LIMITER(n,in,out);
}
/* AGC in WIDGET: how far the AGC has the gain down now, in the status frame that goes to MAIN every 20 ms.  0x21BA49: stock
 * `call8 0x21B8CC` fills its 20 bytes; byte 13 is always 0 there.  Ours: receiver << 7 | steps of 1.5 dB + 1, the receivers in turn; 0 = an older DSP file.
 * Yaesu's AGC (0x221F28) keeps 88 bytes per receiver: +40 the most gain it may give, +48 what it gives, both dB as floats, 96000 times a second.
 * Register 0x67 is RF GAIN, half dB below 255, already in +40; 0x62 is 0 with AGC OFF: the gain stands at +40 then. */
#define STATUS     FN(0x21B8CCu,void(*)(uint8_t*))
#define AGC(k,o)   (*(volatile uint32_t*)(0x25B610u+88*(k)+(o)))
#define DSP_REG(r) (*(volatile uint16_t*)(0x20070000u+2*(r)))
static int sixteenths(uint32_t f){                 /* a float's bits -> 16 times its value; no float code here: the compiler has none for this core */
    int e=(int)(f>>23&255)-127+4,m=(int)(f&0x7FFFFF)|0x800000,v=e<0?0:e>14?0x7FFF:m>>(23-e);
    return f>>31?-v:v;
}
void agc_hook(uint8_t *s){
    static uint32_t turn __attribute__((section(".data")))=0;
    uint32_t k=turn^=1,r=k<<12;int d;
    STATUS(s);
    d=(255-(DSP_REG(0x67+r)&255))*8;
    if(DSP_REG(0x62+r))d+=sixteenths(AGC(k,40))-sixteenths(AGC(k,48));
    d=d<0?0:(d+12)/24;if(d>126)d=126;
    s[13]=k<<7|(d+1);
}
#endif
