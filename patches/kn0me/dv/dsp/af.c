/* The audio picture twice as often.
 * Yaesu's window task (0x22DA64) takes 288 samples of 96 kHz audio every 3 ms, keeps every ninth (10,667 a second), and makes a spectrum of 512 of
 * them: one each 48 ms.  It leaves in the first 800 bytes of a frame of 8,800 to DISPLAY, which at 1.5 Mbit/s takes 47 ms: no room for more frames.
 * But each frame's two audio blocks (for the SD recorder: a count, up to 1,998 samples) are padding (0xF0) behind the 768 samples 48 ms bring.  So
 * 18 ms after a spectrum, one of the newest 512 samples is made with his own routine and put into that padding, which leaves at 23.5 ms.  Too late, or no
 * room: DISPLAY finds no mark and shows one picture a frame, as before.  Any other DISPLAY never looks there. */
#include <stdint.h>
#define APPEND ((int(*)(uint32_t,const uint32_t*))0x22DDD4u)      /* (receiver, 32 samples) into its queue; 0 = no room */
#define FFT    ((int(*)(uint32_t,const uint32_t*))0x22CB38u)      /* (receiver, 128 samples): 1 = a spectrum is finished */
#define ST(k)  ((volatile uint16_t*)(0x298E00u+16*(k)))           /* +2 (halfwords) kind: 1 = 512 samples; +4 blocks of 128 it holds */
#define SPEC   ((const uint32_t*)0x298E20u)                       /* the finished spectra, 200 bytes a receiver */
#define TX     0x200607E0u                                        /* the frame to DISPLAY */
#define AT     4400u                                              /* our place in it, 400 bytes: the end of the first audio block (800-4799) */
#define FAR    __attribute__((section(".far")))                   /* his calls reach 512 KB back: block.ld */
static uint32_t ring[2][16][32];                                  /* the newest 512 samples of each receiver */
static struct { uint8_t at,full,since; } q[2] __attribute__((section(".data")))={{0,0,0}};
static uint8_t age __attribute__((section(".data")))=255;         /* pieces of 3 ms since MAIN's last spectrum; 255: none yet, or this one is done */
static uint32_t block[128],out[100];

FAR static void feed(uint32_t k,uint32_t back){                   /* the 128 samples that end `back` pieces ago */
    for(uint32_t i=0;i<4;i++){const uint32_t *s=ring[k][(q[k].at-back-4+i)&15];for(int j=0;j<32;j++)block[32*i+j]=s[j];}
    FFT(k,block);
}
FAR static void extra(uint32_t k){
    volatile uint16_t *s=ST(k);uint32_t n=s[4];
    if(s[2]!=1||n>3||q[k].full<16||q[k].since>3)return;           /* another kind of spectrum, or just changed: his last one stays */
    s[4]=0;for(int i=3;i>=0;i--)feed(k,4*i);                      /* one of the newest 512 */
    for(uint32_t i=n;i>0;i--)feed(k,4*(i-1)+q[k].since);          /* and what he had collected for the next, again */
}
FAR static void second(void){
    if(*(volatile uint16_t*)(TX+800)>1790)return;                 /* the audio needs the room (after a pause) */
    extra(1);extra(0);
    for(int i=0;i<100;i++)out[i]=SPEC[i];
    out[0]=(out[0]&0xFFFF0000u)|0x5AA5;out[50]=(out[50]&0xFFFF0000u)|0xA55A;      /* DISPLAY never shows the first two of 200 */
    for(int i=99;i>=0;i--)((volatile uint32_t*)(TX+AT))[i]=out[i];               /* the mark last: seen there, all of it was in time */
}
FAR int af_append(uint32_t k,const uint32_t *x){                  /* 0x22DAF9 (SUB, first), 0x22DB80 (MAIN) */
    int r=APPEND(k,x);k&=1;
    if(!r)return r;
    for(int j=0;j<32;j++)ring[k][q[k].at][j]=x[j];
    q[k].at=(q[k].at+1)&15;if(q[k].full<16)q[k].full++;
    q[k].since++;
    if(!k&&age<6&&++age==6){age=255;second();}
    return r;
}
FAR int af_fft(uint32_t k,const uint32_t *x){                     /* 0x22DC3F (SUB), 0x22DBD5 (MAIN, whose spectrum sends the frame) */
    int r=FFT(k,x);k&=1;q[k].since=0;
    if(!k&&r)age=ST(0)[2]==1?0:255;
    return r;
}
