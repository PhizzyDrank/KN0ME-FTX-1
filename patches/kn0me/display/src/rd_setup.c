/* SETUP as one panel:
 *  - title bar: a breadcrumb, "SETUP > DISPLAY SETTING > SCOPE";
 *  - categories: one panel, thin rules between; the open one (lit, or under the knob) lighter, an amber bar on its left, its
 *    name in amber; no rule beside it;
 *  - rows: a dark well up to the scroll column, five rows of 78.4 px; name left in white, value right in amber, a rule under
 *    each row that holds something.  A name and value that would touch go on two lines, centred in the row;
 *  - the chosen row lit with the amber bar.  Being changed: its name small above, "< value >" below, the value in amber;
 *  - a row that opens something: an amber chevron, no box;
 *  - VERSION: the same look over the whole width, its seven rows level with the categories;
 *  - the bottom: one strip, BACK | DEFAULT | scroll down.  Scroll up sits on top of the scroll column.
 * MAIN still sends five rows a page.  Yaesu's painter (0x2F000-0x31320) still runs, with its own places: each of its calls comes
 * here (tools/redesign.py, CALLS), which knows the row by Yaesu's y (row_of) and draws it at ours (rt).  Taps: row_touch and
 * arrow_touch below, in place of Yaesu's finders for this page.  Pages of another kind (frame byte 0x13B from 2) keep
 * Yaesu's ground and touch.  The amber follows T-COLOR.
 * In the light styles a lighter face is nothing to see: there what the knob is on is filled in the
 * lit key's colour, its words white, as FUNC's rows; the open category, the knob elsewhere, a tint of it and the bar. */
#include "stock.h"
#include "light.h"


#define RGB(r, g, b) ((u16)(((r) >> 3) << 11 | ((g) >> 2) << 5 | (b) >> 3))
#define BAR      0x3186          /* the stock title's background, as it asks for it */
#define TOP_BG   0x18E4          /* what we draw: the darker top bar */
#define LIT_KEY  0x4A69          /* Yaesu's lit category and row grey */
#define WELL     RGB(14, 15, 18)
#define RULE     RGB(38, 41, 47)
#define FLAT     RGB(26, 28, 32)
#define FLAT_LIT RGB(44, 47, 53)
#define EDGE     RGB(8, 8, 10)
#define SEP      RGB(60, 63, 70)
#define GREY     RGB(176, 180, 188)
extern u16 chaotic_amber;         /* T-COLOR (custom.c) */
#define WHITE    0xFFFF
#define BAR_W    5
#define SIZE     25
#define MID(cy)  ((cy) - 10)      /* a SIZE text's y for its capitals' middle at cy (Yaesu's: 46 in 28-84) */
/* Yaesu's places: how his calls are told apart */
#define CAT_X    53
#define CAT_Y0   46
#define CAT_DY   56
#define ROW_Y0   29
#define ROW_DY   75
#define ROW_X    285
#define NAME_X   302
#define VER_X    295
#define VER_Y0   47
/* ours */
#define TOP      28
#define BOT      420
#define CAT_W    280
#define CAT_TX   24
#define LIST_X   284
#define LIST_R   744
#define VAL_R    (LIST_R - 16)
#define UP_X     772              /* the scroll column's middle */
#define BACK_R   345              /* the strip: BACK to here, DEFAULT to ... */
#define DEF_R    697
#define STRIP_Y  (BOT + 1)
#define STRIP_CY 450

static u16 title[24]; static int title_n;
static u16 cat[16]; static int cat_n;
static int lit_y = -1, cat_y;         /* the lit category's key; the key of the one the title names (Yaesu's y) */

static struct { u16 name[24], val[24]; u8 nn, nv, two, sel, open; } row[5] WORKROOM;

static u16 *pixels(u32 fb) { return fb < 0x1000 ? fb_from_handle(fb) : (u16 *)fb; }
/* text on what is painted there, whose colour its edges are mixed with: draw_text never reads the screen (0x238F0) */
static __attribute__((noinline)) int put(u16 *fb, const u16 *g, int n, int size, int line, u32 c, int x, int y, int al)
{
    u32 under = pixels((u32)fb)[(y + size / 2) * SCREEN_W + (al & 4 ? x - 1 : x)];
    return draw_text(fb, g, n, size, line, c, STYLED ? under | LIT_C : under, x, y, al, 0, 1);      /* the screen's own pixel: a style's colour already */
}

