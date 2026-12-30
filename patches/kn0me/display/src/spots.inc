/* KN0ME-FTX-1: places of note under the scope's ribbon, in the
 * room where the stock numbers were (single layout, as the ribbon).
 *
 *  - Spots: where FT8, FT4, JS8, WSPR, PSK, SSTV, QRP, AM, calling frequencies
 *    ... show on the scope: a tick on the ribbon where they are (one at each
 *    end of a wide one), their name centred below it.  On 6 m, 2 m and 70 cm
 *    the ARRL band plan's segments too (RPT IN, SIMPLEX, SAT ...), placed last.
 *  - NCDXF beacons: on their five frequencies the spot is named after the
 *    station sending in this 10 s slot (RTC time; any whole-hour zone works).
 *  - The other receiver: a white tick where it is tuned, named SUB or MAIN.
 *  - The stock numbers are not drawn here: they only repeat the dial and SPAN.
 *  - SPOTS on the CUSTOM page has four more, the same room and lettering:
 *    LICENSE: the US licence classes' segments as bars, named after the first class that may send there;
 *    FREQ: round frequencies where they fall, a tick on the ribbon; PEAKS: the three strongest carriers of
 *    the flat scope (fast.c finds them); YAESU: Yaesu's own white line and numbers, none of ours.
 *
 * Included into bands.c (its strip record, ribbon[] and COL[]).
 * Drawn on GR0, one row at a time put together in ribbon[] and copied, only
 * when something changes or somebody cleared it. */
#include "spots_table.h"

u8 chaotic_no_numbers;                          /* read by chaotic_nonum_hook: the scale routine skips its clear and numbers */
static u8 chaotic_spots_on;                     /* bit 7 of data 0xA1: SPOTS on the CUSTOM page (MAIN keeps
                                                   it in RAM: off at power-up).  Off: the ribbon fills the room (bands.c) */
enum { U_OFF, U_SPOTS, U_LICENSE, U_FREQ, U_PEAKS, U_YAESU };
/* which: d[k] = FRAME(k) of a frame.  MAIN sends it in data 0xA1 (bits 0-2, 0-5); bit 7 of that byte, set when it is not 0,
 * says MAIN has it (our RAM is cleared at its first use) */
static int under_mode(int bit7, int block, int a1) { return !bit7 ? U_OFF : !block || a1 < U_SPOTS || a1 > U_YAESU ? U_SPOTS : a1; }
#define UNDER() under_mode(FRAME(0xA1) >> 7, METER_BLOCK(), FRAME(0xA1) & 7)
extern u8 chaotic_peak_on, chaotic_peak_n;      /* fast.c */
extern short chaotic_peak_x[3];
extern u32 chaotic_peak_seq;

typedef void (*rtc_time_t)(u8 *buf);            /* 7 bytes BCD: year, month, day, weekday, hour, minute, second */
#define rtc_time ((rtc_time_t)IMG(0x135D4))

#define SP_MAX 16
#define SP_GAP 6                                /* px between two names */
#define SP_LINES (2 + SP_ROWS)                  /* bar row, a gap, the letters */
_Static_assert(3 + SP_LINES == EXT_ROWS, "the room under the ribbon is the spots'");
typedef struct { short x0, x1, tx, w; const char *s; u8 kind; } lab_t;
enum { SP_EXTRA = SP_LISTEN + 1, SP_ADV, SP_GENERAL, SP_TECH, SP_PEAK, SP_KINDS };   /* LICENSE's classes, as bars; PEAKS */
#define IS_BAR(k) ((k) >= SP_EXTRA && (k) <= SP_TECH)
static lab_t lab[SP_MAX];
static int nlab;
static struct { u32 key; short y, px, py; u16 was; u8 on; } sp;

static int bcd(int b) { return (b >> 4) * 10 + (b & 15); }
static u32 bcd5(int k)                          /* 10 packed digits, Hz */
{
    u32 f = 0;
    for (int i = 0; i < 5; i++) f = f * 100 + (u32)bcd(FRAME(k + i));
    return f;
}

