"""XPT7603 resistive touch controller on RIIC2 (I2C address 0x48), as the
DISPLAY touch task drives it (task loop 0x5108..0x53E4, SQ9PD V35 offsets):

  PENIRQ = P1.3 (IRQ3, GIC ID 35), active low, pulled up.  The IRQ3 ISR
  (0x4FE8) wakes the task, which reads four conversions through
  0x4DF8(cmd):  write 0x90 <cmd>, then read 0x91 -> 2 bytes, 12-bit value
  = b0 << 4 | b1 >> 4.  Commands: 0xC4 X, 0xD4 Y, 0xE4 Z1, 0xF4 Z2.
  Firmware calibration:  x = 800*(X-200)/3710,  y = 480 - 480*(Y-290)/3360.
  Touch resistance from Z1/Z2 (0x4EF0) must be 0 < R < 1300 or it resamples.
  After a touch it polls P1.3 every 1 ms until the pen lifts, then reports
  pen-up (0x41F8): press and release are separate events, no drag.
  Watchdog task 0x5400 (woken when the touch task starts) suspends the
  touch task unless the RIIC2 TXI counter 0x607C065E moves within 100 ms,
  so the model raises TXI after each byte written while ICIER.TIE is set.
"""
from .stubs import RIICMinimal

ADDR_W, ADDR_R = 0x90, 0x91
PEN_PORT, PEN_BIT = 1, 3
PEN_IRQ = 3
Z1, Z2 = 0x800, 0x880                    # light, valid press
RXI_ID = 0xCE                            # INTRIICRI2 (ISR 0x20B70 -> 0x20728: flag 0x607C0652)
TXI_ID = 0xCF                            # INTRIICTI2 (ISR 0x20B78 -> 0x20768:
                                         # flag 0x607C0656, counter 0x607C065E)
PLAIN = (0x00, 0x08, 0x0C, 0x10, 0x14, 0x18, 0x1C, 0x34, 0x38)   # read back as written


def raw_for(x, y):
    X = 200 + round(x * 3710 / 800)
    Y = 290 + round((480 - y) * 3360 / 480)
    return {0xC4: X, 0xD4: Y, 0xE4: Z1, 0xF4: Z2}


class XPT7603(RIICMinimal):
    def __init__(self, base):
        super().__init__("riic2", base, 0x400)
        self.pos = None                  # (x, y) while the pen is down
        self.cmd = 0
        self.expect_cmd = False
        self.rxq = []
        self.bbsy = False
        self.log = []

    def write(self, off, value, size):
        self.writes[off] = value
        if off == 0x04:                  # ICCR2: ST sets BBSY, SP clears it
            if value & 0x02 or value & 0x04:
                self.bbsy = True
            if value & 0x08:
                self.bbsy = False
            return
        if off != 0x3C:                  # ICDRT
            return
        b = value & 0xFF
        if self.writes.get(0x1C, 0) & 0x80 and self.bus is not None:   # ICIER.TIE
            self.bus.by_name["gic"].pend(TXI_ID)           # TDRE again: TXI
        if b == ADDR_W:
            self.expect_cmd = True
        elif b == ADDR_R:
            v = raw_for(*self.pos).get(self.cmd, 0) if self.pos else 0
            self.rxq = [ADDR_R, (v >> 4) & 0xFF, (v << 4) & 0xF0]   # dummy, hi, lo
            self.log.append((self.cmd, v))
        elif self.expect_cmd:
            self.cmd = b
            self.expect_cmd = False

    def read(self, off, size):
        if off == 0x40:                  # ICDRR: reading starts the next byte
            v = self.rxq.pop(0) if self.rxq else 0
            if self.rxq and self.writes.get(0x1C, 0) & 0x20 and self.bus is not None:
                self.bus.by_name["gic"].pend(RXI_ID)       # ICIER.RIE: RDRF -> RXI
            return v
        if off == 0x04:
            return 0xA0 if self.bbsy else 0     # BBSY | MST
        if off in PLAIN:
            return self.writes.get(off, 0)
        return super().read(off, size)
