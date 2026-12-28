/* Native Unicorn block hook: counts guest instructions per translated block
 * and stops emulation synchronously (same thread) when the slice budget is
 * spent.  No Python per block, no async timer thread. */
#include <stdint.h>

typedef int (*stop_fn)(void *uc);

struct blockctr {
    uint64_t executed;      /* guest instructions this slice (approx: ARM 4B, Thumb counted as 2B) */
    uint64_t budget;        /* stop once executed >= budget (0 = unlimited) */
    stop_fn  stop;          /* uc_emu_stop */
    uint32_t thumb_bytes;   /* bytes per insn guess for Thumb blocks (set by caller) */
    uint32_t stopped;
};

void blockctr_hook(void *uc, uint64_t address, uint32_t size, void *user)
{
    struct blockctr *c = (struct blockctr *)user;
    if (c->budget && c->executed >= c->budget && !c->stopped) {
        c->stopped = 1;
        c->stop(uc);            /* stops before this block executes */
        return;
    }
    c->executed += (size + 3) / 4;
}

/* Native UC_HOOK_INTR: SVC exception entry, as ArmCore._on_intr does it in
 * Python (the firmware makes ~20 000 syscalls per emulated second; each one
 * through Python cost ~10 us of Unicorn's Python register API).  Same
 * register writes in the same order: CPSR (mode switch, so the next writes
 * land in the SVC banks), SPSR_svc, LR_svc, PC. */
typedef int (*reg_rw_fn)(void *uc, int regid, void *value);
typedef int (*mem_read_fn)(void *uc, uint64_t address, void *bytes, uint64_t size);

struct svcctx {
    uint64_t count;          /* SVCs taken */
    uint64_t unexpected;     /* other interrupt numbers (Python logs these) */
    reg_rw_fn reg_read, reg_write;
    mem_read_fn mem_read;
    stop_fn stop;
    int r_pc, r_cpsr, r_spsr, r_lr;      /* unicorn register ids */
    uint32_t mode_svc, vector, cpsr_t, cpsr_i;
    uint32_t defer;          /* real-time mode: record and stop instead */
    uint32_t deferred;       /* 1: an SVC entry waits, at deferred_pc */
    uint32_t deferred_pc;
    uint32_t last_intno, last_pc;
};

static uint32_t rd32(struct svcctx *c, void *uc, int reg)
{
    uint64_t v = 0;
    c->reg_read(uc, reg, &v);
    return (uint32_t)v;
}

static void wr32(struct svcctx *c, void *uc, int reg, uint32_t v)
{
    uint64_t w = v;
    c->reg_write(uc, reg, &w);
}

void svc_hook(void *uc, uint32_t intno, void *user)
{
    struct svcctx *c = (struct svcctx *)user;
    uint32_t pc = rd32(c, uc, c->r_pc);
    uint32_t cpsr = rd32(c, uc, c->r_cpsr);
    int is_svc;
    if (cpsr & c->cpsr_t) {
        uint16_t insn = 0;
        if (c->mem_read(uc, pc - 2, &insn, 2)) is_svc = 0;
        else is_svc = (insn & 0xFF00) == 0xDF00;
    } else {
        uint32_t insn = 0;
        if (c->mem_read(uc, pc - 4, &insn, 4)) is_svc = 0;
        else is_svc = (insn & 0x0F000000) == 0x0F000000;
    }
    if (intno == 2 && is_svc) {
        c->count++;
        if (c->defer) {
            c->deferred = 1;
            c->deferred_pc = pc;
            c->stop(uc);
            return;
        }
        uint32_t nw = (cpsr & ~(0x1Fu | c->cpsr_t)) | c->mode_svc | c->cpsr_i;
        wr32(c, uc, c->r_cpsr, nw);
        wr32(c, uc, c->r_spsr, cpsr);
        wr32(c, uc, c->r_lr, pc);
        wr32(c, uc, c->r_pc, c->vector);
        return;
    }
    c->unexpected++;
    c->last_intno = intno;
    c->last_pc = pc;
}

/* Cycle counter (PMCCNTR) from radio time.  Unicorn derives it from the
 * host clock, so runs did not repeat byte for byte; the firmware also
 * busy-waits on it (0x60400B20: PMCR |= 0xD, then 6 counts per us).
 * One hook after each `mrc p15,0,rX,c9,c13,0` overwrites rX; one hook on
 * each `mcr p15,0,rX,c9,c12,0` (PMCR write) takes the reset (C) and
 * divide-by-64 (D) bits.  Time inside a slice is the slice start plus the
 * instructions the block counter has counted so far. */
struct pmu {
    struct blockctr *ctr;
    reg_rw_fn reg_read, reg_write;
    uint64_t base_ns;        /* virtual clock at slice start (set per slice) */
    uint64_t zero;           /* cycle count at the last PMCR.C reset */
    uint64_t hz;             /* counted cycles per second */
    uint32_t ns_per_insn;
    uint32_t pmcr;           /* last PMCR value written */
    uint64_t reads;
};

struct pmu_site {
    struct pmu *p;
    int reg;                 /* unicorn register id of rX */
};

static uint64_t pmu_cycles(struct pmu *p)
{
    uint64_t ns = p->base_ns + p->ctr->executed * p->ns_per_insn;
    return (uint64_t)((unsigned __int128)ns * p->hz / 1000000000u);
}

