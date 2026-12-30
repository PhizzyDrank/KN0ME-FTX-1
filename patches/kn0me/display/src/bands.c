/* KN0ME-FTX-1: ham bands, CB and places to listen, in the single
 * layout (frame byte 0: 0, or 8 with MULTI or CW DECODE).
 *
 *  - Ribbon: the scope's scale line, 3 px high, grey, coloured where a band is.
 *    The stock line (GR0, x 4-794, y 402, or 300 with the short scope) is drawn
 *    only when the view changes; its two end pixels are left alone and tell us
 *    that it is there.  Under it, where the stock numbers were: spots.inc.
 *  - Tag: in the caption row left of CENTER/CURSOR/FIX, on OIR like the row.
 *
 * Everything is judged on the TX frequency (frame 0x0D: without RX CLAR) and
 * the mode.  It informs; it never blocks the transmitter. */
#include "light.h"

#define C_WHITE 0xFFFF
#define RGB(r, g, b) ((r) >> 3 << 11 | (g) >> 2 << 5 | (b) >> 3)
enum { K_DATA, K_PHONE, K_ALL, K_LIMIT, K_CB, K_LISTEN, K_RED, K_GREY };
/* The ribbon in shades, so it suits every THEME: light = you may talk, middle = CW and data only, dark = only to
 * listen; the calling and emergency channels (K_LIMIT) white. */
static const u16 COL[] = {RGB(120, 123, 132), RGB(215, 218, 226), RGB(215, 218, 226), RGB(255, 255, 255), RGB(215, 218, 226), RGB(72, 74, 82),
                          RGB(255, 40, 40), RGB(150, 152, 160)};
extern u16 chaotic_amber;
#include "bands_table.h"

#define N(a) ((int)(sizeof(a) / sizeof(a)[0]))
/* The header row after the memory key (mem_row.c): where it ends, and whether a name (or the frequency in its place) stands there */
int chaotic_row_end(const u8 *f, int slot), chaotic_row_word(const u8 *f, int slot);
#define NEWEST ((const u8 *)&FRAME(0) - 1)              /* the mirror, as Yaesu's routines count: from the command byte */
#define TAG_X0 chaotic_row_end(NEWEST, 0)       /* the band tag: beside VFO, or right after the shift's sign and a memory channel's number */
#define TAG_X1 528                   /* 4 px before the shift key (532, rd_filter.c): nothing overlaps */
#define LINE_X0 4
#define LINE_X1 794
#define RIBBON_GREY RGB(36, 37, 41)
#define CB_BOX 4000                 /* Hz each side of a channel */
#define CB_NEAR 1350                /* 0.005 %: the channel still counts as tuned */

static u32 be32(int k) { return (u32)FRAME(k) << 24 | (u32)FRAME(k + 1) << 16 | (u32)FRAME(k + 2) << 8 | FRAME(k + 3); }
static const seg_t *seg_at(u32 f)
{
    const seg_t *s = 0;
    for (int i = 0; i < N(HAM); i++) if (f >= HAM[i].lo && f <= HAM[i].hi) s = &HAM[i];     /* a shared edge: the upper one */
    return s;
}
static int seg_colour(const seg_t *s)
{
    return s->band == BAND_60M ? K_ALL : !(s->may & M_PHONE) ? K_DATA : s->may & M_DATA ? K_ALL : K_PHONE;
}

/* ---- the tag's words ---------------------------------------------------- */
/* what each mode code needs from a segment */
static const u8 NEED[] = {
    M_PHONE, M_PHONE, M_CW, M_CW, M_PHONE, M_PHONE, M_PHONE | M_WIDE, M_PHONE | M_WIDE,     /* LSB USB CW-L CW-U AM AM-N FM (AMS too) FM-N */
    M_DATA, M_DATA, M_DATA | M_WIDE, M_DATA | M_WIDE, M_DATA, M_DATA, M_DATA,               /* DATA-L DATA-U D-FM D-FM-N RTTY-L RTTY-U PSK */
    M_PHONE, M_PHONE, M_PHONE | M_WIDE, M_DATA | M_WIDE};                                   /* 15 and 16 unused; C4FM VW */

static char word[24];
static char *put(char *p, const char *s) { while (*s) *p++ = *s++; *p = 0; return p; }

/* Fills word[], returns the colour.  On receive it only names the place; what
 * the rules don't allow there shows in red, and only while transmitting. */
