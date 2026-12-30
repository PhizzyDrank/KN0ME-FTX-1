/* The PMG page as five rows, and the picker that fills them from MEM.
 *
 * The page.  Yaesu's upper half stays; from y 186 to the screen's edge it is ours, in place of his labels (0x40724) and bars (0x24EC4), whose calls
 * come here (tools/redesign.py, CALLS).  Five fixed places, P1-P5, a row each: name, frequency, level, when it was last heard; under them mode,
 * shift, tone and the memory channel.  His frame keeps his channels packed; data 0x9B says which places they stand in, 0x9C-0xA1 bring the rest in
 * four parts a place (tools/dev/make_main_pmg.py), and the meters' readings in turn (custom.c).  Without that byte (another MAIN), Yaesu's page.
 * A tap on a row is Yaesu's (its widget, 0x14A0 + his number of the channel); a row held, or an empty one tapped, asks MAIN for the picker.
 *
 * The picker is a page of FUNC (page byte 4): func_list.c hands it over, and with it everything that closes FUNC.
 * Only what changed is drawn: one record, as the buffers are copied after each flip. */
#include "stock.h"
#include "light.h"
#define RGB(r, g, b) ((u16)(((r) >> 3) << 11 | ((g) >> 2) << 5 | (b) >> 3))
#define WHITE   0xFFFF
#define RED     0xF800                    /* on the air, as Yaesu's */
#define BG      0x0821
#define CAP     RGB(150, 150, 160)
#define DIM     RGB(96, 96, 104)
#define LIT     RGB(225, 225, 230)
#define PAN     RGB(24, 28, 32)
#define WELL    RGB(14, 15, 18)
#define SEL     RGB(41, 44, 47)
#define RULE    RGB(44, 48, 53)
#define FIVE static __attribute__((noinline, section(".text5.pmg")))        /* .more5 (payload.ld) */
void chaotic_sf_text(u16 *fb, int right, int y, const char *s, u32 c);      /* bands.c */
extern u8 chaotic_tints; void chaotic_box_again(void);      /* custom.c, func_list.c */
extern u16 chaotic_amber;                 /* T-COLOR (custom.c) */
int chaotic_send_raw(int press, int widget, int r2);     /* hook.S */

static void text(u16 *fb, const char *s, int n, int size, u16 c, int x, int y, int align)
{
    u16 o[24];
    if (n > 24) n = 24;
    for (int i = 0; i < n; i++) o[i] = (u8)s[i];
    if (n) draw_text(fb, o, n, size, size, c, fb[(y + size / 2) * SCREEN_W + x] | (STYLED && fb[(y + size / 2) * SCREEN_W + x] ? LIT_C : 0), x, y, align, 0, 1);      /* edges mixed with the row, freshly painted: draw_text only knows what it is told */
}
static int len(const char *s) { int n = 0; while (s[n]) n++; return n; }
#define WORD(fb, s, size, c, x, y, al) text(fb, s, len(s), size, c, x, y, al)

/* "146.940": three figures after the point, more where there are more */
FIVE int freq_text(char *t, const u8 *b)
{
    u32 hz = (u32)b[0] << 24 | (u32)b[1] << 16 | (u32)b[2] << 8 | b[3], mhz = 0;
    while (hz >= 1000000 && mhz < 9999) { hz -= 1000000; mhz++; }
    int n = 0;
    if (mhz >= 1000) { mhz -= 1000; t[n++] = '1'; if (mhz < 100) t[n++] = '0'; }
    if (mhz >= 100) { int d = 0; while (mhz >= 100) { mhz -= 100; d++; } t[n++] = (char)('0' + d); }
    int d = 0; while (mhz >= 10) { mhz -= 10; d++; }
    if (n || d) t[n++] = (char)('0' + d);
    t[n++] = (char)('0' + mhz); t[n++] = '.';
    int m = n + 3;
    for (u32 u = 100000; u; u = u == 100000 ? 10000 : u == 10000 ? 1000 : u == 1000 ? 100 : u == 100 ? 10 : 0) {
        d = 0; while (hz >= u) { hz -= u; d++; }
        t[n++] = (char)('0' + d);
        if (d && n > m) m = n;
    }
    return m;
}

