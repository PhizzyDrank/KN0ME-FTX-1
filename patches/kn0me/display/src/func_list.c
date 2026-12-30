/* FUNC as a grouped list.
 *
 * Four tabs for the pages, then the page's functions in four columns, under a heading per group: name left in white,
 * value right in T-COLOR's amber, OFF in grey; the knob's row lit, with a bar at its left; SETUP's six keys as a strip.
 * What is where comes from tools/dev/make_func_list.py (func_list.h); MAIN sends its cells in the same order
 * (make_main_custom.py), so the knob walks the list from the top of the first column to the end of the last.
 *
 * Yaesu's painter (image 0x38738, entered through SQ9PD's 0xCEDC4) has one caller, a bl at 0x428A4, sent here
 * (tools/redesign.py, CALLS): (frame, last frame, full).  The frame holds, per cell k (0-27): the function's id
 * FRAME(0x13E + 14k), its value as 12 letters after it, and the next cell's flag byte (bit 7: unavailable, grey).
 * FRAME(0x13A) is the page, FRAME(0x13B) the knob's cell + 1.  Every value we draw comes from MAIN's text, so nothing
 * here knows what a function does.
 * We draw only what changed, as Yaesu does; full (FUNC opened, a banner closed) or another page draws all.
 * Unless every function of our table is on the page MAIN sent (another MAIN), Yaesu's grid, through SQ9PD's entry.
 *
 * Taps (chaotic_fl_touch, from the touch-down entry; chaotic_fl_send, from the report to MAIN): a row or key reports
 * its function's widget (Yaesu's table by id, 0xD97B4) at touch-down and again as the release at lift; a tab sends
 * its own widget, 0x10EA + page: MAIN goes straight there (was: the page cell's, one page on, as often as it took).  Nothing of a touch reaches Yaesu's grid code. */
#include "light.h"
#include "func_list.h"

#define RGB(r, g, b) ((u16)(((r) >> 3) << 11 | ((g) >> 2) << 5 | (b) >> 3))
#define BG        0x0821                  /* Yaesu's clear for this area */
#define ROW_BG    RGB(22, 22, 25)
#define ROW_SEL   RGB(44, 44, 50)
#define ROW_INK   0xFFFF                  /* on the open row, a dark T-COLOR: readable on all fifteen */
#define RULE      RGB(64, 64, 68)
#define NAME_C    RGB(226, 226, 228)
#define HEAD_C    RGB(150, 150, 156)
#define OFF_C     RGB(112, 112, 118)
#define DIM_C     RGB(92, 92, 98)
#define TAB_BG    RGB(18, 18, 20)
#define TAB_ON    RGB(44, 44, 48)
#define WHITE     0xFFFF
extern u16 chaotic_amber;                 /* T-COLOR (custom.c) */

typedef void (*painter_t)(const u8 *nf, const u8 *of, int full);
#define stock_painter ((painter_t)IMG(0x38738))
#define WIDGET(id)  (((const u16 *)IMG(0xD97B4))[id])
#define TAB_WIDGET  0x10EA                /* + page: MAIN goes to that page at once (make_main_custom.py TTAP); + 4: CW */
#define FL_SIZE     21
#define EW(e) FL_W[(e)->wi]
#define EH(e) ((e)->id == 0x96 && (e)->kind == FL_ROW ? 198 : FL_H[(e)->kind])      /* LOOK: three rows */
#define EY(e) (2 * (e)->y2)
#define F(nf, k)    ((nf)[1 + (k)])
#define CELL_ID(nf, c)   F(nf, 0x13E + 14 * (c))
#define CELL_GREY(nf, c) (F(nf, 0x13D + 14 * (c)) & 0x80)

int chaotic_send_raw(int press, int widget, int r2);     /* hook.S: the stock report, past our filter */
void chaotic_pk_paint(const u8 *nf, int all);              /* pmg.c: PMG's picker, page 4 of this screen */
void chaotic_pk_touch(int x, int y);
extern u8 chaotic_pmg_took;
static u8 pk_on;                          /* it is on screen */
#define PICKER(nf) (F(nf, 0x13A) == 4)

static s8 fl_tab = -1;                    /* the tab on screen; -1 none */
static u8 fl_on;
static struct { u8 v[12]; u8 st; } seen[32] WORKROOM;
static volatile u16 held;                 /* the widget a finger holds */
static u8 live[32];                       /* each row's id as MAIN sent it (an alias: FL_ALIAS) */

static int cell_of(const u8 *nf, int id)
{
    int alt = id;
    for (unsigned k = 0; k < sizeof FL_ALIAS / sizeof FL_ALIAS[0]; k++) if (FL_ALIAS[k][0] == id) alt = FL_ALIAS[k][1];
    for (int c = 1; c < 28; c++) if (CELL_ID(nf, c) == id || CELL_ID(nf, c) == alt) return c;
    return -1;
}


/* ---- MIC TEST.  While the row says ON, MAIN has the IF DSP send the microphone,
 * after MIC GAIN and MIC EQ, in place of the receivers on the line of the audio windows (make_main_custom.py, MROUTE); the radio stays on
 * receive.  That line comes every 30 ms into Yaesu's buffer, whatever is on screen: 200 bytes of spectrum per receiver, 20 Hz a byte from
 * the fifth on, 252 - height; then 200 pairs, high and low, of the wave.  Drawn from the raw bytes: Yaesu's own windows follow SETUP's
 * LEVEL items.  A column is two pixels, one word, and only what changed is written (the framebuffer is strongly ordered) */
