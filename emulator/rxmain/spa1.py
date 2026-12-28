"""The SPA-1 amplifier (FTX-1 Optima) on MAIN's port 3 = SCI2.

A field unit and an Optima run the same firmware.  MAIN knows it sits on an
SPA-1 because port 5 bit 0 is pulled low and something answers on this line.
Nothing in MAIN's memory is touched here: it runs its own handshake.

Messages are CAT-like, "EXT" + address + command + ";".  MAIN only accepts
answers whose address is the amp's own (3; 2 and 4 are two other devices it
knows, D74X and E11X):

    EXT0VE0;  who is there?      EXT3VE0vvvv;   version (vvvv: 4 hex digits)
    EXT0VE1;                     EXT3VE1vvvv;
    EXT0VE8;                     EXT3VE8D73X;   D73X = SPA-1
    EXT0VE9;                     EXT3VE9vvvv;   after this MAIN sets 0x50F4 and the 100 W scales
    EXT3RM0;  meters (polled)    EXT3RM000 + 6 hex bytes: PO, ?, SWR, VDD, ID, TEMP -> 0x33927..0x3392C
    EXT3FA0..; ST0..; AC0..;     frequency, split, tuner: no answer expected, only counted here

Handlers in MAIN: 0xFFF33EF9 (dispatch), 0xFFF349E1 (VE), 0xFFF34887 (RM),
0xFFF34D62 (pin and flag).  The versions are made up.
"""
PIN = (5, 0)                # low: amplifier attached
CH = 2
VERSION = b'0100'


class SPA1:
    def __init__(self, vm):
        self.vm, self.on = vm, False
        self.line = bytearray()
        self.unknown = {}                       # messages we don't answer -> count
        self.meters = None                      # fn(t seconds) -> (PO, SWR, VDD, ID, TEMP) raw bytes

    def attach(self, on=True):
        """Put the radio on the amplifier, or take it off (a bare field unit)."""
        p = self.vm.p
        p.forced[PIN] = 0 if on else 1
        self.vm.sci[CH].on_tx = self._rx if on else None
        self.line.clear()
        if on and not self.on:
            self._say(b'VE0' + VERSION)         # the amp announces itself at power-up
        self.on = bool(on)

    def _say(self, body):
        self.vm.at(self.vm.now + 2e6, lambda t, m=b'EXT3' + body + b';': self.vm.sci[CH].receive(m))

    def _rx(self, b):
        self.line.append(b)
        if b != 0x3B:
            return
        msg, self.line = bytes(self.line), bytearray()
        body = msg[4:-1]                        # without EXT, address and ;
        if body in (b'VE0', b'VE1', b'VE9'):
            self._say(body + VERSION)
        elif body == b'VE8':
            self._say(b'VE8D73X')
        elif body == b'RM0':
            po, swr, vdd, cur, temp = self.meters(self.vm.now / 1e9) if self.meters else (0, 0, 210, 0, 60)      # 13.8 V is 210 to the amplifier
            self._say(b'RM000%02X%02X%02X%02X%02X%02X' % (po, 0, swr, vdd, cur, temp))
        else:
            self.unknown[body[:3]] = self.unknown.get(body[:3], 0) + 1


def attach(vm, on):
    """vm.spa1, created on first use."""
    if getattr(vm, 'spa1', None) is None:
        vm.spa1 = SPA1(vm)
    sig = getattr(vm, '_signals', None)
    if sig is not None:
        vm.spa1.meters = sig.amp
    vm.spa1.attach(on)
