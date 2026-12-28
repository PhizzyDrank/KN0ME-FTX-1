/* accel.inc -- KN0ME-FTX-1: exact fast path for MAIN's two hottest loops.
   Included at the end of rx.c (it needs that file's cycle-model statics).

   Half of the instructions MAIN executes are two small loops in Yaesu's code:
     A 0xFFEA5039  walk the 196 software timers: if flag[i] == 0, count[i]++,
                   and when count[i] >= limit[i] set flag[i] = 1;
     B 0xFFEC7A66  search a 21-entry threshold table for a key.
   At the loop head, one iteration is done here in C instead of 11..27
   interpreted instructions, with the same result to the bit:
     - data (registers r1/r14/r15, the memory writes, in the same order) is
       worked out from the loop's own semantics;
     - timing (cycles, instruction count, PSW, the cycle model's state:
       rt, m2m, fast_return, link_register, branch_alignment_penalty, the
       last instruction's flag masks) is not modelled: it is learned from
       the interpreter, which runs the first iteration of each path from
       each timing state, and replayed (a pure function of that state);
     - every learning iteration is also checked: the interpreter's result
       must equal the C one and nothing else in regs may change, or the fast
       path for that loop switches itself off for good (rxc_accel_fail);
     - only continuing iterations are done here (the exit one is
       interpreted), only when the whole iteration fits the slice's budget,
       no interrupt is pending, every address is plain RAM/flash (no MMIO,
       watch pages, page straddling), and the loop's code bytes are Yaesu's.
   RXC_ACCEL=0 in the environment turns it off (for A/B runs).  */

#include <stdlib.h>

extern int rxc_plain (uint32_t a, int n, int write);
extern uint64_t rxc_irqs;

int rxc_accel_on = 1;
uint32_t rxc_accel_why[12];   /* first mismatch: loop, path, expected/got r1 r14 r15, write#, regs byte */
uint64_t rxc_accel_iters, rxc_accel_learned, rxc_accel_fail, rxc_accel_rejected;

static const uint32_t acc_head[2] = { 0xFFEA5039u, 0xFFEC7A66u };
static const unsigned char acc_code_a[] = {
  0xb8,0x09,0xfb,0xe2,0x29,0x85,0x00,0x00,0xfe,0xce,0x1e,0x61,0x0e,0x21,0x37,0xfb,
  0xe2,0xe0,0x07,0x80,0x00,0xb8,0x09,0xfe,0x61,0xef,0x62,0x1f,0xfe,0x21,0xef,0xb8,
  0x09,0xfb,0xe2,0xf0,0x0a,0x80,0x00,0xfe,0x61,0xee,0xfb,0xf2,0xe0,0x07,0x80,0x00,
  0xfe,0x61,0xff,0x47,0xfe,0x24,0x0f,0xb8,0x09,0xfb,0xe2,0x29,0x85,0x00,0x00,0x66,
  0x1f,0xfe,0x0e,0x1f,0x98,0x09,0x62,0x11,0x90,0x09,0xb8,0x09,0x75,0x51,0xc4,0x29,
  0xb1 };
static const unsigned char acc_code_b[] = {
  0xfb,0xe2,0xe8,0x60,0xe9,0xff,0xb0,0x89,0xfe,0x61,0xe1,0xa0,0x09,0xa8,0x89,0x06,
  0x85,0x01,0x01,0xb0,0x89,0x22,0x06,0x80,0x81,0x2e,0x0d,0x62,0x11,0x80,0x89,0xb0,
  0x89,0x75,0x51,0x15,0x23,0xdc };
/* interpreted instructions per path: A flag set / counting / expiring, B */
static const unsigned acc_insns[2][3] = { { 11, 23, 27 }, { 13, 0, 0 } };

static int acc_code_ok[2];          /* 0 unknown, 1 matches, -1 differs */
static int acc_dead[2];

typedef struct
{
  int path, nw;
  SI r1, r14, r15;
  uint32_t wa[3], wv[3];
  int wn[3];
} acc_iter;

typedef struct
{
  int used, path;
  /* key: timing state at the loop head */
  SI r0, psw_in, lr_in;
  int fr_in, m2m_in, rt_in, bap_in;
  /* value */
  SI psw_out, lr_out;
  int fr_out, m2m_out, rt_out, bap_out;
  int fm, fa, fo;
  unsigned long long dcyc;
  unsigned dins;
} acc_memo;

#define ACC_NMEMO 64
static acc_memo acc_tab[2][ACC_NMEMO];
static int acc_next[2];

static struct
{
  int active, loop;
  acc_iter t;
  regs_type in;
  int bap_in;
  unsigned rx_cycles_in;
  uint64_t irqs_in;
} acc_rec;

void
rxc_accel_slice (void)
{
  acc_rec.active = 0;                   /* the host may have changed anything */
}

void
rxc_accel_reset (void)
{
  acc_rec.active = 0;
  acc_code_ok[0] = acc_code_ok[1] = 0;     /* new image or state: check again */
}

