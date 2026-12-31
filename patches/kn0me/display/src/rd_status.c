/* Status bar: Yaesu's word pictures (LOCK, VOX, FINE ...) become plain words, packed left to right
 * with thin dividers, in the colour of their meaning.
 * The stock status painter (Thumb, 0x40C94) clears the bar, then draws each indicator with `blx r6`
 * (the sprite routine, literal 0x40F98) and ends in our clock hook (chaotic_topbar). The build points
 * its clear (0x40CEE) and its sprite routine at the two functions below; words are collected during
 * the pass and drawn when it ends. Battery, SD and anything unknown go to the sprite routine unchanged. */
#include "light.h"

#define BAR_BG  0x18E4           /* darker than Yaesu's 0x3186: finish.py TOP_BG */
#define WHITE   0xFFFF
#define RED     0xF800
#define DIV     0x630C
#define X0      124              /* after the battery */
/* Id and Vd (chaotic_rd_telemetry): a divider at 676, then D-LEVEL (the knob's function) at 688. SD is not drawn (tools/redesign.py 0x40E68) */
#define T_RIGHT  667
#define T_LEFT   (T_RIGHT - 245)
#define T_SEGS   13              /* 97 px: any wider and 16.8A touches the frame */
#define T_GW     (7 * T_SEGS + 6)
#define T_GAUGE  T_LEFT          /* T_GW x 18 at y 6, as tall as the TEMP gauge */
#define T_ID_R   (T_LEFT + T_GW + 6 + 63)   /* right edge of "16.8A", its widest */
#define T_NUM    (T_ID_R - 65)   /* and its left */
#define T_DIV    (T_ID_R + 9)
#define T_VD_R   T_RIGHT
static u8 plain;                 /* AMMETER without its gauge: the words have its room */
#define T_FROM   (plain ? T_NUM : T_LEFT)
#define X1       (T_FROM - 7)

typedef void (*sprite_t)(u16 *fb, int y, int x, const void *s);
#define sprite ((sprite_t)IMG(0x62818))
typedef void (*bar_fill_t)(u16 *fb, int y, int x, int w, int h, u32 c);
#define bar_fill ((bar_fill_t)IMG(0x62A9C))

static const struct { u32 desc; const char *word; u16 colour; } WORDS[] = {
    {IMG(0xDDC10), "LOCK", WHITE}, {IMG(0xDCE70), "REC", RED}, {IMG(0xDCE80), "S.REC", RED},
    {IMG(0xDCE40), "MSG", WHITE}, {IMG(0xDDBC0), "FAST", WHITE}, {IMG(0xDDBD0), "FINE", WHITE},      /* white as the rest */
    {IMG(0xDDBE0), "S-DX", WHITE}, {IMG(0xDDBF0), "VOX", WHITE}, {IMG(0xDDC30), "ATAS", RED},
    {IMG(0xDDC20), "TUNE", RED}, {IMG(0xDDC50), "ANT1", WHITE}, {IMG(0xDDC60), "ANT2", WHITE},
};
#define NW (sizeof WORDS / sizeof WORDS[0])
#define ICONS 4
static u8 on[NW]; static const void *icon[ICONS], *alarm; static int nicon, dirty;

void chaotic_rd_status_clear(u16 *fb, int y, int x, int w, int h, u32 c)
{
    for (unsigned i = 0; i < NW; i++) on[i] = 0;
    nicon = 0; alarm = 0; dirty = 1;
    bar_fill(fb, y, x, w, h, c);
}

void chaotic_rd_status_sprite(u16 *fb, int y, int x, const void *d)
{
    for (unsigned i = 0; i < NW; i++)
        if ((u32)d == WORDS[i].desc) { on[i] = 1; return; }
    if (x == 176) { alarm = d; return; }       /* HI-SWR (and its blink): first in the row, never under a word */
    if (x > 440 && x < 540) { if (nicon < ICONS) icon[nicon++] = d; return; }   /* GPS, bell, Bluetooth: in the row (never at
                                                                               * their stock x, now under Id) */
    sprite(fb, y, x, d);
}

