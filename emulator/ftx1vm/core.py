"""ArmCore: unicorn ARM core + hardware-style exception injection.

Full-system semantics implemented here (validated by patch/vm/probe_unicorn*.py):

* SVC exceptions (µITRON syscalls, ``svc #0`` wrappers) arrive through
  UC_HOOK_INTR; we emulate exception entry into the SVC vector exactly as
  the Cortex-A9 would (banked SPSR/LR/SP, mode switch), and the firmware's
  dispatcher at 0x60400160 does the rest.
* IRQs: pended through the GIC model; the board's slice loop checks
  deliverability between emu slices and injects the IRQ entry
  (vector 0x18 -> 0x604001A4) with banked mode switch.  No per-block hook —
  throughput matters (a global block hook costs ~50x).
* WFI is not decoded by this unicorn build -> UC_HOOK_INSN_INVALID skips it
  and flags the core as sleeping so the main loop can fast-forward virtual
  time to the next event.
* Virtual time advances per slice (executed instruction count) at cpu_hz.
"""

import struct

from unicorn import (
    Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_INTR,
    UC_HOOK_INSN_INVALID, UcError,
)
from unicorn.arm_const import (
    UC_ARM_REG_CPSR, UC_ARM_REG_PC, UC_ARM_REG_LR, UC_ARM_REG_SP,
    UC_ARM_REG_SPSR, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R4,
    UC_ARM_REG_C1_C0_2, UC_ARM_REG_FPEXC,
)

from . import addrs
from . import fastuc
from .clock import VirtualClock

WFI_WORDS = {0xF57FF207}          # wfi (probe_unicorn.py: invalid in this build)