/* seconds into the beacons' 3-minute cycle, from the RTC once a minute and the 10 ms tick between */
static int cycle_s(void)
{
    static u32 at, s0;
    static u8 ok;
    u32 now = TICK;
    if (!ok || now - at > 6000) {
        u8 b[7];
        rtc_time(b);
        s0 = (u32)(bcd(b[5] & 0x7F) * 60 + bcd(b[6] & 0x7F)) % 180;
        at = now; ok = 1;
    }
    return (int)((s0 * 100 + (now - at)) / 100 % 180);
}

static const spfont_t *sp_glyph(char c)
{
    static u8 at[128];                          /* as glyph() in bands.c */
    u8 *k = &at[(u8)c & 127];
    if (!*k) {
        *k = 255;
        for (int i = 0; i < N(SF); i++) if (SF[i].ch == c) *k = (u8)(i + 1);
    }
    return *k == 255 ? 0 : &SF[*k - 1];
}
/* the spots' small letters, SP_ROWS high, onto what is there, their right edge at `right`: words that must stand to the pixel (PMG's RF and AF; Yaesu's
 * font puts them where it likes on the radio) */
__attribute__((noinline, section(".text5"))) void chaotic_sf_text(u16 *fb, int right, int y, const char *s, u32 c)
{
    int n = 0; while (s[n]) n++;
    c = lt_i(c);
    while (n--) {
        const spfont_t *g = sp_glyph(s[n]); if (!g) { right -= SP_SPACE; continue; }
        right -= g->adv;
        for (int i = 0; i < g->w * SP_ROWS; i++) {
            int a = SF_PX[g->at + (i >> 1)] >> (i & 1 ? 4 : 0) & 15; if (!a) continue;
            u16 *q = &fb[(y + i / g->w) * SCREEN_W + right + g->xoff + i % g->w]; int b = *q, r = b >> 11, e = b >> 5 & 63, l = b & 31;
            *q = (u16)((r + ((int)(c >> 11) - r) * a / 15) << 11 | (e + ((int)(c >> 5 & 63) - e) * a / 15) << 5 | (l + ((int)(c & 31) - l) * a / 15));
        }
    }
}
static int text_w(const char *s)
{
    int w = 0;
    for (; *s; s++) { const spfont_t *g = sp_glyph(*s); w += g ? g->adv : SP_SPACE; }
    return w;
}

/* one candidate: [lo, hi] Hz; kept only if its name fits beside those already placed */
static void place(int lo, int hi, const char *name, int kind, int start, int span)
{
    int end = start + span;
    if (nlab >= SP_MAX || hi <= start || lo >= end) return;
    int x0 = lo > start ? LINE_X0 + (int)((u32)(lo - start) * 790u / (u32)span) : LINE_X0;
    int x1 = hi < end ? LINE_X0 + (int)((u32)(hi - start) * 790u / (u32)span) : LINE_X1;
    if (x1 - x0 < 2) { int m = (x0 + x1) / 2; x0 = m - 1; x1 = m + 1; }
    int w = text_w(name);
    for (int t = 0; t < 3; t++) {               /* centred; a wide one (a band plan segment) may slide to either end */
        int tx = t == 0 ? (x0 + x1) / 2 - w / 2 : t == 1 ? x0 + 2 : x1 - 2 - w;
        if (t && x1 - x0 < w + 8) return;
        if (tx < LINE_X0) tx = LINE_X0;
        if (tx + w > LINE_X1) tx = LINE_X1 - w;
        int i = 0;
        for (; i < nlab; i++) {
            if (tx < lab[i].tx + lab[i].w + SP_GAP && lab[i].tx < tx + w + SP_GAP) break;
        }
        if (i == nlab) { lab[nlab++] = (lab_t){(short)x0, (short)x1, (short)tx, (short)w, name, (u8)kind}; return; }
    }
}

