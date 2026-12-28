/* NXDN and P25 Phase 1 receive, beside DMR (../../dmr/dmr-rx).  Integer C, no heap, no OS calls.
 * Front end: 32 samples at 96 kHz of the radio's own pulse filter output x 16384 -> symbols -> frames.
 * Task side: frames -> call data and voice frames for the radio's own decoder. */
#ifndef DV_H
#define DV_H
#include <stdint.h>
enum { DV_OFF=0, DV_DMR=1, DV_NXDN48=2, DV_NXDN96=3, DV_P25=4, DV_AUTO=5 };
enum { DV_EV_VOICE=1, DV_EV_CALL=2, DV_EV_END=3, DV_EV_CTL=4 };
typedef struct { uint8_t type, half, group, enc; uint16_t id; uint32_t src, dst; const uint8_t *bits; } dv_event;
/* VOICE: bits = one bit per byte, half: 72 (codec mode 1), else 144 (mode 2).  id: RAN or NAC.  id, group, enc, src, dst: on the Mac only, for the tests */
typedef void (*dv_sink)(void *ctx, const dv_event *ev);

#define DV_RING 1024                               /* samples kept after the matched filter */
#define DV_FRAME 864                               /* longest frame in symbols: P25 LDU */
#define DV_BUFS 3
#define DV_JOBS 8
#define DV_TAPS 161
typedef struct { uint8_t buf, flags; uint16_t upto, bad; } dv_job;   /* bad: mean slicing error of the piece, 1024 = outer level */
enum { DV_FIRST=1, DV_BLIND=2, DV_LOST=4 };
typedef struct {
    uint8_t  mode, active, miss, good, buf; volatile uint8_t drop, tsdu; uint8_t raw;   /* tsdu: control channel, 360 symbols a frame.  raw: samples from before the pulse filter, x 4096 */
    int16_t  y[DV_RING]; uint32_t n;
    int32_t  box; uint32_t bn;
    uint32_t sr[20];
    uint32_t peak_n; int32_t peak, pdc, plev, dc, lev;
    uint32_t next; uint16_t pos, len, klen; int32_t err; uint16_t nerr; uint8_t flags;
    uint8_t  q[DV_BUFS][DV_FRAME];
    dv_job   job[DV_JOBS]; volatile uint32_t jw, jr; 
    int16_t  bx[32];                               /* P25 integrate and dump; NXDN 9600 equaliser */
    int16_t  hist[DV_TAPS+16];                     /* NXDN 4800: second filter.  These two stay last: see dv_lock */
} dv_fe;
void dv_fe_init(dv_fe *f, int mode);
int  dv_fe_block(dv_fe *f, const int16_t *x, int n);               /* sample side: returns jobs queued */

typedef struct {
    uint8_t  duid, have_nid, clear, after, vnext, dead; uint16_t nac; uint32_t src, dst; uint8_t group;
    uint8_t  next_duid, in_call;
    uint8_t  ctl, genc; uint16_t tg, sys, tick, since, last; uint32_t gsrc;      /* control channel: the assignment shown (0 = none) and its age in blocks of 25 ms */
} p25_rx;
typedef struct {
    uint8_t  lich, have_lich, full, last_voice, got, ran, cipher, have, in_call, efr, vnext, group, dead; uint32_t src, dst; uint8_t sa[9];
} nxdn_rx;
typedef struct { uint8_t mode, over, ok; dv_sink sink; void *ctx; union { p25_rx p; nxdn_rx n; } u; uint32_t frames; } dv_rx;
void dv_rx_init(dv_rx *d, int mode, dv_sink sink, void *ctx);
void dv_work(dv_fe *f, dv_rx *d);                                  /* task side */
void p25_piece(dv_rx *d, const uint8_t *q, const dv_job *j);
void nxdn_piece(dv_rx *d, const uint8_t *q, const dv_job *j);
/* AUTO: looks for the other modes' syncs in the DMR front end's ring of raw samples, beside it */
#define DV_RAW 4096
typedef struct { uint32_t pn; int32_t pk, dc, lev; } dv_peak;
typedef struct { dv_peak p[3]; uint32_t hit[2][4], nn; int16_t z[64]; } dv_scan;
int  dv_scan_block(dv_scan *s, const int16_t *y, uint32_t n, int k, const uint32_t *sr);   /* the newest k <= 8 samples; returns the mode found */
void dv_lock(dv_fe *f, int mode, const dv_scan *s, const int16_t *y, uint32_t n);          /* goes on from that sync; y may lie in f before bx */
int dv_pop(uint32_t v);
#define DV_BADLIM 300                                              /* pieces noisier than this carry no voice */
#endif
