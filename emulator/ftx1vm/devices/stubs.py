"""Miscellaneous stub devices: completion flags, SPIBSC/CPG/PL310/SDHI."""

from .. import addrs


class StubDevice:
    def __init__(self, name, base, size, read_value=0):
        self.NAME = name
        self.BASE = base
        self.SIZE = size
        self.read_value = read_value
        self.writes = {}
        self.bus = None

    def read(self, off, size):
        return self.read_value

    def write(self, off, value, size):
        self.writes[off] = value


class AlwaysReadyFlags(StubDevice):
    """QSPI/SPI channel completion flags (0x607C0650..0x607C0660): polled
    busy-waits everywhere in the 0x208xx/0x209xx driver family.  The VM has
    no transfer engine, so every read reports "complete" (1)."""

    def read(self, off, size):
        return (1 << (8 * min(size, 4))) - 1     # 0xFF.. bytes


class CPG(StubDevice):
    """Clock/standby block.  The firmware stops or wakes the video blocks by
    setting a bit in STBREQ1/2 (0x30/0x34) and waiting for the same bit in
    STBACK1/2 (0x40/0x44); a 1 s hold of MAIN/SUB does (0x44748).  The
    acknowledge follows the request at once."""

    def read(self, off, size):
        if off in (0x30, 0x34):
            return self.writes.get(off, 0)
        if off in (0x40, 0x44):
            return self.writes.get(off - 0x10, 0)
        return self.read_value


class SDHINoCard(StubDevice):
    """SDHI0 with no card: SD_INFO2 (0x1E, 16-bit stride) reports the clock
    divider enabled and not busy, plus a response timeout, so every command
    fails at once instead of spinning 0x900000 polls (stock 0x681e4)."""

    def read(self, off, size):
        if off == 0x1E:                      # SD_INFO2: SCLKDIVEN | RSPTO
            return 0x2040
        return 0


class RIICMinimal(StubDevice):
    """Minimal RIIC (I2C master) model for boot: ICSR2 (0x24) reports
    TDRE|TEND|START (bus idle, tx empty); ICDRR (0x30) reads 0.  The touch
    task's polling transactions complete immediately with "no data"."""

    def read(self, off, size):
        if off == 0x24:                      # ICSR2
            return 0xC8                       # TDRE | TEND | START
        if off == 0x30:                       # ICDRR
            return 0x00
        if off == 0x04:                       # ICCR2: bus not busy
            return 0x00
        return 0


def attach_stubs(bus, log=None):
    from .touch import XPT7603
    from .sdcard import SDHI
    devs = [
        RIICMinimal("riic0", addrs.RIIC0_BASE + 0x000, 0x400),
        RIICMinimal("riic1", addrs.RIIC0_BASE + 0x400, 0x400),
        XPT7603(addrs.RIIC0_BASE + 0x800),
        RIICMinimal("riic3", addrs.RIIC0_BASE + 0xC00, 0x400),
        StubDevice("qspi", addrs.CPG_BASE + 0x400, 0x80),
        CPG("cpg", addrs.CPG_BASE, 0x400),
        StubDevice("pl310", addrs.PL310_BASE, 0x1000),
        StubDevice("spibsc0", addrs.SPIBSC0_BASE, 0x100),
        StubDevice("spibsc1", addrs.SPIBSC1_BASE, 0x100),
        SDHI("sdhi0", addrs.SDHI0_BASE, 0x200),
        StubDevice("mtu2", addrs.MTU2_BASE, 0x300),
        StubDevice("jcu", addrs.JCU_BASE, 0x200),
        StubDevice("irqc", 0xFCFE7000, 0x100),
    ]
    from .port import Port
    from .frontpanel import MTU2Ch1, IRQRR
    from .dmac import DMAC
    devs = [MTU2Ch1(), IRQRR()] + devs + [Port(), DMAC()]   # MTU2 ch1 before the generic mtu2 stub
    for dev in devs:
        bus.attach(dev)
    return devs
