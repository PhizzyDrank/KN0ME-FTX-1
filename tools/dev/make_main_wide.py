"""MAIN tunes 174 to 400 and 470 to 1392 MHz too, receive only, without the cellular bands (824-849, 869-894).  Writes patches/kn0me/main/140_wide_rx.json.
Transmit limits (0xFFE967AC) are not touched.  Six of its bytes lie on 040's and 110's: it is built on the image with every other MAIN patch in it, so run it
after any other make_main_*.py (the build stops if that was forgotten).

    .venv/bin/python -P tools/dev/make_main_wide.py
Accept limits, band number (gap: VHF's below SPLIT, UHF's above), the converter's oscillator (a row per 2 MHz, 4 above 470, LMX2571 registers), the front end's tuning voltage on Yaesu's line past its last point."""
import json, pathlib, struct
ROOT = pathlib.Path(__file__).resolve().parents[2]; OUT = ROOT / 'patches/kn0me/main/140_wide_rx.json'
B, SPLIT, TOP, HOME = 0xFFE80000, 290_000_000, 1_392_000_000, 0xFFF99000      # TOP: the LMX2571's 1344 MHz (its VCO at 5376) and the 48 MHz the FPGA takes above it
DEN, FP = 0xA8C000, 221_184_000                                           # denominator; twice the 110.592 MHz the phase detector runs at
DIV = {}
for c2 in range(4):
    for c1 in range(4): DIV.setdefault((c1 + 4) << c2, c2 << 2 | c1)
OLD = [(0xFFE987F4, 0xFFE9514C, 65, 'v'), (0xFFE98B00, 0xFFE9555C, 40, 'u'), (0xFFE98CE0, 0xFFE957DC, 34, 'v'), (0xFFE98E78, 0xFFE959FC, 36, 'u')]
def regs(lo, D):
    v = lo * D; n, x = divmod(v, FP); num = x * DEN // FP | 1; hi = 3 if v >= 4_850_000_000 else 2; g = 8 if hi == 3 else 6
    return (0xA800 | num >> 16, num & 0xFFFF, DEN & 0xFFFF, hi << 12 | n, 0x300, g << 8, g, DIV[D] << 8)
def pick(top, wide=2_000_000):                                                            # a row's oscillator: 48 MHz below its top, or a little more where no divider reaches it
    for lo in (top - 48_000_000 + d * 1_000_000 for d in (0, 1, 2, 3, 4, 5, 6)):
        c = [(abs(lo * D - 4_850_000_000), D) for D in DIV if (4_352_000_000 if top <= 1_000_000_000 else 4_300_000_000) <= lo * D <= (5_360_000_000 if top <= 1_000_000_000 else 5_376_000_000)]
        if c and top - wide - lo >= 40_000_000: return lo, min(c)[1]
    raise SystemExit(f'no divider for {top}')
def far(at):
    """Tops above 1 GHz: rows as wide as the 40-48 MHz the FPGA takes allow, the table holds 254."""
    out = [at]
    while at < TOP:
        for p in (8, 7, 6, 5, 4, 3, 2):
            t = min(at + p * 1_000_000, TOP)
            try: pick(t, t - at); break
            except SystemExit: pass
        at = t; out.append(at)
    return out
def check(b):
    """The formula against Yaesu's own rows with round frequencies."""
    inv = {v: k for k, v in DIV.items()}; ok = bad = 0
    for lt, rt, k, _ in OLD:
        for i in range(k):
            lo = struct.unpack_from('<3I', b, lt - B + 12 * i)[2]; r = struct.unpack_from('<8H', b, rt - B + 16 * i)
            if not r[1] & 1: continue
            if regs(lo, inv[r[7] >> 8 & 15]) == r: ok += 1
            else: bad += 1; print('differs', lo, [hex(x) for x in regs(lo, inv[r[7] >> 8 & 15])], [hex(x) for x in r])
    return ok, bad
