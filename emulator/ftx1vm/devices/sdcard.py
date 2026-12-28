"""The SD slot: RZ/A1H's SDHI0 as Yaesu's driver uses it (DISPLAY 0x67C80-0x68A84), an SDHC card on it, and FAT32 on the card.

Radio.card(...) puts a card in or takes it out (radio.py); until it is called the slot answers as SDHINoCard always did, so older tests see no change.
Registers are 16 bits wide.  A command's answer comes 10 us later (INFO1 bit 0), a sector 45 us after the one before (4 bits at 25 MHz).  Sectors go
by DMA, channel 0 in and 1 out, one 512 byte block per start; the card's small registers (SCR, status) are read by the processor at BUF0.
The card-in switch is P11.4, low with a card.

Faults, to be set on the card: `mute` = 'data' (it answers commands, but no sector comes), 'all' (no answer at all: the controller's own timeout), or None;
`after` = how many commands from now the fault begins; `stuck` = the controller stays busy too (CBSY never falls)."""
import struct

from .stubs import SDHINoCard

RESP, ACC, LEVELS = 1, 4, 0xA0                       # INFO1: response end, access end; card in and not write-protected
DTO, RTO, DAT0, BRE, BWE, DIVEN, CBSY = 8, 0x40, 0x80, 0x100, 0x200, 0x2000, 0x4000   # INFO2
IRQ_SDHI, IRQ_DMA = 303, (41, 42)
BYTE_NS, CMD_NS = 80, 10_000
TIMEOUT_NS = 5_400_000_000                           # OPTION 0xC0EE: 2^27 card clocks


