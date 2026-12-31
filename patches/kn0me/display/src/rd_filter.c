/* The receiver's filter, in words: its width (and shift, when not 0) as keys beside the mode tag, single layout.
 * The filter window itself is Yaesu's in every mode: its picture and its live spectrum, which
 * the radio paints there (the emulator does not feed it). Our response curve covered the spectrum in SSB/AM, and
 * the FM window's TONE / SHIFT words sat under it; both are gone. Called from chaotic_bands every UI tick while
 * the caption row is shown. */
#include "light.h"

#define VAL  0xFFFF
static struct { u32 key; short y; } ft;

static int put(u16 *g, int n, const char *s) { while (*s) g[n++] = (u8)*s++; return n; }
static int num(u16 *g, int n, int v)
{
    char b[8]; int k = 0;
    if (v == 0) b[k++] = '0';
    while (v) { b[k++] = (char)('0' + v % 10); v /= 10; }
    while (k) g[n++] = (u16)b[--k];
    return n;
}
static int hz(u16 *g, int n, int v)              /* 500 Hz, 2.4 kHz, 16 kHz */
{
    if (v < 1000) { n = num(g, n, v); return put(g, n, " Hz"); }
    n = num(g, n, v / 1000);
    if (v < 10000) { g[n++] = '.'; g[n++] = (u16)('0' + (v % 1000) / 100); }
    return put(g, n, " kHz");
}

/* ---- SSB, CW, AM, data: the width beside the mode, out of the picture --------
 * The passband picture stays clean while WIDTH and SHIFT turn it. The width is a key joined to the left of the
 * mode tag (720-796, rd_grid.c), the same machined face, white text: "3.0 kHz", "500 Hz". A shift other than 0
 * gets a second key left of it, its value amber; it goes when the shift is back at 0. Single layout only, as the
 * window. The picture's baseline is still carried left to the window's edge. Glyphs are 4-bit coverage
 * (cov_font.h), blended onto the face; a new value repaints its key's face first. */
#include "cov_font.h"
#define HD_Y    32               /* the mode tag's row (single) */
#define HD_H    22
#define HD_X1   720              /* the mode tag's left edge (rd_grid.c) */
#define HD_W    96               /* the width's key: 624-719 */
#define SH_W    92               /* the shift's key: 532-623; the band tag stops at 528 (bands.c) */
extern u16 chaotic_amber;         /* T-COLOR (custom.c) */
#define AMB     (chaotic_amber == 0xFC00 ? 0xFCA5 : chaotic_amber)    /* the soft keys' amber */
#define RGB(r, g, b) ((u16)(((r) >> 3) << 11 | ((g) >> 2) << 5 | (b) >> 3))
static struct { short px, py; u16 was; u8 on, shw, lost; u16 *fb; int w, sh; } hd;   /* lost: cut by a clear of Yaesu's */