def make(b):
    b = bytearray(b); rd = lambda a: struct.unpack_from('<I', b, a - B)[0]
    def put(a, new, old=None):
        if old is not None: assert b[a - B:a - B + len(new)] == old, (hex(a), b[a - B:a - B + len(new)].hex())
        b[a - B:a - B + len(new)] = new
    ok, bad = check(b); print(f"Yaesu's own rows: {ok} the same, {bad} not"); assert ok == 108 and bad == 1      # the one: 98-99 MHz, Yaesu's N is 21 where 143.5 MHz takes 20 (not checked on the radio)
    at = HOME; assert set(b[HOME - B:HOME - B + 0x8000]) == {0xFF}
    def place(d):
        nonlocal at
        a = at; put(a, d); at += len(d) + 3 & ~3; return a
    w = lambda v: struct.pack('<I', v); report = []
    for lt, rt, k, kind in OLD:
        L = [struct.unpack_from('<3I', b, lt - B + 12 * i) for i in range(k)]; R = [struct.unpack_from('<8H', b, rt - B + 16 * i) for i in range(k)]
        rows = lambda tops: [(t, *pick(t, t - p)) for p, t in zip(tops, tops[1:])]
        if kind == 'v': new = rows(list(range(174_000_000, SPLIT + 1, 2_000_000))); L += [(t, 0, lo) for t, lo, _ in new]; R += [regs(lo, D) for _, lo, D in new]; report = new + report
        else:
            gap = rows([*range(SPLIT, 398_000_001, 4_000_000), 400_000_000]); up = rows(sorted([470_000_000, *range(474_000_000, 822_000_001, 4_000_000), 584_000_000, 824_000_000]))
            up += [(849_000_001, *up[0][1:])] + rows([849_000_000, *range(853_000_000, 869_000_001, 4_000_000)])       # cellular rows: the oscillator stays down at 470 MHz's, nothing to hear
            up += [(894_000_001, *up[0][1:])] + rows([894_000_000, *range(898_000_000, 998_000_001, 4_000_000), *far(1_000_000_000)])
            f = lambda n: ([(t, 0, lo) for t, lo, _ in n], [regs(lo, D) for _, lo, D in n]); (gl, gr), (ul, ur) = f(gap), f(up)
            L = [(SPLIT, 0, 0)] + gl + L[1:] + ul; R = R[:1] + gr + R[1:] + ur; report += gap + up
        assert len(L) <= 254 and [x[0] for x in L] == sorted(x[0] for x in L)                                     # the search counts unsigned bytes, 255 is "none"
        nl, nr = place(b''.join(struct.pack('<3I', *x) for x in L)), place(b''.join(struct.pack('<8H', *x) for x in R))
        for old, new_a, lo, hi in ((lt, nl, 0xFFF31700, 0xFFF32F60), (rt, nr, 0xFFF32F20, 0xFFF32F60)):       # the code's pointers to it
            n = 0; i = lo - B
            while (i := b.find(w(old), i, hi - B)) >= 0: put(B + i, w(new_a)); n += 1
            assert n == (2 if old == lt else 1), (hex(old), n)
        for a in {65: (0xFFF317F1, 0xFFF32CD2), 40: (0xFFF317F4, 0xFFF32CD5), 34: (0xFFF31809, 0xFFF32D7C), 36: (0xFFF3180C, 0xFFF32D7F)}[k]:
            assert b[a - B] == 0x3C and b[a - B + 2] == k, hex(a); b[a - B + 2] = len(L)
    # what is taken, and the seven tables that turn a frequency into a number: the gap goes to its neighbours, the top moves up
    put(0xFFE96830, w(SPLIT), w(174_000_001)); put(0xFFE96834, w(SPLIT), w(400_000_000)); put(0xFFE96838, w(TOP), w(470_000_001))
    for a in (0xFFE96130, 0xFFE96190, 0xFFE961D0, 0xFFE96248, 0xFFE962D8): put(a, w(SPLIT) * 2 + w(TOP), w(174_000_001) + w(400_000_000) + w(470_000_001))
    put(0xFFE9615C, w(SPLIT) + w(TOP), w(400_000_000) + w(470_000_001)); put(0xFFE9628C, w(SPLIT) * 2 + w(TOP), w(174_000_000) + w(400_000_000) + w(470_000_001))
    def code(site, n, *src):                                                  # tiny assembler: hex, (cmp, reg, value), (branch, label), 'label:'; far branches go to addresses
        nonlocal at
        op = {'ge': 0x22, 'lt': 0x23, 'ne': 0x21, 'eq': 0x20, 'bra': 0x2E}; size = lambda x: 0 if x[-1:] == ':' else len(x) // 2 if isinstance(x, str) else {'cmp': 6, 'mov': 6, 'far': 4, 'call': 4}.get(x[0], 2)
        pos, a = {}, at
        for x in src:
            if x[-1:] == ':': pos[x[:-1]] = a
            a += size(x)
        a = at; out = b''
        for x in src:
            if x[-1:] == ':': continue
            if isinstance(x, str): d = bytes.fromhex(x)
            elif x[0] == 'cmp': d = bytes([0x74, x[1]]) + w(x[2])
            elif x[0] == 'mov': d = bytes([0xFB, x[1] << 4 | 2]) + w(x[2])
            elif x[0] in ('far', 'call'): d = bytes([4 if x[0] == 'far' else 5]) + (x[1] - a & 0xFFFFFF).to_bytes(3, 'little')
            else: assert 3 <= pos[x[1]] - a <= 127; d = bytes([op[x[0]], pos[x[1]] - a])
            out += d; a += size(x)
        if site: put(site, b'\x04' + (at - site & 0xFFFFFF).to_bytes(3, 'little') + b'\x03' * (n - 4))
        return place(out)
    lookup, tree = 0xFFEC7A59, 0xFFF93100; assert b[lookup - B] == 4
    # the band's number (main/110's code stays the first step): 18 VHF below SPLIT, 20 UHF from there on
    code(lookup, 4, ('cmp', 1, 174_000_001), ('lt', 'old'), ('cmp', 1, SPLIT), ('lt', 'vhf'), ('cmp', 1, 400_000_000), ('lt', 'uhf'), ('cmp', 1, 470_000_001), ('lt', 'old'), ('cmp', 1, TOP), ('lt', 'uhf'),
         'old:', ('far', tree), 'vhf:', '754112', '02', 'uhf:', '754114', '02')
    # the front end's tunable filter (receiver's, and the transmitter's while keyed): Yaesu's straight line through his last two calibration points runs on
    # past them.  Yaesu has no top: 256 would go out as 0.  255 is the most a calibration byte
    # can ask for; below zero he sends 0 himself
    for site in (0xFFF325A1, 0xFFF3271E):
        assert b[site - B:site - B + 6].hex() == 'fca501069509'
        code(site, 6, 'fca50106', ('cmp', 1, 256), ('lt', 'ok'), ('mov', 1, 255), 'ok:', '9509', ('far', site + 6))
    # the cellular bands are never taken (47 CFR 15.121): both "is it taken?" routines, and the dial steps over them
    hole = lambda r: [('cmp', r, 824_000_000), ('lt', 'ok'), ('cmp', r, 849_000_001), ('lt', 'no'), ('cmp', r, 869_000_000), ('lt', 'ok'), ('cmp', r, 894_000_001), ('lt', 'no'), 'ok:']
    assert b[0xFFEC826D - B:0xFFEC8272 - B].hex() == '7100e08789' and b[0xFFEC82E2 - B:0xFFEC82E7 - B].hex() == '7100e8a109' and b[0xFFEC83D4 - B:0xFFEC83DA - B].hex() == '3b83003c0700'
    code(0xFFEC826D, 5, *hole(2), '7100e08789', ('far', 0xFFEC8272), 'no:', '6601', '02')
    code(0xFFEC82E2, 5, *hole(1), '7100e8a109', ('far', 0xFFEC82E7), 'no:', '7541ff', '02')
    code(0xFFEC83D4, 6, ('eq', 'look'), ('far', 0xFFEC8457), 'look:', 'a909', ('cmp', 1, 824_000_000), ('lt', 'ok'), ('cmp', 1, 849_000_001), ('lt', 'a'), ('cmp', 1, 869_000_000), ('lt', 'ok'), ('cmp', 1, 894_000_001), ('lt', 'b'),
         'ok:', '3c0700', ('far', 0xFFEC83DA), 'a:', 'a981', ('cmp', 1, 824_000_000), ('mov', 1, 849_010_000), ('lt', 'st'), ('mov', 1, 823_990_000), ('bra', 'st'),
         'b:', 'a981', ('cmp', 1, 869_000_000), ('mov', 1, 894_010_000), ('lt', 'st'), ('mov', 1, 868_990_000), 'st:', 'a109', ('far', 0xFFEC8457))
    # keying: "may I transmit?" is asked with a stored frequency; in split that can be another one than the transmitter's (SQ9PD V5 too).  Both must be allowed.
    may = 0xFFEC7EDC; call = lambda a, to: b'\x05' + (to - a & 0xFFFFFF).to_bytes(3, 'little')
    v = code(None, 0, ('call', may), '6101', ('eq', 'ret'), ('mov', 14, 5201), '5aeea03c', '615e', '6651', ('eq', 'go'), '6661', 'go:', ('call', 0xFFEC6639), '5b11', ('call', 0xFFEC67C3), ('call', 0xFFECA30A), ('far', may), 'ret:', '02')
    for site in (0xFFF8C896, 0xFFED1BB1): put(site, call(site, v), call(site, may))
    # PMG's big number: its routine writes the hundreds of MHz as they are, 12 as 0x0C; two digits from ten on
    assert b[0xFFEE5902 - B:0xFFEE5908 - B].hex() == 'a881a88ac321'
    code(0xFFEE5902, 6, 'a881', 'a88a', '61a1', ('lt', 'one'), '6261', 'one:', 'c321', ('far', 0xFFEE5908))
    # the SPA-1 is told the frequency in nine digits (EXT3FA...;): 1008 MHz reached it as 8 MHz, and scrubbing up from 1 GHz walked its relays through HF
    #.  From 1 GHz on it hears 999.990 MHz
    assert b[0xFFF34168 - B:0xFFF3416D - B].hex() == 'a999710207'
    code(0xFFF34168, 5, 'a999', ('cmp', 1, 1_000_000_000), ('lt', 'ok'), ('mov', 1, 999_990_000), 'ok:', '710207', ('far', 0xFFF3416D))
    # above 1 GHz is for curiosity and leaves nothing behind: a band key pressed up there does not keep the place, so the 430 key goes
    # to 70 cm.  From 470 MHz on: the knob gets up there only through what lies between, and the last of that would be kept.  V/M does keep it, to come
    # back to; so a 430 memory that is up there anyway (from that, or from 26e) goes to 430.000 at the next band key.  0xFFEEF020 is the band keys' own
    # routine.  Band record: 5201 + 1574 + 1335 (3 receiver + its place in the stack) + 55, big end first; band 14 is 430
    assert b[0xFFEEF082 - B:0xFFEEF087 - B].hex() == 'b081393a00'
    keep = 0xFFEEF0BE                                                          # r1 = receiver: its place goes into the band's record
    not_up = code(None, 0, '7ea1', ('call', 0xFFEC67C3), '7eb2', ('cmp', 1, 470_000_001), ('lt', 'keep'),
         ('mov', 14, 8630736), 'ecee', '73eef61f02', '4b2e', '4b2e', 'f8e500', '02', 'keep:', 'ef21', ('far', keep))      # the zero: what his routine clears on its way
    for site in (0xFFEB0545, 0xFFEB05B3, 0xFFF3F4CF): put(site, call(site, not_up), call(site, keep))                    # a frequency set by CAT (two) or the keypad is kept at once
    code(0xFFEEF082, 5, 'b081', ('mov', 15, 5201), 'ef12', '75120f', '4bf2', '5a226920', 'ef13', '751303', '4b32', '76123705', '4bf2', '72222606', 'ec23', 'fd6733',
         ('cmp', 3, 470_000_001), ('lt', 'whole'), ('cmp', 3, 1_400_000_000), ('ge', 'whole'), ('mov', 3, int.from_bytes((430_000_000).to_bytes(4, 'big'), 'little')), 'e323',
         'whole:', 'b081', ('call', not_up), ('far', 0xFFEEF087))
    # no transmit up here, 222-225 MHz neither (26f and 26g had it): Yaesu's supplement shows a fixed 140-150 MHz filter in the 2 m transmit path, about 84 dB down at 223,
    # while the mixer's own products near 126 (aircraft) and 174 MHz pass far better.  Yaesu's limits stand as they are at 0xFFEC80D7.
    assert b[0xFFEC80D7 - B:0xFFEC80DC - B].hex() == 'b1897551ff'
    put(0xFFEEE881, w(TOP - 10), w(999_999_990))                             # the dial on a memory channel: no step up from here
    assert at <= 0xFFFA0000; print(f'{at - HOME} bytes at {HOME:#x}'); return bytes(b), report
