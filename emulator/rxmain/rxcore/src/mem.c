/* mem.c -- RX651 memory map for KN0ME-FTX-1 (replaces sim/rx/mem.c).

   Flat 4 KiB page table over the 32-bit space.  RAM/flash pages point at
   host buffers (fast path); every other page is MMIO and goes through
   callbacks set by the host (Python, via ctypes).  Multi-byte MMIO accesses
   are passed through at their real width, so 8/16/32-bit peripheral
   registers see one access, not a series of byte accesses.

   Copyright (C) 2026 KN0ME-FTX-1.  GPL-3.0-or-later (derived interface
   from GNU sim/rx, Copyright (C) 2005-2024 Free Software Foundation).  */

#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "cpu.h"
#include "mem.h"
#include "opcode/rx.h"

#define NPAGES (1u << 20)

static uint8_t *page_ptr[NPAGES];          /* host memory, NULL = MMIO */
static uint8_t page_ro[NPAGES];            /* 1 = writes ignored (flash) */
static RX_Opcode_Decoded **page_dcache[NPAGES];

typedef uint32_t (*mmio_read_fn) (uint32_t addr, int size);
typedef void (*mmio_write_fn) (uint32_t addr, int size, uint32_t value);
static mmio_read_fn mmio_read;
static mmio_write_fn mmio_write;

/* stats for the host */
uint64_t rxc_mmio_reads, rxc_mmio_writes;

void
rxc_set_mmio (mmio_read_fn r, mmio_write_fn w)
{
  mmio_read = r;
  mmio_write = w;
}

/* 1 if [a, a+n) is plain RAM (or flash, when not written) in one page:
   no MMIO, no watched page.  Used by the loop fast path (accel.inc). */
int
rxc_plain (uint32_t a, int n, int write)
{
  uint32_t p = a >> PAGE_BITS;
  return page_ptr[p] && ((a + n - 1) >> PAGE_BITS) == p && !(write && page_ro[p]);
}

extern void rxc_accel_reset (void);

/* Map [base, base+size) onto host buffer `host` (page aligned). */
void
rxc_map (uint32_t base, uint32_t size, uint8_t *host, int readonly)
{
  rxc_accel_reset ();
  for (uint32_t off = 0; off < size; off += PAGE_SIZE)
    {
      uint32_t p = (base + off) >> PAGE_BITS;
      page_ptr[p] = host + off;
      page_ro[p] = readonly;
    }
}

void
init_mem (void)
{
}

void mem_usage_stats (void) {}
unsigned long mem_usage_cycles (void) { return 0; }

unsigned char *
rx_mem_ptr (unsigned long address, enum mem_ptr_action action)
{
  uint8_t *p = page_ptr[(uint32_t) address >> PAGE_BITS];
  return p ? p + (address & (PAGE_SIZE - 1)) : NULL;
}

RX_Opcode_Decoded **
rx_mem_decode_cache (unsigned long address)
{
  uint32_t p = (uint32_t) address >> PAGE_BITS;
  if (!page_dcache[p])
    page_dcache[p] = calloc (PAGE_SIZE, sizeof (RX_Opcode_Decoded *));
  return page_dcache[p];
}

/* Host-order copies of 1, 2 or 4 bytes (host is little endian, like the
   guest).  A memcpy with a run-time size is a libc call on every guest load
   and store; fixed sizes compile to single loads/stores. */
static inline void
copy_in (uint8_t *h, uint32_t v, int n)
{
  switch (n)
    {
    case 1: *h = (uint8_t) v; break;
    case 2: { uint16_t w = (uint16_t) v; memcpy (h, &w, 2); } break;
    case 4: memcpy (h, &v, 4); break;
    default: memcpy (h, &v, n); break;
    }
}

static inline uint32_t
copy_out (const uint8_t *h, int n)
{
  switch (n)
    {
    case 1: return *h;
    case 2: { uint16_t w; memcpy (&w, h, 2); return w; }
    case 4: { uint32_t w; memcpy (&w, h, 4); return w; }
    default: { uint32_t w = 0; memcpy (&w, h, n); return w; }
    }
}

