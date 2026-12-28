"""ctypes glue for libblockctr.so: a native UC_HOOK_BLOCK that counts guest
instructions and calls uc_emu_stop synchronously when a budget is spent,
and a native UC_HOOK_INTR for SVC exception entry (ArmCore._on_intr's twin)."""
import ctypes
import os
import sys

from unicorn import UC_HOOK_BLOCK, UC_HOOK_CODE
from unicorn.unicorn_py3 import unicorn as _ucmod

_HERE = os.path.dirname(os.path.abspath(__file__))


class _Ctr(ctypes.Structure):
    _fields_ = [("executed", ctypes.c_uint64), ("budget", ctypes.c_uint64),
                ("stop", ctypes.c_void_p), ("thumb_bytes", ctypes.c_uint32),
                ("stopped", ctypes.c_uint32)]


class _Svc(ctypes.Structure):
    _fields_ = [("count", ctypes.c_uint64), ("unexpected", ctypes.c_uint64),
                ("reg_read", ctypes.c_void_p), ("reg_write", ctypes.c_void_p),
                ("mem_read", ctypes.c_void_p), ("stop", ctypes.c_void_p),
                ("r_pc", ctypes.c_int), ("r_cpsr", ctypes.c_int),
                ("r_spsr", ctypes.c_int), ("r_lr", ctypes.c_int),
                ("mode_svc", ctypes.c_uint32), ("vector", ctypes.c_uint32),
                ("cpsr_t", ctypes.c_uint32), ("cpsr_i", ctypes.c_uint32),
                ("defer", ctypes.c_uint32), ("deferred", ctypes.c_uint32),
                ("deferred_pc", ctypes.c_uint32),
                ("last_intno", ctypes.c_uint32), ("last_pc", ctypes.c_uint32)]


class _Pmu(ctypes.Structure):
    _fields_ = [("ctr", ctypes.c_void_p),
                ("reg_read", ctypes.c_void_p), ("reg_write", ctypes.c_void_p),
                ("base_ns", ctypes.c_uint64), ("zero", ctypes.c_uint64),
                ("hz", ctypes.c_uint64), ("ns_per_insn", ctypes.c_uint32),
                ("pmcr", ctypes.c_uint32), ("reads", ctypes.c_uint64)]


class _PmuSite(ctypes.Structure):
    _fields_ = [("p", ctypes.c_void_p), ("reg", ctypes.c_int)]


def _stale(path):
    src = os.path.join(_HERE, "blockctr.c")
    return not os.path.exists(path) or os.path.getmtime(path) < os.path.getmtime(src)