static void crumb(u32 fb)
{
    static const u16 sep[] = {' ', ' ', 0x203A, ' ', ' '}, head[] = {'S', 'E', 'T', 'U', 'P'};
    u16 s[64]; int n = 0;
    for (int i = 0; i < 5; i++) s[n++] = head[i];
    if (title_n) { for (int i = 0; i < 5; i++) s[n++] = sep[i]; for (int i = 0; i < title_n; i++) s[n++] = title[i]; }
    if (cat_n)   { for (int i = 0; i < 5; i++) s[n++] = sep[i]; for (int i = 0; i < cat_n; i++) s[n++] = cat[i]; }
    fill_rect(pixels(fb), TOP_BG, 1, 0, SCREEN_W, 25);
    draw_text((u16 *)fb, s, n, 25, 25, 0xFFFF, TOP_BG, 12, 4, 1, 0, 1);
}

/* a flat key with a dark line under it (the keyboard's) */
static void key(u16 *fb, int y, int x, int w, int h)
{
    if (w < 2 || h < 2) return;
    fill_rect(fb, FLAT, y, x, w, h - 1);
    fill_rect(fb, EDGE, y + h - 1, x, w, 1);
}

#define FILL (lt_litkey(24, 48) | LIT_C)
static u32 lit_ink(u32 c) { return LIGHT ? 0xFFFF | LIT_C : c; }          /* a letter's where the knob is */

/* a piece of the panel, chosen: lighter, the amber bar on its left; a light style's, under the knob: filled */
static void chosen(u16 *fb, int y, int x, int w, int h, int knob)
{
    if (LIGHT && knob) { fill_rect(fb, FILL, y, x, w, h); return; }
    fill_rect(fb, LIGHT ? LT->mixc(lt_pane(), lt_litkey(24, 48), 7) | LIT_C : FLAT_LIT, y, x, w, h);
    fill_rect(fb, chaotic_amber, y, x, BAR_W, h);
}

static int ink(u16 c, u16 bg) { return c != bg; }

/* the last column with ink in [x0, x1), rows y0..y1 */
static int ink_end(u16 *fb, int y0, int y1, int x0, int x1, u16 bg)
{
    for (int x = x1 - 1; x >= x0; x--)
        for (int y = y0; y < y1; y++) if (ink(fb[y * SCREEN_W + x], bg)) return x + 1;
    return x0;
}
static int ink_start(u16 *fb, int y0, int y1, int x0, int x1, u16 bg)
{
    for (int x = x0; x < x1; x++)
        for (int y = y0; y < y1; y++) if (ink(fb[y * SCREEN_W + x], bg)) return x;
    return x1;
}

static int row_of(int y) { int k = (y - ROW_Y0) / ROW_DY; return k >= 0 && k < 5 ? k : -1; }
static int row_y(int k) { return ROW_Y0 + k * ROW_DY; }
static int rt(int k) { return TOP + k * (BOT - TOP) / 5; }         /* our row's top; rt(5) = the list's end */

static void row_ground(u16 *fb, int k) { fill_rect(fb, WELL, rt(k), LIST_X, LIST_R - LIST_X, rt(k + 1) - rt(k)); }

static const u8 CHEVRON[22][14] = {                              /* sixteenths of ink */
    {0,0,0,4,1,0,0,0,0,0,0,0,0,0}, {0,0,6,16,10,0,0,0,0,0,0,0,0,0},
    {0,4,16,16,16,9,0,0,0,0,0,0,0,0}, {0,0,9,16,15,16,9,0,0,0,0,0,0,0},
    {0,0,0,10,16,15,16,7,0,0,0,0,0,0}, {0,0,0,0,11,16,15,16,7,0,0,0,0,0},
    {0,0,0,0,0,12,16,15,16,6,0,0,0,0}, {0,0,0,0,0,1,12,16,16,16,6,0,0,0},
    {0,0,0,0,0,0,1,13,16,16,16,5,0,0}, {0,0,0,0,0,0,0,2,13,16,16,15,4,0},
    {0,0,0,0,0,0,0,0,1,13,16,16,13,1}, {0,0,0,0,0,0,0,0,0,12,16,16,14,1},
    {0,0,0,0,0,0,0,1,12,16,16,16,5,0}, {0,0,0,0,0,0,0,12,16,16,16,7,0,0},
    {0,0,0,0,0,0,10,16,15,16,7,0,0,0}, {0,0,0,0,0,10,16,15,16,8,0,0,0,0},
    {0,0,0,0,9,16,15,16,9,0,0,0,0,0}, {0,0,0,9,16,15,16,9,0,0,0,0,0,0},
    {0,0,8,16,15,16,10,0,0,0,0,0,0,0}, {0,4,16,16,16,10,0,0,0,0,0,0,0,0},
    {0,1,8,16,12,0,0,0,0,0,0,0,0,0}, {0,0,0,6,1,0,0,0,0,0,0,0,0,0}};
