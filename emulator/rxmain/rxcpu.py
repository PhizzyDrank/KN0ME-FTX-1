"""ctypes wrapper for librxcore (GNU sim/rx core + KN0ME-FTX-1 memory/IRQ glue)."""
import ctypes as C
from pathlib import Path

_D = Path(__file__).resolve().parent / 'rxcore'
LIB = next((p for p in (_D / 'librxcore.dylib', _D / 'librxcore.so') if p.exists()), _D / 'librxcore.so')
READ_FN = C.CFUNCTYPE(C.c_uint32, C.c_uint32, C.c_int)
WRITE_FN = C.CFUNCTYPE(None, C.c_uint32, C.c_int, C.c_uint32)
ACK_FN = C.CFUNCTYPE(None, C.c_int)
REG = dict(sp=0, psw=16, pc=17, usp=18, fpsw=19, bpsw=24, bpc=25, isp=26, fintv=27, intb=28)


class RXCPU:
    def __init__(self, lib=LIB):
        self.lib = C.CDLL(str(lib))
        L = self.lib
        L.rxc_run.argtypes = [C.c_uint64, C.POINTER(C.c_uint64)]
        L.rxc_get_reg.restype = C.c_uint32
        L.rxc_set_reg.argtypes = [C.c_int, C.c_uint32]
        L.rxc_read32.restype = C.c_uint32; L.rxc_read32.argtypes = [C.c_uint32]
        L.rxc_read8.restype = C.c_uint8; L.rxc_read8.argtypes = [C.c_uint32]
        L.rxc_write8.argtypes = [C.c_uint32, C.c_uint8]
        L.rxc_map.argtypes = [C.c_uint32, C.c_uint32, C.c_void_p, C.c_int]
        L.rxc_set_irq.argtypes = [C.c_int, C.c_int]
        L.rxc_state_size.restype = C.c_size_t
        self._bufs = []
        self._maps = []                  # (base, size, readonly) per buffer, for snapshots
        self._py = (None, None, None)    # Python read/write/ack callbacks
        L.rxc_init()

    def map(self, base, size, data=b'', readonly=False, fill=0):
        buf = (C.c_uint8 * size)()
        if fill:
            C.memset(buf, fill, size)
        if data:
            C.memmove(buf, data, len(data))
        self._bufs.append(buf)
        self._maps.append((base, size, readonly))
        self.lib.rxc_map(base, size, C.addressof(buf), int(readonly))
        return buf

    def set_mmio(self, read, write):
        self._py = (read, write, self._py[2])
        self._r, self._w = READ_FN(read), WRITE_FN(write)
        self.lib.rxc_set_mmio(self._r, self._w)

    def set_ack(self, fn):
        self._py = (self._py[0], self._py[1], fn)
        self._a = ACK_FN(fn); self.lib.rxc_set_ack(self._a)

    # ---- snapshots (see emulator/snapshot.py) ----
    def save_state(self):
        st = (C.c_uint8 * self.lib.rxc_state_size())()
        self.lib.rxc_save(st)
        return dict(core=bytes(st), maps=[(b, n, ro, bytes(buf)) for (b, n, ro), buf in zip(self._maps, self._bufs)])

    @classmethod
    def from_state(cls, st):
        cpu = cls()
        for base, size, ro, data in st['maps']:
            cpu.map(base, size, data, readonly=ro)
        core = (C.c_uint8 * len(st['core'])).from_buffer_copy(st['core'])
        cpu.lib.rxc_load(core)
        return cpu

    def callbacks(self):
        return self._py

    def set_callbacks(self, cb):
        r, w, a = cb
        if r is not None:
            self.set_mmio(r, w)
        if a is not None:
            self.set_ack(a)

    def reset(self):
        self.lib.rxc_reset()

    def run(self, budget):
        done = C.c_uint64()
        reason = self.lib.rxc_run(budget, C.byref(done))
        return reason, done.value

    def reg(self, name):
        return self.lib.rxc_get_reg(REG[name] if isinstance(name, str) else name)

    def set_reg(self, name, v):
        self.lib.rxc_set_reg(REG[name] if isinstance(name, str) else name, v)

    def r(self, i):
        return self.lib.rxc_get_reg(i)

    @property
    def stop_pc(self):
        return C.c_uint32.in_dll(self.lib, 'rxc_stop_pc').value

    @property
    def stop_code(self):
        return C.c_int.in_dll(self.lib, 'rxc_stop_code').value


def _dis(self, pc, n=1):
    out = []
    buf = C.create_string_buffer(256)
    self.lib.rxc_disasm.argtypes = [C.c_uint32, C.c_char_p, C.c_int]
    for _ in range(n):
        k = self.lib.rxc_disasm(pc, buf, 256)
        raw = bytes(self.lib.rxc_read8(pc + i) for i in range(max(k, 1)))
        out.append(f'{pc:08x}  {raw.hex():14s} {buf.value.decode(errors="replace")}')
        pc += max(k, 1)
    return '\n'.join(out)


RXCPU.dis = _dis


def _watch(self, page_addr, on_read=None, on_write=None):
    """Route one 4 KiB RAM page through Python (watchpoint). Returns undo fn."""
    L = self.lib
    L.rxc_detach.restype = C.c_void_p; L.rxc_detach.argtypes = [C.c_uint32]
    L.rxc_attach.argtypes = [C.c_uint32, C.c_void_p]
    base = page_addr & ~0xFFF
    host = L.rxc_detach(base)
    buf = (C.c_uint8 * 4096).from_address(host)
    self._watched = getattr(self, '_watched', {})
    self._watched[base] = (buf, on_read, on_write)
    def undo():
        L.rxc_attach(base, host); del self._watched[base]
    return undo


RXCPU.watch = _watch


def _undef(self):
    g = lambda n: C.c_uint32.in_dll(self.lib, n).value
    return g('rxc_undef_count'), g('rxc_undef_pc'), g('rxc_undef_id')


RXCPU.undef = _undef


RXCPU.last_insns = property(lambda self: C.c_uint64.in_dll(self.lib, 'rxc_last_insns').value)
