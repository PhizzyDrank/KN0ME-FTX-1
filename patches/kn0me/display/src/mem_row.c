/* The header row after MAIN / SUB and VFO / M-ALL, in every layout: the repeater shift's sign in a box of its own, a memory channel's number,
 * its X, and its name, or the frequency while the name stands big (freq/tag.c).  All in the band tag's letters, on its line, packed; the number as bright as the key before it, the name grey as the tag, which stands
 * in its place on a channel without a name (bands.c).  Dual has no room for a name in the row: it stays over the frequency, beside RX / TXRX.
 * Until then four painters of Yaesu's: the number (0x3FA20) in a larger letter, the X at a place of its own, the name small and high at x 320, the
 * shift's square over the scope (dual) or the meter (stacked).
 * Drawn from the tag routine's one exit (0x403DC, hook_lamps.S), so in the refresh that changes it, and after Yaesu's clears there.
 * f = a frame at the slot's block, from the command byte: FRAME(k) is f[k + 1]. */
#include "stock.h"
#include "light.h"
int chaotic_tf_w(const char *s), chaotic_tf_text(u16 *fb, int x, int y, const char *s, u32 c), chaotic_strip_from(int slot);
#define NAME_GREY 0x94D4                /* the band tag's (bands.c, K_GREY) */
#define SG_W 23
#define ROW_H 22
typedef struct { short x, y, nx, X, wx, wy, end; u8 sh; char num[5], word[13]; } row_t;

static char *two(char *p, int v) { *p++ = (char)('0' + v / 10); *p++ = (char)('0' + v % 10); return p; }
static void number(char *p, int n)      /* as Yaesu says it (0x3FBD8): 001, P01L, 5-01, 01, W01 */
{
    if (n >= 1 && n <= 999) { *p++ = (char)('0' + n / 100); p = two(p, n % 100); }
    else if (n >= 5001 && n <= 5100) { int k = (n - 5000 + 1) / 2; *p++ = 'P'; p = two(p, k); *p++ = n & 1 ? 'L' : 'U'; }
    else if (n >= 10501 && n <= 10515) { *p++ = '5'; *p++ = '-'; p = two(p, n - 10500); }
    else if (n >= 10901 && n <= 10910) p = two(p, n - 10900);
    else if (n >= 10921 && n <= 10931) { *p++ = 'W'; p = two(p, n - 10920); }
    *p = 0;
}
static void row(const u8 *f, int slot, row_t *r)
{
    int ox = slot == 3 ? 400 : 0, chan = f[0xA5] << 8 | f[0xA6], s = f[0xCA] & 0xC0, x = ox + 108, n = 0;
    r->x = (short)x; r->y = slot == 9 ? 228 : 32;
    r->sh = s == 0x40 ? 1 : s == 0xC0 ? 2 : 0;
    if (r->sh) x += SG_W;
    number(r->num, chan & 0x7FFF);
    r->nx = (short)(x + 5); r->X = 0;
    if (r->num[0]) {
        x += 15 + chaotic_tf_w(r->num);
        if (chan & 0x8000) { r->X = (short)(x - 4); x += 13; }
    } else x += r->sh ? 7 : 8;
    if (f[0xA7] & 0x10) {                                       /* the name is big: the frequency here, five BCD bytes */
        for (int i = 0; i < 10; i++) {
            int v = f[0xA8 + (i >> 1)] >> (i & 1 ? 0 : 4) & 15;
            if (!n && (!v || v == 15)) continue;
            if (n && (i == 4 || i == 7)) r->word[n++] = '.';
            r->word[n++] = (char)('0' + v);
        }
    } else {
        for (int i = 0; i < 12; i++) { char c = (char)f[0xAE + 2 * i]; if (!c) break; r->word[i] = c; if (c != ' ') n = i + 1; }
    }
    r->word[n] = 0;
    int dual = slot == 2 || slot == 3;
    r->wx = (short)(dual ? ox + 52 : x); r->wy = (short)(dual ? 63 : r->y + 1);
    r->end = (short)(dual || !n ? x : x + chaotic_tf_w(r->word));
}
int chaotic_row_end(const u8 *f, int slot) { row_t r; row(f, slot, &r); return r.word[0] && slot < 2 ? r.end + 6 : r.end; }
int chaotic_row_word(const u8 *f, int slot) { row_t r; row(f, slot, &r); return r.word[0]; }

