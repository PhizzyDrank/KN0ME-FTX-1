/* KN0ME-FTX-1: supply voltage, drain current and PA temperature in the
 * top bar, in place of SQ9PD's clock (its digits were drawn at the bar's
 * left end, x 0-70, by the Thumb routine at image 0x40E6A; the routine now
 * calls chaotic_topbar and returns).
 *
 * VD and ID use the stock meter scales (VDD marks 10.8 V and 13.8 V, ID
 * marks 0-3 A), read off the needle art the same way as the bar meters.
 * The TEMP scale has no numbers, only a red zone, so temperature is a
 * small gauge that turns red where the stock scale does. */
#include "light.h"
#include "look.h"
#include "box_font.h"

#define BAR_BG   0x18E4          /* the redesign's darker top bar (finish.py TOP_BG), behind TEMP too */
#define CLOCK_W  77              /* SQ9PD V5's clock area (x 0-76; V4's was 71 wide) */
#define C_WHITE  0xFFFF
#define C_AMBER  0xFE20
#define C_RED    0xE020
#define MB_TEMP  0x84
#define TEMP_RED 191             /* where the stock TEMP art turns red */
#define TEMP_WARM 140            /* our amber band: the stretch before the red zone */

/* Layout:
 *  - PA temperature goes in the top bar's left end (x 0-70, where SQ9PD's
 *    clock was, x 0-76 in V5; the battery icon starts at 77): a small thermometer glyph and
 *    an outlined segmented gauge drawn like the battery icon beside it.
 *  The rest of the top bar is spoken for: 13 status icons have fixed slots
 *  from x 77 to 676 (LOCK, HI-SW, REC/MSG, FAST/FINE, S-DX, VOX, GPS, bell,
 *  BT, TUNE/ATAS, ANT1/2, SD), then the D-LEVEL box.
 *
 * TEMP uses the stock scale, which has no numbers: white, amber over the
 * stretch before the stock red zone (TEMP_WARM), red inside it. */
#define MB_CHAN  0xF0           /* MAIN's block in the dual layout: bit 15 = X, the rest the memory channel, 0 none */
#define C_BLACK  0x0000          /* black, as the stock mode boxes are filled */
#define C_OFF    0x5AEB          /* unlit gauge segment on the grey bar */
#define G_SEGS   6

int chaotic_icom_active(void);
#define SOLID() (chaotic_look && chaotic_icom_active())     /* the other looks have solid bars: no gaps here either */

/* Change-only drawing.  The top bar is on OIR too, whose back buffer the
 * stock code refreshes from the shown one after every flip, so one record
 * describes what is on screen: the gauge level/colour, plus one pixel read
 * back after drawing (if it changed, someone else drew there: redraw). */
typedef struct {
    u8 g_lit, g_ci, g_ok;
    u16 g_px;
} top_rec_t;
static top_rec_t trec;
/* the stock clear is about to erase (x, y, w, h): see chaotic_damage */
void chaotic_topbar_damage(int x, int y, int w, int h)
{
    top_rec_t *r = &trec;
    if (x < CLOCK_W && y < 30) r->g_ok = 0;                 /* gauge corner (0, 0, CLOCK_W, 30) */
    (void)w; (void)h;
}
static u16 *tpx(u16 *fb, int x, int y) { return fb + y * SCREEN_W + x; }
/* the stock sprite routine; sprites in Yaesu's own format (box_font.h) */
typedef void (*sprite_t)(u16 *fb, int y, int x, const ysprite_t *s);
#define sprite ((sprite_t)IMG(0x62818))

static int colour_index(u32 c) { return c == C_RED ? 2 : c == C_AMBER ? 1 : 0; }

/* thermometer sprite + battery-style gauge, on the grey bar */
static void temp_gauge(u16 *fb, top_rec_t *r, int temp)
{
    int hot = temp >= TEMP_RED, warm = !hot && temp >= TEMP_WARM;
    u32 c = hot ? C_RED : warm ? C_AMBER : C_WHITE;
    const int gx = 16, gy = 6, gw = 48, gh = 18;
    int lit = temp <= 4 ? 0 : (temp - 4) * G_SEGS / 236 + 1, solid = SOLID() ? 16 : 0;
    u16 *probe = tpx(fb, gx, gy);
    if (r->g_ok && r->g_lit == (lit | solid) && r->g_ci == colour_index(c) && *probe == r->g_px) return;
    u32 tint = lt_t;                                       /* a light style's amber is T-COLOR's ink: a warning stays amber (0), as in DARK */
    if (LIGHT && tint) { lt_t = 0; lt_forget(); }
    fill_rect(fb, BAR_BG, 0, 0, CLOCK_W, 30);              /* where the clock was */
    sprite(fb, 3, 2, THERMOMETER[colour_index(c)]);
    /* gauge: 2 px outline like the battery, 6 segments inside */
    fill_rect(fb, c, gy, gx, gw, gh);
    fill_rect(fb, BAR_BG, gy + 2, gx + 2, gw - 4, gh - 4);
    int warm_from = (TEMP_WARM - 4) * G_SEGS / 236, red_from = (TEMP_RED - 4) * G_SEGS / 236;
    for (int s = 0; s < G_SEGS; s++) {
        u32 sc = s >= lit ? C_OFF : s >= red_from ? C_RED : s >= warm_from ? C_AMBER : C_WHITE;
        if (STYLED && s >= lit) sc = lt_ofb() | LIT_C;
        fill_rect(fb, sc, gy + 4, gx + 4 + 7 * s, solid && s < G_SEGS - 1 ? 7 : 5, gh - 8);
    }
    if (LIGHT && tint) { lt_t = (u8)tint; lt_forget(); }
    r->g_ok = 1; r->g_lit = (u8)(lit | solid); r->g_ci = (u8)colour_index(c); r->g_px = *probe;
}

/* the gauge: also called while a frame is being handled, on every screen with a top bar */
void chaotic_rd_status_words(u16 *fb);
void chaotic_rd_telemetry(u16 *fb);
void chaotic_rd_grid_ram(void);
void chaotic_grid_look_tick(void);
void chaotic_custom_tick(void);
void chaotic_rd_tag_tick(u16 *fb) __attribute__((weak));   /* bands.c: may be absent */
int chaotic_turning(void); extern u8 chaotic_restyle; void chaotic_rd_restyle(u16 *fb);      /* custom.c, rd_status.c */
void chaotic_topbar(u16 *fb)
{
    chaotic_rd_grid_ram();
    chaotic_custom_tick();                                 /* T-COLOR and the CUSTOM page's names (custom.c) */
    chaotic_grid_look_tick();                              /* SCOPE GRID, for the next time the scope is drawn (scope_grid.c) */
    if (chaotic_restyle) { chaotic_restyle = 0; trec.g_ok = 0; chaotic_rd_restyle(fb); }
    chaotic_rd_status_words(fb);
    chaotic_rd_telemetry(fb);
    if (chaotic_rd_tag_tick && !chaotic_turning()) chaotic_rd_tag_tick(fb);
    top_rec_t *r = &trec;
    if (!METERS()) {                                       /* MAIN without the meter block */
        if (r->g_ok || *tpx(fb, CLOCK_W - 1, 0) != lt_bar(0)) { fill_rect(fb, BAR_BG, 0, 0, CLOCK_W, 30); r->g_ok = 0; }
        return;
    }
    temp_gauge(fb, r, READING(MB_TEMP));
}
