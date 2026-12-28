"""SCIF5 UART (panel <-> MAIN link, 345600 8N2) with GIC-wired interrupts.

Register map (stride 4, 16-bit regs): SCSMR 0x00, SCBRR 0x04, SCSCR 0x08,
SCFTDR 0x0C, SCFSR 0x10, SCFRDR 0x14, SCFCR 0x18, SCFDR 0x1C, SCLSR 0x24,
SCEMR 0x28.

TX: firmware writes SCFTDR then the TXI ISR (243) sends more; we complete
instantly (TDRE set, TXI pended when TIE) and hand the byte to the peer.
RX: peer bytes enter the FIFO with RDF set and RXI (242) pended when RIE;
the stock RX ISR (FUN_0001CC6C) drains SCFRDR and clears SCFSR.  RXI is
modelled level-sensitive: draining the FIFO withdraws a pending RXI.
"""

from .. import addrs

# SCFSR bits (SH/RZ SCIF): ER 0x80, TEND 0x40, TDFE 0x20, BRK 0x10, FER 0x08,
# PER 0x04, RDF 0x02, DR 0x01.  Upstream had TDRE=0x80 (really ER) and
# RDF=0x40 (really TEND), so the panel never saw "transmit FIFO empty".
TEND, TDFE, RDF, DR = 0x40, 0x20, 0x02, 0x01
TDRE = TEND | TDFE


class SCIF5:
    NAME = "scif5"
    BASE = addrs.SCIF5_BASE
    SIZE = 0x40

    def __init__(self, clock, gic, peer=None, log=None):
        self.clock = clock
        self.gic = gic
        self.peer = peer                  # MainSim: receives TX bytes
        self.log = log or (lambda *_: None)
        self.tx_bytes = bytearray()
        self.rx_fifo = bytearray()
        self.scr = 0
        self.fsr = TDRE                   # transmit empty, nothing received
        self.bit_ns = 1_000_000_000 // addrs.SCIF5_BAUD
        self.irq_tx = self.irq_rx = 0
        self.rx_log = bytearray()
        self.glitch = 0                   # tests: 8 a framing error, 'over' an overrun, once

    # --- guest interface ---------------------------------------------------
    def read(self, off, size):
        if off == 0x08:                   # SCSCR
            return self.scr
        if off == 0x10:                   # SCFSR
            e = self.glitch if self.rx_fifo and self.glitch != 'over' else 0    # a test's framing error (8) on the next byte read
            if e: self.glitch = 0
            return self.fsr | e
        if off == 0x14:                   # SCFRDR (pops one byte)
            if self.rx_fifo:
                byte = self.rx_fifo.pop(0)
                if not self.rx_fifo:
                    self.fsr &= ~(RDF | DR)
                    # RXI is level-sensitive on the RZ/A1H: with the FIFO
                    # drained the request line drops, so an interrupt that
                    # was pended for a byte the ISR has already read must
                    # not fire again (it would read an empty FIFO and feed
                    # the firmware a phantom 0x00).
                    self.gic.pending.discard(addrs.IRQ_SCIF5_RXI)
                return byte
            return 0
        if off == 0x1C:                   # SCFDR: [15:8] tx count, [7:0] rx count
            return (0 << 8) | min(len(self.rx_fifo), 0x1F)
        if off == 0x20:                   # SCSPTR: RxD's level, high while nobody sends
            return 1
        if off == 0x24:                   # SCLSR: an overrun only when a test asks for one
            e = self.glitch == 'over'
            if e: self.glitch = 0
            return int(e)
        return 0

    def write(self, off, value, size):
        if off == 0x08:                   # SCSCR
            old = self.scr
            self.scr = value & 0xFF
            if value & 0x80:                        # TIE set (also re-armed while already on)
                self._pend_tx()
            if value & 0x40 and not old & 0x40:     # RIE turned on
                if self.rx_fifo:
                    self.gic.pend(addrs.IRQ_SCIF5_RXI)
        elif off == 0x0C:                 # SCFTDR: byte to MAIN
            self.tx_bytes.append(value & 0xFF)
            if self.peer:
                self.peer.feed_byte(value & 0xFF)
            self._pend_tx()
        elif off == 0x10:                 # SCFSR: write 0 to clear a flag (TX-empty flags stay: TX is instant)
            self.fsr = (self.fsr & (value & 0xFF)) | TDRE
            if self.rx_fifo:
                self.fsr |= RDF
        elif off == 0x18:                 # SCFCR: TFRST/RFRST reset FIFOs
            if value & 0x04:
                self.rx_fifo.clear()
        # SCSMR/SCBRR/SCFCR others: accepted, no behavioural model needed

    # --- peer -> guest -------------------------------------------------------
    def rx_inject(self, data):
        """Queue bytes for the firmware at wire cadence; RDF+RXI per byte."""
        # Serialise: a new frame starts after the last byte already on the
        # wire (two overlapping injections would interleave and corrupt both).
        start = max(self.clock.now_ns, getattr(self, "wire_free_ns", 0))
        step = self.bit_ns * 11            # 8N2 = 11 bit times per byte
        for i, byte in enumerate(data):
            self.clock.at(start - self.clock.now_ns + i * step, lambda ns, b=byte: self._rx_byte(b))
        self.wire_free_ns = start + len(data) * step

    def _rx_byte(self, byte):
        self.rx_fifo.append(byte)
        self.rx_log.append(byte)
        self.fsr |= RDF
        if self.scr & 0x40:               # RIE
            self.gic.pend(addrs.IRQ_SCIF5_RXI)
            self.irq_rx += 1

    def _pend_tx(self):
        if self.fsr & TDRE and self.scr & 0x80:
            self.gic.pend(addrs.IRQ_SCIF5_TXI)
            self.irq_tx += 1


def attach_scif5(bus, clock, gic, peer=None, log=None):
    dev = SCIF5(clock, gic, peer, log)
    bus.attach(dev)
    return dev