/* ---- LOCK: while the radio is locked, the
 * FUNC knob takes no input (hook_custom.S) and a white padlock takes its function's name, centred where the name is
 * (Yaesu draws it centred at x 740, 0x3E014). The name's last drawing is kept, to be drawn again on unlock. */
#include "lock_icon.h"
#define LOCKED   (FRAME(0x19) & 8)
#define NAME_X   740
#define SLOT_X   680             /* the name's room: after the divider at 676, to the bar's end */
#define LOCK_X   (NAME_X - LOCK_W / 2)
#define LOCK_Y   5
static struct { u16 g[16]; int n, size, line, x, y, al, a6, a7; u32 fg, bg; u8 ok; } nm;
static u8 padlocked;
static void slot_clear(u16 *fb) { fill_rect(fb, BAR_BG, 2, SLOT_X, SCREEN_W - SLOT_X, 26); }
static void padlock(u16 *fb)
{
    slot_clear(fb);
    for (int r = 0; r < LOCK_H; r++) {
        u16 *row = fb + (LOCK_Y + r) * SCREEN_W + LOCK_X;
        for (int c = 0; c < LOCK_W; c++) {
            int a = LOCK_ICON[r][c];
            if (!a) continue;
            int rr = (BAR_BG >> 11) + ((31 - (BAR_BG >> 11)) * a) / 15, gg = (BAR_BG >> 5 & 63) + ((63 - (BAR_BG >> 5 & 63)) * a) / 15,
                bb = (BAR_BG & 31) + ((31 - (BAR_BG & 31)) * a) / 15;
            row[c] = STYLED ? (u16)LT->mixc(lt_bar(LOCK_Y + r), lt_ib(0xFFFF), a * 31 / 15) : (u16)(rr << 11 | gg << 5 | bb);
        }
    }
    padlocked = 1;
}
#define LOCK_PROBE(fb) ((fb)[(LOCK_Y + 14) * SCREEN_W + LOCK_X + 2])      /* a pixel of the body, always white */

/* ---- PARK FUNC: the knob's function is none, so its name's place has GLYPH's
 * picture, white, 19 high; the lamp when GLYPH is OFF.  Known by the name, which comes with the drawing: the mirror is a frame late here */
int chaotic_park_sign(u16 *fb, int x, int y);                  /* splash.c: which one; fb 0: only that */
void chaotic_glyph_now(int g);
#define PARK_Y 5
#define PARK_W 114                                            /* the most that fits, a hair from the divider and the edge */
int chaotic_tag_glyph(u16 *fb, int g, int x, int y);          /* splash.c: fb 0, its width at twice its size */
const char *chaotic_my_call(void);                            /* scope_line.inc */
int chaotic_tf_w(const char *s); int chaotic_tf_text(u16 *fb, int x, int y, const char *s, u32 c);      /* bands.c: CALL's letters */
static u32 parked;                                            /* what stands there, 0 nothing */
/* the call sign goes beside it, but not while WIDGET is CALL, which has it on the scope line */
static const char *park_call(void) { static u8 show; if (METER_BLOCK()) show = (FRAME(0xA1) >> 4 & 7) != 5; return show ? chaotic_my_call() : ""; }      /* 5: SL_CALL */
static u32 park_key(void) { u32 k = (u32)chaotic_park_sign(0, 0, 0); for (const char *s = park_call(); *s; s++) k = k * 131 + (u8)*s; return k | 1u << 31; }
static int name_is_park(void) { return nm.ok && nm.n == 9 && nm.g[0] == 'P' && nm.g[3] == 'K' && nm.g[5] == 'F'; }
static void park_sign(u16 *fb)
{
    const char *s = park_call(); int g = chaotic_tag_glyph(0, chaotic_park_sign(0, 0, 0), 0, 0) / 2, w = *s ? chaotic_tf_w(s) + 8 : 0;
    if (g + w > PARK_W) w = 0;                                /* a long one: the picture alone */
    int x = NAME_X - (g + w) / 2;
    slot_clear(fb); parked = park_key();
    chaotic_park_sign(fb, x + g / 2, PARK_Y);
    if (w) chaotic_tf_text(fb, x + g + 8, PARK_Y, s, STYLED ? lt_ib(WHITE) | LIT_C : WHITE);
}

