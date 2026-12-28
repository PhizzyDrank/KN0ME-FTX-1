/* SQ9PD DISPLAY V5 (RZ/A1H, image at 0x60400000): stock routines and state
 * used by the KN0ME payload.  Addresses are image offsets + 0x60400000;
 * all of them are ARM-mode functions. */
#pragma once
#include <stdint.h>
typedef uint8_t u8; typedef int8_t s8; typedef uint16_t u16; typedef uint32_t u32;

#define IMG(off) (0x60400000u + (off))

/* Last full state frame from MAIN: [0] = cmd (0x20/0x30/0x31/0x37 ...),
 * data byte k at [1 + k]. */
#define MIRROR        ((volatile const u8 *)0x60935BB4u)
#define FRAME(k)      (MIRROR[1 + (k)])
/* MAIN's meter block is in this frame (patches/kn0me/main/010).  Not on the PMG page (layout 4): its channels
 * are at 0x7B-0x9A, and with five of them byte 0x7B is 0xC5, our marker, by itself. */
#define RAW_FRAME(cmd) ((u8)((cmd) - 0x43) < 3)                /* 0x43-0x45: the SD card's files, not a state */
#define METER_BLOCK() (!RAW_FRAME(MIRROR[0]) && FRAME(0) != 4 && FRAME(0x7B) == 0xC5)
/* The PMG page's frames have Yaesu's channels there: its readings come in turns with the names, into chaotic_mb (custom.c) */
extern u8 chaotic_mb[15];                                     /* data 0x7B-0x89 as it was, or is */
#define ON_PMG()      (FRAME(0) == 4 && (FRAME(0x9B) & 0xC0) == 0xC0)
#define METERS()      (METER_BLOCK() || (ON_PMG() && chaotic_mb[0] == 0xC5))
#define READING(k)    (FRAME(0) == 4 ? chaotic_mb[(k) - 0x7B] : FRAME(k))

/* Meter slots: u16 {x, y} per slot index (the stock meter routine's r0;
 * dual/stacked use 2 and 3, single uses 0).  Needles go on the OIR layer
 * (double-buffered, handle at 0x607C4BAC); the scale art on GR0 (handle 0)
 * at ART_POS, 280 x 56. */
#define METER_POS     ((volatile const u16 *)0x607C4FA0u)
#define ART_POS       ((volatile const u16 *)0x607C4F50u)
#define METER_FB_HANDLE (*(volatile const u32 *)0x607C4BACu)
#define GR0_HANDLE    0

/* Scale-art updater: compares two state frames (cmd byte first) and redraws
 * a slot's meter art on GR0; force != 0 redraws unconditionally. */
typedef void (*art_update_t)(const u8 *now, const u8 *before, int force, int slot);
#define art_update ((art_update_t)IMG(0x61FC8))

typedef u16 *(*fb_from_handle_t)(u32 handle);
#define fb_from_handle ((fb_from_handle_t)IMG(0x448B8))

/* slot -> VFO block (0/1); second arg = frame byte 0xA3 & 0x80 */
typedef int (*slot_block_t)(int slot, int flag);
#define slot_block ((slot_block_t)IMG(0x25838))

/* fill_rect(fb, rgb565, y, x, w, h) */
typedef void (*fill_rect_t)(u16 *fb, u32 color, int y, int x, int w, int h);
#define fill_rect ((fill_rect_t)IMG(0x625A0))

/* DigiType text: fb, UTF-16 glyphs, count, size, line, fg, bg, x, y,
 * align (bit0 left, bit2 right, 0 centre), 0, 1 */
typedef int (*draw_text_t)(u16 *fb, const u16 *glyphs, int n, int size, int line,
                           u32 fg, u32 bg, int x, int y, int align, int a6, int a7);
void chaotic_glyph_now(int g);
void chaotic_glyph(u16 *fb, int g, int x1, int y, int z);     /* splash.c */
extern u8 chaotic_who[12];                                     /* splash.c: the call, ten letters; [11] GLYPH, kept up by rd_status.c */
void chaotic_park(u16 *fb, int how, int x, int y, int z, u32 c);
#define FN_PARK 0x1A                                          /* PARK FUNC: make_main_custom.py; its value is one letter, 1-3 */
#define draw_text ((draw_text_t)IMG(0x23D64))
typedef void (*copy_t)(void *, const void *, u32);
#define stock_copy ((copy_t)IMG(0xBDC20))          /* Yaesu's memcpy: whole words, its destination aligned first, so also to the framebuffer */

#define SCREEN_W 800
/* big arrays that are always written before they are read: behind the image, not in it (payload.ld, .ram). Not zero at power-up. */
#define WORKROOM __attribute__((section(".ram,\"aw\",%nobits@")))


/* ---- S-35190A RTC on P2 (stock bit-bang driver at image 0x13318-0x13418).
 * Wire bytes are sent LSB first, so command bytes are bit-reversed:
 * 0x76 / 0xF6 = write / read the 8-bit free register (command 111). */
#define RTC_MUTEX     (*(volatile const u32 *)0x607C02A8u)
#define RTC_PORT      (*(volatile u32 *)0xFCFE3108u)       /* P2 set/reset (PSR2) */
#define RTC_CS_ON     0x80008u
#define RTC_CS_OFF    0x80000u
typedef int  (*mtx_lock_t)(u32 id, int timeout);
typedef int  (*mtx_unlock_t)(u32 id);
typedef void (*rtc_delay_t)(int n);
typedef void (*rtc_send_t)(int byte);
typedef void (*rtc_read_t)(u8 *buf, int n);
typedef void (*rtc_write1_t)(int index, int value);  /* sends {index|6, value} */
#define mtx_lock   ((mtx_lock_t)IMG(0x7B160))
#define mtx_unlock ((mtx_unlock_t)IMG(0x7C0D0))
#define rtc_delay  ((rtc_delay_t)IMG(0x13318))
#define rtc_send   ((rtc_send_t)IMG(0x1333C))
#define rtc_read   ((rtc_read_t)IMG(0x13418))
#define rtc_write1 ((rtc_write1_t)IMG(0x134A0))

/* Frame data 0x7A bit 2: the radio's 100 W configuration (SPA-1 amplifier).
 * The stock dial art switches with it (image 0x62054): PO 0-15 W -> 0-150 W,
 * ID 0-3 A -> 0-25 A. */
#define HIGH_POWER()  (FRAME(0x7A) & 4)

/* µITRON system time: kernel tick handler (image 0x7D638) adds one per
 * 10 ms tick; the timer queue (0x7D774) reads it as "now". */
#define TICK          (*(volatile const u32 *)0x607C05BCu)
/* Touch pen state: 1 while the pen is down; the touch task clears it at
 * pen-up (image 0x41F8; getter 0x4208). */
#define PEN_DOWN      (*(volatile const u32 *)0x607C003Cu)
