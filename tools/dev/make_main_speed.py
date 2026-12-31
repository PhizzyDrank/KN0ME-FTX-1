#!/usr/bin/env python3
"""FAST3 and FAST4 in the scope's SPEED, MAIN's half -> patches/kn0me/main/170_scope_speed.json.

Yaesu keeps the speed in one saved byte (AT), 0-4 FINE1 ... FAST2; STOP is a flag beside it, sent, shown and asked for by CAT as 5.  So FAST3 is 6 and
FAST4 7, in the byte, in the frames, in CAT's SS00n and in the touch codes (0x40 + n); in the pick the knob goes FAST2, FAST3, FAST4, STOP.
The byte is checked at power-up (make_main_safe.py, RANGES).

    .venv/bin/python tools/dev/make_main_speed.py [-v]"""
import json, struct, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools/dev'), str(ROOT / 'emulator/rxmain')]
FLASH, BASE, END = 0xFFE80000, 0xFFFBF600, 0xFFFBF800                       # blank flash behind make_main_visual.py's
AT = 0x5038
NAMES = ['FINE1', 'FINE2', 'FINE3', 'FAST1', 'FAST2', 'STOP', 'FAST3', 'FAST4']
ORDER = [0, 1, 2, 3, 4, 6, 7, 5]                                            # the pick's, as the keys stand
CTX, CURSOR, POPUP, PICK = 0x83B1D0, 139225, 138614, 13                     # the screen's record: the knob's place in a pick ; which pick is open
MARKED, SHOWN, TAPPED = 0xFFF3050F, 0xFFF305E1, 0xFFEEE205
KNOB_AT, CAT_AT = 0xFFF2D161, 0xFFEB66C7


def image():
    import make_main_pmg as P
    lab, call, jump, lb, sb, ll, li, imm, cmpi, andi, add, b, RET = (getattr(P, n) for n in 'lab call jump lb sb ll li imm cmpi andi add b RET'.split())
    rec = lambda off: [li(14, CTX), ll(14, 14), li(15, off), add(15, 14)]
    v5 = (ROOT / 'firmware/decoded/main_sq9pd_v5.bin').read_bytes()
    his = {n: struct.unpack_from('<I', v5, P.KEYS + 4 * (0x40 + n) - FLASH)[0] for n in (6, 7)}      # another pick's keys
    prog = [
        # the knob in the pick, r1 = its clicks (a signed byte)
        lab('KNOB'), b('cf11'), *rec(CURSOR), lb(14, 2), andi(2, 7), li(15, 'POS'), b('fecf22'), add(2, 1),
        cmpi(1, 0), ('bge', 'kn1'), imm(1, 0), lab('kn1'), cmpi(1, 7), ('ble', 'kn2'), imm(1, 7), lab('kn2'),
        li(15, 'CODE'), b('fecf12'), sb(2, 14), imm(1, PICK), call(MARKED), jump(SHOWN),
        # CAT SS00n;, r1 = n: 5 and what is none go Yaesu's way
        lab('CAT'), cmpi(1, 5), ('beq', 'ca1'), cmpi(1, 8), ('bgeu', 'ca1'), jump(CAT_AT + 4), lab('ca1'), jump(0xFFEB66DE),
        # the two keys: r1 = 0 let go
        *[x for n in (6, 7) for x in (lab('KEY%d' % n), *rec(POPUP), lb(14, 14), cmpi(14, PICK), ('beq', 'ke%d' % n), jump(his[n]),
                                      lab('ke%d' % n), b('5b11'), cmpi(1, 0), ('bne', 'kf%d' % n), imm(1, 0x40 + n), jump(TAPPED), lab('kf%d' % n), RET)],
        lab('POS'), ('', bytes(ORDER.index(n) for n in range(8))), lab('CODE'), ('', bytes(ORDER)),
        lab('NAMES'), ('', b''.join(n.encode().ljust(6, b'\0') for n in NAMES))]
    keep = P.prog, P.BASE; P.prog, P.BASE = prog, BASE
    try: code, at = P.image()
    finally: P.prog, P.BASE = keep
    return code[:at['GROUPS'] - BASE], at, his, v5


def main(show=False):
    import make_main_pmg as P
    code, at, his, v5 = image(); assert BASE + len(code) <= END and v5[BASE - FLASH:][:len(code)] == b'\xff' * len(code)
    runs = [['0x%08X' % BASE, 'ff' * len(code), code.hex()]]
    def put(a, old, new):
        assert v5[a - FLASH:][:len(old) // 2].hex() == old, hex(a); runs.append(['0x%08X' % a, old, new])
    to = lambda a, name: (b'\x04' + (at[name] - a & 0xFFFFFF).to_bytes(3, 'little')).hex()          # bra.a
    put(KNOB_AT, '60808189', to(KNOB_AT, 'KNOB'))
    put(CAT_AT, '61412a15', to(CAT_AT, 'CAT'))
    put(0xFFEEDA81, '6141', '6171')                                         # a key of the pick: up to 7
    put(0xFFF89BDD, '6158', '6178')                                         # the soft key's word (SQ9PD), up to 7, from
    put(0xFFF89BE5, 'fb22639cf8ff', 'fb22' + struct.pack('<I', at['NAMES']).hex())      # ... our names
    for n in (6, 7): put(P.KEYS + 4 * (0x40 + n), struct.pack('<I', his[n]).hex(), struct.pack('<I', at['KEY%d' % n]).hex())
    (ROOT / 'patches/kn0me/main/170_scope_speed.json').write_text(json.dumps({'name': 'FAST3 and FAST4 in the scope\'s SPEED (MAIN)',
        'description': 'FAST3 and FAST4 in the scope\'s SPEED (MAIN). Built by tools/dev/make_main_speed.py.', 'runs': runs}, indent=1) + '\n')
    if show:
        import ctypes as C; from rxcpu import RXCPU
        cpu = RXCPU(); buf = cpu.map(BASE & ~0xFFF, 0x1000); C.memmove(C.addressof(buf) + (BASE & 0xFFF), code, len(code)); print(cpu.dis(BASE, 80))
    print(len(code), 'bytes to', hex(BASE + len(code)))


if __name__ == '__main__': main('-v' in sys.argv)