/* ---- the page */
#define TOP     186
#define ROW_P   58                        /* to the screen's edge, over the soft keys too: on this page MAIN takes no tap on any of them, Yaesu's neither */
#define ROW_H   56
#define ROWY(c) (188 + ROW_P * (c))
#define KEYS_Y  420                       /* theirs, on the layer below */
#define ROW_X   2
#define ROW_W   796
#define NAME_X  66
#define FREQ_R  420
#define HEARD_X 714
#define HEARD_W 80
#define MARK(f) ((f)[1] == 4 && ((f)[1 + 0x9B] & 0xC0) == 0xC0)
/* two lines in the place of 26 segments: RF in every row,
 * AF under it in the chosen one, the only channel with sound: the audio line carries the two receivers', and on this page MAIN's register 9 is 0x3400
 * (0xFFEC05C5), receiver MAIN first.  In words of two pixels */
#define RAIL_X  470                       /* RAIL_X - ROW_X: fours, for the face behind */
#define RAIL_N  118
#define RF_Y    26
#define RF2_Y   17                        /* ... with AF under it */
#define AF_Y    36
#define AF_WAVE ((const volatile u8 *)0x6092508Cu + 402)      /* 199 bytes about 64, thirty times a second (func_list.c, MIC_RAW) */
#define LINE_C  RGB(74, 78, 86)
#define TICK_C  RGB(190, 193, 200)
#define LONG    70                        /* 0.7 s, as the meters' */
#define W_TAP   0x14A0
#define W_HOLD  0x14A5
#define NEVER   0xFFFF
#define NOW     0xFFFE
#define INFO    17                        /* name 12; mode | tone << 5; shift << 6 | channel >> 8; channel; the tone's figures, packed, 2 */
static struct { u8 st, info[INFO], f[4], rf[2], af[2]; u16 amber, heard; } row[5] WORKROOM;      /* as drawn; st 0xFF: not */
static u8 info[5][INFO] WORKROOM, info_f[5][4] WORKROOM, part[5][INFO] WORKROOM, part_f[5][4] WORKROOM;      /* info_f: the frequency it came with */
static u8 heard_f[5][4] WORKROOM; static u32 heard_t[5] WORKROOM;
static u8 heard_ok;                       /* whose two are good */
static u8 parts[5], info_ok, on, peak[5], fall[5], hold;      /* parts: seen, a bit each; hold: place + 1 */
static u32 hold_t;
static u8 low;                            /* the rows cover the soft keys */
u8 chaotic_pmg_took;                      /* this finger is ours: Yaesu's touch code reports the home screen's widgets under it (0x1016 ...), and MAIN,
                                           * with one of them down, takes no other.  None goes out until the next touch (chaotic_fl_send) */

static int same4(const u8 *a, const u8 *b) { return a[0] == b[0] && a[1] == b[1] && a[2] == b[2] && a[3] == b[3]; }
static void copy4(u8 *a, const u8 *b) { for (int i = 0; i < 4; i++) a[i] = b[i]; }
static const u8 *entry(const u8 *f, int c) { int k = 0; for (int i = 0; i < c; i++) k += f[1 + 0x9B] >> i & 1; return f + 1 + 0x7D + 6 * k; }

/* a frame of this page: a part of what a row says.  The four count together only, in whatever order they are seen (a tick can miss one; MAIN sends
 * all of them twice).  From custom.c, take(), for every frame */
void chaotic_pmg_take(const u8 *f)
{
    int p = f[1 + 0x9C], c = p >> 2, k = p & 3;
    if (c > 4 || !(f[1 + 0x9B] >> c & 1)) return;
    const u8 *hz = entry(f, c) + 2;
    if (!same4(part_f[c], hz)) { copy4(part_f[c], hz); parts[c] = 0; }
    for (int i = 0; i < 5 && 5 * k + i < INFO; i++) part[c][5 * k + i] = f[1 + 0x9D + i];
    parts[c] |= (u8)(1 << k);
    if (parts[c] != 15) return;
    parts[c] = 0;
    for (int i = 0; i < INFO; i++) info[c][i] = part[c][i];
    copy4(info_f[c], hz);
    info_ok |= (u8)(1 << c);
}

/* letters of a name (max of them) that fit w pixels of 22 px text, in the radio's font (wider than the emulator's) */
FIVE int fit(const u8 *s, int max, int room)
{
    int w = 0, n = 0;
    for (int i = 0; i < max; i++) {
        u8 c = s[i];
        w += c == 'M' || c == 'W' || c == '@' ? 20 : c == 'I' || c == ' ' || c == '-' || c == '.' || c == '/' || c == 'i' || c == 'l' ? 8 : c >= 'a' ? 15 : 17;
        if (w > room) break;
        if (c != ' ') n = i + 1;
    }
    return n;
}