static int
acc_check_code (int loop)
{
  const unsigned char *c = loop ? acc_code_b : acc_code_a;
  int len = loop ? sizeof acc_code_b : sizeof acc_code_a;
  uint32_t a = acc_head[loop];
  for (int i = 0; i < len; i++)
    if (!rxc_plain (a + i, 1, 0) || mem_get_qi (a + i) != c[i])
      return -1;
  return 1;
}

#define ACC_W(a, n, v) do { t->wa[t->nw] = (a); t->wn[t->nw] = (n); \
                            t->wv[t->nw] = (v); t->nw++; } while (0)

/* What one iteration from here does; 0 = not one to do here.  */
static int
acc_plan (int loop, acc_iter *t)
{
  uint32_t r0 = get_reg (0);           /* SP: r_isp or r_usp by PSW.U */
  t->nw = 0;
  if (loop == 0)
    {
      if (!rxc_plain (r0 + 2, 2, 1))
	return 0;
      uint32_t i = mem_get_hi (r0 + 2);
      if (i + 1 >= 196)
	return 0;                       /* the exit iteration: interpreted */
      uint32_t fa = 0x8529 + i;
      if (!rxc_plain (fa, 1, 1))
	return 0;
      uint32_t flag = mem_get_qi (fa);
      t->r1 = i + 1;
      if (flag)
	{
	  t->path = 0;
	  t->r14 = flag;
	  t->r15 = regs.r[15];
	  ACC_W (r0 + 2, 2, i + 1);
	  return 1;
	}
      uint32_t ca = 0x8007E0 + 4 * i, la = 0x800AF0 + 4 * i;
      if (!rxc_plain (ca, 4, 1) || !rxc_plain (la, 4, 0))
	return 0;
      uint32_t c = (uint32_t) mem_get_si (ca) + 1;
      ACC_W (ca, 4, c);
      if (!(la + 4 <= ca || ca + 4 <= la))
	return 0;                       /* the limit is read after count[i] is written */
      uint32_t l = mem_get_si (la);
      if (l > c)
	{
	  t->path = 1;
	  t->r14 = l;
	  t->r15 = c;
	}
      else
	{
	  t->path = 2;
	  t->r14 = 0x8529;
	  t->r15 = 1;
	  ACC_W (fa, 1, 1);
	}
      ACC_W (r0 + 2, 2, i + 1);
      return 1;
    }
  /* loop B */
  if (!rxc_plain (r0 + 3, 1, 1) || !rxc_plain (r0 + 4, 4, 1)
      || !rxc_plain (r0 + 12, 4, 0))
    return 0;
  uint32_t k = mem_get_qi (r0 + 3);
  if (k + 1 >= 21)
    return 0;                           /* the exit iteration: interpreted */
  uint32_t ta = 0xFFE960E8u + 4 * k;
  if (!rxc_plain (ta, 4, 0))
    return 0;
  uint32_t v = mem_get_si (ta);
  uint32_t key = mem_get_si (r0 + 12);  /* 4[r0] and 12[r0] do not overlap */
  if (key < v)
    return 0;                           /* found: the exit path, interpreted */
  t->path = 0;
  t->r1 = k + 1;
  t->r14 = 0xFFE960E8u;
  t->r15 = regs.r[15];
  ACC_W (r0 + 4, 4, v);
  ACC_W (r0 + 3, 1, k + 1);
  return 1;
}

static acc_memo *
acc_find (int loop, int path)
{
  for (int i = 0; i < ACC_NMEMO; i++)
    {
      acc_memo *m = &acc_tab[loop][i];
      if (m->used && m->path == path && m->r0 == get_reg (0)
	  && m->psw_in == regs.r_psw && m->lr_in == regs.link_register
	  && m->fr_in == regs.fast_return && m->m2m_in == regs.m2m
	  && m->rt_in == regs.rt && m->bap_in == branch_alignment_penalty)
	return m;
    }
  return NULL;
}

/* The interpreter is back at a loop head: if it just ran an iteration we
   are learning from, check it and keep its timing.  */
