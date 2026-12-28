"""Thin, faster paths into Unicorn for the calls the emulator makes most.

Unicorn's Python binding wraps every MMIO callback in two Python layers (an
exception guard, then a closure that looks up the user callback) and resolves
a register's ctypes class on every reg_read/reg_write.  The DISPLAY makes
~500 000 MMIO accesses and ~200 000 register accesses per emulated second, so
those layers cost more than the device models themselves.  These helpers do
the same calls with one layer and keep the binding's semantics:

* mmio_map: same uc_mmio_map registration, the same callback arguments
  (uc, offset, size[, value], user data), the same exception handling (the
  first exception is kept in uc._hook_exception and emulation stops;
  emu_start raises it), and uc._mmio_callbacks holds the trampolines as the
  binding does (snapshot.py reads it).
* Regs: uc_reg_read/uc_reg_write through one preallocated c_uint64 buffer,
  the binding's own class for every ARM register but the coprocessor (CP)
  and NEON Q ones, which these helpers are not for.
"""
import ctypes

from unicorn import UcError
from unicorn.unicorn_py3 import unicorn as _ucmod

uclib = _ucmod.uclib
_READ = _ucmod.MMIO_READ_CFUNC
_WRITE = _ucmod.MMIO_WRITE_CFUNC


def mmio_map(uc, address, size, read_cb, read_ud, write_cb, write_ud):
    """Unicorn's Uc.mmio_map, one Python layer per access instead of three."""
    def on_read(_handle, offset, nbytes, _key):
        try:
            return read_cb(uc, offset, nbytes, read_ud)
        except BaseException as e:                  # as the binding's guard does
            if uc._hook_exception is None:
                uc._hook_exception = e
            uc.emu_stop()
            return 0

    def on_write(_handle, offset, nbytes, value, _key):
        try:
            write_cb(uc, offset, nbytes, value, write_ud)
        except BaseException as e:
            if uc._hook_exception is None:
                uc._hook_exception = e
            uc.emu_stop()

    rf = _READ(on_read) if read_cb is not None else None
    wf = _WRITE(on_write) if write_cb is not None else None
    status = uclib.uc_mmio_map(uc._uch, address, size, rf, 0, wf, 0)
    if status != 0:
        raise UcError(status)
    uc._mmio_callbacks[(address, address + size)] = (rf, wf)   # keeps them alive


class Regs:
    """Core-register access without the binding's per-call class lookup."""

    def __init__(self, uc):
        self._h = uc._uch
        self._buf = ctypes.c_uint64()
        self._ref = ctypes.byref(self._buf)
        self._rd = uclib.uc_reg_read
        self._wr = uclib.uc_reg_write

    def read(self, reg):
        self._buf.value = 0                         # a fresh zeroed c_uint64, as the binding's
        status = self._rd(self._h, reg, self._ref)
        if status != 0:
            raise UcError(status, reg)
        return self._buf.value

    def write(self, reg, value):
        self._buf.value = value                     # as c_uint64(value) in the binding
        status = self._wr(self._h, reg, self._ref)
        if status != 0:
            raise UcError(status, reg)


def regs(uc):
    """The Regs of this engine (kept on the engine: a restored snapshot gets a new one)."""
    r = uc.__dict__.get('_fast_regs')
    if r is None:
        r = uc.__dict__['_fast_regs'] = Regs(uc)
    return r
