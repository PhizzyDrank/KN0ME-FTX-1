/* MODE screen: keys regrouped by family. Yaesu's table at image 0xDD814,
 * {x, y, w, h, id} per key in label order, plus the window; the painter (literal 0x3C018) and the touch
 * code (literal 0xC6D08) are pointed here instead. Ids stay with their entries: what a key sends is unchanged.
 *   VOICE     LSB  USB  AM    AM-N   AMS
 *   FM        FM   FM-N C4FM  VW
 *   CW, DATA  CW-L CW-U DATA-L DATA-U PSK
 *             RTTY-L RTTY-U D-FM D-FM-N PRESET */
#include "stock.h"
#define C(n) (105 + 120 * (n))
#define R(n) (149 + 70 * (n))
#define K(c, r, id) {C(c), R(r), 110, 50, id}
const u16 chaotic_rd_mode_keys[20][5] = {
    K(0, 0, 0x1120), K(1, 0, 0x1121), K(0, 2, 0x1122), K(1, 2, 0x1123), K(4, 0, 0x1130),   /* LSB USB CW-L CW-U AMS */
    K(2, 0, 0x1124), K(3, 0, 0x1125), K(0, 1, 0x1126), K(1, 1, 0x1127), K(2, 1, 0x1131),   /* AM AM-N FM FM-N C4FM */
    K(2, 2, 0x1128), K(3, 2, 0x1129), K(2, 3, 0x112A), K(3, 3, 0x112B), K(3, 1, 0x1132),   /* DATA-L DATA-U D-FM D-FM-N VW */
    K(0, 3, 0x112C), K(1, 3, 0x112D), K(4, 2, 0x112E), K(4, 3, 0x112F),                    /* RTTY-L RTTY-U PSK PRESET */
    {98, 105, 484, 311, 0xFF},
};