static int lum(u16 c) { int l = (c >> 11 << 3) + ((c >> 5 & 63) << 2) + ((c & 31) << 3); return LIGHT ? 744 - l : l; }     /* how much a letter: light, the dark ones */
#define PROBES 72                       /* the widest: the sign, three digits, twelve Ws */
static struct { u8 on, slot; u32 key, look; u16 ink; short y, end, wy, wend, wx, x; int n; } was[2];
static struct { int o; u16 v; } spot[2][PROBES] WORKROOM;        /* read only up to was[k].n */
static u16 brightest(const u16 *fb, int x, int y, int w, int h)
{
    u16 ink = 0; int best = -1;
    for (int j = 0; j < h; j++) for (int i = 0; i < w; i++) { u16 c = fb[(y + j) * SCREEN_W + x + i]; int b = lum(c); if (b > best) best = b, ink = c; }
    return ink;
}
/* the sign's box: the second key's (VFO, M-ALL: 55 px before it) right edge, both sides, and its ground row by row; whatever look that key has, the sign has */
static void sign(u16 *fb, const row_t *r, u16 ink)
{
    if (OPEN) {
        lt_open(fb, r->y, r->x, SG_W, ROW_H);
        lt_rule(fb, r->y + 3, r->x, ROW_H - 6); lt_rule(fb, r->y + 3, r->x + SG_W - 1, ROW_H - 6);
    } else for (int j = 0; j < ROW_H; j++) {
        u16 *q = fb + (r->y + j) * SCREEN_W + r->x;
        u16 a = q[-4], b = q[-1], g = j > 3 && lum(a) > lum(b) + 150 ? b : a;           /* the ground: a letter of M-ALL can be at -4 */
        for (int i = 0; i < SG_W; i++) q[i] = i < 2 ? q[-i] : i >= SG_W - 2 ? q[-1 + i - (SG_W - 2)] : g;
    }
    for (int k = -5; k <= 5; k++) for (int t = -1; t <= 1; t++) {      /* strokes 3 px, 11 long, centred on (11, 11) */
        fb[(r->y + 11 + t) * SCREEN_W + r->x + 11 + k] = ink;
        if (r->sh == 2) fb[(r->y + 11 + k) * SCREEN_W + r->x + 11 + t] = ink;
    }
}
static void probe(const u16 *fb, int k, int x, int y, int x1)   /* every 8 px the lowest pixel of ink at both sides: a clear over any part is seen */
{
    for (; x < x1; x += 8)
        for (int s = 0; s < 2; s++) {
            int o = 0;
            for (int i = 0; i < 8 && !o; i++) {
                int c = x + (s ? 7 - i : i);
                for (int j = 17; j > 4 && c < x1; j--) if (lum(fb[(y + j) * SCREEN_W + c]) > 200) { o = (y + j) * SCREEN_W + c; break; }
            }
            if (o && was[k].n < PROBES) { spot[k][was[k].n].o = o; spot[k][was[k].n++].v = fb[o]; }
        }
}
void chaotic_mem_row(u16 *fb, const u8 *f, int slot)
{
    int k = slot < 2 ? 0 : slot & 1, same = was[k].on && (slot < 2 ? was[k].slot < 2 : was[k].slot == slot);
    if (slot < 2) was[1].on = 0;
    row_t r; row(f, slot, &r);
    const u16 *t = fb + (r.y + 10) * SCREEN_W + r.x;
    if (!t[-4] || !t[-1]) return;                               /* no key to stand beside: Yaesu is not at it yet */
    u32 look = (u32)t[-4] ^ (u32)t[-1] << 5 ^ (u32)t[-46 - 2 * SCREEN_W] << 11 ^ (u32)t[-48] << 16, key = 2166136261u;
    for (int i = -48; i < -8; i += 3) look = look * 31 ^ t[i];   /* through the key's letters: MT greys without its ground changing */
    if (!same || look != was[k].look || !was[k].ink) { was[k].look = look; was[k].ink = brightest(fb, r.x - 50, r.y + 3, 46, ROW_H - 6); look = 0; }
    key = (key ^ r.sh) * 16777619u; key = (key ^ (u32)r.X) * 16777619u;
    for (const char *s = r.num; *s; s++) key = (key ^ (u8)*s) * 16777619u;
    key *= 16777619u;
    for (const char *s = r.word; *s; s++) key = (key ^ (u8)*s) * 16777619u;
    if (same && look && key == was[k].key) {
        int i = 0;
        while (i < was[k].n && fb[spot[k][i].o] == spot[k][i].v) i++;
        if (i == was[k].n) return;
    }
    int lamps = chaotic_strip_from(slot);
    if (same) {                                                 /* the old one off, up to our boxes; another layout: Yaesu cleared the screen */
        int e = was[k].end < lamps ? was[k].end : lamps;
        if (e > was[k].x) fill_rect(fb, 0, was[k].y, was[k].x, e - was[k].x, ROW_H);
        if (was[k].wend) fill_rect(fb, 0, was[k].wy, was[k].wx, was[k].wend - was[k].wx, ROW_H);
    }
    u16 ink = was[k].ink;
    int apart = r.wy != r.y + 1, e = r.nx, w = r.wx;
    if (r.sh) sign(fb, &r, ink);
    if (r.num[0]) e = chaotic_tf_text(fb, r.nx, r.y + 1, r.num, ink);
    if (r.X) { ((void (*)(u16 *, int, int, const void *))IMG(0x62818))(fb, r.y + 3, r.X, (const void *)IMG(0xDDB70)); e = r.X + 10; }
    if (r.word[0]) w = chaotic_tf_text(fb, r.wx, r.wy, r.word, NAME_GREY);
    was[k].on = 1; was[k].slot = (u8)slot; was[k].key = key; was[k].x = r.x; was[k].y = r.y; was[k].end = (short)(!apart && w > e ? w : e);
    was[k].wx = r.wx; was[k].wy = r.wy; was[k].wend = (short)(apart && w > r.wx ? w : 0);
    was[k].n = 0;
    probe(fb, k, r.x, r.y, was[k].end);
    if (was[k].wend) probe(fb, k, r.wx, r.wy, w);
}