class ArmCore:
    def __init__(self, image, *, cpu_hz=400_000_000, log=None, trace=None):
        # 400 MHz is the RZ/A1H ceiling; conditional clock per ftx1-firmware#119 is 384/64/32 MHz.
        self.image = image
        self.log = log or (lambda *_: None)
        self.trace = trace or (lambda *_: None)
        self.clock = VirtualClock(cpu_hz)
        self.uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)

        # VFPv3: hard-float FT8 decoder needs CP10/11 + FPEXC.EN
        self.uc.reg_write(UC_ARM_REG_C1_C0_2, 0x00F00000)
        self.uc.reg_write(UC_ARM_REG_FPEXC, 0x40000000)

        self._mapped = []
        self.map_ram(addrs.SRAM_BASE, addrs.SRAM_SIZE, quiet=True)
        self.uc.mem_write(addrs.IMAGE_BASE, image)

        self.gic = None                # set by board
        self.irq_injected = 0
        self._svc_base = 0
        self.undef_count = 0
        self.sleeping = False
        self.stop_reason = None
        self.invalid_insns = {}
        self.invalid_sites = {}         # word -> first pc
        self.PYLIB = {0xBDD64: self._py_memset}
        for off in (0x20820, 0x20834, 0x20848, 0x2085C, 0x20870):
            self.PYLIB[off] = self._py_wait_ready
        self.PYLIB[0x20940] = self._set_ctx_flag2      # wait [r0+2] loops
        self.PYLIB[0x20970] = self._set_ctx_flag3      # wait [r0+3] loops
        # twin loops on the other channel (beq branch of the same functions);
        # previously satisfied by a RAM-resident flag device whose memory
        # hooks slowed every guest load/store ~10x
        self.PYLIB[0x20950] = self._set_ctx_flag2
        self.PYLIB[0x20980] = self._set_ctx_flag3

        uc = self.uc
        # Slice budget: native block hook (synchronous uc_emu_stop, ~4x faster
        # than emu_start(count=), which hooks every instruction).  Falls back
        # to count= if the helper library cannot be loaded or built.
        self.blockctr = None
        self.last_executed = 0
        try:
            from .native import BlockCounter
            self.blockctr = BlockCounter(uc)
        except Exception as exc:          # pragma: no cover - fallback path
            self.log(f"[core] native block counter unavailable ({exc}); using count=")
        # SVC entry: native (BlockCounter's svc_hook, same writes) when the
        # helper library is there, else the Python hook below.
        if self.blockctr is None:
            uc.hook_add(UC_HOOK_INTR, self._on_intr)
        self._pin_pmu(image)
        # Kernel idle task (stock 0x7D61C..0x7D654) busy-polls a "work pending"
        # byte that only an interrupt can set, decrementing an idle counter.
        # On silicon that's free; here it was 99.8% of emulated instructions.
        # When the poll finds nothing to do (0x7D64C), end the slice: the
        # board charges the remaining budget as elapsed time, which lands on
        # the next scheduled event (timer tick, vsync, UART byte).
        self.idle_skips = 0
        self.idle_stop = False
        self.charge_insns = None
        self.deferred = None
        uc.hook_add(UC_HOOK_CODE, self._on_idle, begin=addrs.IMAGE_BASE + 0x7D64C,
                    end=addrs.IMAGE_BASE + 0x7D64C)
        self._h_invalid = uc.hook_add(UC_HOOK_INSN_INVALID, self._on_invalid_insn)
        # Full set/way cache maintenance loop (stock 0x3058) burns ~1M guest
        # instructions for hardware the TCG core does not model — skip it.
        uc.hook_add(UC_HOOK_CODE, self._skip_stock, begin=addrs.IMAGE_BASE + 0x3058,
                    end=addrs.IMAGE_BASE + 0x3058)
        # unicorn 2.1.x mis-translates Thumb IT blocks that contain 32-bit
        # conditional instructions (ITTT HS + stmhs.w + bhs.w in the stock
        # __aeabi_memset at 0xBDD64 mis-decodes as BL/invalid).  Replace the
        # affected compiler intrinsics with Python equivalents.
        for off, handler in self.PYLIB.items():
            uc.hook_add(UC_HOOK_CODE, handler, begin=addrs.IMAGE_BASE + off,
                        end=addrs.IMAGE_BASE + off)

    # Cycle counter: the firmware reads PMCCNTR (15 sites, e.g. 0x5D44) and
    # busy-waits on it (0x60400B20: PMCR |= 0xD, i.e. reset, enable, /64;
    # then 6 counts per us = 384 MHz).  Unicorn feeds it from the host clock,
    # so runs did not repeat byte for byte.  It now counts radio time.
    PMU_HZ = 384_000_000
    MRC_PMCCNTR, MCR_PMCR = 0x0E190F1D, 0x0E090F1C     # rX in bits 12-15, any cond

    def _pin_pmu(self, image):
        import unicorn.arm_const as A
        import re
        reads, writes = [], []
        for m in re.finditer(rb"[\x1c\x1d].[\x09\x19]\xee", image, re.S):
            off = m.start()
            w = struct.unpack_from("<I", image, off)[0]
            if off & 3:
                continue
            reg = getattr(A, f"UC_ARM_REG_R{(w >> 12) & 15}")
            if w & 0x0FFF0FFF == self.MRC_PMCCNTR:
                reads.append((addrs.IMAGE_BASE + off + 4, reg))
            elif w & 0x0FFF0FFF == self.MCR_PMCR:
                writes.append((addrs.IMAGE_BASE + off, reg))
        self.pmu_sites = (reads, writes)
        bc = self.blockctr
        if bc is not None:
            bc.pin_pmu(reads, writes, self.PMU_HZ, self.clock.ns_per_insn)
            return
        self._pmu = [0, 0]                     # zero, pmcr (Python fallback: slice-start time)
        cyc = lambda: int(self.clock.now_ns) * self.PMU_HZ // 1_000_000_000

        def rd(uc, _a, _s, reg):
            c = cyc() - self._pmu[0]
            fastuc.regs(uc).write(reg, (c >> 6 if self._pmu[1] & 8 else c) & 0xFFFFFFFF)

        def wr(uc, _a, _s, reg):
            v = fastuc.regs(uc).read(reg)
            if v & 4:
                self._pmu[0] = cyc()
            self._pmu[1] = v & ~6

        for (addr, reg) in reads:
            self.uc.hook_add(UC_HOOK_CODE, rd, reg, begin=addr, end=addr)
        for (addr, reg) in writes:
            self.uc.hook_add(UC_HOOK_CODE, wr, reg, begin=addr, end=addr)

    # stock offsets -> Python reimplementation (self-bound in __init__)
    PYLIB = {}

    @property
    def svc_count(self):
        """SVCs taken (diagnostics; the native count restarts with a restored snapshot)."""
        bc = getattr(self, 'blockctr', None)
        return getattr(self, '_svc_base', 0) + (bc.svc.count if bc is not None else 0)

    @svc_count.setter
    def svc_count(self, value):
        bc = getattr(self, 'blockctr', None)
        self._svc_base = value - (bc.svc.count if bc is not None else 0)

    # In real-time mode Unicorn's wall-clock timeout calls emu_stop from a
    # timer thread; a PC/CPSR rewrite done *inside* a hook can be lost when
    # that stop lands mid-hook (seen as garbage LR in the SVC entry at
    # 0x6040017C and jumps to 0x80001000).  With defer_control set, hooks
    # only record the control transfer and stop; run() applies it
    # synchronously between slices.
    defer_control = False

    def _goto(self, cpu, target):
        if self.defer_control:
            self.deferred = ("goto", target)
            cpu.emu_stop()
        else:
            fastuc.regs(cpu).write(UC_ARM_REG_PC, target)

    def _apply_deferred(self):
        kind, arg = self.deferred
        self.deferred = None
        if kind == "goto":
            self.uc.reg_write(UC_ARM_REG_PC, arg)
        elif kind == "svc":
            self._exception_enter(addrs.ARM_SVC, addrs.SVC_VECTOR, arg, set_i=True)

    def _skip_stock(self, cpu, _address, _size, _user):
        from unicorn.arm_const import UC_ARM_REG_LR
        self._goto(cpu, cpu.reg_read(UC_ARM_REG_LR))

    def _py_memset(self, cpu, _address, _size, _user):
        """__aeabi_memset(r0=dest, r1=n, r2=byte) at stock 0xBDD64."""
        rd = fastuc.regs(cpu).read
        dest, count, value = rd(UC_ARM_REG_R0), rd(UC_ARM_REG_R1), rd(UC_ARM_REG_R2)
        if count:
            cpu.mem_write(dest, bytes((value & 0xFF,)) * count)
        self._goto(cpu, rd(UC_ARM_REG_LR))

    # polled completion byte for each stock wait stub (QSPI/SPI channels the
    # VM does not model — treated as always complete)
    WAIT_FLAG = {0x20820: 0x607C0653, 0x20834: 0x607C0654, 0x20848: 0x607C0655,
                 0x2085C: 0x607C0656, 0x20870: 0x607C065B}

    def _py_wait_ready(self, cpu, address, _size, _user):
        from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC
        cpu.mem_write(self.WAIT_FLAG[address - addrs.IMAGE_BASE], b"\x01")
        self._goto(cpu, cpu.reg_read(UC_ARM_REG_LR))

    def _set_ctx_flag2(self, cpu, _address, _size, _user):
        """0x20940: `ldrb r1,[r0,#2]; cmp; beq` — mark ctx+2 complete."""
        from unicorn.arm_const import UC_ARM_REG_R0
        cpu.mem_write(cpu.reg_read(UC_ARM_REG_R0) + 2, b"\x01")

    def _set_ctx_flag3(self, cpu, _address, _size, _user):
        """0x20970: same for ctx+3."""
        from unicorn.arm_const import UC_ARM_REG_R0
        cpu.mem_write(cpu.reg_read(UC_ARM_REG_R0) + 3, b"\x01")

    # --- memory -----------------------------------------------------------
    def map_ram(self, base, size, quiet=False):
        base &= ~0xFFF
        size = (size + 0xFFF) & ~0xFFF
        for mbase, msize in self._mapped:
            if mbase <= base < mbase + msize or base <= mbase < base + size:
                return                  # already covered
        self.uc.mem_map(base, size)
        self._mapped.append((base, size))
        if not quiet:
            self.log(f"[mem] mapped {base:#010x}+{size:#x}")

    # --- register helpers ---------------------------------------------------
    @staticmethod
    def cpsr(uc):
        return fastuc.regs(uc).read(UC_ARM_REG_CPSR)

    def mode(self):
        return self.cpsr(self.uc) & 0x1F

    def interrupts_enabled(self):
        return not (self.cpsr(self.uc) & addrs.CPSR_I)

    def _exception_enter(self, mode, vector, lr, set_i=True, set_f=False):
        r = fastuc.regs(self.uc)
        cur = r.read(UC_ARM_REG_CPSR)
        new = (cur & ~(0x1F | addrs.CPSR_T)) | mode
        if set_i:
            new |= addrs.CPSR_I
        if set_f:
            new |= addrs.CPSR_F
        r.write(UC_ARM_REG_CPSR, new)
        r.write(UC_ARM_REG_SPSR, cur)
        r.write(UC_ARM_REG_LR, lr)
        r.write(UC_ARM_REG_PC, vector)

    def inject_irq(self):
        """Hardware-style IRQ entry (called between slices by the board)."""
        uc = self.uc
        cpsr = self.cpsr(uc)
        if cpsr & addrs.CPSR_I:
            return False
        if (cpsr & 0x1F) in (addrs.ARM_IRQ, addrs.ARM_FIQ, addrs.ARM_ABT, addrs.ARM_UND):
            return False                # inside a handler; it will re-enable
        self.irq_injected += 1
        pc = fastuc.regs(uc).read(UC_ARM_REG_PC)
        # Hardware IRQ entry: LR_irq = next+4; stock entry stub does sub lr,#4
        self._exception_enter(addrs.ARM_IRQ, addrs.IRQ_ENTRY, pc + 4, set_i=True)
        return True

    # --- hooks --------------------------------------------------------------
    def _on_intr(self, uc, intno, _user):
        # SVC (software interrupt) -> vector 0x08 with SVC-mode banks.
        # ARMv7-A takes SVC with CPSR.I set.  Upstream left IRQs enabled, so
        # an IRQ landing in the SVC prologue (whose handler itself does svc at
        # 0x1E4) clobbered LR_svc/SPSR_svc -> garbage LR at 0x6040017C.
        if getattr(self, 'blockctr', None) is not None:
            return                      # the native svc_hook does it (old saved radios replay this hook)
        pc = uc.reg_read(UC_ARM_REG_PC)
        if self.cpsr(uc) & addrs.CPSR_T:
            insn = struct.unpack("<H", bytes(uc.mem_read(pc - 2, 2)))[0]
            is_svc = insn & 0xFF00 == 0xDF00
        else:
            insn = struct.unpack("<I", bytes(uc.mem_read(pc - 4, 4)))[0]
            is_svc = insn & 0x0F000000 == 0x0F000000
        if intno == 2 and is_svc:
            self.svc_count += 1
            if self.defer_control:
                self.deferred = ("svc", pc)
                uc.emu_stop()
            else:
                self._exception_enter(addrs.ARM_SVC, addrs.SVC_VECTOR, pc, set_i=True)
            return
        self.log(f"[core] unexpected UC_HOOK_INTR intno={intno} pc={pc:#x}")

    def _on_invalid_insn(self, uc, _user):
        pc = uc.reg_read(UC_ARM_REG_PC)
        try:
            word = struct.unpack("<I", bytes(uc.mem_read(pc, 4)))[0]
        except UcError:
            word = 0
        if word in WFI_WORDS:
            self.sleeping = True
            return True                 # skip; main loop fast-forwards time
        n = self.invalid_insns.get(word, 0) + 1
        self.invalid_insns[word] = n
        self.invalid_sites.setdefault(word, pc)
        if n <= 5:
            self.log(f"[core] invalid insn {word:#010x} @ {pc:#010x} — skipping")
        return True

    idle_skip_enabled = True

    def _on_idle(self, uc, _address, _size, _user):
        """At 0x7D64C the idle task is about to loop back and re-poll its
        work-pending byte at [r4] (0x607C05D1, set by the tick handler at
        0x7D6B8).  Only fast-forward when that byte is really still clear;
        otherwise let the loop run so the kernel processes the tick."""
        if not self.idle_skip_enabled:
            return
        r4 = fastuc.regs(uc).read(UC_ARM_REG_R4)
        if uc.mem_read(r4, 1)[0]:
            return
        if self.gic is not None and self.gic.deliverable():
            # an interrupt is already waiting: hand control back at once and
            # charge (almost) no time, so it is taken now, as on silicon
            self.charge_insns = 16
            uc.emu_stop()
            return
        self.idle_skips += 1
        self.sleeping = True
        self.idle_stop = True
        uc.emu_stop()

    IDLE_LOOP_INSNS = 6                 # ldrb/cmp/beq + cmp/subne/b per poll

    def credit_idle(self, insns):
        """Count the idle loop down as if it had spun for `insns` instructions
        (r0 saturates at 0, exactly like stock subne)."""
        r = fastuc.regs(self.uc)
        r.write(UC_ARM_REG_R0, max(0, r.read(UC_ARM_REG_R0) - insns // self.IDLE_LOOP_INSNS))

    # --- execution ----------------------------------------------------------
    def run(self, count=2_000_000, timeout_us=0):
        """Execute one slice; returns False when the CPU should be slept.

        count>0: exact instruction budget (deterministic, ~5x slower: Unicorn
        counts with a per-instruction hook).  count=0 + timeout_us: run
        uncounted for at most timeout_us of host time (real-time mode)."""
        self.sleeping = False
        self.stop_reason = None
        pc = fastuc.regs(self.uc).read(UC_ARM_REG_PC)
        if self.cpsr(self.uc) & addrs.CPSR_T:
            pc |= 1
        try:
            bc = self.blockctr
            if bc is not None:
                bc.svc.defer = 1 if self.defer_control else 0
                if getattr(bc, 'pmu', None) is not None:
                    bc.pmu.base_ns = int(self.clock.now_ns)   # float after some skip_to()s
            if bc is not None and count:
                bc.arm(count)
                self.uc.emu_start(pc, 0, timeout=timeout_us)
                self.last_executed = bc.executed
            else:
                if bc is not None:
                    bc.ctr.executed = 0     # cycle counter: time inside this slice
                self.uc.emu_start(pc, 0, timeout=timeout_us, count=count)
                self.last_executed = count
            if bc is not None and bc.svc.deferred:
                bc.svc.deferred = 0
                self.deferred = ("svc", bc.svc.deferred_pc)
            if self.deferred is not None:
                self._apply_deferred()
        except UcError as exc:
            self.stop_reason = f"{exc} @ pc={self.uc.reg_read(UC_ARM_REG_PC):#x}"
            return False
        return True
