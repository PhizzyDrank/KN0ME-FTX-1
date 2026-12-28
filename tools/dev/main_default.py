"""SETUP's DEFAULT key, MAIN's half.

A tap on DEFAULT (display widget 0x1438, "do nothing" in MAIN's handler table) puts the selected menu item back to
Yaesu's factory value. Where that value comes from: MAIN's menu reset (0xFFED4990...) copies the general settings,
RAM 0x4993-0x4F4E, from one image in flash, byte for byte at RAM + 0xFFE7C255. A few of those bytes are then set by
the radio's region (0xFFED4A5F, 0xFFED4B09, 0xFFED4B55: max powers, units ...): REG below asks the same two routines of his. SQ9PD's
items and ours (no plain byte behind them, but their knobs are in the flash V5 left over) go down to their first value and up
again to FIRST's: that is what their own code takes when nothing was ever set. Left alone: text items (MY CALL, DTMF memories)
and what belongs to a VFO (its tone and shift).

How: the item's own knob routine, called the way the FUNC knob calls it (0xFFF14042, which also starts MAIN's
three-second save timer), one step at a time towards the factory value, the direction in MAIN's knob byte. Every
side effect a knob turn has, this has. When the value stops moving it goes the other way, once.

    runs(): [(address, old bytes, new bytes)] for MAIN.
"""
import struct

BASE = 0xFFF8E000                      # blank flash (0xFFF8C910-0xFFF8F800: no stable patch uses it)
KEYS, NOTHING, WIDGET = 0xFFE96DB0, 0xFFEF465C, 0x1438
D = 0xFFE7C255                         # factory image = RAM + D
LO, HI = 0x4993, 0x4F4F
# address, value, how: 1 = MAX_POWER(value), 2-4 = the value in the regions of that set, else the image's
REGIONAL = [(0x4AD7, 10, 2), (0x4AE1, 0, 3)] + [(0x4B05 + i, n, 1) for i, n in enumerate((0, 1, 2, 5, 6, 3, 7, 8))] + \
           [(0x4B4E + i, n, 3) for i, n in enumerate((1, 2, 1, 1, 1, 1))] + [(0x4B63, 42, 4)]
REGIONS = [(55632, 2), (42181, 2), (43395, 2), (46503, 2), (20706, 3), (12635, 3), (9658, 4), (17280, 4)]
REGION, MAX_POWER = 0xFFEC85CC, 0xFFEC8825
ADDED = 0xFFF88000                     # knob routines from here on are SQ9PD's and ours
FIRST = [(0xFFF890CE, 2), (0xFFF89CEF, None)]   # GHOST TIME: his 8 >> 2 ; PROGRESSIVE TUNING: his table's second, filled in by runs()
CTX, WIN = 0x83B1D4, 0x80130C          # MAIN's menu block pointer; the block Yaesu's row keys check
K_GROUP, K_SUM, K_DIR = 0x21FD4, 0x21FD5, 0x21FD6
FIND, INDEX, ITEM, STEP = 0xFFF1A1BC, 0xFFF1A2DE, 0xFFF19F5D, 0xFFF14042
BEEP = 0xFFEA65FD                      # (1): what Yaesu's step keys (0xFFEF9736) call last

H = bytes.fromhex
COND = {'beq': 0, 'bne': 1, 'bgeu': 2, 'bltu': 3, 'bgtu': 4, 'bleu': 5, 'bge': 8, 'blt': 9, 'bgt': 10, 'ble': 11, 'bra': 14}


def li(r, v): return ('', H('fb%x2' % r) + struct.pack('<I', v & 0xFFFFFFFF))   # mov.l #imm32, r
def b(h): return ('', H(h))


