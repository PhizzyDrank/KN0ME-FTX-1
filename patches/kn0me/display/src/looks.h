/* More faces for the ICOM-style meters, included by icom_meters.c.
 *
 *   look 0 LED       the segmented bars (draw_rx / draw_tx)
 *   look 1 ARC       Yaesu's dial sweep as a solid band, slanted lettering
 *   look 2, look 3   TILES and PASSBAND, deleted; their numbers stay taken, the RTC keeps looks by number
 *   look 4 DIGITS    numbers like the VFO's, thin lines like the VOL level
 *
 * Readings, scales, peak modes and change-only drawing are the LED look's; only
 * the picture differs.  Colour 0 is see-through: true black.
 *
 * Two layers.  The stock filter painter (image 0x266D8) wipes rows 58-69 of every meter on the
 * moving layer at each tick, so whatever is drawn there needs drawing again 30 times a second.
 * Rows from SPLIT on therefore go to the still layer, the one Yaesu's dial and VOL are on.  The
 * stock VOL row is not painted at all; receive has its own, transmit needs the room. */
#include "look_fonts.h"

#define L_OFF    0x2946
#define L_GROOVE 0x0841
#define NONE     -1

enum { FLAT, HAIR, ARC };
typedef struct { u8 kind, h, lw; short x, y, w, t1, t2; u16 c0, c1, c2; } lb_t;  /* zones: c0, c1 from t1, c2 from t2 (px) */
typedef struct { short lit[4], pk; u32 rd[4]; short vol; } lrec_t;
static lrec_t lrec[10];
static const mark_t *l_marks; static int l_nmarks, l_dim;         /* ticks on an ARC scale: raw, blue; greyed (FACE_IDLE) */

static u32 mix(u32 a, u32 b, int k)                                /* a + (b - a) k/16 */
{
    int r = a >> 11, g = a >> 5 & 63, l = a & 31;
    r += ((int)(b >> 11) - r) * k / 16; g += ((int)(b >> 5 & 63) - g) * k / 16; l += ((int)(b & 31) - l) * k / 16;
    return r << 11 | g << 5 | l;
}
static u32 dark(u32 c, int k)                                     /* c k/256 */
{
    return ((c >> 11) * k + 128) >> 8 << 11 | (((c >> 5 & 63) * k + 128) >> 8) << 5 | ((c & 31) * k + 128) >> 8;
}

static u32 idle_c(u32 c) { return l_dim ? dark(c, 102) : c; }     /* two fifths, as the LED look's S */

/* ---- text ---- */
static const lg_t *glyph(const lf_t *f, int ch)
{
    for (int i = 0; i < f->n; i++) if (f->g[i].ch == ch) return &f->g[i];
    return 0;
}
static int width(const lf_t *f, const u16 *s, int n)
{
    int w = 0;
    for (int i = 0; i < n; i++) { const lg_t *g = glyph(f, s[i]); w += g ? g->adv : f->cap / 3; }
    return w;
}
/* align: 0 left edge at x, 1 centred on x, 2 right edge at x; returns the x after it */
static int say(u16 *fb, const lf_t *f, const u16 *s, int n, u32 c, u32 bg, int x, int base, int align)
{
    u16 lut[16];
    c = lt_i(c); if (!bg) bg = lt_bg(0, base);
    for (int i = 0; i < 16; i++) lut[i] = (u16)mix(bg, c, i + (i > 7));
    if (align) x -= align == 1 ? width(f, s, n) / 2 : width(f, s, n);
    for (int i = 0; i < n; i++) {
        const lg_t *g = glyph(f, s[i]);
        if (!g) { x += f->cap / 3; continue; }
        const u8 *m = LOOK_MASK + g->at; int k = 0;
        for (int r = 0; r < g->h; r++) {
            u16 *p = AT(fb, x + g->xo, base + g->yo + r);
            for (int j = 0; j < g->w; j++, k++) { int a = k & 1 ? m[k >> 1] & 15 : m[k >> 1] >> 4; if (a) p[j] = lut[a]; }
        }
        x += g->adv;
    }
    return x;
}
static int say_s(u16 *fb, const lf_t *f, const char *s, u32 c, u32 bg, int x, int base, int align)
{
    return say(fb, f, gbuf, put(gbuf, 0, s), c, bg, x, base, align);
}
/* 1 = the reading gbuf[0..n) changed, and its place (x, w; the font's rows) has been wiped */
static int fresh(u16 *fb, u32 *old, const lf_t *f, int n, u32 c, int x, int w, int base)
{
    u32 k = key(gbuf, n, c);
    if (*old == k) return 0;
    *old = k;
    fil(fb, 0, x, base - f->cap - 1, w, f->cap + 2);
    return 1;
}