int chaotic_look_word(u16 *g);                         /* look_page.inc */
int chaotic_rd_func_name(u16 *fb, const u16 *g, int n, int size, int line, u32 fg, u32 bg, int x, int y, int al, int a6, int a7)
{
    if (x != NAME_X || y != 6) return draw_text(fb, g, n, size, line, fg, bg, x, y, al, a6, a7);
    u16 own[16]; int m = chaotic_look_word(own); if (m) g = own, n = m, size = m > 7 ? 18 : m > 6 ? 21 : 23;      /* the letters' width: the room ends at the edge */
    if (n <= 16) {
        for (int i = 0; i < n; i++) nm.g[i] = g[i];
        nm.n = n; nm.size = size; nm.line = line; nm.fg = fg; nm.bg = bg; nm.x = x; nm.y = y; nm.al = al; nm.a6 = a6; nm.a7 = a7; nm.ok = 1;
    }
    if (LOCKED) { padlock(fb); return 0; }
    if (n <= 16 && name_is_park()) { padlocked = 0; park_sign(fb); return 0; }
    if (padlocked || parked) { slot_clear(fb); padlocked = parked = 0; }
    return draw_text(fb, g, n, size, line, fg, bg, x, y, al, a6, a7);
}

/* every pass of the top bar: LOCK on or off since, or the padlock cleared away */
static void lock_tick(u16 *fb)
{
    if (METER_BLOCK() && (FRAME(0x96) & 0xC0) == 0x40) chaotic_glyph_now(FRAME(0x96) & 63);      /* GLYPH as MAIN has it now */
    if (LOCKED) { parked = 0; if (!padlocked || LOCK_PROBE(fb) != lt_ib(0xFFFF)) padlock(fb); return; }
    if (parked && parked != park_key()) park_sign(fb);
    if (!padlocked) return;
    slot_clear(fb); padlocked = 0;
    if (name_is_park()) { park_sign(fb); return; }
    if (nm.ok) draw_text(fb, nm.g, nm.n, nm.size, nm.line, nm.fg, nm.bg, nm.x, nm.y, nm.al, nm.a6, nm.a7);
}

int chaotic_cov_text(u16 *fb, int x, int y, const char *s, u16 c);   /* rd_filter.c */
int chaotic_cov_width(const char *s);
#define WORD_Y  6                /* the letters' top row: their capitals on Id and Vd's (bar_font.h) */