#define FL_MIC   0x46
#define MIC_RAW  ((const volatile u8 *)0x6092508Cu)
#define MIC_FALL ((const u16 *)IMG(0xD2808))      /* A-COLOR's 32 shades, strong to weak (freq/af.c) */
#define MIC_X    404                              /* even: a column is an aligned word */
#define MIC_Y    188
#define MIC_H    176
#define MIC_N    196
#define BAR_Y    396
#define BAR_N    39                               /* segments, 10 px, 1.16 dB each: 45 dB to full scale */
#define BAR_OK   20                               /* GOOD from here ... */
#define BAR_HI   33                               /* ... and red from here */
static u8 mic_h[MIC_N] WORKROOM, mic_seg[BAR_N] WORKROOM;
static u8 mic_on, mic_pk;                         /* on screen; the highest segment held */
static u32 mic_at, mic_pk_at;

static void mic_text(u16 *fb, const char *s, int n, int x, int y, u16 c, int align)
{
    u16 o[8]; for (int i = 0; i < n; i++) o[i] = (u8)s[i];
    draw_text(fb, o, n, 14, 14, c, BG, x, y, align, 0, 1);
}

/* the picture's still parts, or its place cleared */
static void mic_frame(u16 *fb, int on)
{
    mic_on = (u8)on; mic_pk = 0;
    fill_rect(fb, BG, MIC_Y - 2, 400, 400, 480 - MIC_Y + 2);
    if (!on) return;
    mic_at = TICK + 17;                           /* what the receivers sent last is not the microphone: 0.2 s */
    for (int i = 0; i < MIC_N; i++) mic_h[i] = 0;
    for (int i = 0; i < BAR_N; i++) mic_seg[i] = 0xFF;
    fill_rect(fb, RULE, MIC_Y + MIC_H, MIC_X, 2 * MIC_N, 1);
    for (int k = 1; k < 4; k++) {                 /* kHz */
        u16 c = (u16)('0' + k);
        fill_rect(fb, HEAD_C, MIC_Y + MIC_H, MIC_X + 100 * k, 1, 5);
        draw_text(fb, &c, 1, 14, 14, HEAD_C, 0, MIC_X + 100 * k, MIC_Y + MIC_H + 7, 0, 0, 1);
    }
    mic_text(fb, "kHz", 3, MIC_X + 2 * MIC_N, MIC_Y + MIC_H + 7, HEAD_C, 4);
    fill_rect(fb, NAME_C, BAR_Y + 25, MIC_X + 10 * BAR_OK, 10 * (BAR_HI - BAR_OK) - 3, 2);
    mic_text(fb, "LOW", 3, MIC_X, BAR_Y + 31, HEAD_C, 1);
    mic_text(fb, "GOOD", 4, MIC_X + 5 * (BAR_OK + BAR_HI), BAR_Y + 31, NAME_C, 0);
    mic_text(fb, "HIGH", 4, MIC_X + 2 * MIC_N - 2, BAR_Y + 31, HEAD_C, 4);
}

static u8 fl_lay;                         /* the layout under the list as last drawn */
static u8 fl_redo; static u32 fl_redo_at;   /* the layout changed under the list: Yaesu draws his meters after it, so once more */
static void fl_redraw(void);
/* every UI tick, from Yaesu's filter boxes' call below */
static void mic_tick(void)
{
    u32 now = TICK;
    if ((int)(now - mic_at) < 3) return;
    mic_at = now;
    u16 *fb = fb_from_handle(METER_FB_HANDLE);
    for (int i = 0; i < MIC_N; i++) {
        int h = 252 - MIC_RAW[4 + i], was = mic_h[i];
        if (h > MIC_H) h = MIC_H;
        if (h < was - 6) h = was - 6;             /* down by 200 px a second at most: it does not flicker */
        if (h < 0) h = 0;
        volatile u32 *d = (volatile u32 *)(fb + (MIC_Y + MIC_H - 1 - was) * SCREEN_W + MIC_X + 2 * i);
        for (int r = was; r < h; r++, d -= SCREEN_W / 2) *d = MIC_FALL[(MIC_H - 1 - r) * 24 / MIC_H] * 0x10001u;
        for (int r = was; r > h; r--) { d += SCREEN_W / 2; *d = (STYLED ? LT->page(MIC_Y + MIC_H - r) : BG) * 0x10001u; }
        mic_h[i] = (u8)h;
    }
    int hi = 0, lo = 255, n = BAR_N;
    for (int i = 404; i < 800; i++) { int v = MIC_RAW[i]; if (v > hi) hi = v; if (v < lo) lo = v; }
    for (int t = 240 << 8; n && (hi - lo) << 8 < t; t -= t >> 3) n--;
    if (n >= mic_pk) { mic_pk = (u8)n; mic_pk_at = now; }
    else if (now - mic_pk_at > 150) mic_pk--;
    for (int i = 0; i < BAR_N; i++) {
        int st = (i < n || i == mic_pk - 1) | (i >= BAR_HI ? 4 : i >= BAR_OK ? 2 : 0);
        if (st == mic_seg[i]) continue;
        mic_seg[i] = (u8)st;
        fill_rect(fb, st == 5 ? RGB(232, 40, 30) : st == 3 ? NAME_C : st == 1 ? HEAD_C : st == 4 ? RGB(48, 18, 17) : RGB(32, 34, 38), BAR_Y, MIC_X + 10 * i, 8, 22);
    }
}

