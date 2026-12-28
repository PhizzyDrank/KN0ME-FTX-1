"""Seiko S-35190A real-time clock on DISPLAY port 2 (three-wire bus).

Pins (from the driver at DISPLAY 0x13318..0x13700; bit-banged via PSR2):
  P2.3 CS (active high)   P2.2 SCK   P2.1 SIO (bidirectional; PM2 bit1 = 1 while reading)
Wire format: a command byte, then data bytes, every byte LSB first.  The
command, read MSB-first in wire order, is 0110 C2 C1 C0 R/W.  Data bits are
sampled by the RTC on SCK rising edges and presented by it after falling edges.
  010 real-time data 1: year, month, day, weekday, hour, minute, second (BCD)
  011 real-time data 2: hour, minute, second
  000/001 status registers 1/2 (POC/BLD read as 0: no power loss)
The firmware reads data 1 once a second and data 2 for the clock in the top
bar (SQ9PD shows H:MM).  Hour bit 6 is the PM flag (24-hour mode).

Time = epoch (seconds since 1970, local wall time) + radio time.  The default
epoch is fixed so emulator runs stay deterministic; set `epoch` (e.g. from
time.time()) for a real clock.  Writes of real-time data move the epoch.
"""
import calendar
import time

CS, SCK, SIO = 1 << 3, 1 << 2, 1 << 1
DEFAULT_EPOCH = calendar.timegm((2026, 1, 1, 0, 0, 0, 0, 0, 0))


def bcd(v):
    return ((v // 10) << 4) | (v % 10)


def unbcd(b):
    return (b >> 4) * 10 + (b & 0xF)


class S35190A:
    def __init__(self, port):
        self.port = port
        self.epoch = DEFAULT_EPOCH
        self.status = [0x40, 0x00]          # status 1: 12/24 = 24-hour; no POC/BLD
        self.free = 0
        self.prev = 0
        self._reset()

    def _reset(self):
        self.phase, self.bits, self.n, self.cmd = 'cmd', 0, 0, None
        self.out, self.outbit, self.inbytes = [], 1, []

    # -- time ------------------------------------------------------------
    def set_wall_clock(self):
        """Follow this computer's local time from now on."""
        lt = time.localtime()
        local = calendar.timegm(lt)                  # local wall time as if it were UTC
        self.epoch = local - self.port.bus.core.clock.now_ns // 1_000_000_000

    def _now(self):
        return self.epoch + self.port.bus.core.clock.now_ns // 1_000_000_000

    def _rt1(self):
        t = time.gmtime(self._now())
        h = t.tm_hour
        return [bcd(t.tm_year % 100), bcd(t.tm_mon), bcd(t.tm_mday), (t.tm_wday + 1) % 7,
                bcd(h) | (0x40 if h >= 12 else 0), bcd(t.tm_min), bcd(t.tm_sec)]

    def _set_rt(self, data, full):
        t = time.gmtime(self._now())
        y, mo, d = t.tm_year, t.tm_mon, t.tm_mday
        if full:
            y, mo, d = 2000 + unbcd(data[0]), unbcd(data[1] & 0x1F), unbcd(data[2] & 0x3F)
            data = data[4:]
        if len(data) < 3:
            return
        h, mi, s = unbcd(data[0] & 0x3F), unbcd(data[1] & 0x7F), unbcd(data[2] & 0x7F)
        want = calendar.timegm((y, mo, d, h, mi, s, 0, 0, 0))
        self.epoch += want - self._now()

    def _read_bytes(self, code):
        if code == 0b010:
            return self._rt1()
        if code == 0b011:
            return self._rt1()[4:]
        if code in (0b000, 0b001):
            return [self.status[code]]
        if code == 0b111:
            return [self.free]
        return [0]

    # -- bus -------------------------------------------------------------
    def update(self, latch, sio_input):
        """Called by the port model whenever P2's latch or direction changes."""
        prev, self.prev = self.prev, latch
        if not latch & CS:
            if prev & CS:
                self._finish()
            return
        if not prev & CS:
            self._reset()
        rise = latch & SCK and not prev & SCK
        fall = prev & SCK and not latch & SCK
        if self.phase == 'read':
            if fall:
                if not self.out:
                    self.out = self._read_bytes(self.cmd & 7) or [0]
                    self.obyte, self.obit = 0, 0
                byte = self.out[self.obyte % len(self.out)]
                self.outbit = byte >> self.obit & 1
                self.obit += 1
                if self.obit == 8:
                    self.obit = 0
                    self.obyte += 1
            return
        if rise and not sio_input:
            self.bits |= (1 if latch & SIO else 0) << self.n
            self.n += 1
            if self.n == 8:
                byte, self.bits, self.n = self.bits, 0, 0
                if self.phase == 'cmd':
                    wire = int(f'{byte:08b}'[::-1], 2)          # wire order, MSB first
                    if wire >> 4 != 0b0110:
                        self.phase = 'ignore'
                        return
                    self.cmd = (wire >> 1) & 7
                    self.phase = 'read' if wire & 1 else 'write'
                    self.out = []
                else:
                    self.inbytes.append(byte)

    def _finish(self):
        if self.phase == 'write' and self.inbytes:
            if self.cmd == 0b010:
                self._set_rt(self.inbytes, True)
            elif self.cmd == 0b011:
                self._set_rt(self.inbytes, False)
            elif self.cmd in (0b000, 0b001):
                self.status[self.cmd] = self.inbytes[0] & ~0x03 if self.cmd == 0 else self.inbytes[0]
            elif self.cmd == 0b111:
                self.free = self.inbytes[0]
        self._reset()

    def sio_level(self):
        return self.outbit if self.phase == 'read' else 1
