#!/usr/bin/env python3
"""MAIN's half of the PMG page with linked slots -> patches/kn0me/main/130_kn0me_pmg.json.

PMG's channels stay Yaesu's: count, current, five 89-byte records in the saved settings, packed.  Beside them eleven saved bytes of ours
(OURS): which of the five columns are filled (bit per column; the packed list is their order) and, per column, the memory channel it came
from (0: none).  A link is followed when the page opens: the channel's record as it is in MEM now, or the column emptied if it is gone.

The picker is a page of FUNC (its frame's page byte 4): MAIN is on the FUNC screen, so front keys, the FUNC knob, the dial and transmitting
have their way out already.  DISPLAY draws it (pmg.c) from five rows of 18 bytes in the cells' place.

Entered from make_main_custom.py (FUNC's frame, its knob, its press) and make_main_meters.py (every frame with the PMG layout), at the
fixed addresses of ENTRY."""
import json, struct, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools/dev'), str(ROOT / 'emulator/rxmain')]
from make_main_meters import SPA, AMP, BLOCK, PO_RANGE, SWR_VAR, VDD_OWN, AMMETER, TEXT_COLOR, VOLTS            # noqa: E402
STYLE_AT, OPTS, LOOKB = 0x5098, 0x4E95, 0xFFFBF100      # LOOKB: r9 = STYLE << 1 | METER LOOK's bit 0 << 5, its bit 1 << 7 (r10 used); on its own, this block is full #                                                                                    # make_main_custom.py
import make_main_safe as SAFE                                                                            # noqa: E402
FLASH, BASE = 0xFFE80000, 0xFFF98000
ENTRY = {n: BASE + 4 * i for i, n in enumerate(('FRAME', 'KNOB', 'PRESS', 'CARDS'))}      # bra.a each
KEYS, NOTHING = 0xFFE96DB0, 0xFFEF465C
W_OPEN, W_ROW, W_GROUP, W_EMPTY, W_BACK, W_UP, W_DOWN = 0x4A5, 0x4B8, 0x4BD, 0x4C1, 0x4C2, 0x4C3, 0x4C4      # touch codes nobody uses (pmg.c)
S = 5201                                                # the saved settings in RAM
COUNT, CUR, SLOTS, REC = S + 10878, S + 10879, S + 10880, 89
OURS, OURS_AT = S + 28873, 28873                        # after SQ9PD's last byte (28870), before the channels (28886): named nowhere, saved with the rest
MEM_AT, EXISTS, VFO_MEM, MEM_NO = 28886, S + 8317, S + 15856, S + 8313
AIR, V144, U430 = S + 9304, S + 9445, S + 9586          # MAIN's own lists of the channels in a band, a bit each
LAYOUT = S + 15520
CTX0, SCREEN, BUF = 0x83B1D0, 202, 112064
KEYED = 0x3C8CD
EE_READ, EE_WRITE, SAVE_SLOTS = 0xFFEA4CED, 0xFFEA4D42, 0xFFEA491E
WORKING, DELETE, FLAGS, SELECT, BAND_OF, LEAVE = 0xFFEC66E9, 0xFFECB400, 0xFFECB7AD, 0xFFF02EED, 0xFFEC7A59, 0xFFEFC53E
BEEP, POP_CLOSE = 0xFFEA65FD, 0xFFEEB0CC
K_BAND, K_MODE = 0xFFEFBC6C, 0xFFEFC61A                 # Yaesu's handlers of two front keys, let go: events 0x300 + key
RAM = 0x85FF74                                          # in our 256 bytes, cleared at power-up (make_main_dv.py, MENU), to 0x85FFDF
PICK, GROUP, ROW, ACC, TOP, PART, LEFT, NEWI, MORE, FRESH = (RAM + i for i in (0, 1, 2, 3, 4, 6, 7, 8, 9, 10))
FORCE = RAM + 11                                        # bits: the readings' two parts are to go, changed or not
ROWS = RAM + 12                                         # five of 18: number, frequency (as saved, high byte first), name
SENTM = ROWS                                            # with the picker closed: the readings as last sent, 2 x 5
ROUNDS = 40                                             # names and details: twenty parts, twice
CLICKS = 10                                             # of the dial, a row
TONES, CODES, ARS = 0xFFE8473A, 0xFFE84D22, 0xFFEC7C2B  # Yaesu's words, 21 letters each: 67.0Hz ..., 023 ...; (Hz, where the offset goes): 0 up, 1 down, else none
H = bytes.fromhex
COND = {'beq': 0, 'bne': 1, 'bgeu': 2, 'bltu': 3, 'bgtu': 4, 'bleu': 5, 'bge': 8, 'blt': 9, 'bgt': 10, 'ble': 11}
INV = {'beq': 'bne', 'bne': 'beq', 'bgeu': 'bltu', 'bltu': 'bgeu', 'bgtu': 'bleu', 'bleu': 'bgtu', 'bge': 'blt', 'blt': 'bge', 'bgt': 'ble', 'ble': 'bgt'}

