/* KN0ME-FTX-1: ICOM-style bar meters for the FTX-1 DISPLAY (SQ9PD V5).
 *
 * Replaces the needle meter routine (image 0x61B64, one call per meter
 * slot) while the METER STYLE setting is ICOM and MAIN carries the KN0ME
 * meter block (marker 0xC5 at frame byte 0x7B, eleven readings at
 * 0x7C-0x86; patches/kn0me/main/010_all_meters.json).  Otherwise the
 * stock routine runs unchanged.
 *
 * Receive: S bar of 16 segments, one per S unit (S0-S9, +10 to +60), a peak mark in the gap after
 * the peak's segment, S-unit and dBm readout, and the VOL row as a thin track with an amber fill.
 * Transmit (the VFO block's digits are red: byte 0xA6 bits 0-2 are 2), on that VFO's slot:
 * Po, SWR, ALC and COMP bars with readouts, and a PEP tick on the Po bar
 * (the Po readout then shows the held peak).  The FM modes send constant
 * power, so ALC and COMP say nothing there: PO and SWR take the whole area.
 * Tapping a meter cycles the peak mode; a long press flips the style (style.c).
 *
 * Raw bytes map to bar length exactly as the stock needle maps them to its
 * tip (4..240 linear), and readouts use the stock scale marks, so both
 * styles read the same. */
#include "stock.h"
#include "light.h"
#include "look.h"
#include "scale_font.h"
#define sprite ((void (*)(u16 *fb, int y, int x, const ysprite_t *))IMG(0x62818))   /* the stock sprite routine */

/* ---- settings and state (stored in the image: nothing zeroes this) -- */
volatile u8 chaotic_meter_style = KN0ME_DEFAULT_STYLE;   /* 0 YAESU, 1 ICOM; style.c */
volatile u8 chaotic_look;        /* look.h */
static u8 vol_off[10];           /* the stock VOL row of this slot is not on screen: our picture is there */
static u8 art_hidden[10];        /* GR0 shows no dial for this slot (ICOM)  */
static u8 ours[10];              /* our drawing is on this slot: wipe it before the needle runs */
static u8 peak[10], peak_age[10], shown[10];
static u8 po_peak[10], po_age[10];

/* Peak mode, one for all meters (style.c cycles and stores it):
 * 0 = 1 s hold (red tick), 1 = hold until the next tap (amber), 2 = off. */
volatile u8 chaotic_peak_mode;
#define PK_1S   0
#define PK_HOLD 1
#define PK_OFF  2
#define PEAK_HOLD_CALLS 30      /* meter calls per slot in ~1 s */

/* track a peak of `raw` in *pk / *age by the current mode */
static int peak_of(u8 *pk, u8 *age, int raw)
{
    int m = chaotic_peak_mode;
    if (raw >= *pk || (m == PK_1S && *age >= PEAK_HOLD_CALLS)) { *pk = (u8)raw; *age = 0; }
    else if (*age < 255) (*age)++;
    return *pk;
}

#define STYLE_ICOM 1

/* frame bytes of the KN0ME meter block */
#define MB_SWR  0x7C
#define MB_ALC  0x80
#define MB_PO   0x81
#define MB_COMP 0x83
#define NEEDLE  0xCE            /* per VFO block: the stock needle's reading (S on receive).  The S bar
                                 * reads this, not the meter block's S bytes 0x85/0x86: those are in
                                 * fixed receiver order, while MAIN puts the active receiver in block 0 */
#define BLK_STRIDE 0x4C         /* per-VFO-block stride in the state frame */
#define BLK_MODE 0xA2           /* bits 0-4: mode code */
#define FM_MODES (1u << 6 | 1u << 7 | 1u << 10 | 1u << 11 | 1u << 17 | 1u << 18)
#define BLK_RX  0xA6            /* bits 0-2: digit colour code, 2 (red) = transmitting;
                                 * the other codes follow the FREQUENCY COLOR setting */
#define TXING(blk) (FRAME(0) == 4 ? FRAME(0x9B) >> 5 & 1 : (FRAME(BLK_RX + BLK_STRIDE * (blk)) & 7) == 2)      /* PMG: no red digits, a bit of ours */
/* no meter on that VFO (0xCD, bits 0-2 are 7): Yaesu greys its dial, we our S meter.  In split that is the TX VFO
 * while receiving, though its digits are red then too, and the receiving VFO while on the air. */
#define IDLE(blk) ((FRAME(0xCD + BLK_STRIDE * (blk)) & 7) == 7)

/* colours, RGB565 (0x0001 = opaque black: 0 is the layer's transparent key) */
#define C_BG    0x0001
#define C_WHITE 0xFFFF
#define C_BLUE  0x633F          /* the stock scale blue */
#define C_RED   0xE020
#define C_AMBER 0xFE20
#define C_GREY  0x9CD5
#define C_AMB   0xF4A5          /* the soft keys' amber (245,150,40): the VOL level, a held peak */
#define C_UNLIT 0x2146          /* an unlit segment (38,40,48) */
#define C_UNLIT9 0x1906         /* one past S9 (30,34,52) */
#define C_SKY   0x7D5F          /* lit past S9 (120,170,255) */
/* Past S9 the RX meters take their VFO's digit colour (FREQUENCY COLOR): figures, lit, unlit, blue's row C_BLUE, C_SKY, C_UNLIT9 */
#include "tint_table.h"
static const u16 *m_tint = TINT[0];     /* the slot being drawn: set by chaotic_meter() */
#define C_OVER  m_tint[0]
extern u16 chaotic_amber; extern u8 chaotic_tints;                   /* T-COLOR (custom.c) */
extern u8 chaotic_under;                                             /* what the value banner stands on (custom.c) */
#define C_VOL   (chaotic_amber == 0xFC00 ? C_AMB : chaotic_amber)
#define C_TRACK 0x31A7          /* the VOL track (52,54,62) */

