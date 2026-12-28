"""Stand-in for the receive signal the IF DSP would measure.

Without the IF DSP (NXP RT685) MAIN computes a constant S-meter value of 255,
so both needles sat at full scale.  MAIN's meter routine (0xFFF28A99, about
80 times a second) stores one byte per receiver:

    0x318DE/DF SWR a/b   0x318E0 VDD   0x318E1 ID   0x318E2 ALC
    0x318E3/E4 Po (two ranges)   0x318E5 COMP   0x318E6 TEMP
    0x318E7  VFO block 0 S-meter (0..255) -> state frame byte 0xCE  (left meter)
    0x318E8  VFO block 1 S-meter          -> state frame byte 0x11A (right meter)

This module lets MAIN compute as usual, then replaces those bytes with a
modelled receiver/transmitter right after each store (the S-meters always;
the TX/supply readings too, since without the RF board they read nonsense:
Po and ALC 255 while receiving, VDD 0).  `tx` switches the model to
transmit (the emulator has no PA, so MOX alone changes nothing here);
`fixed` pins any byte to a constant for tests.  MAIN's own code then builds and
sends its state frames to the panel exactly as it would on the radio
(~14 per second while the needle moves).

The model is a function of radio time only, so runs stay deterministic.
Cost: the 4 KiB page holding the bytes goes through Python (~30 % slower MAIN).
"""
import math

METER = (0x318E7, 0x318E8)
PAGE = 0x31000


def _noise(t, seed):
    """Deterministic smooth noise in [-1, 1] from time (seconds)."""
    s = 0.0
    for k, (f, w) in enumerate(((0.7, 0.5), (2.3, 0.3), (7.1, 0.2))):
        s += w * math.sin(t * f * 2 * math.pi + seed * 1.7 + k * 2.1)
    return s


class Receiver:
    """Noise floor plus an optional carrier that fades.  Levels are raw meter
    units (0..255); about 30 sits near S1, 255 is the end of the scale."""

    def __init__(self, floor=28.0, jitter=6.0, carrier=0.0, fade=0.0, fade_hz=0.15, seed=0):
        self.floor, self.jitter, self.carrier = floor, jitter, carrier
        self.fade, self.fade_hz, self.seed = fade, fade_hz, seed

    def level(self, t):
        v = self.floor + self.jitter * _noise(t, self.seed)
        if self.carrier:
            v = max(v, self.carrier + self.fade * math.sin(2 * math.pi * self.fade_hz * t + self.seed))
        return max(0, min(255, int(round(v))))


BLOCK = 0x318DE                      # .. 0x318E8, 11 bytes
NAMES = ('SWR', 'SWR2', 'VDD', 'ID', 'ALC', 'PO', 'PO2', 'COMP', 'TEMP', 'S0', 'S1')


class Signals:
    def __init__(self, vm, main=None, sub=None):
        self.vm = vm
        self.rx = [main or Receiver(floor=40, carrier=120, fade=45, seed=1),   # block 0
                   sub or Receiver(floor=24, seed=2)]                          # block 1
        self.tx = False
        self.fixed = {}                     # name -> raw byte
        self.undo = None

    def __getstate__(self):                  # the page watch does not survive a snapshot
        d = dict(self.__dict__); d['undo'] = None
        return d

    def enable(self):
        if self.undo is None:
            self.undo = self.vm.cpu.watch(PAGE, None, self._on_write)
        return self

    def disable(self):
        if self.undo is not None:
            self.undo()
            self.undo = None

    def values(self, t):
        """Raw meter bytes, by name, at radio time t (seconds)."""
        n = lambda seed: _noise(t, seed)
        v = {'S0': self.rx[0].level(t), 'S1': self.rx[1].level(t),
             'VDD': 203 + int(1.5 * n(7)), 'TEMP': 150 - int(t / 20) % 20}
        if self.tx:                                     # SSB-ish: syllabic Po, ALC tracks it
            env = max(0.0, 0.55 + 0.45 * n(11))
            v.update(PO=int(40 + 150 * env), PO2=int(20 + 75 * env), SWR=int(14 + 3 * n(12)),
                     ALC=int(30 + 110 * env), COMP=int(30 + 90 * env), ID=int(120 + 60 * env))
        else:
            v.update(PO=0, PO2=0, SWR=0, ALC=0, COMP=0, ID=52 + int(2 * n(13)))
        v['SWR2'] = v['SWR']
        v.update(self.fixed)
        return {k: max(0, min(255, int(x))) for k, x in v.items()}

    def amp(self, t):
        """The SPA-1's own readings (spa1.py), raw: PO, SWR, VDD, ID, TEMP.
        On the 100 W scales PO 181 = 100 W and ID 141 = 15 A.  `fixed` pins
        them as AMP_PO, AMP_SWR, AMP_VDD, AMP_ID, AMP_TEMP."""
        n = lambda seed: _noise(t, seed)
        po = cur = swr = 0
        if self.tx:
            env = max(0.0, 0.55 + 0.45 * n(11))          # follows the voice like the field unit's
            po, cur, swr = 55 + 126 * env, 50 + 95 * env, 14 + 3 * n(14)
        v = dict(PO=po, SWR=swr, VDD=210 - (4 if self.tx else 0) + 1.5 * n(15), ID=cur, TEMP=120 + int(t / 25) % 15)
        return tuple(max(0, min(255, int(self.fixed.get('AMP_' + k, x)))) for k, x in v.items())

    def _on_write(self, a, n, v):
        end = BLOCK + len(NAMES)
        if a >= end or a + n <= BLOCK:
            return
        # any store into the block refreshes all of it (MAIN only stores the
        # TX readings while its PA reports, which never happens here)
        buf = self.vm.cpu._watched[PAGE][0]
        vals = self.values(self.vm.now / 1e9)
        for i, name in enumerate(NAMES):
            buf[BLOCK + i - PAGE] = vals[name]
