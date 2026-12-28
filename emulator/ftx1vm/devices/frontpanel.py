"""FTX-1 front-panel controls, injected at the pins/registers the DISPLAY
firmware actually reads (found in DISPLAY V01-10 / SQ9PD V35):

Main dial  (encoder #0): MTU2 ch1 in phase-counting mode; the firmware polls
           TCNT1 (0xFCFF0386) and sends the signed difference.  turn_dial(n).
Encoders #1-#4: quadrature knobs on external interrupts (both edges).  The
           ISR compares phase A and B (equal = one direction) and queues +-1:
             #1 IRQ0 A=P1.0  B=P10.3   (ISR 0x10BA0)
             #2 IRQ4 A=P3.3  B=P3.5    (ISR 0x10A0C)
             #3 IRQ6 A=P3.1  B=P3.2    (ISR 0x10A94)
             #4 IRQ2 A=P3.0  B=P8.10   (ISR 0x10B1C)
           step(n, +1/-1).  (Pin roles A/B are as the ISRs read them; which
           physical knob is which is labelled from behaviour.)
Keys:      4x4 matrix + 4 direct keys via devices.port (press/release).
Touch:     XPT7603 on RIIC2 + PENIRQ on P1.3/IRQ3 (devices.touch): touch(x, y),
           untouch().
"""
from .stubs import StubDevice

MTU2_TCNT1 = 0xFCFF0386
ENC = {1: (0, (1, 0), (10, 3)), 2: (4, (3, 3), (3, 5)), 3: (6, (3, 1), (3, 2)), 4: (2, (3, 0), (8, 10))}
IRQ_BASE_ID = 32                     # GIC ID of IRQ0


class MTU2Ch1(StubDevice):
    """MTU2 channel 1 register block; TCNT1 is the dial's quadrature count."""
    def __init__(self):
        super().__init__("mtu2ch1", 0xFCFF0380, 0x20)
        self.count = 0

    def read(self, off, size):
        if off == 0x6:
            return self.count & 0xFFFF
        return self.writes.get(off, 0)

    def write(self, off, value, size):
        self.writes[off] = value
        if off == 0x6:
            self.count = value & 0xFFFF


class IRQRR(StubDevice):
    """INTC ICR0/ICR1/IRQRR (0xFCFEF800): IRQRR bit n = IRQn edge latched;
    firmware clears by writing 0."""
    def __init__(self):
        super().__init__("pior", 0xFCFEF800, 0x100)
        self.irqrr = 0

    def read(self, off, size):
        if off == 4:
            return self.irqrr
        return self.writes.get(off, 0)

    def write(self, off, value, size):
        self.writes[off] = value
        if off == 4:
            self.irqrr &= value          # write 0 to clear a latched bit


class FrontPanel:
    def __init__(self, board):
        self.b = board
        bus = board.bus
        self.port = bus.by_name["port"]
        self.mtu = bus.by_name["mtu2ch1"]
        self.irq = bus.by_name["pior"]
        self.gic = bus.by_name["gic"]
        self.phase = {n: 0 for n in ENC}
        self.tp = bus.by_name["riic2"]

    MIN_PRESS_NS = 120_000_000           # the firmware needs ~50 ms to sample X/Y/Z1/Z2

    def touch(self, x, y):
        """Pen down at screen pixel (x, y): PENIRQ low + IRQ3 edge."""
        from .touch import PEN_PORT, PEN_BIT, PEN_IRQ
        first = self.tp.pos is None
        self._lift_pending = False
        if first:
            self._down_ns = self.b.core.clock.now_ns
        self.tp.pos = (int(x), int(y))
        self.port.level[PEN_PORT] &= ~(1 << PEN_BIT)
        if first:
            self.irq.irqrr |= 1 << PEN_IRQ
            self.gic.pend(IRQ_BASE_ID + PEN_IRQ)

    def untouch(self):
        """Pen up.  A click shorter than the firmware's sampling time is
        held (in radio time) until it has been read, as a finger would be."""
        clock = self.b.core.clock
        held = clock.now_ns - getattr(self, "_down_ns", 0)
        if self.tp.pos is not None and held < self.MIN_PRESS_NS:
            self._lift_pending = True
            clock.at(self.MIN_PRESS_NS - held, self._held_lift)
            return
        self._lift()

    def _held_lift(self, now):
        # returns None: the clock reschedules any other value, and a False here (the pen down again
        # in time, a double tap) refired every nanosecond for ever
        if self._lift_pending: self._lift()

    def _lift(self):
        from .touch import PEN_PORT, PEN_BIT
        self._lift_pending = False
        self.tp.pos = None
        self.port.level[PEN_PORT] |= 1 << PEN_BIT

    def turn_dial(self, clicks):
        self.mtu.count = (self.mtu.count + clicks) & 0xFFFF

    def step(self, n, direction):
        irq, (pa, ba), (pb, bb) = ENC[n]
        a = self.phase[n] = self.phase[n] ^ 1
        b = a if direction > 0 else a ^ 1
        lv = self.port.level
        lv[pa] = (lv.get(pa, 0) & ~(1 << ba)) | (a << ba)
        lv[pb] = (lv.get(pb, 0) & ~(1 << bb)) | (b << bb)
        self.irq.irqrr |= 1 << irq
        self.gic.pend(IRQ_BASE_ID + irq)

    def press(self, key):
        self.port.press(key)

    def release(self, key=None):
        self.port.release(key)