/* ---- geometry (relative to the slot origin; stock clears 280 x 53) -- */
#define RD_WIDE (!(FRAME(0) & ~8))               /* single: 0, or 8 with MULTI or CW DECODE, the same header */
#define GHZ     (FRAME(0xA7) >> 4)                 /* 1 GHz and up: a small 1 stands before the frequency (freq/digits.c), from x 304 in single */
#define AREA_W  (RD_WIDE ? GHZ ? 296 : 306 : 280)  /* 306 = the scale art on GR0 */
#define AREA_H  70              /* transmit: the dial art and the VOL row under it */
#define ART_H   56              /* the dial art alone, all that receive uses */
#define VOL_Y   56              /* stock "VOL" label (GR0), below the art   */
#define VOL_W   38
#define VOL_H   15
#define BAR_X   22
#define BAR_W   (RD_WIDE ? 205 : 178)             /* 16 segments, pitch (w + 3) / 16, 3 px gaps: 11 here, 9 on TX, 8 in FM */
#define SEG_N   16
#define RD_X    (RD_WIDE ? 236 : 206)             /* receive readouts, left-aligned beside the bar: room for "-127dBm" */
#define TX_LBL_X 2
#define TX_BAR_X 62
#define TX_BAR_W (RD_WIDE ? 173 : 144)
#define TX_RD_X (RD_WIDE ? 238 : 210)             /* transmit readouts */
#define FM_BAR_W (RD_WIDE ? 155 : 126)            /* FM transmit: PO and SWR only, twice the height */
#define FM_RD_X (RD_WIDE ? 222 : 194)
#define FM_ROW  35
#define TX_ROW  17              /* transmit: four rows; the text is capitals and digits, 14 px tall at size 20 */

/* ---- arithmetic helpers ------------------------------------------- */
static int clampi(int v, int lo, int hi) { return v < lo ? lo : v > hi ? hi : v; }

/* stock needle: bytes 4..240 sweep the whole scale */
static int frac_px(int v, int w) { return clampi((v - 4) * w / 236, 0, w); }

typedef struct { u8 raw; short val; } mark_t;

/* piecewise-linear interpolation over stock scale marks, result in val units */
static int interp(const mark_t *m, int n, int v)
{
    if (v <= m[0].raw) return m[0].val;
    for (int i = 1; i < n; i++)
        if (v <= m[i].raw)
            return m[i-1].val + (m[i].val - m[i-1].val) * (v - m[i-1].raw) / (m[i].raw - m[i-1].raw);
    return m[n-1].val;
}

/* the S marks are on the dial's outer arc, read off the art; the others on the inner one, from MAIN's own formulas */
static const mark_t S_UNITS[] = {{21,10},{51,30},{76,50},{100,70},{124,90}};       /* S x10 */
static const mark_t S_OVER[]  = {{124,0},{157,20},{194,40},{234,60}};             /* dB    */
static const mark_t PO_W[]    = {{0,0},{53,5},{68,10},{92,20},{109,30},{126,40},{136,50},{189,100},{245,150}};     /* W (SPA-1), W x10 (field unit) */
static const mark_t SWR_10[]  = {{0,10},{14,11},{28,12},{40,13},{56,15},{85,20},{123,30},{141,40},{158,50}};      /* x10   */
static const mark_t COMP_DB[] = {{0,0},{103,10},{190,20},{248,30}};       /* dB    */
#define S9_RAW   124
/* an S byte in dBm: S9 = -73, 6 dB an S unit */
int chaotic_dbm(int raw)
{
    return raw <= S9_RAW ? -73 - 6 * (90 - interp(S_UNITS, 5, raw)) / 10 : -73 + interp(S_OVER, 4, raw);
}
#define SWR_INF  159
#define SWR_AMBER 56            /* 1.5 */
#define SWR_RED  123            /* 3 */
#define ALC_RED  137            /* start of the stock ALC zone art */

/* ---- text ------------------------------------------------------------ */
static u16 gbuf[16];

static int put(u16 *g, int n, const char *s) { while (*s && n < 15) g[n++] = (u8)*s++; return n; }
static int put_int(u16 *g, int n, int v)
{
    char t[8]; int k = 0;
    if (v < 0) { g[n++] = '-'; v = -v; }
    do { t[k++] = '0' + v % 10; v /= 10; } while (v && k < 7);
    while (k && n < 15) g[n++] = t[--k];
    return n;
}
static int put_tenths(u16 *g, int n, int v10)       /* "6.0" */
{
    n = put_int(g, n, v10 / 10);
    g[n++] = '.'; g[n++] = '0' + v10 % 10;
    return n;
}

static void text(u16 *fb, const u16 *g, int n, int size, u32 fg, int x, int y)
{
    if (n > 0) draw_text(fb, g, n, size, size, fg, C_BG, x, y, 1, 0, 1);
}
static void label(u16 *fb, const char *s, int size, u32 fg, int x, int y)
{
    text(fb, gbuf, put(gbuf, 0, s), size, fg, x, y);
}

/* ---- change-only drawing -------------------------------------------
 * OIR is double-buffered, but after each flip the stock code copies the
 * shown buffer into the new back buffer, so what was drawn last frame is
 * still there and one record per slot describes it.  A full face is drawn only when the record is invalid (first
 * time, RX<->TX, layout or style change, slot skipped, or the buffer was
 * cleared by someone else: a sentinel pixel in the area's top-right
 * corner); otherwise only bar segments that changed state, the moving peak
 * tick and readouts whose text or colour changed are repainted. */
#define FACE_RX 1
#define FACE_TX 2
#define FACE_FM 3               /* transmit in an FM mode */
#define FACE_IDLE 16            /* + look: the greyed S meter of a VFO with no meter (IDLE) */
#define SENTINEL 0x0021         /* opaque near-black, never drawn otherwise */
#define NO_PEAK 0xFF
#define GAP_MAX 8               /* meter calls (all slots) before a record goes stale */

typedef struct {
    u8 face, peak, lit[4];
    u32 rd[4];                  /* readout key: hash of glyphs + colour */
} rec_t;
static rec_t rec[10];
static u32 seen[10], calls;     /* meter-call counter at each slot's last call */
static u8 last_layout = 0xFF, last_mode;

static void invalidate(int slot) { rec[slot].face = 0; }
/* The single layout's slots (0 and 1, Yaesu's place y 58) sit this much lower in ICOM style, midway
 * between the MAIN VFO tag and the ATT row.  Their VOL row is then ours too. */
