/* rxcore.c -- embeddable RX CPU for KN0ME-FTX-1.

   Wraps the GNU sim/rx instruction interpreter (rx.c, unchanged except as
   noted in ../PATCHES.md) with: a host-driven interrupt line, WAIT handling,
   an instruction budget per call, and register access for the host.

   GPL-3.0-or-later.  */

#include <stdint.h>
#include <setjmp.h>
#include <string.h>
#include "cpu.h"
#include "mem.h"
#include "err.h"
#include <stdlib.h>
#ifdef CYCLE_ACCURATE
extern int rxc_accel (uint32_t at, unsigned long long c0, uint64_t budget, volatile uint64_t *n);
extern void rxc_accel_slice (void), rxc_accel_reset (void);
extern int rxc_accel_on;
#endif


/* referenced by upstream files */
int sim_get_current_source_location (const char **a, const char **b, unsigned int *c)
{ *a = 0; *b = 0; *c = 0; return 0; }
void sim_disasm_one (void) {}
int rx_syscall (int id) { return RX_MAKE_STEPPED (); }
struct host_callback_struct;
void set_callbacks (struct host_callback_struct *cb) {}

extern unsigned int get_reg (int id);
extern void put_reg (int id, unsigned int v);
extern void init_regs (void);
extern void execution_error_init_standalone (void);
extern void execution_error_init_debugger (void);

/* ---- interrupt line (host computes the winning request, ICU style) ---- */
static int irq_vec = -1, irq_ipl = 0;
typedef void (*ack_fn) (int vec);
static ack_fn irq_ack;

void rxc_set_irq (int vec, int ipl) { irq_vec = vec; irq_ipl = ipl; }
void rxc_set_ack (ack_fn f) { irq_ack = f; }

int rxc_waiting;                 /* CPU executed WAIT, sleeps until an IRQ */
uint32_t rxc_stop_pc;            /* PC of the instruction that stopped us */
uint64_t rxc_insns;              /* total instructions retired */
uint64_t rxc_irqs;

static void
push32 (uint32_t v)
{
  uint32_t nsp = get_reg (0) - 4;
  put_reg (0, nsp);
  mem_put_si (nsp, v);
}

static int
take_irq (void)
{
  uint32_t psw_v = regs.r_psw;
  if (irq_vec < 0 || !(psw_v & FLAGBIT_I))
    return 0;
  if (irq_ipl <= (int) ((psw_v & FLAGBITS_IPL) >> FLAGSHIFT_IPL))
    return 0;
  int vec = irq_vec;
  /* switch to ISP: clear U first so push lands on the interrupt stack */
  regs.r_psw = (psw_v & ~(FLAGBIT_I | FLAGBIT_U | FLAGBIT_PM | FLAGBITS_IPL))
	       | ((uint32_t) irq_ipl << FLAGSHIFT_IPL);
  push32 (psw_v);
  push32 (regs.r_pc);
  regs.r_pc = mem_get_si (regs.r_intb + 4 * vec);
  rxc_waiting = 0;
  rxc_irqs++;
  irq_vec = -1;                  /* host re-asserts after ack if still pending */
  if (irq_ack)
    irq_ack (vec);
  return 1;
}

void
rxc_init (void)
{
  init_regs ();
  init_mem ();
  execution_error_init_debugger ();
  rx_big_endian = 0;
#ifdef CYCLE_ACCURATE
  const char *e = getenv ("RXC_ACCEL");
  rxc_accel_on = !(e && e[0] == '0');
#endif
}

void
rxc_reset (void)
{
  init_regs ();
  regs.r_pc = mem_get_si (0xFFFFFFFC);
  regs.r_psw = 0;
  rxc_waiting = 0;
  irq_vec = -1;
}

/* Run up to `budget` instructions.  Returns:
     0 budget used up, 1 WAIT (sleeping), 2 stopped (exception/unknown
     opcode/brk: rxc_stop_pc, rxc_stop_code), 3 exited.  *done = retired.  */
int rxc_stop_code;

/* Budget units: CPU cycles when built with -DCYCLE_ACCURATE (time base
   follows the RX cycle model), otherwise instructions.  */
