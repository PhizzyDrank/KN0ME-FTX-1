/* ---- VISUALIZER: the received audio as BARS, LINE, MIRROR, WAVE or FILTER, one choice for every mode
 * (tools/dev/make_main_visual.py).  Where Yaesu draws a filter (SSB, CW, AM, data) his outline, notch and contour stay
 * and the audio is drawn inside it, on his layer, by chaotic_vis_trace.  FM and C4FM have no filter: there it is one wide key of the ATT row,
 * in the panel's place and with its hands (panel.inc), on the still layer, drawing only what moved. */
#define VS_X 450
#define VS_W 336
#define VS_FOOT 205
#define VS_MID 181
#define VS_INK ((const u16 *)IMG(0xD90C0))       /* A-COLOR's shades by row, 44 (freq/af.c) */
#define VS_LIVE() (FRAME(0xC9) & 1)
enum { V_OFF, V_BARS, V_LINE, V_MIRROR, V_WAVE, V_FILTER };
u8 chaotic_vis LVAR = V_FILTER;
static u8 vs_said LVAR = 255, vs_h[200] LVAR, vs_a[VS_W] LVAR, vs_b[VS_W] LVAR;
static u16 vs_tab[3][64] LVAR;      /* a row's colour above the picture, in it, under it */
static u32 vs_key LVAR;
static u8 vs_rx LVAR, vs_none LVAR; static short vs_x LVAR;