#define SINGLE_DY 8
static int slot_dy(int slot) { return slot < 2 ? SINGLE_DY : 0; }
static int area_h(int slot) { return rec[slot].face == FACE_IDLE ? ART_H : rec[slot].face > 3 ? 73 : rec[slot].face >= FACE_TX ? AREA_H : ART_H; }   /* > 3: looks.h */
static int moving_h(int slot)                                      /* its rows on the moving layer */
{
    int f = rec[slot].face;
    return f == FACE_TX ? 52 : f == FACE_FM ? 36 : 56;
}

static int overlaps(int x, int y, int w, int h, int rx, int ry, int rw, int rh)
{
    return x < rx + rw && rx < x + w && y < ry + rh && ry < y + h;
}

/* The stock rectangle clear (image 0x62504) is about to erase (x, y, w, h):
 * anything of ours under it gets a full redraw next time.  */
void chaotic_topbar_damage(int x, int y, int w, int h);
void chaotic_rd_header_damage(u16 *fb, int x, int y, int w, int h);
void chaotic_dv_damage(int x, int y, int w, int h);
void chaotic_damage(u16 *fb, int y, int x, int w, int h)
{
    chaotic_rd_header_damage(fb, x, y, w, h);
    int still = fb == fb_from_handle(GR0_HANDLE);              /* our lowest rows are on that layer: "two layers" below */
    for (int s = 0; s < 10; s++)
        if (rec[s].face && overlaps(x, y, w, h, ART_POS[s * 2], ART_POS[s * 2 + 1] + slot_dy(s), AREA_W, still ? area_h(s) : moving_h(s)))
            invalidate(s);
    if (still) chaotic_dv_damage(x, y, w, h);
    chaotic_topbar_damage(x, y, w, h);
}

static u16 *px(u16 *fb, int x, int y) { return fb + y * SCREEN_W + x; }

/* ---- two layers ----------------------------------------------------------
 * The stock filter painter (image 0x266D8) wipes rows 58-69 of both meter areas on
 * the moving layer (OIR) at every tick, just before the meters are drawn: whatever is
 * there needs drawing again each time.  Our lowest rows therefore go to the still layer
 * (GR0), the one Yaesu's dial and VOL are on: from SPLIT in the looks, the whole last
 * row in the LED look's transmit faces. */
#define LOOK_H   73              /* all a meter may use: to the last row of the filter box beside it */
#define SPLIT    56
#define LED_SPLIT(face) ((face) == FACE_FM ? 36 : 52)
static u16 *l_gr0; static int l_split;                           /* set for each slot: look_at() */
static u16 *AT(u16 *fb, int x, int y) { return px(y >= l_split ? l_gr0 : fb, x, y); }
/* Colour 0 through the stock fill is the stock clear, whose hook would mark our own meter for a full redraw. */
static void fil(u16 *fb, u32 c, int x, int y, int w, int h)
{
    if (w <= 0 || h <= 0) return;
    if (c) {
        int up = clampi(l_split - y, 0, h);
        if (up) fill_rect(fb, c, y, x, w, up);
        if (up < h) fill_rect(l_gr0, c, y + up, x, w, h - up);
        return;
    }
    if (STYLED) {
        int up = clampi(l_split - y, 0, h);
        if (up < h) { lt_page_rect(l_gr0, y + up, x, w, h - up); h = up; }
        if (h && lt_ground(fb)) { lt_page_rect(fb, y, x, w, h); return; }
    }
    for (; h--; y++) { u16 *p = AT(fb, x, y); for (int i = 0; i < w; i++) p[i] = 0; }
}
static void look_at(int ay, int split) { l_gr0 = fb_from_handle(GR0_HANDLE); l_split = ay + split; }
/* a slot's whole place, on both layers: the dial art's rows of the still one are chaotic_art's */
/* Moved down by dy (SINGLE_DY), it also takes the strip it left at Yaesu's place, where the needle
 * draws, and the still layer's rows from the LED transmit faces' split, below Yaesu's dial art. */
/* In the single layout (dy) it starts 2 px left of the slot (x 4): the needle's art reaches x 3 and text's antialiased
 * edge x 2-3, and nobody else draws there; otherwise a full redraw left a needle pixel and drew the captions' edge twice. */
static void look_clear(u16 *fb, int ax, int ay, int dy)
{
    int still = dy ? LED_SPLIT(FACE_FM) : SPLIT, l = dy && ax >= 2 ? 2 : 0;
    look_at(ay, LOOK_H); fil(fb, 0, ax - l, ay - dy, AREA_W + l, LOOK_H + dy);
    look_at(ay, 0); fil(fb, 0, ax - l, ay + still, AREA_W + l, LOOK_H - still);
}

/* ---- bars ------------------------------------------------------------- */
/* 16 segments with 3 px gaps; from segment t1 lit c1 (unlit d1), from t2 lit c2 */
typedef struct { short dx, dy, w, h, t1, t2; u16 c1, c2, d1; } bar_t;

static int pitch(const bar_t *b) { return (b->w + 3) / SEG_N; }
/* segments lit for a raw byte: the stock needle's sweep (4..240) in sixteenths */
static int lit_raw(int raw) { return clampi(((raw - 4) * SEG_N + 235) / 236, 0, SEG_N); }
static void seg(u16 *fb, const bar_t *b, int x, int y, int k, int lit)
{
    u32 c = !lit ? (k >= b->t1 ? b->d1 : C_UNLIT) : k >= b->t2 ? b->c2 : k >= b->t1 ? b->c1 : C_WHITE;
    fill_rect(fb, c, y + b->dy, x + b->dx + pitch(b) * k, pitch(b) - 3, b->h);
}
/* repaint segments [from, to) for `lit` lit segments */
static void segs(u16 *fb, const bar_t *b, int x, int y, int from, int to, int lit)
{
    for (int k = from; k < to && k < SEG_N; k++) seg(fb, b, x, y, k, k < lit);
}
/* move a bar from `old` lit segments to `lit`; returns 1 if anything changed */
static int bar_to(u16 *fb, const bar_t *b, int x, int y, u8 *old, int lit)
{
    if (*old == lit) return 0;
    segs(fb, b, x, y, *old < lit ? *old : lit, *old < lit ? lit : *old, lit);
    *old = (u8)lit;
    return 1;
}

