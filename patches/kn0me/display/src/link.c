/* The line to MAIN, made to survive what a wire can do.  Yaesu's V0110 and SQ9PD V5
 * have every one of these.
 * - a byte with a framing error, or an overrun: his receive task (0xC9904) returned, for good.  The picture stood and every key was dead
 * - a byte lost or one too many: frames carry no start mark, only a length by their first byte, and his wait for the rest is longer than
 *   MAIN's pause between two frames, so every frame after it was refused, for good
 * - a release given up after four tries: MAIN held the key down
 * - two tasks in his send routine at once: a report could be parked just after the parked ones had been looked at, and stay there */
#include "stock.h"

#define T5          __attribute__((section(".text5"), noinline))
#define LINK        ((volatile u8 *)0x607C02B8)          /* 5 waiting for an answer, 7 tries */
#define SENT        ((const volatile u8 *)0x608A9460)    /* what it waits for the answer to, its command first */
#define rx_byte     ((int (*)(int port, void *to, int ms))0x6041C834)       /* 0, 6 a byte; -50 none in time; 2-5 an error on the line */
#define sem_make    ((int (*)(const void *how, const char *name))0x60477418)
#define sem_take    ((int (*)(int id, int ms))0x6047BE8C)
#define sem_give    ((int (*)(int id))0x6047A4C8)
#define task_id     ((int (*)(void))0x604775CC)
#define SEM_HOW     ((const void *)0x604D12B4)           /* how he makes the one at LINK + 36 */

u8 chaotic_rx_lost;                      /* the receiver has lost its place: a frame was refused, or the line reported an error */
static u8 rounds, owner, depth;
static int sem;

/* Bytes away until the line is quiet: the next one starts a frame.  A byte lasts 87 us, MAIN's shortest pause 3 ms */
T5 void chaotic_rx_drain(void)
{
    u8 junk[4];
    chaotic_rx_lost = 0;
    for (int i = 0; i < 1200; i++) if (rx_byte(0, junk, 2) == -50) break;
}

/* Four times no answer, or refused: 1 = once more.  Only for a release (E0 00): a lost press is one press, a lost release a key held down */
T5 int chaotic_link_keep(void)
{
    if (SENT[0] == 0xE0 && SENT[1] == 0 && rounds < 25) { rounds++; LINK[7] = 0; return 1; }
    rounds = 0; return 0;
}
T5 void chaotic_link_fresh(void) { rounds = 0; }

T5 void chaotic_link_init(int his) { sem_give(his); sem = sem_make(SEM_HOW, "chaotic_link"); if (sem > 0) sem_give(sem); else sem = 0; }
/* One task at a time.  Never for ever: after 200 ms it goes on without, as stock */
T5 int chaotic_link_lock(void)
{
    int me = task_id();
    if (!sem || me <= 0) return 0;
    if (owner == me) { depth++; return 1; }
    if (sem_take(sem, 200)) return 0;
    owner = (u8)me; depth = 1; return 1;
}
T5 void chaotic_link_unlock(int had) { if (had && !--depth) { owner = 0; sem_give(sem); } }
