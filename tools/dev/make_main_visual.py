#!/usr/bin/env python3
"""VISUALIZER: which picture of the received audio stands right of AGC in the single layout, MAIN's half
-> patches/kn0me/main/160_visualizer.json.

One choice for every mode, in the row that was AUDIO BARS: NAMES.  Kept in AT, a saved byte nobody uses: NAMES' number + 1;
0, what a radio has that never chose: BARS if it had AUDIO BARS on (A-COLOR's byte, bit 7), else FILTER, the picture there was before.
In C4FM DV METER (A-COLOR's byte, bit 6: off) says whether the digital meter stands there, or this.

To the display (make_main_line.py): NAMES' number, bits 0-1 in data 0x86 bits 6-7, bit 2 in data 0x87 bit 7; the digital meter's picture + 1
(make_main_boxes.py, LOOKS), 0 while DV METER is off, in data 0x85 bits 4-5.

    .venv/bin/python tools/dev/make_main_visual.py [-v]"""
import json, struct, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools/dev'), str(ROOT / 'emulator/rxmain')]
FLASH, BASE, END = 0xFFE80000, 0xFFFBF200, 0xFFFBF600                       # blank flash behind make_main_line.py's SENDS
FRAME, GET, KNOB = (BASE + 4 * i for i in range(3))
NAMES = ['OFF', 'BARS', 'LINE', 'MIRROR', 'WAVE', 'FILTER']
BANNER = NAMES                                                              # the home screen's box has 8 letters
AT, W_SHOWN = 0x509D, 0x4CC                                                 # the saved byte ; the display's report of a held picture: NAMES[1 + n] (style.c)
OFF_AT, TURN = 0x4AE2, 0x85FFF1                                             # A-COLOR's byte ; our RAM, for the knob


def image():
    import make_main_pmg as P, make_main_custom as M
    from make_main_meters import V_PIC
    lab, call, jump, lb, sb, imm, cmpi, addi, subi, andi, shr, ld, st, push, pop, b, RET, li = (getattr(P, n) for n in
        'lab call jump lb sb imm cmpi addi subi andi shr ld st push pop b RET li'.split())
    assert TURN not in (M.BARS, M.PARKED, M.AWAKE, M.DARK, M.LIVE)
    prog = [
        jump('FRAMEX'), jump('GETX'), jump('KNOBX'),
        # -> r1 = NAMES' number << 2 | the digital meter's picture + 1, 0 while DV METER is off (r14 used)
        lab('FRAMEX'), push(2, 2), call('GETX'), P.shl(1, 2), P.mov(1, 2), *ld(1, OFF_AT), shr(1, 6), andi(1, 1), ('beq', 'fr1'), imm(1, 0), ('bra', 'fr2'),
        lab('fr1'), *ld(1, V_PIC), addi(1, 1), lab('fr2'), P.orr(2, 1), pop(2, 2), RET,
        # -> r1 = NAMES' number (r14 used)
        lab('GETX'), *ld(1, AT), cmpi(1, 0), ('beq', 'ge1'), cmpi(1, len(NAMES) + 1), ('bgeu', 'ge1'), subi(1, 1), RET,
        lab('ge1'), *ld(1, OFF_AT), shr(1, 7), ('bne', 'ge2'), imm(1, NAMES.index('FILTER')), RET, lab('ge2'), imm(1, NAMES.index('BARS')), RET,
        # a click of the knob on it
        lab('KNOBX'), call('GETX'), *st(TURN, 1), li(3, TURN), imm(2, len(NAMES) - 1), imm(1, 0), call(M.KNOB_STEP), *ld(1, TURN),
        lab('PUT'), addi(1, 1), *st(AT, 1), RET,
        # the box was held (style.c): r1 = 0 at the report's press, r2 = its new picture
        lab('HOLD'), cmpi(1, 0), ('bne', 'ho9'), P.mov(2, 1), call('PUT'), b('fb1ab80b'), jump(M.SAVE_IN), lab('ho9'), RET,
        *[x for n in range(1, len(NAMES)) for x in (lab('H%d' % n), imm(2, n), ('bra', 'HOLD'))]]
    keep = P.prog, P.BASE; P.prog, P.BASE = prog, BASE
    try: code, at = P.image()
    finally: P.prog, P.BASE = keep
    return code[:at['GROUPS'] - BASE], at


def main(show=False):
    code, at = image(); v5 = (ROOT / 'firmware/decoded/main_sq9pd_v5.bin').read_bytes(); assert BASE + len(code) <= END
    assert v5[BASE - FLASH:][:len(code)] == b'\xff' * len(code)
    import make_main_pmg as P
    runs = [['0x%08X' % BASE, 'ff' * len(code), code.hex()]]
    for n in range(1, len(NAMES)):
        a = P.KEYS + 4 * (W_SHOWN + n - 1); assert struct.unpack_from('<I', v5, a - FLASH)[0] == P.NOTHING
        runs.append(['0x%08X' % a, struct.pack('<I', P.NOTHING).hex(), struct.pack('<I', at['H%d' % n]).hex()])
    (ROOT / 'patches/kn0me/main/160_visualizer.json').write_text(json.dumps({'name': 'VISUALIZER: the picture right of AGC (MAIN)',
        'description': 'Built by tools/dev/make_main_visual.py.', 'runs': runs}, indent=1) + '\n')
    if show:
        import ctypes as C; from rxcpu import RXCPU
        cpu = RXCPU(); buf = cpu.map(BASE & ~0xFFF, 0x1000); C.memmove(C.addressof(buf) + (BASE & 0xFFF), code, len(code)); print(cpu.dis(BASE, 120))
    print(len(code), 'bytes to', hex(BASE + len(code)))


if __name__ == '__main__': main('-v' in sys.argv)