/* ---- readouts ---------------------------------------------------------- */
static u32 key(const u16 *g, int n, u32 c)
{
    u32 h = 2166136261u ^ c;
    for (int i = 0; i < n; i++) h = (h ^ g[i]) * 16777619u;
    return h;
}
/* The top Yaesu's text routine takes for a readout's strings: a 0's, measured once for each size, so that the digits in it
 * do not move the line (hook_text.S). */
volatile int chaotic_text_top;
static signed char top[26];                     /* by size; 0: not measured yet, -1: no answer, as Yaesu's */
static void measure(u16 *fb, int size, int x, int y)
{
    if (top[size]) return;
    const u16 zero = '0';
    chaotic_text_top = -1;
    text(fb, &zero, 1, size, C_BG, x, y);       /* draws nothing (the emulator's stand-in: a 0, white in a light style, so before the ground is cleared) */
    top[size] = (signed char)chaotic_text_top;
}
static void readout_text(u16 *fb, const u16 *g, int n, int size, u32 c, int x, int y)
{
    measure(fb, size, x, y);
    chaotic_text_top = top[size] > 0 ? top[size] : 0;
    text(fb, g, n, size, c, x, y);
    chaotic_text_top = 0;
}
/* left-aligned at x + dx; when it changes, the old text is cleared from
 * 2 px above y (glyphs reach 1 px above it) down h rows, to the area's edge */
static void readout(u16 *fb, u32 *old, const u16 *g, int n, int size, u32 c, int x, int dx, int y, int h)
{
    u32 k = key(g, n, c);
    if (*old == k) return;
    measure(fb, size, x + dx, y);
    fill_rect(fb, C_BG, y - 2, x + dx, AREA_W - dx - 2, h);
    readout_text(fb, g, n, size, c, x + dx, y);
    *old = k;
}

/* ---- the two faces --------------------------------------------------- */
#define RX_DY 1                 /* the S face fills the art area: scale, ticks, bar */

static bar_t S_BAR_ = {BAR_X, 14, 178, 30, 10, SEG_N, C_SKY, C_SKY, C_UNLIT9};
#define S_BAR (*(S_BAR_.w = (short)BAR_W, S_BAR_.c1 = S_BAR_.c2 = m_tint[1], S_BAR_.d1 = m_tint[2], &S_BAR_))
/* where each S segment lights: the stock scale marks (S_UNITS, S_OVER) for S0-S9, then +10 to +60 dB */
static const u8 S_AT[SEG_N] = {6, 21, 36, 51, 64, 76, 88, 100, 112, 124, 141, 157, 176, 194, 214, 234};
static int s_lit(int raw) { int n = 0; while (n < SEG_N && raw >= S_AT[n]) n++; return n; }

/* Move a bar's peak mark (2 px wide, h tall at dy) to the gap after segment n - 1, from the gap of
 * *old (NO_PEAK or 0 lit: none).  It stands in a gap, so segment repaints never cover it.  White in
 * 1 s mode, amber in hold mode: red is for transmit. */
static void tick_to(u16 *fb, const bar_t *b, int x, int y, u8 *old, int n, int dy, int h)
{
    if (!n) n = NO_PEAK;
    if (*old == n) return;
    int gx = x + b->dx + pitch(b) - 3;                     /* the gap after segment 0 */
    if (*old != NO_PEAK) fill_rect(fb, C_BG, y + dy, gx + pitch(b) * (*old - 1), 2, h);
    if (n != NO_PEAK) fill_rect(fb, chaotic_peak_mode == PK_HOLD ? C_AMB : C_WHITE, y + dy, gx + pitch(b) * (n - 1), 2, h);
    *old = (u8)n;
}

/* No scale figures over the bar: the readout beside it gives the S level. */
static void rx_static(u16 *fb, int x, int y)
{
    sprite(fb, y + 21, x + 3, &scS);                       /* a sprite, not text: its middle is the bar's */
}

static void draw_rx(u16 *fb, rec_t *r, int full, int slot, int x, int y, int raw)
{
    y += RX_DY;
    /* fast attack, gentle decay; peak by the tap-selected mode */
    int v = shown[slot];
    v = raw > v ? raw : v - (v - raw + 3) / 4;
    shown[slot] = (u8)v;
    if (full && chaotic_peak_mode == PK_1S) peak[slot] = 0;    /* no stale 1 s peak from before */
    peak_of(&peak[slot], &peak_age[slot], raw);

    const bar_t *b = &S_BAR;
    int lit = s_lit(v);
    int pk = chaotic_peak_mode == PK_OFF ? NO_PEAK : s_lit(peak[slot]);
    if (full) {
        rx_static(fb, x, y);
        segs(fb, b, x, y, 0, SEG_N, lit);
        r->lit[0] = (u8)lit;
        r->peak = NO_PEAK;
        r->rd[0] = r->rd[1] = 0;
    }
    bar_to(fb, b, x, y, &r->lit[0], lit);
    tick_to(fb, b, x, y, &r->peak, pk, 12, 34);

    int n;
    if (raw <= S9_RAW) {
        n = put(gbuf, 0, "S");
        n = put_int(gbuf, n, interp(S_UNITS, 5, raw) / 10);
    } else {
        n = put(gbuf, 0, "S9+");
        n = put_int(gbuf, n, interp(S_OVER, 4, raw));
    }
    readout(fb, &r->rd[0], gbuf, n, 20, C_WHITE, x, RD_X, y + 16, 19);
    n = put_int(gbuf, 0, chaotic_dbm(raw));
    n = put(gbuf, n, "dBm");
    readout(fb, &r->rd[1], gbuf, n, 14, LIGHT ? 0xB5D8 : C_GREY, x, RD_X, y + 37, 15);      /* a light style: closer to its ink, the LCD washes it out */
}

/* No meter: the S meter greyed, every segment off, no figures.  Nothing in it moves, so only a full draw paints. */
static void draw_idle(u16 *fb, rec_t *r, int full, int slot, int x, int y)
{
    shown[slot] = 0;
    if (!full) return;
    y += RX_DY;
    rx_static(fb, x, y);
    for (int j = 14; j < 46; j++)                              /* the white S at two fifths */
        for (int i = 0; i < 18; i++) {
            u16 *p = px(fb, x + i, y + j); u32 c = *p;
            if (STYLED) { *p = (u16)LT->mixc(LT->page(y + j), lt_bg(c, y + j), 12); continue; }
            if (c != C_BG) *p = (u16)((c >> 11) * 2 / 5 << 11 | (c >> 5 & 63) * 2 / 5 << 5 | (c & 31) * 2 / 5);
        }
    segs(fb, &S_BAR, x, y, 0, SEG_N, 0);
    r->lit[0] = 0; r->peak = NO_PEAK; r->rd[0] = r->rd[1] = 0;
}