LCODE static int vis_flat(void) { int m = FRAME(0xA2) & 0x1F; return m == 6 || m == 7 || m == 10 || m == 11 || m >= 15; }      /* modes without a filter picture */
LCODE static void vis_sync(void)                         /* MAIN's choice; one made here by a hold stands until MAIN has another */
{
    int v = (FRAME(0x86) >> 6 & 3) | (FRAME(0x87) >> 7) << 2;
    if (v > V_FILTER) v = V_FILTER;
    if (v != vs_said) vs_said = chaotic_vis = (u8)v;
}
LCODE static u32 vis_colours(void) { return (VS_INK[0] | (u32)VS_INK[30] << 16) ^ lt_i(0xFFFF) * 0x101u ^ pn_f(180) * 0x4001u; }
LCODE static void vis_wave(u8 *o)                        /* Yaesu's oscilloscope's list: 391 pairs, 0-59 */
{
    if (VS_LIVE()) ((void (*)(u32, int, u8 *))IMG(0xC05B8))(0x6092478Cu, 0, o);
    else for (int i = 0; i < 782; i++) o[i] = 30;
}
LCODE static void vis_col(u16 *fb, int x, int w, int i, int a, int b)      /* column i is from row a to b now: only the rows that change */
{
    int pa = vs_a[i], pb = vs_b[i];
    if (a == pa && b == pb) return;
    vs_a[i] = (u8)a; vs_b[i] = (u8)b;
    for (int y = a < pa ? a : pa, e = b > pb ? b : pb; y < e; y++) {
        u16 c = vs_tab[y < a ? 0 : y < b ? 1 : 2][y - PN_TOP], *q = fb + y * SCREEN_W + x;
        for (int k = 0; k < w; k++) q[k] = c;
    }
}
LCODE static void vis_begin(u16 *fb, int v)              /* the key is empty: what does not move, and the colours */
{
    u32 ln = lt_i(0xFFFF);
    int base = v == V_MIRROR || v == V_WAVE ? VS_MID : VS_FOOT;
    for (int i = 0; i < VS_W; i++) vs_a[i] = vs_b[i] = (u8)base;
    for (int i = 0; i < 64; i++) {
        int r = i + PN_TOP - (VS_FOOT - 44);
        u32 g = pn_f(PN_TOP + i), own = VS_INK[r < 0 ? 0 : r > 43 ? 43 : r];
        vs_tab[0][i] = (u16)g;
        vs_tab[1][i] = (u16)(v == V_LINE ? VS_INK[0] : v == V_MIRROR ? VS_INK[14] : v == V_WAVE ? VS_INK[11] : own);
        vs_tab[2][i] = v == V_LINE ? pn_mix(g, VS_INK[22], 72) : (u16)g;
        if (v == V_WAVE && i == VS_MID - PN_TOP) vs_tab[0][i] = vs_tab[2][i] = pn_mix(g, ln, 115);
    }
    if (v == V_BARS || v == V_LINE || v == V_FILTER) pn_fill(fb, (int)(ln | LIT_C), VS_X, VS_FOOT, VS_W, 2);
    if (v == V_WAVE) pn_fill(fb, vs_tab[0][VS_MID - PN_TOP] | (int)LIT_C, VS_X, VS_MID, VS_W, 1);
}
static int vis_most(const u8 *h, int a, int b) { int m = 0; if (b <= a) b = a + 1; for (; a < b; a++) if (h[a] > m) m = h[a]; return m; }
LCODE static void vis_panel(u16 *fb, int v, int full)    /* every UI tick, FM and C4FM */
{
    if (VS_LIVE()) ((void (*)(int, u8 *))IMG(0x23278))(FRAME(0xA3) >> 7, vs_h);
    else for (int i = 0; i < 200; i++) vs_h[i] = 0;
    if (full) vis_begin(fb, v);
    if (v == V_BARS) for (int i = 0; i < 48; i++) { int h = vis_most(vs_h, i * 200 / 48, (i + 1) * 200 / 48) * 6 / 5; vis_col(fb, VS_X + 7 * i, 5, i, VS_FOOT - h, VS_FOOT); }
    else if (v == V_MIRROR) for (int i = 0; i < 67; i++) { int h = vis_most(vs_h, i * 200 / 67, (i + 1) * 200 / 67) * 169 >> 8; if (!h) h = 1; vis_col(fb, VS_X + 5 * i, 3, i, VS_MID - h, VS_MID + h); }
    else if (v == V_FILTER) for (int i = 0; i < VS_W; i++) {      /* edge to edge, no outline: OFF has Yaesu's; 200 values on 336 columns: a slope from one to the next, not steps */
        u32 s = (u32)i * (199 * 256) / (VS_W - 1), n = s >> 8, f = s & 255;
        f = f <= 76 ? 0 : f >= 180 ? 256 : f;                    /* the column nearest to a value has its very height: no peak gets shorter */
        int h = (int)(((vs_h[n] * (256 - f) + (n < 199 ? vs_h[n + 1] * f : 0)) * 6 + 640) / 1280);
        vis_col(fb, VS_X + i, 1, i, VS_FOOT - h, VS_FOOT);
    }
    else if (v == V_LINE) {
        int sum = 0, was = -1;
        #define VS_AT(i) ({ int p_ = (i) < 0 ? 0 : (i) > VS_W - 1 ? VS_W - 1 : (i), s_ = p_ * 38928 >> 8, n_ = s_ >> 8; vs_h[n_] * (256 - (s_ & 255)) + (n_ < 199 ? vs_h[n_ + 1] : 0) * (s_ & 255); })
        for (int i = -3; i < 3; i++) sum += VS_AT(i);
        for (int i = 0; i < VS_W; i++) {
            sum += VS_AT(i + 3);
            int y = VS_FOOT - 2 - (int)((u32)(sum >> 6) * 187246u >> 22), a = was < 0 || y < was ? y : was, b = (was > y ? was : y) + 2;
            was = y; sum -= VS_AT(i - 3);
            vis_col(fb, VS_X + i, 1, i, a, b);
        }
    } else {
        u8 o[782]; int was = VS_MID;
        vis_wave(o);
        for (int i = 0; i < VS_W; i++) {
            const u8 *t = o + 2 * (i * 391 / VS_W);
            int a = t[0] < t[1] ? t[0] : t[1], b = t[0] < t[1] ? t[1] : t[0], y;
            a = VS_MID + (a - 30) * 4 / 5; b = VS_MID + (b - 30) * 4 / 5; y = (a + b) / 2;
            if (a > was) a = was; else if (b < was) b = was;
            was = y; vis_col(fb, VS_X + i, 1, i, a, b + 2);
        }
    }
}

