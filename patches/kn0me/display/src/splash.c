/* The start-up screen and the screen saver's Logo: the owner's call sign, big, where Yaesu's logo stood, and the chosen GLYPH above it.
 * All of it lives in the logo's own bytes (payload.ld, MORE3). */
#include "stock.h"
#include "light.h"
#define WHITE 0xFFFF
#define BOOT  ((const u8 *)0x608AECF3u)     /* MAIN's first frame: cmd 0x60; 0x13C kind of start, 0x13D CALLSIGN SHOW TIME, 0x13E the call, 0x14B GLYPH (make_main_line.py) */
#define fade ((void (*)(int, int, int, const u32 *))IMG(0x607A8))
#define flip ((void (*)(void))IMG(0x60B44))

#include "glyphs.h"
#define GLYPHS GLYPH_PARK
#define PICTURES ((int)(sizeof GLYPH_AT / sizeof *GLYPH_AT))        /* with PARK FUNC's */
/* its name, for FUNC's row; MAIN sends the number */
const char *chaotic_glyph_name(int g) { const char *s = GLYPH_NAMES; if (g > GLYPHS) return ""; while (--g > 0) while (*s++); return s; }
static int glyph_w(int g) { return g && g <= PICTURES ? GLYPH_LINE[GLYPH_AT[g - 1]] : 0; }

/* glyph g (1 up, as MAIN counts) in one colour, 19z high, its right edge at x1: its outlines filled, four lines to a row, a sixteenth of a pixel across, so
 * its edges are soft at every size.  Beside CALL's plate, in FUNC's row and value box, on the screens below */
#define who chaotic_who
static int chaotic_glyph_picked(void) { int g = who[11] & 63; return g > GLYPHS ? 0 : g; }
void chaotic_glyph_c(u16 *fb, int g, int x1, int y, int z, u32 c)
{
    static u8 cover[GLYPH_WIDE * 6 + 2] WORKROOM;                   /* of a row: 0-64 */
    int w = glyph_w(g) * z;
    if (!w) return;
    int lit = STYLED && !(c & LIT_C); c = (u16)lt_i(c);          /* without the literal bit: the edges are mixed from it */
    fb += y * SCREEN_W + x1 - w;
    for (int r = 0; r < GLYPH_ROWS * z; r++, fb += SCREEN_W) {
        for (int i = 0; i < w; i++) cover[i] = 0;
        for (int k = 1; k < 8; k += 2) {
            int at[GLYPH_CROSS], n = 0, Y = (8 * r + k) * GLYPH_UNIT;                /* in eighths of a row, times GLYPH_UNIT / z of the outline's units */
            const u8 *p = GLYPH_LINE + GLYPH_AT[g - 1] + 1;
            for (int c; (c = *p++); ) {
                int x0 = 2 * p[0], y0 = p[1], x = x0, v = y0; p += 2;
                for (; c--; ) {
                    int u = x0, t = y0;
                    if (c) { u = x + (s8)p[0]; t = v + (s8)p[1]; p += 2; }
                    int a = v * 8 * z - Y, b = t * 8 * z - Y;
                    if ((a <= 0) != (b <= 0) && n < GLYPH_CROSS) {                   /* crosses this line: where, in sixteenths of a pixel, in order */
                        int j = n++, q = (x * 64 + (u - x) * a * 64 / (a - b)) * z / (4 * GLYPH_UNIT);
                        for (; j && at[j - 1] > q; j--) at[j] = at[j - 1];
                        at[j] = q;
                    }
                    x = u; v = t;
                }
            }
            for (int i = 0; i + 1 < n; i += 2) for (int a = at[i] < 0 ? 0 : at[i], b = at[i + 1] > 16 * w ? 16 * w : at[i + 1]; a < b; ) {
                int e = (a | 15) + 1; if (e > b) e = b;
                cover[a >> 4] += (u8)(e - a); a = e;
            }
        }
        for (int i = 0; i < w; i++) {
            u32 k = cover[i], o;
            if (k >= 62) fb[i] = (u16)c;
            else if (k > 1) { u32 l = 64 - k; o = lit ? lt_bg(fb[i], y + r) : fb[i]; fb[i] = (u16)(((o >> 11) * l + (c >> 11) * k) / 64 << 11 | ((o >> 5 & 63) * l + (c >> 5 & 63) * k) / 64 << 5 | ((o & 31) * l + (c & 31) * k) / 64); }
        }
    }
}

void chaotic_glyph(u16 *fb, int g, int x1, int y, int z) { chaotic_glyph_c(fb, g, x1, y, z, WHITE); }

/* PARK FUNC's picture, centred on x: how 1 the knob turns, grey; 2 parked until a
 * function is picked, 3 for good, both in T-COLOR.  z 1 on the soft key, 2 in FUNC's list */