static int utf(u16 *o, const char *s, int max)
{
    int n = 0;
    while (*s && n < max) o[n++] = (u8)*s++;
    return n;
}

/* the last column with ink in [x0, x1), rows y0..y1 (as rd_setup.c: the radio's font is not the emulator's) */
static int ink_end(u16 *fb, int y0, int y1, int x0, int x1, u16 bg)
{
    for (int x = x1 - 1; x >= x0; x--) for (int y = y0; y < y1; y++) if (fb[y * SCREEN_W + x] != bg) return x + 1;
    return x0;
}

static void tab(u16 *fb, const struct fl_e *e, int on)
{
    u16 s[12]; int n = utf(s, FL_NAMES + e->name, 12);
    u32 full = on && lt_glow() ? lt_litkey(24, 48) | LIT_C : 0;
    fill_rect(fb, full ? full : on ? TAB_ON : TAB_BG, EY(e), e->x + 1, EW(e) - 2, EH(e));
    draw_text(fb, s, n, 22, 22, full ? 0xFFFF | LIT_C : on ? NAME_C : HEAD_C, full ? full : on ? TAB_ON : TAB_BG, e->x + EW(e) / 2, EY(e) + (EH(e) - 22) / 2, 0, 0, 1);
    if (on && !full) fill_rect(fb, chaotic_amber, EY(e) + EH(e) - 3, e->x + 12, EW(e) - 24, 3);
}

#define HEAD_DY 5                          /* nearer the keys it names than the row above */
static void head(u16 *fb, const struct fl_e *e)
{
    u16 s[16]; int n = utf(s, FL_NAMES + e->name, 16);
    draw_text(fb, s, n, 15, 15, HEAD_C, BG, e->x + 8, EY(e) + 1 + HEAD_DY, 1, 0, 1);
    int end = ink_end(fb, EY(e) + HEAD_DY, EY(e) + EH(e), e->x + 8, e->x + EW(e) - 8, BG);
    fill_rect(fb, RULE, EY(e) + EH(e) / 2 + HEAD_DY, end + 6, e->x + EW(e) - 8 - end - 6, 1);
}

/* a value's 12 letters, without the spaces around them */
static int value(const u8 *v, u16 *o)
{
    int a = 0, b = 12;
    while (b > 0 && (v[b - 1] == ' ' || v[b - 1] == 0)) b--;
    while (a < b && v[a] == ' ') a++;
    for (int i = a; i < b; i++) o[i - a] = v[i];
    return b - a;
}

void chaotic_icon(u16 *fb, int i, int x, int y, u32 c);        /* strip.c */ int chaotic_row_icon(int id, int first); int chaotic_icon_w(int i);
const char *chaotic_glyph_name(int g); int chaotic_tag_glyph(u16 *fb, int g, int x, int y);      /* splash.c */
void chaotic_glyph_c(u16 *fb, int g, int x1, int y, int z, u32 c);
static int bcn_of(const volatile u8 *nf) { int b = (F(nf, 0xC7) | F(nf, 0x113)) >> 4 & 3; return b == 3 ? 0 : b; }
static u8 fl_bcn;                         /* the APRS beacon in the frame shown: 0 off, 1 AUTO, 2 SMART (its row has no value of its own) */
/* two lines, as the main screen's keys: name over value, the indicator's icon
 * (strip.c) at the right of the value's line; what only opens something is one line and a chevron */
#define NAME_DY 9
#define VAL_DY  34
/* the open row: 40 % of T-COLOR over the row's grey at the top, 20 % at the bottom, dithered, a light top edge.
 * In words of two pixels (the framebuffer is strongly ordered); drawn when it opens and at each step of the knob, no oftener than a plain row */
#define FIVE static __attribute__((noinline, section(".text5.fl")))        /* .more5 (payload.ld) */
FIVE u32 shade(int k, int t)                      /* k of 256 of T-COLOR; t: the dither's threshold, 0-15 */
{
    if (LIGHT) return lt_litkey(k > 102 ? 0 : (102 - k) * 47 / 51, 48) | LIT_C;
    lrgb o = STYLED ? LT->s->key[8] : (lrgb){22, 22, 25};
    int c = chaotic_amber, r = (o.r << 8) + ((c >> 11) * 255 / 31 - o.r) * k, g = (o.g << 8) + ((c >> 5 & 63) * 255 / 63 - o.g) * k, b = (o.b << 8) + ((c & 31) * 255 / 31 - o.b) * k;
    return (STYLED ? LIT_C : 0) | (u16)((r + (t << 7)) >> 11 << 11 | (g + (t << 6)) >> 10 << 5 | (b + (t << 7)) >> 11);
}
#define GLOW_AT(y, h) (102 - 51 * (y) / (h))
FIVE void glow(u16 *fb, int x, int y, int w, int h)              /* x and w even */
{
    static const u8 bayer[16] __attribute__((section(".rodata5.fl"))) = {0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5};
    for (int i = 0; i < h; i++) {
        const u8 *b = bayer + (i & 3) * 4; int k = i ? GLOW_AT(i, h) : 192;
        u32 a = (u16)shade(k, b[0]) | shade(k, b[1]) << 16, c = (u16)shade(k, b[2]) | shade(k, b[3]) << 16, *p = (u32 *)(fb + (y + i) * SCREEN_W + x);
        for (int j = 0; j < w / 2; j++) *p++ = j & 1 ? c : a;
    }
}
FIVE void arrow(u16 *fb, int x, int y, int way)                  /* 7 x 13, its point at x */
{
    for (int i = 0; i < 7; i++) fill_rect(fb, LIGHT ? 0xFFFF | LIT_C : chaotic_amber, y - i, x + way * i, 1, 2 * i + 1);
}