static const cov_glyph_t *cg(char c)
{
    for (unsigned i = 0; i < sizeof COV / sizeof COV[0]; i++) if (COV[i].ch == c) return &COV[i];
    return 0;
}
static int cov_width(const char *s)
{
    int w = 0;
    for (; *s; s++) { const cov_glyph_t *g = cg(*s); w += g ? g->adv : COV_SPACE; }
    return w - 1;
}
static u16 blend(u16 b, u16 c, int a)
{
    int r = (b >> 11) + (((c >> 11) - (b >> 11)) * a) / 15, g = (b >> 5 & 63) + (((c >> 5 & 63) - (b >> 5 & 63)) * a) / 15,
        bl = (b & 31) + (((c & 31) - (b & 31)) * a) / 15;
    return (u16)(r << 11 | g << 5 | bl);
}
static void cov_text(u16 *fb, int x, int y, const char *s, u16 c, int mark)
{
    int pen = x;
    c = (u16)(y < 24 ? lt_ib(c) : lt_i(c));
    for (; *s; s++) {
        const cov_glyph_t *g = cg(*s);
        if (!g) { pen += COV_SPACE; continue; }
        for (int r = 0; r < COV_ROWS; r++)
            for (int i = 0; i < g->w; i++) {
                int a = COV_LEVEL(g->at + r * g->w + i), gx = pen + g->xoff + i;
                if (!a) continue;
                u16 *p = fb + (y + r) * SCREEN_W + gx;
                *p = blend((u16)lt_bg(*p, y + r), c, a);
                if (a == 15 && mark) { hd.px = (short)gx; hd.py = (short)(y + r); hd.was = *p; }
            }
        pen += g->adv;
    }
}
/* the status bar's words (rd_status.c): the same letters, in colour c, onto what is under them; returns the pen */
int chaotic_cov_width(const char *s) { return cov_width(s) + 1; }   /* what chaotic_cov_text advances, less its gap */
int chaotic_cov_text(u16 *fb, int x, int y, const char *s, u16 c)
{
    cov_text(fb, x, y, s, c, 0);
    return x + cov_width(s) + 1;
}
static int ctext(char *b, int n, const u16 *g, int k) { for (int i = 0; i < k; i++) b[n++] = (char)g[i]; b[n] = 0; return n; }

void chaotic_rd_open(u16 *fb, int y, int x, int w, int h);      /* rd_grid.c */
/* one key's face, as the mode tag's (rd_grid.c): rounded on the left, a dark seam on the right where it joins */
void chaotic_key_seam(u16 *fb, int x0, int y, int w)
{
    if (OPEN) { chaotic_rd_open(fb, y, x0, w, HD_H); lt_rule(fb, y + 3, x0 + w - 1, HD_H - 6); return; }
    for (int i = 0; i < HD_H; i++) {
        int k = i * 256 / (HD_H - 1), in = (i == 0 || i == HD_H - 1) ? 2 : (i == 1 || i == HD_H - 2) ? 1 : 0;
        u16 c = RGB(56 - (38 * k >> 8), 58 - (39 * k >> 8), 65 - (43 * k >> 8));
        if (i == 1) c = (u16)HD_LIT(y + 1);
        else if (STYLED) c = (u16)lt_key(i, HD_H);
        for (int j = 0; j < in; j++) fb[(y + i) * SCREEN_W + x0 + j] = 0;      /* a wider one may have stood there */
        fill_rect(fb, c | (STYLED ? LIT_C : 0), y + i, x0 + in, w - 1 - in, 1);
    }
    fill_rect(fb, 0x0821, y, x0 + w - 1, 1, HD_H);
}
#define face(fb, x0, w) chaotic_key_seam(fb, x0, HD_Y, w)
static void header(u16 *fb, int w, int sh)
{
    u16 v[16]; char t[16];
    int x0 = HD_X1 - HD_W;
    hd.on = 0;                     /* first: the shift key's black fill below comes back through chaotic_rd_header_damage */
    face(fb, x0, HD_W);
    ctext(t, 0, v, hz(v, 0, w));
    cov_text(fb, x0 + (HD_W - 1) / 2 - cov_width(t) / 2, HD_Y + 2, t, VAL, 1);
    if (sh) {
        int n = 0; if (sh > 0) v[n++] = '+'; else { v[n++] = '-'; sh = -sh; }
        ctext(t, 0, v, hz(v, n, sh));
        face(fb, x0 - SH_W, SH_W);
        cov_text(fb, x0 - SH_W + (SH_W - 1) / 2 - cov_width(t) / 2, HD_Y + 2, t, AMB, 0);
    } else if (hd.shw) fill_rect(fb, 0, HD_Y, x0 - SH_W, SH_W, HD_H);
    hd.shw = sh != 0; hd.on = 1; hd.lost = 0; hd.fb = fb; hd.w = w; hd.sh = sh;
}
static void unheader(u16 *fb)
{
    int on = hd.on, shw = hd.shw;
    hd.on = hd.shw = 0;            /* first, as in header() */
    if (on) fill_rect(fb, 0, HD_Y, HD_X1 - HD_W - (shw ? SH_W : 0), HD_W + (shw ? SH_W : 0), HD_H);
}