static int judge(u32 f, int mode, int tx)
{
    word[0] = 0;
    if (!f) return K_GREY;                                             /* empty memory */
    if (mode >= N(NEED)) mode = 1;
    int usb = mode == 1 || mode == 9, lsb = mode == 0 || mode == 8, need = NEED[mode];
    const seg_t *s = seg_at(f);
    if (!s && usb) {                                                   /* a 60 m channel's dial is 1.5 kHz below its centre */
        s = seg_at(f + 1500);
        if (s && s->band != BAND_60M) s = 0;
    }
    if (s) {
        char *p = put(put(word, BAND_NAME[s->band]), " ");
        if (tx) {
            const char *no = s->band == BAND_60M && (need & M_WIDE || mode == 4 || mode == 5) ? "TOO WIDE"      /* 2.8 kHz at most */
                           : s->band == BAND_60M && lsb ? "USB ONLY"
                           : !(s->may & need & ~M_WIDE) ? (need & M_PHONE ? "NO PHONE" : "NO DATA")
                           : need & M_WIDE && !(s->may & M_WIDE) && s->band != BAND_60M ? "NO FM" : 0;
            if (no) { put(p, no); return K_RED; }
        }
        if (s->band == BAND_60M) { put(p, s->may & M_LOWP ? "9W ERP" : "100W ERP"); return K_LIMIT; }
        put(p, s->may == M_CW ? "CW ONLY" : !(s->may & M_PHONE) ? "CW/DATA" : s->may & M_DATA ? "ALL MODE" : "PHONE");
        return seg_colour(s);
    }
    if (f > 5330000u && f < 5407000u) { if (tx) put(word, "60m OFF CHAN"); return K_RED; }
    if (f >= 26960000u && f <= 27410000u) {
        for (int k = 0; k < 40; k++) {
            u32 c = CB_KHZ[k] * 1000u;
            if (f + CB_NEAR < c || f > c + CB_NEAR) continue;
            char *p = put(word, "CB "), d[2] = {0, 0};
            if (k >= 9) { d[0] = '0' + (k + 1) / 10; p = put(p, d); }
            d[0] = '0' + (k + 1) % 10;
            p = put(p, d);
            if (k == 8) put(p, " EMERG");                              /* channel 9: emergency and traveller use only */
            return k == 8 ? K_LIMIT : K_CB;
        }
        put(word, tx ? "CB OFF CH" : "CB");
        return tx ? K_RED : K_CB;
    }
    for (int i = 0; i < N(NAMES); i++)
        if (f >= NAMES[i].lo && f < NAMES[i].hi) { put(word, NAMES[i].name); return tx ? K_RED : NAMES[i].colour; }
    if (tx) put(word, "OUT OF BAND");
    return K_RED;
}

/* ---- the tag on screen: OIR, change-only.  The back buffer follows the shown
 * one, so one record is enough; one pixel tells if somebody drew over it. */
static struct { u32 key; short x, y, px, py, qx, qy, end; u16 was; u8 on, colour; } tag;
static u16 tag_shade[16]; static u32 bands_seen;
static u32 tag_for[2];                          /* frequency; mode, tx, y */
static char drawn[24];                          /* the word as it is on screen (judge() rewrites word first) */
static void tag_wipe(u16 *fb);

static const tagfont_t *glyph(char c)
{
    static u8 at[128];                          /* 1 + its place in TF, 0 not looked for yet, 255 none */
    u8 *k = &at[(u8)c & 127];
    if (!*k) {
        *k = 255;
        for (int i = 0; i < N(TF); i++) if (TF[i].ch == c) { *k = (u8)(i + 1); break; }
    }
    return *k == 255 ? 0 : &TF[*k - 1];
}
static void tag_draw(u16 *fb, int y, int colour)
{
    int w = 0;
    for (const char *s = word; *s; s++) { const tagfont_t *g = glyph(*s); w += g ? g->adv : SPACE_ADV; }
    int x = w ? TAG_X0 : TAG_X1;
    if (x < TAG_X0) x = TAG_X0;
    tag_wipe(fb);                  /* the old word off, pixel by pixel: a rectangle here could cut Yaesu's memory tag (108-185) */
    if (w) fill_rect(fb, 0, y, x, x + w > TAG_X1 ? TAG_X1 - x : w, TAG_ROWS);      /* its own width: the boxes beside the width key are further right (strip.c) */
    u16 *shade = tag_shade;
    u32 c = COL[colour == K_RED ? K_RED : K_GREY];      /* the tag: grey words, red where you may not transmit */
    if (LIGHT) c = colour == K_RED ? 0x7001 | LIT_C : lt_i(RGB(205, 205, 205)) | LIT_C;      /* small and straight on the page: deeper than a mark, or it is lost there */
    for (u32 a = 0; a < 16; a++) {
        u32 r = (c >> 11) * a / 15, b = (c & 31) * a / 15;
        if (STYLED) { shade[a] = (u16)LT->mixc(LT->page(y + 9), lt_i(c), a * 31 / 15); continue; }
        shade[a] = (u16)(r << 11 | ((c >> 5 & 63) * a / 15) << 5 | (b + (b == r)));      /* never a white letter's shade (its red = its blue): tag_wipe took the memory number's edge with it */
    }
    int pen = x;
    tag.on = w != 0; tag.qx = -1; tag.colour = (u8)colour;
    for (const char *s = word; *s; s++) {
        const tagfont_t *g = glyph(*s);
        if (!g) { pen += SPACE_ADV; continue; }
        const u8 *q = TF_PX + g->at;
        for (int i = 0, n = g->w * (TAG_ROWS - TF_TOP); i < n; i++) {
            int a = q[i >> 1] >> (i & 1 ? 4 : 0) & 15, gx = pen + g->xoff + i % g->w, gy = y + TF_TOP + i / g->w;
            if (!a || gx >= TAG_X1) continue;
            fb[gy * SCREEN_W + gx] = shade[a];
            if (a == 15) { tag.px = (short)gx; tag.py = (short)gy; tag.was = shade[15]; if (tag.qx < 0) { tag.qx = (short)gx; tag.qy = (short)gy; } }
        }
        pen += g->adv;
    }
    tag.x = (short)x; tag.y = (short)y; tag.end = (short)(w ? x + w : x);
    for (unsigned i = 0; i < sizeof drawn; i++) if (!(drawn[i] = word[i])) break;
    drawn[sizeof drawn - 1] = 0;
}

