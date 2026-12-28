"""RZ/A1H DMAC, memory-to-memory part.

The UI double-buffers its framebuffer layer and uses DMA channel 8 to copy
the whole front buffer (768000 bytes) into the back buffer after each flip,
then redraws only what changed.  Without the copy the back buffer keeps
stale content (overlapping layouts).  Channel n: ch0-7 at +0x40*n, ch8-15 at
+0x400+0x40*(n-8):  N0SA +0x00, N0DA +0x04, N0TB +0x08, CHSTAT +0x24,
CHCTRL +0x28 (bit0 SETEN starts it).  Transfers between RAM addresses are
done instantly; a transfer to or from the SD controller (channels 0 and 1) is
finished by it (devices/sdcard.py); everything else just reads back.
"""
from .stubs import StubDevice

RAM = (0x60000000, 0x60A00000)
SD = 0xE804E000


class DMAC(StubDevice):
    def __init__(self):
        super().__init__("dmac", 0xE8200000, 0x1000)
        self.copies = 0
        self.waiting = set()                   # channels whose peripheral has not delivered yet

    def read(self, off, size):
        if off & 0x3F == 0x24 and off >> 6 in self.waiting:
            return 5                           # EN | TACT
        if off & 0x3F == 0x24:                 # CHSTAT: END|TC once done
            return self.writes.get(off, 0) | 0x60
        if off & 0x3F == 0x28:
            return 0                           # CHCTRL reads as idle
        return self.writes.get(off, 0)

    def write(self, off, value, size):
        self.writes[off] = value
        if off & 0x3F == 0x28 and value & 8:   # SWRST
            self.waiting.discard(off >> 6)
        if off & 0x3F == 0x28 and value & 1:   # SETEN
            ch = off & ~0x3F
            src, dst, n = (self.writes.get(ch + k, 0) for k in (0, 4, 8))
            if n and RAM[0] <= src and src + n <= RAM[1] and RAM[0] <= dst and dst + n <= RAM[1]:
                uc = self.bus.core.uc
                uc.mem_write(dst, bytes(uc.mem_read(src, n)))
                self.copies += 1
            elif SD in (src & ~0xFFF, dst & ~0xFFF) and self.bus.by_name['sdhi0'].live:
                self.waiting.add(ch >> 6)
                self.bus.by_name['sdhi0'].dma(ch >> 6, src, dst)

    def finish(self, ch):
        self.waiting.discard(ch)