/* CLAR is said in the row above the scope: the keys stay.  Until then Yaesu's words stood across them here, and they went. */
#define SINGLE() (!(FRAME(0) & ~8))    /* layout 0, or 8 with MULTI or CW DECODE: the same header */
/* NB, DNR and the tone stand left of the keys (strip.c): where that is, 0 while Yaesu is at them */
int chaotic_keys_x(void) { return hd.lost ? 0 : hd.on ? HD_X1 - HD_W - (hd.shw ? SH_W : 0) : HD_X1; }
int chaotic_lv(const volatile u8 *f, int slot);
void chaotic_strip1(u16 *fb, int tags), chaotic_strip_tick(u16 *fb, int layout);
int chaotic_strip_left(int x);

/* From the stock rectangle clear's hook (chaotic_damage), before the clear runs: Yaesu is about to draw in this row.
 * Where it clears part of the keys, the rest of the keys comes off now, before his words go on, and the UI tick (chaotic_rd_width_tick) puts them back when the row is ours again. */
void chaotic_rd_header_damage(u16 *fb, int x, int y, int w, int h)
{
    /* only the keys' own layer (OIR, either of its two buffers): SETUP and the other pop-ups clear across this row on
     * their own layers, and a black fill there stayed over the key */
    if (!hd.on || (fb != hd.fb && fb != fb_from_handle(METER_FB_HANDLE))) return;
    int x0 = HD_X1 - HD_W - (hd.shw ? SH_W : 0);
    if (x >= HD_X1 || x + w <= x0 || y >= HD_Y + HD_H || y + h <= HD_Y) return;
    hd.on = 0; hd.lost = 1; hd.fb = fb;                         /* first: the fill below comes back through this hook */
    fill_rect(fb, 0, HD_Y, x0, HD_X1 - x0, HD_H);
    hd.shw = 0;
}

/* On transmit (this block's digits red) in SSB and AM, the key shows the passband that goes on the air, from TX BPF SEL
 * (SETUP > RADIO SETTING > MODE SSB / MODE AM), which our MAIN stub sends at data 0x88 (0x87 is the frequency colour's setting): value + 1, low nibble SSB,
 * high nibble AM (make_main_meters.py; 0 from a MAIN without it: then the RX width, as before). SSB: high - low
 * edge; AM: both sidebands, twice the high edge. No shift key on transmit: IF SHIFT is a receive control. */
static const u16 TX_SSB[7] = {3000, 2800, 2600, 2400, 2200, 4000, 4000};   /* 50-3050 ... 400-2600, 50-4000 Hz (SQ9PD) */
static const u16 TX_AM[6]  = {6100, 5800, 5600, 5400, 5200, 8000};
static int tx_width(int *sh)
{
    int m = FRAME(0xA2) & 0x1F, b = FRAME(0x88), s = b & 7, a = b >> 4 & 7;    /* bit 7: AMMETER (rd_status.c); bit 3: SCOPE GRID's (scope_grid.c) */
    if ((FRAME(0xA6) & 7) != 2 || FRAME(0x7B) != 0xC5) return 0;
    if (m <= 1 && s >= 1 && s <= 7) { *sh = 0; return TX_SSB[s - 1]; }       /* LSB, USB */
    if ((m == 4 || m == 5) && a >= 1 && a <= 6) { *sh = 0; return TX_AM[a - 1]; }   /* AM, AM-N */
    return 0;
}
#define WIDTH(w, sh) int sh = (short)(FRAME(0xD9) << 8 | FRAME(0xDA)), w = FRAME(0xD3) << 8 | FRAME(0xD4); \
                     { int t_ = w ? tx_width(&sh) : 0; if (t_) w = t_; }