static void tag_wipe(u16 *fb)   /* our pixels that are still there, whole or half cleared */
{
    if (!tag.on) return;
    int pen = tag.x;
    for (const char *s = drawn; *s; s++) {
        const tagfont_t *g = glyph(*s);
        if (!g) { pen += SPACE_ADV; continue; }
        const u8 *q = TF_PX + g->at;
        for (int i = 0, n = g->w * (TAG_ROWS - TF_TOP); i < n; i++) {
            int a = q[i >> 1] >> (i & 1 ? 4 : 0) & 15, gx = pen + g->xoff + i % g->w, gy = tag.y + TF_TOP + i / g->w;
            if (!a || gx >= TAG_X1) continue;
            u16 *p = &fb[gy * SCREEN_W + gx];
            if (*p && *p == tag_shade[a]) *p = 0;                 /* ours, still there */
        }
        pen += g->adv;
    }
    tag.on = 0; tag_for[0] = ~0u;
}
static int tag_cut(const u16 *fb) { return tag.on && (fb[tag.py * SCREEN_W + tag.px] != tag.was || (tag.qx >= 0 && fb[tag.qy * SCREEN_W + tag.qx] != tag.was)); }    /* erased or drawn over */
void chaotic_tag_off(u16 *fb) { tag_wipe(fb); }
void chaotic_rd_tag_tick(u16 *fb)
{
    if (TICK - bands_seen >= 20 && tag.on) tag_wipe(fb);    /* no caption row for 200 ms: our pixels off, wherever they are still there
                                                   * (Yaesu's NB word clears only part of them: both probes can be gone while a
                                                   * column of ink is left). Only a pixel with our exact shade at our
                                                   * glyph's exact place goes. */
}

/* ---- the row above the scope: PROC, KEYER, MONI, BK-IN as icons (strip.c), on receive too; CLAR, in single (in dual
 * and stacked Yaesu's own words stay in the header); a digital call (below).  Packed from the left, each only while it is on, plain on black:
 * boxes round them, apart or joined, "look weird".  Yaesu's four words are skipped (hook_lamps.S). */
static short cap_end, dv_x1;            /* where the next thing goes; the decoder line's end, 0 = not drawn (below) */
#define CAP_X0 4                        /* the scope's left edge; Yaesu only ever cleared x 0-54 (tools/redesign.py, 0x25230) */
#define CAP_X1 359                      /* BK-IN's box ended here */
#define CAP_GAP 12                      /* after the icons, after CLAR */
#define CAP_ICON 9                      /* between two icons */
#define FAR3 __attribute__((section(".text3"), noinline))         /* payload.ld: MORE3, the hole is nearly full */
#define clear_ ((void (*)(u16 *fb, int y, int x, int w, int h))IMG(0x62504))
void chaotic_rd_face(u16 *fb, int y, int x, int w, int h);
void chaotic_icon(u16 *fb, int i, int x, int y, u32 c); int chaotic_icon_w(int i);      /* strip.c */
#define FAR2 __attribute__((section(".rodata2")))
#include "names_font.h"
typedef struct { const u8 *q; int w, h, top, xoff, adv; } cell_t;
static cell_t cell(char c)              /* a letter's shades: the tag's, or the ones only a memory's name needs; q 0: a space */
{
    const tagfont_t *g = glyph(c);
    if (g) return (cell_t){TF_PX + g->at, g->w, TAG_ROWS - TF_TOP, TF_TOP, g->xoff, g->adv};
    for (int i = 0; i < N(NF); i++) if (NF[i].ch == c) return (cell_t){NF_PX + NF[i].at, NF[i].w, NF[i].h, NF[i].top, NF[i].xoff, NF[i].adv};
    return (cell_t){0, 0, 0, 0, 0, SPACE_ADV};
}
static int dv_w(const char *s) { int w = 0; for (; *s; s++) w += cell(*s).adv; return w; }
static int dv_text(u16 *fb, int x, int y, const char *s, u32 c)     /* onto what is there; returns where the next letter goes */
{
    c = lt_i(c);
    for (; *s; s++) {
        cell_t g = cell(*s);
        for (int i = 0, n = g.w * g.h; i < n; i++) {
            int a = g.q[i >> 1] >> (i & 1 ? 4 : 0) & 15;
            if (!a) continue;
            u16 *p = &fb[(y + g.top + i / g.w) * SCREEN_W + x + g.xoff + i % g.w];
            int b = a == 15 ? 0 : (int)lt_bg(*p, y + g.top + i / g.w), B = 15 - a;
            *p = (u16)(((c >> 11) * (u32)a + (u32)((b >> 11) * B)) / 15 << 11 | ((c >> 5 & 63) * (u32)a + (u32)((b >> 5 & 63) * B)) / 15 << 5 | ((c & 31) * (u32)a + (u32)((b & 31) * B)) / 15);
        }
        x += g.adv;
    }
    return x;
}
int chaotic_tf_w(const char *s) { return dv_w(s); }
int chaotic_tf_text(u16 *fb, int x, int y, const char *s, u32 c) { return dv_text(fb, x, y, s, c); }

/* the caption row (chaotic_cap_hook), every UI tick while it is up; bits: PROC, KEYER, MONI, BK-IN = FRAME(0x21) bits 5, 4, 3, 2.  Drawn when
 * something changes or somebody cut it (the first and the last lit pixel of its middle line); what is right of it is cleared each time, as Yaesu's four clears did */
