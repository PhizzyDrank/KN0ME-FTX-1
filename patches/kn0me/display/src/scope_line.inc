/* KN0ME-FTX-1: a picture in the scope's caption row, in place of Yaesu's CENTER / FINE 3 / SPAN.  One setting on the CUSTOM page, for every band and mode, on receive and on the air.
 * With a picture chosen Yaesu's words never come back: one that has nothing to show says so in grey.
 *
 * Each picture is put together on a canvas of its own (cv, screen x), only when what it shows has changed, and copied to the row.
 * chaotic_bands_hook asks chaotic_scope_line every UI tick while the row is up; 1 = ours is there, Yaesu's three captions are skipped.
 * Included into bands.c (band tables, letters, colours). */
#define SL_H 19
#define SL_X0 512                       /* where CENTER begins */
#define SL_XW 360                       /* the wide one: past the widest row (CW: three icons and CLAR); only where the decoder's line and the dual square are not */
#define SL_X1 796
#define SL_R 788                        /* right edge of the words, as SPAN's */
enum { SL_YAESU, SL_MAP, SL_NAMES, SL_OUT, SL_LIGHT, SL_CALL, SL_AGC, SL_NONE };      /* saved; NONE last; all of the frame's three bits used */
#define SL_GREY 0x9CD3
#define SL_GRN RGB(0, 230, 60)
#define SL_FIRE RGB(255, 140, 0)         /* a signal in space: its own colour, as the planets have theirs */
void chaotic_rd_face(u16 *fb, int y, int x, int w, int h);
static u16 cv[SL_H][SCREEN_W] WORKROOM;
static struct { u32 key, seen; short x0, row; u8 on, pick; struct { int o; u16 v; } p[24]; } sl;
static int cx0;                         /* the canvas's left edge now */

static u32 sl_c(u32 c)                  /* light: greys as ink, a colour as it is */
{
    if (!STYLED || c & LIT_C) return c & 0xFFFF;
    int r = (int)(c >> 11), g = (int)(c >> 6 & 31), b = (int)(c & 31), hi = r > g ? r : g, lo = r < g ? r : g;
    if (b > hi) hi = b;
    if (b < lo) lo = b;
    return hi - lo > 8 ? c : lt_i(c);
}
static void sl_box(int a, int b, int t, int e, u32 c)       /* x a..b-1, rows t..e-1 */
{
    c = sl_c(c);
    if (a < cx0) a = cx0;
    if (b > SL_X1) b = SL_X1;
    for (; t < e; t++) for (int x = a; x < b; x++) cv[t][x] = (u16)c;
}
static u32 sl_dim(u32 c, int k) { if (STYLED) return LT->mixc(LT->page(LT->dy + 9), sl_c(c), k * 31 / 256) | LIT_C; return (u16)((c >> 11) * k / 256 << 11 | (c >> 5 & 63) * k / 256 << 5 | (c & 31) * k / 256); }
static int sl_say(int x, const char *s, u32 c) { return dv_text(cv[0], x, 0, s, c); }
static int sl_right(int x, const char *s, u32 c) { x -= dv_w(s); sl_say(x, s, c); return x; }
static char *sl_num(char *p, u32 v)
{
    char d[11]; int n = 0;
    do d[n++] = (char)('0' + v % 10); while (v /= 10);
    while (n) *p++ = d[--n];
    *p = 0;
    return p;
}
/* a picture's own colour, deep enough for a pale ground */
static u32 sl_own(u32 c) { return LIGHT ? (c >> 11) * 3 / 4 << 11 | (c >> 5 & 63) * 3 / 4 << 5 | (c & 31) * 3 / 4 : c; }
static void sl_disc(int x, int y, int r2, u32 c)            /* radius in half pixels; the edge by sixteenths */
{
    c = sl_own(c);
    for (int j = -6; j <= 6; j++) for (int i = -6; i <= 6; i++) {
        int n = 0;
        for (int q = 0; q < 16; q++) { int u = 8 * i + 2 * (q & 3) - 3, v = 8 * j + 2 * (q >> 2) - 3; n += u * u + v * v <= 16 * r2 * r2; }
        if (n && y + j >= 0 && y + j < SL_H) cv[y + j][x + i] = sl_dim(c, 16 * n);
    }
}
static void sl_trail(int a, int b)                          /* a signal: from a (faint) to its head b */
{
    if (b - a > 34) a = b - 34;
    if (b - a < 9) a = b - 9;
    for (int x = a; x < b; x++) sl_box(x, x + 1, 8, 11, sl_dim(SL_FIRE, 256 * (x - a) / (b - a)));
    sl_box(b, b + 2, 7, 12, RGB(255, 240, 200));
}
static void sl_earth(int x) { sl_disc(x, 9, 10, RGB(60, 140, 255)); sl_box(x - 3, x + 1, 7, 9, RGB(60, 200, 110)); sl_box(x, x + 3, 10, 12, RGB(60, 200, 110)); }

