/* DMR receive layer: symbols in, vocoder frames and call data out.
 * Design prototype. No heap, no floats beyond the input, no OS calls. */
#ifndef DMR_RX_H
#define DMR_RX_H
#include <stdint.h>
enum { DMR_EV_VOICE=1, DMR_EV_CALL=2, DMR_EV_END=3 };
typedef struct {
    uint8_t  type, slot, cc, flco, fid, opts;  /* slot 0/1; opts bit 6 = encrypted. All but type, slot and frame: on the Mac only, for the tests */
    uint32_t src, dst;
    uint8_t  frame[3][72];                     /* DMR_EV_VOICE: one bit per byte, vocoder order */
} dmr_event;
typedef void (*dmr_sink)(void *ctx, const dmr_event *ev);
typedef struct {
    uint32_t end;                              /* symbol count at which the next burst ends */
    uint8_t  live, idx, miss, got, cc, have;   /* idx: 0=A..5=F, 255=not in voice */
    uint32_t emb[4];
    uint8_t  flco, fid, opts; uint32_t src, dst;
} dmr_slot;
/* a trunked system's control channel (ETSI TS 102 361-4; the makers' own messages as open decoders read them) */
enum { TRK_NONE, TRK_T3, TRK_CON, TRK_CAP, TRK_CAPMAX, TRK_HYTERA, TRK_XPT };
typedef struct {
    uint8_t  type, known, slot, n;             /* known: net and site are; slot: the call's, 0/1; n: pieces of a short message in hand */
    uint16_t net, site, tick, since, last;     /* tick: 30 ms */
    uint32_t tg, src, key, part[4];            /* tg 0 = no call just assigned; key: the last short message, believed when it comes twice */
} dmr_trk;
typedef struct {
    dmr_slot s[2];
    dmr_trk  trk;
    uint8_t  want_slots;                       /* slot mask */
    dmr_sink sink; void *ctx;
} dmr_rx;
void dmr_rx_init(dmr_rx *d, uint8_t slots, dmr_sink sink, void *ctx);   /* d is all zero */
void dmr_rx_open(dmr_rx *d, int slot);
void dmr_rx_burst(dmr_rx *d, int slot, const uint8_t *dibits132);   /* dibit: 0:+1 1:+3 2:-1 3:-3 */
int  dmr_cach_slot(const uint8_t *dibits12);
void dmr_rx_cach(dmr_rx *d, uint32_t bits24);                       /* the 12 symbols before a repeater's burst */

/* front end: filtered discriminator samples x 16384, 20 per symbol (integers: the compiler has no hardware float for this core) */
#define FE_RING 4096
#define FE_JOBS 3
typedef struct { uint8_t slot, open, q[33]; uint32_t cach; } dmr_job;      /* four symbols to a byte, the first on top */
typedef struct {
    int16_t  y[FE_RING]; uint32_t n;
    uint32_t sr[20];                           /* sign history, one per sample phase */
    uint32_t peak_n; int32_t peak, dc, lev; uint8_t peak_p;
    struct { uint32_t end; int32_t dc, lev; uint8_t live, miss; } t[2];
    dmr_job  job[FE_JOBS]; volatile uint32_t jw, jr; uint32_t syncs;
} dmr_fe;
int  dmr_fe_block(dmr_fe *f, const int16_t *x, int n);   /* sample side: returns jobs queued */
void dmr_fe_work(dmr_fe *f, dmr_rx *d);                /* task side: decodes queued bursts */
#endif
