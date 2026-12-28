/* Joins the DMR decoder to Yaesu's DSP program (IFDSP V01-10). Every stock address used is listed here. */
#include "../dmr-rx/dmr_rx.h"
#define FN(a,t) ((t)(a))
#define RX_STATE   0x24BCE0u                       /* demodulator state, 176 bytes per receiver; +24 = its pulse filter */
#define QUEUE_POST FN(0x223EA8u,void(*)(uint32_t)) /* interrupt-side post to the frame task */
#define VOICE_DEC  FN(0x21CE40u,int(*)(const void*,const uint16_t*,uint32_t,void*,int16_t*,uint32_t,uint32_t*))
#define SPEECH_PUT FN(0x229DBCu,void(*)(uint32_t,const int16_t*)) /* 160 samples at 8 kHz into the receiver's speech ring */
#define DMR_MSG 0x444u
#ifndef DMR_SLOTS
#define DMR_SLOTS 3                                /* bit 0 = slot 1, bit 1 = slot 2; with both, the first to talk is heard */
#endif
typedef struct { dmr_fe fe; dmr_rx rx; uint8_t slot, idle, fresh, ch; } rx_t;    /* slot: 0/1 playing, 255 free */
static rx_t rx[2];
int16_t dmr_pcm[128];                              /* filter samples on their way to the front end */
static int16_t speech[160];
static uint32_t ready __attribute__((section(".data"))) = 0;   /* .data is copied at boot; .bss is not cleared by anyone */
extern uint32_t block_bss[],block_bss_end[];       /* from block.ld */

static void voice(rx_t *r,const dmr_event *e){
    for(int f=0;f<3;f++){
        uint8_t hdr[8]={1,r->ch,r->fresh,0,0,0,0,0},st[8];uint16_t bits[72];
        for(int i=0;i<72;i++)bits[i]=e->frame[f][i];
        if(VOICE_DEC(hdr,bits,sizeof bits,st,speech,sizeof speech,0)){SPEECH_PUT(r->ch,speech);r->fresh=0;}
    }
}
static void event(void *c,const dmr_event *e){
    rx_t *r=c;
    if(e->type==DMR_EV_END){if(r->slot==e->slot)r->slot=255;return;}
    if(e->type!=DMR_EV_VOICE)return;
    if(r->slot!=e->slot){
        if(r->slot!=255&&++r->idle<12)return;      /* the other slot is being heard; free it after 12 bursts without voice */
        r->slot=e->slot;r->fresh=1;
    }
    r->idle=0;voice(r,e);
}
/* sample side: audio interrupt */
void dmr_samples(uint32_t filter,int n){
    if(!ready){
        for(uint32_t *p=block_bss;p<block_bss_end;)*p++=0;   /* all of it: the decoder has statics of its own */
        for(int k=0;k<2;k++){rx[k].ch=k;rx[k].slot=255;dmr_rx_init(&rx[k].rx,DMR_SLOTS,event,&rx[k]);}
        ready=1;
    }
    for(int k=0;k<2;k++)if(filter==*(volatile uint32_t*)(RX_STATE+176*k+24)){
        if(dmr_fe_block(&rx[k].fe,dmr_pcm,n))QUEUE_POST(DMR_MSG);
        return;
    }
}
/* task side: Yaesu's frame task */
void dmr_task(void){for(int k=0;k<2;k++)dmr_fe_work(&rx[k].fe,&rx[k].rx);}