static void draw_tx(u16 *fb, rec_t *r, int full, int slot, int x, int y, int fm)
{
    int po = READING(MB_PO), swr = READING(MB_SWR), alc = READING(MB_ALC), comp = READING(MB_COMP);
    const int w = fm ? FM_BAR_W : TX_BAR_W, rows = fm ? 2 : 4, row = fm ? FM_ROW : TX_ROW;
    const int dy = fm ? 4 : 1, h = fm ? 26 : 12;                                     /* of the first bar */
    #define ZONE(raw) (((raw) - 4) * SEG_N / 236)    /* the segment a raw byte falls in */
    const bar_t B[4] = {
        {TX_BAR_X, dy,           w, h, SEG_N, SEG_N, 0, 0, C_UNLIT},                       /* PO   */
        {TX_BAR_X, dy + row,     w, h, ZONE(SWR_AMBER), ZONE(SWR_RED), C_AMB, C_RED, C_UNLIT},       /* SWR: amber 1.5, red (alarm) 3 */
        {TX_BAR_X, dy + 2 * row, w, h, ZONE(ALC_RED), SEG_N, C_RED, 0, C_UNLIT},          /* ALC: red (alarm) in the zone */
        {TX_BAR_X, dy + 3 * row, w, h, SEG_N, SEG_N, 0, 0, C_UNLIT},                       /* COMP */
    };
    const int raw[4] = {po, swr, alc, comp};
    u16 *low = fb_from_handle(GR0_HANDLE);         /* the last row is on the still layer: "two layers" above */
    #define ROW_FB(i) ((i) == rows - 1 ? low : fb)
    if (full) {
        static const char *const L[4] = {"PO", "SWR", "ALC", "COMP"};
        for (int i = 0; i < rows; i++) {
            label(ROW_FB(i), L[i], fm ? 24 : 18, C_WHITE, x, y + (fm ? 8 : 1) + row * i);
            int lit = lit_raw(raw[i]);
            segs(ROW_FB(i), &B[i], x, y, 0, SEG_N, lit);
            r->lit[i] = (u8)lit;
            r->rd[i] = 0;
        }
        r->peak = NO_PEAK;
    }
    for (int i = 0; i < rows; i++)
        bar_to(ROW_FB(i), &B[i], x, y, &r->lit[i], lit_raw(raw[i]));

    /* PEP: a tick on the Po bar, and the readout shows the held peak.  In
     * 1 s mode a new transmission starts fresh, not with the last one's PEP. */
    if (full && chaotic_peak_mode == PK_1S) po_peak[slot] = 0;
    int pep = peak_of(&po_peak[slot], &po_age[slot], po);
    int off = chaotic_peak_mode == PK_OFF;
    tick_to(fb, &B[0], x, y, &r->peak, off ? NO_PEAK : lit_raw(pep), dy - 2, h + 4);
    if (!off) po = pep;

    /* readouts: size, left edge, first row, rows cleared */
    const int rs = fm ? 25 : 20, rx = fm ? FM_RD_X : TX_RD_X, ry = y + (fm ? 8 : 1), rh = fm ? 23 : 17;
    int n;
    if (HIGH_POWER()) n = put_int(gbuf, 0, interp(PO_W, 9, po));      /* "100W" */
    else n = put_tenths(gbuf, 0, interp(PO_W, 9, po));               /* "6.0W" */
    n = put(gbuf, n, "W");
    readout(fb, &r->rd[0], gbuf, n, rs, C_WHITE, x, rx, ry, rh);

    if (swr >= SWR_INF) n = put(gbuf, 0, ">5");
    else n = put_tenths(gbuf, 0, interp(SWR_10, 9, swr));
    readout(ROW_FB(1), &r->rd[1], gbuf, n, rs, swr >= SWR_RED ? C_RED : C_WHITE, x, rx, ry + row, rh);
    if (fm) return;

    n = put(gbuf, 0, alc >= ALC_RED ? "HIGH" : "OK");
    readout(fb, &r->rd[2], gbuf, n, rs, alc >= ALC_RED ? C_RED : C_WHITE, x, rx, ry + 2 * row, rh);

    n = put_int(gbuf, 0, interp(COMP_DB, 4, comp)); n = put(gbuf, n, "dB");
    readout(low, &r->rd[3], gbuf, n, rs, C_WHITE, x, rx, ry + 3 * row, rh);   /* to the area's last row */
}

#include "looks.h"

/* Called in place of the stock meter routine.  Returns 0 to let the stock
 * routine draw (YAESU style, or MAIN without the KN0ME block). */
void chaotic_style_sync(void);
void chaotic_topbar(u16 *fb);
void chaotic_dv_panel(void);

/* The VFO block's mode code, as the stock mode box reads it: FM, FM-N,
 * DATA-FM, D-FM-N, C4FM and VW. */
static int fm_mode(int blk)
{
    return FM_MODES >> (FRAME(BLK_MODE + BLK_STRIDE * blk) & 0x1F) & 1;
}

static int icom_active(void)
{
    return chaotic_meter_style == STYLE_ICOM && METERS();
}
int chaotic_icom_active(void) { return icom_active(); }

/* For the meter gestures (style.c).  A slot counts as on screen when the
 * meter routine drew it within the last GAP_MAX calls, in either style. */
int chaotic_block_present(void) { return METERS(); }
int chaotic_meter_hit(int x, int y)
{
    for (int s = 0; s < 10; s++) {
        if (calls - seen[s] > GAP_MAX) continue;
        int ax = ART_POS[s * 2], ay = ART_POS[s * 2 + 1] + slot_dy(s);
        if (x >= ax && x < ax + AREA_W && y >= ay && y < ay + area_h(s)) return 1;
    }
    return 0;
}
/* On the air now: red digits alone are not enough, in split Yaesu keeps the TX VFO red on receive too. There that block's
 * meter code (0xCD, bits 0-2) is 7, no meter; it takes the meter's number when the radio keys. */
