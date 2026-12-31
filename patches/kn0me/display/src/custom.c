/* FUNC's CUSTOM page, DISPLAY's half (MAIN's: tools/dev/make_main_custom.py).
 * T-COLOR: the values Yaesu writes in orange 0xFC00 (soft keys, FUNC cells and BACK / FWD, the value banner's title,
 * SETUP's values, the ATT row) in one of fifteen colours, sent by MAIN in data byte 0x89, bits 4-7; 0 = amber, the factory
 * choice.  The calls that draw them come here (tools/redesign.py, CALLS).  STOP is a picture, recoloured in place when the
 * setting changes; the VOL level follows too.  The other words for what is on are white (23).
 * Memory panels, meter zones and warnings keep their colours. */
#include "stock.h"
#include "light.h"
#include "fm_box_sprites.h"

#define AMBER 0xFC00
#define stock_sprite ((void (*)(u16 *fb, int y, int x, const ysprite_t *))IMG(0x62818))
#define LABEL ((const char *volatile *)0x607C1938u)     /* Yaesu's names by function id: cells, status bar, banner */

/* MAIN's NAMES from AMBER on (make_main_custom.py, TEXTS); the colours are freq_palette's */
static const u16 text_colors[16] = { AMBER, 0x05F6, 0x9D98, 0xFEE0, 0x06A8, 0x05FF, 0xAAFF, 0xD809, 0x633F, 0xFFFF,
                                     0xF985, 0xFBEC, 0xAFE5, 0x8C72, 0x07FF, AMBER };
__attribute__((section(".light.text"))) u32 chaotic_text_color(int t) { return text_colors[t & 15]; }      /* look_page.inc */
u16 chaotic_amber = AMBER;                             /* the last one sent: the PMG page's frames carry none */

/* The one indicator left in it: STOP (NB, DNR, the tone words, rings and shift signs are white).
 * The build draws them in the 32 shades of AMBER (tools/redesign_finish.py, shades(): the same sum as here); each pixel
 * goes from its shade in the old colour to the same one in the new.  The shades of a colour all differ, so any
 * change can be undone.  Once per change, nothing while drawing.  In .more2, with its table. */
#define FAR __attribute__((section(".text2"), noinline))
static FAR void shades(u16 *o, u32 c)
{
    int tg = 63, tb = 31;                               /* what the letters lighten towards */
    if (c == AMBER) { c = 0xFD40; tg = 74; tb = 23; }   /* the glow's own light; its letters (255,196,40) */
    o[0] = 1;                                           /* black that covers */
    for (int i = 1; i < 32; i++) {
        int k = i < 27 ? i : 27, e = i - k, r = (c >> 11) * k / 27, g = (c >> 5 & 63) * k / 27, b = (c & 31) * k / 27;
        r += (31 - r) * e / 18; g += (tg - g) * e / 18; b += (tb - b) * e / 18;
        u32 want = r << 11 | g << 5 | b, v = want, d = 0;
        for (int j = 0; j < i; j++) if (!v || o[j] == v) { v = want ^ ++d; j = -1; }
        o[i] = (u16)v;
    }
}
/* The lit key of the menus (BAND, MODE, the picks as ATT's, Caps) was blue: T-COLOR's too.  32 shades again, darker for a bright colour so the
 * white letters stay readable; the same sum as redesign_finish.py's lamp_shades(). */