/* draw_text never reads the screen: it mixes a letter's edges with the background it is told (0x238F0). Told black here until 26k, the lit row's letters
 * had dark, ragged edges on the radio */
static void plain_row(u16 *fb, const struct fl_e *e, const u8 *v, int st, int size)
{
    int grey = st & 1, sel = st & 2, ed = st & 4;             /* ed: its value is open, the knob turns it (glow, above) */
    int full = sel && lt_glow();               /* a style that fills the picked key */
    u32 bg = full ? lt_litkey(24, 48) | LIT_C : sel ? ROW_SEL : ROW_BG; u16 nm[20], val[12];
    int nn = utf(nm, FL_NAMES + e->name, 20), nv = value(v, val);
    int x = e->x + 2, w = EW(e) - 4, y = EY(e) + 3, h = EH(e) - 6, end = x + w - 10;
    int off = nv == 3 && val[0] == 'O' && val[1] == 'F' && val[2] == 'F';
    u32 INK = ROW_INK | (STYLED ? LIT_C : 0), vc = ed || full ? INK : grey ? DIM_C : off ? OFF_C : chaotic_amber, nc = ed || full ? INK : grey ? DIM_C : NAME_C;
    static const u16 chev = 0x203A;
    int ic = chaotic_row_icon(e->id, e->id == 0x83 ? fl_bcn : nv ? val[0] : 0);      /* its indicator on the main screen */
    int g = e->id == 0x9F && nv && val[0] <= '9' ? nv > 1 ? val[0] * 10 + val[1] - 11 * '0' : val[0] - '0' : 0;     /* GLYPH: MAIN sends its number, the row has its name and the glyph itself */
    if (e->id == 0x9F && nv) chaotic_glyph_now(g);
    if (g) nv = utf(val, chaotic_glyph_name(g), 12);
    if (ic >= 0 && nv) end -= chaotic_icon_w(ic) + 6;
    if (g) end -= chaotic_tag_glyph(0, g, 0, 0) + 6;
    int park = e->id == FN_PARK && nv ? val[0] : 0;
    if (park) nv = 0;
    for (int sz = size; ; sz -= 2) {              /* a value too long for its line: smaller, the last resort */
        fill_rect(fb, bg, y, x, w, h);
        if (ed && !nv) glow(fb, x, y, w, h);
        if (sel && !full) fill_rect(fb, chaotic_amber, y, x, 4, h);
        if (park) { chaotic_park(fb, park, x + w - 40, y + (h - 38) / 2, 2, ed || full ? INK : park == 1 ? OFF_C : chaotic_amber); break; }
        if (!nv) { if (!grey) draw_text(fb, &chev, 1, size, size, HEAD_C, bg, x + w - 10, y + (h - size) / 2, 4, 0, 1); break; }
        draw_text(fb, val, nv, sz, sz, vc, bg, x + 10, y + VAL_DY + (size - sz) / 2, 1, 0, 1);
        int to = ink_end(fb, y + VAL_DY, y + h - 2, x + 10, x + w, (u16)lt_s(bg));
        if (sz > 14 && to > end) continue;
        if (ed) {                                 /* measured on the plain row; now for good, between two arrows where there is room for them */
            int in = to + 14 + 14 <= end ? 14 : 0;
            glow(fb, x, y, w, h); fill_rect(fb, chaotic_amber, y, x, 4, h);
            if (in) { arrow(fb, x + 10, y + VAL_DY + 8, 1); arrow(fb, to + in + 13, y + VAL_DY + 8, -1); }
            draw_text(fb, val, nv, sz, sz, vc, shade(GLOW_AT(VAL_DY + 8, h), 8), x + 10 + in, y + VAL_DY + (size - sz) / 2, 1, 0, 1);
        }
        break;
    }
    if (ed) bg = shade(GLOW_AT(NAME_DY + 8, h), 8);
    draw_text(fb, nm, nn, size, size, nc, bg, x + 10, nv || ic >= 0 ? y + NAME_DY : y + (h - size) / 2, 1, 0, 1);
    if (ic >= 0) chaotic_icon(fb, ic, nv ? end + 6 : x + 10, y + h / 2 + 6, ed || full || grey ? nc : off || (e->id == 0x83 && !fl_bcn) ? OFF_C : NAME_C);      /* BEACON has no value to say OFF */
    if (g) chaotic_glyph_c(fb, g, x + w - 10, y + (h - 38) / 2, 2, ed || full ? INK : 0xFFFF);
}

#include "row_names.h"
#include "look_page.inc"
static void row(u16 *fb, const struct fl_e *e, const u8 *v, int st, int size) { if (e->id == FL_LOOK) lk_row(fb, e, v, st); else plain_row(fb, e, v, st, size); }