/* a row's face: a gradient, dithered 4 x 4, a lit edge on top.  Words, two pixels each: the framebuffer is strongly ordered */
static const u8 BAYER[4][4] = {{0, 8, 2, 10}, {12, 4, 14, 6}, {3, 11, 1, 9}, {15, 7, 13, 5}};
static u32 face_w(int y, int sel, int k)                          /* two pixels of it, y from the row's top; k: the first or the second word of four */
{
    if (STYLED) { u32 v = lt_key(y, ROW_H); if (sel) v = LT->mixc(v, lt_litkey(y, ROW_H), 7); return v * 0x10001u; }
    int a = sel ? 62 : 38, z = sel ? 44 : 16;                     /* grey, a shade of blue in the chosen one's */
    u32 v = (u32)((a << 8) - ((a - z) * y * 1170 >> 8)), w = 0;   /* 65536 / 56 */
    for (int i = 0; i < 2; i++) {
        u32 t = BAYER[y & 3][2 * k + i], r = (v + (t << 7)) >> 11, g = (v + (sel ? 0x200 : 0) + (t << 6)) >> 10, b = (v + (sel ? 0x600 : 0x100) + (t << 7)) >> 11;
        if (!y) { r += 5; g += 10; b += 5; }
        w |= (r << 11 | g << 5 | b) << (i ? 16 : 0);
    }
    return w;
}
FIVE void face(u16 *fb, int top, int x, int wide, int sel)      /* x - ROW_X and wide: fours */
{
    for (int y = 0; y < ROW_H; y++) {
        u32 a = face_w(y, sel, 0), b = face_w(y, sel, 1), *p = (u32 *)(fb + (top + y) * SCREEN_W + x);
        for (int i = 0; i < wide / 4; i++) { *p++ = a; *p++ = b; }
    }
}

/* a line: lit so far, a tick at the highest; only from the first change to the last, each word once and in its last colour */
FIVE void rail(u16 *fb, int c, int y, u8 *was, int lit, int top, u16 ink, int sel, int all)
{
    int a = RAIL_N, z = 0;
    if (all) { a = 0; z = RAIL_N; }
    if (lit != was[0]) { a = lit < was[0] ? lit : was[0]; z = lit > was[0] ? lit : was[0]; }
    if (top != was[1]) for (int i = 0; i < 2; i++) { int t = i ? top : was[1]; if (t && t - 1 < a) a = t - 1; if (t > z) z = t; }
    if (all) { a = 0; z = RAIL_N; }
    was[0] = (u8)lit; was[1] = (u8)top;
    if (a >= z) return;
    ink = (u16)lt_i(ink);
    for (int r = -4; r < 8; r++) {
        u32 f[2] = {face_w(y + r, sel, 0), face_w(y + r, sel, 1)};
        if (r == 1 || r == 2) f[0] = f[1] = (STYLED ? LT->mixc(f[0] & 0xFFFF, lt_i(0xFFFF), 9) : LINE_C) * 0x10001u;
        u32 on = r >= -1 && r <= 4 ? 1 : 0, *p = (u32 *)(fb + (ROWY(c) + y + r) * SCREEN_W + RAIL_X) + a;
        for (int i = a; i < z; i++) *p++ = i == top - 1 ? lt_i(TICK_C) * 0x10001u : on && i < lit ? ink * 0x10001u : f[i & 1];
    }
}

/* the chosen channel's sound: its wave's height in 28 dB; up at once, down 4 in 30 ms; the highest stays 1.5 s */
static u8 af_now, af_top; static u32 af_at, af_top_at;
FIVE void listen(int open)
{
    if ((int)(TICK - af_at) < 3) return;
    af_at = TICK;
    int hi = 0, lo = 255, n = open ? RAIL_N : 0;
    if (open) for (int i = 0; i < 199; i++) { int v = AF_WAVE[i]; if (v > hi) hi = v; if (v < lo) lo = v; }
    for (int t = 120 << 8; n && (hi - lo) << 8 < t; t -= t * 7 >> 8) n--;
    af_now = (u8)(n >= af_now - 4 ? n : af_now - 4);
    if (af_now >= af_top) { af_top = af_now; af_top_at = TICK; }
    else if (TICK - af_top_at > 150) af_top = (u8)(af_top > af_now + 2 ? af_top - 2 : af_now);
}

