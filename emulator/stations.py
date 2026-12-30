"""A station on the air for the emulated radio: SSB, CW, AM, FM, FT8, C4FM, DMR, NXDN or P25.

    Radio.station('dmr')      # on the frequency in focus
    Radio.station(None)       # off the air: the made-up band of scope_feed.py again

The station stays on its frequency.  What the radio makes of it follows from
where each receiver is tuned, its mode and its filter, read from the last state
frame MAIN sent the display:

  scope          its spectrum at its place, as wide as the real thing
  S-meter        the part of it that comes through the filter
  audio windows  what the demodulator would give: voice, a tone, or noise
  squelch, Fusion caller, DV DECODER    rxmain/air.py, on MAIN's side

Time is radio time and nothing is random between runs.  There is no sound.
"""
import math

import numpy as np

KINDS = {                      # button; sideband or width on the air, Hz from its frequency; the mode to hear it in
    'ssb': ('SSB', None, 'USB or LSB'),
    'cw': ('CW', (-40, 40), 'CW'),
    'am': ('AM', (-4000, 4000), 'AM'),
    'fm': ('FM', (-6000, 6000), 'FM'),
    'ft8': ('FT8', (300, 2700), 'USB or DATA-U'),
    'c4fm': ('C4FM', (-5000, 5000), 'C4FM'),
    'dmr': ('DMR', (-4500, 4500), 'C4FM'),
    'nxdn48': ('NXDN 4800', (-2200, 2200), 'C4FM'),
    'nxdn96': ('NXDN 9600', (-4500, 4500), 'C4FM'),
    'p25': ('P25', (-4500, 4500), 'C4FM'),
}
CALLER = b'N0CALL'
# what the decoder reports: how << 13 | slot, colour code, RAN or NAC; called; caller
DV = {'dmr': (1 << 13 | 2 << 4 | 1, 3100, 3101234), 'nxdn48': (2 << 13 | 1, 1000, 1201),
      'nxdn96': (3 << 13 | 1, 1000, 1201), 'p25': (4 << 13 | 0x293, 10100, 3101234),
      'c4fm': (5 << 13, 0, 0)}
LEVELS = '0012520000025200002520000025210 '                          # the four symbol levels, a strong signal
FT8 = [(420, .7), (735, 1.), (980, .45), (1310, .8), (1622, .6), (2040, .9), (2395, .5)]      # audio Hz, strength
MORSE = dict(C='-.-.', Q='--.-', D='-..', E='.', N='-.', A='.-', L='.-..', K='-.-') | {'0': '-----'}

FRAME, SIZE = 0x60935BB4, 0x130                                      # DISPLAY's copy of MAIN's last state frame
SPANS = (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000)                   # kHz
LSB, USB = (0, 8, 12), (1, 9, 13, 14)                                # mode codes, the RTTY and data ones with them
CW = {2: -1, 3: 1}
AM, FM, DIGITAL = (4, 5), (6, 7, 10, 11), (0x11, 0x12)
W, SHOWN = 850, 800                                                  # scope samples a receiver; those on screen, the span
NBINS, AF_HZ, DMA_AUDIO, AUDIO_INT = 199, 20.0, 0x100, 45            # audio windows: samples a receiver, Hz each (from the
                                                                     # filter's picture: 3000 and 9000 Hz are 150 and 450 wide)


def _keying():
    out = []
    for word in 'CQ CQ DE N0CALL N0CALL K'.split():
        for c in word:
            for s in MORSE[c]:
                out += [1] * (1 if s == '.' else 3) + [0]
            out += [0] * 2
        out += [0] * 4
    return out + [0] * 25


KEYING, DIT = _keying(), 0.06                                        # 20 words a minute


def voice(t):
    """Loudness of somebody talking, 0 to 1: syllables, words, a breath every few seconds."""
    if t % 6.5 > 5.4:
        return 0.0
    return max(0.0, min(1.0, 0.55 + 0.35 * math.sin(2 * math.pi * 3.1 * t + 1.5 * math.sin(1.7 * t))
                        + 0.25 * math.sin(2 * math.pi * 0.73 * t)))