/* ---- what they show: frequencies, overs ------------------------------------------------------ */
static int focus_block(void) { return FRAME(0) == 2 && !(FRAME(0x21) >> 7); }      /* dual: block 0 is SUB */
static u32 rx_hz(void) { return bcd5(0xA7 + 0x4C * focus_block()); }
static int red_block(void) { return (FRAME(0xA6) & 7) != 2 && (FRAME(0xF2) & 7) == 2; }      /* the one that transmits */

/* Each time the radio was keyed while a picture was chosen, the last OV_N of them: when it began and ended (10 ms ticks) */
#define OV_N 24
static struct { u32 a, b; } ov[OV_N] WORKROOM;
static u8 ov_n, keyed;
static u32 key_at;

/* AGC: how far the AGC of the receiver in focus has the gain down, from the IF DSP by way of MAIN: data 0x2F = SUB << 7 | steps of 1.5 dB + 1, 0 not
 * known (an older DSP file).  A column is 50 ms, the deepest of it; on the air it holds still, another receiver starts anew */
#define AG_W 206                                            /* columns: 10 s */
#define ag ((u8 *)0x603B1000u)                              /* a ring of 256, in RAM nobody uses, never cleared; ag_t columns so far, ag_n of them good */
static u8 ag_n, ag_rx, ag_max;
static u32 ag_t, ag_at;
static void __attribute__((section(".text4"), noinline)) ag_tick(int tx)
{
    u32 now = TICK, v = FRAME(0x2F), n = (now - ag_at) / 5;
    if (tx || !METER_BLOCK() || FRAME(0x25) == 0xFF) { ag_at = now; return; }
    if (!v || v >> 7 != ag_rx) ag_n = ag_max = 0;
    ag_rx = (u8)(v >> 7);
    if (!(v &= 127)) return;
    if (v > ag_max) ag_max = (u8)v;
    if (!n) return;
    if (n > AG_W) n = AG_W;
    for (ag_at = now - (now - ag_at) % 5; n--; ag_t++) { ag[ag_t & 255] = ag_max; if (ag_n < AG_W) ag_n++; }
    ag_max = (u8)v;
}
void chaotic_key_tick(void)                                 /* every frame and UI tick, on every screen (custom.c) */
{
    if (!sl.pick) { keyed = 0; return; }            /* nothing chosen: nothing done */
    int t = chaotic_any_tx();
    if (sl.pick == SL_AGC) ag_tick(t); else ag_n = 0;
    if (t == keyed) return;
    keyed = (u8)t;
    if (!t) { ov[ov_n - 1].b = TICK; return; }
    key_at = TICK;
    if (ov_n == OV_N) for (int i = 1; i < OV_N; i++) ov[i - 1] = ov[i]; else ov_n++;
    ov[ov_n - 1].a = ov[ov_n - 1].b = key_at;
}

/* ---- the pictures: each returns 0 when it has nothing for this place (pic_none then), else its key; SL_SAME(k): no change ---- */
#define SL_NEW(k) do { u32 k_ = (k) | 1u << 31; if (k_ == sl.key) return 1; sl.key = k_; for (int j_ = 0; j_ < SL_H; j_++) for (int x_ = cx0; x_ < SL_X1; x_++) cv[j_][x_] = 0; } while (0)

