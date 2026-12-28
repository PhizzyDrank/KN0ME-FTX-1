"""Build patches/kn0me/main/010_all_meters.json (hand-assembled RX).

MAIN only sends the display a state frame when it differs from the last one
sent: the builder (e.g. 0xFFEE3FD6 for cmd 0x20) fills a new frame, and
compare-and-copy 0xFFEE459C(new = r1, last = r2, len = r3) copies it over the
last-sent buffer 0x1B15F and returns 1 when any byte differs; only then is
0x1B15F checksummed and sent.  So the meter block goes into the new frame at
the start of that compare: meter-only changes (VDD, ID, TEMP, ALC, ...) then
make a frame go out, and the stock checksum covers the block.

Hook: the first five bytes of 0xFFEE459C (add #-16,r0,r0; mov.l r1,12[r0])
become bsr.a stub; nop.  The stub acts only when r2 is the display's
last-sent buffer and the frame carries the state block, then runs the two
displaced instructions and returns.

Which frames: every screen's frame starts with the same 315 state bytes
(0xFFED7A49 builds them, 0xFFEDCC3A copies them), so all of them get the block
and the display never sees a state frame without it.  Of the compare's 26
callers two do not send a state frame: 0x65 (34 bytes, too
short) and the raw sender 0xFFEDCB06, which takes cmd and length from MAIN's
file block (+138635, +138636).  Every value stored there is 0x43, 0x44 or 0x45,
and no state frame uses those, so these three are left alone.  The link takes
them at 35, 7 and 263 bytes only (0xFFED5724), so 0x45 alone has room for the block:
it is the SD card's file data, 256 bytes of MEM LIST SAVE or MENU SAVE.  Once only 0x43 was left alone, and every 256 bytes of a saved
file had our block from byte 118 on.  A whitelist of commands missed 0x24, the DIMMER
pop-up: the display took that frame for a stock MAIN's, and TEMP and the ICOM
bars blinked at every knob click.
Two state frames skip the compare: 0x34 (message about an accessory) and 0x3A
copy new over last with smovf and send.  Their `mov.l #0x1B15F,r1; smovf`
becomes a call of DIRECT, which runs the compare instead: same copy, plus the
block.
Deadband: a reading is sent only when it moved by 2 counts or more from
the value already in the last-sent frame (same offsets in r2's buffer), so
ADC jitter of one count on an idle radio sends nothing.
The PMG page (layout byte, data 0, = 4) keeps its five channels at data 0x7B-0x9A:
its frames pass without a block.
The supply voltage goes by VOLTS instead: averaged, to the nearest step.  Its step is 0.068 V, so under the
deadband the readout went from 12.0 to 12.2 and never said 12.1.
Uses r4, r5 (argument registers this routine does not take) and r14, r15
(scratch); r1-r3 are saved around it.
"""
import sys, json, ctypes as C, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'emulator' / 'rxmain'))
from rxcpu import RXCPU
H = bytes.fromhex

BASE = 0xFFF87E80                 # blank flash (SQ9PD leaves it erased; its own code starts at 0xFFF88000)
SITE = 0xFFEE459C
SITE_OLD = H('7100f0a089')        # add #-16,r0,r0 ; mov.l r1,12[r0]
LAST = 0x1B15F                    # MAIN's last-sent display frame
COPIES = (0xFFEDE6B4, 0xFFEE1001) # senders of 0x34 and 0x3A: r2 = new, r3 = len; mov.l #LAST, r1 ; smovf
COPY_OLD = H('fb125fb10100' '7f8f')
BLOCK = 0x318DE                   # SWR a/b, VDD, ID, ALC, PO a/b, COMP, TEMP, S a/b