def speech(t):
    """The voice's partials now: Hz and strength."""
    v = voice(t)
    if v <= 0:
        return np.zeros(0), np.zeros(0)
    pitch = 125 + 18 * math.sin(1.9 * t)
    f = pitch * np.arange(2, 23)
    f1, f2 = 520 + 190 * math.sin(5.3 * t), 1500 + 520 * math.sin(3.7 * t + 1)
    a = np.exp(-((f - f1) / 170) ** 2) + .55 * np.exp(-((f - f2) / 260) ** 2) + .25 * np.exp(-((f - 2500) / 220) ** 2) + .04
    return f, v * a


def microphone(t, gain):
    """The audio block while the IF DSP sends the microphone (FUNC's MIC TEST): somebody talking into it, in the DSP's own scale (spectrum 252 - height,
    wave 126 at rest).  gain: MIC GAIN, 0 to 100; what a step is worth is made up."""
    f, a = speech(t)
    loud = 10 ** ((gain - 50) / 60) if gain else 0
    bins, up = (np.arange(200) - 4) * AF_HZ, np.zeros(200)
    for x, y in zip(f, a * loud):
        up = np.maximum(up, (190 + 60 * math.log10(max(y, 1e-3))) * np.exp(-((bins - x) / 24) ** 2 / 2))
    wave = np.zeros(200)
    for i, (x, y) in enumerate(zip(f, a)):
        wave += y * np.sin(2 * math.pi * x * (t + np.arange(200) * 50e-6) + i)
    wave = np.abs(wave) / 6 * 60 * loud
    pairs = np.stack([126 - wave, 126 + wave], 1).ravel()
    spec = np.tile(np.clip(252 - up, 2, 250).astype(np.uint8), 2)
    return b'\1\0\0\0' + spec[4:].tobytes() + np.clip(pairs, 2, 250).astype(np.uint8).tobytes()


class Receiver:
    def __init__(self, hz=0, mode=0, width=3000, shift=0, open_=False, centre=0):
        self.hz, self.mode, self.width, self.shift, self.open, self.centre = hz, mode, width or 16000, shift, open_, centre

    def passband(self):
        """Lowest and highest Hz from the dial that come through."""
        w, m = self.width, self.mode
        if m in USB or m in LSB:
            lo, hi = max(0, 1500 + self.shift - w / 2), 1500 + self.shift + w / 2
            return (lo, hi) if m in USB else (-hi, -lo)
        mid = CW.get(m, 0) * self.shift
        return mid - w / 2, mid + w / 2

    def audio_hz(self, off):
        """Audio frequency of what sits `off` Hz from the dial."""
        if self.mode in CW:
            return 700 + CW[self.mode] * off
        return -off if self.mode in LSB else off if self.mode in USB else np.abs(off)