static u16 lamp[32];                                    /* the colour in use; [31] the letters, [14] what is under them */
static __attribute__((noinline)) void lamp_shades(u16 *o, u32 c)
{
    if (c == AMBER) c = 0xFD40;
    int r = c >> 11, g = c >> 5 & 63, b = c & 31, m = 38 * 256 * 16 / (r * 10 + g * 10 + b * 4);
    if (m > 256) m = 256;
    o[0] = 1;
    for (int i = 1; i < 32; i++) {
        int k = i < 20 ? i : 20, e = i - k, x = r * m * k / 5120, y = g * m * k / 5120, z = b * m * k / 5120;
        x += ((r + 124) / 5 - x) * e / 11; y += ((g + 252) / 5 - y) * e / 11; z += ((b + 124) / 5 - z) * e / 11;
        u32 want = x << 11 | y << 5 | z, v = want, d = 0;
        for (int j = 0; j < i; j++) if (!v || o[j] == v) { v = want ^ ++d; j = -1; }
        o[i] = (u16)v;
    }
}
static __attribute__((noinline)) void repaint(const u32 *pic, int n, const u16 *a, const u16 *b)     /* pictures, shade for shade */
{
    for (; n; n--, pic++) {
        const ysprite_t *s = (const ysprite_t *)*pic;
        u16 *p = (u16 *)s->px;
        for (u32 j = 0; j < s->n; j++)
            for (u32 m = s->spans[2 * j + 1]; m; m--, p++)
                for (int k = 1; k < 32; k++) if (*p == a[k]) { *p = b[k]; break; }
    }
}
#define VOL_COLOURS ((volatile u16 *)IMG(0x28B208))      /* Yaesu's VOL bar (0x61E20): not live, VOL, SQL, RF-G */
#define VOL_AMBER 0xF4A5                                /* the soft keys' amber (tools/redesign.py) */
#define EDIT_BOX (*(volatile u32 *)IMG(0x29C3D8))        /* the boxes round the soft keys while PAGE's EDIT is on (tools/redesign.py) */
u8 chaotic_tints;                                       /* changes so far: who shows one of them draws it again */
static FAR void tint(u32 was, u32 now)
{
    static const u32 pic[1] __attribute__((section(".rodata2"))) = { IMG(0x19AC3C) };
    u16 a[32], b[32];
    shades(a, was); shades(b, now);
    repaint(pic, 1, a, b);
    static const u32 lit[22] __attribute__((section(".rodata2"))) = {          /* redesign_finish.py: KEY_SEL, PICK_SEL, KB_CAPS, PICK_LABELS_SEL, TILE, TILE_WORDS */
        IMG(0xDD6C8), IMG(0xDCFB4), IMG(0xD9940), IMG(0x1B99DC), IMG(0x1BADA8), IMG(0x1BB648), IMG(0x1B6804), IMG(0x1B76D4), IMG(0x1B8484),
        IMG(0x1B90BC), IMG(0x1BA41C), IMG(0x1BC588), IMG(0xDCFA4),
        IMG(0x1BD1C0), IMG(0x1BDF98), IMG(0x1BEC18), IMG(0x1BF73C), IMG(0x1BFF60), IMG(0x1C0934), IMG(0x1C1184), IMG(0x1C1938), IMG(0x1C26B4) };
    lamp_shades(a, was); lamp_shades(lamp, now);
    repaint(lit, 22, a, lamp);
    VOL_COLOURS[1] = (u16)(now == AMBER ? VOL_AMBER : now);      /* the needle's VOL bar */
    EDIT_BOX = now;
    chaotic_tints++;
}

/* the last frame's layout as another one: Yaesu's painters then draw everything again */
u8 chaotic_restyle, chaotic_restyled;                  /* the top bar is still to be drawn again; and what FUNC covers, when it goes */
void chaotic_dv_damage(int x, int y, int w, int h);    /* panel.inc */
void chaotic_fl_again(void);                           /* func_list.c */
/* until MAIN's next frame the mirror then tells the wrong layout: our own painters wait for it (half a second at most), or in dual the VOL row drew single's width into the filter box */
#define TICKS (*(volatile u32 *)0x607C05BCu)
static u8 turned; static u32 turned_at;
int chaotic_turning(void)
{
    if (turned && (*(volatile u8 *)0x60935BB5u != turned - 1 || TICKS - turned_at >= 50)) turned = 0;
    return turned;
}
void chaotic_box_again(void);                          /* func_list.c */
void chaotic_light_changed(void)
{
    volatile u8 *was = (volatile u8 *)0x60935BB5u;
    u16 *gr0 = fb_from_handle(GR0_HANDLE);
    if (gr0 && !STYLED) for (int i = 0; i < SCREEN_W * 480; i++) gr0[i] = 0;
    else if (gr0) lt_page_rect(gr0, 0, 0, SCREEN_W, 480);
    chaotic_box_again();
    if (!chaotic_turning()) *was = *was == 2 ? 0 : 2;      /* two changes before a frame: turned once, or it is back where it was */
    turned = (u8)(*was + 1); turned_at = TICKS; chaotic_tints++; chaotic_restyle = 1; chaotic_fl_again();
    chaotic_dv_damage(0, 0, SCREEN_W, 480);
}
void chaotic_key_tick(void);      /* scope_line.inc */
int chaotic_dv_covers(int x);                          /* panel.inc */
u8 chaotic_mb[15];
void chaotic_pmg_take(const u8 *f);                    /* pmg.c */
u8 chaotic_pmg_meters;                                 /* METER LOOK as the PMG page has it: bit 0, bit 2 (style.c) */
static u8 af_look;                                     /* A-COLOR */
extern u8 chaotic_vis; void chaotic_vis_forget(int x, int none);      /* visual.inc: VISUALIZER, 0 OFF (Yaesu's own), 1 BARS ... 5 FILTER */
/* PMG's readings come in two frames, each sent once, and a turn of the display sees only the newest of the frames that came in it: one was lost now and then, and
 * the page kept the old volts until they moved.  So they are put aside as each frame is checked (0xC93E0, the receive task) */