void pmu_read_hook(void *uc, uint64_t address, uint32_t size, void *user)
{
    struct pmu_site *s = (struct pmu_site *)user;
    struct pmu *p = s->p;
    uint64_t c = pmu_cycles(p) - p->zero;
    if (p->pmcr & 8) c >>= 6;
    uint64_t v = (uint32_t)c;
    p->reads++;
    p->reg_write(uc, s->reg, &v);
}

void pmu_pmcr_hook(void *uc, uint64_t address, uint32_t size, void *user)
{
    struct pmu_site *s = (struct pmu_site *)user;
    struct pmu *p = s->p;
    uint64_t v = 0;
    p->reg_read(uc, s->reg, &v);
    if (v & 4) p->zero = pmu_cycles(p);   /* C: counter to 0 (self-clearing) */
    p->pmcr = (uint32_t)v & ~6u;          /* P and C read as 0 */
}

/* GPIO ports (devices/port.py's twin): the front-panel key-matrix scan makes
 * ~150 000 port accesses per emulated second, each one a trip through
 * Python.  Same registers, same pin levels, same set/reset writes; only
 * the RTC on port 2 calls back into Python (PPR2 reads, P2/PM2 writes). */
typedef uint32_t (*rtc_sio_fn)(void);
typedef void (*rtc_update_fn)(uint32_t latch, uint32_t sio_input);

struct portctx {
    uint32_t regs[0x1000];   /* by byte offset, as port.py's dict */
    uint32_t level[16];      /* external input levels per port */
    uint32_t matrix;         /* pressed matrix keys, bit row*4+col */
    uint32_t direct;         /* pressed direct keys, bit idx */
    rtc_sio_fn rtc_sio;
    rtc_update_fn rtc_update;
    uint64_t reads, writes;
};

static const int P_ROWS[4] = {1, 2, 7, 8};                       /* P8 bits */
static const int P_COLS[4][2] = {{7, 13}, {7, 14}, {7, 15}, {8, 0}};
static const int P_DIRECT[4][2] = {{8, 15}, {9, 1}, {8, 13}, {3, 7}};

static void port_driven(struct portctx *p, int n, uint32_t *out, uint32_t *drv)
{
    *out = ~p->regs[0x300 + 4 * n] & ~p->regs[0x400 + 4 * n] & 0xFFFF;
    *drv = p->regs[4 * n] & *out;
}

static uint32_t port_pins(struct portctx *p, int n)
{
    uint32_t out, drv, ext = p->level[n];
    port_driven(p, n, &out, &drv);
    if (n == 2)
        ext = (ext & ~2u) | (p->rtc_sio() << 1);
    if (p->matrix | p->direct) {
        uint32_t rout, rdrv;
        port_driven(p, 8, &rout, &rdrv);
        for (int k = 0; k < 4; k++)
            if ((p->direct >> k & 1) && P_DIRECT[k][0] == n)
                ext &= ~(1u << P_DIRECT[k][1]);
        for (int k = 0; k < 16; k++) {
            if (!(p->matrix >> k & 1))
                continue;
            int rbit = P_ROWS[k / 4], port = P_COLS[k % 4][0], bit = P_COLS[k % 4][1];
            if (port == n && (rout >> rbit & 1) && !(rdrv >> rbit & 1))
                ext &= ~(1u << bit);
        }
    }
    return (drv | (ext & ~out)) & 0xFFFF;
}

static uint64_t size_mask(unsigned size)
{
    return size >= 8 ? ~0ull : (1ull << (8 * size)) - 1;
}

uint64_t port_read(void *uc, uint64_t offset, unsigned size, void *user)
{
    struct portctx *p = (struct portctx *)user;
    uint32_t off = (uint32_t)offset & 0xFFF;
    uint64_t v;
    p->reads++;
    if (off >= 0x200 && off < 0x230 && off % 4 == 0)
        v = port_pins(p, (off - 0x200) / 4);
    else {
        v = p->regs[off & ~1u];
        v = (off & 1) ? v >> 8 : v & size_mask(size);
    }
    return v & size_mask(size);
}

void port_write(void *uc, uint64_t offset, unsigned size, uint64_t value, void *user)
{
    struct portctx *p = (struct portctx *)user;
    uint32_t off = (uint32_t)offset & 0xFFF, base = off & ~0xFFu;
    p->writes++;
    if ((base == 0x100 || base == 0x500 || base == 0x900) && size == 4) {
        uint32_t tgt = (base == 0x100 ? 0x000 : base == 0x500 ? 0x300 : 0x400) + (off & 0xFF);
        uint32_t v = (uint32_t)value, mask = v >> 16;
        p->regs[tgt] = ((p->regs[tgt] & ~mask) | (v & mask)) & 0xFFFF;
        p->regs[off] = v;
        off = tgt;
    } else {
        uint64_t v = value;
        if (size == 1) {
            uint64_t cur = p->regs[off & ~1u];
            int sh = 8 * (off & 1);
            v = (cur & ~(0xFFull << sh)) | ((v & 0xFF) << sh);
            off &= ~1u;
        }
        p->regs[off] = (uint32_t)(v & 0xFFFF);
    }
    if (off == 0x008 || off == 0x308)
        p->rtc_update(p->regs[0x008], (p->regs[0x308] & 0x2) != 0);
}