#ifdef CYCLE_ACCURATE
#define UNITS (regs.cycle_count - c0)
#else
#define UNITS (n)
#endif
uint64_t rxc_last_insns;

int
rxc_run (uint64_t budget, uint64_t *done)
{
#ifdef CYCLE_ACCURATE
  uint64_t c0 = regs.cycle_count;
#endif
  /* The jump point is armed once per call (not per instruction); only an
     instruction that longjmps out (exception, WAIT, BRK...) re-arms it.  */
  volatile uint64_t n = 0;
  volatile uint32_t pc0 = 0;
  int reason = 0, rc;
#ifdef CYCLE_ACCURATE
  rxc_accel_slice ();
#endif
  if (rxc_waiting && !take_irq ())
    {
      *done = 0;
      rxc_last_insns = 0;
      return 1;
    }
  for (;;)
    {
      rc = _setjmp (decode_jmp_buf);
      if (rc != 0)
	{
	  n++;                                  /* the instruction that jumped */
	  if (!RX_STEPPED (rc))
	    goto stopped;
	}
      while (UNITS < budget)
	{
	  if (irq_vec >= 0)
	    take_irq ();
	  pc0 = regs.r_pc;
#ifdef CYCLE_ACCURATE
	  /* two hot loops in Yaesu's code, done in C (accel.inc) */
	  if ((pc0 == 0xFFEA5039u || pc0 == 0xFFEC7A66u) && irq_vec < 0
	      && rxc_accel (pc0, c0, budget, &n))
	    continue;
#endif
	  rc = decode_opcode ();
	  n++;
	  if (!RX_STEPPED (rc))
	    goto stopped;
	}
      goto out;
    stopped:
      rxc_stop_pc = pc0;
      rxc_stop_code = rc;
      if (RX_STOPPED (rc) && RX_STOP_SIG (rc) == 0)   /* WAIT / STOP */
	{
	  rxc_waiting = 1;
	  if (irq_vec >= 0 && take_irq ())
	    continue;                           /* re-arm and keep going */
	  reason = 1;
	}
      else if (RX_EXITED (rc))
	reason = 3;
      else
	reason = 2;
      goto out;
    }
 out:
  rxc_insns += n;
  rxc_last_insns = n;
  *done = UNITS;
  return reason;
}

uint32_t rxc_get_reg (int id) { return id == 17 ? regs.r_pc : get_reg (id); }
void rxc_set_reg (int id, uint32_t v) { if (id == 17) regs.r_pc = v; else put_reg (id, v); }
uint32_t rxc_read32 (uint32_t a) { return mem_get_si (a); }
uint8_t rxc_read8 (uint32_t a) { return mem_get_qi (a); }
void rxc_write8 (uint32_t a, uint8_t v) { mem_put_qi (a, v); }

