"""Pre-flight check of build/*.SFL against SQ9PD: headers, CRCs, and every
changed byte range, which must be exactly the ones the patches declare."""
import sys, json, pathlib, hashlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import kn0me_build as cb
k = cb.key()
B, S = ROOT / 'build', ROOT / 'firmware' / 'sq9pd-v5'
ok = True
def ranges(a, b, base=0):
    out, i, n = [], 0, min(len(a), len(b))
    while i < n:
        if a[i] != b[i]:
            j = i
            while j < n and a[j] != b[j]: j += 1
            out.append((base + i, j - i)); i = j
        else: i += 1
    return out
def declared(half):
    """Every address the patches of one half change, over all their JSON files."""
    r = set()
    for f in sorted((ROOT / 'patches/kn0me' / half).glob('*.json')):
        p = json.loads(f.read_text())
        for off, old, new in p['runs']:
            a = off if isinstance(off, int) else int(off, 0); o, nw = bytes.fromhex(old), bytes.fromhex(new)
            r |= {a + x for x in range(len(o)) if o[x] != nw[x]}
        if 'tail' in p:
            a = int(p['tail']['offset'], 0); r |= set(range(a, a + len(p['tail']['hex']) // 2))
    return r
for name in ('DISPLAY', 'MAIN'):
    f = B / f'FTX-1_{name}_V0{"110" if name == "DISPLAY" else "113"}.SFL'
    ref = S / f.name
    raw, rraw = f.read_bytes(), ref.read_bytes()
    cb.sfl_check(raw); cb.sfl_check(rraw)
    hd = [i for i in range(cb.HDR) if raw[i] != rraw[i]]
    tag = cb.sfl_tag(raw); span = range(tag.start(), tag.end())
    print(f'{name}: {len(raw)} bytes, CRC ok, sha256 {hashlib.sha256(raw).hexdigest()[:16]}')
    print(f'  header bytes changed: {len(hd)} (all inside the length/CRC tag: {all(i in span for i in hd)})')
    ok &= all(i in span for i in hd)
    img, rimg = cb.sfl_decode(raw, k), cb.sfl_decode(rraw, k)
    if name == 'DISPLAY':
        behind = cb.EXTRA.read_bytes() if cb.EXTRA.exists() else b''              # stays in the flash, behind the image
        ok &= img[cb.TAIL_LIMIT:] == behind and len(img) <= cb.BANK
        print(f'  behind the image: {len(behind)} bytes, as extra.bin: {img[cb.TAIL_LIMIT:] == behind}; file {len(img):#x} of a bank\'s {cb.BANK:#x}')
        img = img[:cb.TAIL_LIMIT]
        rr = ranges(img, rimg)
        extra = len(img) - len(rimg)
        changed = set()
        for a, n in rr: changed |= set(range(a, a + n))
        changed |= set(range(len(rimg), len(img)))
        decl = declared('display')
        tail = next((p['tail'] for p in cb.load_patches() if p.get('tail')), None)
        if tail:                                       # zero padding up to an appended, aligned tail
            pad = set(range(len(rimg), int(tail['offset'], 0)))
            ok &= all(img[i] == 0 for i in pad)
            decl |= pad
        ok &= len(img) == len(rimg) or bool(tail)      # V5 base: payload inside the image, length unchanged
        print(f'  image length change: {extra:+d} bytes; changed ranges: {[(hex(a), n) for a, n in rr]}')
        print(f'  changed bytes are exactly the declared ones: {changed == decl} ({len(changed)}); tail ends at 0x{len(img):X} (limit 0x{cb.TAIL_LIMIT:X})')
        ok &= changed == decl and len(img) <= cb.TAIL_LIMIT
        ok &= img == (B / 'display_kn0me.bin').read_bytes()[:len(img)]
    else:
        recs, rrecs = cb.srec_parse(img), cb.srec_parse(rimg)
        kinds = [r[0] for r in recs]; rkinds = [r[0] for r in rrecs]
        m, rm = cb.srec_map(recs), cb.srec_map(rrecs)
        rr = ranges(m, rm, cb.MAIN_BASE)
        decl = declared('main')
        changed = set()
        for a, n in rr: changed |= set(range(a, a + n))
        addrs = [r[1] for r in recs if r[0] == 'S3']
        print(f'  records {len(rrecs)} -> {len(recs)} (+{len(recs)-len(rrecs)}); non-S3 lines identical: {[x for x in kinds if x!="S3"] == [x for x in rkinds if x!="S3"]}')
        print(f'  S3 addresses strictly increasing: {all(a < b for a, b in zip(addrs, addrs[1:]))}; last line {recs[-1][0]}')
        print(f'  changed ranges: {[(hex(a), n) for a, n in rr]}')
        print(f'  changed bytes are exactly the declared ones: {changed == decl} ({len(changed)})')
        new = [(hex(r[1]), len(r[2])) for r in recs if r[0] == 'S3' and r[1] not in {x[1] for x in rrecs if x[0] == "S3"}]
        print(f'  new S3 records (blank flash): {new}')
        ok &= changed == decl and all(a < b for a, b in zip(addrs, addrs[1:]))
print('PRE-FLIGHT SFL:', 'PASS' if ok else 'FAIL'); sys.exit(not ok)