# Where Yaesu's own meter selector (0xFFEDBBBC) takes each TX reading from:
#   SPA-1 in use (0x50F4 != 0): PO, SWR, VDD, ID, TEMP from the amplifier's telemetry
#     (VDD only while byte 0x801326 is 0); ALC and COMP always from the field unit
#   otherwise: PO from 0x318E3, or 0x318E4 when 0x4B10 != 0; SWR from 0x318DE, or
#     0x318DF when 0x8013D4 == 2
# The stub does the same, so a bar always agrees with the needle for that meter.
SPA, AMP = 0x50F4, 0x33922        # amp in use; telemetry: +5 PO, +7 SWR, +8 VDD, +9 ID, +10 TEMP
PO_RANGE, SWR_VAR, VDD_OWN = 0x4B10, 0x8013D4, 0x801326
iSWR, iSWR2, iVDD, iID, iPO, iPO2, iTEMP = 0, 1, 2, 3, 5, 6, 8      # index in the block
AMMETER = 0x4B22                   # 0 TX ONLY, 1 ALWAYS: a spare byte of MAIN's saved settings
SCOPE_GRID = 0x4AA5                # 0 YAESU, 1 QUIET, 2 HORIZON, 3 OPEN, 4-8 RULER ... WATER (data 0x89 bits 0-1, 0x86 bit 5, 0x88 bit 3): a byte of MAIN's saved settings nobody uses
TEXT_COLOR = 0x4A9E                # T-COLOR, 0 AMBER: another (make_main_custom.py)
AUDIO_COLOR = 0x4AE2               # A-COLOR, 0 Yaesu's own, 1-17, AF BARS (bit 7), DV METER off (bit 6): another
DV_NOW, DV_PUB = 0x85FF40, 0x85FF68   # tools/dev/make_main_dv.py, NOW and PUB
CARDS = 0xFFF9800C
LEVELS = 0x85FFF4                  # make_main_boxes.py, LVLS: five bytes for data 0x2A (make_main_line.py)
V_LOOK, V_PIC = 0x85FF3A, 0x85FF3B  # METER LOOK and C4FM PICTURE, our RAM (make_main_boxes.py); data 0x85 has them (make_main_line.py)
W_LOOK = 0x4C5                     # the display's reports of them: look 0-3, then picture 0-2 (style.c)
LINE = 0xFFF93200                  # tools/dev/make_main_line.py
SCOPE_ROW = 0x85FF38              # data 0xA1: SPOTS and BCLO on, as STAT puts them together (make_main_boxes.py SENT)
BPF_SSB, BPF_AM = 0x499E, 0x49B1   # TX BPF SEL: 0-4 50-3050 ... 400-2600 Hz, SSB 5/6 and AM 5 50-4000 Hz (SQ9PD)


def byte_at(addr):                                   # movu.b [addr], r14
    return ('', H('fbe2') + addr.to_bytes(4, 'little') + H('58ee'))
def put(i):                                          # mov.b r1, (1+i)[r4]
    return ('', H('c741') + bytes([1 + i]))
def own(i):                                          # movu.b (1+i)[r4], r1
    return ('', H('5941') + bytes([1 + i]))
def amp(k):                                          # movu.b k[r5], r1
    return ('', H('5951') + bytes([k]))


