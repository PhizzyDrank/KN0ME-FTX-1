"""RX651 SCIg/SCIh asynchronous mode (enough for byte UARTs).

Regs (+off): SMR 0, BRR 1, SCR 2, TDR 3, SSR 4, RDR 5, SCMR 6, SEMR 7.
SCR: TIE 0x80, RIE 0x40, TE 0x20, RE 0x10, TEIE 0x04.
SSR: TDRE 0x80, RDRF 0x40, ORER 0x20, FER 0x10, PER 0x08, TEND 0x04.
"""
SCI_BASES = {ch: 0x8A000 + 0x20 * ch for ch in range(10)}
VEC = {0: (58, 59), 1: (60, 61), 2: (62, 63), 3: (80, 81), 4: (82, 83), 5: (84, 85),
       6: (86, 87), 7: (98, 99), 8: (100, 101), 9: (102, 103)}
# Transmit end (TEI) of SCI0-7 shares group interrupt BL0: flag bit 2*ch in
# GRPBL0, enable bit in GENBL0, one vector for all.  MAIN waits for it after
# every message on SCI2 (the SPA-1 line).
GRPBL0, GENBL0, BL0 = 0x87630, 0x87670, 110


class SCI:
    def __init__(self, vm, ch, pclk=60e6):
        self.vm, self.ch, self.base, self.pclk = vm, ch, SCI_BASES[ch], pclk
        self.rxi, self.txi = VEC[ch]
        p = vm.p
        p.mem[self.base + 4] = 0x84                        # TDRE | TEND
        p.write_hooks[self.base + 3] = self._w_tdr
        p.write_hooks[self.base + 2] = self._w_scr
        p.write_hooks[self.base + 4] = self._w_ssr
        p.read_hooks[self.base + 5] = self._r_rdr
        self.tx = bytearray()
        self.rxq = []
        self.busy_until = 0
        self.on_tx = None                                  # fn(byte)

    @property
    def m(self):
        return self.vm.p.mem

    def byte_ns(self):
        brr = self.m.get(self.base + 1, 0xFF)
        semr = self.m.get(self.base + 7, 0)
        # RX651 HW manual: B = PCLK / (64 * 2^(2n-1) * (N+1)), i.e. 32 * 4^n,
        # halved by SEMR.ABCS (bit 4) and again by SEMR.BGDM (bit 6)
        div = 32
        if semr & 0x10:
            div //= 2                                       # ABCS
        if semr & 0x40:
            div //= 2                                       # BGDM
        n = self.m.get(self.base, 0) & 3
        baud = self.pclk / (div * (4 ** n) * (brr + 1))
        return 1e9 * 11 / baud * 2 if False else 1e9 * 10 / baud

    def _w_scr(self, a, n, v):
        old = self.m.get(a, 0); self.m[a] = v & 0xFF
        self._tei()
        if (v & 0xA0) == 0xA0 and (old & 0xA0) != 0xA0 and self.m[self.base + 4] & 0x80:
            self.vm.icu.request(self.txi)                  # TIE+TE with empty TDR

    def _tei(self):
        """TEI is a level: TEIE set and the transmitter idle."""
        if self.ch > 7:
            return
        m, bit = self.m, 2 * self.ch
        a, k = GRPBL0 + bit // 8, 1 << bit % 8
        if m.get(self.base + 2, 0) & 0x04 and m.get(self.base + 4, 0) & 0x04:
            if not m.get(a, 0) & k:
                m[a] = m.get(a, 0) | k
                if m.get(GENBL0 + bit // 8, 0) & k:
                    self.vm.icu.request(BL0)
        elif m.get(a, 0) & k:
            m[a] = m[a] & ~k

    def _w_ssr(self, a, n, v):
        cur = self.m.get(a, 0)
        self.m[a] = cur & (v | 0x84 | 0x40) & ~0x38 | (cur & ~0x38 & 0xC4) if False else (cur & ~(0x38 & ~v))

    def _w_tdr(self, a, n, v):
        b = v & 0xFF
        self.tx.append(b)
        if self.on_tx:
            self.on_tx(b)
        m = self.m
        m[self.base + 4] = m.get(self.base + 4, 0) & ~0x84    # TDR full, not idle
        self._tei()
        t = max(self.vm.now, self.busy_until) + self.byte_ns()
        self.busy_until = t
        self.vm.at(t, self._tx_done)

    def _tx_done(self, t):
        m = self.m
        m[self.base + 4] = m.get(self.base + 4, 0) | 0x84
        if m.get(self.base + 2, 0) & 0xA0 == 0xA0:
            self.vm.icu.request(self.txi)
        self._tei()

    def receive(self, data):
        t = max(self.vm.now, getattr(self, 'rx_free', 0))
        for b in data:
            t += self.byte_ns()
            self.vm.at(t, lambda tt, b=b: self._rx_byte(b))
        self.rx_free = t

    def _rx_byte(self, b):
        m = self.m
        if not m.get(self.base + 2, 0) & 0x10:             # RE off: dropped
            return
        self.rxq.append(b)
        m[self.base + 4] = m.get(self.base + 4, 0) | 0x40
        if m.get(self.base + 2, 0) & 0x40:
            self.vm.icu.request(self.rxi)

    def _r_rdr(self, a, n):
        if self.rxq:
            v = self.rxq.pop(0)
        else:
            v = 0
        if not self.rxq:
            self.m[self.base + 4] = self.m.get(self.base + 4, 0) & ~0x40
        elif self.m.get(self.base + 2, 0) & 0x40:
            # More bytes than interrupts: a block copy (smovf) is one step of our core, up to 94 us, and three bytes can come in at its
            # end.  The chip takes interrupts in the middle of it.  Without this MAIN read three bytes late for ever: a dead panel
            self.vm.icu.request(self.rxi)
        return v