/* Inside Yaesu's filter (fast.c, chaotic_filter_trace): v = the heights, 0 to `rows`; d = the first pixel; every step-th height; only where nothing is
 * yet, so that his outline, notch and contour stay on top.  0: drawn as Yaesu does, filled (FILTER, OFF; BARS are thin columns by custom.c). */
LCODE int chaotic_vis_trace(const u8 *v, u16 *d, int w, int rows, const u16 *c, int step)
{
    int k = chaotic_vis, m = rows / 2;
    #define PUT(q, col) do { u16 *q_ = (q); if (!*q_) *q_ = (u16)(col); } while (0)
    if (vs_none) return 1;                               /* a wide key is there */
    if (k <= V_BARS || k >= V_FILTER || rows != 44) return 0;
    /* between his two slopes: the outermost pixels of the middle row, in his window (dual: clear of the box's frame) */
    int lo = step == 2 ? PN_AT[2 + vs_rx].x + 1 : 440, hi = step == 2 ? lo + 112 : 796, L = 0, R = w;
    const u16 *mid = d + m * SCREEN_W - vs_x;
    while (lo < hi && !mid[lo]) lo++;
    while (hi > lo && !mid[hi - 1]) hi--;
    if (hi - lo > 6) { L = lo + 2 - vs_x; R = hi - 2 - vs_x; if (L < 0) L = 0; if (R > w) R = w; }
    else if (step == 2 && R > 97) R = 97;                 /* no filter there (FM): clear of the frame */
    if (R - L < 4) return 1;
    if (k == V_LINE) {
        u16 f = pn_mix(pn_f(180), c[m], 72); int was = -1;
        for (int i = L; i < R; i++) {
            int n = i * step, h = (v[n > 0 ? n - 1 : 0] + 2 * v[n] + v[n < 199 ? n + 1 : n] + 2) / 4, y = rows - h;
            if (!h) { was = -1; continue; }
            if (y > rows - 2) y = rows - 2;
            int a = was < 0 || y < was ? y : was, b = (was > y ? was : y) + 2;
            was = y;
            for (int r = a; r < rows; r++) PUT(d + r * SCREEN_W + i, r < b ? c[0] : f);
        }
    } else if (k == V_MIRROR) {
        for (int i = 0; i + 3 <= w; i += 5) {
            int e = (i + 5) * step, h = vis_most(v, i * step, e > 200 ? 200 : e) / 2;
            for (int r = m - h; r < m + h; r++) for (int j = i < L ? L : i; j < i + 3 && j < R; j++) PUT(d + r * SCREEN_W + j, c[14]);
        }
    } else {                                             /* one wave comes for both receivers: at the one in focus */
        if (step == 2 && FRAME(0) == 2 && vs_rx == FRAME(0x21) >> 7) return 1;
        u8 o[782]; int l = L + 5, r = R - 5;
        if (r - l < 4) return 1;
        vis_wave(o);
        for (int i = l, was = m; i < r; i++) {
            const u8 *t = o + 2 * ((i - l) * 391 / (r - l));
            int a = t[0] < t[1] ? t[0] : t[1], b = t[0] < t[1] ? t[1] : t[0], y;
            a = m + (a - 30) * 2 / 3; b = m + (b - 30) * 2 / 3; y = (a + b) / 2;
            if (a > was) a = was; else if (b < was) b = was;
            was = y;
            for (int j = a < 0 ? 0 : a; j < b + 2 && j < rows; j++) PUT(d + j * SCREEN_W + i, c[11]);
        }
    }
    return 1;
}
LCODE void chaotic_vis_forget(int x, int none)           /* before the trace: where it starts, and whether there is one */
{
    vs_x = (short)x; vs_none = (u8)none; vs_rx = (u8)(FRAME(0) == 2 && x > 440);
}