prog = [
    ('', H('fbe2') + LAST.to_bytes(4, 'little')),   # mov.l #0x1B15F, r14
    ('', H('47e2')),                                 # cmp r14, r2
    ('bne.w', 'end'),
    ('', H('581e')),                                 # movu.b [r1], r14   cmd byte
    ('', H('71efbd')), ('', H('613f')), ('bc', 'size'),     # add #-0x43, r14, r15 ; cmp #3, r15: 0x43-0x45 are raw data (the SD card's files)
    ('out:', b''), ('bra.w', 'end'),
    ('size:', b''), ('', H('7553a2')), ('bnc', 'out'),      # cmp #0xA2, r3: room for data 0x7B-0xA0?
    ('', H('591e01')), ('', H('614e')), ('beq.w', 'pmg'),   # movu.b 1[r1], r14 ; cmp #4: the PMG page has its channels there
    ('', H('6e13')),                                 # pushm r1-r3      (r1 new, r2 last, r3 len)
    ('', H('71147c')),                               # add #0x7C, r1, r4  -> new data byte 0x7B
    ('', H('f844c5')),                               # mov.b #0xC5, [r4]   marker
    # the field unit's eleven bytes
    ('', H('714101')),       # add #1, r4, r1
    ('', H('fb22') + BLOCK.to_bytes(4, 'little')),   # mov.l #0x318DE, r2
    ('', H('66b3')),                                 # mov.l #11, r3
    ('', H('7f8f')),                                 # smovf
    # then the sources the stock selector would pick
    byte_at(SPA), ('', H('610e')), ('bne', 'amp'),
    byte_at(PO_RANGE), ('', H('610e')), ('beq', 'swr'),
    own(iPO2), put(iPO),
    ('swr:', b''),
    byte_at(SWR_VAR), ('', H('612e')), ('bne', 'send'),
    own(iSWR2), put(iSWR),
    ('bra', 'send'),
    ('amp:', b''),
    ('', H('fb52') + AMP.to_bytes(4, 'little')),     # mov.l #0x33922, r5
    amp(5), put(iPO), amp(7), put(iSWR), amp(9), put(iID), amp(10), put(iTEMP),
    byte_at(VDD_OWN), ('', H('610e')), ('bne', 'send'),
    amp(8), ('', H('7611f800')), ('', H('6881')), put(iVDD),     # x 248 / 256: the amplifier puts 13.8 V at 210 (its ROM 0x246D), MAIN and our readout at 203
    ('send:', b''),
    # deadband against the last-sent frame
    ('', H('a80d')),                                 # mov.l 4[r0], r5  = saved r2 (last sent)
    ('', H('71557c')),                               # add #0x7C, r5, r5 -> last-sent data byte 0x7B
    ('dead:', b''), ('', b'DEAD'),                   # bsr.a: the eleven readings against the last ones sent; r4 -> data 0x86
    # data 0x86: A-COLOR (make_main_custom.py), over the second S reading, which nothing on DISPLAY reads (the bars follow the needle's byte)
    # bit 5: SCOPE GRID's bit 2.  r15 is free until data 0x88
    byte_at(AUDIO_COLOR), ('', H('efef')), byte_at(SCOPE_GRID), ('', H('644e')), ('', H('6c3e')), ('', H('57ef')),     # and #4 ; shll #3 ; or
    ('', H('c34f')),                                 # mov.b r15, [r4]
    # data 0x88: the TX passbands (SETUP > RADIO SETTING > MODE SSB / MODE AM > TX BPF SEL), value + 1 in each nibble:
    # low SSB, high AM. r4 is on data 0x86 after the loop. Not 0x87: that is the frequency colour's setting
    # (make_freq_colors.py, STYLE_BYTE), which this store overwrote in 2cdf731 (soak).
    byte_at(BPF_SSB), ('', H('621e')), ('', H('efef')),          # r15 = SSB + 1
    byte_at(BPF_AM), ('', H('621e')), ('', H('6c4e')),           # r14 = (AM + 1) << 4
    ('', H('57ef')),                                 # or r14, r15
    # bit 7, free above AM's three bits: CUSTOM page's AMMETER = ALWAYS (make_main_custom.py)
    byte_at(AMMETER), ('', H('6c7e')), ('', H('57ef')),          # shll #7, r14 ; or r14, r15
    # bit 3, free above SSB's (1-6): SCOPE GRID's bit 3
    byte_at(SCOPE_GRID), ('', H('648e')), ('', H('57ef')),       # and #8, r14 ; or r14, r15
    ('', H('c74f02')),                               # mov.b r15, 2[r4]   data 0x88
    # data 0x89: FUNC's CUSTOM page (make_main_custom.py): GRID's bits 0-1, D-COLOR's CRIMSON / OCEAN bits 2-3, T-COLOR bits 4-7
    byte_at(SCOPE_GRID), ('', H('643e')), ('', H('efef')), byte_at(TEXT_COLOR), ('', H('6c4e')), ('', H('57ef')),      # r15 = grid | T-COLOR << 4
    # bits 2-3: D-COLOR 17 CRIMSON = 1, 18 OCEAN = 2 (setting 16, 17), else 0: (v >> 4) + (v & v >> 4), v <= 17 (make_main_custom.py, SC6)
    byte_at(0x5007), ('', H('efe1')), ('', H('684e')), ('', H('53e1')), ('', H('4be1')), ('', H('6c21')), ('', H('571f')),
    ('', H('c74f03')),                               # mov.b r15, 3[r4]
    # data 0xA1: SPOTS on the CUSTOM page, 0-5 (OFF, ON, LICENSE, FREQ, PEAKS, YAESU; make_main_custom.py, our RAM: INIT
    # clears it, so DISPLAY takes it only while the AGC byte's bit 7 says it is not 0, make_main_boxes.py)
    byte_at(SCOPE_ROW), ('', H('c74e1b')),           # mov.b r14, 27[r4]
    # data 0x8A-0x95: what the DSP hears, six 16-bit words as tools/dev/make_main_dv.py last read them
    ('', H('714104')), ('', H('fb22') + DV_NOW.to_bytes(4, 'little')), ('', H('66c3')), ('', H('7f8f')),    # add #4, r4, r1 ; mov.l #DV_NOW, r2 ; mov.l #12, r3 ; smovf
    # data 0x96-0xA0: a third of its signal panel
    # ... or the call sign, and the scope line's two choices (make_main_line.py): r1 -> data 0x96, r4 -> data 0x86
    ('line:', b''), ('', b'LINE'),
    ('', H('6f13')),                                 # popm r1-r3
    ('end:', b''),
    ('', H('7ebe')),                                 # pop r14   (our return address)
    ('', SITE_OLD),                                  # the two displaced instructions
    ('', H('7f0e')),                                 # jmp r14
    ('pmg:', b''), ('', b'CARD'), ('bra', 'end'),     # its columns and their names (make_main_pmg.py, CARDS)
]
# the second piece, after make_main_dv.py's (0xFFF93534): the deadband, and the volts' average
DEAD_AT, DEAD_END, VAVG = 0xFFF93540, 0xFFF93600, 0x85FFFE      # VAVG: the average, 8.8 bits, in our RAM (cleared at power-up, make_main_boxes.py)
dead = [
    ('', H('66be')),                                 # mov.l #11, r14
    ('loop:', b''),
    ('', H('6214')), ('', H('6215')),                # add #1, r4 ; add #1, r5
    ('', H('5841')), ('', H('5852')),                # movu.b [r4], r1   live ; movu.b [r5], r2   last sent
    ('', H('619e')), ('bne', 'plain'),               # cmp #9, r14: the third, VDD
    ('', b'VOLT'), ('', H('c341')), ('bra', 'next'),  # bsr.a VOLTS ; mov.b r1, [r4]
    ('plain:', b''), ('', H('ef1f')), ('', H('432f')), ('', H('621f')), ('', H('613f')),     # r15 = live - sent + 1 ; cmp #3
    ('bc', 'next'),                                  # moved by two or more: it stays
    ('', H('c342')),                                 # mov.b r2, [r4]   jitter: resend the old value
    ('next:', b''), ('', H('601e')), ('bne', 'loop'), ('', H('02')),
    # r1 = the volts now, r2 = as last sent -> r1 = what to send (r3, r15 used).  Three steps off the average: at once, the average starts from there
    ('VOLTS:', b''), ('', H('fb32') + VAVG.to_bytes(4, 'little')), ('', H('5c3f')),          # movu.w [r3], r15
    ('', H('6c81')), ('', H('43f1')), ('', H('ef13')), ('', H('7e23')), ('', H('76030003')), ('bc', 'far'),     # r1 = live * 256 - average ; |r1| >= 0x300
    # nearer: a 16th of the way every 30 ms or a frame (half a second to one in all), whatever the page's pace; timer 0x8B, nobody else's
    ('', H('7eae')), ('', H('6e15')), ('', H('75418b')), ('', b'DONE'), ('', H('6101')), ('beq', 'early'),
    ('', H('75418b')), ('', H('75421e')), ('', b'STRT'), ('', H('6f15')), ('', H('7ebe')), ('', H('6a41')), ('bra', 'far'),
    ('early:', b''), ('', H('6f15')), ('', H('7ebe')), ('', H('6601')),
    ('far:', b''), ('', H('fb32') + VAVG.to_bytes(4, 'little')), ('', H('5c3f')), ('', H('4bf1')), ('', H('d331')),      # the average again (r3, r15 were used) ; add ; mov.w r1, [r3]
    ('', H('ef23')), ('', H('6c83')), ('', H('4313')), ('', H('7e23')), ('', H('7553c0')), ('bgtu', 'new'),      # |sent * 256 - average| > 3/4 of a step
    ('', H('ef21')), ('', H('02')),                  # as it was
    ('new:', b''), ('', H('72118000')), ('', H('6881')), ('', H('02')),                      # the nearest step
]
OP = {'beq': 0x20, 'bne': 0x21, 'bc': 0x22, 'bnc': 0x23, 'bra': 0x2E, 'bgtu': 0x24, 'bleu': 0x25,     # .b: 2 bytes
      'beq.w': 0x3A, 'bne.w': 0x3B, 'bra.w': 0x38}                         # .w: 3 bytes


