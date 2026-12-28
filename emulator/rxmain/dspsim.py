"""Stand-in for the two IF-DSP serial links (SCI4, SCI5): 5-char body + 2 hex checksum + CR."""


def ck(body):
    return f'{sum(body) & 0xFF:02X}'.encode()


def frame(body):
    return body + ck(body) + b'\r'


class DSPLink:
    def __init__(self, vm, ch, delay_ms=2.0, log=None):
        self.vm, self.ch, self.delay = vm, ch, delay_ms * 1e6
        self.line = bytearray()
        self.log = log if log is not None else []
        self.handlers = {}
        self.regs = {}                                 # DSP register file (u16)
        vm.sci[ch].on_tx = self._tx

    def _tx(self, b):
        if b != 0x0D:
            self.line.append(b); return
        line, self.line = bytes(self.line), bytearray()
        reply = self.respond(line)
        self.log.append((round(self.vm.now / 1e6, 2), self.ch, line, reply))
        if reply is not None:
            self.vm.at(self.vm.now + self.delay, lambda t: self.vm.sci[self.ch].receive(reply))

    def respond(self, line):
        # read:  r RRRR CC          -> r VVVV CC
        # write: w RRRR VVVV CC     -> 0x06 (ACK)
        if len(line) == 7 and line[:1] == b'r' and ck(line[:5]) == line[5:7]:
            reg = int(line[1:5], 16)
            val = self.regs.get(reg, reg)              # unwritten: echo (reg1 bit0 = ready)
            return frame(b'r%04X' % val)
        if len(line) == 11 and line[:1] == b'w' and ck(line[:9]) == line[9:11]:
            self.regs[int(line[1:5], 16)] = int(line[5:9], 16)
            return b'\x06\r'
        return None                                    # free text (e.g. 'i DB00'): no reply