/* where a spot's ticks go: one in the middle of a narrow one, one at each end of a wide one (what of it is in view) */
static int ticks_of(const lab_t *l, short *t)
{
    int n = 0;
    if (l->x1 - l->x0 <= 8) t[n++] = (short)((l->x0 + l->x1) / 2);
    else {
        if (l->x0 > LINE_X0) t[n++] = l->x0;
        if (l->x1 < LINE_X1) t[n++] = (short)(l->x1 - 1);
    }
    for (int i = 0; i < n; i++) t[i] = t[i] < LINE_X0 + 3 ? LINE_X0 + 3 : t[i] > LINE_X1 - 4 ? LINE_X1 - 4 : t[i];   /* off the line's end pixels */
    return n;
}

/* y: the room under the ribbon (ribbon at y - 3).  Ticks: 2 px in the spot's colour through the ribbon, a black
 * pixel each side so they show on a ribbon of the same colour, and on down 2 rows towards the name. */
static void spots_draw(u16 *gr, int y)
{
    static const u16 KIND[] = {RGB(225, 225, 225), RGB(225, 225, 225), RGB(225, 225, 225), RGB(225, 225, 225), RGB(225, 225, 225), RGB(150, 152, 160),
                               RGB(255, 255, 255), RGB(200, 202, 210), RGB(160, 162, 170), RGB(120, 122, 130), RGB(255, 255, 255)};      /* shades, as the ribbon */
    u16 shade[SP_KINDS][16];
    for (int k = 0; k < SP_KINDS; k++)
        for (u32 a = 0; a < 16; a++) {
            u32 c = lt_i(KIND[k]);
            if (STYLED) { shade[k][a] = (u16)LT->mixc(LT->page(y + 8), c, (int)(a * 31 / 15)); continue; }
            shade[k][a] = (u16)(((c >> 11) * a / 15) << 11 | ((c >> 5 & 63) * a / 15) << 5 | (c & 31) * a / 15);
        }
    short t[2];
    if (strip.on && !strip.ext && !strip.bare) strip_draw(gr, 3, 0);                  /* the ribbon without the old ticks */
    for (int pass = 0; strip.on && !strip.ext && pass < 2; pass++)     /* black sides first, then the ticks, the first placed on top */
        for (const lab_t *l = lab + nlab; l-- > lab;)
            for (int n = IS_BAR(l->kind) ? 0 : ticks_of(l, t), i = 0; i < n; i++)
                for (int row = y - 3; row < y; row++) {
                    u16 *to = gr + row * SCREEN_W + t[i];
                    if (pass) to[0] = to[1] = (u16)lt_i(KIND[l->kind]); else to[-1] = to[2] = (u16)lt_bg(0, row);
                }
    strip.bare = nlab == 0;
    sp.on = nlab != 0; sp.px = 0;
    for (int row = 0; row < SP_LINES; row++) {
        for (int x = LINE_X0; x <= LINE_X1; x++) ribbon[x] = (u16)lt_bg(0, y + row);
        if (row < 2) {
            for (const lab_t *l = lab + nlab; l-- > lab;) {
                if (IS_BAR(l->kind)) {                                      /* a class's segment: a bar, 1 px apart from the next */
                    if (row) for (int x = l->x0 + 1; x < l->x1 - 1; x++) ribbon[x] = shade[l->kind][8];
                } else
                    for (int n = ticks_of(l, t), i = 0; i < n; i++) ribbon[t[i]] = ribbon[t[i] + 1] = (u16)lt_i(KIND[l->kind]);
            }
        }
        for (const lab_t *l = lab; row > 1 && l < lab + nlab; l++) {
            int gy = row - 2;
            int pen = l->tx;
            for (const char *s = l->s; *s; s++) {
                const spfont_t *g = sp_glyph(*s);
                if (!g) { pen += SP_SPACE; continue; }
                const u8 *q = SF_PX + g->at;
                for (int gx = 0; gx < g->w; gx++) {
                    int i = gy * g->w + gx, a = q[i >> 1] >> (i & 1 ? 4 : 0) & 15, x = pen + g->xoff + gx;
                    if (!a || x < LINE_X0 || x > LINE_X1) continue;
                    ribbon[x] = shade[l->kind][a];
                    if (a == 15 && !sp.px) { sp.px = (short)x; sp.py = (short)(y + row); sp.was = shade[l->kind][15]; }
                }
                pen += g->adv;
            }
        }
        u16 *to = gr + (y + row) * SCREEN_W;
        stock_copy(to + LINE_X0, ribbon + LINE_X0, (LINE_X1 - LINE_X0 + 1) * 2);
    }
    if (!sp.px) sp.on = 0;
    sp.y = (short)y;
}