int chaotic_any_tx(void)
{
    for (int b = 0; b < 2; b++)
        if (TXING(b) && !IDLE(b)) return 1;
    return 0;
}

static u8 dial_slot, dial_tint[10];                     /* the needle's dial: past S9 in the VFO's digit colour, below */
/* Stock dial art (image 0x61F00: slot, scale, variant), on GR0.  In ICOM
 * style it does what the stock routine does first (clear its 280 x 56
 * rectangle) and draws no dial.  1 = handled here. */
int chaotic_art(int slot)
{
    if ((unsigned)slot >= 10) return 0;
    dial_slot = (u8)slot;
    if (!icom_active()) { art_hidden[slot] = 0; return 0; }
    fill_rect(fb_from_handle(GR0_HANDLE), 0, ART_POS[slot * 2 + 1], ART_POS[slot * 2], AREA_W, ART_H);
    art_hidden[slot] = 1;
    return 0x1;
}

/* Stock VOL row (image 0x61E20: label and level bar, GR0), after it has
 * drawn: in ICOM style the big italic label becomes a small one in the
 * meters' label column.  The level bar is left alone. */
/* 1: our picture is in this row, the stock painter is skipped (hook.S) */
int chaotic_vol_ours(int slot) { return icom_active() && (chaotic_look || ((unsigned)slot < 10 && (vol_off[slot] || slot_dy(slot)))); }
void chaotic_vol_after(int slot)
{
    if ((unsigned)slot >= 10 || !icom_active()) return;
    int what = FRAME(0xCD + BLK_STRIDE * (slot_block(slot, FRAME(0xA3) & 0x80) & 1)) >> 6;
    if (!what) return;
    u16 *gr0 = fb_from_handle(GR0_HANDLE);
    int ax = ART_POS[slot * 2], ay = ART_POS[slot * 2 + 1];
    fill_rect(gr0, 0, ay + VOL_Y, ax, VOL_W, VOL_H);
    label(gr0, what == 1 ? "VOL" : what == 2 ? "SQL" : "RF-G", 11, what == 1 ? C_WHITE : 0xFFE0, ax + TX_LBL_X, ay + VOL_Y + 3);
}

/* The LED look's VOL row, on GR0 where Yaesu's is: the small label (SQL and RF-G in Yaesu's
 * yellow), a 2-row grey track, the level as a 4-row amber block on it (grey when not live). */
static u16 vol_seen[10];
static void led_vol(int full, int slot, int ax, int ay, int blk)
{
    int f = FRAME(0xCD + BLK_STRIDE * blk) >> 5, what = f >> 1, lvl = FRAME(0xCF + BLK_STRIDE * blk) * (AREA_W - 46) / 255;
    u16 key = (u16)(f << 8 | lvl);
    if (!full && vol_seen[slot] == key) return;
    vol_seen[slot] = key;
    u16 *gr0 = fb_from_handle(GR0_HANDLE);
    look_at(ay, 0); fil(gr0, 0, ax, ay + VOL_Y, AREA_W, VOL_H);    /* not the stock clear: its hook would redraw the meter */
    if (!what) return;
    label(gr0, what == 1 ? "VOL" : what == 2 ? "SQL" : "RF-G", 11, what == 1 ? C_GREY : 0xFFE0, ax + TX_LBL_X, ay + VOL_Y + 3);
    fill_rect(gr0, C_TRACK, ay + VOL_Y + 8, ax + 39, AREA_W - 45, 2);
    if (lvl) fill_rect(gr0, f & 1 ? C_VOL : C_GREY, ay + VOL_Y + 7, ax + 39, lvl, 4);
}

static u8 tints[10];                                    /* chaotic_tints when this slot's tags and VOL were drawn */
/* The digit colour code of the slot's VFO (BLK_RX) to freq_palette's entry: 0 white, 1 orange, 3 blue, 5 teal, 6 grey,
 * 7 the setting in frame data 0x87.  2 (red: on the air, or the TX VFO in split) and 4 (Yaesu's dimmed VFO) are states,
 * not colours: the slot keeps the one it has.  1 = the entry changed, the meter wants a full redraw. */
static u8 tint_of[10];
static int tint_pick(int slot, int blk)
{
    static const s8 E[8] = {1, 2, -1, 0, -1, 3, 4, 99};                    /* 99: see 0x87 */
    int e = E[FRAME(BLK_RX + BLK_STRIDE * blk) & 7], was = tint_of[slot];
    if (e == 99) { int s = READING(0x87) & 31; e = TINT_OF(s); }
    if (e >= 0) tint_of[slot] = (u8)e;
    m_tint = TINT[tint_of[slot]];
    if (LIGHT) {                                /* in a light set: three stand-ins, light.c puts the frequency's own colour there */
        static const u16 stand[3] = {0xA554, 0xA555, 0xA556};
        lt_tint(FRAME(0x87) & 31); m_tint = stand;
    }
    return tint_of[slot] != was;
}
/* Yaesu's S scale (0x61F84; greyed: 0x61FC4), then its blue part, from S9 on, in the digit colour, as the bar meters
 *: coverage is the blue channel.  Blue digits: his own blue, nothing to do. */
void chaotic_dial(u16 *fb, int y, int x, const ysprite_t *s)
{
    ((void (*)(u16 *, int, int, const ysprite_t *))IMG(0x62818))(fb, y, x, s);
    int slot = dial_slot;
    dial_tint[slot] = tint_of[slot];
    if (!tint_of[slot] || STYLED) return;
    u32 c = TINT[tint_of[slot]][0];
    for (int r = 0; r < s->h; r++) {
        u16 *p = fb + (y + r) * SCREEN_W + x + 130;
        for (int i = 130; i < s->w; i++, p++) {
            u32 v = *p, k = v & 31;
            if (k > (v >> 11) + 1) *p = (u16)((c >> 11) * k / 31 << 11 | (c >> 5 & 63) * k / 31 << 5 | (c & 31) * k / 31);
        }
    }
}
/* Yaesu's header words (0x3FA20), white pictures (redesign_finish.py).  MAIN, SUB, VFO and the memory tags are keys like the mode's
 * and the width's beside them: their face, on
 * their row, the picture's letters over it; white on the receiver in focus, grey on the other (it wears the RX tag: tag 0, TXRX is
 * 1).  The single layout (who 3) shows one receiver, never grey: Yaesu's memory list, opened by holding the scope on a memory channel, sends it as not in
 * focus, and his own tags stay lit there.  RX and TXRX under them stay words.  TX and TXRX dim grey, red on the air. */