static void
acc_finish (uint32_t at)
{
  int loop = acc_rec.loop;
  acc_iter *t = &acc_rec.t;
  acc_rec.active = 0;
  if (at != acc_head[loop] || rxc_irqs != acc_rec.irqs_in
      || rx_cycles - acc_rec.rx_cycles_in != acc_insns[loop][t->path])
    {
      rxc_accel_rejected++;
      return;
    }
  int bad = regs.r[1] != t->r1 || regs.r[14] != t->r14 || regs.r[15] != t->r15;
  for (int i = 0; i < t->nw; i++)
    {
      uint32_t got = t->wn[i] == 1 ? mem_get_qi (t->wa[i])
	: t->wn[i] == 2 ? mem_get_hi (t->wa[i]) : (uint32_t) mem_get_si (t->wa[i]);
      bad |= got != t->wv[i];
    }
  /* nothing else in regs may have changed */
  regs_type x = regs;
  x.r[1] = acc_rec.in.r[1];
  x.r[14] = acc_rec.in.r[14];
  x.r[15] = acc_rec.in.r[15];
  x.r_psw = acc_rec.in.r_psw;
  x.fast_return = acc_rec.in.fast_return;
  x.link_register = acc_rec.in.link_register;
  x.cycle_count = acc_rec.in.cycle_count;
  x.m2m = acc_rec.in.m2m;
  x.rt = acc_rec.in.rt;
  bad |= memcmp (&x, &acc_rec.in, sizeof x) != 0;
  if (bad && !rxc_accel_why[11])
    {
      uint32_t *w = rxc_accel_why;
      w[0] = loop; w[1] = t->path; w[2] = t->r1; w[3] = regs.r[1]; w[4] = t->r14; w[5] = regs.r[14];
      w[6] = t->r15; w[7] = regs.r[15]; w[8] = 99; w[9] = 9999;
      for (int i = 0; i < t->nw; i++)
        {
          uint32_t got = t->wn[i] == 1 ? mem_get_qi (t->wa[i])
	    : t->wn[i] == 2 ? mem_get_hi (t->wa[i]) : (uint32_t) mem_get_si (t->wa[i]);
          if (got != t->wv[i]) { w[8] = i; w[10] = got; break; }
        }
      for (unsigned i = 0; i < sizeof x; i++)
        if (((unsigned char *) &x)[i] != ((unsigned char *) &acc_rec.in)[i]) { w[9] = i; break; }
      w[11] = 1;
    }
  if (bad)
    {
      acc_dead[loop] = 1;               /* our model is wrong: never again */
      rxc_accel_fail++;
      return;
    }
  acc_memo *m = &acc_tab[loop][acc_next[loop]];
  acc_next[loop] = (acc_next[loop] + 1) % ACC_NMEMO;
  m->used = 1;
  m->path = t->path;
  m->r0 = acc_rec.in.r_psw & FLAGBIT_U ? acc_rec.in.r_usp : acc_rec.in.r_isp;
  m->psw_in = acc_rec.in.r_psw;
  m->lr_in = acc_rec.in.link_register;
  m->fr_in = acc_rec.in.fast_return;
  m->m2m_in = acc_rec.in.m2m;
  m->rt_in = acc_rec.in.rt;
  m->bap_in = acc_rec.bap_in;
  m->psw_out = regs.r_psw;
  m->lr_out = regs.link_register;
  m->fr_out = regs.fast_return;
  m->m2m_out = regs.m2m;
  m->rt_out = regs.rt;
  m->bap_out = branch_alignment_penalty;
  m->fm = rx_flagmask;
  m->fa = rx_flagand;
  m->fo = rx_flagor;
  m->dcyc = regs.cycle_count - acc_rec.in.cycle_count;
  m->dins = rx_cycles - acc_rec.rx_cycles_in;
  rxc_accel_learned++;
}

/* Called by rxc_run with the PC at one of the loop heads, no interrupt
   pending.  Does as many whole iterations as it can; returns how many
   (0: interpret from here).  */
int
rxc_accel (uint32_t at, unsigned long long c0, uint64_t budget, volatile uint64_t *n)
{
  int loop = at == acc_head[0] ? 0 : 1;
  if (acc_rec.active)
    acc_finish (at);
  if (!rxc_accel_on || acc_dead[loop])
    return 0;
  if (!acc_code_ok[loop])
    acc_code_ok[loop] = acc_check_code (loop);
  if (acc_code_ok[loop] < 0)
    return 0;
  int did = 0;
  for (;;)
    {
      acc_iter t;
      if (!acc_plan (loop, &t))
	break;
      acc_memo *m = acc_find (loop, t.path);
      if (!m)
	{
	  if (!did)
	    {                           /* learn this one from the interpreter */
	      acc_rec.active = 1;
	      acc_rec.loop = loop;
	      acc_rec.t = t;
	      acc_rec.in = regs;
	      acc_rec.bap_in = branch_alignment_penalty;
	      acc_rec.rx_cycles_in = rx_cycles;
	      acc_rec.irqs_in = rxc_irqs;
	    }
	  break;
	}
      if (regs.cycle_count - c0 + m->dcyc > budget)
	break;                          /* would end the slice midway: interpret */
      for (int i = 0; i < t.nw; i++)
	{
	  if (t.wn[i] == 1)
	    mem_put_qi (t.wa[i], t.wv[i]);
	  else if (t.wn[i] == 2)
	    mem_put_hi (t.wa[i], t.wv[i]);
	  else
	    mem_put_si (t.wa[i], t.wv[i]);
	}
      regs.r[1] = t.r1;
      regs.r[14] = t.r14;
      regs.r[15] = t.r15;
      regs.r_psw = m->psw_out;
      regs.link_register = m->lr_out;
      regs.fast_return = m->fr_out;
      regs.m2m = m->m2m_out;
      regs.rt = m->rt_out;
      branch_alignment_penalty = m->bap_out;
      rx_flagmask = m->fm;
      rx_flagand = m->fa;
      rx_flagor = m->fo;
      regs.cycle_count += m->dcyc;
      rx_cycles += m->dins;
      *n += m->dins;
      did++;
    }
  rxc_accel_iters += did;
  return did;
}
