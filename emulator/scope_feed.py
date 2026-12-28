"""A stand-in for the DSP's spectrum stream, so the scope has something to show.

On the radio the DSP sends the DISPLAY one block after another over RSPI2; DMA
channel 5 puts each in RAM and interrupt 46 hands it to the scope code (image
0x44FC0).  A block is 1700 bytes: 850 for the receiver in focus, then 850 for the
other one, the tuned frequency in the middle; the screen shows the middle 800, which are the span.  A byte is the distance down from the top of the
scale: at D-LEVEL -5.0 dB about 130 is the top of the screen and 182 the
bottom (measured with a ramp), and 0xFF is nothing.

The signals are made up.  Off unless asked for: Radio.scope(True).  With a
station on the air (stations.py) the band is empty but for it.
"""
import heapq
import math
import random

DMA_CH, DMA_SRC, INTID = 0x140, 0xE800D804, 46
PERIOD_NS = 33_000_000                   # our guess at the DSP's pace: about 30 blocks a second
W = 850
CARRIERS = [(0.15, 22, 4), (0.26, 34, 3), (0.39, 15, 6), (0.50, 40, 4), (0.60, 20, 4), (0.71, 27, 5),
            (0.82, 13, 8), (0.89, 21, 3)]    # place, strength, width


class ScopeFeed:
    def __init__(self, board, steady=False):
        self.board, self.steady = board, steady
        self.on, self.blocks, self.rng = False, 0, random.Random(7)
        self.stations, self.mic = None, None

    def start(self):
        if not self.on:
            self.on = True
            clock = self.board.core.clock
            # a saved radio (session.py) comes back with the feed it was saved with: only one may run
            clock._events = [e for e in clock._events if not isinstance(getattr(e[2], '__self__', None), ScopeFeed)]
            heapq.heapify(clock._events)
            clock.at(PERIOD_NS, self.tick)

    def stop(self):
        self.on = False

    def trace(self, t, shift=0.0):
        out = bytearray(W)
        if self.steady:
            self.rng.seed(7)                 # the same trace every time, noise included
        for i in range(W):
            level = 2 + self.rng.random() * 4
            for k, (at, a, w) in enumerate(CARRIERS):
                x = ((at + shift) % 1.0) * W
                if abs(i - x) < 6 * w:
                    fade = 1 if self.steady else 0.75 + 0.25 * math.sin(t * (0.9 + 0.37 * k) + k)
                    level += a * fade * math.exp(-((i - x) / w) ** 2 / 2)
            out[i] = max(0, min(254, int(182 - level)))
        return bytes(out)

    def microphone_on(self, was):
        """FUNC's MIC TEST: MIC GAIN, 0 to 100, while it is on, else None.  From MAIN's last frame, as MAIN and the IF DSP's
        registers may live in another process."""
        f = bytes(self.board.core.uc.mem_read(0x60935BB4, 0x2D0))
        text = lambda at: f[at:at + 8].split(b'\0')[0].strip()
        if f[0] == 0x37:                                      # the list: 28 cells of an id and its value
            cells = {f[0x13F + 14 * c]: text(0x140 + 14 * c) for c in range(28)}
            return int(cells[7]) if cells.get(0x46) == b'ON' and cells.get(7, b'').isdigit() else None
        if f[0] == 0x31 and was is not None:                  # a banner over it
            return int(text(0x13D)) if f[0x13C] == 7 and text(0x13D).isdigit() else was
        return None

    def tick(self, now):
        if not self.on:
            return None
        dma, gic = self.board.bus.by_name['dmac'], self.board.gic
        w = dma.writes
        st = getattr(self, 'stations', None)
        st = st if st is not None and st.kind else None
        mic = self.mic = self.microphone_on(getattr(self, 'mic', None))
        if st:
            st.tick(now, self.rng, dma, gic, self.board.core.uc.mem_write, mic is not None)
        if mic is not None:
            from stations import AUDIO_INT, DMA_AUDIO, microphone
        if mic is not None and w.get(DMA_AUDIO + 0x28, 0) & 1:
            n, b = w.get(DMA_AUDIO + 8, 0), microphone(now / 1e9, mic)
            self.board.core.uc.mem_write(w[DMA_AUDIO + 4], b.ljust(n, b'\0')[:n])
            gic.pend(AUDIO_INT)
        if w.get(DMA_CH + 0x28, 0) & 1 and w.get(DMA_CH) == DMA_SRC:     # armed for the next block
            n = w.get(DMA_CH + 8, 0)
            t = now / 1e9
            self.board.core.uc.mem_write(w[DMA_CH + 4], (st.scope(self.rng, t, st.focus) + st.scope(self.rng, t, 1 - st.focus) if st
                                         else self.trace(t) + self.trace(t, 0.21))[:n])
            gic.pend(INTID)
            self.blocks += 1
        return PERIOD_NS
