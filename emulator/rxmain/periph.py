"""RX651 peripheral models for the MAIN board, built up as the firmware asks.

Unmodelled registers behave as plain memory (read back what was written,
reset value 0 unless listed in RESET).  `SPECIAL` entries override reads.
"""
import collections

RESET = {
    0x80032: 0x01,      # MOSCCR: main osc stopped
    0x80033: 0x01,      # SOSCCR: sub osc stopped
    0x8002A: 0x01,      # PLLCR2: PLL stopped
    0x80036: 0x01,      # HOCOCR: HOCO stopped
    0x80035: 0x01,      # ILOCOCR: IWDT LOCO stopped
}


class Periph:
    def __init__(self, cpu):
        self.cpu = cpu
        self.mem = dict(RESET)
        self.reads = collections.Counter()
        self.writes = collections.Counter()
        self.last = collections.deque(maxlen=64)
        self.read_hooks = {0x8003C: self._oscovfsr}
        # GPIO inputs: pins with the internal pull-up on read 1 unless
        # something pulls them low (`low` = {(port, bit)}).  `forced` sets
        # explicit levels (for pins without pull-ups).
        self.low = set()
        self.forced = {}
        for n in range(23):
            self.read_hooks[0x8C040 + n] = (lambda a, sz, n=n: self._pidr(n))
        self.write_hooks = {}

    def _pidr(self, n):
        v = self.mem.get(0x8C0C0 + n, 0)                 # PCR: pulled-up pins idle high
        v |= self.mem.get(0x8C020 + n, 0) & self.mem.get(0x8C000 + n, 0)   # outputs read back
        for (port, bit), lvl in self.forced.items():
            if port == n:
                v = v | (1 << bit) if lvl else v & ~(1 << bit)
        for port, bit in self.low:
            if port == n:
                v &= ~(1 << bit)
        return v

    def _oscovfsr(self, a, n):
        """OSCOVFSR follows the oscillator stop bits: stable once running."""
        m = self.mem
        return ((not m.get(0x80032, 1) & 1) << 0 | (not m.get(0x80033, 1) & 1) << 1 |
                (not m.get(0x8002A, 1) & 1) << 2 | (not m.get(0x80036, 1) & 1) << 3 |
                (not m.get(0x80035, 1) & 1) << 4)

    def _watched(self, a):
        w = getattr(self.cpu, '_watched', None)
        return w.get(a & ~0xFFF) if w else None

    def read(self, a, n):
        w = self._watched(a)
        if w:
            buf, rd, _ = w
            v = int.from_bytes(bytes(buf[(a & 0xFFF) + i] for i in range(n)), 'little')
            if rd: rd(a, n, v)
            return v
        self.reads[a] += 1
        h = self.read_hooks.get(a)
        if h:
            v = h(a, n)
        else:
            v = 0
            for i in range(n):
                v |= self.mem.get(a + i, 0) << (8 * i)
        self.last.append(('R', a, n, v))
        return v

    def write(self, a, n, v):
        w = self._watched(a)
        if w:
            buf, _, wr = w
            for i in range(n): buf[(a & 0xFFF) + i] = (v >> (8 * i)) & 0xFF
            if wr: wr(a, n, v)
            return
        self.writes[a] += 1
        self.last.append(('W', a, n, v))
        h = self.write_hooks.get(a)
        if h:
            h(a, n, v)
            return
        for i in range(n):
            self.mem[a + i] = (v >> (8 * i)) & 0xFF
