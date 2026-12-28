"""MAIN: which band is this frequency?  Same answer, a fraction of the work.  Writes patches/kn0me/main/110_band_lookup.json.

Yaesu's 0xFFEC7A59 (r1 = Hz) walks a table of 21 limits (0xFFE960E8) from the bottom, through the stack, and answers with the number of the first
limit above the frequency, or 255.  The main loop asks all the time: 37 % of MAIN's instructions at 1.9 MHz, 62 % at 433 MHz.
Here the same limits as a tree of compares: five at most, no memory, no state.

    .venv/bin/python tools/dev/make_main_band.py"""
import json, pathlib, struct
ROOT = pathlib.Path(__file__).resolve().parents[2]; OUT = ROOT / 'patches/kn0me/main/110_band_lookup.json'
SITE, TABLE, BASE, ROM = 0xFFEC7A59, 0xFFE960E8, 0xFFF93100, 0xFFE80000
def leaf(i): return bytes([0x66, i << 4 | 1, 2]) if i < 16 else bytes([0x75, 0x41, i, 2])             # mov.l #i, r1 ; rts
def cmp(v): return (bytes([0x77, 1]) + v.to_bytes(3, 'little')) if v < 1 << 23 else bytes([0x74, 1]) + v.to_bytes(4, 'little')      # cmp #v, r1
def tree(t, lo, hi):                                     # the answer is one of lo .. hi
    if lo == hi: return leaf(lo if lo < len(t) else 255)
    m = (lo + hi) // 2; a, b = tree(t, lo, m), tree(t, m + 1, hi)                                     # below t[m]: lo .. m
    if len(a) + 2 < 128: return cmp(t[m]) + bytes([0x22, len(a) + 2]) + a + b                         # bc.b: not below
    return cmp(t[m]) + bytes([0x23, 5]) + b'\x38' + (len(a) + 3).to_bytes(2, 'little') + a + b        # bnc.b over ; bra.w
if __name__ == '__main__':
    rom = (ROOT / 'firmware/decoded/main_sq9pd_v5.bin').read_bytes(); t = struct.unpack_from('<21I', rom, TABLE - ROM); assert list(t) == sorted(t)
    code = tree(t, 0, 21); o = SITE - ROM; old = rom[o:o + 5]; assert old.hex() == '7100f0a089', old.hex(); assert rom[BASE - ROM:][:len(code)] == b'\xff' * len(code)
    new = b'\x04' + (BASE - SITE & 0xFFFFFF).to_bytes(3, 'little') + old[4:]                           # bra.a
    OUT.write_text(json.dumps({'name': 'Band lookup without the walk (MAIN)', 'description': 'The number of the band a frequency is in, by a tree of compares in place of a walk through 21 limits. Built by tools/dev/make_main_band.py.',
        'runs': [['0x%08X' % SITE, old.hex(), new.hex()], ['0x%08X' % BASE, 'ff' * len(code), code.hex()]]}, indent=1))
    print(len(code), 'bytes ->', OUT.relative_to(ROOT))