void chaotic_rd_status_words(u16 *fb)
{
    lock_tick(fb);
    if (METERS() && plain != (READING(0x85) >> 6 & 1)) {      /* the words again, with more room or less; Id and Vd see their divider gone */
        plain ^= 1; dirty = 1; fill_rect(fb, BAR_BG, 0, X0, T_RIGHT + 10 - X0, 30);
    }
    if (!dirty) return;
    dirty = 0;
    int x = X0, first = 1;
    if (alarm) { sprite(fb, 6, x, alarm); x += ((const u16 *)alarm)[0] + 9; first = 0; }
    for (unsigned i = 0; i < NW; i++) {
        if (!on[i]) continue;
        if (WORDS[i].desc == IMG(0xDDC10)) continue;        /* LOCK: the padlock in the knob's place says it (below) */
        if (alarm && (WORDS[i].desc == IMG(0xDDC10) || WORDS[i].desc == IMG(0xDDBD0) || WORDS[i].desc == IMG(0xDDBE0)))
            continue;                                       /* HI-SWR supersedes LOCK, FINE and S-DX */
        if (x + (first ? 0 : 9) + chaotic_cov_width(WORDS[i].word) > X1) continue;   /* whole, or not at all: a shorter
                                                                                      * word after it may still fit */
        if (!first) { fill_rect(fb, DIV, 7, x, 1, 16); x += 9; }
        x = chaotic_cov_text(fb, x, WORD_Y, WORDS[i].word, WORDS[i].colour) + 9; first = 0;   /* Id and Vd's letters (cov_font.h) */
        if (x > X1) break;
    }
    for (int i = 0; i < nicon; i++) {
        if (x + (first ? 0 : 9) + ((const u16 *)icon[i])[0] > X1) break;   /* whole, or not at all */
        if (!first) { fill_rect(fb, DIV, 7, x, 1, 16); x += 9; }
        sprite(fb, 2, x, icon[i]); x += ((const u16 *)icon[i])[0] + 9; first = 0;
    }
}

/* Supply voltage and drain current, moved up from the receiver's header into the status bar: the radio's health in one place. They sit at the bar's right, just left of D-LEVEL, and the words
 * above stop short of them (X1). Drawn like the TEMP gauge at the left end: an outlined gauge for Id, then
 * the readings in the mode box's letters, blended onto the bar's grey (bar_font.h); a divider between them as
 * between the words. Vd turns amber below 11.5 V and red below 10.8 V. */
#include "bar_font.h"
#define C_OFFSEG 0x3186

/* right-aligned at `right`, in white, amber or red (ci 0-2), on the bar's grey: each covered pixel gets its shade
 * from BAR_RAMP, already blended onto that grey, so nothing is read back from the screen */
static int bar_text(u16 *fb, int right, const char *t, int ci)
{
    const bar_glyph_t *g[8]; int n = 0, w = 0;
    for (; *t && n < 8; t++)
        for (unsigned j = 0; j < sizeof BAR_FONT / sizeof BAR_FONT[0]; j++)
            if (BAR_FONT[j].ch == *t) { g[n++] = &BAR_FONT[j]; w += BAR_FONT[j].adv; break; }
    int pen = right - w + 1;                       /* no tracking after the last glyph */
    const u16 *ramp = BAR_RAMP[ci];
    for (int i = 0; i < n; i++) {
        u16 *row = fb + 6 * SCREEN_W + pen + g[i]->xoff;
        for (int r = 0, k = g[i]->at; r < BAR_ROWS; r++, row += SCREEN_W)
            for (int x = 0; x < g[i]->w; x++, k++) { int a = BAR_LEVEL(k); if (a) row[x] = STYLED ? (u16)LT->mixc(lt_bar(6 + r), lt_ib(ci == 2 ? 0xF800 : ci ? 0xFC00 : 0xFFFF), a * 31 / 15) : ramp[a]; }
        pen += g[i]->adv;
    }
    return w;
}

static void tenths(char *t, int v10, char unit)
{
    int n = 0;
    if (v10 < 0) v10 = 0;
    if (v10 > 999) v10 = 999;
    if (v10 >= 100) t[n++] = '0' + v10 / 100;
    t[n++] = '0' + v10 / 10 % 10; t[n++] = '.'; t[n++] = '0' + v10 % 10; t[n++] = unit; t[n] = 0;
}

