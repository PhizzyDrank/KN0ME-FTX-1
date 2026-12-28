"""MAIN's half of the decoder choice: SETUP > RADIO SETTING > DIGITAL > DV DECODER (C4FM ONLY, AUTO, DMR, NXDN 4800, NXDN 9600, P25),
and the DSP's report of what it hears, for the display.

    .venv/bin/python tools/dev/make_main_dv.py [-v]      # -> patches/kn0me/main/060_dv_decoder.json; -v lists the code

The item is made like AMMETER (tools/dev/make_main_boxes.py) with Yaesu's own routines.  SEND runs after Yaesu's background routine that
keeps the IF DSP's registers as MAIN wants them (0xFFEBAB67, SCI4, one register per pass).  When that has nothing to send and no answer is due, SEND writes
0xD500 + the choice to DSP register 0x0D50, through Yaesu's own "write a register" (0xFFEBFDAF): at once after a change, and again now and then,
so a lost write or a DSP that was reset gets it too.  A stock DSP ignores that register.
Bits 6 and 7 are LEVEL for MAIN and SUB (patches/kn0me/dv/level).

The report (patches/kn0me/dv/dsp/glue.c): DSP registers 0x0D51-53, and 0x1D51-53 for the second receiver: what is heard, the called id's
low and high half.  Every 8 passes, when the line is free, SEND asks for one of them with Yaesu's own "read a register"; Yaesu's loop takes the answer
into REGVAL and does nothing with a number it does not know.  SEND collects it there, into NOW; tools/dev/make_main_meters.py puts NOW into
every state frame (data 0x8A-0x95).

While something is heard, the nine registers of the signal panel come next, 0x0D56-5E or 0x1D56-5E (level.h): how far the symbols are from
where they belong, and how often each level came; and the caller's id, 0x0D5F-60 or 0x1D5F-60.  A receiver that hears
nothing is only asked whether it does, so a new call shows at once (the panel came 0.7 s after the DSP's report).  Until the DSP has measured
a first window there is no panel.  Only the receiver the display speaks of is read: the one
in focus, or the other when that one hears nothing.  They go out in three parts, PUB (data 0x96-0xA0), changed only once a part is complete,
and only after the part before it has gone (SENT); while a panel is out every 2nd pass asks, the line allowing (2.7 times as fast):
0x80 | receiver << 1 | half, the distance (2 bytes), eight bytes of columns; then 0x84 | receiver << 1, the distance, the caller's id (4 bytes; the
last four mean nothing).  With C4FM ONLY too: the DSP reports Fusion whatever the choice.
Fusion has no ids in our registers (Yaesu shows who calls), so neither the called id nor the third part is asked for or sent then.

What Fusion has instead is how the call came: DIRECT, the repeater's call sign, or NET (WIRES-X), ten letters.  PATH writes them
where the called id would be, half with each half of the columns: five letters of six bits, bit 1 = a repeater's call, bit 0 = which half.  Yaesu has already taken
the header apart (0xFFEC2ED4, 13 bytes per receiver) and kept the frame's six call signs (60 bytes: called, caller, downlink, uplink, two more).

Mind the twin of both routines, 0xFFEB8090 and 0xFFEBA6DA: the same code for SCI5, which is another chip.
"""
import sys, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]; OUT = ROOT / 'patches/kn0me/main/060_dv_decoder.json'
import make_main_boxes as mb
from make_main_boxes import b, call, jump, menu_name
from make_main_safe import LINKCHECK