def b(h): return ('', H(h))
def li(r, v): return ('li%d' % r, v)
def call(v): return ('bsr', v)
def jump(v): return ('jmp', v)
def lab(n): return (n + ':', None)
def two(op, s, d): return ('', bytes([op, s << 4 | d]))
def mov(s, d): return two(0xEF, s, d)
def add(s, d): return two(0x4B, s, d)
def sub(s, d): return two(0x43, s, d)
def cmp(s, d): return two(0x47, s, d)                   # d - s
def orr(s, d): return two(0x57, s, d)
def andr(s, d): return two(0x53, s, d)
def imm(r, v): return ('', bytes([0x66, v << 4 | r]) if v < 16 else bytes([0x75, 0x40 | r, v]))
def cmpi(r, v): return ('', bytes([0x61, v << 4 | r]) if v < 16 else bytes([0x75, 0x50 | r, v]))
def addi(r, v): return ('', bytes([0x62, v << 4 | r])) if 0 <= v < 16 else ('', bytes([0x71, r << 4 | r, v & 0xFF]))
def subi(r, v): return ('', bytes([0x60, v << 4 | r]))
def andi(r, v): return ('', bytes([0x64, v << 4 | r]))
def mul(r, v): return ('', bytes([0x75, 0x10 | r, v]))
def shl(r, n): return ('', bytes([0x6C | n >> 4, (n & 15) << 4 | r]))
def shr(r, n): return ('', bytes([0x68 | n >> 4, (n & 15) << 4 | r]))
def shlr(s, d): return ('', bytes([0xFD, 0x62, s << 4 | d]))      # shll s, d
def shrr(s, d): return ('', bytes([0xFD, 0x60, s << 4 | d]))      # shlr s, d
def lb(s, d, o=0): return ('', bytes([0x59, s << 4 | d, o]) if o else bytes([0x58, s << 4 | d]))          # movu.b o[s], d
def sb(s, d, o=0): return ('', bytes([0xC7, d << 4 | s, o]) if o else bytes([0xC3, d << 4 | s]))          # mov.b s, o[d]
def ll(s, d): return ('', bytes([0xEC, s << 4 | d]))
def push(a, z): return ('', bytes([0x6E, a << 4 | z]) if z > a else bytes([0x7E, 0xA0 | a]))
def pop(a, z): return ('', bytes([0x6F, a << 4 | z]) if z > a else bytes([0x7E, 0xB0 | a]))
def ld(r, addr): return [li(14, addr), lb(14, r)]                 # r14 used
def st(addr, r): return [li(14, addr), sb(r, 14)]
def sti(addr, v): return [li(14, addr), ('', bytes([0xF8, 0xE4, v]))]      # mov.b #v, [addr]
def scr(r): return [li(14, CTX0), ll(14, 14), ('', bytes([0x59, 0xE0 | r, SCREEN]))]
def scri(v): return [li(14, CTX0), ll(14, 14), ('', bytes([0xF9, 0xE4, SCREEN, v]))]
RET = b('02')
ROOM = 92                                               # a record on the stack
def frame(n): return b('7100%02x' % (-n & 0xFF))
def unframe(n): return b('7100%02x' % n)

