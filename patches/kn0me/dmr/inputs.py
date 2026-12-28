"""Where the private test inputs live (gitignored, never committed)."""
import pathlib,sys
ROOT=pathlib.Path(__file__).resolve().parents[3]; IN=ROOT/'build/experimental/dv/inputs'; WORK=ROOT/'build/experimental/dv/work'; WORK.mkdir(parents=True,exist_ok=True)
TOOLS=IN/'tc/x/xtensa-nxp_rt600_adsp_zephyr-elf/bin'; OBJDUMP=str(TOOLS/'xtensa-nxp_rt600_adsp_zephyr-elf-objdump')
HERE=pathlib.Path(__file__).resolve().parent
for p in ('dmr-rx','dsp-tools'): sys.path.insert(0,str(HERE/p))
def data(n): return str(IN/n)
import atexit,os
def temp(n,b):
    """a work file of this process only (tests run side by side); removed at exit"""
    p=WORK/f'{os.getpid()}-{n}'; p.write_bytes(b); atexit.register(lambda:p.unlink(missing_ok=True)); return str(p)