#define ROOMY static __attribute__((noinline, section(".text2.pmg")))      /* .more3 is full: these in .more2 (payload.ld) */
ROOMY int put(char *t, int n, const char *s) { while (*s) t[n++] = *s++; return n; }
ROOMY int num(char *t, int n, int v, int digits)               /* digits 0: as many as it has, 99 at most */
{
    if (digits > 2) { t[n++] = (char)('0' + v / 100); v %= 100; }
    if (digits || v > 9) t[n++] = (char)('0' + v / 10);
    t[n++] = (char)('0' + v % 10);
    return n;
}
/* the small line: "FM   +   TSQ 107.2" */
ROOMY int small(char *t, const u8 *d)
{
    static const char MODES[] __attribute__((section(".rodata2"))) = "LSB\0USB\0CW-L\0CW-U\0AM\0AM-N\0FM\0FM-N\0DATA-L\0DATA-U\0D-FM\0D-FM-N\0RTTY-L\0RTTY-U\0PSK\0\0AMS\0C4FM\0C4FM VW";
    int m = d[12] & 31, tone = d[12] >> 5, shift = d[13] >> 6, v = d[15] << 8 | d[16];
    if (m == 29 || m == 30) m = 6;                              /* AMS, on FM now */
    const char *s = MODES;
    for (int i = m > 18 ? 15 : m; i; i--) { while (*s) s++; s++; }
    int n = put(t, 0, s);
    if (shift != 1) n = put(t, n, shift ? "   +" : "   -");
    if (tone && ((1 << m) & 0xCC0)) {                          /* FM, FM-N, D-FM, D-FM-N: where Yaesu shows the word */
        n = put(t, n, tone == 1 ? "   ENC" : tone == 2 ? "   TSQ" : tone == 3 ? "   DCS" : "   PR");
        if (tone <= 3 && v) {
            t[n++] = ' ';
            if (v >> 12) t[n++] = (char)('0' + (v >> 12));
            t[n++] = (char)('0' + (v >> 8 & 15)); t[n++] = (char)('0' + (v >> 4 & 15));
            if (tone < 3) t[n++] = '.';
            t[n++] = (char)('0' + (v & 15));
        }
    }
    return n;
}
/* its last field: heard now, or how long ago */
ROOMY void heard(u16 *fb, int c, int h, u16 ink, int st, int bare)
{
    if (!bare && row[c].heard == h) return;
    int y = ROWY(c), n;
    row[c].heard = (u16)h;
    if (!bare) face(fb, y, HEARD_X, HEARD_W, st >= 2);
    char t[8];
    if (h == NEVER) n = put(t, 0, "--");
    else if (h == NOW) n = put(t, 0, "now");
    else if (!h) n = put(t, 0, "<1 min");
    else n = h < 60 ? put(t, num(t, 0, h, 0), " min") : put(t, num(t, 0, h / 60 > 99 ? 99 : h / 60, 0), " h");
    text(fb, t, n, 20, h == NOW ? ink : CAP, 786, y + 18, 4);
}

