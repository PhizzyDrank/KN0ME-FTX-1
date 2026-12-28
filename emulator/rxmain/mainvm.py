"""MAIN board (Renesas RX651) VM: CPU core + memory map + peripherals."""
from pathlib import Path as _P
_ROOT = _P(__file__).resolve().parents[2]
import sys, collections
sys.path.insert(0, str(_ROOT / 'emulator/rxmain'))
from rxcpu import RXCPU
from periph import Periph
from icu import ICU
from sci import SCI
from adc import ADC
import heapq

IMG = str(_ROOT / 'firmware/decoded/main.bin')


class MainVM:
    def __init__(self, image=None):
        img = open(image or IMG, 'rb').read()
        self.cpu = cpu = RXCPU()
        cpu.map(0xFFE80000, 0x180000, img, readonly=True)   # code flash
        cpu.map(0x00000000, 0x40000)                         # RAM
        cpu.map(0x00800000, 0x60000)                         # expansion RAM
        cpu.map(0x00100000, 0x8000, fill=0xFF)               # data flash
        self.p = Periph(cpu)
        cpu.set_mmio(self.p.read, self.p.write)
        cpu.reset()
        self.insns = 0
        self.icu = ICU(self.p, cpu)
        self.now = 0.0                 # ns of emulated time
        self.events = []               # (t_ns, seq, fn)
        self.seq = 0
        self.ns_per_insn = 1e9 / 120e6 # per budget unit: one ICLK cycle (core built CYCLE_ACCURATE)
        self.cycles = 0
        self.waits = 0
        self.sci = {ch: SCI(self, ch) for ch in range(10)}
        self.adc = ADC(self)
        self.at(100_000, self._tpu0)
        self.at(400_000_000, self._tpu3)

    # --- time ---------------------------------------------------------
    def at(self, t, fn):
        heapq.heappush(self.events, (t, self.seq, fn)); self.seq += 1

    def _tpu0(self, t):
        if self.p.mem.get(0x88100, 0) & 1:          # TSTR.CST0
            self.icu.request(130)
        self.at(t + 100_000, self._tpu0)           # PCLKB/16, TGRA 374 -> 100 us

    def _tpu3(self, t):
        if self.p.mem.get(0x88100, 0) & 8:          # TSTR.CST3
            self.icu.request(143)
        self.at(t + 400_000_000, self._tpu3)

    def run_ms(self, ms):
        end = self.now + ms * 1e6
        while self.now < end:
            nxt = min(self.events[0][0], end)
            budget = max(1, int((nxt - self.now) / self.ns_per_insn))
            reason, done = self.cpu.run(budget)
            self.insns += self.cpu.last_insns
            self.cycles += done
            self.now += done * self.ns_per_insn
            if reason == 1:                       # WAIT: sleep to next event
                self.waits += 1
                self.now = max(self.now, nxt)
            elif reason:
                return reason
            while self.events and self.events[0][0] <= self.now:
                t, _, fn = heapq.heappop(self.events)
                fn(t)
        return 0

    def run(self, n):
        reason, done = self.cpu.run(n)
        self.insns += self.cpu.last_insns
        self.cycles += done
        self.now += done * self.ns_per_insn
        return reason

    def stall_report(self, samples=40, step=5000):
        pcs = collections.Counter()
        for _ in range(samples):
            r = self.run(step)
            pcs[self.cpu.reg('pc')] += 1
            if r:
                return f'stopped reason={r} pc={self.cpu.reg("pc"):#x} stop_pc={self.cpu.stop_pc:#x} code={self.cpu.stop_code:#x}'
        hot = [(hex(a), n, hex(v)) for k, a, n, v in list(self.p.last)[-6:]]
        return f'pcs={[hex(p) for p, _ in pcs.most_common(4)]} last_mmio={hot}'


if __name__ == '__main__':
    import time
    vm = MainVM()
    ms = float(sys.argv[1]) if len(sys.argv) > 1 else 200
    t0 = time.time(); r = vm.run_ms(ms); dt = time.time() - t0
    for ch, u in vm.sci.items():
        if u.tx: print(f'SCI{ch} tx {len(u.tx)} bytes: {bytes(u.tx[:96]).hex(" ")}')
    print(f'{ms} ms emulated in {dt:.1f}s; insns {vm.insns} reason {r} pc {vm.cpu.reg("pc"):#x} waits {vm.waits} irqs taken {vm.icu.taken}')
    print(vm.stall_report())
    print('mmio touched:', len(vm.p.reads) + len(vm.p.writes))