static void chevron(u16 *fb, int x, int cy, u32 a, int left)
{
    a = lt_i(a) & 0xFFFF;                          /* written straight to the screen: a light style's own */
    for (int r = 0; r < 22; r++) {
        u16 *p = fb + (cy - 11 + r) * SCREEN_W + x;
        for (int c = 0; c < 14; c++) {
            u32 k = CHEVRON[r][left ? 13 - c : c], b = p[c];
            if (!k) continue;
            u32 rb = ((a & 0xF81F) * k + (b & 0xF81F) * (16 - k)) >> 4 & 0xF81F, g = ((a & 0x07E0) * k + (b & 0x07E0) * (16 - k)) >> 4 & 0x07E0;
            p[c] = (u16)(rb | g);
        }
    }
}

/* one row's texts: one line, or two when they would touch */
static void row_text(u16 *fb, int k)
{
    int y = rt(k), cy = (y + rt(k + 1)) / 2;
    u32 nc = row[k].sel ? lit_ink(WHITE) : WHITE, vc = row[k].sel ? lit_ink(chaotic_amber) : chaotic_amber;
    if (row[k].two) {
        if (row[k].nn) put(fb, row[k].name, row[k].nn, SIZE, SIZE, nc, NAME_X, MID(cy - 15), 1);
        if (row[k].nv) put(fb, row[k].val, row[k].nv, SIZE, SIZE, vc, VAL_R, MID(cy + 16), 4);
        return;
    }
    if (row[k].nn) put(fb, row[k].name, row[k].nn, SIZE, SIZE, nc, NAME_X, MID(cy), 1);
    if (row[k].open) { chevron(fb, VAL_R - 14, cy, vc, 0); return; }
    if (!row[k].nv) return;
    u16 bg = fb[cy * SCREEN_W + LIST_X + 10];
    int ne = row[k].sel ? 0 : ink_end(fb, cy - 16, cy + 18, NAME_X, VAL_R, bg);          /* chosen: measured before */
    put(fb, row[k].val, row[k].nv, SIZE, SIZE, vc, VAL_R, MID(cy), 4);
    if (row[k].sel) return;
    if (ink_start(fb, cy - 16, cy + 18, ne + 1, VAL_R + 8, bg) - ne < 18) {                 /* they touch: two lines */
        row[k].two = 1;
        row_ground(fb, k);
        row_text(fb, k);
    }
}

/* 0x30AB4: a row's background */
void chaotic_rd_m_row(u16 *fb, u32 c, int y, int x, int w, int h)
{
    int k = row_of(y);
    if (k < 0 || x != ROW_X) { fill_rect(fb, c, y, x, w, h); return; }
    row[k].nn = row[k].nv = row[k].two = row[k].sel = row[k].open = 0;
    row_ground(fb, k);
}

/* 0x30BA0, 0x30B58: the selected row's orange frame, or its key's -> the row, chosen */
void chaotic_rd_m_sel(u16 *fb, int y, int x, int w, int h, int t, u32 c)
{
    int k = row_of(y);
    if (k < 0) return;
    row[k].sel = 1;
    chosen(fb, rt(k), LIST_X, LIST_R - LIST_X, rt(k + 1) - rt(k), 1);
    row_text(fb, k);
}

