"""RX651 S12ADF: two 12-bit A/D units.  ADCSR.ADST (bit 15) starts a scan;
completion clears ADST and raises S12ADI (unit0 -> IR186, unit1 -> IR189).
Channel results read from ADDRn = base + 0x20 + 2n.  `values[(unit, ch)]`
sets what each input reads (12-bit); default mid-scale."""

class ADC:
    BASES = {0: 0x89000, 1: 0x89100}
    IRQ = {0: 186, 1: 189}

    def __init__(self, vm, conv_ns=5_000):
        self.vm, self.conv_ns = vm, conv_ns
        # The supply (unit 0, AN003; MAIN copies it at power-up, 0xFFEA19E4): 13.8 V, a radio on DC
        # Optima.  MAIN calls 13 V and up DC (0xFFF29314) and the panel shows no battery icon; the old
        # mid-scale default read 9.2 V, a nearly flat battery (an empty battery outline in the status bar).
        self.values = {}
        self.supply(13.8)
        # Unit 0, AN001: in transmit with no SPA-1 MAIN reads it as the field unit's reflected power, and mid-scale
        # lit HI-SWR on every transmission (field configuration).  0: an antenna that matches.
        self.values[(0, 1)] = 0
        self.scans = {0: 0, 1: 0}
        for u, b in self.BASES.items():
            vm.p.write_hooks[b] = (lambda a, n, v, u=u: self._w_adcsr(u, a, n, v))
            for ch in range(21):
                vm.p.read_hooks[b + 0x20 + 2 * ch] = (lambda a, n, u=u, ch=ch: self.values.get((u, ch), 0x800))

    SUPPLY = (0, 3)

    def supply(self, volts):
        """What the supply input reads.  MAIN decides DC or battery once, at power-up (below 13 V: battery,
        field configuration); set it before the first run for a battery radio (controls.booted(supply=...))."""
        self.values[self.SUPPLY] = round(volts / 0.0717647 * 16)

    def _w_adcsr(self, u, a, n, v):
        m = self.vm.p.mem
        for i in range(n):
            m[a + i] = (v >> (8 * i)) & 0xFF
        if n >= 2 and v & 0x8000 or n == 1 and False:
            self.vm.at(self.vm.now + self.conv_ns, lambda t: self._done(u))
        elif n == 1 and a == self.BASES[u] + 1 and v & 0x80:
            self.vm.at(self.vm.now + self.conv_ns, lambda t: self._done(u))

    def _done(self, u):
        b = self.BASES[u]; m = self.vm.p.mem
        m[b + 1] = m.get(b + 1, 0) & 0x7F
        self.scans[u] += 1
        self.vm.icu.request(self.IRQ[u])
