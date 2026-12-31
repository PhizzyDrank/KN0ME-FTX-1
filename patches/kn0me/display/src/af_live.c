/* The audio picture as soon as it is here.
 * The IF DSP sends 8,800 bytes in 47 ms, DMA channel 4 puts them in one of two buffers; the audio picture is the first 800.  Yaesu waited for the end
 * and then took the picture out of the other buffer, the one of the time before: some 90 ms old before anything was drawn.  Now every turn of the main
 * loop takes what has come so far, and the interrupt at the end the buffer that has just been filled.  A DSP file with patches/kn0me/dv/dsp/af.c puts a
 * second, newer picture in the middle of the frame, with a mark; without the mark there is one.  The sound for the SD recorder is not touched. */
#include "stock.h"

#define ACODE  __attribute__((section(".light.text"), noinline))
#define FIRST  ((volatile u8 *)0x607C4010)         /* 1: the DMA fills the first buffer; his interrupt turns it over */
#define CRDA   (*(volatile u32 *)0xE820011C)       /* where the DMA writes now */
#define AF     ((u8 *)0x6092478C)                  /* his audio picture object: +0x900 the two spectra (200 bytes each), the wave */
#define his_take ((void (*)(const u8 *))0x60423224)         /* 800 bytes into it, with his conditions */
#define FRAME_N 8800u
#define AT      4400u                              /* af.c's place */
#define BEHIND  32u                                /* bytes the DMA may still hold */

static u8 seen __attribute__((section(".light.data"))) = 255;

ACODE static void take(const u8 *b, u32 n)
{
    const u8 *t = b + AT;
    his_take(b);
    if (n < AT + 400 + BEHIND || t[0] != 0xA5 || t[1] != 0x5A || t[200] != 0x5A || t[201] != 0xA5) return;
    if (b[0] != 1 || AF[0xC20] || AF[0xC21] || *(volatile u8 *)0x607C07D9 || *(volatile u16 *)0x607C4FF4 & 0x400) return;      /* his conditions (0xC04E0) */
    const u32 *s = (const u32 *)t; u32 *d = (u32 *)(AF + 0x900);
    for (int i = 0; i < 100; i++) d[i] = i == 0 || i == 50 ? s[i] | 0xFFFF : s[i];
}

/* the main loop, before it draws (hook_flip.S) */
ACODE void chaotic_af_turn(void)
{
    for (int k = 0; k < 2; k++) {                  /* again when the frame ended meanwhile: the interrupt had the newer one */
        u8 f = *FIRST;
        const u8 *b = (const u8 *)(f ? 0x603AB800 : 0x603ADA60);
        u32 n = CRDA - (u32)b, id = (u32)f << 1 | (n >= AT + 400 + BEHIND);
        if (n > FRAME_N || n < 800 + BEHIND || id == seen) return;
        seen = (u8)id;
        take(b, n);
        if (*FIRST == f) return;
    }
}

/* in place of his bl 0x23224 in the interrupt at a frame's end (0x450C8), before it turns FIRST over */
ACODE void chaotic_af_end(void)
{
    seen = 255;
    take((const u8 *)(*FIRST ? 0x603AB800 : 0x603ADA60), FRAME_N);
}