static int scope_view(int *start)       /* Hz: the scope's span and start; 0: none */
{
    static const u16 KHZ[] = {1, 2, 5, 10, 20, 50, 100, 200, 500, 1000};
    int i = FRAME(0x05) & 31, span = i < N(KHZ) && be32(0x09) ? KHZ[i] * 1000 : 0;
    *start = !(FRAME(0x02) >> 2 & 3) ? (int)be32(0x09) - span / 2 : (int)be32(0x15);
    return span;
}
static void sl_caret(int x, int y, u32 c) { for (int i = 0; i < 5; i++) sl_box(x - 4 + i, x + 5 - i, y + i, y + i + 1, c); }
static void sl_small(int x, const char *s, u32 c)           /* the spots' letters */
{
    for (const spfont_t *g; *s; s++) {
        if (!(g = sp_glyph(*s))) { x += SP_SPACE; continue; }
        for (int i = 0; i < SP_ROWS * g->w; i++) {
            int a = SF_PX[g->at + (i >> 1)] >> (i & 1 ? 4 : 0) & 15;
            if (a) cv[i / g->w][x + g->xoff + i % g->w] = sl_dim(c, a * 17);
        }
        x += g->adv;
    }
}
/* the ham band the receiver is in, end to end; what the scope covers bright; white the dial, or green RX and red TX when they
 * differ, with the TX frequency.  names: the spots of the band over it */
static int pic_map(int names)
{
    static u32 last; u32 rx = rx_hz(), tx = be32(0x0D);
    if (chaotic_any_tx() && last) { rx = last; tx = bcd5(0xA7 + 0x4C * red_block()); } else last = rx;      /* on the air the digits are the TX frequency */
    const seg_t *s = seg_at(rx);
    if (!s) return 0;
    u32 lo = ~0u, hi = 0;
    for (int i = 0; i < N(HAM); i++) if (HAM[i].band == s->band) { if (HAM[i].lo < lo) lo = HAM[i].lo; if (HAM[i].hi > hi) hi = HAM[i].hi; }
    int two = tx > rx + 999 || rx > tx + 999, y = names ? 12 : 9, x1 = names ? SL_X1 : SL_R;
    char t[16];
    if (two) { char *p = sl_num(t, tx / 1000000); u32 k = tx / 1000 % 1000; *p++ = '.'; *p++ = (char)('0' + k / 100); *p++ = (char)('0' + k / 10 % 10); *p++ = (char)('0' + k % 10); *p = 0; x1 = SL_R - dv_w(t) - dv_w("TX") - 16; }
    int w = x1 - cx0, step = (int)(hi - lo) / w + 1, st, span = scope_view(&st);
#define MX(f) (cx0 + ((f) <= lo ? 0 : (f) >= hi ? w - 1 : (int)((f) - lo) / step))
    int a = MX(rx), b = MX(tx), e0 = st > (int)lo ? MX((u32)st) : cx0, e1 = st + span > (int)lo ? MX((u32)(st + span)) : cx0;
    if (!span) e0 = e1 = -1;
    u32 k = (u32)a; k = k * 801 + (u32)b; k = k * 801 + (u32)e0; k = k * 801 + (u32)e1; k = k * 31 + s->band; k = k * 16777619u ^ (two ? tx / 1000 : 0);
    SL_NEW(k);
    if (two) sl_right(sl_right(SL_R, t, C_WHITE) - 6, "TX", SL_GREY);
    const seg_t *was = 0;
    for (int x = cx0; x < x1; x++) {
        const seg_t *q = seg_at(lo + (u32)((x - cx0) * step));
        if (!q) continue;
        int in = x >= e0 && x <= e1, c = STYLED ? (int)(lt_strip(COL[seg_colour(q)]) | LIT_C) : COL[seg_colour(q)];
        if (was && seg_colour(was) != seg_colour(q)) c = 0;
        was = q;
        for (int j = 0; j < 6; j++) cv[y + j][x] = !c ? 0 : sl_dim((u32)c, (in ? 256 : 88) - (in ? 14 : 5) * j);
    }
    if (names) {
        short at[20][2]; int n = 0;
        for (int i = 0; i < N(SPOT) && n < 20; i++) {
            u32 f = SPOT[i].lo / 2 + SPOT[i].hi / 2;
            if (f < lo || f > hi || SPOT[i].kind == SP_LISTEN) continue;
            const char *nm = SP_NAME(SPOT[i].name);
            int nw = text_w(nm), m = MX(f), x = m - nw / 2, j = 0;
            if (x < cx0) x = cx0;
            if (x + nw > x1) x = x1 - nw;
            while (j < n && (x + nw + 6 <= at[j][0] || at[j][1] + 6 <= x)) j++;
            if (j < n) continue;
            at[n][0] = (short)x; at[n++][1] = (short)(x + nw);
            sl_small(x, nm, RGB(175, 176, 186));
            sl_box(m, m + 1, 11, 18, RGB(210, 210, 220));
        }
    }
    int cy = names ? 9 : 2;
    if (two) sl_caret(b, cy, RGB(255, 40, 40));
    sl_caret(a, cy, two ? SL_GRN : C_WHITE);
    if (names) sl_box(a, a + 1, 9, 19, two ? SL_GRN : C_WHITE);
    return 2;
#undef MX
}