FIVE void key(u16 *fb, const struct fl_e *e, int st)      /* .more5 (payload.ld) */
{
    int x = e->x + 2, w = EW(e) - 4, y = EY(e) + 1, h = EH(e) - 2;
    for (int i = 0; i < h; i++) {                 /* Yaesu's key: a grey slope, a lit top edge, a dark bottom line */
        int k = i * 256 / (h - 1);
        u16 c = RGB(60 + ((24 - 60) * k >> 8), 62 + ((24 - 62) * k >> 8), 67 + ((28 - 67) * k >> 8));
        if (i == 0) c = RGB(92, 96, 106);
        if (i == h - 1) c = RGB(4, 4, 6);
        fill_rect(fb, STYLED ? (i == h - 1 ? lt_s(0x0821) : lt_key(i, h)) | LIT_C : c, y + i, x + (i == 0 || i == h - 1), w - 2 * (i == 0 || i == h - 1), 1);
    }
    if (st & 2) for (int t = 0; t < 2; t++) {     /* the knob's key: an amber frame */
        fill_rect(fb, chaotic_amber, y + t, x, w, 1); fill_rect(fb, chaotic_amber, y + h - 1 - t, x, w, 1);
        fill_rect(fb, chaotic_amber, y, x + t, 1, h); fill_rect(fb, chaotic_amber, y, x + w - 1 - t, 1, h);
    }
    u16 s[12]; int n = utf(s, FL_NAMES + e->name, 12);
    draw_text(fb, s, n, 19, 19, (st & 1) ? DIM_C : NAME_C, RGB(42, 43, 47), x + w / 2, y + (h - 19) / 2, 0, 0, 1);
}

/* the tab a frame of MAIN's shows: its page's first, or the second of a page that holds two (VOICE, CW) when the knob is on one of its rows */
static int tab_of(const u8 *nf)
{
    int page = F(nf, 0x13A) & 3, t = 0, cur = F(nf, 0x13B) - 1;
    while (t < FL_NT && FL_PAGE[t] != page) t++;
    if (t + 1 < FL_NT && FL_PAGE[t + 1] == page && cur > 0 && cur < 28)
        for (int i = FL_START[t + 1]; i < FL_START[t + 2]; i++)
            if ((FL_E[i].kind == FL_ROW || FL_E[i].kind == FL_KEY) && cell_of(nf, FL_E[i].id) == cur) return t + 1;
    return t;
}

static int fits(const u8 *nf, int page)
{
    for (int t = 0; t < FL_NT; t++) if (FL_PAGE[t] == page)
        for (int i = FL_START[t]; i < FL_START[t + 1]; i++)
            if ((FL_E[i].kind == FL_ROW || FL_E[i].kind == FL_KEY) && cell_of(nf, FL_E[i].id) < 0) return 0;
    return 1;
}

/* ---- the whole screen.  Yaesu's home painter (0x3C6F4: frequencies, tags, mode boxes ...) has one call for frames 0x20, 0x37
 * and 0x39, a bl at 0x4279C, sent here (tools/redesign.py, CALLS), before the FUNC painter.  With the list up it is not run, and the
 * meter routine draws nothing (chaotic_fl_covers, icom_meters.c); the first frame without the list paints the home screen whole. */
typedef void (*home_t)(const u8 *nf);
#define stock_home ((home_t)IMG(0x3C6F4))
static u8 fl_full;                         /* our list covers the home screen */
int chaotic_fl_covers(void)
{
    if (fl_full && !pk_on && FRAME(0) != fl_lay && (MIRROR[0] == 0x37 || MIRROR[0] == 0x31)) fl_lay = FRAME(0), fl_redo = 1, fl_redo_at = TICK;   /* Yaesu does not call FUNC's painter for it */
    if (fl_full && fl_tab >= 0 && !pk_on && ((MIRROR[0] == 0x31 && !fl_on) || (fl_redo && (int)(TICK - fl_redo_at) >= 3))) fl_redraw();
    if (fl_full && MIRROR[0] == 0x37 && LP_ON(MIRROR) && (!lp_on || lp_tint != chaotic_tints || (fl_redo && (int)(TICK - fl_redo_at) >= 3))) fl_redo = 0, lp_paint((const u8 *)MIRROR, 1);      /* another style, T-COLOR or layout: all of it again */
    return fl_full;
}

void chaotic_pmg_home(const u8 *nf);         /* pmg.c */
void chaotic_home_paint(const u8 *nf)
{
    chaotic_pmg_home(nf);
    if (nf[0] == 0x37 && (PICKER(nf) || LP_ON(nf))) { fl_full = 1; return; }
    if (nf[0] == 0x37 && fits(nf, F(nf, 0x13A) & 3)) { fl_full = 1; return; }
    if (nf[0] == 0x39 && fl_full) { fl_on = 0; fl_tab = -1; return; }     /* MESSAGE MEMORY stands on the list: still nothing of home; the list again after it */
    if (fl_full) { fl_full = 0; fl_on = 0; fl_tab = -1; pk_on = 0; lp_on = 0; }      /* FUNC closed without Yaesu's clear (another screen): as it did */
    stock_home(nf);
}