LVDSP = mb.assemble()[1]['LVDSP']            # run make_main_boxes.py first, then this
PATHS = 0xFFF93400         # blank flash behind the C4FM glyph's half (make_main_c4fm_glyph.py, 0xFFF93300)
FICH, SIGNS, FIRST = 0x1523B, 0x15255, 0x1646B     # Yaesu's: the header (+13 the other receiver), the call signs (+60), which receiver has the first: 1 MAIN, 0 SUB
BASE = 0xFFF91000          # blank flash, in the 32 KB block where SQ9PD V5's code ends (0xFFF90FE5)
VALUE = 0x4AA2             # a byte of the settings MAIN saves that nothing names; factory value 0 = C4FM ONLY
RAM = 0x85FFE0             # in our 256 bytes: passes since the last write (4), what was written (2). Noise at power-up only means "write now or soon"
STEP, DUE, ASKED, RX = 6, 7, 8, 10   # in RAM: which register is next, an answer is due (bytes), its number (2), whose panel (0 MAIN, 1 SUB)
NOW = 0x85FF40             # the six registers as last read, 12 bytes, and the panel's eleven after them
PUB = NOW + 0x28           # the panel's part that goes out, 11 bytes (the four between are copied and mean nothing)
FOCUS = 0x1B15F + 1 + 0x21 # the last state frame sent, data 0x21: bit 7 = SUB has the focus
SENT = 0x1B15F + 1 + 0x96  # the same frame, data 0x96: the panel's part that went last
REPORT = (0x0D51, 0x0D52, 0x0D53, 0x1D51, 0x1D52, 0x1D53)      # what is heard, the called id's low and high half, for both receivers
PROBE = (0x0D51, 0x0D52, 0x0D53, 0x0D54, 0x0D55, 0x0010)       # --probe, a test build: one receiver, level and counts (glue.c, DV_PROBE), MAIN's mute
# asking goes by the pass count: every 8th pass, about 50 times a second; every 4th from a call's first report to its panel's first part (steps 3-10);
# every 2nd pass, about 140 a second, the line allowing, while a panel is out and its last part has gone. A part waits until the one before it has gone
GUARD, PAGE, COUNT = 0xFFF93500, 0x5060, 5201 + 10878     # blank flash behind PATHS; FUNC's page and cursor, PMG's count (make_main_custom.py, make_main_pmg.py)
TEXTS = 0xFFF91330         # the item's names, behind the link fix (make_main_link.py)
AGAIN = 4096               # passes between repeats
DSP_LOOP, DSP_WRITE = 0xFFEBAB67, 0xFFEBFDAF
BUSY, SYNCED = 0x14D75, 0x3C7DA     # bytes: write sent, read sent, at +10 reset due; 1 = Yaesu's registers are all out
REGVAL = 0x3D570           # register number, value for DSP_WRITE
REG, MARK = 0x0D50, 0xD500
LOOP_CALL, ITEM_CALL = 0xFFEA12BB, 0xFFF8A03E      # the main loop's call of DSP_LOOP; SQ9PD's call that registers its third SCOPE item
NAMES = ('C4FM ONLY', 'AUTO', 'DMR', 'NXDN 4800', 'NXDN 9600', 'P25')
le = lambda v, n=4: v.to_bytes(n, 'little').hex()