class BlockCounter:
    def __init__(self, uc, lib_path=None):
        name = "libblockctr.dylib" if sys.platform == "darwin" else "libblockctr.so"
        path = lib_path or os.path.join(_HERE, name)
        if lib_path is None and _stale(path):
            build_native()
        self._path = path
        self._attach(uc)

    def _attach(self, uc):
        """Hook a (new) engine; also used when a snapshot is restored."""
        self._lib = lib = ctypes.CDLL(self._path)
        self.uc = uc
        self.ctr = _Ctr()
        uclib = _ucmod.uclib
        self.ctr.stop = ctypes.cast(uclib.uc_emu_stop, ctypes.c_void_p).value
        self.ctr.thumb_bytes = 2
        hook_fn = ctypes.cast(lib.blockctr_hook, ctypes.c_void_p)
        self._h = ctypes.c_size_t()
        # uc_err uc_hook_add(uc_engine*, uc_hook*, int type, void *cb, void *user, u64 begin, u64 end, ...)
        uclib.uc_hook_add.restype = ctypes.c_int
        err = uclib.uc_hook_add(uc._uch, ctypes.byref(self._h), ctypes.c_int(UC_HOOK_BLOCK),
                                hook_fn, ctypes.c_void_p(ctypes.addressof(self.ctr)),
                                ctypes.c_uint64(1), ctypes.c_uint64(0))
        if err != 0:
            raise RuntimeError(f"uc_hook_add(native block hook) failed: {err}")
        self._attach_svc(uc, uclib)
        if getattr(self, '_pmu_cfg', None) is not None:
            self._attach_pmu(uc, uclib)
        uc.__dict__.setdefault('_snap_rec', []).append(('blockctr', self))

    def _attach_svc(self, uc, uclib):
        from unicorn import UC_HOOK_INTR
        from unicorn import arm_const as A
        from .. import addrs
        v = lambda f: ctypes.cast(f, ctypes.c_void_p).value
        s = self.svc = _Svc()
        s.reg_read, s.reg_write = v(uclib.uc_reg_read), v(uclib.uc_reg_write)
        s.mem_read, s.stop = v(uclib.uc_mem_read), v(uclib.uc_emu_stop)
        s.r_pc, s.r_cpsr = A.UC_ARM_REG_PC, A.UC_ARM_REG_CPSR
        s.r_spsr, s.r_lr = A.UC_ARM_REG_SPSR, A.UC_ARM_REG_LR
        s.mode_svc, s.vector = addrs.ARM_SVC, addrs.SVC_VECTOR
        s.cpsr_t, s.cpsr_i = addrs.CPSR_T, addrs.CPSR_I
        self._hs = ctypes.c_size_t()
        err = uclib.uc_hook_add(uc._uch, ctypes.byref(self._hs), ctypes.c_int(UC_HOOK_INTR),
                                ctypes.cast(self._lib.svc_hook, ctypes.c_void_p),
                                ctypes.c_void_p(ctypes.addressof(s)),
                                ctypes.c_uint64(1), ctypes.c_uint64(0))
        if err != 0:
            raise RuntimeError(f"uc_hook_add(native SVC hook) failed: {err}")

    def pin_pmu(self, reads, writes, hz, ns_per_insn):
        """Feed PMCCNTR from radio time: `reads` are (address after an mrc of
        PMCCNTR, unicorn reg id of its rX); `writes` are (address of an mcr to
        PMCR, reg id)."""
        self._pmu_cfg = (list(reads), list(writes), hz, ns_per_insn)
        self._attach_pmu(self.uc, _ucmod.uclib)

    def _attach_pmu(self, uc, uclib):
        reads, writes, hz, ns_per_insn = self._pmu_cfg
        v = lambda f: ctypes.cast(f, ctypes.c_void_p).value
        p = self.pmu = _Pmu()
        p.ctr = ctypes.addressof(self.ctr)
        p.reg_read, p.reg_write = v(uclib.uc_reg_read), v(uclib.uc_reg_write)
        p.hz, p.ns_per_insn = hz, ns_per_insn
        p.zero, p.pmcr = getattr(self, '_pmu_state', (0, 0))   # restored snapshot
        self._pmu_sites, self._pmu_hooks = [], []
        for fn, sites in ((self._lib.pmu_read_hook, reads), (self._lib.pmu_pmcr_hook, writes)):
            for addr, reg in sites:
                s = _PmuSite(ctypes.addressof(p), reg)
                h = ctypes.c_size_t()
                err = uclib.uc_hook_add(uc._uch, ctypes.byref(h), ctypes.c_int(UC_HOOK_CODE),
                                        ctypes.cast(fn, ctypes.c_void_p),
                                        ctypes.c_void_p(ctypes.addressof(s)),
                                        ctypes.c_uint64(addr), ctypes.c_uint64(addr))
                if err != 0:
                    raise RuntimeError(f"uc_hook_add(native PMU hook @{addr:#x}) failed: {err}")
                self._pmu_sites.append(s)
                self._pmu_hooks.append(h)

    def pmu_state(self):
        """What a snapshot keeps of the counter (the rest is radio time)."""
        p = getattr(self, 'pmu', None)
        return None if p is None else (p.zero, p.pmcr)

    def arm(self, budget):
        self.ctr.executed = 0
        self.ctr.budget = budget
        self.ctr.stopped = 0

    @property
    def executed(self):
        return self.ctr.executed

    @property
    def hit_budget(self):
        return bool(self.ctr.stopped)


def build_native():
    """Compile blockctr.c next to this file (cc must exist; on macOS the
    Xcode command-line tools provide it)."""
    import subprocess
    name = "libblockctr.dylib" if sys.platform == "darwin" else "libblockctr.so"
    src = os.path.join(_HERE, "blockctr.c")
    out = os.path.join(_HERE, name)
    tmp = out + ".new"                  # build beside, then rename: running
    subprocess.run(["cc", "-O2", "-shared", "-fPIC", "-o", tmp, src], check=True)
    os.replace(tmp, out)                # emulators keep the old file mapped
    return out