/* 0x304E8: the edit box (a row being changed) -> the row chosen, its name small above */
void chaotic_rd_m_edit(u16 *fb, u32 c, int y, int x, int w, int h)
{
    int k = row_of(y - 18);
    if (k < 0) { fill_rect(fb, c, y, x, w, h); return; }
    row[k].sel = 2;
    chosen(fb, rt(k), LIST_X, LIST_R - LIST_X, rt(k + 1) - rt(k), 1);
    if (row[k].nn) put(fb, row[k].name, row[k].nn, 21, 21, lit_ink(GREY), (LIST_X + LIST_R) / 2, rt(k) + 9, 0);
}

#define sprite ((void (*)(u16 *, int, int, const void *))IMG(0x62818))
/* 0x30528, 0x30548: its arrows (24 x 36), to the row's ends */
void chaotic_rd_m_arrow(u16 *fb, int y, int x, const void *pic)
{
    int k = row_of(y - 28);
    if (k >= 0 && LIGHT) { chevron(fb, x < 400 ? NAME_X + 5 : VAL_R - 19, rt(k) + 54, 0xFFFF | LIT_C, x < 400); return; }      /* his are dark there */
    if (k >= 0) sprite(fb, rt(k) + 36, x < 400 ? NAME_X : VAL_R - 24, pic);
}

/* 0x30BE4: Yaesu's divider after a row -> ours, the row's last line; none after an empty row or in the chosen one */
void chaotic_rd_m_rule(u16 *fb, int y, int x, int w, int t, u32 c)
{
    int k = row_of(y - 10);
    if (k >= 0 && row[k].nn && !row[k].sel) fill_rect(fb, RULE, rt(k + 1) - 1, LIST_X + 16, LIST_R - LIST_X - 32, 1);
}

/* value boxes, the edit box's frame, a ">" row's box, the arrow buttons' backgrounds, BACK's outline: none */
void chaotic_rd_m_none(void) {}

/* 0x3117C (hook_setup.S, f = the frame): the page's ground.  Yaesu's: near black, then a grey-green slab under the list, which
 * showed round every part.  Ours: each piece once, in its own tone; the categories, rows, keys fill theirs after it. */
void chaotic_rd_ground(const u8 *f)
{
    if (f[0x13B] > 1) { ((void (*)(void))IMG(0x31090))(); return; }
    u16 *fb = fb_from_handle(*(u32 *)*(u32 *)IMG(0x30E48));
    fill_rect(fb, TOP_BG, 0, 0, SCREEN_W, TOP);
    fill_rect(fb, EDGE, TOP, CAT_W, LIST_X - CAT_W, BOT - TOP);
    fill_rect(fb, WELL, TOP, LIST_X, SCREEN_W - LIST_X, BOT - TOP);
    fill_rect(fb, EDGE, BOT, 0, SCREEN_W, 1);
    fill_rect(fb, FLAT, STRIP_Y, 0, SCREEN_W, 480 - STRIP_Y);
}

/* 0x29AF8: the keyboard (MY CALL and every text entry) fills each key's face near black, then draws its outline:
 * the face machined instead (its outline goes on top, its letters on the gunmetal: finish.py) */
void chaotic_rd_kb_face(u16 *fb, u32 c, int y, int x, int w, int h)
{
    if (c != 0x0821) { fill_rect(fb, c, y, x, w, h); return; }
    key(fb, y, x, w, h);
}

/* 0x30F2C / 0x30F5C: a category (the lit one is drawn again, in 0x4A69) */
static struct { u16 g[16]; u8 n; } cat_text[7] WORKROOM;              /* each name, to draw it again in amber */
static u8 framed[7];                    /* the frame came since the key's last fill: its name, whenever drawn, in amber */
/* the frame being drawn (the mirror follows after it), its knob: 0 on the categories, 2 on the rows, 3 changing one, 1 or 4 on BACK.
 * On BACK the open category is plain, only its path stays: two keys looked chosen.  Yaesu, who had a
 * grey key and an orange frame for the two, draws every category again when this changes. */
static int on_back(void) { int k = *(volatile const u8 *)(0x606E3CD4u + 0x13E) & 15; return k == 1 || k == 4; }
static int cat_of(int y) { int k = (y - TOP) / CAT_DY; return y >= TOP && k < 7 && TOP + k * CAT_DY == y ? k : -1; }

