/* A card that stops answering no longer stops the radio.  Yaesu's card code waits in loops of up to
 * 0x900000 turns and never lets another task run: the picture stood, touch and keys were dead.  A wait is his for the first 10-20 ms, longer than
 * a card in order takes for all but a slow write; after that the task sleeps between two looks, and after LIMIT it is over, with his own error.
 * Sent here by tools/redesign.py (CALLS): his card check (0x681C0), once a turn in the waits for a command's turn (0x681D4) and for an answer
 * (0x68344), and the ends of a sector's DMA (0x67ED0 in, 0x67F44 out). */
#include "stock.h"
#define T5       __attribute__((section(".text5"), noinline))
#define rest     ((int (*)(int))0x604797C8)              /* the kernel's delay; returns at once where a task may not sleep */
#define no_card  ((int (*)(void))0x604681C0)             /* 0: still in */
#define GRACE    2                                       /* ticks of 10 ms */
#define LIMIT    200
#define DMA_END  20                                      /* it ends within microseconds of the last byte, or the byte never came */
static u32 began;

T5 static int over(int turn, u32 limit)
{
    if (!turn) began = TICK;
    u32 t = TICK - began;
    if (t >= limit) return 1;
    if (t >= GRACE) rest(1);
    return 0;
}
T5 int chaotic_sd_turn(int turn) { int e = no_card(); return e ? e : over(turn, LIMIT) ? -1 : 0; }

/* channel registers: 9 status (bit 0 on, bit 2 at work), 10 control (bit 1 off, bit 3 reset, as his) */
T5 static void dma_end(volatile u32 *ch)
{
    for (int i = 0; ch[9] & 5; i++) if (i >= 0x900000 || over(i, DMA_END)) { ch[10] |= 2; break; }
    ch[10] |= 8;
}
T5 void chaotic_sd_in(void)  { dma_end((volatile u32 *)0xE8200000); }
T5 void chaotic_sd_out(void) { dma_end((volatile u32 *)0xE8200040); }