void chaotic_park(u16 *fb, int how, int x, int y, int z, u32 c) { int g = GLYPH_PARK + how; chaotic_glyph_c(fb, g, x + glyph_w(g) * z / 2, y, z, c); }
/* the glyph as the sign that the knob is parked, in the status bar (rd_status.c); GLYPH OFF: the lamp */
int chaotic_park_sign(u16 *fb, int x, int y)
{
    int g = chaotic_glyph_picked();
    if (!g) g = GLYPH_PARK + 2;
    if (fb) chaotic_glyph_c(fb, g, x + glyph_w(g) / 2, y, 1, STYLED ? lt_ib(WHITE) | LIT_C : WHITE);      /* the bar's ink, not the page's: STRATA's and TINT's differ */
    return g;
}

/* before a C4FM caller's call in the frequency's place (freq/tag.c, through the word at the payload's start), 38 rows, white on black: tag.c gives it
 * and the call one colour and one fade.  Its width; fb 0: only that. */
int chaotic_tag_glyph(u16 *fb, int g, int x, int y)
{
    int w = glyph_w(g) * 2;
    if (fb) chaotic_glyph_c(fb, g, x + w, y, 2, WHITE | LIT_C);
    return w;
}

u8 who[12] WORKROOM;                 /* the call, ten letters; [11] the glyph.  From BOOT, written before the saver can run */
void chaotic_glyph_now(int g) { who[11] = (u8)g; }           /* changed since: its row and its value box say so.  A new call: at the next power-up */

/* the call centred on (cx, cy), at most w x h, by Yaesu's text engine: drawn small to measure it, then at its size; the glyph over it, or under it where there is no room */
static void splash(u16 *fb, int cx, int cy, int w, int h, int z)
{
    enum { T = 20 };
    u16 t[10]; int n = 0, x0 = SCREEN_W, x1 = -1, y0 = 480, y1 = -1, g = who[11] & 63, gh = 19 * z;
    for (int i = 0; i < 10 && who[i] >= ' ' && who[i] < 127; i++) { t[i] = who[i]; if (t[i] != ' ') n = i + 1; }
    if (n) {
        int px = cx - w / 2, py = cy - T;
        draw_text(fb, t, n, T, T, WHITE | LIT_C, LIT_C, px, py, 1, 0, 1);
        for (int y = py - 4; y < py + 2 * T; y++) for (int x = px - 4; x < px + w; x++) {
            u16 *p = fb + y * SCREEN_W + x;
            if (!*p) continue;
            *p = 0; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
        }
        if (x1 >= 0) {
            int bw = x1 - x0 + 1, bh = y1 - y0 + 1, s = T * w / bw, v = T * h / bh;
            if (v < s) s = v;
            draw_text(fb, t, n, s, s, WHITE | LIT_C, LIT_C, cx - bw * s / T / 2 - (x0 - px) * s / T, cy - bh * s / T / 2 - (y0 - py) * s / T, 1, 0, 1);
        }
    }
    int up = cy - h / 2 - 4 * z - gh;
    if (g) chaotic_glyph_c(fb, g, cx + glyph_w(g) * z / 2, up < 4 ? cy + h / 2 + 4 * z : up, z, WHITE | LIT_C);           /* on black in every style */
}

/* power-up, MAIN has just answered (0x43090, one of the settings Yaesu takes from it): the call at once, not a second later and small as his */
void chaotic_boot_call(u32 v)
{
    ((void (*)(u32))IMG(0x12468))(v);
    for (int i = 0; i < 10; i++) who[i] = BOOT[0x13E + i];
    who[11] = BOOT[0x14B];
    if (BOOT[0] == 0x60 && BOOT[0x13D] && (!BOOT[0x13C] || BOOT[0x13C] == 0xDB)) {
        static const u16 all[] = {0, 480, 0, SCREEN_W};             /* y, h, x, w */
        u16 ramp[3] = {0, 0, 0};                    /* added to the window's brightness on every refresh, 0-255; add ; every refresh */
        const u32 window[3] = {(u32)all, (u32)ramp, 0};                  /* from 0 */
        fade(0, 4, 1, window);                      /* his fade-in, done by the screen hardware: its window over all of it, still dark (it was the logo's) */
        splash(fb_from_handle(METER_FB_HANDLE), 400, 241, 640, 64, 6);
        flip();                                     /* shows it, and copies it into the other buffer */
        ramp[0] = 4; fade(0, 4, 1, window);         /* 1.1 s; his 2 took 2.1, as long as the call stands.  He takes the window off before the main screen (0x43234) */
    }
}

/* SCREEN SAVER TYPE Logo (0x24B18): at the three places Yaesu moved his logo to, 486 x 56 */
void chaotic_saver(u16 *fb, int y, int x) { splash(fb, x + 243, y + 28, 486, 56, 4); }