/* ---- bars ---- */
static int arc16(int x) { int d = x - 150; return 144 * d * d / 22500; }          /* 1/16 px, the stock dial's sweep */
static u32 zone(const lb_t *b, int x) { return x >= b->t2 ? b->c2 : x >= b->t1 ? b->c1 : b->c0; }

/* columns [a, z) of a bar lit up to e, everything but its peak mark */
static void paint(u16 *fb, const lb_t *b, int ax, int ay, int a, int z, int e)
{
    if (a < 0) a = 0;
    if (z > b->w) z = b->w;
    const int X = ax + b->x, Y = ay + b->y, h = b->h;
    if (b->kind == FLAT || b->kind == HAIR)
        for (int x = a, n; x < z; x = n) {
            n = z;
            if (x < b->t1 && b->t1 < n) n = b->t1;
            if (x < b->t2 && b->t2 < n) n = b->t2;
            if (x < e && e < n) n = e;
            u32 c = zone(b, x);
            if (b->kind == FLAT) { fil(fb, x < e ? c : STYLED ? lt_ofs() | LIT_C : b->lw ? L_OFF : L_GROOVE, X + x, Y, n - x, h); continue; }
            fil(fb, 0, X + x, Y - 2, n - x, x < e ? 2 : h + 1);
            if (x < e) fil(fb, c, X + x, Y, n - x, h);
            else fil(fb, STYLED ? mix(LT->page(Y), lt_i(c), 10) | LIT_C : mix(0, c, 10), X + x, Y + h - 1, n - x, 1);
        }
    else {
        int nt = b->lw > 2 ? l_nmarks : 0; short at[8];                /* where its ticks stand */
        for (int i = 0; i < nt; i++) at[i] = (short)frac_px(l_marks[i].raw, b->w);
        for (int x = a; x < z; x++) {
            int o = arc16(b->x + x), t = b->y * 16 + o, u = t + h * 16, r0 = b->y - b->lw + (o >> 4), r1 = b->y + h + 1 + (o >> 4);
            u32 c = x < e ? zone(b, x) : L_OFF, tick = 0;
            for (int i = 0; i < nt; i++) if (at[i] == x) tick = idle_c(l_marks[i].val ? C_OVER : C_WHITE);
            if (STYLED) { c = x < e ? lt_s(c) : lt_ofs(); tick = tick ? lt_i(tick) : 0; }
            for (int r = r0; r <= r1; r++) {
                int lo = r * 16 > t ? r * 16 : t, hi = r * 16 + 16 < u ? r * 16 + 16 : u;
                *AT(fb, X + x, ay + r) = hi > lo ? mix(lt_bg(0, ay + r), c, hi - lo) : tick && r < b->y + (o >> 4) ? tick : ay + r >= l_split ? lt_bg(0, ay + r) : 0;
            }
        }
    }
}
/* the peak mark; its columns have just been painted */
static void mark(u16 *fb, const lb_t *b, int ax, int ay, int p)
{
    u32 c = chaotic_peak_mode == PK_HOLD ? C_AMBER : C_RED;
    if (b->kind != ARC) {
        int up = b->kind == HAIR ? 2 : 0;
        fil(fb, c, ax + b->x + p, ay + b->y - up, 2, b->h + up);
        return;
    }
    /* upright, as the band's own edge and its ticks are cut: each column follows the sweep */
    for (int i = 0; i < 2; i++) {
        int at = b->x + p + i, o = arc16(at) >> 4;
        if (at < b->x + b->w) fil(fb, c, ax + at, ay + b->y - b->lw + o + 1, 1, b->h + b->lw);
    }
}
/* to e lit pixels, peak mark at p */
static void go(u16 *fb, const lb_t *b, int ax, int ay, int full, short *lit, int e, short *pk, int p)
{
    int old = pk ? *pk : NONE, m = 3, moved = full || *lit != e || old != p;
    if (full) paint(fb, b, ax, ay, 0, b->w, e);
    else if (moved) {
        if (*lit != e) paint(fb, b, ax, ay, (*lit < e ? *lit : e) - 3, (*lit < e ? e : *lit) + 1, e);
        if (old != NONE) paint(fb, b, ax, ay, old - m, old + m, e);
        if (p != NONE) paint(fb, b, ax, ay, p - m, p + m, e);      /* always onto a clean bar: the needle's edges are blended */
    }
    if (moved && p != NONE) mark(fb, b, ax, ay, p);
    *lit = (short)e;
    if (pk) *pk = (short)p;
}

