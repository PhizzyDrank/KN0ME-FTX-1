"""The scope line's MAIN half.  Writes patches/kn0me/main/100_scope_line.json: one routine, called by the meter stub
(make_main_meters.py) for every state frame it fills.  r1 = the frame's data 0x96, r4 = its data 0x86; r1-r3, r5, r14, r15 are free there.

  data 0x96-0xA0   a part of the digital panel while one goes out (its first byte has bit 7), else 0x40 | GLYPH and MY CALLSIGN, ten letters
                   as SETUP > DISPLAY SETTING > DISPLAY has them now
  data 0xA1        bits 4-6 the picture chosen
  data 0x85        METER LOOK in bits 0-3, VISUALIZER's low bits in 4-5 (make_main_visual.py), bit 7 once chosen, else 0 but for those (make_main_boxes.py, LOOKS); bit 6: AMMETER without its gauge: over the first S reading, which nobody reads
  data 0x2F        with the picture AGC: how far the AGC of the receiver in focus has the gain down, from the IF DSP (GAIN below)
  data 0x30, 0x31  the same for the AGC key (display's agc_key.c), of MAIN and of SUB: the deepest of each quarter of a second.  0 in dual, which has no such key
  data 0x2A-0x2E   the levels beside the indicators (make_main_boxes.py, LVLS).  Soft key 0's text field: PAGE's "1/4" and its 0 end at 0x29

One choice for every band and mode, on receive and on the air: bits 4-7 of AMMETER's byte.

    .venv/bin/python tools/dev/make_main_line.py [-v]"""
