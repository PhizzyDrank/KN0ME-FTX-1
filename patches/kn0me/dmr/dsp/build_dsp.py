"""Build the EXPERIMENTAL DMR receive block into a raw DSP image, for desk tests only.  It writes no SFL.

    .venv/bin/python patches/kn0me/dmr/dsp/build_dsp.py --stock IFDSP.bin --tools DIR/bin
--stock: the decoded stock IFDSP V01-10 image.  --tools: bin folder of the Zephyr xtensa-nxp_rt600_adsp toolchain.
Output: build/experimental/dmr/{dmr.elf,block.bin,ifdsp_dmr_test.bin}.  package.py makes the SFL, after the tests.
"""
import argparse, hashlib, pathlib, struct, subprocess
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[3]; OUT = ROOT / 'build/experimental/dmr'
STOCK_LEN, HIFI_OFF, HIFI_BASE, FLASH, TABLE = 0x836FC, 0x21E88, 0x200000, 0x08000000, 0x113C
BASE, END = 0x1A8000, 0x1B8000
HOOKS = [(0x21F3AE, 0x236210, 'dmr_fir_hook'), (0x223EA0, 0x228EE4, 'dmr_task_hook')]


def call8(pc, target):
    off = target - ((pc & ~3) + 4)
    if off & 3 or not -0x80000 <= off < 0x80000: raise SystemExit(f'call8 {pc:#x} -> {target:#x}: out of reach')
    return ((off >> 2 & 0x3FFFF) << 6 | 0x25).to_bytes(3, 'little')


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--stock', required=True); ap.add_argument('--tools', required=True)
    ap.add_argument('--slots', type=int, default=3, choices=(1, 2, 3)); a = ap.parse_args()
    stock = pathlib.Path(a.stock).read_bytes()
    if len(stock) != STOCK_LEN: raise SystemExit('not the stock IFDSP V01-10 image')
    OUT.mkdir(parents=True, exist_ok=True); T = str(pathlib.Path(a.tools) / 'xtensa-nxp_rt600_adsp_zephyr-elf-')
    src = [HERE / 'hook.S', HERE / 'glue.c', HERE.parent / 'dmr-rx/dmr_fe.c', HERE.parent / 'dmr-rx/dmr_rx.c', HERE.parent / 'dmr-rx/level.c', HERE / 'mem.c']
    elf = OUT / 'dmr.elf'
    objs = []
    for f in src:                                  # compile and link apart: the gcc driver would add its own linker script
        o = OUT / (f.stem + '.o'); objs.append(o)
        subprocess.run([T + 'gcc', '-c', '-O2', '-Wall', '-Wextra', '-Werror', '-ffreestanding', '-fno-builtin', '-mlongcalls', '-mtext-section-literals',
                        '-fno-tree-loop-distribute-patterns', '-fno-common', f'-DDMR_SLOTS={a.slots}', '-o', o, f], check=True)
    subprocess.run([T + 'ld', '-T', HERE / 'block.ld', '-Map', OUT / 'dmr.map', '--orphan-handling=error', '-e', 'dmr_fir_hook', '-o', elf, *objs], check=True)
    subprocess.run([T + 'objcopy', '-O', 'binary', elf, OUT / 'block.bin'], check=True)
    sym = {l.split()[2]: int(l.split()[0], 16) for l in subprocess.run([T + 'nm', elf], capture_output=True, text=True, check=True).stdout.splitlines() if len(l.split()) == 3}
    block = (OUT / 'block.bin').read_bytes(); block += bytes(-len(block) % 4)
    img = bytearray(stock); runs = []

    def put(off, old, new, what):
        if bytes(img[off:off + len(old)]) != old: raise SystemExit(f'{what}: unexpected stock bytes at {off:#x}')
        img[off:off + len(new)] = new; runs.append((off, len(new), what))
    for pc, old, name in HOOKS:
        put(pc - HIFI_BASE + HIFI_OFF, call8(pc, old), call8(pc, sym[name]), name)
    put(TABLE, struct.pack('<3I', 0x0806187C, 0, 0), struct.pack('<3I', FLASH + len(stock), BASE, len(block)), 'boot copy entry')
    img += block
    # every changed byte must be inside a declared run, and nothing may overlap the block's RAM
    ok = set(i for o, n, _ in runs for i in range(o, o + n))
    if [i for i in range(len(stock)) if img[i] != stock[i] and i not in ok]: raise SystemExit('undeclared change')
    bss = [l for l in subprocess.run([T + 'size', '-A', elf], capture_output=True, text=True).stdout.splitlines() if l.startswith('.bss')][0].split()
    if int(bss[1]) + int(bss[2]) > END: raise SystemExit('block too big')
    (OUT / 'ifdsp_dmr_test.bin').write_bytes(img)
    for o, n, w in runs: print(f'  {o:#08x} {n:3d} bytes  {w}')
    print(f'  {len(stock):#08x} {len(block)} bytes appended; RAM {BASE:#x}-{int(bss[1]) + int(bss[2]):#x}')
    print('  test image sha256', hashlib.sha256(img).hexdigest()[:16], '(not an SFL, not for the radio)')


if __name__ == '__main__': main()