/* ---- LICENSE: 47 CFR 97.301(b)-(f), the US classes' segments; kHz, the first class that may send there (and up) */
static const struct { u16 lo, hi; u8 kind; } PRIV[] = {
    {1800, 2000, SP_GENERAL},
    {3500, 3525, SP_EXTRA}, {3525, 3600, SP_TECH}, {3600, 3700, SP_EXTRA}, {3700, 3800, SP_ADV}, {3800, 4000, SP_GENERAL},
    {5330, 5407, SP_GENERAL},
    {7000, 7025, SP_EXTRA}, {7025, 7125, SP_TECH}, {7125, 7175, SP_ADV}, {7175, 7300, SP_GENERAL},
    {10100, 10150, SP_GENERAL},
    {14000, 14025, SP_EXTRA}, {14025, 14150, SP_GENERAL}, {14150, 14175, SP_EXTRA}, {14175, 14225, SP_ADV}, {14225, 14350, SP_GENERAL},
    {18068, 18168, SP_GENERAL},
    {21000, 21025, SP_EXTRA}, {21025, 21200, SP_TECH}, {21200, 21225, SP_EXTRA}, {21225, 21275, SP_ADV}, {21275, 21450, SP_GENERAL},
    {24890, 24990, SP_GENERAL},
    {28000, 28500, SP_TECH}, {28500, 29700, SP_GENERAL},
    {50000, 54000, SP_TECH}};
static const char *const CLASS[] = {"EXTRA", "ADVANCED", "GENERAL", "TECH"};
static void licence(int start, int span)
{
    for (int i = 0; i < N(PRIV); i++)
        place(PRIV[i].lo * 1000, PRIV[i].hi * 1000, CLASS[PRIV[i].kind - SP_EXTRA], PRIV[i].kind, start, span);
    place(144000000, 148000000, CLASS[3], SP_TECH, start, span);
    place(420000000, 450000000, CLASS[3], SP_TECH, start, span);
}

/* ---- FREQ and PEAKS: frequencies, written as the dial: MHz.kHz, and .h (100 Hz) where a step is finer */
static char fq[16][10] WORKROOM;                 /* written by freq_text before place() keeps it */
static const char *freq_text(char *o, u32 f, int fine)
{
    char d[12]; int n = 0;
    u32 v = fine ? f / 100 : f / 1000;
    do { d[n++] = (char)('0' + v % 10); v /= 10; } while (v || n < (fine ? 5 : 4));
    int head = n - (fine ? 4 : 3), k = 0;                 /* MHz digits */
    for (int i = n; i-- > 0;) {
        o[k++] = d[i];
        if (i == n - head || (fine && i == 1)) o[k++] = '.';
    }
    o[k] = 0;
    return o;
}
static void freqs(int start, int span)
{
    static const u32 STEP[] = {100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000, 100000, 200000};
    int i = 0;
    while (i < N(STEP) - 1 && (u32)span / STEP[i] > 7) i++;              /* 7 or fewer */
    u32 step = STEP[i];
    int fine = step < 1000, k = 0;
    for (u32 f = start > 0 ? ((u32)start + step - 1) / step * step : step; f < (u32)(start + span) && k < N(fq); f += step, k++)
        place((int)f - 1, (int)f + 1, freq_text(fq[k], f, fine), SP_OTHER, start, span);
}
static short pk_x[3]; static u8 pk_n;
static u32 pk_at;
static void peaks_place(int start, int span)
{
    for (int i = 0; i < pk_n; i++) {
        int f = start + (int)((u32)(pk_x[i] - LINE_X0) * (u32)span / 790u);
        place(f - 1, f + 1, freq_text(fq[i], (u32)f, span <= 100000), SP_PEAK, start, span);
    }
}