prog = [
    ('DEF:', None),
    b('6101'), ('beq', 'GO'), b('02'), ('GO:', None),     # cmp #0, r1: once per tap
    b('6e6c'),                                              # pushm r6-r12
    b('7100b4'),                                            # add #-76, r0, r0: [0] ptr, [4..6] id, [7] tmp, [8..67] record
    li(14, WIN), b('59eeca'), b('61ae'), ('beq.l', 'OUT'),    # movu.b 202[r14], r14 ; cmp #10: Yaesu's row keys pass too
    li(14, 0x21FAA), li(15, WIN), b('fecfee'), b('616e'), ('beq.l', 'OUT'),   # movu.b [r15, r14], r14 ; cmp #6
    # the selected item's id, as 0xFFF14042 makes it
    li(14, CTX), b('ecee'), li(15, K_SUM), b('fecef2'), li(15, K_GROUP), b('fecef1'),
    ('bsr', FIND), b('8189'), b('b189'), ('bsr', INDEX), b('e301'), b('6101'), ('beq.l', 'OUT'),
    li(14, CTX), b('ecee'), li(15, K_GROUP), b('fecef1'), b('8101'), b('c5000705'),
    b('ec01'), b('5812'), b('491201'), b('8182'),
    b('710104'), b('710208'), ('bsr', ITEM), b('6111'), ('bne.l', 'OUT'),          # r1 = &id, r2 = record: found?
    b('ed060e'),                                            # mov.l 56[r0], r6: the value's address
    b('dd0718'),                                            # mov.w 48[r0], r7: min, signed
    b('5d0819'),                                            # movu.w 50[r0], r8: max
    b('6108'), ('beq.l', 'OUT'),                              # text items have no range
    li(14, LO), b('47e6'), ('bltu.l', 'ADD'), li(14, HI), b('47e6'), ('bgeu.l', 'ADD'),
    # r10: bit 0 word, bit 1 signed; r9: the factory value
    b('660a'), b('7558ff'), ('bleu', 'S1'), b('621a'),      # cmp #255, r8 ; else add #1, r10
    ('S1:', None), b('6107'), ('bge', 'S2'), b('622a'),     # cmp #0, r7 ; else add #2, r10
    ('S2:', None), li(9, D), b('4b69'),                     # r9 += r6
    b('ef91'), ('bsr', 'READ'), b('ef19'),                  # r1 = [r9] ; r9 = it
    ('lit', 'REG'), b('754f%02x' % len(REGIONAL)),          # r14 = the regional list ; mov.l #n, r15
    ('R1:', None), b('5ce5'), b('4756'), ('beq', 'R2'), b('624e'), b('601f'), ('bne', 'R1'), ('bra', 'R9'),
    ('R2:', None), b('59e102'), b('59eb03'), b('611b'), ('bne', 'R3'),                # r1 = value, r11 = how
    ('bsr', MAX_POWER), b('5b19'), ('bra', 'R9'),
    ('R3:', None), b('ef1c'), ('bsr', REGION), b('5f11'), ('lit', 'RSET'), b('754f%02x' % len(REGIONS)),
    ('R4:', None), b('5ce5'), b('4715'), ('bne', 'R5'), b('5de501'), b('47b5'), ('beq', 'R6'),
    ('R5:', None), b('624e'), b('601f'), ('bne', 'R4'), ('bra', 'R9'),
    ('R6:', None), b('efc9'),
    ('R9:', None),
    b('4779'), ('blt.l', 'OUT'), b('4789'), ('ble', 'S4'), b('ef98'), ('S4:', None),       # FM DIAL STEP: factory 6, his knob goes there, his record says 3
    b('ef8b'), b('437b'), b('622b'), b('6c1b'), b('6608'),  # r11 = 2 * (max - min + 2) ; r8 = 0
    li(14, CTX), b('ecee'), li(15, K_DIR), b('fecef1'), b('8189'),   # the knob's direction, kept in 7[r0]
    ('LOOP:', None),
    b('ef61'), ('bsr', 'READ'), b('ef1c'),                  # r12 = now
    b('4791'), ('beq', 'DONE'),
    b('6602'), ('blt', 'UP'), b('6612'),                    # r2 = now < target ? 0 (up) : 1 (down)
    ('UP:', None), b('fc3782'), li(14, CTX), b('ecee'), li(15, K_DIR), b('fe0ef2'),       # mov.b r2, [r14, r15]
    ('bsr', STEP),
    b('ef61'), ('bsr', 'READ'), b('47c1'), ('bne', 'L2'),                    # it did not move:
    b('6108'), ('bne', 'DONE'), b('6618'),                                   # round the other way, once (HCUT FREQ: OFF is above 4000 Hz)
    ('L2:', None), b('601b'), ('bne.l', 'LOOP'),
    ('DONE:', None), li(14, CTX), b('ecee'), li(15, K_DIR), b('b189'), b('fe0ef1'),
    b('6611'), ('bsr', BEEP),                               # as Yaesu's step keys end: the beep, and the screen follows
    ('OUT:', None), b('3f6c1a'),                            # rtsd #104, r6-r12 (the frame and the 7 registers)
    # SQ9PD's and ours: r8 = max steps down, then r7 up
    ('ADD:', None), b('ed090a'), li(14, ADDED), b('47e9'), ('bltu', 'OUT'),              # mov.l 40[r0], r9: the knob routine
    b('6607'), ('lit', 'FIRST'), b('754f%02x' % len(FIRST)),
    ('A1:', None), b('ece5'), b('4759'), ('bne', 'A2'), b('ede701'), ('A2:', None), b('628e'), b('601f'), ('bne', 'A1'),
    li(14, CTX), b('ecee'), li(15, K_DIR), b('fecef1'), b('8189'),                         # the knob's direction, kept in 7[r0]
    b('6611'), b('fe0ef1'),                                                              # down
    ('A3:', None), ('bsr', STEP), b('6018'), ('bne', 'A3'),
    b('6107'), ('beq.l', 'DONE'), li(14, CTX), b('ecee'), li(15, K_DIR), b('6601'), b('fe0ef1'),
    ('A4:', None), ('bsr', STEP), b('6017'), ('bne', 'A4'), ('beq.l', 'DONE'),
    # r1 = the value at r1, by r10 (bit 0 word, big-endian; bit 1 signed)
    ('READ:', None), b('7c0a'), ('bne', 'RW'),              # btst #0, r10
    b('7c1a'), ('bne', 'RBS'), b('5811'), b('02'),          # movu.b [r1], r1
    ('RBS:', None), b('cc11'), b('02'),                     # mov.b [r1], r1
    ('RW:', None), b('581e'), b('591f01'), b('6c8e'), b('57ef'), b('eff1'),   # big-endian, as Yaesu's word items keep them (0xFFEA419E)
    b('7c1a'), ('bne', 'RWS'), b('02'),
    ('RWS:', None), b('6d01'), b('6b01'), b('02'),          # signed: shll #16 ; shar #16
    ('REG:', None), ('', b''.join(struct.pack('<HBB', *x) for x in REGIONAL)),
    ('RSET:', None), ('', b''.join(struct.pack('<HH', *x) for x in REGIONS)),
    ('FIRST:', None), ('', b''.join(struct.pack('<II', k, 0xFF if n is None else n) for k, n in FIRST)),
]