static int dv_said(void);
static struct { u32 key, row, lv; struct { int o; u16 v; } p[2]; } cp;
FAR3 void chaotic_cap_lamps(u16 *fb, int y, int bits)
{
    static const char CLAR[4][10] __attribute__((section(".rodata3"))) = {"", "CLAR RX", "CLAR TX", "CLAR RXTX"};
    int clar = FRAME(0) & ~8 ? 0 : FRAME(0xC4) & 3, ofs = clar ? (short)(FRAME(0xC5) << 8 | FRAME(0xC6)) : 0, x1 = dv_x1 > CAP_X1 ? dv_x1 : CAP_X1;
    u32 key = (u32)(bits & 0x3C) | (u32)clar | (u32)(ofs & 0xFFFF) << 8, row = (u32)y << 16 | chaotic_amber;
    /* PROC's level, the keyer's speed, MONI's level (data 0x2C-0x2E, make_main_boxes.py LVLS), each after its icon; not while CLAR or a
     * digital call wants the room */
    u32 lv = clar || dv_said() || FRAME(0x25) == 0xFF ? 0 : FRAME(0x2C) | FRAME(0x2D) << 8 | (u32)FRAME(0x2E) << 16;
    dv_x1 = 0;
    if (key == cp.key && row == cp.row && lv == cp.lv && fb[cp.p[0].o] == cp.p[0].v && fb[cp.p[1].o] == cp.p[1].v) {
        clear_(fb, y, cap_end, x1 - cap_end, 0x13);
        return;
    }
    clear_(fb, y, CAP_X0, x1 - CAP_X0, 0x13);
    cp.key = key; cp.row = row; cp.lv = lv;
    int x = CAP_X0;
    for (int i = 0; i < 4; i++) if (bits & 0x20 >> i) {                    /* icons.h begins with them, in this order */
        u32 v = i < 3 ? lv >> 8 * i & 255 : 0; char s[4], *p = s;
        chaotic_icon(fb, i, x, y + 2, C_WHITE); x += chaotic_icon_w(i);
        for (u32 d = 100; d; d /= 10) if (v >= d) *p++ = (char)('0' + v / d % 10);
        *p = 0;
        if (v) x = dv_text(fb, x + 3, y, s, C_WHITE);
        x += CAP_ICON;
    }
    if (x > CAP_X0) x += CAP_GAP - CAP_ICON;
    if (clar) {                                                          /* room for the widest offset: nothing after it moves while it is turned */
        char s[10], *p = s; u32 v = (u32)(ofs < 0 ? -ofs : ofs);
        if (ofs) *p++ = ofs < 0 ? '-' : '+';
        for (u32 d = 10000; d; d /= 10) if (v >= d || d == 1) *p++ = (char)('0' + v / d % 10);
        put(p, " Hz");
        x = dv_text(fb, x, y, CLAR[clar], 0xAD55) + 6;
        dv_text(fb, x, y, s, chaotic_amber);
        x += dv_w("+9990 Hz") + CAP_GAP;
    }
    cap_end = (short)x;
    int o = (y + 9) * SCREEN_W, a = o + CAP_X0, b = o + x - 1;
    if (x > CAP_X0) { while (a < b && !fb[a]) a++; while (b > a && !fb[b]) b--; }
    cp.p[0].o = a; cp.p[0].v = fb[a]; cp.p[1].o = b; cp.p[1].v = fb[b];
}

/* ---- what the IF DSP hears (SETUP > RADIO SETTING > DIGITAL > DV DECODER): mode, its code, the called group, or that it is
 * encrypted.  One line in the caption row, left of CENTER/CURSOR/FIX, after the words above.
 * MAIN sends the DSP's report in data 0x8A-0x8F (receiver 0, MAIN) and 0x90-0x95 (SUB): three 16-bit words, mode << 13 |
 * encrypted << 12 | code, then the id's low and high half (tools/dev/make_main_dv.py, patches/kn0me/dv/dsp/glue.c).  The caller's id
 * comes with the panel (panel.inc).
 * Nothing heard: nothing drawn.  Yaesu redraws this row every UI tick, so the line is drawn then too, only while it is there. */
static struct { u16 *fb; int x, y, end, gap, pair, dry, bare; } dl;       /* gap: after a word, pair: between a name and its number; dry: measured, not drawn; bare: no ERR */
static void dv_word(const char *s, u32 c)               /* left out, with all after it, when it would reach the captions */
{
    if (dl.x + dv_w(s) > dl.end) { dl.end = 0; return; }
    if (dl.dry) { dl.x += dv_w(s) + dl.gap; return; }
    dl.x = dv_text(dl.fb, dl.x, dl.y, s, c);
    dv_x1 = (short)dl.x; dl.x += dl.gap;
}
static void dv_num(const char *name, u32 v, u32 base)
{
    char b[10], *p = b + 9; *p = 0;
    do { *--p = "0123456789ABCDEF"[v % base]; v /= base; } while (v);
    if (dl.x + dv_w(name) + dl.pair + dv_w(p) > dl.end) dl.end = 0;    /* never a name without its number */
    dv_word(name, 0x9CD3); dl.x += dl.pair - dl.gap; dv_word(p, C_WHITE);
}
int chaotic_any_tx(void);
static int dv_mode(int k)               /* receiver k is in a mode the decoder listens in: C4FM and VW */
{
    int m = FRAME(0xA2 + 0x4C * (FRAME(0) == 2 ? 1 - k : k ^ FRAME(0x21) >> 7)) & 0x1F;
    return m == 0x11 || m == 0x12;
}
#include "panel.inc"
/* how a Fusion call came: DIRECT, RPT and the repeater's call, NET (WIRES-X).  MAIN sends ten letters in two halves
 * in the called id's place (tools/dev/make_main_dv.py, PATH): six bits each, bit 1 = a repeater's, bit 0 = which half.  Said once both are in. */