static void cat_chosen(u16 *fb, int k, int knob)
{
    if (k) fill_rect(fb, FLAT, TOP + k * CAT_DY - 1, 16, CAT_W - 28, 1);            /* no rule over it */
    chosen(fb, TOP + k * CAT_DY, 0, CAT_W, CAT_DY, knob);
}
static void cat_name(u16 *fb, int k, u32 c)
{
    put(fb, cat_text[k].g, cat_text[k].n, SIZE, SIZE, c, CAT_TX, MID(TOP + k * CAT_DY + CAT_DY / 2), 1);
}

void chaotic_rd_m_cat(u16 *fb, u32 c, int y, int x, int w, int h)
{
    int k = cat_of(y);
    if (k < 0) { fill_rect(fb, c, y, x, w, h); return; }
    if (c == LIT_KEY) { if (!on_back()) cat_chosen(fb, k, 0); lit_y = y; return; }
    framed[k] = 0; cat_text[k].n = 0;
    fill_rect(fb, FLAT, y, 0, CAT_W, CAT_DY);
    if (lit_y == y) lit_y = -1;
}

/* 0x31060: the category under the knob, Yaesu's orange frame picture -> chosen too, its name again in amber */
void chaotic_rd_m_frame(u16 *fb, int y, int x, const void *pic)
{
    int k = cat_of(y);
    if (k < 0) { sprite(fb, y, x, pic); return; }
    cat_chosen(fb, k, 1);
    framed[k] = 1;
    if (cat_text[k].n) cat_name(fb, k, lit_ink(chaotic_amber));        /* its name came first (the knob moved); else it comes next */
}

/* ---- taps ----
 * SETUP list's touch table (image 0xC7100 points here, 9 entries searched): x, y, w, h, widget.
 * Yaesu's 8 with BACK halved; DEFAULT beside it (MAIN: main_default.py) */
const u16 chaotic_rd_menu_touch[9][5] = {
    {0, 28, 280, 56, 0x1420}, {0, 84, 280, 56, 0x1421}, {0, 140, 280, 56, 0x1422}, {0, 196, 280, 56, 0x1423},
    {0, 252, 280, 56, 0x1424}, {0, 308, 280, 56, 0x1425}, {0, 364, 280, 56, 0x1426},
    {0, 422, BACK_R, 57, 0x142D}, {BACK_R, 422, DEF_R - BACK_R, 57, 0x1438},
};
#define NO_TOUCH 0x1FF

/* 0xC6A08, for 0xC7954: the list's rows, at our places.  Yaesu's own takes no tap below y 405, and on a row that opens something only
 * its box; the whole row does now.  Scroll up is narrower than it was, so its touch runs further down (Yaesu's table has the key). */
int chaotic_rd_row_touch(int x, int y)
{
    if (y <= TOP || y >= BOT) return NO_TOUCH;
    if (x > VAL_R + 2 && x < SCREEN_W && y < 130) return 0x142E;
    if (x <= LIST_X || x >= LIST_R) return NO_TOUCH;
    int k = 4;
    while (k && y < rt(k)) k--;
    return 0x1428 + k;
}

/* 0xC6968, 0xC6988, for 0xC7878: "<" (which 1) and ">" (3) of a row being changed: its ends, over the row's height */
int chaotic_rd_arrow_touch(int x, int y, const u16 *table, int which)
{
    if (FRAME(0x13A) > 1) return ((int (*)(int, int, const u16 *, int))IMG(0xC7878))(x, y, table, which);
    int k = FRAME(0x13E) & 15;
    if ((FRAME(0x13D) & 15) != 3 || k > 4 || y < rt(k) || y >= rt(k + 1)) return NO_TOUCH;
    if (which == 1) return x > LIST_X && x < LIST_X + 130 ? 0x1430 : NO_TOUCH;
    return x > LIST_R - 130 && x < LIST_R ? 0x1431 : NO_TOUCH;
}