class SDCard:
    """An SDHC card of 8 GB: sectors that were never written read as 0."""

    def __init__(self, files=None, sectors=15_523_840):
        self.n, self.sec, self.log = sectors, {}, []
        self.mute = self.stuck = None; self.after = 0; self.slow = 0      # slow: ns that a write takes to end
        self.power()
        if files is not None: fat_format(self, files)

    def power(self): self.rca, self.app, self.polls = 0, False, 0

    def fault(self): return self.mute if self.after <= 0 else None

    def command(self, idx, app, arg):
        """(answer, bytes to read or None).  An answer of None: none is due."""
        self.after -= 1; r1 = 0x900 | (0x20 if app else 0); data = None
        self.log.append((('A' if app else '') + str(idx), arg))
        if idx == 0: self.power(); return None, None
        if idx == 8: return arg & 0xFFF, None
        if idx == 41 and app: self.polls += 1; return (0xC0FF8000 if self.polls > 1 else 0x00FF8000), None
        if idx in (2, 10): return int.from_bytes(b'\x03SDEMU8G\x10' + bytes(4) + b'\x01\x9c\x01', 'big'), None
        if idx == 3: self.rca = 0x1234; return self.rca << 16 | 0x500, None
        if idx == 9: return int.from_bytes(bytes([0x40, 0x0E, 0, 0x32, 0x5B, 0x59, 0]) + (self.n // 1024 - 1).to_bytes(3, 'big') + bytes([0x7F, 0x80, 0x0A, 0x40, 0, 1]), 'big'), None
        if app and idx == 51: data = bytes([2, 0x35, 0x80, 0, 0, 0, 0, 0])
        elif app and idx == 13: data = bytes([0x80, 0, 0, 0, 0, 0, 0, 0, 4, 2]) + bytes(54)
        elif idx == 6 and not app: data = bytes([0, 100, 128, 3, 128, 1, 128, 1, 128, 1, 128, 1, 128, 3, 0, 0, arg & 1]) + bytes(47)
        return r1, data

    def read(self, lba): return self.sec.get(lba, bytes(512))

    def write(self, lba, d): self.sec[lba] = bytes(d)


class SDHI(SDHINoCard):
    def __init__(self, *a):
        super().__init__(*a); self.live, self.card = False, None; self.reset()

    def reset(self):
        self.reg, self.i1, self.i2, self.busy = {0x20: 0x31D, 0x22: 0x8B7F, 0x26: 512}, 0, 0, False
        self.rsp, self.fifo, self.want, self.chan, self.left, self.lba, self.serial = 0, b'', 0, {}, 0, 0, getattr(self, 'serial', 0) + 1

    # -- helpers
    clock = property(lambda s: s.bus.core.clock)

    def at(self, ns, f):
        k = self.serial
        self.clock.at(ns, lambda now: f() if self.serial == k else None)

    def irq(self):
        r = self.reg
        if self.i1 & ~r.get(0x20, 0) & 0x1D or self.i2 & ~r.get(0x22, 0) & 0x837F: self.bus.by_name['gic'].pend(IRQ_SDHI)

    # -- registers
    def read(self, off, size):
        if not self.live: return super().read(off, size)
        if off == 0x1C: return self.i1 | (LEVELS if self.card else 0x80)
        if off == 0x1E: return self.i2 | DIVEN | DAT0 | (CBSY if self.busy else 0)
        if 0x0C <= off < 0x1C: return self.rsp >> 8 * (off - 0x0C) & (1 << 8 * size) - 1
        if off == 0x30:
            v, self.fifo = int.from_bytes(self.fifo[:size], 'little'), self.fifo[size:]
            if not self.fifo and self.dir == 'pio': self.dir = None; self.at(2000, self.done)
            return v
        return self.reg.get(off, 0)

    def write(self, off, v, size):
        if not self.live: return super().write(off, v, size)
        if off == 0x1C: self.i1 &= v; return
        if off == 0x1E: self.i2 &= v; return
        self.reg[off] = v
        if off == 0: self.command(v)
        elif off == 8 and v & 1: self.left = 0
        elif off == 0xE0 and not v & 1:
            keep = {k: self.reg[k] for k in (0x20, 0x22) if k in self.reg}; self.reset(); self.reg.update(keep)
        elif off in (0x20, 0x22): self.irq()

    dir = None

    def command(self, v):
        c, idx, arg = self.card, v & 0x3F, self.reg.get(4, 0) | self.reg.get(6, 0) << 16
        self.busy, self.dir = True, None
        if c is None or c.fault() == 'all' or v & 0x3F == 5:      # 5 asks for SDIO: a memory card stays silent
            if c: c.log.append((f'{idx} unanswered', arg))
            if c and c.stuck and c.fault(): return
            def late(): self.i2 |= RTO; self.busy = False; self.irq()
            self.at(26_000, late); return
        app, c.app = c.app and bool(v & 0x40) or c.app, idx == 55
        ans, data = c.command(idx, app, arg)
        n = self.reg.get(0x0A, 1) if v & 0x2000 else 1
        rw = {17: 'in', 18: 'in', 24: 'out', 25: 'out'}.get(idx)

        def answer():
            if ans is not None: self.rsp = (ans >> 8) if v >> 8 & 7 == 6 else ans
            self.i1 |= RESP
            if rw: self.dir, self.lba, self.left = rw, arg, n; self.ready = rw == 'out'; rw == 'in' and self.next(); self.pump()
            elif data is not None:
                if c.fault() == 'data': self.hang()
                else: self.dir, self.fifo = 'pio', data; self.i2 |= BRE
            else: self.busy = False
            self.irq()
        self.at(CMD_NS, answer)

    def hang(self):
        """No data comes: the controller gives up after its own timeout."""
        def late(): self.i2 |= DTO; self.busy = False; self.irq()
        if not self.card.stuck: self.at(TIMEOUT_NS, late)

    def next(self):
        """The next sector of a read comes over the wire."""
        self.ready = False
        if self.card is None or self.card.fault() == 'data':
            if self.card: self.hang()
            return
        def here(): self.ready = True; self.pump()
        self.at(512 * BYTE_NS, here)

    ready = False

    def dma(self, ch, src, dst):
        """Channel ch of the DMAC started with this controller at one end."""
        self.chan[ch] = src if ch else dst; self.pump()

    def pump(self):
        ch = {'in': 0, 'out': 1}.get(self.dir)
        if ch is None or ch not in self.chan or not self.ready or not self.left: return
        if self.card is None or ch and self.card.fault() == 'data': return self.card and self.hang()
        a, uc, dmac = self.chan.pop(ch), self.bus.core.uc, self.bus.by_name['dmac']
        if ch: self.card.write(self.lba, uc.mem_read(a, 512))
        else: uc.mem_write(a, self.card.read(self.lba))
        self.lba += 1; self.left -= 1; self.ready = bool(ch)

        def end():
            dmac.finish(ch); self.bus.by_name['gic'].pend(IRQ_DMA[ch])
            if not self.left: self.dir = None; self.at(5000 + (self.card.slow if ch and self.card else 0), self.done)
            elif not ch: self.next()
        self.at(512 * BYTE_NS if ch else 2000, end)

    def done(self): self.busy = False; self.i1 |= ACC; self.irq()


# ------------------------------------------------------------------ FAT32
P0, SPC, RES = 8192, 64, 32                          # partition's start, sectors in a cluster, sectors before the FATs


def _geo(c):
    n = c.n - P0; f = ((n - RES) // SPC * 4 + 511) // 512 + 1
    return n, f, P0 + RES, P0 + RES + 2 * f          # sectors, FAT's size, first FAT, first cluster's sector


def _short(name, used):
    base, _, ext = name.rpartition('.') if '.' in name else (name, '', '')
    ok = lambda s: ''.join(ch for ch in s.upper() if ch.isalnum() or ch in '_-')
    b, e = ok(base), ok(ext)[:3]; plain = len(b) <= 8 and name == name.upper() and b == base
    k = 1
    while not plain and (s := (b[:6] + f'~{k}').ljust(8) + e.ljust(3)) in used: k += 1
    if plain: s = b.ljust(8) + e.ljust(3)
    used.add(s); return s.encode(), not plain


def _entry(name, used, attr, clus, size):
    s, long = _short(name, used); out = b''
    if long:
        ck = 0
        for x in s: ck = ((ck & 1) << 7 | ck >> 1) + x & 255
        u = name.encode('utf-16-le') + b'\0\0'; u += b'\xff' * (-len(u) % 26)
        if len(name) % 13 == 0: u = name.encode('utf-16-le')
        parts = [u[i:i + 26] for i in range(0, len(u), 26)]
        for i in range(len(parts), 0, -1):
            p = parts[i - 1]; out += bytes([i | (0x40 if i == len(parts) else 0)]) + p[:10] + b'\x0f\0' + bytes([ck]) + p[10:22] + b'\0\0' + p[22:]
    return out + struct.pack('<11sBBBHHHHHHHI', s, attr, 0, 0, 0, 0x5D9B, 0x5D9B, clus >> 16, 0, 0x5D9B, clus & 0xFFFF, size)


def fat_format(c, files):
    """files: {'FTX-1/NAME.EXT': bytes}; a name ending in / is an empty folder."""
    n, f, fat0, data0 = _geo(c); fat, used = {0: 0x0FFFFFF8, 1: 0x0FFFFFFF}, [2]

    def put(d):
        k = max(1, (len(d) + SPC * 512 - 1) // (SPC * 512)); first = used[0]; used[0] += k
        for i in range(k): fat[first + i] = first + i + 1 if i < k - 1 else 0x0FFFFFFF
        fill(first, d); return first

    def fill(first, d):
        for i in range(0, len(d), 512): c.sec[data0 + (first - 2) * SPC + i // 512] = d[i:i + 512].ljust(512, b'\0')
    tree = {}
    for path, d in files.items():
        t = tree; *up, leaf = path.split('/')
        for q in up: t = t.setdefault(q, {})
        if leaf: t[leaf] = d

    def folder(t, me, parent):
        names, out = set(), b''
        if me != 2: out = b''.join(struct.pack('<11sBBBHHHHHHHI', q, 0x10, 0, 0, 0, 0x5D9B, 0x5D9B, 0, 0, 0x5D9B, w, 0) for q, w in ((b'.'.ljust(11), me), (b'..'.ljust(11), 0 if parent == 2 else parent)))
        for q, d in t.items():
            if isinstance(d, dict): k = put(b''); folder(d, k, me); out += _entry(q, names, 0x10, k, 0)
            else: out += _entry(q, names, 0x20, put(d) if d else 0, len(d))
        assert len(out) < SPC * 512; fill(me, out)
    folder(tree, put(b''), 2)
    c.sec[0] = bytes(446) + bytes([0, 0xFE, 0xFF, 0xFF, 0x0C, 0xFE, 0xFF, 0xFF]) + struct.pack('<II', P0, n) + bytes(48) + b'\x55\xAA'
    b = bytearray(b'\xEB\x58\x90MSDOS5.0' + struct.pack('<HBHBHHBHHHII', 512, SPC, RES, 2, 0, 0, 0xF8, 0, 63, 255, P0, n) + struct.pack('<IHHIHH', f, 0, 0, 2, 1, 6) + bytes(12) + b'\x80\0\x29' + b'\x78\x56\x34\x12' + b'NO NAME    FAT32   ')
    b = bytes(b.ljust(510, b'\0')) + b'\x55\xAA'; c.sec[P0] = c.sec[P0 + 6] = b
    free = (n - RES - 2 * f) // SPC + 2 - used[0]
    c.sec[P0 + 1] = c.sec[P0 + 7] = b'RRaA' + bytes(480) + b'rrAa' + struct.pack('<II', free, used[0]) + bytes(12) + b'\0\0\x55\xAA'
    for k in range((max(fat) + 128) // 128):
        s = struct.pack('<128I', *(fat.get(128 * k + i, 0) for i in range(128))); c.sec[fat0 + k] = c.sec[fat0 + f + k] = s


def fat_files(c):
    """What is on the card now: {'FTX-1/NAME.EXT': bytes}, folders as {'FTX-1/': None}.  Reads any FAT32 the radio left there."""
    mbr = c.read(0); p = struct.unpack_from('<I', mbr, 454)[0] if mbr[450] in (0x0B, 0x0C) else 0; b = c.read(p)
    spc, res, nf, f, root = b[13], struct.unpack_from('<H', b, 14)[0], b[16], struct.unpack_from('<I', b, 36)[0], struct.unpack_from('<I', b, 44)[0]
    assert b[510:] == b'\x55\xAA' and spc, 'no FAT32 on the card'
    nxt = lambda k: struct.unpack_from('<I', c.read(p + res + k // 128), k % 128 * 4)[0] & 0x0FFFFFFF

    def chain(k):
        out = []
        while 2 <= k < 0x0FFFFFF8 and len(out) < 100_000: out.append(k); k = nxt(k)
        return b''.join(c.read(p + res + nf * f + (k - 2) * spc + i) for k in out for i in range(spc))
    found = {}

    def walk(k, path):
        d, long = chain(k), ''
        for i in range(0, len(d), 32):
            e = d[i:i + 32]
            if not e[0]: break
            if e[0] == 0xE5: long = ''; continue
            if e[11] == 0x0F: long = (e[1:11] + e[14:26] + e[28:32]).decode('utf-16-le', 'replace').split('\0')[0] + long; continue
            s = e[:8].decode('latin1').strip() + ('.' + x if (x := e[8:11].decode('latin1').strip()) else ''); name, long = long or s, ''
            if e[11] & 8 or s in ('.', '..'): continue
            k2 = struct.unpack_from('<H', e, 20)[0] << 16 | struct.unpack_from('<H', e, 26)[0]
            if e[11] & 16: found[path + name + '/'] = None; walk(k2, path + name + '/')
            else: found[path + name] = chain(k2)[:struct.unpack_from('<I', e, 28)[0]]
    walk(root, ''); return found