static volatile u8 pmg_rd[2][5], pmg_new;              /* bit 0, 1: a part nobody took yet; bit 2: its STYLE */
__attribute__((section(".light.text"), noinline)) int chaotic_frame_check(int r0, const u8 *d)
{
    int ok = ((int (*)(int, const u8 *))0x604C91C8u)(r0, d);
    if (ok && d[0] != 4 && (d[-1] == 0x20 || d[-1] == 0x31)) pmg_new = 0;      /* the page is left */
    if (!ok || RAW_FRAME(d[-1]) || d[0] != 4 || (d[0x9B] & 0xC0) != 0xC0 || d[0x9C] >> 1 != 0x10) return ok;
    int k = d[0x9C] & 1;
    for (int i = 0; i < 5; i++) pmg_rd[k][i] = d[0x9D + i];
    __atomic_fetch_or(&pmg_new, k ? 6 : 1, __ATOMIC_SEQ_CST);
    return ok;
}
static int pmg_took(int bits) { return __atomic_fetch_and(&pmg_new, (u8)~bits, __ATOMIC_SEQ_CST) & bits; }      /* the receive task can come between */
static void take(const u8 *f)                          /* a frame, command first: METER_BLOCK() and T-COLOR */
{
    if (RAW_FRAME(f[0])) return;
    int pmg = f[1] == 4, part = f[0x9D], got = 0;
    if (pmg) {
        if ((f[0x9C] & 0xC0) != 0xC0) return;
        if (part >> 1 != 0x10) chaotic_pmg_take(f);
        got = pmg_took(3);
        static const u8 TO[2][5] = {{6, 1, 5, 8, 4}, {3, 9, 13, 14, 10}};     /* PO, SWR, ALC, COMP, ID; VDD, TEMP, AMMETER, T-COLOR, AMMETER's gauge */
        for (int k = 0; k < 2; k++) if (got >> k & 1) for (int i = 0; i < 5; i++) chaotic_mb[TO[k][i]] = pmg_rd[k][i] & (k && i == 4 ? 0x40 : 0xFF);
        if (got & 2) { chaotic_mb[0] = 0xC5; chaotic_pmg_meters = pmg_rd[1][4] >> 5 & 5; }
    } else if (f[0x7C] == 0xC5) for (int i = 0; i < 15; i++) chaotic_mb[i] = f[0x7C + i];
    if (pmg ? got & 2 : f[0x7C] == 0xC5) {
        if (!pmg) af_look = f[0x87] & 0x1F;            /* bits 6, 7: VISUALIZER's (visual.inc); bit 5: SCOPE GRID's (scope_grid.c) */
        u32 c = LIGHT ? AMBER : text_colors[chaotic_mb[14] >> 4], t = chaotic_mb[14] >> 4 > 14 ? 0 : chaotic_mb[14] >> 4;
        if (t != lt_t) { lt_t = (u8)t; if (STYLED) { lt_forget(); chaotic_tints++; } }
        if (c != chaotic_amber) { tint(chaotic_amber, c); chaotic_amber = (u16)c; }
    }
}

__attribute__((section(".light.text"))) void chaotic_take(const u8 *f) { take(f); }      /* look_page.inc: before a page with it is drawn */

#define PAGE_WORD ((const char *volatile *)0x607C1F34u) /* the word under the FUNC grid's dots, by page: was SSB, SSB, CW, FM/C4FM */
#define WORD_SCALE ((volatile u32 *)0x607C1C30u)        /* width of the status bar's word, a float by function id */

