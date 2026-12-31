"""Check the packaged IFDSP file the way the radio will see it: the DISPLAY's own file check, decoder and updater run on it in Unicorn.

    .venv/bin/python patches/kn0me/dmr/dsp/preflight_dsp.py [--display IMAGE.bin]
Pass --display for each DISPLAY image that may be on the radio (default: stock and the current KN0ME build).
"""
import argparse, pathlib, struct, sys
from unicorn import *; from unicorn.arm_const import *
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); import package as pk
ROOT, OUT, cb = pk.ROOT, pk.OUT, pk.cb; B = 0x60400000; ok = True


def say(good, text):
    global ok; ok &= bool(good); print(('PASS  ' if good else 'FAIL  ') + text)


class Disp:
    """Just enough of the radio to run one DISPLAY routine: file reads come from `raw`."""
    def __init__(s, image, raw):
        s.raw, s.pos, s.sent, s.why = raw, 0, [], ''
        u = s.u = Uc(UC_ARCH_ARM, UC_MODE_ARM); u.mem_map(B, 0x600000); u.mem_write(B, image); u.mem_map(0x20000000, 0x100000); u.mem_map(0xE8000000, 0x100000)
        u.reg_write(UC_ARM_REG_C1_C0_2, 0xF << 20); u.reg_write(UC_ARM_REG_FPEXC, 1 << 30)
        h = {0x6A8F8: s.fread, 0x6A230: s.fgets, 0x6B5F0: s.fseek, 0xFAD4: s.tx, 0xFA3C: s.rx, 0x73CF8: s.size}
        for a in (0x797C8, 0x132A4, 0x132C8, 0x132BC, 0x1C808, 0x1C7E4, 0x1C894, 0x7A0AC): h[a] = lambda: s.ret(0)
        for a, f in h.items(): u.hook_add(UC_HOOK_CODE, lambda uc, ad, n, f: f(), f, B + a, B + a)
    def r(s, i): return s.u.reg_read(UC_ARM_REG_R0 + i)
    def ret(s, v): s.u.reg_write(UC_ARM_REG_R0, v & 0xFFFFFFFF); s.u.reg_write(UC_ARM_REG_PC, s.u.reg_read(UC_ARM_REG_LR))
    def fread(s):
        n = s.r(1) * s.r(2); b = s.raw[s.pos:s.pos + n]; s.pos += len(b); s.u.mem_write(s.r(0), b); s.ret(len(b) // max(s.r(1), 1))
    def fgets(s):
        e = s.raw.find(b'\n', s.pos) + 1; b = s.raw[s.pos:min(e or len(s.raw), s.pos + s.r(1) - 1)]; s.pos += len(b)
        p = s.r(0); s.u.mem_write(p, b + b'\0'); s.ret(p if b else 0)
    def fseek(s): s.pos = s.r(1) + (0, s.pos, len(s.raw))[s.r(2)]; s.ret(0)
    def size(s): s.u.mem_write(s.r(1), struct.pack('<I', len(s.raw))); s.ret(0)
    def tx(s): s.sent.append(bytes(s.u.mem_read(s.r(0), s.r(1)))); s.ret(s.r(1))
    def rx(s):                                          # what a healthy boot ROM / MAIN would answer
        n = s.r(1); b = bytearray(n); b[0] = 6
        if n == 6: b[4] = 0xA1
        if n == 0xE: b[4] = 0xA7
        if n == 0x16: b[9] = 0xA0
        s.u.mem_write(s.r(0), bytes(b)); s.ret(n)
    def run(s, a, *args, stack=()):
        sp = 0x200F0000; s.u.mem_write(sp, b''.join(struct.pack('<I', x) for x in stack) + bytes(16)); s.u.reg_write(UC_ARM_REG_SP, sp)
        for i, v in enumerate(args): s.u.reg_write(UC_ARM_REG_R0 + i, v)
        s.u.reg_write(UC_ARM_REG_LR, 0x20000000); s.u.emu_start(B + a, 0x20000000); return s.r(0)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--display', action='append'); ap.add_argument('--dir', type=pathlib.Path, help='another build folder, as in package.py, or the folder of the file itself'); a = ap.parse_args(); k = cb.key(); OUT = a.dir or OUT
    raw = next(f for f in (OUT / 'FTX-1_IFDSP_V0110.SFL', OUT / 'sfl/FTX-1_IFDSP_V0110.SFL') if f.exists()).read_bytes(); stock = (ROOT / 'firmware/stock/FTX-1_IFDSP_V0110.SFL').read_bytes()
    img, st = pk.decode(raw, k), pk.decode(stock, k); m = pk.split(stock)
    hd = [i for i in range(cb.HDR) if raw[i] != stock[i]]
    say(all(m.start(1) <= i < m.end(2) for i in hd), f'header: only length and CRC differ from stock ({len(hd)} bytes), name and version V01-10 kept')
    want = set(range(0x113C, 0x1148)) | set(range(0x41236, 0x41239)) | set(range(0x45D28, 0x45D2B)) | set(range(0x415D8, 0x415DB)) | set(range(0x44236, 0x44239)) | set(range(0x3D8D1, 0x3D8D4)) | {a - 0x200000 + 0x21E88 + i for a in (0x22DAF9, 0x22DB80, 0x22DBD5, 0x22DC3F) for i in range(3)}; d = {i for i in range(len(st)) if img[i] != st[i]}
    say(d and d <= want, f'{len(d)} bytes of Yaesu\'s program changed, all in the nine calls and the boot table entry')
    src, dst, n = struct.unpack_from('<3I', img, 0x113C)
    say(src == 0x08000000 + len(st) and n == len(img) - len(st) and 0x1A3EA4 <= dst and dst + n <= 0x1B8000, f'boot table: copies {n} bytes from {src:#x} to {dst:#x}, the whole appended block')
    say(img[:0x1000] == st[:0x1000] and img[0x1000:0x1140 - 4] == st[0x1000:0x1140 - 4], 'flash config block, vectors and image header as stock')
    say(len(img) <= 0x160000, f'image ends at {len(img):#x}, inside the {0x160000:#x} bytes the updater erases')
    for p in [pathlib.Path(x) for x in a.display] if a.display else [ROOT / 'firmware/decoded/display.bin', ROOT / 'build/display_kn0me.bin']:
        di = p.read_bytes(); bad = bytearray(raw); bad[300000] ^= 1
        say(Disp(di, raw).run(0x13E34, 0x20080000, 0) == 0, f'{p.name}: the radio\'s file check accepts the file')
        say(Disp(di, stock).run(0x13E34, 0x20080000, 0) == 0, f'{p.name}: it accepts the stock file too')
        say(Disp(di, bytes(bad)).run(0x13E34, 0x20080000, 0) != 0, f'{p.name}: it rejects the file with one bit flipped')
        for name, f, im in (('our', raw, img), ('the stock', stock, st)):
            x = Disp(di, f); x.run(0x13E34, 0x20080000, 0)     # as at 0xCA56C: the check leaves the file just past its header
            x.sent.clear(); res = x.run(0x95EC, 0x20080000, 0, stack=(1, 0, 0)); w = [q for q in x.sent if len(q) > 200]
            say(b''.join(q[9:265] for q in w)[:len(im)] == im, f'{p.name}: its updater decodes and sends {name} image intact ({len(w)} blocks, result {res})')
    print('PREFLIGHT', 'PASS' if ok else 'FAIL'); sys.exit(not ok)