def assemble(prog):
    labels, pc = {}, 0
    names = [k for k, _ in prog if k.endswith(':')]; assert len(names) == len(set(names)), 'a label twice'      # the last one would win, silently
    for k, v in prog:
        if k.endswith(':'): labels[k[:-1]] = pc
        else: pc += (3 if k.endswith('.w') else 2) if k in OP else len(v)
    out, pc = bytearray(), 0
    for k, v in prog:
        if k.endswith(':'): continue
        if k in OP:
            d = labels[v] - pc
            n = 2 if k.endswith('.w') else 1
            out += bytes([OP[k]]) + d.to_bytes(n, 'little', signed=True); pc += 1 + n
        else:
            out += v; pc += len(v)
    return bytes(out)


DEAD_CODE = assemble(dead)
VOLTS = DEAD_AT + DEAD_CODE.index(H('fb32') + VAVG.to_bytes(4, 'little'))
k = DEAD_CODE.index(b'VOLT'); DEAD_CODE = DEAD_CODE[:k] + b'\x05' + (VOLTS - (DEAD_AT + k)).to_bytes(3, 'little') + DEAD_CODE[k + 4:]
for name, to in ((b'DONE', 0xFFEA51F5), (b'STRT', 0xFFEA517C)):          # MAIN's timers: r1 = the number ; r2 = ms
    k = DEAD_CODE.index(name); DEAD_CODE = DEAD_CODE[:k] + b'\x05' + (to - (DEAD_AT + k) & 0xFFFFFF).to_bytes(3, 'little') + DEAD_CODE[k + 4:]
