/* KN0ME-FTX-1: METER STYLE and the meter touch gestures (SQ9PD V5).
 *
 *   tap a meter         YAESU: the stock TX meter dialog (MAIN opens it)
 *                       ICOM:  cycles the peak mode (1 s hold / hold / off)
 *   long-press a meter  the next picture, as soon as the press has lasted
 *                       LONG_TICKS: YAESU needle, then the bars' looks
 *                       (look.h), then the needle again; held on, one more
 *                       step every STEP_TICKS
 *
 * The stock code reports a meter press to MAIN at touch-down (widget 0x1010
 * single, 0x1060 / 0x1070 dual and stacked) and the release at pen-up; MAIN
 * opens the dialog.  To tell a tap from a long press the press report is
 * held back (chaotic_send_filter drops it).  At the release: a long press
 * drops the release too; an ICOM tap drops it and cycles the peak mode; a
 * YAESU tap replays the held press (chaotic_send_raw) and lets the release
 * through, so MAIN sees an ordinary tap, just at lift-off.
 * While a VFO transmits the stock code reports no meter touches at all;
 * then the pen-down flag ends the gesture (chaotic_style_sync polls it).
 * Only with MAIN's KN0ME meter block present: otherwise meter touches
 * are left entirely to the stock code.
 *
 * Remembered in the RTC's free register (S-35190A command 111), a spare
 * byte neither Yaesu's firmware nor SQ9PD V5 uses, on the RTC's backup
 * supply: 0b11kkkpps, s = style (1 ICOM, 0 YAESU), pp = peak mode (0 1 s
 * hold, 1 hold until tap, 2 off), kkk = look (0 with the needle); anything else (blank chip) = the build
 * defaults.  RTC traffic happens only from the drawing task
 * (chaotic_style_sync), never from the touch path. */
#include "stock.h"
#include "look.h"

#define RTC_FREE_W 0x70          /* write1() ORs in the 6: wire byte 0x76 */
#define RTC_FREE_R 0xF6
#define STEP_TICKS 100           /* held on past the long press: one step a second */
#define SAVED()   (0xC0 | (chaotic_look << 3) | (chaotic_peak_mode << 1) | (chaotic_meter_style & 1))
#define MODES     3              /* peak modes */
#define LONG_TICKS 70            /* 0.7 s in 10 ms kernel ticks */

extern volatile u8 chaotic_meter_style, chaotic_peak_mode;
int chaotic_icom_active(void);
int chaotic_block_present(void);
int chaotic_meter_hit(int x, int y);
int chaotic_any_tx(void);
void chaotic_send_raw(int press, int widget, int r2);

extern u8 chaotic_dv_look;                       /* panel.inc */
int chaotic_dv_widget(int id);
void chaotic_dv_next(void);
int chaotic_dv_code(void);                       /* what to tell MAIN after a hold */
void chaotic_fl_lift(void);                      /* func_list.c */
static u8 loaded, pending_save, dv_on, dv_new, main_said, pmg_said;
extern u8 chaotic_pmg_meters;
static u32 dv_t;                                 /* the panel is held: its next step */
#define REPORTED (*(volatile const u8 *)0x607C078Cu) /* 0x232E0's own: MAIN has a press whose release has not gone */
#define W_LOOK 0x14C5                            /* to MAIN: the look, 0-3 as SETUP names them; the picture 0-2, 4 on */
__attribute__((noinline)) static void tell(int k) { chaotic_send_raw(1, W_LOOK + k, 0); chaotic_send_raw(0, W_LOOK + k, 0); }
static void tell_look(void) { tell(chaotic_meter_style ? chaotic_look > 1 ? 3 : chaotic_look + 1 : 0); }

/* the meter gesture in progress */
static volatile u8 mt_on, mt_long, mt_report, mt_tx;
static volatile u32 mt_t0;
static volatile int mt_id, mt_r2;

static void save_soon(void) { pending_save = 1; loaded = 1; }   /* a change wins over a not-yet-read RTC */
static void next_peak_mode(void)
{
    chaotic_peak_mode = (u8)((chaotic_peak_mode + 1) % MODES);
    save_soon();
}
static u32 mt_step;
/* needle -> look 0 -> ... -> last look -> needle */
static void next_picture(void)
{
    int n = chaotic_meter_style ? chaotic_look + 1 : 0;      /* the look to show; LOOKS: the needle */
    mt_step = TICK;
    if (n == 2 || n == 3) n = 4;                          /* TILES, PASSBAND: deleted */
    if (n >= LOOKS) { chaotic_meter_style = 0; n = 0; }
    else chaotic_meter_style = 1;
    chaotic_look = (u8)n;
    save_soon(); tell_look();
}

static int rtc_free_get(void)
{
    u8 b = 0;
    mtx_lock(RTC_MUTEX, -1);
    RTC_PORT = RTC_CS_ON;
    rtc_delay(1);
    rtc_send(RTC_FREE_R);
    rtc_read(&b, 1);
    rtc_delay(1);
    RTC_PORT = RTC_CS_OFF;
    mtx_unlock(RTC_MUTEX);
    return b;
}

/* From the meter drawing (every meter call, ~30 per second per slot, in
 * both styles): load once, save when asked, and time the meter gesture. */