import ctypes as C, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'emulator/rxmain'), str(ROOT / 'tools/dev')]
from make_main_meters import LINE, DV_PUB, AMMETER, LEVELS, V_LOOK               # noqa: E402
GLYPH_AT = 0x4E9F                                               # CALL's glyph: a saved byte nobody uses, 0 from the factory
CALL = 5201 + 14055                                             # MY CALLSIGN, 10 letters
H = bytes.fromhex
li = lambda r, v: H('fb%xa' % r) + v.to_bytes(2, 'little') if v < 0x8000 else H('fb%x2' % r) + v.to_bytes(4, 'little')
CALLSIGN = li(14, GLYPH_AT) + H('58ee') + H('752e3f') + H('753e40') + H('c31e')     # GLYPH | 0x40 -> [r1]
CALLSIGN += H('6211') + li(2, CALL) + H('66a3') + H('7f8f')                  # add #1, r1 ; ... #10, r3 ; smovf
PANEL = li(2, DV_PUB) + H('66b3') + H('7f8f')                                             # ... #11, r3 ; smovf
code = li(14, DV_PUB) + H('58ee') + H('fd74ce80')                                    # movu.b [r14], r14 ; tst #0x80, r14
code += b'\x20' + bytes([2 + len(PANEL) + 2]) + PANEL + b'\x2e' + bytes([2 + len(CALLSIGN)]) + CALLSIGN      # beq ; ... bra
STYLE_AT, SENDS = 0x5098, 0xFFFBF000        # the style's number (make_main_custom.py), and the piece that sends it, in blank flash
import make_main_visual as V                                    # noqa: E402
# VISUALIZER and DV METER (make_main_visual.py, FRAMEX)
VIS = lambda at: b'\x05' + (V.FRAME - at & 0xFFFFFF).to_bytes(3, 'little') + H('ef1e' '643e' '6c4e' '57e5' '584e' '752e3f' 'ef1f' '682f' '643f' '6c6f' '57fe' 'c34e' '594e01' 'ef1f' '684f' '6c7f' '57fe' 'c74e01')
sends = H('ef35') + H('6425') + H('6c55') + H('fbf2') + STYLE_AT.to_bytes(4, 'little') + H('58ff') + H('effe') + H('643e') + H('6c2e') + H('57e5')      # r5 = no gauge << 5 | its low two bits << 2
sends += H('682f') + H('6c5f') + H('594e01') + H('752e1f') + H('57fe') + H('c74e01')
sends += VIS(SENDS + len(sends)) + H('02')               # the others: bits 5-6 of data 0x87, the frequency colour's
code += H('fbea224b') + H('58e3')
code += b'\x05' + (SENDS - LINE - len(code) & 0xFFFFFF).to_bytes(3, 'little')      # r3 = the byte: the picture << 4 | AMMETER in bits 0-1 ; r5 = its bit 1 (no gauge) << 5
code += H('594e1b') + H('752e8f') + H('752370') + H('573e') + H('c74e1b')       # 27[r4] & 0x8F | r3 & 0x70 ; rts
# The power-up frame (cmd 0x60, built at 0xFFED79A4 on): its last byte, 0x14B, is always 0 at Yaesu's; GLYPH goes there for the start-up screen (splash.c)
# AGC (picture 6; 7 before 26m): 0x2F = receiver << 7 | steps of 1.5 dB + 1, 0 = the DSP does not say.  With any other picture the byte stays as it was, so nothing more is sent
GAIN = 0x85FF3C                                                 # our RAM: MAIN's and SUB's
agc = H('71419b') + H('581e') + H('687e') + li(5, GAIN) + H('4b5e') + H('58ee') + H('71110e') + H('c31e')      # r1 = data 0x21, bit 7 SUB ; its byte -> data 0x2F
# SQ9PD's SWR SCAN sends its own record in soft key 0's field, FF 'S' 'W' ...: then data 0x2A-0x31 are his (his window had not opened since 24h)
his = lambda ours: H('71459f') + H('5855') + H('7555ff') + b'\x20' + bytes([2 + len(ours)]) + ours        # add #-0x61, r4, r5 (data 0x25) ; movu.b [r5], r5 ; cmp #0xFF, r5 ; beq
part = H('755360') + b'\x21' + bytes([2 + len(agc)]) + agc                                 # cmp #0x60, r3 ; bne
# The DSP's status frame (20 bytes, every 20 ms; dv/dsp/glue.c, agc_hook): byte 13, always 0 at Yaesu's and read by nobody, tells the receivers in turn
TAKE_AT, TAKE_OLD = 0xFFEC27A4, H('8692' 'b209')                # mov.b r2, 26[r1] ; movu.b 9[r0], r1
put = H('ef2e') + H('687e') + li(1, GAIN) + H('4b1e') + H('c3e2')
# The AGC key's: PEAK the deepest so far, SHOW what the frame has, every 12th of the DSP's frames (0.24 s, six of each receiver).  All near GAIN
SHOW, PEAK, COUNT = GAIN + 2, 0x85FFFA, 0x85FFFC                # our RAM; the first two a byte a receiver
put += H('59e1') + bytes([PEAK - GAIN]) + H('4712') + H('2505') + H('c7e2') + bytes([PEAK - GAIN])       # PEAK[r14], r1 ; cmp r1, r2 ; bleu ; mov.b r2, PEAK[r14]
news = H('5d1e') + bytes([(PEAK - GAIN) // 2]) + H('d71e') + bytes([(SHOW - GAIN) // 2]) + H('660e') + H('d71e') + bytes([(PEAK - GAIN) // 2])      # both at once: movu.w, mov.w ; #0 -> PEAK, r14
put += li(1, GAIN) + H('591e') + bytes([COUNT - GAIN]) + H('621e') + H('61ce') + b'\x23' + bytes([2 + len(news)]) + news + H('c71e') + bytes([COUNT - GAIN])      # + 1 ; cmp #12 ; bltu ; ... ; COUNT
take = H('8692') + H('6102') + b'\x20' + bytes([2 + len(put)]) + put + H('b309') + H('02')      # 0: an older DSP file, the bytes stay 0 ; his 9[r0], over our return address 13[r0]
# r15 = look | 0x80 ; the saved byte's bit 7 clear: 0 ; -> data 0x85
code += li(14, V_LOOK) + H('58ef') + H('753f80') + H('fbea954e') + H('58ee') + H('fd74ce80') + H('2104') + H('660f') + H('575f')          # ... ; or r5, r15
code += H('7141ff') + H('c31f')                                   # add #-1, r4, r1 ; mov.b r15, [r1]
part += H('7141a4') + li(2, LEVELS) + H('6653') + H('7f8f')                    # add #-0x5C, r4, r1 (data 0x2A) ; ... #5, r3 ; smovf
part += H('724f7aff') + H('58fe') + H('7225') + (SHOW - LEVELS - 5 & 0xFFFF).to_bytes(2, 'little') + H('5c55') + H('612e') + H('2104') + H('6605') + H('d7f518')
code += his(part) + H('02')      # r15 = data 0 ; r5 = SHOW, 0 in dual ; -> data 0x30 ; rts
BOOT, BOOT_OLD = 0xFFED7A20, H('fbe251140000' '5aeef63d' 'fbf25fb10100' 'b809' 'fe0f1e' 'f909014b01' 'b809' 'fbe25fb10100' '660f' 'fe0e1f')
boot = H('fbea5114') + H('5aeff63d') + H('fb52') + (110943 + 330).to_bytes(4, 'little') + H('c35f') + H('5aef') + (GLYPH_AT - 5201).to_bytes(2, 'little') + H('c75f01')
boot += H('2e') + bytes([len(BOOT_OLD) - len(boot)])                                      # r14 = 5201 ; 0x14A as Yaesu ; 0x14B = GLYPH ; bra to his return
boot += H('03') * (len(BOOT_OLD) - len(boot))
TAKE = LINE + len(code); code += take
jump = b'\x05' + (TAKE - TAKE_AT & 0xFFFFFF).to_bytes(3, 'little')                    # bsr.a
assert LINE + len(code) <= 0xFFF93300, LINE + len(code) - 0xFFF93300                                                     # after make_main_band.py's

if __name__ == '__main__':
    from rxcpu import RXCPU
    cpu = RXCPU(); buf = cpu.map(LINE & ~0xFFF, 0x1000); C.memmove(C.addressof(buf) + (LINE & 0xFFF), code, len(code))
    print(cpu.dis(LINE, 90)); b2 = cpu.map(BOOT & ~0xFFF, 0x1000); C.memmove(C.addressof(b2) + (BOOT & 0xFFF), boot, len(boot)); print(cpu.dis(BOOT, 9))
    (ROOT / 'patches/kn0me/main/100_scope_line.json').write_text(json.dumps({'name': 'Scope line: its picture and the call sign to the display (MAIN)',
        'description': 'Built by tools/dev/make_main_line.py.', 'runs': [['0x%08X' % LINE, 'ff' * len(code), code.hex()], ['0x%08X' % SENDS, 'ff' * len(sends), sends.hex()], ['0x%08X' % BOOT, BOOT_OLD.hex(), boot.hex()], ['0x%08X' % TAKE_AT, TAKE_OLD.hex(), jump.hex()]]}, indent=1) + '\n')
    print(len(code), 'bytes')
