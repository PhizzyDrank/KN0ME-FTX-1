/* Theme sets with a light page.  Set 0 is the radio as it was: every hook here lets it pass.  In a light set Yaesu's painters and
 * ours still ask for their dark colours; what reaches the screen is translated at the few routines everything goes through (fill, clear, sprite,
 * raw block, text), and the settings' own colours come from the set's tables (light_sets.h).  Black stays 0 on the upper layers (see-through) and is
 * the page on the lowest. */
#pragma once
#include "stock.h"
typedef struct { u8 r, g, b; } lrgb;
typedef struct { u8 n; lrgb c[5]; char name[9]; } lfreq;
typedef struct { u16 ink, lit[16]; char name[9]; } ltext;
typedef struct { u8 n; lrgb c[5]; lrgb trace; char name[9]; } lsig;
typedef struct { u8 f, d, a; char name[9]; } ltheme;
/* what styles share: the light one has the light styles' colours, the dark one is the radio's own tables (no lpool for it) */
typedef struct { lfreq freq[32]; ltext text[15]; lsig scope[18], audio[18]; ltheme theme[18]; } lpool;
/* a style: page, boxes, keys, bars */
typedef struct { lrgb p0, p1, pane, key[16], bar[16], low, line, label, dim, off, koff, mark, air, rest,         /* ... air, rest: the digits on the air, and of Yaesu's dimmed VFO */
    mid0, mid1,                                 /* raised or picked surfaces */
    g1, g2,                                     /* the weakest grey of a surface, of a letter */
    hue, sel, barink; u8 glow, tint;            /* a coloured mark not lit; the picked key, 0 T-COLOR's; letters on the bar; picked = filled, white words; follows T-COLOR */
    char name[9]; const lpool *pool; } lset;
/* at a fixed place, for freq/ (its own link) */
typedef struct {
    u32 set;                                    /* 0 dark, else SETS[set - 1] */
    const lset *s;
    u32 (*page)(int y);                         /* the page's colour in row y */
    u32 (*freq)(int style, int y, int h);       /* F-COLOR's shade */
    u32 (*sig)(int audio, int c, int i);        /* D- or A-COLOR's shade, i 0 strong to 63 weak */
    void (*want)(u32 set);                      /* what MAIN's frame says */
    u32 (*trace)(int audio, int c);
    u32 d;                                      /* D-COLOR in use, 0-17 */
    u32 (*mixc)(u32 a, u32 b, int k);           /* 0 a ... 31 b */
    u32 (*textc)(int tile);                     /* T-COLOR by its dialog's tile */
    u32 (*colour)(const lset *k, int what, int c, int i, int h);      /* a shade in any style, in use or not: what 0 F-COLOR's row i of h, 1 D-, 2 A-COLOR's shade i (look_page.inc) */
    int dy;                                     /* a canvas's first row on the screen, while one is painted (scope_line.inc) */
} lapi;
#define LT ((lapi *)0x605F46E0u)
#define PALE 5                                  /* the first light style; the ones below it have dark pages and the radio's own text, frequency, scope and audio colours */
#define STYLED (LT->set)                        /* any but DARK */
#define LIGHT (LT->set >= PALE)
#define LIT_C 0x10000u                          /* a colour not to be translated */
u32 lt_s(u32 c);                                /* a surface's colour in the set (dark: itself) */
u32 lt_i(u32 c);                                /* a letter's or line's */
u32 lt_key(int i, int h);                       /* a key's face, row i of h */
u32 lt_litkey(int i, int h);
u32 lt_ib(u32 c);                               /* a letter's on the top bar */
u32 lt_hd(int y);                               /* a header box's second row (screen row y): known by it */
/* Backgrounds whose ATT row and header stand open: no keys' faces, the page itself, a thin rule where two cells meet.  A choice of each background's */
extern const volatile u32 lt_opens;             /* a bit per style, 0 DARK */
#define OPEN (lt_opens >> LT->set & 1)
u32 lt_ground_at(int y);                        /* the open ground in row y; never 0: that is "cleared" */
void lt_open(u16 *fb, int y, int x, int w, int h);      /* that ground, the page to the pixel */
void lt_soft_rules(u16 *fb, int lo, int hi);    /* the soft keys' lines, on a page as white as they are */
void lt_rule(u16 *fb, int y, int x, int h);     /* the rule, one pixel wide */
u32 lt_ofb(void);                               /* a segment that is off, on the bar */
int lt_glow(void);                              /* a picked key is filled, its words white */
int lt_ground(const u16 *fb);                   /* GR0? */
void lt_page_rect(u16 *fb, int y, int x, int w, int h);
void lt_sprite(u16 *fb, int y, int x, const void *s, int under);
void lt_fill(u16 *fb, u32 c, int y, int x, int w, int h);
void lt_forget(void);
void lt_tint(u32 f);
extern u8 lt_t;                                 /* T-COLOR's saved value */
u32 lt_pane(void);                              /* the panes' (scope, waterfall) */
u32 lt_ofs(void);                               /* a segment that is off */
u32 lt_bar(int y);                              /* the top bar's colour in row y; dark: its grey */
static inline u32 lt_bg(u32 b, int y) { return b ? b : LIGHT ? LT->page(y + LT->dy) : 0; }       /* what a letter's edge is mixed with */
u32 lt_rise(int i, int n);
#define HD_LIT(y) lt_hd(y)
#define LCODE __attribute__((section(".light.text"), noinline))
#define LDATA __attribute__((section(".light.rodata")))
#define LVAR  __attribute__((section(".light.data")))