static u8 on_air[10];                                   /* what the slot's tags were drawn for: bit 0 on the air, bit 1 split */
/* split: one VFO has no meter (code 7), on receive the TX one, on the air the other.  Both are in use then: no grey */
static int tag_state(void) { return chaotic_any_tx() | ((FRAME(0xCD) & 7) == 7 || (FRAME(0xCD + BLK_STRIDE) & 7) == 7) << 1; }
static void ink(u16 *fb, int y, int x, const ysprite_t *s, u32 c)
{
    for (int r = 0; r < s->h; r++) {
        u16 *p = fb + (y + r) * SCREEN_W + x;
        for (int i = 0; i < s->w; i++, p++) { u32 k = *p >> 11; if (k) *p = (u16)((c >> 11) * k / 31 << 11 | (c >> 5 & 63) * k / 31 << 5 | (c & 31) * k / 31); }
    }
}
static void over(u16 *fb, int y, int x, const ysprite_t *s, u32 c);
static void key_tag(u16 *fb, int y, int x, const ysprite_t *s, u32 c)
{
    void chaotic_rd_open(u16 *fb, int y, int x, int w, int h);
    if (y == 33) y = 32;                                    /* Yaesu's row is 1 px under the mode box's */
    fill_rect(fb, 0, y, x, s->w == 46 ? 55 : s->w, s->h);    /* RX, TX (split) stand where VFO, 55 px wide, was */
    chaotic_rd_open(fb, y, x, s->w - 1, s->h);
    if (OPEN && (s == (const ysprite_t *)IMG(0x19E1F0) || s == (const ysprite_t *)IMG(0x1F0E5C) || s == (const ysprite_t *)IMG(0x1A9794) || s == (const ysprite_t *)IMG(0x1F15C0))) lt_rule(fb, y + 3, x + s->w - 1, s->h - 6);      /* MAIN, SUB: VFO or the memory tag follows */
    over(fb, y, x, s, lt_i(c));
}
static void over(u16 *fb, int y, int x, const ysprite_t *s, u32 c)      /* a white picture's shapes in c, onto what is there */
{
    const u16 *px = s->px, *sp = s->spans;
    for (u32 n = 0; n < s->n; n++, sp += 2)
        for (int at = sp[0], e = at + sp[1]; at < e; at++) {
            u32 k = *px++ >> 11, d, m = 31 - k;
            if (!k) continue;
            u16 *p = fb + (y + at / s->w) * SCREEN_W + x + at % s->w; d = lt_bg(*p, y + at / s->w);
            *p = (u16)(((c >> 11) * k + (d >> 11) * m) / 31 << 11 | ((c >> 5 & 63) * k + (d >> 5 & 63) * m) / 31 << 5 | ((c & 31) * k + (d & 31) * m) / 31);
        }
}
void chaotic_tag(u16 *fb, int y, int x, const ysprite_t *s, int tag, int who)
{
    int tx = s == (const ysprite_t *)IMG(0x1A6050) || s == (const ysprite_t *)IMG(0x1A72AC) || s == (const ysprite_t *)IMG(0x1A9F90);
    u32 c = tx ? chaotic_any_tx() ? 0xF986 : 0x5ACB : 0;
    if (who) { key_tag(fb, y, x, s, c ? c : s == (const ysprite_t *)IMG(0x19D25C) ? 0xF986 : tag || who & 2 || tag_state() & 2 ? 0xFFFF : 0x8C72); return; }
    ((void (*)(u16 *, int, int, const ysprite_t *))IMG(0x62818))(fb, y, x, s);
    if (c && STYLED) { fill_rect(fb, 0, y, x, s->w, s->h); over(fb, y, x, s, lt_i(c)); }
    else if (c) ink(fb, y, x, s, c);
}
static u8 att_tint[10];                                 /* ... its ATT row */
static u8 keys_tint;                                    /* ... and the soft keys */

/* Stock meter routine (image 0x61B64, slot), on OIR.  ICOM style draws the
 * bars here and returns 1; otherwise the needle routine runs.  The dial art
 * follows the style through the stock art updater, forced once whenever
 * the style and what GR0 shows disagree (style switch, first frame with
 * MAIN's meter block): the hooks above then draw the right thing. */
