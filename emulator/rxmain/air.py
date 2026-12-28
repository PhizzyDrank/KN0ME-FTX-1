"""What the IF DSP tells MAIN about the signal it hears, on MAIN's side.  The
stations themselves are in emulator/stations.py; without one nothing here runs.

Three ways, as on the radio:

  S-meters    signals.py's receivers get the level (S0 = SUB, S1 = MAIN).
  SCI9        the DSP's status frames, 460800 baud, parsed at 0xFFEC23DF:
                F0, length (2, low first), status (20), type, payload, sum of the payload
              status 0/1 level, 2/3 the squelch's noise, 10/11 bit 0 "Fusion in
              sync"; 13 the AGC's gain (ours, dv/dsp/glue.c agc_hook), the receivers in turn; the first of each pair is the receiver MAIN keeps at
              0x1646B (1 = MAIN, 0 = SUB), the second the other one.
              type 0x31 (that receiver) or 0x41 (the other): a Fusion frame's
              header (FICH, 6 bytes) and its 60 bytes of call signs.
  SCI4        registers 0x0D51-60: what our DV DECODER hears, and Fusion (dspsim.py).

MAIN does the rest itself: BUSY, mute, the caller's name, the decoder's line.
The emulated radio has no squelch calibration (the factory's); without it the
squelch never closes, so a plausible one is put in while a station is on.
"""
from signals import Receiver

PERIOD_NS = 20_000_000
CAL, CAL_WITH = 5201 + 43, (200, 200, 60) * 2       # SUB, MAIN
PATH_A = 91243
MODES = {1: (1,), 2: (2,), 3: (3,), 4: (4,), 5: range(6)}      # what is heard -> DV DECODER's own number; 5 = AUTO hears all; Fusion always
AGC_FLOOR, AGC_TOP = -201.5, -131.5                 # dB full scale before the AGC: the band's noise, where the gain is not down at all, and a station's 0 dB.
                                                    # Laid out by a real radio: -13 dBm on the S-meter, or more, had the gain 93 dB down, so 0 is near -106 dBm
LOCK_FRAMES = 12                                    # a decoder needs a moment: 0.24 s