static struct { char t[11]; u8 got, rx, rpt; } fp;
static void dv_path(int k, u32 v)
{
    int half = v & 1;
    if (fp.rx != k) { fp.got = 0; fp.rx = (u8)k; }
    if (v >> 2 | (v & 2)) {
        for (int i = 0; i < 5; i++) fp.t[5 * half + i] = (char)(' ' + (v >> (26 - 6 * i) & 63));
        fp.got |= (u8)(1 << half); fp.rpt = v >> 1 & 1;
    } else if (half) { for (int i = 5; i < 10; i++) fp.t[i] = ' '; fp.got |= 2; }                /* a short word's second half */
    if (fp.got != 3) return;
    for (int i = 10; i && (i == 10 || fp.t[i] == ' '); i--) fp.t[i] = 0;
    if (fp.rpt) dv_word("RPT", 0x9CD3);
    if (fp.t[0] > ' ') dv_word(fp.t, C_WHITE);
}
static int dv_said(void)                /* dv_line has a call to show: a report of the DSP alone says nothing, it stands in CW too */
{
    if (!METER_BLOCK() || chaotic_any_tx()) return 0;
    for (int k = 0; k < 2; k++) { int how = FRAME(0x8B + 6 * k) >> 5; if (how && how <= 5 && dv_mode(k) && !(how == 5 && DV_METER_OFF())) return 1; }
    return 0;
}
/* DMR, with what its control channel says about the system: its kind after DMR; between calls NET and SITE, during one, or when
 * the control channel has just assigned one, SLOT, TG and ID.  The DSP's word: bits 6-8 the kind, bit 9 = the called id is 0x80000000 | site << 16 | network
 * (dmr_rx.h, glue.c).  Nothing is left out in dual to make room: the line is measured first, and moves closer step by
 * step until it fits, SLOT as TS, then ENCRYPTED as ENC and the longer kinds short,
 * then the rate without the word ERR.  Only numbers longer than any of that lose the caller's id. */
#define DV_DMR __attribute__((section(".text5"), noinline))
DV_DMR static void dv_dmr_words(int k, u32 v, u32 id, int dual, int small)
{
    static const char KIND[2][8][7] __attribute__((section(".rodata5"))) = {{"", "T3", "CON+", "CAP+", "CAPMAX", "HYTERA", "XPT", ""}, {"", "T3", "CON", "CAP", "MAX", "HYT", "XPT", ""}};
    static const char W[][10] __attribute__((section(".rodata5"))) = {"CC", "SLOT", "TS", "ENCRYPTED", "ENC", "NET", "SITE", "TG", "ID"};
    int kind = v >> 6 & 7, net = v >> 9 & 1, slot = v >> 4 & 3;
    if (*KIND[0][kind]) dv_word(KIND[small > 1][kind], C_WHITE);
    dv_num(W[0], v & 15, 10);
    if (slot) dv_num(W[small ? 2 : 1], slot, 10);
    if (v & 0x1000) dv_word(W[small > 1 ? 4 : 3], COL[K_RED]);
    if (net != (int)(id >> 31)) id = 0;                   /* the id's half of this report is not here yet */
    else if (net) {                                       /* Connect Plus' numbers are listed in hex; Capacity Plus has no network's */
        if (kind != 3) dv_num(W[5], id & 0xFFFF, kind == 2 ? 16 : 10);
        dv_num(W[6], id >> 16 & 0x7FFF, 10);
    } else if (id) dv_num(W[7], id, 10);
    if (dual) dv_bars();
    if (!net && dv_src && dv_src_rx == k) dv_num(W[8], dv_src, 10);
}
DV_DMR static void dv_dmr(int k, u32 v, u32 id, int dual)
{
    static const u8 STEP[][3] __attribute__((section(".rodata5"))) = {{6, 6, 0}, {5, 5, 0}, {4, 4, 0}, {4, 4, 1}, {4, 3, 1}, {4, 3, 2}, {4, 2, 2}, {3, 1, 2}, {3, 1, 3}};
    int x = dl.x, end = dl.end;
    for (unsigned i = 0; i < sizeof STEP / 3; i++) {
        dl.gap = STEP[i][0]; dl.pair = STEP[i][1]; dl.bare = STEP[i][2] > 2; dl.x = x; dl.end = 9999; dl.dry = 1;
        dv_dmr_words(k, v, id, dual, STEP[i][2]);
        int fits = dl.x - dl.gap <= end;
        dl.x = x; dl.end = end; dl.dry = 0;
        if (fits || i == sizeof STEP / 3 - 1) { dv_dmr_words(k, v, id, dual, STEP[i][2]); return; }
    }
}
static void dv_line(u16 *fb, int y, int end)
{
    static const char *const MODE[] = {"", "DMR", "NXDN 4800", "NXDN 9600", "P25", "C4FM"};
    int dual = FRAME(0) == 2, focus = FRAME(0x21) >> 7;
    if (!METER_BLOCK() || chaotic_any_tx()) return;
    dl.fb = fb; dl.x = cap_end; dl.y = y; dl.end = end - 8; dl.gap = dl.pair = 6; dl.dry = dl.bare = 0;
    for (int i = 0; i < 2; i++) {                           /* the receiver in focus first */
        int k = focus ^ i;
        const volatile u8 *r = &FRAME(0x8A + 6 * k);
        u32 v = r[0] | r[1] << 8, id = r[2] | r[3] << 8 | (u32)r[4] << 16 | (u32)r[5] << 24, how = v >> 13;
        if (!dv_mode(k)) continue;
#ifdef DV_PROBE
        if (k) continue;
        const volatile u8 *q = r + 6;
        dv_num("LVL", q[1], 10); dv_num("SYNC", q[0], 10); dv_num("VOICE", q[3], 10); dv_num("GOT", q[2], 10); dv_num("MUTE", q[4], 16);
        id = 0;
#endif
        if (how != 5 && fp.rx == k) fp.got = 0;
        if (!how || how > 5 || (how == 5 && DV_METER_OFF())) continue;
        /* whose call: not in dual while words stand before it and the panel is at that receiver, which says it (room for the group) */
        if (dual ? cap_end == CAP_X0 || pn.at != 3 - k : i) dv_word(k ? "SUB" : "MAIN", 0x9CD3);
        dv_word(MODE[how], C_WHITE);                      /* as FINE 3 at its right */
        if (how == 5) { if (dual) dv_bars(); dv_path(k, id); return; }      /* Fusion: Yaesu shows who calls; the path last, where there is room */
        if (how == 1) { dv_dmr(k, v, id, dual); return; }
        if (how == 4) dv_num("NAC", v & 0xFFF, 16);
        else dv_num("RAN", v & 63, 10);
        if (v & 0x1000) dv_word("ENCRYPTED", COL[K_RED]);
        if (id) dv_num("TG", id, 10);
        if (dual) dv_bars();
        if (dv_src && dv_src_rx == k) dv_num("ID", dv_src, 10);      /* the caller, where there is room left */
        return;
    }
}

