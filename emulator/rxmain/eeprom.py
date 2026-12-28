"""MAIN's settings EEPROM: 128 KB on a bit-banged SPI line.

Port E: bit 0 chip select, bit 5 clock, bit 6 data to the chip, bit 7 data from it.  Commands 1 (status), 2 (write,
256-byte pages), 3 (read), 5 (read status), 6 (write enable).  Not fitted unless `fit()` is called: without it MAIN
reads 0xFF everywhere, and starts from its factory settings, as every test expects."""
PODR, PIDR = 0x8C02E, 0x8C04E
SIZE = 0x20000


class EEPROM:
    def __init__(self, data=b''):
        self.mem = bytearray(data.ljust(SIZE, b'\xFF'))
        self.podr = 0xFF
        self.enabled = False
        self.written = 0                                          # bytes, for the tests
        self._select()

    def _select(self):
        self.bits = self.nbits = 0                                # the byte coming in
        self.cmd = None
        self.addr = self.count = 0
        self.out = 0xFF
        self.outbits = 0                                          # bits of `out` still to show
        self.page = []

    def fit(self, periph):
        periph.write_hooks[PODR] = self.write
        periph.read_hooks[PODR] = lambda a, n: self.podr
        old = periph.read_hooks[PIDR]
        periph.read_hooks[PIDR] = lambda a, n: old(a, n) & 0x7F | self.level << 7
        return self

    level = 1

    def write(self, a, n, v):
        was, self.podr = self.podr, v & 0xFF
        if v & 1:
            if not was & 1:
                self._deselect()
            return
        if was & 1:
            self._select()
        if v & 0x20 and not was & 0x20:                           # rising: take a bit, show the next of ours
            self.bits = self.bits << 1 & 0xFF | v >> 6 & 1
            self.nbits += 1
            self.level = self.out >> 7
            self.out = self.out << 1 & 0xFF
            if self.nbits == 8:
                self.nbits = 0
                self._byte(self.bits)

    def _byte(self, b):
        self.out = 0xFF
        if self.cmd is None:
            self.cmd = b
            if b == 5:
                self.out = 2 * self.enabled
            elif b == 6:
                self.enabled = True
        elif self.cmd in (2, 3) and self.count < 3:
            self.addr = self.addr << 8 | b
            self.count += 1
        elif self.cmd == 2:
            self.page.append(b)
        elif self.cmd == 3:
            self.addr += 1
        if self.cmd == 3 and self.count == 3:
            self.out = self.mem[self.addr % SIZE]

    def _deselect(self):
        if self.cmd == 2 and self.enabled:
            base = self.addr & ~0xFF
            for i, b in enumerate(self.page):
                self.mem[(base | self.addr + i & 0xFF) % SIZE] = b
            self.written += len(self.page)
        if self.cmd in (1, 2):
            self.enabled = False