void chaotic_style_sync(void)
{
    if (!loaded) {
        int v = rtc_free_get();
        if ((v & 0xC0) == 0xC0 && (v >> 3 & 7) < LOOKS && (v >> 1 & 3) < MODES) {
            chaotic_look = (u8)((v >> 3 & 7) == 2 || (v >> 3 & 7) == 3 ? 4 : v >> 3 & 7);   /* TILES, PASSBAND saved: DIGITS */
            chaotic_meter_style = v & 1;
            chaotic_peak_mode = v >> 1 & 3;
        }
        loaded = 1;
    }
    if (METER_BLOCK() && (FRAME(0x85) | 0x40) != main_said) {      /* SETUP's METER LOOK and C4FM PICTURE: MAIN keeps them (make_main_boxes.py, LOOKS) */
        int v = main_said = FRAME(0x85) | 0x40, k = v & 3;         /* bit 6 is AMMETER's (rd_status.c), always 1 here: the first one is always new */
        if (v & 0x80) {
            if (v & 0x30) chaotic_dv_look = (u8)((v >> 4 & 3) - 1);      /* 0: DV METER off */
            chaotic_meter_style = k > 0;
            chaotic_look = (u8)(k == 3 ? 4 : k == 2);
            save_soon();
        } else if (PEN_DOWN || REPORTED) main_said = 0;      /* a finger on something: MAIN would lose its lift (one report at a time). Next tick */
        else tell_look();                              /* nothing chosen yet: the look of an older build stays */
    }
    if (pmg_said != chaotic_pmg_meters) {                /* LOOK turned on the PMG page, which has no meter block: its own bits (make_main_pmg.py) */
        int k = pmg_said = chaotic_pmg_meters;
        if (FRAME(0) == 4) { chaotic_meter_style = k > 0; chaotic_look = (u8)(k == 5 ? 4 : k == 4); save_soon(); }
    }
    if (mt_on && (mt_report || mt_tx)) {
        if (!mt_long && TICK - mt_t0 >= LONG_TICKS) {    /* long press: step now, not at lift-off */
            mt_long = 1;
            next_picture();
        } else if (mt_long && PEN_DOWN && TICK - mt_step >= STEP_TICKS)
            next_picture();
        if (!PEN_DOWN && !mt_report) {                   /* transmitting: no release report comes */
            if (!mt_long && chaotic_icom_active())
                next_peak_mode();
            mt_on = 0;
        }
    }
    chaotic_fl_lift();
    if (!PEN_DOWN) dv_on = 0;
    else if (dv_on && (int)(TICK - dv_t) >= 0) { chaotic_dv_next(); dv_t = TICK + STEP_TICKS; dv_new = 1; }
    if (pending_save) {
        pending_save = 0;
        rtc_write1(RTC_FREE_W, SAVED());
    }
}

/* from the touch-down entry; 0: the stock touch code still runs, 1: FUNC's list took it */
int chaotic_fl_touch(int x, int y);
int chaotic_pmg_touch(int x, int y);
extern u8 chaotic_pmg_took;
extern u32 chaotic_pen_up;
int chaotic_fl_send(int press, int widget, int r2);
int chaotic_touch(int x, int y)
{
    mt_on = 0; chaotic_pmg_took = 0; chaotic_pen_up = TICK;
    if (chaotic_fl_touch(x, y)) return 1;                /* FUNC's list (func_list.c) */
    if (chaotic_pmg_touch(x, y)) return 1;               /* the PMG page (pmg.c) */
    if (!chaotic_block_present() || !chaotic_meter_hit(x, y))
        return 0;
    mt_t0 = TICK;
    mt_long = mt_report = 0;
    mt_tx = (u8)chaotic_any_tx();
    mt_on = 1;
    return 0;
}

/* from the stock "report touch to MAIN" entry (image 0x232E0: r0 = 1 press,
 * 0 release, r1 = widget, r2 = value); 1 = drop it */
#define IS_METER(id) ((id) == 0x1010 || (id) == 0x1060 || (id) == 0x1070)
int chaotic_send_filter(int press, int id, int r2)
{
    if (chaotic_fl_send(press, id, r2)) return 1;
    if (!press && dv_new && !mt_on) {                              /* after the lift: MAIN takes one touch at a time */
        dv_new = 0; chaotic_send_raw(0, id, r2); tell(chaotic_dv_code()); return 1;
    }
    dv_on = (u8)(press && chaotic_dv_widget(id)); dv_t = TICK + LONG_TICKS;      /* only timed, MAIN hears it too: a tap there closes the BAND window */
    if (!mt_on || !IS_METER(id))
        return 0;
    if (press) {                                         /* hold it until we know tap or long press */
        mt_report = 1;
        mt_id = id;
        mt_r2 = r2;
        return 1;
    }
    mt_on = 0;
    if (!mt_long && TICK - mt_t0 >= LONG_TICKS) {        /* reached the threshold between polls */
        mt_long = 1;
        next_picture();
    }
    if (mt_long)
        return 1;
    if (chaotic_icom_active()) {
        next_peak_mode();
        return 1;
    }
    if (mt_report)
        chaotic_send_raw(1, mt_id, mt_r2);              /* YAESU tap: the stock dialog, at lift-off */
    return 0;
}