/* ---- single: what stands beside the width and shift keys (strip.c) */
int chaotic_keys_x(void);                                       /* rd_filter.c: their left edge, 0 = Yaesu is at them */
void chaotic_strip_single(u16 *fb, int tags, int x1, int min);
void chaotic_strip1(u16 *fb, int tags)
{
    int x1 = chaotic_keys_x();
    if (x1) chaotic_strip_single(fb, tags, x1, chaotic_row_word(NEWEST, 0) ? TAG_X0 : 0);
}
/* Yaesu's tag routine, single layout, when the tag byte changes (hook_lamps.S): in that refresh.  f: the frame being drawn; the mirror still
 * holds the last one.  A band tag that is not where it belongs comes off; chaotic_bands draws it again. */
int chaotic_lv_new(int slot);                                   /* strip.c */
void chaotic_hdr_tags(u16 *fb, int tags, const u8 *f)
{
    int x = chaotic_row_end(f, 0), x1 = chaotic_keys_x();
    if (tag.on && tag.x != x) tag_wipe(fb);
    if (x1) chaotic_strip_single(fb, tags | chaotic_lv_new(0), x1, chaotic_row_word(f, 0) ? x : 0);
}
/* the tag routine's exit, single layout (hook_lamps.S): Yaesu's memory clears ran after our lamps; a cut one comes back */
void chaotic_hdr_heal(u16 *fb, const u8 *f)
{
    int x = chaotic_row_end(f, 0);
    if (tag.on && (tag.x != x || chaotic_row_word(f, 0))) tag_wipe(fb);
    else if (tag_cut(fb) && tag.x == TAG_X0) {          /* the band tag too: it stood cut for a turn at every key-up and key-down */
        for (unsigned i = 0; i < sizeof drawn; i++) word[i] = drawn[i];
        tag_draw(fb, tag.y, tag.colour);
    }
}

/* ---- the ribbon on screen: GR0, one buffer ------------------------------- */
static struct { int start, span; short y; u8 on, ext, bare, mode; } strip;   /* Hz, signed: below half a span the scope starts under 0 (630 m
                                                                        * with 1 MHz).  bare: drawn, and no spot's tick on it yet */
#define EXT_ROWS 15                             /* the room under the scope: the ribbon's 3 rows + the spots' */
#define TALL_ROWS 8                             /* spots off: the ribbon this high */
#define TALL_DY 5                               /* and centred between scope and soft keys: rows 5-12 of the room, black around */
static u16 ribbon[2 * SCREEN_W] WORKROOM;                    /* one row of it: put together here, then copied, so it never flashes */
static int colour_x(int f) { return LINE_X0 + (int)((u32)(f - strip.start) * 790u / (u32)strip.span); }    /* f inside the scope */

/* [lo, hi] Hz in colour c, cut to the scope's range; never less than 1 px */
static void run(int lo, int hi, u16 c)
{
    int end = strip.start + strip.span;
    if (hi <= strip.start || lo >= end) return;
    int x0 = lo > strip.start ? colour_x(lo) : LINE_X0, x1 = hi < end ? colour_x(hi) : LINE_X1;
    if (x1 <= x0) x1 = x0 + 1;
    for (; x0 < x1 && x0 < LINE_X1; x0++) ribbon[x0] = c;
}
/* c * k / 256, ordered dither (4x4 Bayer): Yaesu's gradients, smooth */
static u16 dim(u16 c, int k, int x, int y)
{
    if (STYLED) return (u16)LT->mixc(LT->page(strip.y + y), c, k * 31 / 256);
    static const u8 B[16] = {0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5};
    u32 t = B[(y & 3) * 4 + (x & 3)] * 16u + 8, r = (c >> 11) * (u32)k, g = (c >> 5 & 63) * (u32)k, b = (c & 31) * (u32)k;
    return (u16)(((r >> 8) + ((r & 255) > t)) << 11 | ((g >> 8) + ((g & 255) > t)) << 5 | ((b >> 8) + ((b & 255) > t)));
}
/* light: the shades turned about, the most is the darkest */
static u32 lt_strip(u32 c)
{
    u32 v = c >> 5 & 63;
    if ((c >> 11) > v / 2 + 8) return lt_i(c);
    /* outside the bands, only to listen, CW and data, talk, a calling channel: as far apart as the radio's LCD needs */
    static const u8 K[5] = {3, 8, 15, 24, 31};
    return LT->mixc(LT->page(strip.y), lt_s(C_WHITE), K[v < 14 ? 0 : v < 24 ? 1 : v < 42 ? 2 : v < 60 ? 3 : 4]);
}
/* rows: 3 on the scale line, or TALL_ROWS lit at the top and fading down, TALL_DY below it (the scale line's row black);
   clear: rows of the room to wipe (a tall ribbon or the spots before) */