/* ---- the strip and the scroll column ---- */
static const u16 BACK[] = {'B', 'A', 'C', 'K'};
/* 0x30C84 / 0x30CD0 (scroll buttons), 0x30D40 (BACK, here BACK and DEFAULT), 0x30214 (VERSION's BACK) */
void chaotic_rd_m_key(u16 *fb, u32 c, int y, int x, int w, int h)
{
    static const u16 DEF[] = {'D', 'E', 'F', 'A', 'U', 'L', 'T'};
    if (y < 200) { fill_rect(fb, WELL, TOP, LIST_R, SCREEN_W - LIST_R, 92 - TOP); return; }             /* up */
    if (x > 600) { fill_rect(fb, FLAT, STRIP_Y, DEF_R + 1, SCREEN_W - DEF_R - 1, 480 - STRIP_Y); return; }   /* down */
    if (w > 700) { fill_rect(fb, FLAT, STRIP_Y, 0, SCREEN_W, 480 - STRIP_Y); return; }                   /* VERSION */
    fill_rect(fb, FLAT, STRIP_Y, 0, DEF_R, 480 - STRIP_Y);
    fill_rect(fb, SEP, STRIP_Y + 11, BACK_R, 1, 38);
    fill_rect(fb, SEP, STRIP_Y + 11, DEF_R, 1, 38);
    put(fb, DEF, 7, SIZE, SIZE, WHITE, (BACK_R + DEF_R) / 2, MID(STRIP_CY), 0);
}

/* 0x30E3C, 0x30370: the knob on BACK, Yaesu's orange frame -> chosen */
void chaotic_rd_m_backsel(u16 *fb, int y, int x, int w, int h, int t, u32 c)
{
    int r = w > 700 ? SCREEN_W : BACK_R;
    chosen(fb, STRIP_Y, 0, r, 480 - STRIP_Y, 1);
    put(fb, BACK, 4, SIZE, SIZE, lit_ink(chaotic_amber), r / 2, MID(STRIP_CY), 0);
}

/* 0x30CB0, 0x30CFC: the scroll keys' arrows (Yaesu's at 733, 55 / 438) */
void chaotic_rd_m_scroll_arrow(u16 *fb, int y, int x, const void *pic)
{
    if (y < 200) sprite(fb, y, x + UP_X - 748, pic); else sprite(fb, y + 5, x, pic);
}

/* 0x30C5C, for 0x635B0: SETUP's scroll bar, in the well's tone and without Yaesu's outline; no thumb when all of it shows */
void chaotic_rd_m_scroll(u16 *fb, int y, int x, int w, int h, int top, int count, int shown, u32 c)
{
    enum { Y0 = 92, LEN = 318 };
    fill_rect(fb, WELL, Y0, LIST_R, SCREEN_W - LIST_R, BOT - Y0);
    fill_rect(fb, RULE, Y0, UP_X - 2, 4, LEN);
    if (count <= shown) return;
    int len = LEN * shown / count, at = LEN * top / count;
    if (at > LEN - len) at = LEN - len;
    fill_rect(fb, RGB(150, 154, 164), Y0 + at, UP_X - 3, 6, len);
}

/* inside the shared scroll-bar routine 0x635B0 (every other list): its column -> a thin track, its thumb -> a thin bar */
void chaotic_rd_m_track(u16 *fb, u32 c, int y, int x, int w, int h)
{
    fill_rect(fb, 0, y, x, w, h);
    if (h > 4) fill_rect(fb, RULE, y + 2, x + w / 2 - 2, 4, h - 4);
}
void chaotic_rd_m_thumb(u16 *fb, u32 c, int y, int x, int w, int h)
{
    fill_rect(fb, RGB(150, 154, 164), y + 2 - (h <= 4 ? 2 : 0), x + w / 2 - 3, 6, h > 4 ? h - 4 : h > 0 ? h : 1);   /* never empty or negative */
}

/* 0x30954: the key on a row that opens something (APRS SETTING, MENU SAVE, DP-ID LIST ...).  Yaesu writes "DONE" on it,
 * before anything was done: a chevron instead.  Only the letters drawn change: MAIN still sends DONE, and Yaesu's code
 * still looks for it. */
int chaotic_rd_m_open(u16 *fb, const u16 *g, int n, int size, int line, u32 fg, u32 bg,
                      int x, int y, int align, int a6, int a7)
{
    int k = row_of(y);
    if (k < 0) return 0;
    row[k].open = 1;
    chevron(fb, VAL_R - 14, (rt(k) + rt(k + 1)) / 2, row[k].sel ? lit_ink(chaotic_amber) : chaotic_amber, 0);
    return 0;
}