/* every UI tick from chaotic_bands, once the scale line is known to be there.
 * line = its y; span 0: not ours (other layouts, no span, YAESU). */
static void chaotic_spots(u16 *gr, int line, int start, int span, int mode)
{
    int y = line + 3;
    int gone = sp.on && gr[sp.py * SCREEN_W + sp.px] != sp.was;
    chaotic_peak_on = span && mode == U_PEAKS;
    if (!span) {
        if (sp.on && !gone) { nlab = 0; spots_draw(gr, sp.y); }
        sp.on = 0; sp.key = 0;
        return;
    }
    if (mode != U_SPOTS) {
        u32 key = 2166136261u;
        key = (key ^ (u32)start) * 16777619u; key = (key ^ (u32)span) * 16777619u; key = (key ^ (u32)y) * 16777619u;
        key = (key ^ (u32)mode) * 16777619u;
        if (mode == U_PEAKS) {                  /* a new set at most twice a second; a peak that moved by a pixel or two keeps its place */
            if (TICK - pk_at >= 50 && chaotic_peak_seq) {
                short nx[3]; u8 nn = chaotic_peak_n;
                for (int i = 0; i < nn; i++) {
                    nx[i] = chaotic_peak_x[i];
                    for (int j = 0; j < pk_n; j++) if (pk_x[j] - nx[i] <= 2 && nx[i] - pk_x[j] <= 2) nx[i] = pk_x[j];
                }
                for (int i = 0; i < nn; i++) pk_x[i] = nx[i];
                pk_n = nn; pk_at = TICK;
            }
            for (int i = 0; i < pk_n; i++) key = (key ^ (u32)pk_x[i]) * 16777619u;
            key = (key ^ pk_n) * 16777619u;
        }
        if (key == sp.key && !gone && sp.y == y) return;
        nlab = 0;
        if (mode == U_LICENSE) licence(start, span);
        else if (mode == U_FREQ) freqs(start, span);
        else peaks_place(start, span);
        spots_draw(gr, y);
        sp.key = key;
        return;
    }
    u32 other = bcd5(0xF3), sub = FRAME(0xEF) & 0x80; int end = start + span;
    int slot = -1;                              /* a beacon frequency in view: the station changes every 10 s */
    for (int i = 0; i < N(SP_BEACON_KHZ); i++) {
        int f = SP_BEACON_KHZ[i] * 1000;
        if (f + 150 >= start && f - 150 <= end) { slot = cycle_s() / 10; break; }
    }
    u32 key = 2166136261u;
    key = (key ^ (u32)start) * 16777619u; key = (key ^ (u32)span) * 16777619u; key = (key ^ (u32)y) * 16777619u;
    key = (key ^ other) * 16777619u; key = (key ^ sub) * 16777619u; key = (key ^ (u32)(slot + 1)) * 16777619u;
    key = (key ^ (u32)mode) * 16777619u;
    if (key == sp.key && !gone && sp.y == y) return;

    nlab = 0;
    if (other) place((int)other - 400, (int)other + 400, SP_NAME(sub ? SP_SUB : SP_MAIN), SP_OTHER, start, span);
    for (int i = 0; slot >= 0 && i < N(SP_BEACON_KHZ); i++)
        place(SP_BEACON_KHZ[i] * 1000 - 150, SP_BEACON_KHZ[i] * 1000 + 150, SP_NAME(SP_CALLS[(slot + 18 - i) % 18]), SP_BEACON, start, span);
    for (int i = 0; i < N(SPOT); i++) place((int)SPOT[i].lo, (int)SPOT[i].hi, SP_NAME(SPOT[i].name), SPOT[i].kind, start, span);
    if (nlab || sp.on || gone) spots_draw(gr, y);
    sp.key = key;
}
static void spots_forget(void) { sp.on = 0; sp.key = 0; chaotic_peak_on = 0; }