static void strip_draw(u16 *fb, int rows, int clear)
{
    strip.on = strip.span != 0;
    for (int x = LINE_X0; x <= LINE_X1; x++) ribbon[x] = strip.on ? RIBBON_GREY : 0;
    if (strip.on) {
        int end = strip.start + strip.span;
        for (const name_t *n = NAMES; n < NAMES + N(NAMES); n++) {
            if (!n->strip) continue;
            run((int)n->lo, (int)n->hi, COL[n->colour]);
            int at = (int)n->lo;                                                        /* two kinds of one shade side by side (HF AIR | MARINE): a gap */
            if (n > NAMES && n[-1].strip && n[-1].hi == n->lo && n[-1].colour == n->colour && at > strip.start && at < end) run(at, at + strip.span / 400, RIBBON_GREY);
        }
        for (const chan_t *c = CHAN; c < CHAN + N(CHAN); c++) {
            int half = (int)c->half, step = (int)c->step, f = (int)c->first;
            if (f >= end + half || f + step * (int)c->n + half <= strip.start) continue;
            for (int k = 0; k < (int)c->n; k++, f += step) run(f - half, f + half, COL[c->colour]);
        }
        for (int i = 0; i < N(HAM); i++) run(HAM[i].lo, HAM[i].hi, COL[seg_colour(&HAM[i])]);
        for (int k = 0; k < 40; k++) run(CB_KHZ[k] * 1000 - CB_BOX, CB_KHZ[k] * 1000 + CB_BOX, COL[k == 8 ? K_LIMIT : K_CB]);
    }
    for (int k = 0; k <= 10; k++) ribbon[LINE_X0 + 79 * k] = C_WHITE;                 /* the stock ticks */
    if (STYLED) for (int x = LINE_X0; x <= LINE_X1; x++) ribbon[x] = (u16)(ribbon[x] ? lt_strip(ribbon[x]) : LT->page(strip.y));
    if (!strip.on) rows = 3;
    int dy = rows > 3 ? TALL_DY : 0;
    for (int row = 0; row < rows + dy || row < clear; row++) {
        u16 *to = fb + (strip.y + row) * SCREEN_W;
        int r = row - dy, k = 256 - (LIGHT ? 56 : 154) * r / (rows - 1);                /* 40 % at the bottom; a light style 78 %, or the page takes the shades there */
        u16 *out = ribbon + SCREEN_W;                                                   /* this row, then copied in whole words */
        if (r < 0 || r >= rows || (rows == 3 && !strip.on && !r)) {
            u16 c = r ? (u16)lt_bg(0, strip.y + row) : (u16)lt_s(C_WHITE);
            for (int x = LINE_X0; x <= LINE_X1; x++) out[x] = c;
        } else if (rows == 3) out = ribbon;
        else
            for (int x = LINE_X0, e; x <= LINE_X1; x = e) {                             /* a run of one colour: the dither repeats every 4 px */
                u16 c = ribbon[x], four[4];
                for (int i = 0; i < 4; i++) four[i] = dim(c, k, i, r);
                for (e = x; e <= LINE_X1 && ribbon[e] == c; e++) out[e] = four[e & 3];
            }
        stock_copy(to + LINE_X0, out + LINE_X0, (LINE_X1 - LINE_X0 + 1) * 2);
    }
    strip.ext = rows > 3; strip.bare = 1;
}

#include "spots.inc"

/* ---- the numbers under it ------------------------------------------------
 * The stock routine (0x3D290) asks SQ9PD's 0x2CA4C0 where they go and gets
 * {x, y}; we hand it a copy.  frame is the new frame, not yet in the mirror. */
#define NUM_DY 2                    /* 9 rows in the 15 between ribbon and soft keys: 3 px above and below */
static u8 centred;
const u16 *chaotic_scale_pos(const u16 *at, const u8 *frame)
{
    static u16 ours[2];
    int layout = frame[1];
    const u8 *d = frame + 1;                                            /* d[k] = FRAME(k) of this frame */
    centred = ((layout == 0 && at[1] == 406) || (layout == 8 && at[1] == 304))
              && under_mode(d[0xA1] >> 7, d[0] != 4 && d[0x7B] == 0xC5, d[0xA1] & 7) != U_YAESU;    /* YAESU: Yaesu's numbers */
    chaotic_no_numbers = centred;                                    /* spots off: the ribbon takes their room */
    if (!centred) return at;
    ours[0] = (u16)(at[0] + (layout ? 1 : -1));                         /* the ink of "-20k" onto its tick */
    ours[1] = (u16)(at[1] + NUM_DY);
    return ours;
}
/* x of a frequency's last digit.  Digits are 8 px apart, 7 wide, dots take 4:
 * the ink runs from x - w to x + 6.  The stock places are for nine digits and
 * up to 8 px beside the ticks. */