u8 chaotic_lock_down;                                   /* MAIN has had the FUNC knob's press: its release goes too (hook_custom.S) */
u8 chaotic_under;                                       /* the last screen that was not the value banner (0x31): it stands on home or FUNC */
/* STYLE from a frame: before the first of Yaesu's painters gets it (func_list.c, chaotic_vfo_paint), so none draws in the old one */
void chaotic_style_take(const u8 *nf)
{
    if (RAW_FRAME(nf[0])) return;
    if (nf[1] == 4) { if (pmg_took(4)) LT->want(pmg_rd[1][4] >> 1 & 15); }      /* PMG's own part (make_main_pmg.py) */
    else if (nf[0x7C] == 0xC5) LT->want((nf[0x86] >> 2 & 3) | (nf[0x88] >> 5 & 3) << 2);
}
FAR void chaotic_custom_tick(void)                     /* the clock hook, every frame, and the meter routine */
{
    if (*(volatile const u8 *)0x60935BB4u != 0x31) chaotic_under = *(volatile const u8 *)0x60935BB4u;
    static const struct { char name[12]; u32 scale; } own[16] __attribute__((section(".rodata2"))) = {
        { "F-COLOR", 0x3F666666 }, { "T-COLOR", 0x3F666666 }, { "RING VFO", 0x3F4CCCCD }, { "RING MEM", 0x3F3D70A4 }, { "LED DIM", 0x3F666666 },
        { "", 0 }, { "LOOK", 0x3F800000 }, { "MEM DISP", 0x3F3D70A4 }, { "GRID", 0x3F800000 }, { "SPOTS", 0x3F800000 }, { "A-COLOR", 0x3F666666 }, { "VISUALIZER", 0x3F28F5C3 }, { "DV METER", 0x3F3D70A4 }, { "THEME", 0x3F800000 },
        { "WIDGET", 0x3F59999A }, { "GLYPH", 0x3F800000 } };
    take((const u8 *)0x60935BB4u);
    LT->want(STYLED);                                  /* TINT follows T-COLOR.  The style itself only from a frame a painter has in hand: the place on Yaesu's stack where it is built holds anything between two frames (GHOST for a tick) */
    EDIT_BOX = LIGHT ? lt_i(0xFC00) : chaotic_amber;
    chaotic_key_tick();
    if (!LABEL[0x90]) {                                 /* Yaesu's start-up copies his tables here, ours empty */
        for (int i = 0; i < 16; i++) if (own[i].scale) { LABEL[0x90 + i] = own[i].name; WORD_SCALE[0x90 + i] = own[i].scale; }
        PAGE_WORD[0] = "CUSTOM"; PAGE_WORD[1] = "RX/TX";
        LABEL[0x1A] = "PARK FUNC"; WORD_SCALE[0x1A] = 0x3F333333;      /* 0.7: on a soft key, and in BUTTON SETUP */
    }
}
/* the value box's value (0x39A9C, Yaesu's 34 px letters): GLYPH's is a number, shown as the glyph itself */
void chaotic_banner_value(u16 *fb, const u8 *s, int y, int x, int size, const void *font)
{
    int g = 0, n = 0;
    for (; s[n]; n++) if (s[n] >= '0' && s[n] <= '9') g = g * 10 + s[n] - '0';
    int ours = ((const u8 *)0x606E3CD4u)[0x13C] == 0x9F;
    if (ours) chaotic_glyph_now(g);
    if (ours && g) chaotic_glyph(fb, g, x + n * size, y + (size - 57) / 2, 3);
    else ((void (*)(u16 *, const u8 *, int, int, int, const void *))IMG(0x62E98))(fb, s, y, x, size, font);
}
/* the frame being drawn: the mirror above follows after it.  Not while the meter routine draws something again of its own accord, from the
 * mirror: that place is Yaesu's stack, and between two frames it holds leftovers, a frame with another T-COLOR among them (
 * each such reading was a change, each change drew the ATT row again, which read it again) */
u8 chaotic_idle;
#define chaotic_take_new() take((const u8 *)(chaotic_idle ? 0x60935BB4u : 0x606E3CD4u))

/* the PAGE soft key: MAIN's "2/4" as a row of bars, the open page's lit, alone in the middle of its key. In Yaesu's EDIT (PAGE held) the word stays, it names the mode, and the bars take the value's row.
 * Every bar is drawn each time; Yaesu paints the key's picture before its words. The lit one follows T-COLOR, as the number did. */
#define PAGE_X   67              /* the first soft key's middle; its value's row */
#define PAGE_VY  454
#define PAGE_OFF 0x5AEC
u8 chaotic_page_word;            /* EDIT stands over the bars: set by chaotic_page_label (hook_custom.S), which leaves PAGE out */

