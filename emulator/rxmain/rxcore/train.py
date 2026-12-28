"""Training run for librxcore's profile (build.sh --train): a whole radio
(SQ9PD V5, MAIN in this process) boots and runs a few seconds of radio time
on the instrumented library given as argv[1]."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'emulator')); sys.path.insert(0, str(ROOT / 'emulator/rxmain'))
import rxcpu
rxcpu.RXCPU.__init__.__defaults__ = (sys.argv[1],)
from controls import IMAGES, Panel
from radio import Radio
disp, main = IMAGES['sq9pd']
r = Radio(display_image=str(disp), main_image=str(main), two_core=False)
r.run(10000)
p = Panel(r)
p.key('MAIN/SUB'); p.key('BAND'); p.tap(30, 250); p.dial(+5)
r.cat_write(b'FA014200000;MD02;'); r.run(500)
r.signals(True, tx=True); r.run(1000)
print('trained:', r.main.insns, 'MAIN instructions')