int chaotic_freq_x(int x, u32 f)
{
    if (!centred) return x;
    int w = f >= 1000000000u ? 84 : f >= 100000000u ? 72 : f >= 10000000u ? 64 : f >= 1000000u ? 56 : f >= 100000u ? 44 : 36, mid = x - 33;     /* one dot less below 1 MHz */
    if (x < 100) return LINE_X0 + w;                                    /* FIX, CURSOR: the first starts with the line */
    for (int t = LINE_X0 + 79; t < LINE_X1; t += 79)
        if (mid > t - 20 && mid < t + 20) return t - 3 + w / 2;
    return x;                                                           /* the last one ends with the line */
}

/* every UI tick while the caption row is shown; row = its y */
void chaotic_rd_filter_text(u16 *fb, int row);
void chaotic_bands(u16 *fb, int row, int cap_x)         /* cap_x: where CENTER/CURSOR/FIX begins */
{
    dv_line(fb, row, cap_x);
    chaotic_rd_filter_text(fb, row);
    row = 34;   /* the tag: in the receiver header, beside VFO */
    static const u16 KHZ[] = {1, 2, 5, 10, 20, 50, 100, 200, 500, 1000};
    int layout = FRAME(0), ours = layout == 0 || layout == 8;

    bands_seen = TICK;
    u32 f = be32(0x0D), how = (u32)TAG_X0 << 22 | (u32)row << 16 | (u32)((FRAME(0xA6) & 7) == 2) << 8 | (FRAME(0xA2) & 0x1F);
    int gone = tag_cut(fb);
    if (!ours || chaotic_row_word(NEWEST, 0)) {          /* a name, or the frequency in its place: where the tag goes */
        tag_wipe(fb);
        tag.on = 0; tag_for[0] = ~0u;
    } else if (gone || f != tag_for[0] || how != tag_for[1]) {
        int c = judge(f, how & 0x1F, how >> 8 & 1);
        u32 key = 2166136261u ^ (u32)(c + 1);
        for (const char *s = word; *s; s++) key = (key ^ (u8)*s) * 16777619u;
        if (gone) tag_wipe(fb);    /* Yaesu cleared or drew over part of it (its memory tag does): the rest off too */
        if (gone || key != tag.key || row != tag.y || !tag.on || tag.x != TAG_X0) tag_draw(fb, row, c);
        tag.key = key;
        tag_for[0] = f; tag_for[1] = how;
    }

    u16 *gr = fb_from_handle(GR0_HANDLE);
    int y = layout == 8 ? 300 : 402, idx = FRAME(0x05);
    u16 *line = gr + y * SCREEN_W;
    if (strip.y && strip.y != y) strip.on = 0;                          /* the stock code cleared the old place */
    u16 *mid = line + TALL_DY * SCREEN_W;                               /* our centred ribbon: its end ticks, the scale line's row black */
    u16 white = (u16)lt_s(C_WHITE), none = (u16)lt_bg(0, y);
    int centred = strip.ext && strip.y == y && line[LINE_X0] == none && line[LINE_X1] == none && mid[LINE_X0] == white && mid[LINE_X1] == white;
    if (!centred && (line[LINE_X0] != white || line[LINE_X1] != white)) { strip.on = 0; strip.ext = 0; strip.y = 0; spots_forget(); return; }     /* no scale line here */
    int kept = centred || (strip.y == y && line[LINE_X0 + 1] != (strip.on ? white : (u16)(STYLED ? lt_strip(RIBBON_GREY) : RIBBON_GREY)));        /* white: a fresh stock line */
    int span = ours && idx < N(KHZ) ? KHZ[idx] * 1000 : 0;
    int start = !(FRAME(0x02) >> 2 & 3) ? (int)be32(0x09) - span / 2 : (int)be32(0x15);
    if (!be32(0x09)) span = 0;
    if (!span) start = 0;
    int mode = UNDER();                                                 /* MAIN: SPOTS on FUNC's CUSTOM page, 0-5 */
    chaotic_spots_on = mode != U_OFF;
    if (mode == U_YAESU) span = start = 0;                              /* Yaesu's line and numbers: the stock code draws them */
    int ext = span && !chaotic_spots_on;
    if (!kept || start != strip.start || span != strip.span || ext != strip.ext || mode != strip.mode) {
        int bare = !span && !(kept && strip.on), was = (ours || kept) && strip.y == y && strip.ext ? EXT_ROWS : 0;
        if (mode != strip.mode && span) was = EXT_ROWS;                 /* another choice: its room clean (Yaesu's numbers too) */
        if (mode == U_YAESU && !kept) was = 0;                          /* a fresh stock line: its numbers are under it, leave them */
        strip.mode = (u8)mode;
        /* bare: the stock line, and it stays.  was: our tall ribbon to wipe; not in dual with a fresh line: Yaesu's
         * numbers are there already */
        strip.start = start; strip.span = span; strip.y = (short)y;
        if (!bare) { strip_draw(gr, ext ? TALL_ROWS : 3, ext ? EXT_ROWS : was); sp.key = 0; }   /* the spots' ticks go back on */
        else { if (was) strip_draw(gr, 3, was); strip.on = 0; strip.ext = 0; }
    }
    chaotic_spots(gr, y, start, chaotic_spots_on ? span : 0, mode);           /* after: the tall ribbon's wipe took the spots' pixel */
}

#include "scope_line.inc"