static void page(const u8 *f, int all, int tick)
{
    u16 *fb = fb_from_handle(METER_FB_HANDLE);
    if (all) { fill_rect(fb, BG, TOP, 0, SCREEN_W, 480 - TOP); low = 1; for (int c = 0; c < 5; c++) row[c].st = 0xFF; }
    int mask = f[1 + 0x9B], receiving = f[1 + 0x7B] & 0x40;
    for (int c = 0; c < 5; c++) {
        int y = ROWY(c), b = 1 << c, filled = mask & b;
        const u8 *e = entry(f, c);
        int st = !filled ? 0 : !(e[0] & 8) ? 1 : (e[0] & 3) == 2 ? 3 : 2;       /* empty, there, chosen, chosen and on the air */
        u16 ink = st == 3 ? RED : st == 2 ? chaotic_amber : LIT;
        int same = row[c].st == st && row[c].amber == ink && (!st || same4(row[c].f, e + 2));
        int known = st && info_ok & b && same4(info_f[c], e + 2);
        for (int i = 0; i < INFO && same && known; i++) same = row[c].info[i] == info[c][i];
        char t[24]; t[0] = 'P'; t[1] = (char)('1' + c);
        if (!same) {
            if (st >= 2) { fill_rect(fb, 0, 34, 60, 34, 25); text(fb, t, 2, 25, WHITE, 60, 34, 1); }      /* beside the PMG tag, Yaesu's place */
            face(fb, y, ROW_X, ROW_W, st >= 2);
            if (st >= 2) fill_rect(fb, ink, y, ROW_X, 4, ROW_H);
            text(fb, t, 2, 20, st ? CAP : DIM, 20, y + 18, 1);
            row[c].st = (u8)st; row[c].amber = ink;
            if (!st) {
                info_ok &= (u8)~b; heard_ok &= (u8)~b; peak[c] = fall[c] = 0;
                fill_rect(fb, CAP, y + 27, NAME_X, 24, 2); fill_rect(fb, CAP, y + 16, NAME_X + 11, 2, 24);
                continue;
            }
            copy4(row[c].f, e + 2);
            for (int i = 0; i < INFO; i++) row[c].info[i] = known ? info[c][i] : i < 12 ? ' ' : 0;
            const u8 *d = row[c].info;
            int n = fit(d, 12, 186), sel = st >= 2, had = n;      /* to the frequency, at 25 px */
            if (n) text(fb, (const char *)d, n, 25, sel ? ink : WHITE, NAME_X, y + 5, 1);
            n = freq_text(t, e + 2);
            if (had || !known) text(fb, t, n, 25, sel ? WHITE : CAP, FREQ_R, y + 5, 4);
            else text(fb, t, n, 25, sel ? ink : WHITE, NAME_X, y + 5, 1);      /* no name: the frequency is it */
            chaotic_sf_text(fb, 460, y + (sel ? RF2_Y : RF_Y) - 3, "RF", CAP);      /* centred on its line, the two Fs in one column */
            if (sel) chaotic_sf_text(fb, 460, y + AF_Y - 3, "AF", CAP);
            if (known) {
                n = small(t, d); text(fb, t, n, 18, CAP, NAME_X, y + 33, 1);
                int ch = (d[13] & 3) << 8 | d[14];
                if (ch) { t[0] = 'C'; t[1] = 'H'; t[2] = ' '; text(fb, t, num(t, 3, ch, 3), 18, CAP, FREQ_R, y + 33, 4); }
            }
        }
        if (!st) continue;
        /* the level, and behind it the highest since the signal came, falling once it is gone: as Yaesu's bars */
        int v = e[1] & 0x7F, open = receiving && e[1] & 0x80;
        if (!receiving) { peak[c] = fall[c] = 0; v = 0; }
        else if (open) { if (v > peak[c]) peak[c] = (u8)v; fall[c] = 0; }
        else { if (!fall[c]) fall[c] = peak[c]; peak[c] = 0; }
        int g = peak[c] ? peak[c] : fall[c];
        if (fall[c] && tick) fall[c]--;
        rail(fb, c, st >= 2 ? RF2_Y : RF_Y, row[c].rf, (v * RAIL_N + 126) / 127, (g * RAIL_N + 126) / 127, ink, st >= 2, !same);
        if (st >= 2) { if (tick) listen(open); rail(fb, c, AF_Y, row[c].af, af_now, af_top, LIT, 1, !same); }
        /* last heard: since power-up, also over a visit to another page; another frequency in the place starts anew */
        if (open) { heard_ok |= (u8)b; heard_t[c] = TICK; copy4(heard_f[c], e + 2); }
        else if (heard_ok & b && !same4(heard_f[c], e + 2)) heard_ok &= (u8)~b;
        u32 ago = heard_ok & b ? (TICK - heard_t[c]) / 6000 : 0;
        heard(fb, c, open ? NOW : !(heard_ok & b) ? NEVER : (int)(ago > 5999 ? 5999 : ago), ink, st, !same);
    }
}

/* from 0x3F614: Yaesu's clear under the big frequency.  The PMG page's place in his table is x 300 y 106, 598 x 102: past the right edge,
 * so on into the next row's first 98 pixels, and down to y 207.  Nothing stood there but black; the rows do now */