def others():
    """SQ9PD's MAIN with every MAIN patch but this one."""
    b = bytearray((ROOT / 'firmware/decoded/main_sq9pd_v5.bin').read_bytes())
    for f in sorted(OUT.parent.glob('*.json')):
        if f == OUT: continue
        for a, old, new in json.loads(f.read_text())['runs']:
            i = int(a, 16) - B; o, n = bytes.fromhex(old), bytes.fromhex(new); assert b[i:i + len(o)] == o, (f.name, a); b[i:i + len(n)] = n
    return bytes(b)
if __name__ == '__main__':
    base = others(); new, rep = make(base); runs = []
    for i in range(len(new)):
        if new[i] != base[i]:
            if runs and i - runs[-1][1] < 8: runs[-1][1] = i + 1
            else: runs.append([i, i + 1])
    OUT.write_text(json.dumps({'name': 'Receive 174-400 and 470-1392 MHz (MAIN)', 'description': 'Receive only, without the cellular bands; the tunable receive filters follow past Yaesu\'s end points. Lies on top of 040 and 110. Built by tools/dev/make_main_wide.py.',
        'runs': [['0x%X' % (B + s), base[s:e].hex(), new[s:e].hex()] for s, e in runs]}, indent=1) + '\n')
    print('VCO', min(lo * D for _, lo, D in rep) / 1e6, 'to', max(lo * D for _, lo, D in rep) / 1e6, 'MHz, oscillator up to', max(lo for _, lo, _ in rep) / 1e6); print(len(runs), 'runs ->', OUT.relative_to(ROOT))