/* Self-modifying code / code copied to RAM: drop stale decodes. */
static inline void
invalidate (uint32_t address)
{
  RX_Opcode_Decoded **dc = page_dcache[address >> PAGE_BITS];
  if (dc)
    {
      /* an instruction starting up to 7 bytes earlier may cover this byte */
      for (int k = 0; k < 8; k++)
	{
	  uint32_t a = address - k;
	  RX_Opcode_Decoded **d = page_dcache[a >> PAGE_BITS];
	  if (d && d[a & (PAGE_SIZE - 1)])
	    {
	      free (d[a & (PAGE_SIZE - 1)]);
	      d[a & (PAGE_SIZE - 1)] = NULL;
	    }
	}
    }
}

static inline void
put_n (uint32_t a, int n, uint32_t v)
{
  uint32_t p = a >> PAGE_BITS;
  uint8_t *h = page_ptr[p];
  if (h && ((a + n - 1) >> PAGE_BITS) == p)
    {
      if (page_ro[p])
	return;
      copy_in (h + (a & (PAGE_SIZE - 1)), v, n);   /* host is little endian */
      if (page_dcache[p])
	for (int i = 0; i < n; i++)
	  invalidate (a + i);
      return;
    }
  if (!h && mmio_write)
    {
      rxc_mmio_writes++;
      mmio_write (a, n, v);
      return;
    }
  for (int i = 0; i < n; i++)              /* page-straddling RAM access */
    put_n (a + i, 1, (v >> (8 * i)) & 0xff);
}

static inline uint32_t
get_n (uint32_t a, int n)
{
  uint32_t p = a >> PAGE_BITS;
  uint8_t *h = page_ptr[p];
  if (h && ((a + n - 1) >> PAGE_BITS) == p)
    {
      return copy_out (h + (a & (PAGE_SIZE - 1)), n);
    }
  if (!h && mmio_read)
    {
      rxc_mmio_reads++;
      return mmio_read (a, n);
    }
  uint32_t v = 0;
  for (int i = 0; i < n; i++)
    v |= get_n (a + i, 1) << (8 * i);
  return v;
}

void mem_put_qi (int address, unsigned char value) { put_n (address, 1, value); }
void mem_put_hi (int address, unsigned short value) { put_n (address, 2, value); }
void mem_put_psi (int address, unsigned long value)
{
  put_n (address, 2, value & 0xffff);
  put_n (address + 2, 1, (value >> 16) & 0xff);
}
void mem_put_si (int address, unsigned long value) { put_n (address, 4, value); }

void
mem_put_blk (int address, void *bufptr, int nbytes)
{
  unsigned char *b = bufptr;
  for (int i = 0; i < nbytes; i++)
    put_n (address + i, 1, b[i]);
}

unsigned char mem_get_pc (int address) { return get_n (address, 1); }
unsigned char mem_get_qi (int address) { return get_n (address, 1); }
unsigned short mem_get_hi (int address) { return get_n (address, 2); }
unsigned long mem_get_psi (int address)
{
  return get_n (address, 2) | (get_n (address + 2, 1) << 16);
}
unsigned long mem_get_si (int address) { return get_n (address, 4); }

void
mem_get_blk (int address, void *bufptr, int nbytes)
{
  unsigned char *b = bufptr;
  for (int i = 0; i < nbytes; i++)
    b[i] = get_n (address + i, 1);
}

int
sign_ext (int v, int bits)
{
  if (bits < 32)
    {
      v &= (1 << bits) - 1;
      if (v & (1 << (bits - 1)))
	v -= (1 << bits);
    }
  return v;
}

/* The upstream simulator tracks pushed-PC provenance; real silicon doesn't. */
void mem_set_content_type (int address, enum mem_content_type type) {}
void mem_set_content_range (int s, int e, enum mem_content_type type) {}
enum mem_content_type mem_get_content_type (int address) { return MC_PUSHED_PC; }

/* Watchpoints: detach a RAM page so its accesses go through the MMIO
   callbacks (host keeps the contents); reattach restores the fast path. */
uint8_t *
rxc_detach (uint32_t address)
{
  uint32_t p = address >> PAGE_BITS;
  uint8_t *h = page_ptr[p];
  page_ptr[p] = NULL;
  return h;
}

void
rxc_attach (uint32_t address, uint8_t *host)
{
  page_ptr[address >> PAGE_BITS] = host;
}

/* Snapshot load: guest memory was replaced wholesale, so drop every
   decoded instruction (the decoded ops themselves are leaked: a load
   happens once per process).  */
void
rxc_flush_dcache (void)
{
  for (uint32_t p = 0; p < NPAGES; p++)
    page_dcache[p] = NULL;
}