/* Yaesu's filter boxes beside the meters (0x26894 all, 0x26570 one, 0x2546C a shape) paint every UI tick: not under the list.  Their
 * calls at 0x439E4, 0x4398C and 0x270EC come here (tools/redesign.py, CALLS); they paint again on the next tick without it */
typedef void (*f4_t)(int, int, int, int);
static void let_up(void);
void chaotic_fl_lift(void);
/* the status bar's word, the function the FUNC knob has at home (data 0x79 of every frame): Yaesu's 0x3DEA4, called from his home painter
 * only, so under the list it kept the old name after a tap gave the knob another */
static u8 fl_word;
static void word_tick(void)
{
    int c = MIRROR[0], id = FRAME(0x79);
    if (fl_full && (id == fl_word || (c != 0x37 && c != 0x31 && c != 0x30))) return;
    if (fl_full) ((void (*)(const volatile u8 *))IMG(0x3DEA4))(MIRROR);
    fl_word = (u8)id;
}
/* The panel of a tap on MAIN's filter in dual lies over MAIN's meter too, on the meters' layer.  Yaesu never takes its ground off the strip under
 * the meter: a faint frame stayed there until the layout changed (SQ9PD V5 the same).  This is his call without the panel. */
static u8 box_open;
void chaotic_boxes_all(int a, int b, int c, int d)
{
    word_tick();
    if (box_open) { box_open = 0; if (FRAME(0) == 2) fill_rect(fb_from_handle(METER_FB_HANDLE), 0, 198, 440, 240, 17); }
    if (!fl_full) { ((f4_t)IMG(0x26894))(a, b, c, d); return; }
    let_up();
    if (fl_on && mic_on) mic_tick();
}
void chaotic_box_one(int a, int b, int c, int d) { box_open = 1; if (!fl_full) ((f4_t)IMG(0x26570))(a, b, c, d); }
void chaotic_filt_shape(int a, int b, int c, int d) { if (!fl_full) ((f4_t)IMG(0x2546C))(a, b, c, d); }
/* ... and Yaesu's repeater-shift square (0x3E6A8): nowhere, the sign is in the header row (mem_row.c) */
void chaotic_shift_sq(void) { }

/* When FUNC closes Yaesu clears his grid's area (y 146 on, 0x4260C) and then paints the home screen whole, header and frequencies
 * too, before his home painter runs.  After our list it clears from the top bar down: nothing of the list is left, and the clear's
 * hook marks the meters for a full drawing (icom_meters.c) */
extern u8 chaotic_restyled; void chaotic_light_changed(void);
void chaotic_fl_again(void) { if (fl_full) chaotic_restyled = 1; fl_on = 0; lp_on = 0; }
void chaotic_func_clear(u16 *fb, int y, int x, int w, int h)
{
    int again = chaotic_restyled; chaotic_restyled = 0;
    if (fl_full) { y = pk_on || lp_on ? 30 : FL_TOP; x = 0; w = SCREEN_W; h = 480 - y; fl_full = 0; fl_on = 0; fl_tab = -1; pk_on = 0; lp_on = 0; }
    ((void (*)(u16 *, int, int, int, int))IMG(0x62504))(fb, y, x, w, h);
    if (again) chaotic_light_changed();
}

/* SQ9PD's VFO painter (0x2C6BDC, from Yaesu's dispatcher at 0x4263C, every frame but 0x3A): frequencies, tags, the TX colour.  Not while
 * the list covers them: the dial turned or MOX keyed under it would paint through.  The frame that closes FUNC clears first (above) and
 * then paints them whole */
void chaotic_style_take(const u8 *nf);                 /* custom.c */
void chaotic_vfo_paint(int a, int b, int c, int d)
{
    chaotic_style_take((const u8 *)a);
    if (fl_full) {
        if (((const u8 *)a)[0] != 0x20) return;                  /* FUNC, or a banner or Yaesu's BAND / MODE over the list */
        chaotic_func_clear(fb_from_handle(METER_FB_HANDLE), 146, 0, SCREEN_W, 334);   /* home without Yaesu's clear (stacked): ours */
    }
    ((f4_t)IMG(0x2C6BDC))(a, b, c, d);
}