/* GLYPH is on the screen once: beside the call, or, while the FUNC knob is parked, in the place of its
 * function's name as the sign of that (rd_status.c; LOCK's padlock takes that place, so then it is here).  The call sign: SETUP > DISPLAY > MY CALLSIGN, from MAIN in the digital panel's bytes while no panel goes out (make_main_line.py) */
const char *chaotic_my_call(void)                           /* as MAIN has it now, trailing blanks off */
{
    static char call[11];
    if (METER_BLOCK() && (FRAME(0x96) & 0xC0) == 0x40) for (int i = 0; i < 10; i++) { char c = (char)FRAME(0x97 + i); call[i] = c >= 'a' && c <= 'z' ? (char)(c - 32) : c; }
    int n = 10;
    while (n && (call[n - 1] == ' ' || !call[n - 1])) call[--n] = 0;
    return call;
}
static int pic_call(void)
{
    const char *call = chaotic_my_call(); u32 k = 0;
    for (const char *s = call; *s; s++) k = k * 131 + (u8)*s;
    if (!*call) return 0;
    int g = FRAME(0x79) == FN_PARK && !(FRAME(0x19) & 8) ? 0 : chaotic_who[11] & 63;      /* parked, it is up in the status bar */
    SL_NEW(k * 131 + g);
    int w = dv_w(call) + 18, x = SL_R - 28 - w;              /* clear of the screen's edge */
    chaotic_rd_face(cv[0], 0, x, w, SL_H);
    sl_say(x + 9, call, C_WHITE);
    if (g) chaotic_glyph(cv[0], g, x - 8, 0, 1);                  /* left of the plate */
    return 2;
}

/* Outbound: every over since power-up, at the speed of light.  Distance as its logarithm, so the Moon (1.3 s) and Neptune (4 h) both fit */
static int lg16(u32 t) { int e = 31 - __builtin_clz(t | 1); return e * 16 + (int)((e > 4 ? t >> (e - 4) : t << (4 - e)) & 15); }    /* 16 log2 t */
static int out_x(u32 ticks) { int v = SL_X0 + 14 + (lg16(ticks) - 106) * 289 / 256; return v < SL_X0 + 11 ? SL_X0 + 11 : v; }
static int __attribute__((section(".text4"), noinline)) pic_out(void)
{
    static const struct { u32 t; u8 r; u16 c; } P[] = {{128, 2, RGB(200, 200, 205)}, {18200, 5, RGB(225, 85, 45)}, {210000, 10, RGB(215, 170, 120)},
        {410000, 8, RGB(225, 200, 140)}, {870000, 6, RGB(140, 215, 225)}, {1440000, 6, RGB(70, 100, 240)}};
    u32 k = 5381, now = TICK;
    for (int i = 0; i < ov_n; i++) k = k * 33 ^ (u32)(out_x(now - ov[i].a) << 10) ^ (u32)out_x(i == ov_n - 1 && keyed ? 1 : now - ov[i].b);
    SL_NEW(k);
    for (int x = SL_X0 + 16; x < SL_R; x += 4) sl_box(x, x + 1, 9, 10, RGB(60, 60, 72));
    sl_earth(SL_X0 + 5);
    for (int i = 0; i < N(P); i++) {
        int x = out_x(P[i].t);
        sl_disc(x, 9, P[i].r, P[i].c);
        if (i == 3) sl_box(x - 8, x + 9, 9, 10, RGB(190, 170, 130));
    }
    for (int i = 0; i < ov_n; i++) { int x = out_x(now - ov[i].a); if (x < SL_R) sl_trail(out_x(i == ov_n - 1 && keyed ? 1 : now - ov[i].b), x); }
    return 2;
}