class Stations:
    def __init__(self, radio):
        self.r = radio
        self.kind, self.hz, self.sent = None, 0, None
        self.via = (b'', False)                                      # C4FM: the repeater's call sign it comes through, over the internet
        self.rx, self.span, self.focus, self.tx = [Receiver(), Receiver()], 100000, 0, False
        self.heard, self.deaf = [False, False], 0                    # DV DECODER's report in the frame; ticks without one

    def set(self, kind):
        if kind is not None and kind not in KINDS:
            raise ValueError(kind)
        self.look()
        self.kind = kind
        if kind is None:
            self.sent = None
            self.r._air(None)
            return
        self.hz, self.deaf = self.rx[self.focus].hz, 0

    # ---- what the radio is doing --------------------------------------------
    def look(self):
        m = bytes(self.r.disp.core.uc.mem_read(FRAME, SIZE))
        f = m[1:]
        if m[0] == 0x43 or f[0] not in (0, 2, 3):                    # another kind of frame, or the PMG page
            return
        be = lambda i, n, signed=False: int.from_bytes(f[i:i + n], 'big', signed=signed)
        focus, rx, red = f[0x21] >> 7, [], False
        for k in (0, 1):
            b = 0x4C * ((1 - k) if f[0] else k ^ focus)              # side by side and stacked: SUB first
            digits = f[0xA7 + b:0xAC + b].hex()
            if not digits.isdigit():
                return
            red |= f[0xA6 + b] & 7 == 2 and f[0xCD + b] & 7 != 7     # transmitting (stock.h, chaotic_any_tx)
            rx.append(Receiver(int(digits), f[0xA2 + b] & 0x1F, be(0xD3 + b, 2), be(0xD9 + b, 2, True),
                               bool(f[0x1E] >> (4 if k == 0 else 0) & 0xF), int(digits)))
        self.rx, self.focus, self.tx = rx, focus, red
        self.heard = [f[0x7B] == 0xC5 and any(f[0x8A + 6 * k:0x8C + 6 * k]) for k in (0, 1)]       # our block
        self.span = 1000 * SPANS[min(f[5], 9)]
        fixed = f[2] >> 2 & 3
        centre = be(0x15, 4) + self.span // 2 if fixed else be(9, 4)
        if abs(centre - rx[focus].hz) <= self.span:                  # else the frame is of a moment between two
            rx[focus].centre = centre

    def lsb(self):
        return self.hz < 10_000_000 and not 5_300_000 < self.hz < 5_500_000

    def band(self):
        if self.kind == 'ssb':
            return (-2700, -300) if self.lsb() else (300, 2700)
        return KINDS[self.kind][1]

    def strength(self, t):
        """What it sends now, 0 to 1."""
        if self.kind == 'ssb':
            return voice(t)
        if self.kind == 'cw':
            return KEYING[int(t / DIT) % len(KEYING)]
        if self.kind == 'ft8':
            return float(0.5 < t % 15 < 13.14)
        return 1.0

    def through(self, rx):
        """Share of it that comes through a receiver's filter, 0 to 1."""
        lo, hi = self.band()
        off = self.hz - rx.hz
        a, b = rx.passband()
        part = max(0.0, min(hi + off, b) - max(lo + off, a)) / (hi - lo)
        if self.kind == 'am':                                        # most of it is the carrier
            part = .7 * (a <= off <= b) + .3 * part
        return part

    # ---- what MAIN is told --------------------------------------------------
    def state(self, t):
        level, noise, fusion, dv, raw = [], [], [], [], []
        for rx in self.rx:
            part = 0 if self.tx else self.through(rx)
            s = self.strength(t)
            raw.append(round(10 * math.log10(part * s), 1) if part * s > 1e-4 else -99)      # for the AGC: no hold
            if self.kind in ('ssb', 'cw'):                           # the AGC holds the needle between words
                s = max(self.strength(t - .06 * i) * (1 - i / 14) for i in range(12))
            db = 10 * math.log10(part * s) if part * s > 1e-4 else -99
            level.append(max(26, int(160 + 1.9 * db)))
            wide = rx.mode in FM or rx.mode in DIGITAL
            near = wide and part > .6 and s > 0
            noise.append(5 if near else 250)
            good = near and abs(self.hz - rx.hz) <= 1500
            fusion.append(bool(good and self.kind == 'c4fm' and rx.mode in DIGITAL))
            dv.append(self.report(t) if good and self.kind in DV and rx.mode in DIGITAL else None)
        return dict(level=tuple(level), noise=tuple(noise), fusion=tuple(fusion), dv=tuple(dv), raw=tuple(raw), caller=CALLER, via=self.via)

    def report(self, t):
        n = int(t / 2)                                               # the histogram breathes a little
        cols = [int(c) if c != ' ' else 0 for c in LEVELS]
        tall = [(3 * c + (c > 0) * ((i * 7 + n * 5) % 3 - 1)) for i, c in enumerate(cols)]
        return (*DV[self.kind], 42 + n * 3 % 9, tuple(max(0, min(15, x)) for x in tall))

    # ---- what the display is sent -------------------------------------------
    def scope(self, rng, t, k):
        """One receiver's trace, `W` bytes: the distance down from the top."""
        rx, span = self.rx[k], self.span
        step = span / SHOWN
        f = rx.centre + (np.arange(W) - W / 2) * step - self.hz       # Hz from the station
        noise = np.array([rng.random() for _ in range(W)])
        up = 2 + 4 * noise
        s = 0 if self.tx else self.strength(t)
        if s:
            peak = lambda at, a, w=0: a * np.exp(-((f - at) / math.hypot(w, .9 * step)) ** 2 / 2)
            edge = lambda x: 1 / (1 + np.exp(np.clip(-x / max(120, .6 * step), -50, 50)))
            block = lambda lo, hi, a: a * edge(f - lo) * edge(hi - f)
            kind, rough = self.kind, .72 + .28 * noise
            if kind in ('ssb', 'am'):
                h, a = speech(t)
                sides = (-1, 1) if kind == 'am' else (-1,) if self.lsb() else (1,)
                for side in sides:
                    if step > 400:                                   # too wide to tell the partials
                        up = np.maximum(up, peak(side * 900, 30 * s, 500) if kind == 'ssb' else 0)
                    else:
                        for x, y in zip(h, a):
                            up = np.maximum(up, peak(side * x, 44 + 22 * math.log10(max(y, .02)) - (12 if kind == 'am' else 0), 15))
                if kind == 'am':
                    up = np.maximum(up, peak(0, 44, 15))
            elif kind == 'cw':
                up = np.maximum(up, peak(0, 42, 12))
            elif kind == 'ft8':
                for x, y in FT8:
                    up = np.maximum(up, peak(x + 6.25 * (int(t / .16) * 5 % 8), 40 + 18 * math.log10(y), 8))
            elif kind == 'fm':
                wide = 1500 + 3500 * voice(t)
                up = np.maximum(up, 42 * np.exp(-(np.abs(f) / math.hypot(wide, step)) ** 4) * rough)
            else:
                lo, hi = self.band()
                up = np.maximum(up, block(lo, hi, 40) * rough)
                if step > 4000:
                    up = np.maximum(up, peak(0, 36))
        return np.clip(182 - up, 0, 254).astype(np.uint8).tobytes()

    def audio(self, rng, t, k):
        """One receiver's audio: 199 bytes of spectrum; its wave, 64 at rest."""
        rx = self.rx[k]
        bins = (np.arange(NBINS) + .5) * AF_HZ
        s, part = self.strength(t), self.through(rx)
        hiss, f, a = 0.0, np.zeros(0), np.zeros(0)
        lo, hi = rx.passband()
        off = self.hz - rx.hz
        linear = rx.mode not in FM and rx.mode not in DIGITAL
        if self.tx:
            pass
        elif linear:
            hiss = .06                                               # the band's own noise, in the filter
            if self.kind in ('ssb', 'am'):
                h, v = speech(t)
                if self.kind == 'am' and rx.mode in AM:
                    f, a = h, v * (part > .5)                        # the envelope
                else:
                    sides = (-1, 1) if self.kind == 'am' else (-1,) if self.lsb() else (1,)
                    rf = np.concatenate([x * h for x in sides] + ([np.zeros(1)] if self.kind == 'am' else []))
                    a = np.concatenate([v for _ in sides] + ([np.ones(1)] if self.kind == 'am' else []))
                    a, f = a * ((rf + off >= lo) & (rf + off <= hi)), rx.audio_hz(rf + off)
            elif self.kind in ('cw', 'ft8'):
                rf = np.array([0.] if self.kind == 'cw' else [x for x, _ in FT8])
                a = np.array([s] if self.kind == 'cw' else [s * y for _, y in FT8], float)
                a, f = a * ((rf + off >= lo) & (rf + off <= hi)), rx.audio_hz(rf + off)
            elif part > .02:
                hiss = .06 + .5 * part                               # FM or data in SSB: a rush
        elif rx.open:
            told = self.heard[k]
            if part > .6 and (self.kind == 'fm' or self.sent['fusion'][k] or told):
                f, a = speech(t)
            elif part > .6 and rx.mode in FM and self.kind not in ('ssb', 'cw', 'ft8', 'am'):
                hiss = .6                                            # digital in FM: the buzz
            elif part <= .6 and rx.mode in FM:
                hiss = .5                                            # squelch open on nothing
        if rx.mode in CW:
            inside = np.abs(bins - 700) <= rx.width / 2
        elif linear and rx.mode not in AM:
            inside = (bins >= min(abs(lo), abs(hi))) & (bins <= max(abs(lo), abs(hi)))
        else:
            inside = bins <= min(3400, rx.width / 2)
        noise = np.array([rng.random() for _ in range(NBINS)])
        power = hiss * inside * (.5 + noise)
        for x, y in zip(f, a):
            if y > .01 and x < bins[-1]:
                power = np.maximum(power, y * np.exp(-((bins - x) / 16) ** 2 / 2))
        up = np.where(power > .012, 88 + 45 * np.log10(np.maximum(power, 1e-3)), 0)
        spectrum = np.clip(102 - up, 2, 102).astype(np.uint8)
        when = t + np.arange(NBINS) * 50e-6
        wave = np.zeros(NBINS)
        for i, (x, y) in enumerate(zip(f, a)):
            if y > .01:
                wave += y * np.sin(2 * math.pi * x * when + i)
        wave = wave / max(1.0, np.abs(a).sum() / 2.2) * 46 + hiss * 40 * (noise - .5)
        return spectrum.tobytes(), np.clip(64 - wave, 2, 126)

    def tick(self, now, rng, dma, gic, write, mic=False):
        """Every block of the scope (scope_feed.py), on the display's clock."""
        t = now / 1e9
        self.look()
        st = self.state(t)
        if st != self.sent:
            self.sent = st
            self.r._air(st)
        self.deaf = self.deaf + 1 if st['dv'][self.focus] and not self.heard[self.focus] else 0
        w = dma.writes
        if not mic and w.get(DMA_AUDIO + 0x28, 0) & 1:
            n = w.get(DMA_AUDIO + 8, 0)
            (f0, w0), (f1, w1) = self.audio(rng, t, 0), self.audio(rng, t, 1)
            z = 2 * (w1 if self.focus else w0) - 2                   # one wave for both, the receiver in focus's: a low and a high per column, 126 at rest (as microphone())
            pairs = np.sort(np.stack([z, np.append(z[1:], z[-1])], 1), 1).astype(np.uint8).tobytes()
            write(w[DMA_AUDIO + 4], (b'\1\0\0\0' + f0 + f1 + pairs).ljust(n, b'\0')[:n])
            gic.pend(AUDIO_INT)

    # ---- in words, for the window -------------------------------------------
    def words(self):
        if self.kind is None:
            return ''
        name, _, mode = KINDS[self.kind]
        s = f'{name} on {self.hz // 1000000}.{self.hz // 1000 % 1000:03d}.{self.hz % 1000:03d}'
        rx = self.rx[self.focus]
        modes = dict(ssb=LSB if self.lsb() else USB, cw=tuple(CW), am=AM, fm=FM, ft8=USB).get(self.kind, DIGITAL)
        if self.kind == 'ssb':
            mode = 'LSB' if self.lsb() else 'USB'
        if abs(self.hz - rx.hz) > max(1500, rx.width):
            return s + ': tune there to hear it, or press it again to take it off'
        if rx.mode not in modes:
            return s + f': put the radio in {mode}'
        if self.kind in DV and self.deaf > 60:                       # 2 s
            return s + f': set DIGITAL VOICE DECODER to AUTO or {name} (SETUP, RADIO SETTING, DIGITAL; KN0ME firmware)'
        return s
