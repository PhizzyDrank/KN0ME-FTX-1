"""Disassemble MAIN (RX651).  Usage: main_dis.py ADDR:COUNT [ADDR:COUNT ...] [--image FILE]

    .venv/bin/python tools/dev/main_dis.py 0xFFEDBBBC:60
Default image: SQ9PD V5's MAIN, before our patches.  Our own code: --image build/main_kn0me.bin
"""
import sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'emulator/rxmain'))
from rxcpu import RXCPU
args = sys.argv[1:]
image = ROOT / 'firmware/decoded/main_sq9pd_v5.bin'
if '--image' in args:
    i = args.index('--image'); image = pathlib.Path(args[i + 1]); del args[i:i + 2]
if not args: sys.exit(__doc__)
cpu = RXCPU(); cpu.map(0xFFE80000, 0x180000, image.read_bytes(), readonly=True)
for a in args:
    addr, _, n = a.partition(':')
    print('==', addr); print(cpu.dis(int(addr, 16), int(n or 20)))
