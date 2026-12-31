"""Build the EXPERIMENTAL DMR + NXDN + P25 receive block into raw DSP images, for desk tests only.  It writes no SFL.

    .venv/bin/python patches/kn0me/dv/dsp/build_dsp.py [--mode dmr|nxdn48|nxdn96|p25|auto|off|all] [--slots 1|2|3]
One image per start-up mode (they differ in that setting only), in build/experimental/dv/<mode>/.  Inputs: see ../../dmr/inputs.py.
"""
import argparse, hashlib, pathlib, re, struct, subprocess, sys
HERE = pathlib.Path(__file__).resolve().parent; DMR = HERE.parents[1] / 'dmr'; sys.path[:0] = [str(DMR), str(DMR / 'dsp')]
import inputs
import importlib.util as iu
s = iu.spec_from_file_location('dmr_build', DMR / 'dsp/build_dsp.py'); base = iu.module_from_spec(s); s.loader.exec_module(base)   # addresses and the call8 encoder
HOOKS = base.HOOKS + [(0x21F750, 0x228AD4, 'fus_hook'),            # each Fusion symbol
                      (0x2223AE, 0x22DF2C, 'lev_hook'),            # LEVEL: 4 ms of each receiver's audio
                      (0x21BA49, 0x21B8CC, 'agc_hook'),            # the AGC's gain, for WIDGET's AGC
                      (0x22DAF9, 0x22DDD4, 'af_append'), (0x22DB80, 0x22DDD4, 'af_append'),        # the audio picture twice as often (af.c)
                      (0x22DBD5, 0x22CB38, 'af_fft'), (0x22DC3F, 0x22CB38, 'af_fft')]
OUT = inputs.ROOT / 'build/experimental/dv'; MODES = {'off': 0, 'dmr': 1, 'nxdn48': 2, 'nxdn96': 3, 'p25': 4, 'auto': 5}


def build(mode, slots, probe=False):
    out = OUT / (mode + '_probe' * probe); out.mkdir(parents=True, exist_ok=True); T = str(inputs.TOOLS / 'xtensa-nxp_rt600_adsp_zephyr-elf-')
    stock = (inputs.IN / 'ifdsp.bin').read_bytes()
    if len(stock) != base.STOCK_LEN: raise SystemExit('not the stock IFDSP V01-10 image')
    src = [DMR / 'dsp/hook.S', HERE / 'glue.c', HERE / 'af.c', DMR / 'dmr-rx/dmr_fe.c', DMR / 'dmr-rx/dmr_rx.c', DMR / 'dmr-rx/level.c', HERE.parent / 'rx/dv_fe.c', HERE.parent / 'rx/p25_rx.c', HERE.parent / 'rx/nxdn_rx.c', DMR / 'dsp/mem.c', HERE.parent / 'level/leveler.c', HERE.parent / 'level/leveler.S']
    elf = out / 'dv.elf'; objs = []
    for f in src:
        o = out / (f.name + '.o'); objs.append(o); opt = '-O3' if f.stem in ('dmr_fe', 'dv_fe') else '-O2'
        subprocess.run([T + 'gcc', '-c', opt, '-Wall', '-Wextra', '-Werror', '-ffreestanding', '-fno-builtin', '-mlongcalls', '-mtext-section-literals',
                        '-fno-tree-loop-distribute-patterns', '-fno-common', f'-DDV_SETTING={slots << 4 | MODES[mode]}', *['-DDV_PROBE'] * probe, '-o', o, f], check=True)
    # Yaesu's program neither uses nor saves the MAC16 accumulator, so code that runs in the audio interrupt must not use it.
    for o in objs:
        if o.name.split('.')[0] not in ('dmr_rx', 'p25_rx', 'nxdn_rx') and re.search(r'\t(mula?\.[ad]|umul\.a|muls\.|[wrx]sr\.acc)', subprocess.run([T + 'objdump', '-d', o], capture_output=True, text=True, check=True).stdout):
            raise SystemExit(f'{o.name} uses the MAC16 accumulator in interrupt code')
    libgcc = subprocess.run([T + 'gcc', '-print-libgcc-file-name'], capture_output=True, text=True, check=True).stdout.strip()
    subprocess.run([T + 'ld', '-T', DMR / 'dsp/block.ld', '-Map', out / 'dv.map', '--orphan-handling=error', '-e', 'dmr_fir_hook', '-o', elf, *objs, libgcc], check=True)
    subprocess.run([T + 'objcopy', '-O', 'binary', elf, out / 'block.bin'], check=True)
    sym = {l.split()[2]: int(l.split()[0], 16) for l in subprocess.run([T + 'nm', elf], capture_output=True, text=True, check=True).stdout.splitlines() if len(l.split()) == 3}
    block = (out / 'block.bin').read_bytes(); block += bytes(-len(block) % 4); img = bytearray(stock); runs = []

    def put(off, old, new, what):
        if bytes(img[off:off + len(old)]) != old: raise SystemExit(f'{what}: unexpected stock bytes at {off:#x}')
        img[off:off + len(new)] = new; runs.append((off, len(new), what))
    for pc, old, name in HOOKS: put(pc - base.HIFI_BASE + base.HIFI_OFF, base.call8(pc, old), base.call8(pc, sym[name]), name)
    put(base.TABLE, struct.pack('<3I', 0x0806187C, 0, 0), struct.pack('<3I', base.FLASH + len(stock), base.BASE, len(block)), 'boot copy entry')
    img += block; ok = {i for o, n, _ in runs for i in range(o, o + n)}
    if [i for i in range(len(stock)) if img[i] != stock[i] and i not in ok]: raise SystemExit('undeclared change')
    end = sym['block_bss_end']
    if end > base.END or base.BASE + len(block) > sym['block_bss']: raise SystemExit(f'block too big: ends at {end:#x}')
    (out / 'ifdsp_test.bin').write_bytes(img)
    print(f'{mode:7s} {len(block)} bytes appended; RAM {base.BASE:#x}-{end:#x} ({end - base.BASE} bytes, {base.END - end} left); changed in place: {", ".join(f"{o:#x}+{n}" for o, n, _ in runs)}; image sha256 {hashlib.sha256(img).hexdigest()[:16]}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--mode', default='all', choices=[*MODES, 'all']); ap.add_argument('--slots', type=int, default=3, choices=(1, 2, 3)); ap.add_argument('--probe', action='store_true', help='a test build that reports level, syncs and voice frames (glue.c)'); a = ap.parse_args()
    for m in MODES if a.mode == 'all' else [a.mode]: build(m, a.slots, a.probe)