static void move(u16 *fb, const lb_t *b, int ax, int ay, int full, short *lit, int raw, short *pk, int peak_raw)
{
    go(fb, b, ax, ay, full, lit, frac_px(raw, b->w), pk, peak_raw == NONE ? NONE : clampi(frac_px(peak_raw, b->w), 0, b->w - 2));
}

/* ---- shared parts ---- */
static const struct { const char *t; u8 raw; } LS[] = {{"1",21},{"3",51},{"5",76},{"7",100},{"9",124},{"20",157},{"40",194},{"60",234}};
static const mark_t LS_T[] = {{21,0},{51,0},{76,0},{100,0},{124,0},{157,1},{194,1},{234,1}};
static const struct { const char *t; u8 raw; } LP[2][5] = {{{"0",6},{"1",68},{"5",136},{"10",189},{"15",235}}, {{"0",6},{"10",68},{"50",136},{"100",189},{"150",231}}};      /* as PO_W; the last one (245) held inside the area */

/* raw NONE: this VFO has no meter (FACE_IDLE): the scale greyed, nothing lit, no figures */
static void look_rx(u16 *fb, int full, int slot, int x, int y, int raw)
{
    lrec_t *r = &lrec[slot];
    const int idle = raw == NONE;
    if (idle) { shown[slot] = 0; if (!full) return; }
    l_dim = idle;
    int v = shown[slot];                                           /* as draw_rx: fast attack, gentle decay */
    if (!idle) {
        v = raw > v ? raw : v - (v - raw + 3) / 4;
        shown[slot] = (u8)v;
        if (full && chaotic_peak_mode == PK_1S) peak[slot] = 0;
        peak_of(&peak[slot], &peak_age[slot], raw);
    }
    const int arc = chaotic_look == 1, pk = idle || chaotic_peak_mode == PK_OFF ? NONE : peak[slot];
    static const lb_t B[2] = {{HAIR, 6, 0, 5, 50, 269, 0, 999, C_WHITE, C_BLUE, 0}, {ARC, 11, 4, 4, 18, 272, 0, 999, C_WHITE, C_BLUE, 0}};
    lb_t b = B[arc];
    b.t1 = (short)frac_px(S9_RAW, b.w); b.c0 = (u16)idle_c(b.c0); b.c1 = (u16)idle_c(C_OVER);     /* past S9: the VFO's colour */
    l_marks = LS_T; l_nmarks = 8;
    if (full) {
        for (unsigned i = 0; i < 8; i++) {
            int mx = b.x + frac_px(LS[i].raw, b.w), over = LS[i].raw > S9_RAW; u32 c = idle_c(over ? C_OVER : C_WHITE);
            say_s(fb, &I10, LS[i].t, c, 0, x + mx, y + (arc ? 11 + ((arc16(mx) + 12) >> 4) : 45), 1);
        }
        if (!arc) { say_s(fb, &I14, "S", idle_c(C_GREY), 0, x + 5, y + 28, 0); if (!idle) say_s(fb, &I10, "dBm", C_GREY, 0, x + 273, y + 28, 2); }
        for (int i = 0; i < 4; i++) r->rd[i] = 0;
    }
    move(fb, &b, x, y, full, &r->lit[0], v, &r->pk, pk);
    l_dim = 0;
    if (idle) return;

    int s = interp(S_UNITS, 5, raw), db = interp(S_OVER, 4, raw), over = raw > S9_RAW;
    int dbm = over ? -73 + db : -73 - 6 * (90 - s) / 10, n;
    if (!arc) {
        n = put_int(gbuf, 0, s / 10);
        if (fresh(fb, &r->rd[0], &V24, n, C_WHITE, x + 20, 22, y + 28)) say(fb, &V24, gbuf, n, C_WHITE, 0, x + 20, y + 28, 0);
        n = over ? put_int(gbuf, put(gbuf, 0, "+"), db) : 0;
        if (fresh(fb, &r->rd[1], &V17, n, C_OVER, x + 43, 50, y + 28)) say(fb, &V17, gbuf, n, C_OVER, 0, x + 43, y + 28, 0);
        n = put_int(gbuf, 0, dbm);
        if (fresh(fb, &r->rd[2], &V17, n, C_GREY, x + 182, 60, y + 28)) say(fb, &V17, gbuf, n, C_GREY, 0, x + 237, y + 28, 2);
        return;
    }
    n = put_int(gbuf, put(gbuf, 0, "S"), s / 10);
    if (over) n = put_int(gbuf, put(gbuf, n, "+"), db);
    if (fresh(fb, &r->rd[0], &I14, n, C_WHITE, x + 4, 90, y + 53)) say(fb, &I14, gbuf, n, C_WHITE, 0, x + 5, y + 53, 0);
    n = put(gbuf, put_int(gbuf, 0, dbm), " dBm");
    if (fresh(fb, &r->rd[1], &I10, n, C_GREY, x + 190, 86, y + 53)) say(fb, &I10, gbuf, n, C_GREY, 0, x + 274, y + 53, 2);
}