void chaotic_pmg_freq_clear(u16 *fb, int y, int x, int w, int h)
{
    if (x == 300 && w == 598) { w = SCREEN_W - 300; if (y + h > TOP) h = TOP - y; }
    ((void (*)(u16 *, int, int, int, int))IMG(0x62504))(fb, y, x, w, h);
}

/* a frame of the home screen, before it is painted (chaotic_home_paint): the page has gone, and Yaesu clears to the soft keys only */
void chaotic_pmg_home(const u8 *nf)
{
    if (!low || nf[0] != 0x20 || MARK(nf)) return;
    low = 0;
    ((void (*)(u16 *, int, int, int, int))IMG(0x62504))(fb_from_handle(METER_FB_HANDLE), KEYS_Y, 0, SCREEN_W, 480 - KEYS_Y);
}

/* from 0x41314, in place of Yaesu's labels: (frame, the one before, whole) */
typedef void (*three_t)(const u8 *, const u8 *, int);
void chaotic_pmg_labels(const u8 *nf, const u8 *of, int full)
{
    if (!MARK(nf)) { on = 0; ((three_t)IMG(0x40724))(nf, of, full); return; }
    page(nf, full || !on, 0); on = 1;
}
/* from 0x438F8 and 0x43AA8, every UI tick, in place of his bars */
void chaotic_pmg_bars(void)
{
    const u8 *f = (const u8 *)MIRROR;
    if (!MARK(f)) { if (f[1] == 4) ((void (*)(void))IMG(0x24EC4))(); else on = 0; hold = 0; return; }
    if (hold) {
        if (!PEN_DOWN || f[0] != 0x20) hold = 0;
        else if (TICK - hold_t >= LONG) { int w = W_HOLD + hold - 1; hold = 0; chaotic_send_raw(1, w, 0); chaotic_send_raw(0, w, 0); }
    }
    static u8 tints;                                /* another style or T-COLOR under the knob's banner: the rows at once, and the banner on them again */
    int other = tints != chaotic_tints; tints = chaotic_tints;
    if (f[0] == 0x31 && other) { page(f, 1, 0); chaotic_box_again(); }
    if (f[0] != 0x20) { on = 0; return; }           /* something stands over it: whole when it has gone */
    if (on) page(f, other, 1);
}

/* ---- the picker */
#define W_ROW   0x14B8
#define W_GROUP 0x14BD
#define W_EMPTY 0x14C1
#define W_BACK  0x14C2
#define W_UP    0x14C3
#define W_DOWN  0x14C4
#define PX      280
#define PR      750
#define HEAD    44                        /* the slot's name, above the groups */
#define ROW_T(i) (30 + 78 * (i))
#define GRP_T(i) (30 + HEAD + 56 * (i))
#define STRIP   421
static u8 pk[94] WORKROOM; static u16 pk_amber;
static const char *const GROUP[4] = {"ALL", "AIR", "144 MHz", "430 MHz"};

static void chev(u16 *fb, int x, int y, int down, u32 c)
{
    if (STYLED) c = lt_i(c) | LIT_C;
    for (int i = 0; i < 14; i++) {
        int h = i >> 1, yy = down ? y + h : y + 6 - h;
        fill_rect(fb, c, yy, x - 14 + i, 1, 4); fill_rect(fb, c, yy, x + 13 - i, 1, 4);
    }
}