/* ---- minimal disassembler from the decoder's syntax templates ---- */
#include <stdio.h>
#include "opcode/rx.h"
#undef pc
#undef sp
#undef psw
static const char *rxc_cr[] = {"psw","pc","usp","fpsw","cr4","cr5","cr6","cr7","bpsw","bpc","isp","fintv","intb","extb","cr14","cr15"};
static const char *rxc_cond[] = {"eq","ne","c","nc","gtu","leu","pz","n","ge","lt","gt","le","o","no","always","never"};
static const char *rxc_flag[] = {"c","z","s","o","4","5","6","7","i","u","10","11","12","13","14","15"};
typedef struct { uint32_t at; } dis_data;
static int dis_get (void *d) { dis_data *x = d; return mem_get_qi (x->at++); }
static void fmt_reg (char *o, int r)
{
  if (r < 16) sprintf (o, "r%d", r);
  else if (r < 32) sprintf (o, "%s", rxc_cr[r - 16]);
  else sprintf (o, "acc%d", r - 32);
}
static void fmt_op (char *o, const RX_Opcode_Operand *op, uint32_t pc, int addr)
{
  char r[16];
  switch (op->type)
    {
    case RX_Operand_Immediate:
      if (addr) sprintf (o, "0x%08x", (uint32_t) op->addend);
      else sprintf (o, "#%d", op->addend);
      break;
    case RX_Operand_Register: fmt_reg (o, op->reg); break;
    case RX_Operand_Indirect: fmt_reg (r, op->reg); sprintf (o, "%d[%s]", op->addend, r); break;
    case RX_Operand_Zero_Indirect: fmt_reg (r, op->reg); sprintf (o, "[%s]", r); break;
    case RX_Operand_Postinc: fmt_reg (r, op->reg); sprintf (o, "[%s+]", r); break;
    case RX_Operand_Predec: fmt_reg (r, op->reg); sprintf (o, "[-%s]", r); break;
    case RX_Operand_Condition: sprintf (o, "%s", rxc_cond[op->reg & 15]); break;
    case RX_Operand_Flag: sprintf (o, "%s", rxc_flag[op->reg & 15]); break;
    case RX_Operand_TwoReg: { char r2[16]; fmt_reg (r, op->reg); fmt_reg (r2, op->addend); sprintf (o, "[%s,%s]", r2, r); } break;
    default: sprintf (o, "?"); break;
    }
}
int
rxc_disasm (uint32_t pc, char *out, int outlen)
{
  RX_Opcode_Decoded d;
  dis_data x = { pc };
  memset (&d, 0, sizeof d);
  int n = rx_decode_opcode (pc, &d, dis_get, &x);
  const char *s = d.syntax ? d.syntax : "<unknown>";
  char *o = out, *end = out + outlen - 40;
  for (; *s && o < end; s++)
    {
      if (*s != '%') { *o++ = *s; continue; }
      s++;
      if (*s >= '0' && *s <= '2') { fmt_op (o, &d.op[*s - '0'], pc, 0); o += strlen (o); }
      else if (*s == 'a' && s[1] >= '0' && s[1] <= '2') { s++; fmt_op (o, &d.op[*s - '0'], pc, 1); o += strlen (o); }
      else if (*s == 'b' && s[1] >= '0' && s[1] <= '2') { s++; *o++ = '#'; o += sprintf (o, "%d", d.op[*s - '0'].addend); }
      else if (*s == 's') { static const char sz[] = "?bbbwww3lq"; *o++ = '.'; *o++ = sz[d.size < 10 ? d.size : 0]; }
      else if (*s == 'S' && s[1] >= '0' && s[1] <= '2') { static const char sz[] = "?bbbwww3lq"; s++; *o++ = '.'; *o++ = sz[d.op[*s - '0'].size < 10 ? d.op[*s - '0'].size : 0]; }
      else if (*s == '%') *o++ = '%';
      else *o++ = *s;
    }
  *o = 0;
  return n;
}

/* cycle count (only advances when built with -DCYCLE_ACCURATE) */
uint64_t
rxc_cycles (void)
{
#ifdef CYCLE_ACCURATE
  return regs.cycle_count;
#else
  return 0;
#endif
}

/* ---- snapshots: everything the core keeps outside guest memory ---- */
extern int rx_flagmask, rx_flagand, rx_flagor;
typedef struct
{
  regs_type r;
  int flagmask, flagand, flagor;
  int irq_vec, irq_ipl, waiting;
  uint64_t insns, irqs, last_insns;
} rxc_state_t;

size_t rxc_state_size (void) { return sizeof (rxc_state_t); }

void
rxc_save (void *p)
{
  rxc_state_t *s = p;
  s->r = regs;
  s->flagmask = rx_flagmask; s->flagand = rx_flagand; s->flagor = rx_flagor;
  s->irq_vec = irq_vec; s->irq_ipl = irq_ipl; s->waiting = rxc_waiting;
  s->insns = rxc_insns; s->irqs = rxc_irqs; s->last_insns = rxc_last_insns;
}

extern void rxc_flush_dcache (void);

void
rxc_load (const void *p)
{
  const rxc_state_t *s = p;
  regs = s->r;
  rx_flagmask = s->flagmask; rx_flagand = s->flagand; rx_flagor = s->flagor;
  irq_vec = s->irq_vec; irq_ipl = s->irq_ipl; rxc_waiting = s->waiting;
  rxc_insns = s->insns; rxc_irqs = s->irqs; rxc_last_insns = s->last_insns;
  rxc_flush_dcache ();
#ifdef CYCLE_ACCURATE
  rxc_accel_reset ();
#endif
}
