#!/usr/bin/env python3
"""MAIN: the saved settings kept safe -> patches/kn0me/main/150_safe.json.

SAVE, in place of Yaesu's save of all settings (0xFFEA4774).  At power-off he writes all 28,613 bytes, again and again until the power is
gone, and before each round he marks the settings unfinished (EEPROM byte 9 = 0).  Power lost while that mark stands: factory settings at the
next start.  A round is 112 pages of 5 ms on the chip, the mark is good for a few ms between two.  SQ9PD V5 the same.  Now each piece of 128
bytes is read first and written only if it differs, and the mark goes down only for that: a few pages, then nothing more.
LINKS, LINKCHECK: PMG's links (make_main_pmg.py) are written outside that mark; two bytes behind them hold their sum and its opposite,
compared at power-up.  Torn: no links, the channels stay.  0, 0 or 255, 255: written by an older firmware, taken as they are.
PICKUP: is PMG's picker really up?  Its flag alone made MODE and BAND half open PMG.

Entered at fixed addresses (ENTRY); run after nothing, before make_main_pmg.py and make_main_dv.py only in name: they use the addresses."""
import json, struct, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT / 'tools/dev')]
BASE = 0xFFF94000                                       # blank flash behind make_main_custom.py's second piece, to 0xFFF98000
SAVE_AT, LINKS, LINKCHECK, PICKUP = (BASE + 4 * i for i in range(4))
FUNC = 0x524B
MARK, SAVE_ALL, ALL_FROM, ALL_TO, MARK_AT, PIECE = 0xFFEA4CAE, 0xFFEA4774, 273, 28886, 9, 128

# where, which bits, the last choice in those bits, the factory's: docs name each (make_main_custom.py ITEMS, make_main_boxes.py, make_main_dv.py)
RANGES = [(0x5006, 255, 2, 1), (0x5007, 255, 17, 0), (0x5008, 255, 31, 0), (0x4A9E, 255, 14, 0), (0x4AE2, 0x1F, 17, 0), (0x4B5D, 255, 14, 0), (0x4B5F, 255, 14, 2), (0x4B4A, 255, 20, 20),
          (0x5098, 255, 11, 0), (0x4B22, 0x0C, 0, 0), (0x4B22, 0xF0, 0x70, 0), (0x4AA5, 255, 8, 0), (0x4E94, 255, 5, 0), (0x4E93, 255, 1, 0), (0x4E9E, 255, 1, 0), (0x4E9F, 255, 44, 0), (0x4AA1, 255, 3, 0),
          (0x4AA2, 255, 5, 0), (0x4E95, 0x0F, 3, 0), (0x4E95, 0x70, 0x20, 0), (0x509D, 255, 6, 6), (0x5038, 255, 7, 2),
          # each look's own (looks.pack; make_main_look.py, which looks after 0x5099, the look, itself)
          *[(0x509E + 6 * n + k, *x) for n in range(10) for k, *x in ((0, 0x60, 0, 0), (1, 0x1F, 17, 0), (2, 0x1F, 17, 0), (2, 0x60, 0x40, 0), (3, 0x0F, 14, 0), (3, 0xF0, 0x80, 0), (4, 0x0F, 14, 0), (4, 0xF0, 0xE0, 0), (5, 255, 11, 0))]]      # VISUALIZER: 29e's FILTER was 7