assert DEAD_AT + len(DEAD_CODE) <= DEAD_END


if __name__ == '__main__':
    code = assemble(prog); k = code.index(b'LINE'); assert code.count(b'LINE') == 1
    code = code[:k] + b'\x05' + (LINE - (BASE + k) & 0xFFFFFF).to_bytes(3, 'little') + code[k + 4:]      # bsr.a
    k = code.index(b'CARD'); assert code.count(b'CARD') == 1; code = code[:k] + b'\x05' + (CARDS - (BASE + k) & 0xFFFFFF).to_bytes(3, 'little') + code[k + 4:]
    k = code.index(b'DEAD'); assert code.count(b'DEAD') == 1; code = code[:k] + b'\x05' + (DEAD_AT - (BASE + k) & 0xFFFFFF).to_bytes(3, 'little') + code[k + 4:]
    direct = BASE + len(code)                        # DIRECT: r2 = new, r3 = len
    code += H('ef21') + H('fb22') + LAST.to_bytes(4, 'little')     # mov.l r2, r1 ; mov.l #LAST, r2
    code += b'\x04' + (SITE - (BASE + len(code)) & 0xFFFFFF).to_bytes(3, 'little')      # bra.a compare
    cpu = RXCPU(); buf = cpu.map(BASE & ~0xFFF, 0x2000)
    C.memmove(C.addressof(buf) + (BASE & 0xFFF), code, len(code))
    assert BASE + len(code) <= 0xFFF88000
    print(cpu.dis(BASE, 86))
    b2 = cpu.map(DEAD_AT & ~0xFFF, 0x1000); C.memmove(C.addressof(b2) + (DEAD_AT & 0xFFF), DEAD_CODE, len(DEAD_CODE)); print(cpu.dis(DEAD_AT, 66))
    d = BASE - SITE
    assert -(1 << 23) <= d < (1 << 23)
    site_new = bytes([0x05]) + (d & 0xFFFFFF).to_bytes(3, 'little') + H('03')   # bsr.a stub; nop
    print(cpu.dis(BASE, 1) and '')
    p = {'name': 'Send all meter readings to the display',
         'description': 'MAIN sends the display a state frame only when it differs from the last one sent '
                        '(compare-and-copy 0xFFEE459C into the last-sent buffer 0x1B15F). At the start of that '
                        'compare, for every frame with the state block (all but the raw data of cmd 0x43, 0x44 and 0x45, the SD card\'s files; frames under 0xA2 bytes; the PMG page) '
                        'headed for 0x1B15F, the stub writes marker 0xC5 at data byte 0x7B and MAIN\'s eleven '
                        'meter bytes (0x318DE-0x318E8: SWR a/b, VDD, ID, ALC, Po x2, COMP, TEMP, S a/b) at '
                        '0x7C-0x86, and at 0x88 the TX BPF SEL values of MODE SSB (low nibble) and MODE AM (bits 4-6), each + 1, with AMMETER in bit 7, at 0x89 SCOPE GRID, and at 0x8A-0x95 what the IF DSP hears (DV DECODER), 0x96-0xA0 half of its signal panel, at 0xA1 SPOTS (0-5). PO, SWR, VDD, ID and TEMP then take the source the stock meter selector '
                        '(0xFFEDBBBC) would: the SPA-1 telemetry (0x33922) when the amplifier is in use. Each is kept at the last-sent value unless it moved by 2 counts or more (deadband '
                        'against ADC jitter; VDD goes by its average). On the PMG page (layout byte 4) they hold the channels, so that page gets no block; on the other screens looked at they are zero. A real '
                        'change in any meter reading therefore sends a frame, and the stock checksum covers the block. '
                        'Reached from 0xFFEE459C (add #-16,r0,r0; mov.l r1,12[r0] -> bsr.a stub; nop); the '
                        'stub ends with those two instructions. The senders of 0x34 and 0x3A copied without comparing '
                        '(mov.l #0x1B15F,r1; smovf); they now call the compare through a 12-byte veneer after the '
                        'stub. Built by tools/dev/make_main_meters.py.',
         'runs': [['0x%08X' % SITE, SITE_OLD.hex(), site_new.hex()],
                  *[['0x%08X' % a, COPY_OLD.hex(),
                     (b'\x05' + (direct - a & 0xFFFFFF).to_bytes(3, 'little') + H('03') * 4).hex()] for a in COPIES],
                  ['0x%08X' % BASE, 'ff' * len(code), code.hex()],
                  ['0x%08X' % DEAD_AT, 'ff' * len(DEAD_CODE), DEAD_CODE.hex()]]}
    out = ROOT / 'patches' / 'kn0me' / 'main' / '010_all_meters.json'
    out.write_text(json.dumps(p, indent=1) + '\n')
    print(len(code), 'bytes ->', out)