/* Light speed: how far the last over's first word has gone; on receive too, until it is at Mars */
static int __attribute__((section(".text4"), noinline)) pic_light(void)
{
    u32 t = ov_n ? (TICK - key_at) / 10 : 0;                /* tenths of a second */
    if (t > 1820) t = 1820;                                 /* Mars at its nearest */
    u32 km = t * 29979;
    SL_NEW(t);
    char s[16], *p;
    if (km < 1000000) put(sl_num(s, km / 1000), "k km");
    else { p = sl_num(s, km / 1000000); if (km < 100000000) { *p++ = '.'; p = sl_num(p, km / 100000 % 10); } put(p, "M km"); }
    sl_right(SL_R, s, C_WHITE);
    int e = SL_X0 + 8, ma = SL_R - dv_w("88.8M km") - 18, x = e + 7 + (int)((ma - e - 7) * (int)t / 1820);
    for (int i = e + 10; i < ma - 6; i += 4) sl_box(i, i + 1, 9, 10, RGB(75, 75, 85));
    sl_earth(e); sl_disc(e + 9, 7, 2, RGB(200, 200, 205)); sl_disc(ma, 9, 8, RGB(225, 85, 45));
    int a = x - 34 < e + 6 ? e + 6 : x - 34;
    for (int i = a; i < x; i++) sl_box(i, i + 1, 8, 11, sl_dim(SL_FIRE, 256 * (i - x + 34) / 34));
    sl_box(x, x + 2, 6, 13, RGB(255, 235, 190));
    return 2;
}

/* up is full gain, a dip is the gain pulled down; 24 dB from top to bottom or as many times two as the ten seconds need, steps of 6 dB.  At the right dB now */
static int __attribute__((section(".text4"), noinline)) pic_agc(void)
{
    if (!ag_n) return 0;
    int off = !(FRAME(0xEB + 0x4C * focus_block()) & 7), lo = 127, hi = 0, h = 16;
    SL_NEW(ag_t * 2 + (u32)off);
    for (int i = 1; i <= ag_n; i++) { int v = ag[(ag_t - (u32)i) & 255] - 1; if (v < lo) lo = v; if (v > hi) hi = v; }
    lo &= ~3;
    while (hi - lo > h) h *= 2;
    for (int i = ag_n, was = -1; i; i--) {
        int y = (ag[(ag_t - (u32)i) & 255] - 1 - lo) * (SL_H - 1) * 16 / h, a = was < 0 || y < was ? y : was, b = (was > y ? was : y) + 16, x = SL_X0 + AG_W - i;
        was = y;
        for (int j = 0; j < SL_H; j++) {                    /* the line, 1 px and soft, down to the one before; under it a dim ground */
            int t = 16 * j, n = (b < t + 16 ? b : t + 16) - (a > t ? a : t);
            cv[j][x] = t >= b ? STYLED ? LT->mixc(LT->page(LT->dy + 9), lt_i(chaotic_amber), 8) : RGB(48, 54, 68) : n > 0 ? sl_dim(C_WHITE, n * 16) : 0;
        }
    }
    char s[8], *p = s; int db = (ag[(ag_t - 1) & 255] - 1) * 3 / 2;
    if (off) put(s, "OFF"); else { if (db) *p++ = '-'; put(sl_num(p, (u32)db), " dB"); }
    sl_right(SL_R, s, off ? SL_GREY : C_WHITE);
    return 2;
}