int chaotic_any_tx(void);                                     /* icom_meters.c */
static u32 key; static int shown;
void chaotic_rd_restyle(u16 *fb)                              /* another style: the bar and all on it */
{
    const u8 *f = (const u8 *)0x60935BB4u;                       /* the last frame.  Yaesu's painter (0x40C94), all of it: a bare fill took the battery and his other icons */
    if (f[0] == 0x20 || f[0] == 0x31 || f[0] == 0x37) ((void (*)(const u8 *, const u8 *, int))0x60440C95u)(f, f, 1);
    else fill_rect(fb, BAR_BG, 0, 0, SCREEN_W, 30);
    dirty = 1; shown = 0;
    if (LOCKED) { padlock(fb); return; }
    padlocked = 0;
    if (name_is_park()) park_sign(fb);
    else if (nm.ok) draw_text(fb, nm.g, nm.n, nm.size, nm.line, nm.fg, nm.bg, nm.x, nm.y, nm.al, nm.a6, nm.a7);
}
void chaotic_rd_telemetry(u16 *fb)
{
    u16 *probe = fb + 10 * SCREEN_W + T_RIGHT + 9;     /* the divider after Vd: always drawn, gone after the bar's clear */
    if (!METERS()) {
        if (shown) { fill_rect(fb, BAR_BG, 0, T_FROM, T_RIGHT + 10 - T_FROM, 30); shown = 0; }   /* with the divider at 676 */
        return;
    }
    int vdd = READING(0x7E), id = READING(0x7F), v10 = vdd < 100 ? -1 : (vdd * 138 + 101) / 203, a10;      /* MAIN's scale (0xFFF2877C): 13.8 V is 203, through 0; Yaesu's dial has its marks there too */
    static const u8 ID25[] = {0, 56, 101, 142, 187, 246};     /* the SPA-1's 0-25 A scale */
    if (HIGH_POWER()) {
        int k = 0;
        while (k < 4 && id > ID25[k + 1]) k++;
        a10 = 50 * k + 50 * (id - ID25[k]) / (ID25[k + 1] - ID25[k]);
    } else
        a10 = id * 30 / 246;               /* 10 W radio: 0-3 A */
    int lit = HIGH_POWER() ? (a10 * T_SEGS + 125) / 250 : (a10 * T_SEGS + 15) / 30;
    if (lit > T_SEGS) lit = T_SEGS;
    int vci = v10 < 0 ? 0 : v10 < 108 ? 2 : v10 < 115 ? 1 : 0;
    /* Id is the PA's drain current, 0 on receive: shown on transmit, or always with SETUP > DISPLAY SETTING > DISPLAY >
     * AMMETER = ALWAYS, which MAIN sends in bit 7 of data 0x88 (make_main_meters.py); without the gauge: bit 6 of data 0x85 (make_main_line.py) */
    int amps = chaotic_any_tx() || READING(0x88) >> 7;
    u32 k = (u32)(v10 + 1) | (u32)(amps ? a10 : 0) << 12 | (u32)(amps ? lit : 0) << 24 | (u32)vci << 28 | (u32)amps << 31;
    if (shown && key == k && *probe == lt_s(DIV)) return;
    fill_rect(fb, BAR_BG, 3, T_FROM, T_RIGHT - T_FROM + 1, 25);
    char t[8];
    if (amps) {
        if (!plain) {                                          /* gauge: 2 px outline, T_SEGS segments */
            fill_rect(fb, WHITE, 6, T_GAUGE, T_GW, 18);
            fill_rect(fb, BAR_BG, 8, T_GAUGE + 2, T_GW - 4, 14);
            for (int s = 0; s < T_SEGS; s++) fill_rect(fb, s < lit ? WHITE : STYLED ? lt_ofb() | LIT_C : C_OFFSEG, 10, T_GAUGE + 4 + 7 * s, 5, 10);
        }
        tenths(t, a10, 'A'); bar_text(fb, T_ID_R, t, 0);
        fill_rect(fb, DIV, 7, T_DIV, 1, 16);
    }
    fill_rect(fb, DIV, 7, T_RIGHT + 9, 1, 16);                 /* and between Vd and the knob's function */
    if (v10 < 0) bar_text(fb, T_VD_R, "--.-V", 0); else { tenths(t, v10, 'V'); bar_text(fb, T_VD_R, t, vci); }
    key = k; shown = 1;
}