int chaotic_rd_menu_text(u16 *fb, const u16 *g, int n, int size, int line, u32 fg, u32 bg,
                         int x, int y, int align, int a6, int a7)
{
    if (x == 400 && y == 4 && bg == BAR && align == 0) {             /* the title */
        int m = 0;
        for (int i = 0; i < n && m < 24; i++) title[m++] = g[i];
        while (m && title[m - 1] == ' ') m--;
        title_n = m; cat_n = 0;
        crumb((u32)fb);
        return 0;
    }
    int k = row_of(y - 7);
    if (k >= 0 && x == NAME_X && y == row_y(k) + 7 && align == 1 && fg == WHITE) {        /* a row's name */
        int m = 0;
        for (int i = 0; i < n && m < 24; i++) row[k].name[m++] = g[i];
        while (m && row[k].name[m - 1] == ' ') m--;
        row[k].nn = (u8)m;
        row_text(pixels((u32)fb), k);
        return 0;
    }
    k = row_of(y - 40);
    if (k >= 0 && x == 491 && y == row_y(k) + 40 && align == 0) {                        /* its value */
        int m = 0;
        for (int i = 0; i < n && m < 24; i++) row[k].val[m++] = g[i];
        while (m && row[k].val[m - 1] == ' ') m--;
        row[k].nv = (u8)m;
        u16 *p = pixels((u32)fb);
        row_ground(p, k);
        row_text(p, k);
        return 0;
    }
    k = row_of(y - 31);
    if (k >= 0 && x == 489 && y == row_y(k) + 31 && align == 0)                         /* the value being changed */
        return draw_text(fb, g, n, size, line, lit_ink(chaotic_amber), LIGHT ? FILL : bg, (LIST_X + LIST_R) / 2, rt(k) + 40, 0, a6, a7);
    if (x == VER_X && y >= VER_Y0 && (y - VER_Y0) % CAT_DY == 0) {                        /* VERSION: "MAIN    : V01-13" */
        int cy = y - VER_Y0 + TOP + CAT_DY / 2, a = 0, b, e = n;
        while (a < n && g[a] != ':') a++;
        b = a + 1;
        while (a && g[a - 1] == ' ') a--;
        while (b < n && g[b] == ' ') b++;
        while (e > b && g[e - 1] == ' ') e--;
        if (!a) return 0;
        put(fb, g, a, SIZE, SIZE, WHITE, NAME_X, MID(cy), 1);
        if (e > b) put(fb, g + b, e - b, SIZE, SIZE, GREY, SCREEN_W - 16, MID(cy), 4);
        fill_rect(pixels((u32)fb), RULE, cy + CAT_DY / 2 - 1, LIST_X + 16, SCREEN_W - LIST_X - 32, 1);
        return 0;
    }
    if (n == 4 && y == 440 && g[0] == 'B' && fg == 0xFC00)                               /* BACK; VERSION's is over the whole strip */
        return put(fb, g, 4, SIZE, SIZE, WHITE, (bg == BAR ? SCREEN_W : BACK_R) / 2, MID(STRIP_CY), 0);
    if (x != CAT_X || y < CAT_Y0 || (y - CAT_Y0) % CAT_DY || (y - CAT_Y0) / CAT_DY > 6)
        return draw_text(fb, g, n, size, line, fg, bg, x, y, align, a6, a7);
    k = (y - CAT_Y0) / CAT_DY;                                                          /* a category */
    int m = 0, lit = y - 18 == lit_y, on = framed[k] || (lit && !on_back());                                                   /* the path: the lit one only */
    for (int i = 0; i < n && m < 16; i++) cat_text[k].g[m++] = g[i];
    while (m && cat_text[k].g[m - 1] == ' ') m--;
    cat_text[k].n = (u8)m;
    if (m) cat_name(fb, k, framed[k] ? lit_ink(chaotic_amber) : on ? chaotic_amber : WHITE);
    if (m && !on && k < 6) fill_rect(pixels((u32)fb), RULE, TOP + (k + 1) * CAT_DY - 1, 16, CAT_W - 28, 1);
    if (lit) {
        for (int i = 0; i < m; i++) cat[i] = cat_text[k].g[i];
        cat_n = m; cat_y = y;
        crumb((u32)fb);
    } else if (cat_n && y == cat_y) {                                                   /* not lit any more: outlined only, or another is */
        cat_n = 0;
        crumb((u32)fb);
    }
    return 0;
}
/* 0x3015C: one of VERSION's rows: info.c, chaotic_rd_m_ver */