static void ground(u16 *fb, int t)
{
    fill_rect(fb, BG, FL_TOP, 0, SCREEN_W, 480 - FL_TOP);
    for (int i = 0; i < 32; i++) seen[i].st = 0xFF;
    for (int i = FL_START[0]; i < FL_START[FL_NT]; i++)
        if (FL_E[i].kind == FL_TAB) tab(fb, &FL_E[i], FL_E[i].id == t);
    for (int i = FL_START[t]; i < FL_START[t + 1]; i++)
        if (FL_E[i].kind == FL_HEAD) head(fb, &FL_E[i]);
    fl_tab = (s8)t; fl_on = 1; mic_on = 0;
}
/* from 0x428A4, in place of Yaesu's painter */
void chaotic_func_list(const u8 *nf, const u8 *of, int full)
{
    int page = F(nf, 0x13A) & 3;
    if (PICKER(nf)) { chaotic_pk_paint(nf, full || !pk_on); pk_on = 1; fl_on = 0; fl_tab = -1; lp_on = 0; return; }
    pk_on = 0;
    if (LP_ON(nf)) { fl_on = 0; fl_tab = -1; lp_paint(nf, full || !lp_on); return; }
    if (lp_on) { lp_on = 0; fill_rect(fb_from_handle(METER_FB_HANDLE), BG, 30, 0, SCREEN_W, 2); }
    int look = lk_take(nf);
    if (!fits(nf, page)) {
        fl_on = 0; fl_tab = -1;
        stock_painter(nf, of, full);
        return;
    }
    u16 *fb = fb_from_handle(METER_FB_HANDLE);
    int t = tab_of(nf), all = full || bcn_of(nf) != fl_bcn || !fl_on || t != fl_tab || F(nf, 0) != fl_lay, cur = F(nf, 0x13B) - 1;
    fl_bcn = (u8)bcn_of(nf);
    if (F(nf, 0) != fl_lay) fl_redo = 1, fl_redo_at = TICK;
    fl_lay = F(nf, 0);
    if (all) ground(fb, t);
    for (int i = FL_START[t], j = 0; i < FL_START[t + 1] && j < 32; i++) {
        const struct fl_e *e = &FL_E[i];
        if (e->kind != FL_ROW && e->kind != FL_KEY) continue;
        int c = cell_of(nf, e->id);
        const u8 *v = &nf[1 + 0x13F + 14 * c];
        int st = (CELL_GREY(nf, c) ? 1 : 0) | (c == cur ? 2 : 0), same = seen[j].st == st && !(look && e->id == FL_LOOK);
        for (int k = 0; k < 12 && same; k++) same = seen[j].v[k] == v[k];
        live[j] = CELL_ID(nf, c);
        if (!same) {
            if (e->kind == FL_ROW) row(fb, e, v, st, FL_SIZE); else key(fb, e, st);
            seen[j].st = st;
            for (int k = 0; k < 12; k++) seen[j].v[k] = v[k];
        }
        if (e->id == FL_MIC) { int on = !(st & 1) && v[1] == 'N'; if (on != mic_on) mic_frame(fb, on); }
        j++;
    }
}

/* ---- a value changed in its row.  MAIN opens Yaesu's value box (frame 0x31: the function's id at FRAME(0x13B), its value as 14 letters after it)
 * and the box stood on the rows for 2.8 s, often on the value itself.  With the function on the tab
 * shown, no box: its whole row is in T-COLOR, dark letters, and its value follows (the knob only resting on a row: grey, a bar).  MAIN knows nothing of it: the same frame, the same knob and time.  From 0x42890, the
 * one call to the box's painter; any other box, and home's, is Yaesu's */
static u8 fl_edit;                        /* the box MAIN has open is shown in its row */
void chaotic_banner(const u8 *nf)
{
    int id = F(nf, 0x13B), at = -1, j = 0;
    if (fl_full && !fl_on && fl_tab >= 0 && !pk_on) fl_redraw();              /* another style came with this frame: the list first */
    if (fl_full && fl_on)
        for (int i = FL_START[fl_tab]; i < FL_START[fl_tab + 1] && j < 32; i++)
            if (FL_E[i].kind == FL_ROW || FL_E[i].kind == FL_KEY) { if (FL_E[i].kind == FL_ROW && live[j] == id) at = j; j++; }
    fl_edit = at >= 0;
    if (!fl_edit) { ((void (*)(const u8 *))IMG(0x397B0))(nf); return; }
    u16 *fb = fb_from_handle(METER_FB_HANDLE);
    int look = lk_take(nf); j = 0;
    for (int i = FL_START[fl_tab]; i < FL_START[fl_tab + 1] && j < 32; i++) {
        const struct fl_e *e = &FL_E[i];
        if (e->kind != FL_ROW && e->kind != FL_KEY) continue;
        int st = (seen[j].st & 1) | (j == at ? 6 : 0), same = seen[j].st == st && !(look && e->id == FL_LOOK);
        if (j == at) {
            const u8 *v = &nf[1 + 0x13C];
            int a = 0, hz = 0;
            while (a < 14 && v[a] == ' ') a++;
            for (int k = 0; k < 12; k++) {
                u8 c = a + k < 14 ? v[a + k] : 0;
                if (id == 0x67 && hz < 2 && c <= ' ') c = (u8)"Hz"[hz++];      /* the tone: the box had its Hz in a picture, the cell in the text */
                same &= seen[j].v[k] == c; seen[j].v[k] = c;
            }
        }
        if (!same) { seen[j].st = (u8)st; if (e->kind == FL_ROW) row(fb, e, seen[j].v, st, FL_SIZE); else key(fb, e, st); }
        j++;
    }
}

/* the list again, whole, from what its rows said last: another style while a row is open, another layout under it */
/* the value box on the home screen: Yaesu paints it only for a new value, TINT's page changes under it */
void chaotic_box_again(void) { if (!fl_full && MIRROR[0] == 0x31) ((void (*)(const u8 *))IMG(0x397B0))((const u8 *)MIRROR); }
static void fl_redraw(void)
{
    u16 *fb = fb_from_handle(METER_FB_HANDLE);
    u8 st[32]; for (int i = 0; i < 32; i++) st[i] = seen[i].st;
    ground(fb, fl_tab); fl_redo = 0;
    for (int i = FL_START[fl_tab], j = 0; i < FL_START[fl_tab + 1] && j < 32; i++) {
        const struct fl_e *e = &FL_E[i];
        if (e->kind != FL_ROW && e->kind != FL_KEY) continue;
        if (st[j] != 0xFF) { seen[j].st = st[j]; if (e->kind == FL_ROW) row(fb, e, seen[j].v, st[j], FL_SIZE); else key(fb, e, st[j]); }
        j++;
    }
}

