import sys
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_ARM
img = open(sys.argv[1], 'rb').read()
start = int(sys.argv[2], 16); n = int(sys.argv[3]); mode = sys.argv[4] if len(sys.argv) > 4 else 't'
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB if mode == 't' else CS_MODE_ARM)
off = start
for _ in range(n):
    ins = next(md.disasm(img[off:off+4], off, count=1), None)
    if not ins:
        print(f'{off:08x} ?? {img[off:off+2].hex()}'); off += 2; continue
    extra = ''
    if ins.mnemonic.startswith('ldr') and 'pc' in ins.op_str and '#' in ins.op_str:
        try:
            imm = int(ins.op_str.split('#')[-1].rstrip(']'), 0)
            lit = (off + 8 + imm) if mode != 't' else (((off + 4) & ~3) + imm)
            extra = f'   ; =[{lit:#x}] {int.from_bytes(img[lit:lit+4],"little"):#010x}'
        except Exception: pass
    print(f'{off:08x} {ins.bytes.hex():10s} {ins.mnemonic} {ins.op_str}{extra}')
    off += ins.size