prog = [
    jump('FRAMEX'), jump('KNOBX'), jump('PRESSX'), jump('CARDSX'),

    # ---- the columns
    # -> r1 = the mask of the filled ones.  It must agree with Yaesu's count: after a reset, or with a list an older firmware made, the first
    # ones, and no links
    lab('MASK'), push(6, 7), *ld(1, OURS), b('75211f'), mov(1, 6), call('BITS'), *ld(7, COUNT), cmp(1, 7), ('beq', 'ma9'),
    imm(6, 1), shlr(7, 6), subi(6, 1), li(14, OURS), sb(6, 14), imm(1, 0), imm(2, 10),
    lab('ma1'), addi(14, 1), sb(1, 14), subi(2, 1), ('bne', 'ma1'),
    lab('ma9'), mov(6, 1), pop(6, 7), RET,
    # r1 -> its bits counted (r2)
    lab('BITS'), mov(1, 2), imm(1, 0), lab('bi1'), cmpi(2, 0), ('beq', 'bi9'), mov(2, 14), andi(14, 1), add(14, 1), shr(2, 1), ('bra', 'bi1'), lab('bi9'), RET,
    # r1 = column -> r1 = its place in Yaesu's list, r2 = 1 if it is filled
    lab('PLACE'), push(6, 7), mov(1, 6), call('MASK'), mov(1, 7), imm(2, 1), shlr(6, 2), subi(2, 1), andr(2, 1), call('BITS'),
    shrr(6, 7), andi(7, 1), mov(7, 2), pop(6, 7), RET,
    # r1 = place -> r1 = its column
    lab('COLUMN'), push(6, 7), mov(1, 6), call('MASK'), mov(1, 7), imm(1, 0),
    lab('co1'), mov(7, 14), andi(14, 1), ('beq', 'co2'), subi(6, 1), ('blt', 'co9'), lab('co2'), shr(7, 1), addi(1, 1), cmpi(1, 4), ('bltu', 'co1'),
    lab('co9'), pop(6, 7), RET,
    # r1 = column -> r14 = its link's two bytes
    lab('LINKAT'), li(14, OURS + 1), add(1, 14), add(1, 14), RET,
    lab('LINK'), call('LINKAT'), lb(14, 1), lb(14, 2, 1), shl(2, 8), orr(2, 1), RET,              # r1 = column -> r1 = its channel, 0 none
    lab('SETLINK'), call('LINKAT'), sb(2, 14), shr(2, 8), sb(2, 14, 1), RET,                       # r1 = column, r2 = channel
    lab('AT'), mul(1, REC), li(14, SLOTS), add(14, 1), RET,                                        # r1 = place -> r1 = its record
    # r1 = an empty column -> r1 = its place, a hole made there in the list and counted
    lab('INSERT'), push(6, 9), mov(1, 6), call('PLACE'), mov(1, 7), *ld(8, COUNT),
    lab('in1'), cmp(7, 8), ('bleu', 'in2'), subi(8, 1), mov(8, 1), call('AT'), mov(1, 2), addi(1, REC), imm(3, REC), b('7f8f'), ('bra', 'in1'),       # a record on; they do not overlap
    lab('in2'), *ld(1, COUNT), addi(1, 1), sb(1, 14), *ld(1, OURS), b('75211f'), imm(2, 1), shlr(6, 2), orr(2, 1), sb(1, 14),
    mov(7, 1), pop(6, 9), RET,
    # r1 = place: out, as Yaesu's, and its column and link
    lab('DROP'), push(6, 7), mov(1, 6), call('COLUMN'), mov(1, 7), imm(2, 0), call('SETLINK'),
    call('MASK'), imm(2, 1), shlr(7, 2), sub(2, 1), *st(OURS, 1),
    mov(6, 1), call(DELETE), pop(6, 7), jump('SAVE'),
    lab('SAVE'), *sti(LEFT, ROUNDS), jump(SAFE.LINKS),              # the eleven with their sum, then his slots

    # ---- MEM
    # r1 = channel, r2 = where: its record
    lab('READ'), subi(1, 1), mul(1, REC), li(14, MEM_AT), add(14, 1), imm(3, REC), jump(EE_READ),
    # r1 = a channel -> r1 = 1 if it is in use
    lab('INUSE'), subi(1, 1), mov(1, 2), andi(2, 7), shr(1, 3), li(14, EXISTS), add(1, 14), lb(14, 1), shrr(2, 1), andi(1, 1), RET,
    # r1 = a record -> r1 = 1 if PMG takes its frequency: Yaesu's own check when PMG is held (0xFFEFC3D8)
    lab('TAKES'), call('HZ'), call(BAND_OF), b('5b11'), cmpi(1, 18), imm(1, 0), ('bltu', 'ta9'), imm(1, 1), lab('ta9'), RET,
    # r1 = a record -> r1 = its Hz
    lab('HZ'), ('', bytes([0x59, 0x12, 55])), ('', bytes([0x59, 0x13, 56])), ('', bytes([0x59, 0x14, 57])), ('', bytes([0x59, 0x15, 58])),
    shl(2, 24), shl(3, 16), shl(4, 8), orr(3, 2), orr(4, 2), orr(5, 2), mov(2, 1), RET,
    # r1 = a channel -> r1 = not 0 if it is in the group shown
    lab('IN'), subi(1, 1), mov(1, 2), andi(2, 7), shr(1, 3), li(14, GROUP), lb(14, 15), mul(15, 12), li(14, 'GROUPS'), add(15, 14), imm(3, 0), imm(5, 3),
    lab('gr1'), ll(14, 4), add(1, 4), lb(4, 4), orr(4, 3), addi(14, 4), subi(5, 1), ('bne', 'gr1'), shrr(2, 3), andi(3, 1), mov(3, 1), RET,
    # r1 = a channel -> r1 = the next in the group, the one before; 0 none
    lab('NEXT'), push(6, 6), mov(1, 6), lab('ne1'), addi(6, 1), b('7606e703'), ('bgtu', 'ne0'), mov(6, 1), call('IN'), cmpi(1, 0), ('beq', 'ne1'), mov(6, 1), pop(6, 6), RET,
    lab('ne0'), imm(1, 0), pop(6, 6), RET,
    lab('PREV'), push(6, 6), mov(1, 6), lab('pr1'), cmpi(6, 1), ('bleu', 'ne0'), subi(6, 1), mov(6, 1), call('IN'), cmpi(1, 0), ('beq', 'pr1'), mov(6, 1), pop(6, 6), RET,
    lab('GETTOP'), li(14, TOP), b('5ce1'), RET,                                                    # movu.w [r14], r1
    lab('SETTOP'), li(14, TOP), b('d3e1'), li(14, FRESH), b('f8e400'), RET,                        # mov.w r1, [r14]; the rows are to be read again

    # ---- the picker's five rows, read when they change
    lab('LOAD'), *ld(1, FRESH), cmpi(1, 0), ('beq', 'lo0'), RET,
    lab('lo0'), push(6, 10), frame(ROOM), li(6, ROWS), imm(7, 5), imm(10, 0), call('GETTOP'), mov(1, 8), cmpi(8, 0), ('beq', 'lo1'), mov(8, 1), call('PREV'), cmpi(1, 0), ('beq', 'lo1'), imm(10, 1),
    lab('lo1'), cmpi(8, 0), ('bne', 'lo2'), imm(2, 0), mov(6, 1), imm(3, 18), lab('lo5'), sb(2, 1), addi(1, 1), subi(3, 1), ('bne', 'lo5'), ('bra', 'lo8'),
    lab('lo2'), mov(8, 1), mov(0, 2), call('READ'), mov(8, 1), shr(1, 8), sb(1, 6), sb(8, 6, 1),
    b('710137'), mov(1, 2), mov(6, 1), addi(1, 2), imm(3, 4), b('7f8f'),                             # its frequency
    b('71013b'), mov(1, 2), mov(6, 1), addi(1, 6), imm(3, 12), call('NAME'),
    mov(8, 1), call('NEXT'), mov(1, 8),
    lab('lo8'), b('716612'), subi(7, 1), ('bne', 'lo1'),
    cmpi(8, 0), ('beq', 'lo9'), addi(10, 2), lab('lo9'), *st(MORE, 10), *sti(FRESH, 1), unframe(ROOM), pop(6, 10), RET,
    # r2 = a saved name, two bytes a letter; r1 = where, r3 letters: one byte each, a space for what is none
    lab('NAME'), lb(2, 14, 1), lb(2, 15), cmpi(15, 0), ('bne', 'na1'), cmpi(14, 32), ('bltu', 'na1'), cmpi(14, 126), ('bleu', 'na2'), lab('na1'), imm(14, 32),
    lab('na2'), sb(14, 1), addi(1, 1), addi(2, 2), subi(3, 1), ('bne', 'NAME'), RET,
    # r1 = row -> r1 = its channel, 0 none
    lab('ROWCH'), mul(1, 18), li(14, ROWS), add(1, 14), lb(14, 1), lb(14, 2, 1), shl(1, 8), orr(2, 1), RET,

    # ---- FUNC's frame, made (BUF): with the picker open its page is 4 and the cells are the rows
    lab('FRAMEX'), *ld(1, PICK), cmpi(1, 0), ('beq', 'fr9'), *ld(2, LAYOUT), cmpi(2, 4), ('beq', 'fr1'), imm(1, 0), *st(PICK, 1), lab('fr9'), RET,
    lab('fr1'), call('LOAD'), *ld(1, PICK), subi(1, 1), *ld(2, GROUP), shl(2, 4), orr(2, 1), *ld(2, ROW), addi(2, 1), *ld(3, MORE),
    li(14, BUF + 1 + 0x13A), b('f8e404'), sb(2, 14, 1), sb(1, 14, 2), sb(3, 14, 3),
    li(1, BUF + 1 + 0x13E), li(2, ROWS), imm(3, 90), b('7f8f'),                                       # r1 stands after them
    li(2, BUF + 710), sub(1, 2), mov(2, 3), imm(2, 0), b('7f88'), RET,                               # sstr.b: zeros to the frame's end (r1 to, r2, r3)

    # ---- its ways
    # r1 = +1, -1: the row under the cursor, the list following at its ends
    lab('MOVE'), push(6, 6), mov(1, 6), call('LOAD'), *ld(1, ROW), cmpi(6, 0), ('blt', 'mo2'),
    cmpi(1, 4), ('bgeu', 'mo1'), addi(1, 1), call('ROWCH'), cmpi(1, 0), ('beq', 'mo9'), *ld(1, ROW), addi(1, 1), sb(1, 14), ('bra', 'mo9'),
    lab('mo1'), *ld(1, MORE), andi(1, 2), ('beq', 'mo9'), call('GETTOP'), call('NEXT'), ('bra', 'mo3'),
    lab('mo2'), cmpi(1, 0), ('beq', 'mo4'), subi(1, 1), sb(1, 14), ('bra', 'mo9'),
    lab('mo4'), *ld(1, MORE), andi(1, 1), ('beq', 'mo9'), call('GETTOP'), call('PREV'),
    lab('mo3'), call('SETTOP'), lab('mo9'), pop(6, 6), RET,
    # the FUNC knob on FUNC's page: r1 = the direction -> r1 = 1 if it was the picker's.  Its press
    lab('KNOBX'), *ld(2, PICK), cmpi(2, 0), ('beq', 'no'), call('MOVE'), lab('yes'), imm(1, 1), RET, lab('no'), imm(1, 0), RET,
    lab('PRESSX'), *ld(1, PICK), cmpi(1, 0), ('beq', 'no'), *ld(1, ROW), call('CHOOSE'), ('bra', 'yes'),
    # the dial (0xFFF29C3E; 2[r0] clicks, 3[r0] the direction)
    lab('DIAL'), *ld(1, PICK), cmpi(1, 0), ('bne', 'di1'), lab('di0'), li(14, 0x83B1E0), jump(0xFFF29C44),
    lab('di1'), *scr(1), cmpi(1, 8), ('bne', 'di0'), b('8889'), b('b082'), push(6, 8), mov(1, 6),      # r6 the way, r2 the clicks: many at once when it spins
    li(14, ACC), b('cce7'), cmpi(6, 0), ('bgt', 'di2'), b('7e17'), lab('di2'), add(2, 7),               # what was left over counts only that way
    lab('di3'), cmpi(7, CLICKS), ('blt', 'di5'), subi(7, CLICKS), cmpi(6, 0), imm(1, 1), ('bgt', 'di4'), b('fb16ff'), lab('di4'), call('MOVE'), ('bra', 'di3'),
    lab('di5'), cmpi(6, 0), ('bgt', 'di6'), b('7e17'), lab('di6'), *st(ACC, 7), pop(6, 8), b('6702'),

    # a column held, or its + tapped: r1 = 0 at the press, r2 = the column (the OPEN handlers below)
    lab('OPENC'), push(6, 8), mov(2, 6), *scr(1), cmpi(1, 7), ('bne', 'op9'), *ld(1, LAYOUT), cmpi(1, 4), ('bne', 'op9'), *ld(1, KEYED), cmpi(1, 0), ('bne', 'op9'),
    call(POP_CLOSE), *sti(GROUP, 0), *sti(ROW, 0), *sti(ACC, 0), mov(6, 1), call('LINK'), mov(1, 7), b('7607e703'), ('bgtu', 'op1'), cmpi(7, 0), ('beq', 'op1'), call('IN'), cmpi(1, 0), ('beq', 'op1'),
    imm(8, 0),                                                                                   # its channel, two rows down where there are two before it
    lab('op2'), mov(7, 1), call('PREV'), cmpi(1, 0), ('beq', 'op3'), mov(1, 7), addi(8, 1), cmpi(8, 2), ('bltu', 'op2'),
    lab('op3'), *st(ROW, 8), mov(7, 1), ('bra', 'op4'),
    lab('op1'), imm(1, 0), call('NEXT'),
    lab('op4'), call('SETTOP'), addi(6, 1), *st(PICK, 6), *scri(8), imm(1, 1), call(BEEP), lab('op9'), pop(6, 8), RET,
    # -> r1 = 1 and flags "ne" while the picker is open
    lab('ISOPEN'), *ld(1, PICK), cmpi(1, 0), ('beq', 'io9'), *scr(2), cmpi(2, 8), ('beq', 'io9'), imm(1, 0), lab('io9'), cmpi(1, 0), RET,
    lab('CLOSE'), *sti(PICK, 0), *scri(7), *sti(LEFT, ROUNDS), RET,
    # the BAND and MODE keys: on the PMG page Yaesu's do nothing, on FUNC they open their window over it.  Over the picker: it closes, no more.
    # (Any front key has put the screen back to 0 before its handler runs, and mostly a frame has gone out between: CARDS has made it 7 again)
    lab('KBAND'), call(SAFE.PICKUP), cmpi(15, 0), ('bne', 'ky1'), *scr(15), cmpi(15, 7), ('beq', 'ky2'), jump(K_BAND),
    lab('KMODE'), call(SAFE.PICKUP), cmpi(15, 0), ('bne', 'ky1'), *scr(15), cmpi(15, 7), ('beq', 'ky2'), jump(K_MODE),
    lab('ky1'), call('CLOSE'), lab('ky2'), RET,
    lab('TROW'), push(2, 2), call('ISOPEN'), pop(1, 1), ('bne', 'CHOOSE'), RET,
    lab('TGROUP'), push(2, 2), call('ISOPEN'), pop(2, 2), ('beq', 'tg9'), *st(GROUP, 2), *sti(ROW, 0), imm(1, 0), call('NEXT'), call('SETTOP'), imm(1, 1), jump(BEEP), lab('tg9'), RET,
    lab('TBACK'), call('ISOPEN'), ('beq', 'tg9'), call('CLOSE'), imm(1, 1), jump(BEEP),
    lab('TDOWN'), call('ISOPEN'), ('beq', 'tg9'), call('LOAD'), *ld(1, MORE), andi(1, 2), ('beq', 'tg9'), imm(1, 4), call('ROWCH'), call('NEXT'),
    lab('td1'), call('SETTOP'), *sti(ROW, 0), imm(1, 1), jump(BEEP),
    lab('TUP'), call('ISOPEN'), ('beq', 'tg9'), call('LOAD'), *ld(1, MORE), andi(1, 1), ('beq', 'tg9'), push(6, 7), imm(6, 5), call('GETTOP'), mov(1, 7),
    lab('tu1'), mov(7, 1), call('PREV'), cmpi(1, 0), ('beq', 'tu2'), mov(1, 7), subi(6, 1), ('bne', 'tu1'), lab('tu2'), mov(7, 1), pop(6, 7), ('bra', 'td1'),
    # EMPTY: Yaesu's own way out of the page when it was the last one
    lab('TEMPTY'), call('ISOPEN'), ('beq', 'tg9'), push(6, 7), subi(1, 1), call('PLACE'), mov(1, 6), cmpi(2, 0), ('beq', 'te9'), *ld(1, COUNT), cmpi(1, 1), ('beq', 'te1'),
    mov(6, 1), call('DROP'), *ld(1, CUR), call(SELECT),
    lab('te9'), call('CLOSE'), imm(1, 2), call(BEEP), pop(6, 7), RET,
    lab('te1'), pop(6, 7), call('CLOSE'), *sti(CUR, 0), frame(16), jump(LEAVE),

    # r1 = row: its channel into the column, and that column chosen, as a tap on it
    lab('CHOOSE'), push(6, 9), frame(ROOM), mov(1, 6), call('LOAD'), mov(6, 1), call('ROWCH'), mov(1, 7), cmpi(7, 0), ('beq', 'ch8'),
    mov(0, 2), call('READ'), mov(0, 1), call('TAKES'), cmpi(1, 0), ('beq', 'ch8'),
    *ld(8, PICK), subi(8, 1), mov(8, 1), call('PLACE'), cmpi(2, 0), ('bne', 'ch1'), mov(8, 1), call('INSERT'),
    lab('ch1'), mov(1, 9), call('AT'), mov(0, 2), imm(3, REC), b('7f8f'), mov(9, 1), imm(2, 0), call(FLAGS),
    mov(8, 1), mov(7, 2), call('SETLINK'), *st(CUR, 9), call('SAVE'), mov(9, 1), call(SELECT), call('CLOSE'), shl(8, 2), *st(PART, 8), imm(1, 1), ('bra', 'ch9'),       # its name first
    lab('ch8'), imm(1, 3), lab('ch9'), call(BEEP), unframe(ROOM), pop(6, 9), RET,

    # ---- the header's tone word (0xFFEDBE55: is it FM; 0xFFEDBE5F: which tone; r1 = the receiver).  Yaesu reads both from the receiver's working
    # record, which the PMG page does not load for a tapped channel: the word of an earlier one stayed lit.  There: from the chosen slot
    lab('ISFM'), *scr(15), cmpi(15, 7), ('beq', 'if1'), jump(0xFFEC6A49),
    lab('if1'), ('bsr', 'SLOTR'), lb(14, 14), b('752e1f'), imm(1, 1),
    cmpi(14, 6), ('beq', 'if2'), cmpi(14, 7), ('beq', 'if2'), cmpi(14, 10), ('beq', 'if2'), cmpi(14, 11), ('beq', 'if2'), cmpi(14, 29), ('beq', 'if2'),
    imm(1, 0), lab('if2'), b('02'),
    lab('TONEOF'), *scr(15), cmpi(15, 7), ('beq', 'to1'), jump(0xFFEC6DB2),
    lab('to1'), ('bsr', 'SLOTR'), lb(14, 1, 3), b('02'),
    lab('SLOTR'), *ld(15, CUR), mul(15, REC), li(14, SLOTS), add(15, 14), b('02'),        # r14 = the chosen slot
    # ---- PMG held (0xFFEFC45A, 0xFFEFC548): r1 = the receiver.  Into the first empty column; with none empty P1 gives way, in its place (at
    # Yaesu's all moved up and the new one was P5).  On a memory channel it is linked to it, unless it has been tuned away
    lab('ADD'), push(6, 9), frame(ROOM), mov(1, 6), call('MASK'), imm(7, 0), cmpi(1, 31), imm(2, 0), ('beq', 'ad3'),
    lab('ad1'), mov(1, 14), andi(14, 1), ('beq', 'ad2'), shr(1, 1), addi(7, 1), ('bra', 'ad1'),
    lab('ad2'), mov(7, 1), call('INSERT'), mov(1, 2),
    lab('ad3'), mov(2, 8), *st(NEWI, 8), mov(6, 1), call(WORKING), mov(1, 9), mov(8, 1), call('AT'), mov(9, 2), imm(3, REC), b('7f8f'), imm(9, 0),       # as Yaesu's (0xFFECB4C5)
    li(14, VFO_MEM), add(6, 14), lb(14, 1), cmpi(1, 2), ('bne', 'ad9'), li(14, MEM_NO), add(6, 14), add(6, 14), lb(14, 9), lb(14, 1, 1), shl(9, 8), orr(1, 9),
    cmpi(9, 0), ('beq', 'ad9'), b('7609e703'), ('bgtu', 'ad8'), mov(9, 1), mov(0, 2), call('READ'), mov(8, 1), call('AT'), addi(1, 55), b('710237'), imm(3, 4),
    lab('ad4'), lb(1, 14), lb(2, 15), cmp(14, 15), ('bne', 'ad8'), addi(1, 1), addi(2, 1), subi(3, 1), ('bne', 'ad4'), ('bra', 'ad9'),
    lab('ad8'), imm(9, 0),
    lab('ad9'), mov(7, 1), mov(9, 2), call('SETLINK'), call('SAVE'), unframe(ROOM), pop(6, 9), RET,
    lab('NEWCUR'), *ld(1, NEWI), *st(CUR, 1), RET,

    # ---- the page opens: every link followed.  A channel gone from MEM, or moved to a band PMG does not take, empties its column (the last one stays, on its own)
    lab('FOLLOW'), push(6, 10), frame(ROOM), imm(6, 0), imm(10, 0),
    lab('fo1'), mov(6, 1), call('PLACE'), mov(1, 8), cmpi(2, 0), ('beq', 'fo8'), mov(6, 1), call('LINK'), mov(1, 7), cmpi(7, 0), ('beq', 'fo8'), b('7607e703'), ('bgtu', 'fo2'),
    call('INUSE'), cmpi(1, 0), ('beq', 'fo2'), mov(7, 1), mov(0, 2), call('READ'), mov(0, 1), call('TAKES'), cmpi(1, 0), ('bne', 'fo4'),
    lab('fo2'), *ld(1, COUNT), cmpi(1, 1), ('beq', 'fo3'), *ld(1, CUR), cmp(1, 8), ('bne', 'fo5'), imm(10, 1), lab('fo5'), mov(8, 1), call('DROP'), ('bra', 'fo8'),
    lab('fo3'), mov(6, 1), imm(2, 0), call('SETLINK'), call('SAVE'), ('bra', 'fo8'),
    lab('fo4'), mov(8, 1), call('AT'), lb(1, 14, 1), b('752e80'), lb(0, 15, 1), b('752f7f'), orr(14, 15), sb(15, 0, 1),        # Yaesu's flag, bit 7 of byte 1, stays
    mov(1, 9), mov(0, 2), imm(3, REC), lab('fo6'), lb(1, 14), lb(2, 15), cmp(14, 15), ('bne', 'fo7'), addi(1, 1), addi(2, 1), subi(3, 1), ('bne', 'fo6'), ('bra', 'fo8'),
    lab('fo7'), mov(9, 1), mov(0, 2), imm(3, REC), b('7f8f'), call('SAVE'), *ld(1, CUR), cmp(1, 8), ('bne', 'fo8'), imm(10, 1),
    lab('fo8'), addi(6, 1), cmpi(6, 5), ('bltu', 'fo1'),
    cmpi(10, 0), ('beq', 'fo9'), *ld(1, CUR), call(SELECT), lab('fo9'), unframe(ROOM), pop(6, 10), RET,

    # ---- every frame with the PMG layout, before it is compared: r1 = it, r2 = the last one sent (what is chosen here goes out: the link
    # loses none, make_main_link.py).  Data 0x9B = 0xC0 | on the air << 5 | the filled columns; 0x9C = a part, 0x9D-0xA1 = its five bytes:
    #   0-19   column = part / 4: ten letters of the name in two; two more, mode | tone << 5, shift << 6 | channel >> 8, channel; the tone's figures, four, packed
    #   0x20   PO, SWR, ALC, COMP, ID;  0x21   VDD, TEMP, AMMETER << 7, T-COLOR << 4, AMMETER without its gauge << 6 | STYLE << 1 | METER LOOK in bits 5 and 7 (a step of one alone would not go: TRY): our meter block has no room on this page (make_main_meters.py)
    # A name part when the last was a reading, else a reading that moved, else a name part, else what stands there
    lab('CARDSX'), push(1, 3), push(6, 11), mov(1, 6), mov(2, 7), b('726b9e00'),                       # r11 = data 0x9D
    lb(7, 1, 1), cmpi(1, 4), ('beq', 'ca1'), call('FOLLOW'), *sti(LEFT, ROUNDS), *sti(PART, 0), *sti(FORCE, 3),
    lab('ca1'), *ld(1, PICK), cmpi(1, 0), ('beq', 'ca3'), *sti(FORCE, 3), *ld(2, KEYED), cmpi(2, 0), ('bne', 'ca2'), *scr(1), cmpi(1, 8), ('beq', 'ca3'),       # the picker, closed by a key ...
    *sti(PICK, 0), cmpi(1, 0), ('bne', 'ca3'), lab('ca2'), call('CLOSE'),                                                            # ... or by transmitting: the page's screen again
    lab('ca3'), lb(6, 1), cmpi(1, 0x37), ('beq', 'ca9'),
    call('MASK'), b('7871'), b('7861'), *ld(2, KEYED), cmpi(2, 0), ('beq', 'ca4'), b('7851'), lab('ca4'), ('', bytes([0xC7, 0x61, 0x9C])),       # bset #7, #6, #5, r1
    imm(8, 255), lb(7, 1, 1), cmpi(1, 4), ('bne', 'ca5'), ('', bytes([0x59, 0x71, 0x9C])), cmpi(1, 128), ('bltu', 'ca5'), ('', bytes([0x59, 0x78, 0x9D])),    # r8 = the part that went last, 255 none
    lab('ca5'), cmpi(8, 0x20), ('bltu', 'ca6'), call('NPART'), ('bne', 'ca9'), cmpi(8, 0x20), ('bne', 'ca6'), call('MB'), ('bne', 'ca9'),
    lab('ca6'), call('MA'), ('bne', 'ca9'), call('MB'), ('bne', 'ca9'), call('NPART'), ('bne', 'ca9'),
    ('', bytes([0xC7, 0x68, 0x9D])), mov(11, 1), mov(7, 2), b('72229e00'), imm(3, 5), b('7f8f'),
    lab('ca9'), pop(6, 11), pop(1, 3), RET,

    # each: r1 = 1 and flags "ne" when it has filled the part.  r6 the frame, r11 its data 0x9D; r9, r10 are free
    lab('NPART'), *ld(1, LEFT), cmpi(1, 0), ('beq', 'np0'), subi(1, 1), sb(1, 14), *ld(10, PART), mov(10, 1), addi(1, 1), cmpi(1, 20), ('bltu', 'np1'), imm(1, 0), lab('np1'), sb(1, 14),
    ('', bytes([0xC7, 0x6A, 0x9D])), mov(11, 1), imm(2, 0), imm(3, 5), lab('np2'), sb(2, 1), addi(1, 1), subi(3, 1), ('bne', 'np2'),
    mov(10, 1), shr(1, 2), call('PLACE'), cmpi(2, 0), ('beq', 'np9'), call('AT'), mov(1, 9), mov(10, 1), andi(1, 3), cmpi(1, 2), ('bgeu', 'np3'),
    mul(1, 10), mov(9, 2), addi(2, 59), add(1, 2), mov(11, 1), imm(3, 5), call('NAME'), ('bra', 'np9'),
    lab('np3'), ('bne', 'np5'), mov(9, 2), addi(2, 79), mov(11, 1), imm(3, 2), call('NAME'),
    lb(9, 1), b('75211f'), lb(9, 2, 3), andi(2, 7), shl(2, 5), orr(2, 1), sb(1, 11, 2),
    mov(9, 1), call('SHIFT'), shl(1, 6), mov(1, 9), mov(10, 1), shr(1, 2), call('LINK'), b('7601e703'), ('bleu', 'np4'), imm(1, 0),
    lab('np4'), sb(1, 11, 4), shr(1, 8), orr(9, 1), sb(1, 11, 3), ('bra', 'np9'),
    lab('np5'), lb(9, 2, 3), andi(2, 7), cmpi(2, 0), ('beq', 'np9'), cmpi(2, 3), ('beq', 'np6'), lb(9, 1, 51), cmpi(1, 50), ('bgeu', 'np9'), li(14, TONES), ('bra', 'np7'),
    lab('np6'), lb(9, 1, 52), cmpi(1, 104), ('bgeu', 'np9'), li(14, CODES),
    lab('np7'), mul(1, 21), add(14, 1), imm(2, 0), lab('np8'), lb(1, 14), addi(1, 1), cmpi(14, 0x2E), ('beq', 'np8'), b('71eed0'), cmpi(14, 10), ('bgeu', 'npa'), shl(2, 4), orr(14, 2), ('bra', 'np8'),
    lab('npa'), sb(2, 11, 1), shr(2, 8), sb(2, 11),
    lab('np9'), imm(1, 1), cmpi(1, 0), RET, lab('np0'), imm(1, 0), cmpi(1, 0), RET,
    # r1 = a record -> r1 = its shift, 0 -, 1 none, 2 +: FM and C4FM only; "auto" as Yaesu works it out (0xFFECE430)
    lab('SHIFT'), lb(1, 2), b('75221f'), *[x for m in (6, 7, 10, 11, 17, 18, 29, 30) for x in (cmpi(2, m), ('beq', 'sh1'))], lab('sh0'), imm(1, 1), RET,
    lab('sh1'), lb(1, 2, 2), shr(2, 6), cmpi(2, 3), ('beq', 'sh2'), mov(2, 1), RET,
    lab('sh2'), call('HZ'), frame(4), mov(0, 2), call(ARS), unframe(4), b('5b11'), cmpi(1, 1), ('bgtu', 'sh0'), imm(2, 0), ('beq', 'sh3'), imm(2, 2), lab('sh3'), mov(2, 1), RET,
    # the readings, from where Yaesu's own meter takes them (make_main_meters.py)
    lab('MA'), *ld(3, BLOCK + 4), *ld(4, BLOCK + 7), *ld(1, SPA), cmpi(1, 0), ('bne', 'ma3'),
    *ld(1, PO_RANGE), cmpi(1, 0), li(14, BLOCK + 5), ('beq', 'ma1x'), addi(14, 1), lab('ma1x'), lb(14, 1), *ld(2, SWR_VAR), cmpi(2, 2), li(14, BLOCK), ('bne', 'ma2'), addi(14, 1), lab('ma2'), lb(14, 2),
    *ld(5, BLOCK + 3), ('bra', 'ma4'),
    lab('ma3'), *ld(1, AMP + 5), *ld(2, AMP + 7), *ld(5, AMP + 9),
    lab('ma4'), imm(9, 1), li(10, SENTM), ('bra', 'TRY'),
    lab('MB'), *ld(1, BLOCK + 2), *ld(2, BLOCK + 8), *ld(3, SPA), cmpi(3, 0), ('beq', 'mb1'), *ld(2, AMP + 10), *ld(3, VDD_OWN), cmpi(3, 0), ('bne', 'mb1'), *ld(1, AMP + 8), b('7611f800'), b('6881'),        # x 248 / 256: the amplifier's volts (make_main_meters.py)
    lab('mb1'), b('7ea2'), *ld(2, SENTM + 5), call(VOLTS), cmp(1, 2), ('beq', 'mb2'), *ld(3, FORCE), b('7813'), sb(3, 14), lab('mb2'), b('7eb2'),        # the average, one step too: FORCE's bit 1 lets it out
    *ld(3, AMMETER), mov(3, 5), shl(3, 7), andi(5, 2), shl(5, 5), *ld(4, TEXT_COLOR), shl(4, 4), call(LOOKB), orr(9, 5), imm(9, 2), li(10, SENTM + 5),
    # r1-r5 into the part if one moved by two or more, or it is forced (r9 = its bit); one that did not goes as it went last (r10)
    lab('TRY'), *[sb(k, 11, k - 1) for k in range(1, 6)], ('', bytes([0xC7, 0x69, 0x9D])), *ld(4, FORCE), andr(9, 4), mov(4, 5), mov(11, 3), imm(15, 5),
    lab('tr1'), lb(3, 1), lb(10, 2), cmpi(4, 0), ('bne', 'tr2'), mov(1, 14), sub(2, 14), addi(14, 1), cmpi(14, 3), ('bgeu', 'tr2'), sb(2, 3), ('bra', 'tr3'),
    lab('tr2'), imm(5, 1), sb(1, 10), lab('tr3'), addi(3, 1), addi(10, 1), subi(15, 1), ('bne', 'tr1'),
    cmpi(5, 0), ('beq', 'np0'), ('', bytes([0x59, 0x61, 0x9D])), addi(1, 0x1F), ('', bytes([0xC7, 0x61, 0x9D])), *ld(1, FORCE), b('7e09'), andr(9, 1), b('7e09'), sb(1, 14), ('bra', 'np9'),
]
for n in range(5): prog += [lab('OPEN%d' % n), cmpi(1, 0), ('bne', 'tg9'), imm(2, n), jump('OPENC')]
for n in range(5): prog += [lab('R%d' % n), cmpi(1, 0), ('bne', 'tg9'), imm(2, n), jump('TROW')]
for n in range(4): prog += [lab('G%d' % n), cmpi(1, 0), ('bne', 'tg9'), imm(2, n), jump('TGROUP')]
for n in ('EMPTY', 'BACK', 'UP', 'DOWN'): prog += [lab('X' + n), cmpi(1, 0), ('bne', 'tg9'), jump('T' + n)]
GROUPS = ((AIR, V144, U430), (AIR,) * 3, (V144,) * 3, (U430,) * 3)       # ALL, AIR, 144, 430