prog = [
    ('SEND:', b''), call(DSP_LOOP),
    # an answer due? Once Yaesu's loop has it, its number and value stand in REGVAL, unless the loop went on to a register of its own: ask again then
    b('fbe2' + le(RAM)), b('59e1%02x' % DUE), b('6101'), ('beq', 'idle'),
    b('fbf2' + le(BUSY)), b('59f101'), b('6101'), ('bne', 'done'),
    b('f9e4%02x00' % DUE),
    b('fbf2' + le(REGVAL)), b('5cf2'), b('5de1%02x' % (ASKED // 2)), b('4721'), ('bne', 'idle'),          # r2 = its number: ours?
    b('5df301'), b('59e1%02x' % STEP), b('fb42' + le(NOW)), b('4b14'), b('4b14'), b('d343'),            # its value to its place
    ('sub', 'NEXT'), b('c7e1%02x' % STEP), ('bra', 'idle'),
    ('done:', b''), b('02'),
    ('idle:', b''),
    b('fbe2' + le(BUSY)), b('58ef'), b('610f'), ('bne.w', 'out'), b('59ef01'), b('610f'), ('bne.w', 'out'), b('59ef0a'), b('610f'), ('bne.w', 'out'),
    b('fbe2' + le(SYNCED)), b('58ee'), b('611e'), ('bne.w', 'out'),
    b('fbe2' + le(VALUE)), b('58e2'), b('61%x2' % (len(NAMES) - 1)), ('bgtu', 'bad'), b('6102'), ('beq', 'ok'),     # anything else = C4FM ONLY
    b('6112'), ('bne', 'hand'), b('6652'), ('bra', 'ok'), ('hand:', b''), b('6012'), ('bra', 'ok'),       # AUTO is the DSP's 5, the others 1-4
    ('bad:', b''), b('6602'), ('ok:', b''), b('7322' + le(MARK, 3)),
    b('7ea2'), call(LVDSP), b('7eb2'), b('5712'),                                    # bits 6 and 7: LEVEL (make_main_boxes.py), as the modes allow it
    b('fbe2' + le(RAM)), b('ecef'), b('621f'), b('e3ef'),            # one more pass
    b('5de302'), b('4723'), ('bne.w', 'go'), b('760f' + le(AGAIN, 2)), ('bc', 'go'),       # changed, or time to repeat (unsigned >=)
    b('fb52' + le(PUB)), b('5855'), b('fd74c580'), ('beq', 'slow'),                  # a panel is out and its last part has gone: every 2nd pass; the pass
    b('fb42' + le(SENT)), b('4445'), ('bne', 'slow'),                                # between leaves Yaesu the line, as after an answer that never comes. A part
    b('fd74cf01'), ('bne', 'out'), ('bra', 'ask'), ('slow:', b''),                    # not yet gone (out1 waits for it; none goes on the PMG page): as before
    b('fd74cf03'), ('bne', 'out'), b('fd74cf04'), ('beq', 'ask'), b('59e1%02x' % STEP), b('6031'), b('6181'), ('bnc', 'ask'),      # tst #3, #4
    ('out:', b''), b('02'),
    ('ask:', b''), b('59e1%02x' % STEP), b('fb42' + le(NOW)), b('4b14'), b('4b14'), b('5c43'),           # r3 = what we have: it stays if no answer comes
    b('fb42'), ('abs', 'WHICH'), b('4b14'), b('4b14'), b('5c42'),
    b('6161'), ('bnc', 'six'), b('59e2%02x' % RX), b('6cc2'), b('4b12'), b('7222500d'), ('six:', b''),        # the panel's: 0x0D50 + step, or 0x1D50
    b('d7e2%02x' % (ASKED // 2)), b('f9e4%02x01' % DUE),
    b('fbf2' + le(REGVAL)), b('d3f2'), b('d7f301'), b('754172'), jump(DSP_WRITE),
    ('go:', b''), b('f8e600'), b('d7e202'),
    b('fbe2' + le(REGVAL)), b('f8e9' + le(REG, 2)), b('d7e201'), b('754177'), jump(DSP_WRITE),

    ('NEXT:', b''),
    *([] if '--probe' in sys.argv else [                                             # a receiver that hears nothing: its ids are passed over
    b('6101'), ('beq', 'code'), b('6131'), ('bne', 'add'), ('code:', b''), b('ef12'), b('6812'), ('sub', 'HEARS'), ('bne', 'does'), b('6605'), b('6224'), b('e345'), ('bra', 'pass'), ('does:', b''), b('68d5'),      # nothing: PATH's letters must not pass for the next call's id
     b('6155'), ('bne', 'add'), ('pass:', b''), b('6221'), ('add:', b'')]),     # nor has Fusion (5) any
    b('6211'), b('6161'), ('bne', 'half'),                                           # r1 = the next one; the six are in:
    *([] if '--probe' in sys.argv else [
    b('fb52' + le(FOCUS)), b('5852'), b('6872'), ('sub', 'HEARS'), ('bne', 'whose'), b('fd74d201'), ('sub', 'HEARS'), ('bne', 'whose')]),
    b('fb42' + le(PUB)), b('f84400'), ('bra.w', 'first'),                              # nothing heard: no panel, and from the start
    ('whose:', b''), b('c7e2%02x' % RX), ('bra.w', 'step'),
    ('half:', b''), b('6171'), ('bne', 'some'), b('6103'), ('beq.w', 'first'), ('some:', b''),                  # no distance yet: from the start, the panel waits
    b('fb42' + le(PUB)), b('59e2%02x' % RX), b('6c12'), b('fb52' + le(NOW + 14)),             # r5 = the first half's columns
    b('61b1'), ('beq', 'out1'), b('755111'), ('beq', 'who'), b('61f1'), ('bne', 'step'), b('6212'), b('6285'), ('bra', 'out1'),   # 15: the second half, 8 bytes on
    ('who:', b''), b('6242'), b('715510'),                                           # 17: the caller, 16 bytes on
    ('out1:', b''), b('fbf2' + le(SENT)), b('5843'), b('fd74c380'), ('beq', 'pub'), b('44f3'), ('beq', 'pub'),   # the last part not sent yet:
    b('6011'), ('bra', 'step'),                                                      # this one waits, its last register read again
    ('pub:', b''), b('753280'), b('c342'), b('fb32' + le(NOW + 12)), b('5833'), b('c74301'),
    b('fb32' + le(NOW + 13)), b('5833'), b('c74302'),
    b('6234'), b('ec53'), b('e343'), b('ed5301'), b('e74301'), call(PATHS),
    b('755111'), ('beq', 'first'), b('61f1'), ('bne', 'step'),                       # the caller's id was the last; in Fusion there is none, the columns were
    b('59e2%02x' % RX), ('sub', 'HEARS'), b('68d5'), b('6155'), ('bne', 'step'), ('first:', b''), b('6601'),
    ('step:', b''), b('02'),
    ('HEARS:', b''), b('fb42' + le(NOW)), b('ef25'), b('6c25'), b('4b54'), b('4b24'), b('4b24'), b('5c45'), b('6105'), b('02'),       # r2 = receiver: Z when it hears nothing

    ('MENU:', b''), call(mb.REGISTER), b('fbe2' + le(mb.RAM)), b('754f40'), b('6601'), ('wipe:', b''), b('fd22e1'), b('601f'), ('bne', 'wipe'),   # power-up, before the first screen: all 256 bytes of ours, noise until now
    b('710104'), b('fb22'), ('abs', 'REC'), b('fb363c'), b('7f8f'), b('710104'), call(mb.REGISTER), jump(GUARD),
    ('KNOB:', b''), b('fb32' + le(VALUE)), b('66%x2' % (len(NAMES) - 1)), b('6601'), jump(mb.KNOB_STEP),
    ('TEXT:', b''), b('6080'), b('a009'), b('3d0100'), b('fbe2' + le(VALUE)), b('c6e0000001'),
    b('6e45'), b('6603'), b('6692'), b('66%x4' % len(NAMES)), b('fb52' + le(TEXTS)), jump(mb.TEXT_FIELD),
    ('WHICH:', b''), b(''.join(le(x, 2) for x in (PROBE if '--probe' in sys.argv else REPORT))),
    ('REC:', b''), b('00' * 60),
]
# power-up: three saved bytes that would hurt if damaged.  FUNC's page is an index into a table of routines (above 3, MAIN jumped into nowhere),
# its cursor goes with it, and PMG's count says how many records move when one is added (above 5, over the settings behind them)
guard = [
    ('GUARD:', b''), b('fbe2' + le(PAGE)), b('58e1'), b('6131'), ('bleu', 'g1'), b('f8e400'), b('f9e40101'),
    ('g1:', b''), b('59e101'), b('6011'), b('75511b'), ('bleu', 'g2'), b('f9e40101'),        # the cursor, 1-28
    ('g2:', b''), b('fbe2' + le(COUNT)), b('58e1'), b('6151'), ('bleu', 'g3'), b('f8e400'), ('g3:', b''), jump(LINKCHECK),
]
# after a half of the columns went out: r1 = its last step (11, 15; 17 is the caller), r14 = RAM; both stay
path = [
    ('PATH:', b''), b('7ea2'), b('7eae'), b('59e2%02x' % RX), b('fb42' + le(NOW)), b('ef25'), b('6c25'), b('4b54'), b('4b24'), b('4b24'), b('5c45'), b('68d5'), b('6155'), ('bne.w', 'ret'),      # r4 = that receiver's words: Fusion?
    b('fbe2' + le(SIGNS)), b('fbf2' + le(FICH)), b('fb32' + le(FIRST)), b('5833'), b('4723'), ('bne', 'mine'), b('62df'), b('71ee3c'), ('mine:', b''),     # MAIN is 0 here, 1 there
    b('6602'), b('59f509'), b('6105'), ('beq', 'near'), b('fbe2'), ('abs', 'NET'), ('bra', 'text'),                   # over the internet
    ('near:', b''), b('59f508'), b('6105'), ('bne', 'rpt'), b('59f506'), b('6105'), ('beq', 'none'), b('fbe2'), ('abs', 'DIRECT'), ('bra', 'text'),
    ('none:', b''), b('fbe2'), ('abs', 'BLANK'), ('bra', 'text'),                                                      # no header yet: nothing said
    ('rpt:', b''), b('71ee14'), b('6622'),                                                                             # the downlink's call
    ('text:', b''), b('61f1'), ('bne', 'half0'), b('6212'), b('625e'), ('half0:', b''), b('6603'), b('6655'),
    ('loop:', b''), b('6c63'), b('58ef'), b('71ffe0'), b('752f3f'), b('57f3'), b('621e'), b('6015'), ('bne', 'loop'),
    b('6c23'), b('5723'), b('6224'), b('e343'), ('ret:', b''), b('7ebe'), b('7eb2'), b('02'),
    ('DIRECT:', b''), b(b'DIRECT    '.hex()), ('NET:', b''), b(b'NET'.hex()), ('BLANK:', b''), b(b' '.hex() * 10),
]


def main(show=False):
    mb.prog, mb.BASE = path, PATHS; extra, _ = mb.assemble(); assert len(extra) <= 0x100
    mb.prog, mb.BASE = guard, GUARD; safe, _ = mb.assemble(); assert len(safe) <= 0x100
    mb.prog, mb.BASE = prog, BASE; code, at = mb.assemble()
    rec = bytearray(bytes([1, 0, 0, 0, 5, 5]) + menu_name('DV DECODER').encode().ljust(21) + bytes(33))         # RADIO SETTING, DIGITAL, after RADIO ID
    for o, v in ((28, at['TEXT']), (32, at['KNOB']), (36, mb.ITEM_F3), (48, VALUE)): rec[o:o + 4] = v.to_bytes(4, 'little')
    rec[42] = len(NAMES) - 1; rec[55] = 1
    k = at['REC'] - BASE; code = code[:k] + bytes(rec) + code[k + 60:]
    if show:
        import ctypes as C
        cpu = mb.RXCPU(); buf = cpu.map(BASE, 0x1000); C.memmove(C.addressof(buf), code, len(code)); print(cpu.dis(BASE, 190)); buf = cpu.map(PATHS & ~0xFFF, 0x1000); C.memmove(C.addressof(buf) + (PATHS & 0xFFF), extra, len(extra)); print(cpu.dis(PATHS, 70)); print({k: hex(v) for k, v in at.items()})
    assert BASE + len(code) <= 0xFFF91300                # the link fix (make_main_link.py)
    to = lambda site, v: (b'\x05' + (v - site & 0xFFFFFF).to_bytes(3, 'little')).hex()
    runs = [['0x%08X' % LOOP_CALL, to(LOOP_CALL, DSP_LOOP), to(LOOP_CALL, at['SEND'])],
            ['0x%08X' % ITEM_CALL, to(ITEM_CALL, mb.REGISTER), to(ITEM_CALL, at['MENU'])],
            ['0x%08X' % BASE, 'ff' * len(code), code.hex()],
            ['0x%08X' % PATHS, 'ff' * len(extra), extra.hex()],
            ['0x%08X' % GUARD, 'ff' * len(safe), safe.hex()],
            ['0x%08X' % TEXTS, 'ff' * 21 * len(NAMES), ''.join(n.ljust(21).encode().hex() for n in NAMES)]]
    OUT.write_text(json.dumps({'name': 'DV DECODER: the DMR / NXDN / P25 choice in SETUP (MAIN)',
        'description': 'SETUP > RADIO SETTING > DIGITAL > DV DECODER, sent to DSP register 0x0D50 (patches/kn0me/dv). Built by tools/dev/make_main_dv.py.', 'runs': runs}, indent=1) + '\n')
    print(len(code), 'bytes ->', OUT.relative_to(ROOT))


if __name__ == '__main__': main('-v' in sys.argv)