static int pic_none(int pick)                               /* nothing to show: it says so; NONE: the place stays empty */
{
    SL_NEW((u32)pick);
    if (pick != SL_NONE) sl_right(SL_R, pick <= SL_NAMES ? "OUT OF BAND" : pick == SL_AGC ? "NO DATA" : "NO CALL", SL_GREY);
    return 2;
}
static void sl_leave(u16 *fb)                               /* takes back its own pixels, those still there: Yaesu clears only some of them, and others may have drawn since */
{
    if (sl.on) for (int j = 0; j < SL_H; j++) {
        u16 *d = fb + ((sl.row & 1023) + j) * SCREEN_W;
        for (int x = sl.x0; x < SL_X1; x++) if (cv[j][x] && d[x] == cv[j][x]) d[x] = 0;
    }
    sl.on = 0; sl.key = 0;
}
int chaotic_scope_line(u16 *fb, int row)
{
    int pick = METER_BLOCK() ? FRAME(0xA1) >> 4 & 7 : sl.pick, dual = FRAME(0) == 2, at = row | dual << 10;
    if (!(pick | sl.on)) { sl.pick = 0; return 0; }
    u32 now = TICK;
    if (at != sl.row) sl_leave(fb);                            /* another layout: Yaesu cleared some of it */
    else if (now - sl.seen > 5) sl.key = 0;                    /* the row was not looked at for a while: draw again; what is still there of ours goes by sl_leave */
    sl.seen = now; sl.row = (short)at;
    if (!pick) { sl_leave(fb); sl.pick = 0; return 0; }    /* only without a picture chosen: never Yaesu's words in between */
    int x0 = pick == SL_NAMES && !dual && !dv_x1 && cap_end <= SL_XW + 4 ? SL_XW : SL_X0;       /* not over what stands left */
    if (sl.on && (x0 != sl.x0 || pick != sl.pick)) { if (x0 != sl.x0) sl_leave(fb); sl.key = 0; }
    int whole = sl.on;
    for (int i = 0; whole && i < 24; i++) if (sl.p[i].o >= 0 && fb[sl.p[i].o] != sl.p[i].v) whole = 0;      /* somebody drew over it */
    if (!sl.on) sl.key = 0;
    cx0 = x0; sl.x0 = (short)x0; sl.pick = (u8)pick;
    LT->dy = row;
    int r = pick == SL_NONE ? 0 : pick == SL_MAP || pick == SL_NAMES ? pic_map(pick == SL_NAMES) : pick == SL_OUT ? pic_out() : pick == SL_LIGHT ? pic_light() : pick == SL_AGC ? pic_agc() : pic_call();
    if (!r) r = pic_none(pick);
    LT->dy = 0;
    if (r == 1 && whole) return 1;
    for (int j = 0; j < SL_H; j++) stock_copy(fb + (row + j) * SCREEN_W + x0, cv[j] + x0, (u32)(SL_X1 - x0) * 2);
    int zone = (SL_X1 - x0) / 8;
    for (int i = 0; i < 24; i++) {      /* of each eighth the topmost, the lowest and a middle lit pixel tell whether it is still there: Yaesu's clears cut rows too */
        sl.p[i].o = -1;
        for (int k = 0; k < zone * SL_H && sl.p[i].o < 0; k++) {
            int j = k / zone, x = x0 + i / 3 * zone + k % zone; j = i % 3 == 0 ? j : i % 3 == 1 ? SL_H - 1 - j : (j + 9) % SL_H;
            if (cv[j][x]) { sl.p[i].o = (row + j) * SCREEN_W + x; sl.p[i].v = cv[j][x]; }
        }
    }
    sl.on = 1;
    return 1;
}