def image():
    size = lambda k, v: 0 if k.endswith(':') else len(v) if k == '' else 6 if k[:2] == 'li' else 4 if k in ('bsr', 'jmp') else 5
    labels, pc = {}, BASE
    for k, v in prog:
        if k.endswith(':'): assert k[:-1] not in labels, k; labels[k[:-1]] = pc
        pc += size(k, v)
    labels['GROUPS'] = pc + 3 & ~3
    out = bytearray()
    for k, v in prog:
        pc = BASE + len(out)
        if k.endswith(':'): continue
        to = labels[v] if isinstance(v, str) else v
        if k == '': out += v
        elif k[:2] == 'li': out += bytes([0xFB, int(k[2:]) << 4 | 2]) + struct.pack('<I', to)
        elif k in ('bsr', 'jmp'): out += bytes([5 if k == 'bsr' else 4]) + (to - pc & 0xFFFFFF).to_bytes(3, 'little')
        elif k == 'bra': out += bytes([0x38]) + (to - pc & 0xFFFF).to_bytes(2, 'little') + b'\x03\x03'
        else: out += bytes([0x20 | COND[INV[k]], 5, 0x38]) + (to - pc - 2 & 0xFFFF).to_bytes(2, 'little')
    out = out.ljust(labels['GROUPS'] - BASE, b'\x03') + b''.join(struct.pack('<I', a) for g in GROUPS for a in g)
    return bytes(out), labels