class Air:
    def __init__(self, vm, dsp):
        self.vm, self.dsp, self.on = vm, dsp, False
        self.k, self.ticking, self.tail = 0, False, 0
        self.gain, self.hold = [0., 0.], [0, 0]     # dB the AGC has the gain down, MAIN and SUB; ms since the last pull
        self.heard = [0, 0]                         # frames each receiver's decoder has been listening

    def set(self, st):
        """st: None (no station) or dict(level=, noise=, fusion=, dv=), each a (MAIN, SUB) pair, and caller=."""
        if st is None:
            return self.stop()
        self.st = st
        lib = self.vm.cpu.lib
        sig = getattr(self.vm, '_signals', None)
        if not self.on:
            self.on = True
            self.cal = [lib.rxc_read8(CAL + i) for i in range(6)]
            for i, x in enumerate(CAL_WITH):
                lib.rxc_write8(CAL + i, x)
            self.rx = sig and list(sig.rx)
            if not self.ticking:
                self.ticking = True
                self.vm.at(self.vm.now + PERIOD_NS, self._tick)
        if sig:
            m, s = st['level']
            sig.rx[:] = [Receiver(floor=s, jitter=3, seed=2), Receiver(floor=m, jitter=3, seed=1)]

    def stop(self):
        if not self.on:
            return
        self.on, self.tail = False, 3               # MAIN reads a frame when the next one comes
        for i, x in enumerate(self.cal):
            self.vm.cpu.lib.rxc_write8(CAL + i, x)
        sig = getattr(self.vm, '_signals', None)
        if sig and self.rx:
            sig.rx[:] = self.rx
        for k in (0, 1):
            self._report(k, None)

    def _frame(self, status, kind=0, payload=b''):
        n = len(payload)
        self.vm.sci[9].receive(bytes([0xF0, n & 255, n >> 8]) + bytes(status) + bytes([kind]) + payload
                               + bytes([sum(payload) & 255]))

    def _report(self, k, dv):
        """The decoder's registers, receiver k (0 MAIN, 1 SUB)."""
        regs, at = self.dsp[0].regs, 0x0D51 + 0x1000 * k
        if dv is None:
            for i in range(16):
                regs[at + i] = 0
            return
        code, called, caller, distance, columns = dv
        for i, x in ((0, code), (1, called & 0xFFFF), (2, called >> 16), (5, 0x8000 | distance), (14, caller & 0xFFFF), (15, caller >> 16)):
            regs[at + i] = x
        for i in range(8):
            regs[at + 6 + i] = sum(columns[4 * i + j] << 4 * j for j in range(4))

    def _agc(self, k):
        """Byte 13 for receiver k: down at once, 20 ms of hold, then 40 dB in register 0x66's ms; full gain 115.5 dB, 74 fixed before it, target -12."""
        reg = lambda r: self.dsp[0].regs.get(r + 0x1000 * k)
        rf = (255 - ((reg(0x67) or 255) & 255)) / 2
        db = self.st.get('raw', (-99, -99))[k]
        want = max(0, 115.5 - rf - (-12 - 74 - max(AGC_FLOOR, AGC_TOP + db)))
        self.hold[k] += 20
        if want >= self.gain[k]:
            self.gain[k], self.hold[k] = want, 0
        elif self.hold[k] > 20:
            self.gain[k] = max(want, self.gain[k] - 20 * 40 / (reg(0x66) or 1000))
        return k << 7 | min(126, int((rf + (self.gain[k] if reg(0x62) != 0 else 0)) / 1.5 + .5)) + 1

    def _tick(self, t):
        if not self.on:                             # as before the first station: nothing measured
            self._frame(bytes(20))
            self.tail -= 1
            self.ticking = self.tail > 0
            if self.ticking:
                self.vm.at(t + PERIOD_NS, self._tick)
            return
        st, self.k = self.st, self.k + 1
        a = 1 - self.vm.cpu.lib.rxc_read8(PATH_A)   # 0: MAIN comes first in the pairs
        b = [0] * 20
        fusion = None
        for i, k in enumerate((a, 1 - a)):
            b[i], b[2 + i], b[10 + i] = st['level'][k], st['noise'][k], int(st['fusion'][k])
            if st['fusion'][k]:
                fusion = i if fusion is None else fusion
        regs = self.dsp[0].regs
        for k in (0, 1):
            dv = st['dv'][k]
            told = regs.get(0x0D50 + 0x1000 * k, regs.get(0x0D50, 0))
            mode = told & 15 if told >> 8 == 0xD5 else 0
            ok = dv is not None and (mode == 5 or mode in MODES[dv[0] >> 13])
            self.heard[k] = self.heard[k] + 1 if ok else 0
            self._report(k, dv if self.heard[k] > LOCK_FRAMES else None)
        agc = self._agc(0), self._agc(1)
        b[13] = agc[self.k & 1]
        kind, payload = 0, b''
        if fusion is not None and self.k % 5 == 0:  # a Fusion frame is 100 ms
            n = self.k // 5 % 8
            rpt, net = st.get('via', (b'', False))       # a repeater's call sign; over the internet
            fich = 1 << 30 | 1 << 28 | min(n, 6) << 19 | 6 << 16 | bool(rpt) << 11 | bool(net) << 10 | 3 << 8     # communication, frame n of 6, voice wide
            kind = 0x41 if fusion else 0x31
            payload = fich.to_bytes(4, 'big') + b'\0\0' + b'ALL'.ljust(10) + st['caller'].ljust(10)[:10] + rpt.ljust(10)[:10] + b' ' * 10 + st.get('spare', b'').ljust(20)[:20] + b'\0\0'       # spare: the four last fields, five characters each (make_main_c4fm_glyph.py)
        self._frame(b, kind, payload)
        self.vm.at(t + PERIOD_NS, self._tick)


def attach(vm, dsp, st):
    air = getattr(vm, '_air', None)
    if air is None:
        if st is None:
            return
        air = vm._air = Air(vm, dsp)
    air.set(st)
