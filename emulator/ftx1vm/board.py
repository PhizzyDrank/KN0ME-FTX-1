"""Board: assembles the FTX-1 DISPLAY virtual machine and runs it."""

import struct

from unicorn import UC_HOOK_CODE, UcError
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_SP, UC_ARM_REG_LR

from . import addrs
from .core import ArmCore
from .bus import Bus
from .devices.gic import GIC
from .devices.ostm import attach_ostms
from .devices.stubs import attach_stubs
from .devices.scif import attach_scif5
from .main_sim import MainSim


# Boot milestone offsets (file offsets into the image; work/an sources).
MILESTONES = {
    0x2C: "reset",
    0x80: "relocate-cont",
    0x15FC8: "masterinit",
    0x139A4: "rtc-init",
    0x131FC: "scif5-pins+cyclic",
    0x156BC: "scif5-protocol-init",
    0x45314: "audio-init",
    0x15A38: "scheduler-start",
    0x44CDC: "lcd-ui-init",
    0x145F0: "task-uart",
    0x156AC: "task-cmd-interval",
    0x5064: "task-touch",
    0xC9904: "task-uart-rx",
    0x829C: "task-voice",
}


class Board:
    def __init__(self, image, *, log=None, verbose=False, ostm_hz=32_000_000):
        self.log = log or (lambda msg: print(msg, flush=True))
        self.verbose = verbose
        self.core = ArmCore(image, log=(self.log if verbose else (lambda *_: None)))
        self.gic = GIC(log=(self.log if verbose else (lambda *_: None)))
        self.core.gic = self.gic
        self.bus = Bus(self.core, log=(self.log if verbose else (lambda *_: None)))
        self.bus.attach(self.gic)
        self.stubs = attach_stubs(self.bus)
        self.scif5 = attach_scif5(self.bus, self.core.clock, self.gic,
                                  log=(self.log if verbose else (lambda *_: None)))
        self.main = MainSim(self.scif5, self.core.clock,
                            log=(self.log if verbose else (lambda *_: None)))
        self.scif5.peer = self.main
        self.ostm0, self.ostm1 = attach_ostms(self.bus, self.core.clock, self.gic,
                                              log=(self.log if verbose else (lambda *_: None)),
                                              ostm_hz=ostm_hz)
        self.reached = {}
        self.vsyncs = 0
        self.ramps = {}
        self.core.clock.at(16_666_667, self._vsync)   # VDC5 ch0 GR3_VLINE0 (GIC 78) at ~60 Hz
        self._install_milestone_trace()
        # Text: stock DigiType font lives in factory QSPI flash we don't have.
        from .hle_text import TextHLE
        self.text = TextHLE(self.core)
        self._stop = False
        self.executed_insns = 0

    def _vsync(self, now_ns):
        if 78 in self.gic.enabled:
            self.gic.pend(78)
            self.vsyncs += 1
        self._ramps()
        return 16_666_667

    def _ramps(self):
        """The rectangle alpha's fade (AB6: COEF bits 16-23, down with bit 24, every RATE + 1 refreshes): from ARC_DEF on once it is set, and held at its end.
        {layer: [settings, refreshes since]}; Yaesu uses it once, on his logo at power-up."""
        for reg in self.VDC5_LAYERS[1:]:
            try: k = bytes(self.core.uc.mem_read(reg - 0x0C + 0x20, 28))
            except Exception: continue
            k = k[1] >> 4 & 1, k[20:24], k[24:28]
            t = self.ramps.setdefault(reg, [k, 0])
            if t[0] != k: t[:] = [k, 0]
            else: t[1] += 1

    def _install_milestone_trace(self):
        uc = self.core.uc
        for off, name in MILESTONES.items():
            uc.hook_add(UC_HOOK_CODE, self._make_milestone(off, name),
                        begin=addrs.IMAGE_BASE + off, end=addrs.IMAGE_BASE + off)

    def _make_milestone(self, off, name):
        def hook(_uc, _address, _size, _user):
            if name not in self.reached:
                self.reached[name] = self.core.clock.now_ns
                self.log(f"[boot] {name:24s} @{self.core.clock.now_ns/1e6:10.3f} ms")
        return hook

    # --- main loop -----------------------------------------------------------
    MAX_SLICE = 1_000_000             # insns per emu call when nothing is due

    realtime = False                  # EXPERIMENTAL wall-clock slicing; superseded, leave off
    throttle = False                  # True: never run ahead of the wall clock (interactive use)

    def run(self, milliseconds=1000, on_slice=None):
        if self.realtime:
            return self._run_realtime(milliseconds, on_slice)
        return self._run_counted(milliseconds, on_slice)

    def _run_realtime(self, milliseconds, on_slice=None):
        """Real-time mode: slices run uncounted until the next event (host
        time, 1:1) and the virtual clock advances by the host time actually
        spent.  Idle polls still fast-forward to the next event, so a quiet
        radio runs faster than real time and a busy one runs as fast as the
        host can execute it.  Not instruction-exact: use for interactive /
        exploratory work; use counted mode when a run must be reproducible."""
        import time as _t
        self.core.defer_control = True
        clock = self.core.clock
        deadline = clock.now_ns + milliseconds * 1_000_000
        irq_waiting = False
        while clock.now_ns < deadline and not self._stop:
            nxt = clock.next_due()
            limit = deadline if nxt is None else min(nxt, deadline)
            span_ns = max(limit - clock.now_ns, 1)
            timeout_us = max(20, min(span_ns // 1000, 2000))
            if irq_waiting:
                timeout_us = 20
            self.core.idle_stop = False
            self.core.charge_insns = None
            t0 = _t.perf_counter_ns()
            ok = self.core.run(count=0, timeout_us=int(timeout_us))
            spent = _t.perf_counter_ns() - t0
            if not ok:
                self.log(f"[vm] stopped: {self.core.stop_reason}")
                self._stop = True
                break
            if self.core.charge_insns is not None:
                clock.advance(self.core.charge_insns)
            elif self.core.idle_stop:
                self.core.credit_idle(int(span_ns // clock.ns_per_insn))
                clock.skip_to(limit)
            else:
                clock.skip_to(clock.now_ns + max(spent, clock.ns_per_insn))
            self.core.sleeping = False
            irq_waiting = False
            if self.gic.deliverable():
                irq_waiting = not self.core.inject_irq()
            if not irq_waiting and self.gic.waiting() > 1:
                # more than one interrupt waits: the injected one wins, the
                # rest are taken when its handler returns -- come back soon
                # rather than at the next timer event, where the 1 kHz tick
                # would win again and starve them (RIIC2 RXI/TXI did).
                irq_waiting = True
            if on_slice:
                on_slice(self)

    def _run_counted(self, milliseconds=1000, on_slice=None):
        self.core.defer_control = False
        return self._run_counted_body(milliseconds, on_slice)

    def _throttle_wait(self):
        import time as _t
        if not hasattr(self, "_thr_origin"):
            self._thr_origin = (_t.perf_counter_ns(), self.core.clock.now_ns)
        wall0, virt0 = self._thr_origin
        ahead = (self.core.clock.now_ns - virt0) - (_t.perf_counter_ns() - wall0)
        if ahead > 2_000_000:             # more than 2 ms ahead of real time
            _t.sleep(ahead / 1e9)

    def _run_counted_body(self, milliseconds=1000, on_slice=None):
        """Advance virtual time by `milliseconds`, servicing events/IRQs.

        Slice model: each emu_start runs at most until the next scheduled
        event (or MAX_SLICE instructions); afterwards we advance the virtual
        clock by the executed count, fire events, and inject a pending IRQ.
        IRQ latency is therefore bounded by the gap to the next event —
        good enough for 1 ms kernel ticks and 29 µs UART bytes.
        """
        clock = self.core.clock
        deadline = clock.now_ns + milliseconds * 1_000_000
        irq_waiting = False
        while clock.now_ns < deadline and not self._stop:
            nxt = clock.next_due()
            limit = deadline if nxt is None else min(nxt, deadline)
            budget = min(self.MAX_SLICE, max((limit - clock.now_ns) // clock.ns_per_insn, 1))
            if irq_waiting:               # an IRQ is pending but the CPU had it masked:
                budget = min(budget, 200)  # come back soon, like hardware taking it on unmask
            self.core.idle_stop = False
            self.core.charge_insns = None
            ok = self.core.run(count=int(budget))
            if self.core.charge_insns is not None:   # stopped early for a waiting IRQ
                budget = max(self.core.last_executed, self.core.charge_insns) \
                    if self.core.blockctr is not None else self.core.charge_insns
            elif self.core.idle_stop:        # idle poll fast-forwarded: count it down
                self.core.credit_idle(int(budget))
            elif self.core.blockctr is not None:
                budget = max(self.core.last_executed, 1)   # exact-ish: what really ran
            self.executed_insns += budget
            clock.advance(budget)          # slice executed `budget` insns
            if not ok:
                self.log(f"[vm] stopped: {self.core.stop_reason}")
                self._stop = True
                break
            if self.core.sleeping:
                self.core.sleeping = False
                if nxt is None:
                    clock.skip_to(min(clock.now_ns + 1_000_000, deadline))
                elif nxt > clock.now_ns:
                    clock.skip_to(min(nxt, deadline))
            irq_waiting = False
            if self.gic.deliverable():
                irq_waiting = not self.core.inject_irq()
            if not irq_waiting and self.gic.waiting() > 1:
                # more than one interrupt waits: the injected one wins, the
                # rest are taken when its handler returns -- come back soon
                # rather than at the next timer event, where the 1 kHz tick
                # would win again and starve them (RIIC2 RXI/TXI did).
                irq_waiting = True
            if self.throttle:
                self._throttle_wait()
            if on_slice:
                on_slice(self)

    def stop(self):
        self._stop = True

    # --- observation -----------------------------------------------------------
    CALL_SENTINEL = 0x61000000

    def call_debug(self, offset, *args, budget=5_000_000, stack=None, end=None):
        """Debug backdoor: borrow the current guest context to call a stock
        function at IMAGE_BASE+offset (args in r0-r3), restoring everything
        afterwards.  Uses a sentinel page as return address.  `stack` gives
        the call a fresh SP (VM-provided page) for deep callees like the FFT.
        `end` stops at a custom return address (relative offset), for calls
        into the middle of a stock function (e.g. the DMA completion BL)."""
        from unicorn import arm_const
        uc = self.core.uc
        self.core.map_ram(self.CALL_SENTINEL, 0x1000, quiet=True)
        stop = addrs.IMAGE_BASE + end if end is not None else self.CALL_SENTINEL
        gp = [getattr(arm_const, f"UC_ARM_REG_R{i}") for i in range(13)]
        saved = [uc.reg_read(r) for r in gp]
        saved_cpsr = uc.reg_read(arm_const.UC_ARM_REG_CPSR)
        saved_sp = uc.reg_read(arm_const.UC_ARM_REG_SP)
        saved_lr = uc.reg_read(UC_ARM_REG_LR)
        saved_pc = uc.reg_read(UC_ARM_REG_PC)
        for reg, arg in zip(gp[:4], (*args, 0, 0, 0)):
            uc.reg_write(reg, arg & 0xFFFFFFFF)
        if stack is not None:
            uc.reg_write(arm_const.UC_ARM_REG_SP, stack)
        uc.reg_write(UC_ARM_REG_LR, self.CALL_SENTINEL)
        result = None
        bc = self.core.blockctr
        if bc is not None:              # a fresh budget (not the last slice's), and the
            bc.arm(budget)              # cycle counter's time: delays inside the call
            if getattr(bc, 'pmu', None) is not None:    # (e.g. 0xB20) count from now
                bc.pmu.base_ns = int(self.core.clock.now_ns)
        try:
            uc.emu_start(addrs.IMAGE_BASE + offset, stop, count=budget)
            result = uc.reg_read(gp[0])
        finally:
            for reg, value in zip(gp, saved):
                uc.reg_write(reg, value)
            uc.reg_write(arm_const.UC_ARM_REG_SP, saved_sp)
            uc.reg_write(UC_ARM_REG_LR, saved_lr)
            uc.reg_write(UC_ARM_REG_PC, saved_pc)
            uc.reg_write(arm_const.UC_ARM_REG_CPSR, saved_cpsr)
        return result

    def screen(self):
        from PIL import Image
        size = 800 * 480 * 2
        best = max((bytes(self.core.uc.mem_read(addrs.FRAMEBUFFER + i * size, size)) for i in range(5)),
                   key=lambda d: len(d) - d.count(0))
        return Image.frombytes("RGB", (800, 480), best, "raw", "BGR;16")

    # VDC5 layer base-address registers.  The
    # firmware double-buffers by re-pointing these, so read them every frame.
    # Bottom to top.  OIR goes between GR0 and GR1: the firmware draws the
    # frequencies, needles and scope boxes on OIR and its pop-ups (MODE,
    # METER, ...) on GR1, and on the radio the pop-ups cover the readouts.
    VDC5_LAYERS = (0xFCFF760C, 0xFCFF7D0C, 0xFCFF770C)

    def composite(self):
        """What the LCD shows: the VDC5 graphics layers stacked bottom to top.

        Per layer (registers at base-0x0C + 0x20..0x44, GRn_AB1..AB10):
          AB1 DISP_SEL (bits 0-1): 0/1 layer hidden, 2 opaque, 3 blended
          AB1 ARC_ON   (bit 12):   rectangle alpha on (rect in AB4/AB5)
          AB1 ARC_MUL  (bit 28):   rectangle alpha multiplies pixel alpha
          AB7 ARC_DEF  (16-23):    rectangle alpha;  CK_ON (bit 0) chroma key
          AB8 key colour, AB9 replacement colour (A in bits 24-31)
        The firmware keys pure black to alpha 0 on GR1 and OIR.  Full-screen
        menus (EXTENSION SETTING) switch GR1's rectangle alpha on with
        ARC_DEF=255 and ARC_MUL=0, which makes the whole layer opaque, black
        included -- as on the radio.
        """
        import numpy as np
        from PIL import Image
        uc = self.core.uc
        rd = lambda a: int.from_bytes(bytes(uc.mem_read(a, 4)), "little")
        out = None
        for reg in self.VDC5_LAYERS:
            try:
                base = rd(reg)
                ab = [rd(reg - 0x0C + 0x20 + 4 * i) for i in range(10)]     # AB1..AB10
            except Exception:
                continue
            sel = ab[0] & 3
            if out is not None and sel in (0, 1):     # 1: show lower layer only
                continue
            if not (0x60000000 <= base < 0x60A00000 - 800 * 480 * 2):
                continue
            px = np.frombuffer(bytes(uc.mem_read(base, 800 * 480 * 2)), "<u2").reshape(480, 800)
            rgb = np.empty((480, 800, 3), np.uint8)
            rgb[..., 0] = (px >> 11 & 31) * 255 // 31
            rgb[..., 1] = (px >> 5 & 63) * 255 // 63
            rgb[..., 2] = (px & 31) * 255 // 31
            if out is None or sel == 2:              # 2: this layer, opaque
                out = rgb.copy()
                continue
            # 3: blended over the lower layers
            alpha = np.full((480, 800), 255, np.uint16)
            if ab[6] & 1:                             # chroma key on
                k = ab[7]
                key = ((k & 0xFF) >> 3 << 11) | ((k >> 16 & 0xFF) >> 2 << 5) | ((k >> 8 & 0xFF) >> 3)
                alpha[px == key] = ab[8] >> 24 & 0xFF  # replacement alpha
            if ab[0] >> 12 & 1:                       # rectangle alpha
                v0, h0 = ab[1] >> 16 & 0x7FF, ab[2] >> 16 & 0x7FF     # display area origin
                y0, hgt = (ab[3] >> 16 & 0x7FF) - v0, ab[3] & 0x7FF
                x0, wid = (ab[4] >> 16 & 0x7FF) - h0, ab[4] & 0x7FF
                a = ab[6] >> 16 & 0xFF
                step = (ab[5] >> 16 & 0xFF) * (self.ramps.get(reg, (0, 0))[1] // ((ab[5] & 0xFF) + 1))
                a = max(0, a - step) if ab[5] >> 24 & 1 else min(255, a + step)
                ys, xs = slice(max(0, y0), max(0, y0 + hgt)), slice(max(0, x0), max(0, x0 + wid))
                if ab[0] >> 28 & 1:
                    alpha[ys, xs] = alpha[ys, xs] * a // 255
                else:
                    alpha[ys, xs] = a
            if (alpha == 255).all():
                out = rgb.copy()
            elif (alpha == 0).all():
                continue
            else:
                a = alpha[..., None].astype(np.uint16)
                out = ((rgb * a + out * (255 - a) + 127) // 255).astype(np.uint8)
        if out is None:                       # VDC not set up yet: fall back
            s = self.screens(); out = np.array(s[2]); top = np.array(s[4])
            m = top.any(2); out[m] = top[m]
        return Image.fromarray(out)

    def screens(self):
        """All five 800x480 RGB565 buffers from 0x60000000 (index -> Image)."""
        from PIL import Image
        size = 800 * 480 * 2
        out = {}
        for i in range(5):
            data = bytes(self.core.uc.mem_read(addrs.FRAMEBUFFER + i * size, size))
            out[i] = Image.frombytes("RGB", (800, 480), data, "raw", "BGR;16")
        return out

    def tap_debug(self, x, y):
        """Touch injection through the stock coordinate dispatch chain
        (proven sequence from preview_ft8.Panel.tap)."""
        self.call_debug(0x41D4, x, y)
        self.call_debug(0x23498, 0)
        self.call_debug(0x23498, 0)
        self.call_debug(0x41F8)
        self.call_debug(0x23498, 0)

    def show_mode_debug(self):
        """Open the MODE popup the way preview_ft8.Panel.show_mode does."""
        uc = self.core.uc
        uc.mem_write(addrs.UI_STATE, b"\x30")
        uc.mem_write(addrs.UI_STATE + 0x13B, b"\x05\x01")
        self.call_debug(0x3C51C, addrs.UI_STATE, 1)

    def regs(self):
        uc = self.core.uc
        return {"pc": uc.reg_read(UC_ARM_REG_PC), "sp": uc.reg_read(UC_ARM_REG_SP)}

    def read_mem(self, address, size):
        return bytes(self.core.uc.mem_read(address, size))

    def irq_stats(self):
        return {"injected": self.core.irq_injected,
                "svc": self.core.svc_count,
                "undef": self.core.undef_count,
                "iar": self.gic.iar_reads,
                "ostm0_ticks": self.ostm0.ticks,
                "clock_ms": self.core.clock.now_ns / 1e6}