/* The knob's row: volume, or squelch or RF gain while that is being set.  Frame data of the
 * receiver's block: 0xCD bits 6-7 which of them, bit 5 live (else grey), 0xCF the level.
 * The stock painter (image 0x61E20) reads the same; its colours are kept, the picture is each look's. */
static void look_vol(u16 *fb, int full, int slot, int x, int y, int blk)
{
    static const char *const N[4] = {"", "VOL", "SQL", "RF-G"};
    lrec_t *r = &lrec[slot];
    const int arc = chaotic_look == 1, f = FRAME(0xCD + BLK_STRIDE * blk) >> 5, what = f >> 1;
    lb_t b = {arc ? FLAT : HAIR, 6, 1, 44, 62, 230, 999, 999, 0, 0, 0};
    b.c0 = f & 1 ? what == 1 ? C_VOL : 0xFFE0 : C_GREY;           /* VOL in the soft keys' amber, as the LED look; SQL, RF-G yellow */
    if (!what) b.c0 = 0;
    int n = put(gbuf, 0, N[what]);
    if (full || r->rd[3] != (u32)f + 1) {
        r->rd[3] = (u32)f + 1; full = 1;
        fil(fb, 0, x + 3, y + 59, 40, 12); say(fb, &I10, gbuf, n, what > 1 ? 0xFFE0 : arc ? C_WHITE : C_GREY, 0, x + 5, y + 70, 0);
    }
    go(fb, &b, x, y, full, &r->vol, FRAME(0xCF + BLK_STRIDE * blk) * b.w / 255, 0, NONE);
}