class _PortCtx(ctypes.Structure):
    _fields_ = [("regs", ctypes.c_uint32 * 0x1000), ("level", ctypes.c_uint32 * 16),
                ("matrix", ctypes.c_uint32), ("direct", ctypes.c_uint32),
                ("rtc_sio", ctypes.c_void_p), ("rtc_update", ctypes.c_void_p),
                ("reads", ctypes.c_uint64), ("writes", ctypes.c_uint64)]


_RTC_SIO = ctypes.CFUNCTYPE(ctypes.c_uint32)
_RTC_UPDATE = ctypes.CFUNCTYPE(None, ctypes.c_uint32, ctypes.c_uint32)


def _lib_path():
    name = "libblockctr.dylib" if sys.platform == "darwin" else "libblockctr.so"
    path = os.path.join(_HERE, name)
    if _stale(path):
        build_native()
    return path


class NativePort:
    """C state and MMIO page of devices/port.py's Port (blockctr.c port_read /
    port_write).  Only the RTC on port 2 calls back into Python."""

    def __init__(self, port, page):
        self.port, self.page = port, page
        self.ctx = c = _PortCtx()
        for off, v in port.regs.items():
            c.regs[off] = v & 0xFFFFFFFF
        for off in range(0x300, 0x330):            # PMn reset = all inputs
            if off not in port.regs:
                c.regs[off] = 0xFFFF
        for n, v in port.level.items():
            c.level[n] = v

    def _attach(self, uc):
        """Map the page (also used when a snapshot is restored)."""
        self._lib = lib = ctypes.CDLL(_lib_path())
        rtc = self.port.rtc

        def guard(fn, default=None):
            def call(*a):
                try:
                    return fn(*a)
                except BaseException as e:          # as fastuc's MMIO guard does
                    if uc._hook_exception is None:
                        uc._hook_exception = e
                    uc.emu_stop()
                    return default
            return call
        self._sio = _RTC_SIO(guard(lambda: int(rtc.sio_level()) & 1, 0))
        self._upd = _RTC_UPDATE(guard(lambda latch, sio: rtc.update(latch, bool(sio))))
        self.ctx.rtc_sio = ctypes.cast(self._sio, ctypes.c_void_p).value
        self.ctx.rtc_update = ctypes.cast(self._upd, ctypes.c_void_p).value
        rd = ctypes.cast(lib.port_read, ctypes.c_void_p)
        wr = ctypes.cast(lib.port_write, ctypes.c_void_p)
        ud = ctypes.c_void_p(ctypes.addressof(self.ctx))
        uclib = _ucmod.uclib
        err = uclib.uc_mmio_map(uc._uch, ctypes.c_uint64(self.page), ctypes.c_size_t(0x1000),
                                rd, ud, wr, ud)
        if err != 0:
            raise RuntimeError(f"uc_mmio_map(native port) failed: {err}")
        uc._mmio_callbacks[(self.page, self.page + 0x1000)] = (self._sio, self._upd)
        uc.__dict__.setdefault('_snap_rec', []).append(('native', self))
        lib.port_read.restype = ctypes.c_uint64
        lib.port_read.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_uint, ctypes.c_void_p]
        lib.port_write.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_uint, ctypes.c_uint64,
                                   ctypes.c_void_p]

    def read(self, off, size):
        return self._lib.port_read(None, off, size, ctypes.addressof(self.ctx))

    def write(self, off, value, size):
        self._lib.port_write(None, off, size, value, ctypes.addressof(self.ctx))

    def set_keys(self, pressed):
        m = d = 0
        for key in pressed:
            if key[0] == 'd':
                d |= 1 << key[1]
            else:
                m |= 1 << (key[1] * 4 + key[2])
        self.ctx.matrix, self.ctx.direct = m, d

    def __getstate__(self):
        return {'port': self.port, 'page': self.page, 'state': bytes(self.ctx)}

    def __setstate__(self, st):
        self.port, self.page = st['port'], st['page']
        self.ctx = _PortCtx.from_buffer_copy(st['state'])


class PortLevels:
    """Port.level when the model is native: the external pin levels live in C."""

    def __init__(self, native):
        self._n = native

    def __getitem__(self, n):
        return self._n.ctx.level[n]

    def __setitem__(self, n, v):
        self._n.ctx.level[n] = v

    def get(self, n, default=0):
        return self._n.ctx.level[n] if 0 <= n < 16 else default