/* No width, so no key: but one wiped just before a screen change is wiped in one of the layer's two buffers, and Yaesu may
 * draw the new screen in the other, where it still stands (FUNC, then V/M to a blank channel).  One look at each key's
 * top highlight row; a box of strip.c's may stand there instead: what is left of it, then. */
static void stale(u16 *fb)
{
    const u16 *top = fb + (HD_Y + 1) * SCREEN_W;
    if (hd.on) return;
    static const u16 KEY[2][2] = {{HD_X1 - HD_W, HD_W}, {HD_X1 - HD_W - SH_W, SH_W}};
    for (int i = 0; i < 2; i++) {
        int x = KEY[i][0], e = x + KEY[i][1], s = chaotic_strip_left(e - 40);
        if (s > e) s = e;
        if (s ? s - 6 > x && top[s - 6] == HD_LIT(HD_Y + 1) : top[e - 40] == HD_LIT(HD_Y + 1)) fill_rect(fb, 0, HD_Y, x, (s ? s : e) - x, HD_H);
    }
}

void chaotic_rd_filter_text(u16 *fb, int row)
{
    WIDTH(w, sh)
    u32 key = !SINGLE() || !w ? 0                             /* not single, or no width (a blank memory channel) */
            : ((u32)w << 16 ^ (u32)(sh & 0xFFFF)) | 0x80000000u;
    if (!w || !SINGLE()) stale(fb);                          /* and off the single layout: MAIN/SUB held left it in dual */
    int hgone = hd.on && (fb[hd.py * SCREEN_W + hd.px] != hd.was    /* something cleared the header under the key: */
                          || fb[(HD_Y + 1) * SCREEN_W + HD_X1 - 40] != HD_LIT(HD_Y + 1));   /* its text, or its top (FUNC's) */
    if (!hgone && !hd.lost && key == ft.key && row == ft.y) { if (SINGLE()) chaotic_strip1(fb, FRAME(0xC7) | chaotic_lv(&FRAME(0), 0)); return; }
    if (key) header(fb, w, sh);
    else if (hd.on) { if (SINGLE()) unheader(fb); else hd.on = hd.shw = 0; }   /* off the single layout the stock clears */
    if (!w) hd.lost = 0;
    ft.key = key; ft.y = (short)row;
    if (SINGLE()) chaotic_strip1(fb, FRAME(0xC7) | chaotic_lv(&FRAME(0), 0));
}

/* Every UI tick, from the meter routine: off the home screen's scope (FUNC's grid) the caption row is not drawn and
 * chaotic_rd_filter_text does not run, but the header stays, and a clear can cut the key. Where the mode tag is up
 * (its top highlight row), the key follows the width and shift, and comes back whole; in FM it goes. */
void chaotic_rd_width_tick(void)
{
    /* the buffer the meters draw in now, not the one the key was last drawn in: that may be on show, and is then copied
     * over; "16 kHz" was lost that way and "3.0 kHz" stayed in FM, the probe pixel white in both */
    u16 *fb = fb_from_handle(METER_FB_HANDLE);
    if (!fb) return;
    chaotic_strip_tick(fb, FRAME(0));
    if (!SINGLE() || fb[(HD_Y + 1) * SCREEN_W + HD_X1 + 10] != HD_LIT(HD_Y + 1)) return;
    if (hd.on || hd.lost) {
        extern u8 chaotic_tints; static u8 tints;
        int tint = STYLED && tints != chaotic_tints;      /* TINT's seam between the two keys */
        tints = chaotic_tints;
        WIDTH(w, sh)
        if (!w) { unheader(fb); hd.lost = 0; }
        else if (hd.lost || tint || w != hd.w || sh != hd.sh || fb[(HD_Y + 1) * SCREEN_W + HD_X1 - 40] != HD_LIT(HD_Y + 1) || fb[hd.py * SCREEN_W + hd.px] != hd.was)
            header(fb, w, sh);
    }
    chaotic_strip1(fb, FRAME(0xC7) | chaotic_lv(&FRAME(0), 0));
}