/* where a look puts the four transmit readings (PO, SWR, ALC, COMP) */
typedef struct { u8 kind, h, lw; short x, y, w; } tb_t;
static void look_tx(u16 *fb, int full, int slot, int x, int y, int fm)
{
    static const tb_t T[2][2][4] = {
        {{{HAIR, 6, 0, 5, 32, 128}, {HAIR, 6, 0, 146, 32, 128}, {HAIR, 5, 0, 5, 64, 128}, {HAIR, 5, 0, 146, 64, 128}}, {{HAIR, 8, 0, 5, 52, 128}, {HAIR, 8, 0, 146, 52, 128}}},
        {{{ARC, 10, 2, 4, 12, 272}, {ARC, 5, 0, 4, 25, 272}, {FLAT, 6, 1, 35, 61, 98}, {FLAT, 6, 1, 187, 61, 87}}, {{ARC, 10, 2, 4, 12, 272}, {ARC, 5, 0, 4, 25, 272}}}};
    static const char *const L[4] = {"PO", "SWR", "ALC", "COMP"};
    const int arc = chaotic_look == 1, rows = fm ? 2 : 4, hp = !!HIGH_POWER();
    const tb_t *t = T[arc][fm];
    lrec_t *r = &lrec[slot];
    l_nmarks = 0;
    if (full) {
        for (int i = 0; i < rows; i++) {
            const int cx = i & 1 ? 146 : 5;
            if (arc) {
                if (i < 2) say_s(fb, &I10, L[i], C_WHITE, 0, x + (!i ? 5 : fm ? 230 : 238), y + (fm ? 66 : 53), i ? 2 : 0);
                else say_s(fb, &I8, L[i], C_WHITE, 0, x + cx, y + 68, 0);
            } else say_s(fb, &I10, L[i], C_GREY, 0, x + cx, y + (i > 1 ? 58 : fm ? 41 : 27), 0);
            r->rd[i] = 0;
        }
        if (arc) for (int i = 0; i < 5; i++) {
            int mx = 4 + frac_px(LP[hp][i].raw, 272);
            say_s(fb, &I8, LP[hp][i].t, C_WHITE, 0, x + mx, y + 9 + ((arc16(mx) + 8) >> 4), 1);
        }
        else say_s(fb, &I10, "W", C_GREY, 0, x + 133, y + (fm ? 41 : 27), 2);
    }
    if (full && chaotic_peak_mode == PK_1S) po_peak[slot] = 0;     /* as draw_tx: a new transmission starts fresh */
    int po = READING(MB_PO), swr = READING(MB_SWR), alc = READING(MB_ALC), comp = READING(MB_COMP);
    const int raw[4] = {po, swr, alc, comp}, off = chaotic_peak_mode == PK_OFF;
    int pep = peak_of(&po_peak[slot], &po_age[slot], po);
    for (int i = 0; i < rows; i++) {
        int w = t[i].w;
        lb_t b = {t[i].kind, t[i].h, t[i].lw, t[i].x, t[i].y, w, 999, 999, C_WHITE, C_RED, C_RED};
        if (i == 1) { b.t1 = (short)frac_px(SWR_AMBER, w); b.t2 = (short)frac_px(SWR_RED, w); b.c1 = C_AMBER; }
        if (i == 2) b.t1 = (short)frac_px(ALC_RED, w);
        move(fb, &b, x, y, full, &r->lit[i], raw[i], i ? 0 : &r->pk, i || off ? NONE : pep);
    }
    if (!off) po = pep;

    for (int i = 0; i < rows; i++) {
        int n; u32 c = C_WHITE;
        if (i == 0) {
            n = hp ? put_int(gbuf, 0, interp(PO_W, 9, po)) : put_tenths(gbuf, 0, interp(PO_W, 9, po));
            if (arc) n = put(gbuf, n, "W");
        } else if (i == 1) {
            n = swr >= SWR_INF ? put(gbuf, 0, ">5") : put_tenths(gbuf, 0, interp(SWR_10, 9, swr));
            if (swr >= SWR_RED) c = C_RED;
        } else if (i == 2) { n = put(gbuf, 0, alc >= ALC_RED ? "HIGH" : "OK"); if (alc >= ALC_RED) c = C_RED; }
        else n = put(gbuf, put_int(gbuf, 0, interp(COMP_DB, 4, comp)), "dB");
        const lf_t *f; int x0, w, base, right;
        if (arc) {
            if (i > 1) break;                                      /* ALC and COMP: bars only */
            f = fm ? &I19 : &I14; base = fm ? 66 : 53; x0 = i ? 240 : 26; w = i ? 37 : 100; right = i ? 274 : 0;
        } else if (i < 2) { f = &V24; base = fm ? 41 : 27; x0 = i ? 178 : 27; w = i ? 98 : 93; right = i ? 270 : 115; }
        else { f = &I10; base = 58; x0 = i == 2 ? 70 : 190; w = i == 2 ? 66 : 86; right = i == 2 ? 133 : 274; }
        if (fresh(fb, &r->rd[i], f, n, c, x + x0, w, y + base)) say(fb, f, gbuf, n, c, 0, x + (right ? right : x0 + 2), y + base, right ? 2 : 0);
    }
}
