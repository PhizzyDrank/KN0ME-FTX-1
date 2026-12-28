"""MainSim: behavioural MAIN (RX651) peer on the SCIF5 link.

Panel->MAIN framing (dec_1464c): AA 00 LEN(u16=payload+1) cmd data... SUM
(SUM = 8-bit sum over cmd+data).  MAIN->panel replies are bare
cmd data... SUM.  Every panel command gets an ACK (06 cmd sum); a periodic
0x65 datetime push keeps the clock task fed ("frequency content left
empty" until real state data is wired in).
"""

import struct
import time as _time


def _sum(payload):
    return sum(payload) & 0xFF


class MainSim:
    def __init__(self, scif, clock, log=None, epoch=None):
        self.scif = scif
        self.clock = clock
        self.log = log or (lambda *_: None)
        self.epoch = epoch or (2026, 11, 10, 0, 0, 0)     # y m d h m s
        self.rx = bytearray()
        self.frames = []                 # (cmd, data) panel->MAIN
        self.f0_mode = 'ack'             # 'ack' (correct) | 'version' | 'ignore' (experiments)
        self.acks = 0
        self.naks = []                   # (cmd, err) the panel refused
        self.unknown = bytearray()
        self.replies = bytearray()       # everything we sent back
        self.ack_all = True
        self.time_push = False          # upstream 0x65 push had the wrong length (7 vs 33 data bytes)
        if self.time_push:
            self.clock.at(50_000_000, self._push_time)

    # --- panel -> MAIN -------------------------------------------------------
    # Observed on the wire: the panel sends BARE frames, same
    # shape as MAIN->panel: cmd, fixed-size data (sizes from the shared table
    # at 0x607C02F8), 8-bit sum over cmd+data.  e.g. version report
    # F0 01 10 20 26 07 09 00 00 57 (DISPLAY V01-10, 2026-07-09),
    # ACK 06 00 00 00 00, NAK 15 <err> <cmd> 00 00 -- both 5 bytes, NO sum
    # (stock c9bf4: for 0x06/0x15 the frame is size+1 bytes, others size+2).
    PANEL_SIZES = {0xF0: 8, 0xE0: 4, 0xE2: 5, 0xE4: 3, 0xE5: 3, 0xE6: 3, 0xE7: 8,
                   0xE8: 8, 0xE1: 5, 0xE3: 33, 0xFA: 1, 0xF1: 6, 0xC3: 33,
                   0xC4: 261, 0xC5: 5, 0x06: 4, 0x15: 4}
    ACK = bytes([0x06, 0, 0, 0, 0])

    def feed_byte(self, byte):
        self.rx.append(byte)
        while self.rx:
            cmd = self.rx[0]
            size = self.PANEL_SIZES.get(cmd)
            if size is None:
                self.log(f"[main] unknown panel byte {cmd:#04x}, resync")
                self.unknown.append(self.rx.pop(0))
                continue
            total = size + 1 if cmd in (0x06, 0x15) else size + 2
            if len(self.rx) < total:
                return
            frame = bytes(self.rx[:total])
            del self.rx[:total]
            if cmd in (0x06, 0x15):
                self.frames.append((cmd, frame[1:]))
                self._on_frame(cmd, frame[1:])
                continue
            if _sum(frame[:-1]) != frame[-1]:
                self.log(f"[main] bad checksum: {frame.hex()}")
                continue
            self.frames.append((cmd, frame[1:-1]))
            self._on_frame(cmd, frame[1:-1])

    def _on_frame(self, cmd, data):
        self.log(f"[main] panel cmd {cmd:#04x} data={data.hex()}")
        if cmd == 0x15:
            self.naks.append((data[1], data[0]))       # (cmd, err)
        if cmd == 0x06:
            self.acks += 1
        if cmd == 0xF0 and self.f0_mode == 'version':
            # answer the panel's version report with MAIN's own (V01-13)
            self._reply(bytes([0xF0, 0x01, 0x13, 0x20, 0x26, 0x08, 0x28, 0x00, 0x00]))
            return
        if cmd == 0xF0 and self.f0_mode == 'ignore':
            return
        if cmd == 0xF0 and self.f0_mode == 'ack+version':
            self.ack()
            self._reply(bytes([0xF0, 0x01, 0x13, 0x20, 0x26, 0x08, 0x28, 0x00, 0x00]))
            return
        if self.ack_all and cmd not in (0x06, 0x15):
            self.ack()

    def _reply(self, payload):
        frame = bytes(payload) + bytes([_sum(payload)])
        self.replies.extend(frame)
        self.scif.rx_inject(frame)

    def ack(self):
        self.scif.rx_inject(self.ACK)               # bare 5 bytes, no checksum

    def send(self, cmd, data):
        """MAIN->panel frame: cmd, data (exactly the table size), 8-bit sum."""
        self._reply(bytes([cmd]) + bytes(data))

    # --- periodic datetime push (cmd 0x65) -----------------------------------
    def _push_time(self, now_ns):
        secs = now_ns // 1_000_000_000
        y0, mo0, d0, h0, mi0, s0 = self.epoch
        base = _time.mktime((y0, mo0, d0, h0, mi0, s0, 0, 0, -1)) if hasattr(_time, "mktime") else 0
        total = int(base) + secs
        lt = _time.gmtime(total)
        payload = bytes([0x65, lt.tm_year - 2000, lt.tm_mon, lt.tm_mday,
                         (lt.tm_wday + 1) % 7, lt.tm_hour, lt.tm_min, lt.tm_sec])
        self._reply(payload)
        return 1_000_000_000             # every second