def main(show=False):
    code, at = image(); v5 = (ROOT / 'firmware/decoded/main_sq9pd_v5.bin').read_bytes(); runs = []
    assert v5[BASE - FLASH:BASE - FLASH + len(code)] == b'\xff' * len(code)
    def site(addr, old, label, op):
        old = H(old); assert v5[addr - FLASH:addr - FLASH + len(old)] == old, hex(addr)
        runs.append(['0x%08X' % addr, old.hex(), (bytes([op]) + (at[label] - addr & 0xFFFFFF).to_bytes(3, 'little')).ljust(len(old), b'\x03').hex()])
    site(0xFFF29C3E, 'fbe2e0b18300', 'DIAL', 4)
    site(0xFFEDBE55, '05f4abfe', 'ISFM', 5); site(0xFFEDBE5F, '0553affe', 'TONEOF', 5)
    site(0xFFEFC45A, '056bf0fc', 'ADD', 5); site(0xFFEFC486, '05243803', 'NEWCUR', 5); site(0xFFEFC548, '05b8eefc', 'DROP', 5)
    old = 'fbe2511400005aee7e2a601e5be1'                        # count - 1, the new channel's place at Yaesu's
    assert v5[0xFFEFC45E - FLASH:][:14].hex() == old; runs.append(['0xFFEFC45E', old, (H('fbe2') + struct.pack('<I', NEWI) + H('58e1')).ljust(14, b'\x03').hex()])
    assert v5[0xFFEC9290 - FLASH:][:2] == H('615e'); runs.append(['0xFFEC9290', '615e', '61ae'])       # touches the PMG page takes: 0x4A0 + 5 -> + 10, ours too
    names = {**{W_OPEN + n: 'OPEN%d' % n for n in range(5)}, **{W_ROW + n: 'R%d' % n for n in range(5)}, **{W_GROUP + n: 'G%d' % n for n in range(4)},
             W_EMPTY: 'XEMPTY', W_BACK: 'XBACK', W_UP: 'XUP', W_DOWN: 'XDOWN'}
    for ev, name in names.items():
        a = KEYS + 4 * ev; assert struct.unpack_from('<I', v5, a - FLASH)[0] == NOTHING, hex(ev)
        runs.append(['0x%08X' % a, struct.pack('<I', NOTHING).hex(), struct.pack('<I', at[name]).hex()])
    for key, was, name in ((0x303, K_BAND, 'KBAND'), (0x304, K_MODE, 'KMODE')):
        a = KEYS + 4 * key; assert struct.unpack_from('<I', v5, a - FLASH)[0] == was
        runs.append(['0x%08X' % a, struct.pack('<I', was).hex(), struct.pack('<I', at[name]).hex()])
    lk = b''.join(v if k == '' else bytes([0xFB, int(k[2:]) << 4 | 2]) + struct.pack('<I', v) for k, v in [*ld(10, OPTS), mov(10, 9), andi(9, 1), shl(9, 5), andi(10, 2), shl(10, 6), orr(10, 9), *ld(10, STYLE_AT), shl(10, 1), orr(10, 9), RET])
    assert v5[LOOKB - FLASH:][:len(lk)] == b'\xff' * len(lk) and LOOKB + len(lk) <= 0xFFFBF200; runs.append(['0x%08X' % LOOKB, (b'\xff' * len(lk)).hex(), lk.hex()])
    runs.append(['0x%08X' % BASE, (b'\xff' * len(code)).hex(), code.hex()])
    (ROOT / 'patches/kn0me/main/130_pmg.json').write_text(json.dumps({'name': 'PMG: channels linked to MEM, and their picker (MAIN)',
        'description': 'Built by tools/dev/make_main_pmg.py.', 'runs': runs}, indent=1) + '\n')
    if show:
        import ctypes as C; from rxcpu import RXCPU
        cpu = RXCPU(); buf = cpu.map(BASE & ~0xFFF, 0x2000); C.memmove(C.addressof(buf) + (BASE & 0xFFF), code, len(code)); print(cpu.dis(BASE, 1100))
    print(len(code), 'bytes to', hex(BASE + len(code)))


if __name__ == '__main__': main('-v' in sys.argv)