static int page_bars(u16 *fb, const u16 *g, int n, int x, int y, u32 lit)
{
    if (x != PAGE_X || y != PAGE_VY || n != 3 || g[1] != '/') return 0;
    int c = g[2] - '0', px = PAGE_X + 2 - 12 * c, top = chaotic_page_word ? 458 : 443, h = chaotic_page_word ? 7 : 12;
    for (int i = 1; i <= c; i++, px += 24) fill_rect(fb, i == g[0] - '0' ? lit : PAGE_OFF, top, px, 20, h);
    return 1;
}

/* draw_text for a call that may write in the value orange */
int chaotic_amber_text(u16 *fb, const u16 *g, int n, int size, int line, u32 fg, u32 bg,
                       int x, int y, int a, int b, int align)
{
    chaotic_take_new();
    if (fg == AMBER) fg = chaotic_amber;
    if (page_bars(fb, g, n, x, y, fg)) return 0;
    if (n == 1 && g[0] && g[0] < 4) { chaotic_park(fb, g[0], x, y, 1, g[0] == 1 ? 0x8410 : fg); return 0; }      /* PARK FUNC's key: a picture */
    return draw_text(fb, g, n, size, line, fg, bg, x, y, a, b, align);
}

/* a menu key's label: the lit key's comes with LAMP_FG (redesign_finish.py, labels()) */
#define LAMP_FG 0xFFDE
const u16 *chaotic_lamp(void)
{
    if (!lamp[1]) lamp_shades(lamp, chaotic_amber);
    return lamp;
}
int chaotic_key_text(u16 *fb, const u16 *g, int n, int size, int line, u32 fg, u32 bg,
                     int x, int y, int a, int b, int align)
{
    if (fg == LAMP_FG) {
        const u16 *l = chaotic_lamp();
        fg = l[31]; bg = l[14];
        if (LIGHT) fg = 0xFFFF | LIT_C, bg = lt_litkey(7, 16) | LIT_C;
    }
    return draw_text(fb, g, n, size, line, fg, bg, x, y, a, b, align);
}

/* Yaesu's frame round the key under the knob or finger (0x63480): red 0xF980 in the pop-ups, orange 0xFC00 in SETUP's lists and
 * our dialogs.  Every one of them in T-COLOR; other colours pass (hook_custom.S) */
u32 chaotic_frame_colour(u32 c)
{
    if (c != 0xF980 && c != AMBER) return c;
    chaotic_take_new();
    return STYLED ? lt_i(chaotic_amber) | LIT_C : chaotic_amber;            /* its corner pixels are written past our fill */
}

/* the ATT row's value sprites: orange by coverage (red = coverage, no blue) */
FAR void chaotic_value_sprite(u16 *fb, int y, int x, const ysprite_t *s)
{
    chaotic_take_new();
    stock_sprite(fb, y, x, s);
    u32 c = chaotic_amber;
    if (c == AMBER) return;
    for (int r = 0; r < s->h; r++) {
        u16 *p = fb + (y + r) * SCREEN_W + x;
        for (int i = 0; i < s->w; i++, p++) {
            u32 k = *p >> 11;
            if (k > (*p & 31u) + 2)
                *p = (u16)((c >> 11) * k / 31 << 11 | (c >> 5 & 63) * k / 31 << 5 | (c & 31) * k / 31);
        }
    }
}

/* VISUALIZER's BARS, once AF BARS. Yaesu's painters take a height per sample from a list
 * on their stack; here each group of samples takes its highest, and the last of the group none. The drawing itself is his.
 * kind: -1 the AF-FFT, 391 samples; else the filter's, 200, in mode 2 and 3 (dual) only every second one drawn; x = its left edge */
void chaotic_af_columns(u8 *h, int kind, int x)
{
    int dual = kind == 2 || kind == 3, n = kind < 0 ? 391 : 200, pitch = dual ? 6 : 5;
    if (kind >= 0) chaotic_vis_forget(x, chaotic_dv_covers(x));
    if (kind >= 0 && chaotic_dv_covers(x)) { for (int i = 0; i < n; i++) h[i] = 0; return; }      /* a digital call's panel is there */
    if (!af_look && chaotic_vis != 1) return;
    if (dual) for (; n > 196; ) h[--n] = 0;              /* his last two columns are on the window's frame and past it: bright, they show */
    if (chaotic_vis != 1) return;
    for (int i = 0; i < n; i += pitch) {
        int m = 0, e = i + pitch < n ? i + pitch : n;
        for (int k = i; k < e; k++) if (h[k] > m) m = h[k];
        for (int k = i; k < e; k++) h[k] = (u8)(k < i + 4 ? m : 0);
    }
}