void chaotic_pk_paint(const u8 *nf, int all)
{
    u16 *fb = fb_from_handle(METER_FB_HANDLE);
    const u8 *d = nf + 1 + 0x13A;
    int cur = d[1] - 1, group = d[2] >> 4;
    char p[8] = {'E', 'M', 'P', 'T', 'Y', ' ', 'P', (char)('1' + (d[2] & 15))};
    all |= pk_amber != chaotic_amber || pk[2] % 16 != d[2] % 16;
    pk_amber = chaotic_amber;
    if (all) {
        fill_rect(fb, PAN, 30, 0, PX, 390); fill_rect(fb, WELL, 30, PX, SCREEN_W - PX, 390);
        fill_rect(fb, BG, 420, 0, SCREEN_W, 1); fill_rect(fb, PAN, STRIP, 0, SCREEN_W, 480 - STRIP);
        fill_rect(fb, RULE, 433, 345, 1, 35); fill_rect(fb, RULE, 433, 690, 1, 35);
        WORD(fb, "PMG", 22, CAP, 24, 42, 1); text(fb, p + 6, 2, 22, WHITE, 84, 42, 1);
        WORD(fb, "BACK", 25, WHITE, 172, 440, 0); text(fb, p, 8, 25, WHITE, 518, 440, 0);
    }
    if (all || d[2] != pk[2])
        for (int i = 0; i < 4; i++) {
            int y = GRP_T(i), s = i == group;
            fill_rect(fb, s ? SEL : PAN, y, 0, PX, 55);
            fill_rect(fb, RULE, y + 55, 16, PX - 32, 1);
            if (s) fill_rect(fb, chaotic_amber, y, 0, 5, 55);
            WORD(fb, GROUP[i], 25, s ? chaotic_amber : WHITE, 24, y + 17, 1);
        }
    if (all || d[3] != pk[3]) {
        fill_rect(fb, WELL, 34, PR, 50, 40); chev(fb, 775, 50, 0, d[3] & 1 ? WHITE : DIM);
        fill_rect(fb, PAN, 434, 700, 100, 34); chev(fb, 750, 447, 1, d[3] & 2 ? WHITE : DIM);
    }
    for (int i = 0; i < 5; i++) {
        const u8 *r = d + 4 + 18 * i; const u8 *o = pk + 4 + 18 * i;
        int y = ROW_T(i), s = i == cur, same = !all && s == (i == pk[1] - 1);
        for (int k = 0; k < 18 && same; k++) same = r[k] == o[k];
        if (same) continue;
        int ch = r[0] << 8 | r[1];
        if (!ch) s = 0;
        fill_rect(fb, s ? SEL : WELL, y, PX, PR - PX, 77);
        fill_rect(fb, WELL, y + 77, PX, PR - PX, 1);
        if (s) fill_rect(fb, chaotic_amber, y, PX, 5, 77);
        if (!ch) {
            if (!i) WORD(fb, "NO CHANNELS", 25, CAP, (PX + PR) / 2, y + 27, 0);
            continue;
        }
        if (!s && i < 4) fill_rect(fb, RULE, y + 77, 302, 426, 1);
        char t[12]; int n = 0, v = ch;
        for (int u = 100; u; u = u == 100 ? 10 : u == 10 ? 1 : 0) { int k = 0; while (v >= u) { v -= u; k++; } t[n++] = (char)('0' + k); }
        text(fb, t, 3, 20, CAP, 302, y + 30, 1);
        n = fit(r + 6, 12, 210);                        /* to the frequency, at 25 px */
        text(fb, (const char *)r + 6, n, 25, s ? chaotic_amber : WHITE, 362, y + 27, 1);
        n = freq_text(t, r + 2);
        text(fb, t, n, 25, WHITE, 728, y + 27, 4);
    }
    for (int i = 0; i < 94; i++) pk[i] = d[i];
}

static void send(int w) { chaotic_send_raw(1, w, 0); chaotic_send_raw(0, w, 0); }

/* a tap while the picker is up (func_list.c) */
void chaotic_pk_touch(int x, int y)
{
    chaotic_pmg_took = 1;
    if (y >= STRIP) { send(x < 345 ? W_BACK : x < 690 ? W_EMPTY : W_DOWN); return; }
    if (x < PX) { int i = (y - GRP_T(0)); if (i >= 0 && i < 224) send(W_GROUP + (i >= 168 ? 3 : i >= 112 ? 2 : i >= 56 ? 1 : 0)); return; }
    if (x >= PR) { if (y < 110) send(W_UP); return; }
    for (int i = 0; i < 5; i++) if (y >= ROW_T(i) && y < ROW_T(i + 1)) send(W_ROW + i);
}

/* ... and on the page: 1 = ours.  Chosen at once, as Yaesu's; held on, the picker (chaotic_pmg_bars) */
int chaotic_pmg_touch(int x, int y)
{
    const u8 *f = (const u8 *)MIRROR;
    hold = 0;
    if (f[0] != 0x20 || !MARK(f) || y < TOP) return 0;
    chaotic_pmg_took = 1;
    (void)x; int c = 0; while (c < 4 && y >= ROWY(c + 1) - 1) c++;
    if (!(f[1 + 0x9B] >> c & 1)) { send(W_HOLD + c); return 1; }
    int k = 0; for (int i = 0; i < c; i++) k += f[1 + 0x9B] >> i & 1;
    send(W_TAP + k);
    hold = (u8)(c + 1); hold_t = TICK;
    return 1;
}