def assemble():
    size = {'': None, 'bsr': 4, 'lit': 6}
    INV = {'beq': 'bne', 'bne': 'beq', 'bltu': 'bgeu', 'bgeu': 'bltu', 'blt': 'bge', 'bge': 'blt', 'bgt': 'ble', 'ble': 'bgt'}
    labels, pc = {}, BASE
    for k, v in prog:
        if k.endswith(':'): labels[k[:-1]] = pc
        else: pc += len(v) if k == '' else 5 if k.endswith('.l') else size.get(k, 2)
    out = bytearray()
    for k, v in prog:
        pc = BASE + len(out)
        if k.endswith(':'): continue
        if k == '': out += v
        elif k == 'bsr':
            to = labels[v] if isinstance(v, str) else v
            out += bytes([5]) + ((to - pc) & 0xFFFFFF).to_bytes(3, 'little')
        elif k == 'lit': out += H('fbe2') + struct.pack('<I', labels[v])
        elif k.endswith('.l'):                              # the other way round over a bra.w
            d = labels[v] - (pc + 2)
            out += bytes([0x20 | COND[INV[k[:-2]]], 5, 0x38]) + (d & 0xFFFF).to_bytes(2, 'little')
        else:
            d = labels[v] - pc
            assert -128 <= d < 128, (k, v, d)
            out += bytes([0x20 | COND[k], d & 0xFF])
    return bytes(out), labels


def runs(main):
    """main: the MAIN image (bytes) the stable patches made, base 0xFFE80000."""
    m0 = 0xFFE80000
    tab = main[0xFFF89DEC - m0:][:4]; assert tab == bytes([0, 2, 1, 3]), tab.hex()         # his choices in menu order; 1 when nothing was set
    i = next(i for i, (k, v) in enumerate(prog) if k == 'FIRST:') + 1
    prog[i] = ('', b''.join(struct.pack('<II', k, tab[1] if n is None else n) for k, n in FIRST))
    code, at = assemble()
    assert main[BASE - m0:BASE - m0 + len(code)] == b'\xff' * len(code)
    slot = KEYS + 4 * (WIDGET - 0x1000)
    assert struct.unpack_from('<I', main, slot - m0)[0] == NOTHING
    return [(BASE, b'\xff' * len(code), code),
            (slot, struct.pack('<I', NOTHING), struct.pack('<I', at['DEF']))]


if __name__ == '__main__':
    import sys, pathlib
    ROOT = pathlib.Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(ROOT / 'emulator/rxmain'))
    from rxcpu import RXCPU
    import ctypes as C
    code, at = assemble()
    cpu = RXCPU(); buf = cpu.map(BASE & ~0xFFF, 0x2000)
    C.memmove(C.addressof(buf) + (BASE & 0xFFF), code, len(code))
    print(cpu.dis(BASE, 200)); print({k: hex(v) for k, v in at.items()}, len(code))
