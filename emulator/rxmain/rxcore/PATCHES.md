# librxcore: provenance and changes

The CPU is the RX instruction interpreter from the GNU simulator: `sim/rx`
plus `opcodes/rx-decode.c` from **GDB 15.1** (Ubuntu source package
`gdb_15.1.orig.tar.xz`), GPL-3.0-or-later (see COPYING3).

Changes to upstream files:
- `rx.c`: `INT #255` is a normal vector (upstream treats it as a semihosting syscall).
- `reg.c`: reserved/later control registers (e.g. EXTB, which this firmware sets) are stored instead of calling `abort()`.
- `rx.c`, FLOAT_OP: the RXv2 three-operand FSUB, FADD and FMUL (`rd = src2 op src`) read their two sources from the right operands. Upstream read them as the two-operand form, so a difference came out wrong: MAIN's tuning voltage for the receive filters was off by it.

New files (KN0ME-FTX-1):
- `mem.c`: replaces upstream's memory. 4 KiB page table; RAM/flash on the fast path; everything else goes to host MMIO callbacks at the access's real width. Decode cache with invalidation on writes. Watchpoints (`rxc_detach`/`rxc_attach`).
- `rxcore.c`: run loop with instruction budget, host-driven interrupt line (ICU picks the winner, the core takes it per PSW.I/IPL and acks back), WAIT handling, register access, a small disassembler built on the decoder's syntax templates.
- `compat/`: minimal stand-ins for binutils headers.

Not yet implemented: RXv2-only DSP/atomic opcodes (EMACA, MSBHI, MOVLI/MOVCO, …). Stock MAIN hasn't needed them so far.
- `rx.c`/`rxcore.c`: `_setjmp`/`_longjmp` instead of `setjmp`/`longjmp`. The core sets a jump point per instruction; macOS's `setjmp` also saves the signal mask (a system call), which made MAIN ~6x slower on macOS than Linux.
- Speed (Linux, stock MAIN: 36 -> 66 MIPS): `rxc_run` arms the jump point once per call, not per instruction; `decode_opcode` is `__attribute__((flatten))` and the build uses `-O3 -flto -fno-semantic-interposition`, so the operand/flag helpers inline into the interpreter.
- Time base: built with `-DCYCLE_ACCURATE`, so the run budget and emulated time follow the simulator's per-instruction cycle model (RXv1 tables, close to the RX651). This firmware averages ~1.65 cycles per instruction, so a real 120 MHz RX651 retires ~72 M instructions/s, not 120 M.
- Speed (same behaviour: the same cycles, instructions and memory, checked against the previous library over a boot and a workload of both halves):
  - `mem.c`: guest loads and stores of 1, 2 and 4 bytes copy with fixed sizes; a `memcpy` with a run-time size was a libc call on every access (~8%).
  - `cpu.h`/`reg.c`: `trace`, `verbose` and `enable_counting` are constants 0 (nothing ever set them), so the interpreter's checks compile away (~7%).
  - `build.sh`: profile-guided optimisation from `rx.profdata` (~30%). `build.sh --train` rebuilds the profile from `train.py` (SQ9PD V5 boots and runs in one process). A compiler that refuses the profile gets a plain build.
  Together MAIN runs ~1.7x faster than before (2 s of radio time, MAIN alone: 1.76 s -> 1.04 s on an M5 Max).
- Loop fast path (`src/accel.inc`, included by `rx.c`; hooked in `rxc_run`): half of MAIN's instructions were two loops in Yaesu's code, the 196 software timers at 0xFFEA5039 and a 21-entry threshold search at 0xFFEC7A66. At the loop head one iteration is done in C:
  - the data (r1, r14, r15 and the memory writes, in the interpreter's order) from the loop's semantics;
  - the timing (cycles, instruction count, PSW, `rt`, `m2m`, `fast_return`, `link_register`, `branch_alignment_penalty`, the flag masks) learned from the interpreter, which runs the first iteration of each path from each timing state, and replayed;
  - each learning iteration checks the C result against the interpreter's and that nothing else in `regs` changed; a mismatch turns the loop's fast path off for good (`rxc_accel_fail`).
  It runs only for whole continuing iterations that fit the slice's budget, with no interrupt pending, on plain RAM/flash pages, and when the loop's code bytes match Yaesu's (SQ9PD V5 and KN0ME MAIN). `RXC_ACCEL=0` turns it off. MAIN alone, 1 s of radio: 0.76 s -> 0.37 s with the profile retrained (`build.sh --train`); memory and core state identical with it on and off, over 4 s of MAIN and a from-reset run of both halves.
