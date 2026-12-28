"""RZ/A1H GPIO ports with the FTX-1 front-panel key matrix.

Registers (n = port 0..11, 16-bit each):
  Pn   0x000+4n  output latch          PMn  0x300+4n  1 = input (reset all 1)
  PPRn 0x200+4n  pin level (read)      PMCn 0x400+4n  1 = peripheral function
  PSRn 0x100+4n, PMSRn 0x500+4n, PMCSRn 0x900+4n: 32-bit set/reset writes
  (high half = mask, low half = value) into Pn / PMn / PMCn.
Everything else reads back what was written.
Port 2 carries the S-35190A real-time clock (devices/rtc.py).

PPRn = driven level on GPIO outputs, external level on inputs.

Front-panel keys (from the scan routine at DISPLAY 0x12BCC; pin tables at
0x604D1238 rows, 0x607C01E8 columns, 0x607C0248 direct keys):
  4x4 matrix, active low: the scanned row (P8.1, P8.2, P8.7, P8.8) is driven
  LOW, the others high; columns P7.13, P7.14, P7.15, P8.0 have pull-ups and
  read 0 when a key joins them to the low row.
  Direct keys, active low with pull-ups: P8.15, P9.1, P8.13, P3.7.
`press(key)` / `release(key)` with key = ('m', row, col) or ('d', idx).
"""
from .stubs import StubDevice
from .. import addrs

ROW_PORT = 8
ROWS = [1, 2, 7, 8]                              # P8 bits
COLS = [(7, 13), (7, 14), (7, 15), (8, 0)]       # (port, bit)
DIRECT = [(8, 15), (9, 1), (8, 13), (3, 7)]      # (port, bit)
PULLUPS = {1: 1 << 3}                            # P1.3 = touch PENIRQ (active low)
for _p, _b in COLS + DIRECT:
    PULLUPS[_p] = PULLUPS.get(_p, 0) | (1 << _b)


class Port(StubDevice):
    def __init__(self):
        super().__init__("port", addrs.PORT_BASE, 0x1000)
        self.regs = {}
        self.pressed = set()          # ('m', row, col) / ('d', idx)
        self.level = dict(PULLUPS)    # port -> external input level bits
        from .rtc import S35190A
        self.rtc = S35190A(self)
        self.native = None            # NativePort once the bus maps the page natively

    def native_map(self, uc, page):
        """Map this page with the C model (native/blockctr.c); False if unavailable."""
        import os
        if os.environ.get('FTX1_NATIVE_PORT') == '0':      # A/B runs against the Python model
            return False
        try:
            from ..native import NativePort, PortLevels
            nat = NativePort(self, page)
            nat._attach(uc)
        except Exception:
            return False
        self.native = nat
        self.level = PortLevels(nat)
        nat.set_keys(self.pressed)
        return True

    def _r(self, off):
        if self.native is not None:
            return self.native.ctx.regs[off]
        if 0x300 <= off < 0x330:      # PMn reset = all inputs
            return self.regs.get(off, 0xFFFF)
        return self.regs.get(off, 0)

    def _driven(self, n):
        out = ~self._r(0x300 + 4 * n) & ~self._r(0x400 + 4 * n) & 0xFFFF
        return out, self._r(4 * n) & out

    def pin_levels(self, n):
        out, drv = self._driven(n)
        ext = self.level.get(n, 0)
        if n == 2:
            ext = (ext & ~0x2) | (self.rtc.sio_level() << 1)
        if self.pressed:
            rout, rdrv = self._driven(ROW_PORT)
            for key in self.pressed:
                if key[0] == 'd':
                    port, bit = DIRECT[key[1]]
                    if port == n:
                        ext &= ~(1 << bit)
                else:
                    rbit = ROWS[key[1]]
                    port, bit = COLS[key[2]]
                    if port == n and rout >> rbit & 1 and not rdrv >> rbit & 1:
                        ext &= ~(1 << bit)             # row driven low -> column low
        return (drv | (ext & ~out)) & 0xFFFF

    def read(self, off, size):
        if self.native is not None:
            return self.native.read(off, size)
        if 0x200 <= off < 0x230 and off % 4 == 0:
            return self.pin_levels((off - 0x200) // 4)
        v = self._r(off & ~1)
        return v >> 8 if off & 1 else v & ((1 << (8 * size)) - 1)

    SETRESET = {0x100: 0x000, 0x500: 0x300, 0x900: 0x400}      # PSR->P, PMSR->PM, PMCSR->PMC

    def write(self, off, value, size):
        if self.native is not None:
            return self.native.write(off, value, size)
        base = off & ~0xFF
        if base in self.SETRESET and size == 4:
            tgt = self.SETRESET[base] + (off & 0xFF)
            mask = value >> 16
            self.regs[tgt] = (self._r(tgt) & ~mask | value & mask) & 0xFFFF
            self.regs[off] = value
            off = tgt
        else:
            if size == 1:
                cur = self._r(off & ~1)
                sh = 8 * (off & 1)
                value = (cur & ~(0xFF << sh)) | ((value & 0xFF) << sh)
                off &= ~1
            self.regs[off] = value & 0xFFFF
        if off in (0x008, 0x308):                                  # P2 latch / direction
            self.rtc.update(self._r(0x008), bool(self._r(0x308) & 0x2))

    def press(self, key):
        self.pressed.add(tuple(key))
        if self.native is not None:
            self.native.set_keys(self.pressed)

    def release(self, key=None):
        if key is None:
            self.pressed.clear()
        else:
            self.pressed.discard(tuple(key))
        if self.native is not None:
            self.native.set_keys(self.pressed)
