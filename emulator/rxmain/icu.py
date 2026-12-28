"""RX651 ICUb (interrupt controller), enough for edge-triggered peripheral IRQs.

IR  0x87000+vec   request flag
IER 0x87200+vec/8 enable bits
IPR 0x87300+vec   priority (0 = never)
The winning request (highest IPR, then lowest vector) is handed to the core;
the core takes it when PSW.I=1 and IPR > PSW.IPL, then calls back here.
"""

IR, IER, IPR = 0x87000, 0x87200, 0x87300


class ICU:
    def __init__(self, periph, cpu):
        self.p, self.cpu = periph, cpu
        cpu.set_ack(self._ack)
        for a in range(IR, IR + 256):
            periph.write_hooks[a] = self._w_ir
        for a in range(IER, IER + 32):
            periph.write_hooks[a] = self._w_cfg
        for a in range(IPR, IPR + 256):
            periph.write_hooks[a] = self._w_cfg
        self.taken = {}
        self.pending = set()                 # vectors with IR=1
        self._cur = None

    def _w_ir(self, a, n, v):
        for i in range(n):
            bit = (v >> (8 * i)) & 1
            self.p.mem[a + i] = bit
            (self.pending.add if bit else self.pending.discard)(a + i - IR)
        self.update()

    def _w_cfg(self, a, n, v):
        for i in range(n):
            self.p.mem[a + i] = (v >> (8 * i)) & 0xFF
        self.update()

    def request(self, vec):
        self.p.mem[IR + vec] = 1
        if vec not in self.pending:
            self.pending.add(vec)
            self.update()

    def enabled(self, vec):
        return self.p.mem.get(IER + vec // 8, 0) >> (vec % 8) & 1

    def update(self):
        m = self.p.mem
        best, bl = -1, 0
        for vec in sorted(self.pending):
            if not self.enabled(vec):
                continue
            lvl = m.get(IPR + vec, 0) & 0xF
            if lvl > bl:
                best, bl = vec, lvl
        if (best, bl) != self._cur:
            self._cur = (best, bl)
            self.cpu.lib.rxc_set_irq(best, bl)

    def _ack(self, vec):
        self.p.mem[IR + vec] = 0          # edge: acceptance clears IR
        self.pending.discard(vec)
        self._cur = None                  # core dropped its request on acceptance
        self.taken[vec] = self.taken.get(vec, 0) + 1
        self.update()
