"""The glyph in a C4FM call, MAIN's half.  Writes patches/kn0me/main/120_c4fm_glyph.json.

A Fusion frame carries 60 characters: called 10, caller 10, downlink 10, uplink 10, four spare fields of 5.  Yaesu fills the first two, spaces after
them and the radio's id in the last (0xFFF5A2DD).  With GLYPH chosen (0x4E9F, make_main_line.py) the first spare field, characters 40-44, says

  G L, 'A' + (glyph >> 3), 'A' + (glyph & 7), 'A' + (glyph * 7 + 3 & 15)

else Yaesu's five spaces.  WIRES-X builds its own (0xFFF5A378): not touched.  On receive, after every such header (0xFFEC2E8C): the call the display
shows in the frequency's place is thirteen characters per receiver, '>', ten letters, two spaces (0xFFEC39F5); the last becomes 0x80 | glyph while the
field is right in all five characters, a space again when it is not.  The display's half: freq/tag.c, chaotic_tag_glyph (src/scope_line.inc).

    .venv/bin/python tools/dev/make_main_c4fm_glyph.py [-v]"""
import ctypes as C, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'emulator/rxmain'), str(ROOT / 'tools/dev')]
from make_main_line import GLYPH_AT, H                           # noqa: E402
li = lambda r, v: H('fb%x2' % r) + v.to_bytes(4, 'little')      # always the long form: the bytes that were tested
AT, END, FLASH = 0xFFF93300, 0xFFF93400, 0xFFE80000              # after the scope line's
SEND, HEARD = 0xFFF5A339, 0xFFEC2E8C                             # what is replaced: two stores of spaces ; movu.b 19[r0], r1 and bsr.w 0xFFEC43EC
PATH, RX60, TAG = 91243, (86613, 86673), (8393484 + 139337, 8393484 + 139350)      # which receiver comes first ; the 60 characters: that one's, the other's ; the call shown: SUB, MAIN


def field(g): return bytes([71, 76, 65 + (g >> 3), 65 + (g & 7), 65 + (g * 7 + 3 & 15)]) if g else b' ' * 5


def build():
    out, lab, fix = bytearray(), {}, []
    def b(*h): out.extend(H(''.join(h)))
    def to(op, name): fix.append((len(out), op, name)); out.extend(bytes(3 if op == 0x39 else 2))
    def L(n): lab[n] = len(out)
    # r14 = glyph -> r5 = the field's first four characters, r15 = its last
    L('code'); b('efe5', '6835', '6d05', 'efef', '647f', '6d8f', '57f5', '7055474c4141', 'efef', '637f', '623f', '64ff', '71ff41', '02')
    L('send'); out.extend(li(14, GLYPH_AT)); b('58ee', '752e3f', '610e'); to(0x20, 'none')
    to(0x39, 'code'); to(0x2E, 'put')
    L('none'); b('fb5220202020', '754f20')
    L('put'); b('711128', 'e315', 'c71f04', '02')                                    # add #40, r1 ; mov.l r5, [r1] ; mov.b r15, 4[r1]
    L('heard'); b('590117'); out.extend(li(14, PATH)); b('58ee')                      # the receiver: the caller's 19[r0], under our return address
    out.extend(li(2, RX60[0] + 40)); b('471e'); to(0x20, 'one'); out.extend(li(2, RX60[1] + 40))
    L('one'); out.extend(li(4, TAG[0])); b('6101'); to(0x20, 'two'); out.extend(li(4, TAG[1]))
    L('two'); b('5843', '75533e'); to(0x21, 'end')                                    # no call there: nothing
    b('592e02', '71eebf', '6c3e', '592f03', '71ffbf', '4bfe', '752e3f', '610e'); to(0x20, 'no')
    to(0x39, 'code'); b('ec23', '4753'); to(0x21, 'no'); b('592304', '47f3'); to(0x21, 'no')
    b('753e80'); to(0x2E, 'mark')
    L('no'); b('754e20')
    L('mark'); b('c74e0c')
    L('end'); b('590117'); at = len(out); d = 0xFFEC43EC - (AT + at); b('04' + (d & 0xFFFFFF).to_bytes(3, 'little').hex())      # bra.a: Yaesu's own, back to his caller
    for at, op, n in fix:
        d = lab[n] - at; out[at] = op
        if op == 0x39: out[at + 1:at + 3] = d.to_bytes(2, 'little', signed=True)
        else: assert -128 <= d < 128, n; out[at + 1] = d & 255
    assert AT + len(out) <= END
    return bytes(out), lab


code, lab = build()
if __name__ == '__main__':
    img = (ROOT / 'firmware/decoded/main_sq9pd_v5.bin').read_bytes(); runs = [['0x%08X' % AT, 'ff' * len(code), code.hex()]]
    for at, old, n in ((SEND, 'f9142c20f9120a20202020', 'send'), (HEARD, 'b489395e15', 'heard')):
        assert img[at - FLASH:at - FLASH + len(old) // 2] == H(old)
        d = AT + lab[n] - at; new = b'\x05' + (d & 0xFFFFFF).to_bytes(3, 'little'); runs.append(['0x%08X' % at, old, (new + b'\x03' * (len(old) // 2 - 4)).hex()])
    if '-v' in sys.argv:
        from rxcpu import RXCPU
        cpu = RXCPU(); buf = cpu.map(AT & ~0xFFF, 0x1000); C.memmove(C.addressof(buf) + (AT & 0xFFF), code, len(code)); print(cpu.dis(AT, 75))
    (ROOT / 'patches/kn0me/main/120_c4fm_glyph.json').write_text(json.dumps({'name': 'The glyph in a C4FM call: sent and read (MAIN)',
        'description': 'Built by tools/dev/make_main_c4fm_glyph.py.', 'runs': runs}, indent=1) + '\n')
    print(len(code), 'bytes')