def program(P):
    b, li, call, jump, lab, mov, add, sub, cmp, imm, cmpi, addi, subi, sb, lb, ld, st, sti, push, pop, frame, unframe, RET = (getattr(P, n) for n in
        'b li call jump lab mov add sub cmp imm cmpi addi subi sb lb ld st sti push pop frame unframe RET'.split())
    S, OURS, N = P.S, P.OURS, 11
    return [
        jump('SAVE'), jump('LINKS'), jump('CHECK'), jump('PICKUP'),
        # r6 = where, r7 = how many, r8 = 1 once something was written
        lab('SAVE'), push(6, 8), frame(PIECE), li(6, ALL_FROM), imm(8, 0),
        lab('sv1'), mov(6, 1), b('75217f'), imm(7, PIECE), sub(1, 7), li(1, ALL_TO), sub(6, 1), cmp(7, 1), ('bgeu', 'sv2'), mov(1, 7),       # to the piece's end, or the last one's
        lab('sv2'), mov(6, 1), mov(0, 2), mov(7, 3), call(P.EE_READ), mov(0, 1), li(2, S), add(6, 2), mov(7, 3),
        lab('sv3'), lb(1, 14), lb(2, 15), cmp(14, 15), ('bne', 'sv4'), addi(1, 1), addi(2, 1), subi(3, 1), ('bne', 'sv3'), ('bra', 'sv6'),
        lab('sv4'), cmpi(8, 0), ('bne', 'sv5'), imm(8, 1), imm(1, 0), call(MARK),
        lab('sv5'), mov(6, 1), li(2, S), add(6, 2), mov(7, 3), call(P.EE_WRITE),
        lab('sv6'), add(7, 6), li(1, ALL_TO), cmp(1, 6), ('bltu', 'sv1'),
        cmpi(8, 0), ('bne', 'sv7'), imm(1, MARK_AT), mov(0, 2), imm(3, 1), call(P.EE_READ), lb(0, 1), cmpi(1, 1), ('beq', 'sv8'),            # nothing new: is the mark up?
        lab('sv7'), imm(1, 1), call(MARK), lab('sv8'), unframe(PIECE) if PIECE < 128 else b('7200%04x' % (PIECE >> 8 | (PIECE & 255) << 8)), pop(6, 8), RET,
        # -> r1 = the sum of the eleven
        lab('SUM'), li(2, OURS), imm(3, N), imm(1, 0),
        lab('su1'), lb(2, 14), b('751103'), add(14, 1), addi(1, 1), addi(2, 1), subi(3, 1), ('bne', 'su1'), b('5b11'), RET,
        lab('LINKS'), call('SUM'), *st(OURS + N, 1), b('7e01'), sb(1, 14, 1), li(1, P.OURS_AT), li(2, OURS), imm(3, N + 2), call(P.EE_WRITE), jump(P.SAVE_SLOTS),
        # power-up.  The FUNC knob's function: a number whose touch does nothing (Yaesu's table of touch codes, 0x500 + id) is no function, D-LEVEL then,
        # the factory's.  SWR SCAN (0x8C) is one without a touch code; 0xA0 and up are other things' codes
        lab('CHECK'), *ld(1, FUNC), cmpi(1, 0x8C), ('beq', 'ck0'), cmpi(1, 0xA0), ('bgeu', 'ckf'), P.shl(1, 2), li(2, P.KEYS + 4 * 0x500), add(1, 2), b('ec21'), li(2, P.NOTHING), cmp(1, 2), ('bne', 'ck0'), lab('ckf'), *sti(FUNC, 0), lab('ck0'),
        # and every setting of ours past its last choice is what the factory has (T-COLOR 15 drew one colour and named another): r5 = RANGES
        push(6, 8), li(5, 'RANGES'),
        lab('rg1'), lb(5, 14), lb(5, 15, 1), P.shl(15, 8), P.orr(15, 14), cmpi(14, 0), ('beq', 'rg3'), lb(5, 2, 2), lb(5, 3, 3), lb(5, 4, 4), lb(14, 1),
        mov(1, 6), P.andr(2, 6), cmp(3, 6), ('bleu', 'rg2'), b('7e02'), P.andr(2, 1), P.orr(4, 1), sb(1, 14),                                        # not.l r2
        lab('rg2'), addi(5, 5), ('bra', 'rg1'), lab('rg3'), pop(6, 8), call('SUM'), *ld(4, OURS + N), lb(14, 5, 1), cmp(4, 5), ('bne', 'ck1'), cmpi(4, 0), ('beq', 'ck9'), cmpi(4, 255), ('beq', 'ck9'),
        lab('ck1'), cmp(1, 4), ('bne', 'ck2'), b('7e05'), b('5b55'), cmp(4, 5), ('beq', 'ck9'),                                                                       # not.l r5
        lab('ck2'), li(14, OURS), imm(1, 0), imm(3, N + 2), lab('ck3'), sb(1, 14), addi(14, 1), subi(3, 1), ('bne', 'ck3'), lab('ck9'), RET,
        # -> r15 = 0: not up.  r1-r5 as they were (it runs where a front key's handler starts)
        lab('PICKUP'), *ld(15, P.PICK), cmpi(15, 0), ('beq', 'pu9'), *ld(15, P.LAYOUT), cmpi(15, 4), ('beq', 'pu9'), *sti(P.PICK, 0), imm(15, 0), lab('pu9'), RET,
        lab('RANGES'), ('', b''.join(struct.pack('<H3B', *x) for x in RANGES) + bytes(2)),
    ]


def main():
    import make_main_pmg as P
    P.prog, P.BASE, P.GROUPS = program(P), BASE, (); code, at = P.image(); v5 = (ROOT / 'firmware/decoded/main_sq9pd_v5.bin').read_bytes()
    assert BASE + len(code) <= 0xFFF98000 and v5[BASE - P.FLASH:][:len(code)] == b'\xff' * len(code)
    old = v5[SAVE_ALL - P.FLASH:][:4]; assert old.hex() == '66013938'
    runs = [['0x%08X' % SAVE_ALL, old.hex(), (b'\x04' + (SAVE_AT - SAVE_ALL & 0xFFFFFF).to_bytes(3, 'little')).hex()], ['0x%08X' % BASE, 'ff' * len(code), code.hex()]]
    (ROOT / 'patches/kn0me/main/150_safe.json').write_text(json.dumps({'name': 'Saved settings kept safe (MAIN)',
        'description': 'Only what changed is written at power-off; PMG links with a check sum. Built by tools/dev/make_main_safe.py.', 'runs': runs}, indent=1) + '\n')
    if '-v' in sys.argv:
        import ctypes as C; from rxcpu import RXCPU
        cpu = RXCPU(); buf = cpu.map(BASE & ~0xFFF, 0x2000); C.memmove(C.addressof(buf) + (BASE & 0xFFF), code, len(code)); print(cpu.dis(BASE, 150))
    print(len(code), 'bytes to', hex(BASE + len(code)))


if __name__ == '__main__': main()
