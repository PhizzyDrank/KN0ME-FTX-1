"""MMIO bus: routes guest peripheral accesses to device models.

Peripheral windows are mapped as plain RAM.  Read hooks substitute the
value the device model computes (write-into-RAM-then-continue, verified by
probe_unicorn3.py); write hooks inform the model while leaving the raw
value in RAM (harmless, and useful for debugging).

Accesses to unmapped addresses are logged once per page and satisfied as
0-returns/write-ignores so boot survives unknown registers; the log tells
us what still needs a model.
"""

from . import addrs
import struct

from unicorn import (
    UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE,
    UC_HOOK_MEM_READ_UNMAPPED, UC_HOOK_MEM_WRITE_UNMAPPED,
)


class Bus:
    """Routes guest peripheral accesses to device models.

    Per-device read/write hooks are registered on the device window only —
    plain RAM traffic never enters Python (a global hook costs ~2 orders of
    magnitude in throughput).
    """

    def __init__(self, core, log=None):
        self.core = core
        self.devices = []
        self.by_name = {}
        self.unmapped_reads = {}        # page -> count
        self.unmapped_writes = {}
        self.log = log or (lambda *_: None)
        uc = core.uc
        uc.hook_add(UC_HOOK_MEM_READ_UNMAPPED, self._on_read_unmapped)
        uc.hook_add(UC_HOOK_MEM_WRITE_UNMAPPED, self._on_write_unmapped)

    def attach(self, device):
        """Devices outside RAM go through Unicorn MMIO pages (callbacks only
        for those addresses).  Ranged UC_HOOK_MEM_* hooks would push EVERY
        guest load/store onto Unicorn's slow path, which was costing ~10x.
        Devices inside RAM (none needed by default) fall back to hooks."""
        base, size = device.BASE, device.SIZE
        self.devices.append((base, size, device))
        self._at = {}                       # address -> (base, device) memo
        self.by_name[device.NAME] = device
        device.bus = self
        sram = (addrs.SRAM_BASE, addrs.SRAM_BASE + addrs.SRAM_SIZE)
        if sram[0] <= base < sram[1]:
            self._attach_hooked(device)
            return
        uc = self.core.uc
        if not hasattr(self, "_mmio_pages"):
            self._mmio_pages = {}           # page -> {offset: last written value}
        first = base & ~0xFFF
        last = (base + size - 1) & ~0xFFF
        for page in range(first, last + 0x1000, 0x1000):
            if page in self._mmio_pages:
                continue
            self._mmio_pages[page] = {}
            if base <= page and page + 0x1000 <= base + size \
                    and getattr(device, 'native_map', None) and device.native_map(uc, page):
                continue                    # whole page modelled in C (devices/port.py)
            uc.mmio_map(page, 0x1000, self._mmio_read, page, self._mmio_write, page)

    def _device_at(self, address):
        """First attached device covering address (memoised per address:
        the device list only grows, and attach() clears the memo)."""
        memo = self.__dict__.get('_at')
        if memo is None:
            memo = self._at = {}
        hit = memo.get(address)
        if hit is None:
            hit = (None, None)
            for base, size, dev in self.devices:
                if base <= address < base + size:
                    hit = (base, dev)
                    break
            memo[address] = hit
        return hit

    def _mmio_read(self, uc, offset, size, page):
        address = page + offset
        base, dev = self._device_at(address)
        value = dev.read(address - base, size) if dev is not None else None
        if value is None:
            store = self._mmio_pages[page]
            value = 0
            for i in range(size):
                value |= (store.get(offset + i, 0) & 0xFF) << (8 * i)
        return value & ((1 << (8 * size)) - 1)

    def _mmio_write(self, uc, offset, size, value, page):
        store = self._mmio_pages[page]
        for i in range(size):
            store[offset + i] = (value >> (8 * i)) & 0xFF
        address = page + offset
        base, dev = self._device_at(address)
        if dev is not None:
            dev.write(address - base, value, size)

    def _attach_hooked(self, device):
        base, size = device.BASE, device.SIZE
        uc = self.core.uc
        uc.hook_add(UC_HOOK_MEM_READ, self._make_reader(device),
                    begin=base, end=base + size - 1)
        uc.hook_add(UC_HOOK_MEM_WRITE, self._make_writer(device),
                    begin=base, end=base + size - 1)

    def _make_reader(self, device):
        base = device.BASE

        def on_read(uc, access, address, size, value, _user):
            data = device.read(address - base, size)
            if data is not None:
                uc.mem_write(address, data.to_bytes(size, "little"))
            return True
        return on_read

    def _make_writer(self, device):
        base = device.BASE

        def on_write(uc, access, address, size, value, _user):
            device.write(address - base, value, size)
            return True
        return on_write

    def _page_of(self, address):
        return address & ~0xFFF

    def _map_fallback(self, page):
        if 0x18400000 <= page < 0x19000000:     # the display's flash behind the font: SETUP's VERSION page reads 6.4 MB of it, and
            try: self.core.uc.mem_map(page & ~0xFFFFF, 0x100000); return     # Unicorn stops at 1024 regions: 1 MB at a time
            except Exception: pass
        try:
            self.core.map_ram(page, 0x1000, quiet=True)
        except Exception:
            pass                            # partial overlap with existing maps

    def _on_read_unmapped(self, uc, access, address, size, value, _user):
        page = self._page_of(address)
        n = self.unmapped_reads.get(page, 0) + 1
        self.unmapped_reads[page] = n
        if n <= 3:
            self.log(f"[bus] unmapped read  {address:#010x} size={size} (page {page:#x} #{n})")
        self._map_fallback(page)
        try:
            uc.mem_write(address, bytes(size))     # reads as zero
        except Exception:
            pass
        return True

    def _on_write_unmapped(self, uc, access, address, size, value, _user):
        page = self._page_of(address)
        n = self.unmapped_writes.get(page, 0) + 1
        self.unmapped_writes[page] = n
        if n <= 3:
            self.log(f"[bus] unmapped write {address:#010x} size={size} value={value:#x} (page {page:#x} #{n})")
        self._map_fallback(page)
        return True