static int meter(int slot)
{
    if ((unsigned)slot >= 10) return 0;     /* the stock tables have 10 slots */
    chaotic_style_sync();
    u16 *fb = fb_from_handle(METER_FB_HANDLE);
    /* The top bar's own hook runs while a frame from MAIN is being handled,
     * before it reaches the mirror, so it would always show the previous
     * frame; refreshed from here (every UI tick, idle too) it catches the
     * latest.  Change-only, so a call that finds nothing new is a few
     * compares.  Same OIR back buffer as the top bar's hook. */
    chaotic_topbar(fb);
    { int chaotic_turning(void); if (chaotic_turning()) return 1; }      /* custom.c: the mirror's layout is made up until the next frame */
    { int chaotic_fl_covers(void);                         /* FUNC over the whole screen (func_list.c): nothing of the home screen */
      if (chaotic_fl_covers()) { for (int i = 0; i < 10; i++) invalidate(i); return 1; } }
    { void chaotic_rd_width_tick(void); chaotic_rd_width_tick(); }
    chaotic_dv_panel();                                    /* a digital call's signal (panel.inc) */
    int x = METER_POS[slot * 2], y = METER_POS[slot * 2 + 1] + slot_dy(slot);
    int ax = ART_POS[slot * 2], ay = ART_POS[slot * 2 + 1] + slot_dy(slot);
    int icom = icom_active();

    u8 layout = FRAME(0x00), mode = chaotic_peak_mode;
    if (layout != last_layout || mode != last_mode) {      /* stock relayout, or a new peak mode */
        for (int i = 0; i < 10; i++) { invalidate(i); peak[i] = po_peak[i] = 0; }
        last_layout = layout;
        last_mode = mode;
    }
    u32 now = ++calls;
    if (now - seen[slot] > GAP_MAX) invalidate(slot);
    seen[slot] = now;

    /* The stock art updater redraws every dial on screen, not only `slot`'s,
     * so by the second meter's turn art_hidden already agrees with the style.
     * Whether this slot still needs wiping is therefore its own flag, cleared
     * only here. */
    if (!icom) vol_off[slot] = 0;
    int kind = icom ? 1 + chaotic_look : 0;                    /* what this slot shows: 0 needle, else a look */
    if (icom != art_hidden[slot] || ours[slot] != kind) {
        if (ours[slot] && ours[slot] != kind) {                                           /* hand the area back to the needle */
            look_clear(fb, ax, ay, slot_dy(slot));
            fill_rect(fb_from_handle(GR0_HANDLE), 0, ay + VOL_Y, ax, VOL_W, VOL_H);   /* our small VOL */
        }
        ours[slot] = (u8)kind;
        invalidate(slot);
        art_update((const u8 *)MIRROR, (const u8 *)MIRROR, 1, slot);
    }
    int blk = slot_block(slot, FRAME(0xA3) & 0x80);
    int air = tag_state();
    if (!icom) { tint_pick(slot, blk & 1); if (dial_tint[slot] != tint_of[slot]) { dial_tint[slot] = tint_of[slot]; art_update((const u8 *)MIRROR, (const u8 *)MIRROR, 1, slot); } }
    if (tints[slot] != chaotic_tints || on_air[slot] != air) {     /* T-COLOR changed: this VFO's tags and VOL level again */
        tints[slot] = chaotic_tints; on_air[slot] = (u8)air;
        ((art_update_t)IMG(0x3FE38))((const u8 *)MIRROR, (const u8 *)MIRROR, 1, slot);       /* Yaesu's tag painter */
        if (FRAME(0xC4) & 3 || FRAME(0xC4 + BLK_STRIDE) & 3) ((art_update_t)IMG(0x3EBE8))((const u8 *)MIRROR, (const u8 *)MIRROR, 1, slot);       /* ... CLAR and its offset */
        static u8 styled[10];
        if (!icom && (STYLED || styled[slot])) art_update((const u8 *)MIRROR, (const u8 *)MIRROR, 1, slot);       /* the page changed under the needle's scale: TINT's, or back to DARK */
        styled[slot] = (u8)STYLED;
        vol_seen[slot] = 0xFFFF; lrec[slot].rd[3] = 0;
        if (!icom) ((void (*)(int, int, int))IMG(0x61E20))(slot, FRAME(0xCD + BLK_STRIDE * (blk & 1)) >> 5, FRAME(0xCF + BLK_STRIDE * (blk & 1)));
    }
    /* The ATT row and the soft keys: the new colour can come after Yaesu drew them, and nothing draws them again.
     * At home only where a menu stands on them: the keys, and stacked's rows (the upper one reaches 3 px into FUNC's grid).
     * Home is frame 0x20, or 0x31, the value banner, when what it stands on is home: it covers neither (y 228-313), and the FUNC knob
     * stepping THEME or T-COLOR keeps it up, so they kept the old colour until it closed.  0x31 also stands on FUNC's
     * list, whose last row is where the keys are: then they wait, as before */
#define HOME_BARE (chaotic_under == 0x20)
    if (att_tint[slot] != chaotic_tints && (slot < 2 || (slot > 7 && HOME_BARE))) {
        att_tint[slot] = chaotic_tints;
        ((art_update_t)IMG(0x3E794))((const u8 *)MIRROR, (const u8 *)MIRROR, 1, slot);
    }
    if (keys_tint != chaotic_tints && HOME_BARE) {
        keys_tint = chaotic_tints;
        ((void (*)(const u8 *, const u8 *, int))IMG(0x2C8788))((const u8 *)MIRROR, (const u8 *)MIRROR, 1);
    }
    if (!icom) return 0;

    int face = !TXING(blk & 1) ? FACE_RX : fm_mode(blk & 1) ? FACE_FM : FACE_TX;
    face += 3 * chaotic_look;
    int idle = IDLE(blk & 1);
    if (idle) face = FACE_IDLE + chaotic_look;
    rec_t *r = &rec[slot];
    u16 *sent = px(fb, ax + AREA_W - 1, ay);
    int tinted = tint_pick(slot, blk & 1);
    int full = r->face != face || *sent != (STYLED ? (u16)(LT->page(ay) ^ 0x41) : SENTINEL) || tinted;
    if (full) {
        vol_off[slot] = 1;                                     /* every look draws its own VOL row */
        look_clear(fb, ax, ay, slot_dy(slot));
        if (!chaotic_look) {
            int split = face == FACE_RX || idle ? ART_H : LED_SPLIT(face);
            fill_rect(fb, C_BG, ay, ax, AREA_W, split);
            if (face != FACE_RX && !idle) fill_rect(fb_from_handle(GR0_HANDLE), C_BG, ay + split, ax, AREA_W, AREA_H - split);
        }
        *sent = STYLED ? (u16)(LT->page(ay) ^ 0x41) : SENTINEL;
        r->face = (u8)face;
    }
    if (chaotic_look) {
        look_at(ay, SPLIT);
        if (idle) look_rx(fb, full, slot, ax, ay, NONE);
        else if (TXING(blk & 1)) look_tx(fb, full, slot, ax, ay, fm_mode(blk & 1));
        else {
            look_rx(fb, full, slot, ax, ay, FRAME(NEEDLE + BLK_STRIDE * (blk & 1)));
            look_vol(fb, full, slot, ax, ay, blk & 1);
        }
    } else if (idle) {
        draw_idle(fb, r, full, slot, x, y + 1);
        led_vol(full, slot, ax, ay, blk & 1);
    } else if (face != FACE_RX) draw_tx(fb, r, full, slot, x, y + 1, face == FACE_FM);
    else {
        draw_rx(fb, r, full, slot, x, y + 1, FRAME(NEEDLE + BLK_STRIDE * (blk & 1)));
        led_vol(full, slot, ax, ay, blk & 1);
    }
    return 1;
}
extern u8 chaotic_idle;                                 /* custom.c */
int chaotic_meter(int slot) { chaotic_idle = 1; int r = meter(slot); chaotic_idle = 0; return r; }
