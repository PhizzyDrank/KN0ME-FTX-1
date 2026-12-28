"""Decode your firmware files (docs/BUILDING.md) into firmware/decoded/ and the IF DSP's inputs."""
import pathlib, subprocess, sys
import kn0me_build as cb
FW, k = cb.ROOT / 'firmware', cb.key(); OUT = FW / 'decoded'; OUT.mkdir(parents=True, exist_ok=True)
for folder, tail in (('stock', ''), ('sq9pd-v5', '_sq9pd_v5')):
    for part, file in (('display', 'FTX-1_DISPLAY_V0110.SFL'), ('main', 'FTX-1_MAIN_V0113.SFL')):
        src, out = FW / folder / file, OUT / f'{part}{tail}.bin'
        if out.exists(): continue
        if not src.exists(): sys.exit(f'{src.relative_to(cb.ROOT)} is missing: docs/BUILDING.md')
        raw = cb.sfl_decode(src.read_bytes(), k); out.write_bytes(raw if part == 'display' else cb.srec_map(cb.srec_parse(raw))); print('decoded', out.name)
if not (cb.ROOT / 'build/experimental/dv/inputs/ifdsp.bin').exists(): subprocess.run([sys.executable, 'patches/kn0me/dmr/make_inputs.py'], cwd=cb.ROOT, check=True)