/* ---- taps */
static int shown(void) { return fl_on && fl_tab >= 0 && (MIRROR[0] == 0x31 ? fl_edit : MIRROR[0] == 0x37 && (FRAME(0x13A) & 3) == FL_PAGE[fl_tab]); }

/* from the touch-down entry: 1 = ours, swallowed */
int chaotic_fl_touch(int x, int y)
{
    if (fl_full && pk_on && MIRROR[0] == 0x37) { chaotic_pk_touch(x, y); return 1; }
    if (fl_full && lp_on && MIRROR[0] == 0x37) { lp_touch(x, y); return 1; }
    if (!shown() || y < FL_TOP) return 0;
    for (int i = FL_START[0]; i < FL_START[FL_NT]; i++) {
        const struct fl_e *e = &FL_E[i];
        if (x < e->x || x >= e->x + EW(e) || y < EY(e) || y >= EY(e) + EH(e)) continue;
        if (e->kind == FL_TAB) {
            if (e->id == fl_tab) break;
            int w = TAB_WIDGET + (e->id == 3 ? 4 : FL_PAGE[e->id]);      /* CW: page 2 with the knob on its first row (TAB4) */
            chaotic_send_raw(1, w, 0); chaotic_send_raw(0, w, 0);          /* one frame, on that page */
            break;
        }
        if (i < FL_START[fl_tab] || i >= FL_START[fl_tab + 1]) continue;
        if (e->kind == FL_ROW || e->kind == FL_KEY) {
            int j = 0;
            for (int k = FL_START[fl_tab]; k < i; k++) j += FL_E[k].kind == FL_ROW || FL_E[k].kind == FL_KEY;
            held = WIDGET(j < 32 ? live[j] : e->id);
            chaotic_send_raw(1, held, 0);
        }
        break;
    }
    return 1;                                      /* between rows too: nothing of the home screen is on screen */
}

/* under a value box Yaesu's touch code finds nothing where our rows are, so it reports no lift either, and MAIN took a tap for a long press:
 * the lift is ours to report then (every UI tick, from the boxes' call above) */
static void let_up(void)
{
    if (fl_full && fl_on && MIRROR[0] == 0x37 && shown() && bcn_of(MIRROR) != fl_bcn) {      /* BEACON tapped: MAIN steps OFF, AUTO, SMART and no cell changes, so Yaesu's code does not call the list */
        fl_bcn = (u8)bcn_of(MIRROR);
        for (int i = FL_START[fl_tab], j = 0; i < FL_START[fl_tab + 1] && j < 32; i++) {
            const struct fl_e *e = &FL_E[i];
            if (e->kind != FL_ROW && e->kind != FL_KEY) continue;
            if (e->id == 0x83) row(fb_from_handle(METER_FB_HANDLE), e, seen[j].v, seen[j].st, FL_SIZE);
            j++;
        }
    }
    chaotic_fl_lift();
}

/* a row held while the screen under it changed (its value box ran out, a dialog came, a front key closed the list): Yaesu's touch code no longer
 * finds the row, and MAIN held it until the next touch, whose lift then was the old row's.  With the box up at once, else 50 ms after the lift,
 * so that Yaesu's own report, where there is one, comes first (chaotic_fl_send).  From here and from the meters' tick (style.c) */
u32 chaotic_pen_up;                                      /* the last tick a finger was seen */
void chaotic_fl_lift(void)
{
    if (PEN_DOWN) { chaotic_pen_up = TICK; return; }
    int late = TICK - chaotic_pen_up >= 5;
    if (late) chaotic_pmg_took = 0;                      /* PMG's finger is gone (pmg.c): until the next touch-down every report of Yaesu's was held back */
    if (held && (late || MIRROR[0] == 0x31)) { u16 w = held; held = 0; chaotic_send_raw(0, w, 0); }
}

/* from the report to MAIN: the release at lift becomes the held row's; 1 = drop the stock one.  Yaesu's touch code still reports
 * the home screen's widgets under the list (soft keys, meters, VFOs ...): none of them while the list is up */
static u8 let_go;                         /* a press MAIN had: its release goes too (a dialog's BACK lifts over the list) */
int chaotic_fl_send(int press, int widget, int r2)
{
    if (held && !press) { u16 w = held; held = 0; chaotic_send_raw(0, w, r2); return 1; }
    if (chaotic_pmg_took) return 1;                      /* a card or the picker took this finger (pmg.c) */
    if (!press && let_go) { let_go = 0; return 0; }
    int drop = shown() && widget >= 0x1000 && widget < 0x1200;
    /* a dialog or a banner over the list: its own keys (0x1040-0x1059) count, the meters and ATT row hidden below do not.  In stacked
     * ATT's pick, opened that way, left the home screen without its frequencies */
    if (fl_full && (MIRROR[0] == 0x30 || MIRROR[0] == 0x31) && ((widget >= 0x1010 && widget <= 0x101D) || (widget >= 0x1060 && widget <= 0x1071))) drop = 1;
    if (press) let_go = !drop;
    return drop;
}

/* the home screen again, whole, after the list (experiment) */
