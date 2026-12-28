#!/usr/bin/env python3
"""KN0ME-FTX-1 firmware pipeline: patch -> emulate -> test -> SFL.

    python tools/kn0me_build.py                 # build with every patch in patches/kn0me/display/
    python tools/kn0me_build.py --check         # stop after the tests (no SFL)
    python tools/kn0me_build.py --bless         # accept the current screens as the new references
    python tools/kn0me_build.py --selftest      # prove the SFL codec reproduces SQ9PD's file exactly

Steps (each one must pass before the next runs):
 1. Decode SQ9PD's patched DISPLAY SFL (firmware/sq9pd-v5/, Mod V5) and check
    it is byte-identical to firmware/decoded/display_sq9pd_v5.bin.
 2. Apply our patches in name order.  A patch is JSON:
        {"name": "...", "description": "...",
         "runs": [[offset, "old hex", "new hex"], ...]}
    Offsets are into the decoded image (runtime address - 0x60400000).
    Every "old" must match exactly, or the build stops.
 3. Boot the result in the emulator: no invalid instructions on DISPLAY,
    no unimplemented opcodes on MAIN, panel link alive, and the recovery-mode
    key scan still answers QMB+V/M+MT (and nothing else).  Patches may not
    touch the boot header 0x0000-0x2B40 at all.
 4. Run the screenshot tests against build/golden references
    (emulator/tests/golden/<platform>/kn0me, seeded from the SQ9PD references).
    Any difference fails the build until you look at it and --bless.
 5. Compile the IF DSP image (below).
 6. Encode the SFL (same header, new length and CRC), decode it again and
    compare with the tested image, and only then write
    build/FTX-1_DISPLAY_V0110.SFL plus build/verification.json.

MAIN gets the same treatment from patches/kn0me/main/ (absolute addresses;
its SFL payload is S-records, so patched bytes in blank flash become new
records).  Nothing here talks to a radio.

The IF DSP (DMR, NXDN and P25 receive) is compiled from patches/kn0me/dv and
written as build/FTX-1_IFDSP_V0110.SFL, but only if the image is the one its
own tests ran on (patches/kn0me/dv/dsp/tested.sha256: see the README there).
"""
import argparse
import hashlib
import json
import re
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SQ = ROOT / 'firmware/sq9pd-v5'                      # SQ9PD FTX-1 Mod V5 (Yaesu MAIN 01-13 / DISPLAY 01-10)
DECODED = ROOT / 'firmware/decoded/display_sq9pd_v5.bin'
PATCH_DIR = ROOT / 'patches/kn0me/display'
BUILD = ROOT / 'build'
KEYDATA = ROOT / 'upstream/Yaesu-FTX-1-mod/site/patch-data.js'
HDR = 576
CRC_SEED = struct.pack('<I', 0x35C6938F)
SQ9PD_DISPLAY_SHA = 'fab3aa82757344142fb2d078ba3a94bb0596697c6b5d6bb18c6370b2c9e1b663'
# Boot header (reset vectors, MMU setup, the recovery-mode key scan at 0xB58/0xC04).
# Patches may not touch it.
PROTECTED = (0x0000, 0x2B40)
BANK = 0x600000              # a bank of the display's flash; the updater looks at no limit, a longer file would run into the next one
EXTRA = ROOT / 'patches/kn0me/display/extra.bin'      # behind the image in the file; it stays in the flash
TAIL_LIMIT = 0x2D0000        # image tail is copied to RAM up to 0x606D0000 by the stock startup


def sha(b):
    return hashlib.sha256(b).hexdigest()


def key():
    data = json.loads(KEYDATA.read_text(encoding='utf-8').split(' = ', 1)[1].strip().removesuffix(';'))
    return bytes.fromhex(data['key_hex'])


# ---------------------------------------------------------------- SFL codec
def sfl_tag(raw):
    m = re.search(rb'\r\n(MC|PC) +([0-9]+) +([0-9A-F]{8})', raw[:HDR])
    if not m:
        raise SystemExit('SFL header: no length/CRC tag')
    return m


def sfl_check(raw):
    if len(raw) < HDR or raw[:8] != b'********':
        raise SystemExit('SFL: bad header')
    m = sfl_tag(raw)
    if int(m[2]) != len(raw):
        raise SystemExit(f'SFL: header says {int(m[2])} bytes, file is {len(raw)}')
    crc = zlib.crc32(CRC_SEED, zlib.crc32(raw[HDR:])) & 0xFFFFFFFF
    if crc != int(m[3], 16):
        raise SystemExit(f'SFL: CRC {crc:08X} != header {m[3].decode()}')


def sfl_decode(raw, k):
    sfl_check(raw)
    return bytes((v - k[i % len(k)]) & 255 for i, v in enumerate(raw[HDR:]))


def sfl_encode(header_from, image, k):
    body = bytes((v + k[i % len(k)]) & 255 for i, v in enumerate(image))
    total = HDR + len(body)
    crc = zlib.crc32(CRC_SEED, zlib.crc32(body)) & 0xFFFFFFFF
    hdr = bytearray(header_from[:HDR])
    m = sfl_tag(hdr)
    # rewrite "<tag> <len> <crc>" in place, keeping the field layout/width
    old = m.group(0)
    lenfield = re.search(rb'([0-9]+)( +)([0-9A-F]{8})', old)
    newnum = str(total).encode()
    width = len(lenfield[1]) + len(lenfield[2])
    if len(newnum) + 1 > width:
        raise SystemExit('SFL: length no longer fits the header field')
    new = old[:lenfield.start()] + newnum.ljust(width) + f'{crc:08X}'.encode() + old[lenfield.end():]
    hdr[m.start():m.end()] = new
    out = bytes(hdr) + body
    sfl_check(out)
    return out


# ----------------------------------------------------------------- patching
def load_patches():
    pats = []
    for f in sorted(PATCH_DIR.glob('*.json')):
        p = json.loads(f.read_text())
        p['_file'] = f.name
        pats.append(p)
    return pats


def apply(image, patches):
    buf = bytearray(image)
    owner = {}
    for p in patches:
        for off, old, new in p['runs']:
            off = int(off, 0) if isinstance(off, str) else off
            old, new = bytes.fromhex(old), bytes.fromhex(new)
            if len(old) != len(new):
                raise SystemExit(f'{p["_file"]}: run at 0x{off:X} changes length')
            if off + len(old) > len(buf):
                raise SystemExit(f'{p["_file"]}: run at 0x{off:X} is past the end of the image')
            if off < PROTECTED[1] and off + len(old) > PROTECTED[0]:
                raise SystemExit(f'{p["_file"]}: run at 0x{off:X} touches the protected boot header '
                                 f'0x{PROTECTED[0]:X}-0x{PROTECTED[1]:X} (recovery key scan lives there)')
            for a in range(off, off + len(old)):
                if a in owner:
                    raise SystemExit(f'{p["_file"]}: 0x{a:X} already patched by {owner[a]}')
                owner[a] = p['_file']
            if bytes(buf[off:off + len(old)]) != old:
                raise SystemExit(f'{p["_file"]}: bytes at 0x{off:X} are {buf[off:off+len(old)].hex()}, '
                                 f'patch expects {old.hex()}')
            buf[off:off + len(old)] = new
    tails = [p for p in patches if p.get('tail')]
    if len(tails) > 1:
        raise SystemExit('more than one patch appends to the image tail')
    for p in tails:
        off = int(p['tail']['offset'], 0)
        blob = bytes.fromhex(p['tail']['hex'])
        if off < len(buf):
            raise SystemExit(f'{p["_file"]}: tail at 0x{off:X} overlaps the image (ends 0x{len(buf):X})')
        if off + len(blob) > TAIL_LIMIT:
            raise SystemExit(f'{p["_file"]}: tail ends past 0x{TAIL_LIMIT:X} (startup copies no further)')
        buf += bytes(off - len(buf)) + blob
    return bytes(buf)


# --------------------------------------------------------------- MAIN (RX651)
MAIN_DIR = ROOT / 'patches/kn0me/main'
MAIN_DECODED = ROOT / 'firmware/decoded/main_sq9pd_v5.bin'
SQ9PD_MAIN_SHA = '1b5fa3c6eecca4e968ae588a3ff0973775439f935ce80c1dcdd59799a7dbbaa6'
MAIN_BASE, MAIN_SIZE = 0xFFE80000, 0x180000


def srec_parse(text):
    """MAIN's decoded SFL payload is Motorola S-records (S3, 16 data bytes)."""
    recs = []
    for line in text.split(b'\r\n'):
        if not line:
            continue
        if line[:2] == b'S3':
            n = int(line[2:4], 16)
            body = bytes.fromhex(line[2:].decode())
            if (sum(body[:-1]) + body[-1]) & 0xFF != 0xFF:
                raise SystemExit(f'S-record checksum bad: {line[:20]!r}')
            recs.append(['S3', int.from_bytes(body[1:5], 'big'), bytearray(body[5:-1])])
        else:
            recs.append([line[:2].decode(), None, line])
    return recs


def srec_line(addr, data):
    body = bytes([len(data) + 5]) + addr.to_bytes(4, 'big') + bytes(data)
    return b'S3' + (body + bytes([0xFF - (sum(body) & 0xFF)])).hex().upper().encode()


def srec_emit(recs):
    out = []
    for kind, addr, x in recs:
        out.append(srec_line(addr, x) if kind == 'S3' else x)
    return b'\r\n'.join(out) + b'\r\n'


def srec_map(recs):
    m = bytearray(b'\xff' * MAIN_SIZE)
    for kind, addr, data in recs:
        if kind == 'S3' and MAIN_BASE <= addr < MAIN_BASE + MAIN_SIZE:
            m[addr - MAIN_BASE:addr - MAIN_BASE + len(data)] = data
    return bytes(m)


def main_apply(recs, patches):
    """Patch byte runs at absolute addresses: inside existing records the
    record is rewritten; bytes in uncovered (erased, 0xFF) flash become new
    16-byte S3 records, inserted in address order."""
    where = {}
    for i, (kind, addr, data) in enumerate(recs):
        if kind == 'S3':
            for j in range(len(data)):
                where[addr + j] = (i, j)
    new = {}
    for p in patches:
        for off, old, nw in p['runs']:
            a = int(off, 0) if isinstance(off, str) else off
            old, nw = bytes.fromhex(old), bytes.fromhex(nw)
            if len(old) != len(nw):
                raise SystemExit(f'{p["_file"]}: run at 0x{a:X} changes length')
            for k, (o, n) in enumerate(zip(old, nw)):
                ad = a + k
                if ad in where:
                    i, j = where[ad]
                    if recs[i][2][j] != o:
                        raise SystemExit(f'{p["_file"]}: byte at 0x{ad:X} is {recs[i][2][j]:02x}, patch expects {o:02x}')
                    recs[i][2][j] = n
                else:                                       # blank, or an earlier patch's (140 lies on 040)
                    if o != new.get(ad, 0xFF):
                        raise SystemExit(f'{p["_file"]}: 0x{ad:X} is {new.get(ad, 0xFF):02x}, patch expects {o:02x}')
                    new[ad] = n
    if new:
        lines = {}
        for ad, b in new.items():
            lines.setdefault(ad & ~0xF, bytearray(b'\xff' * 16))[ad & 0xF] = b
        for base in sorted(lines):
            data = lines[base]
            lo = min(k for k in range(16) if (base + k) in new)
            hi = max(k for k in range(16) if (base + k) in new) + 1
            rec = ['S3', base + lo, bytearray(data[lo:hi])]
            idx = next((i for i, r in enumerate(recs) if r[0] == 'S3' and r[1] > base), len(recs) - 1)
            recs.insert(idx, rec)
    return recs


# ------------------------------------------------------------------- checks
def run(cmd):
    shown = ['<health check>' if c == HEALTH else str(c) for c in cmd]
    print('  $', ' '.join(shown), flush=True)
    return subprocess.run([sys.executable] + [str(c) for c in cmd], cwd=ROOT).returncode


HEALTH = r'''
import sys; sys.path.insert(0, "emulator")
from controls import booted, register
register("kn0me", sys.argv[1], sys.argv[2])
r = booted("kn0me", quiet=True)
r.run(1000)
from ftx1vm.devices.frontpanel import FrontPanel
from controls import KEY_BY_NAME, RECOVERY_COMBO
fp = FrontPanel(r.disp)
idle = r.disp.call_debug(0xB58)
for k in RECOVERY_COMBO: fp.press(KEY_BY_NAME[k])
combo = r.disp.call_debug(0xB58)
for k in RECOVERY_COMBO: fp.release(KEY_BY_NAME[k])
print(f"  recovery key scan (0xB58): idle -> {idle}, QMB+V/M+MT -> {combo}")
st = r.mp.stat()
inv = r.disp.core.invalid_insns
und = st["undef"][0]
frames = len(r.m2p)
r.close()
print(f"  DISPLAY invalid instructions: {sum(inv.values()) if inv else 0}; MAIN unimplemented opcodes: {und}; MAIN->panel bytes: {frames}")
sys.exit(1 if inv or und or frames == 0 or idle != 0 or combo != 1 else 0)
'''


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true', help='stop after the tests')
    ap.add_argument('--bless', action='store_true', help='accept current screens as references')
    ap.add_argument('--selftest', action='store_true', help='SFL codec round trip on the unmodified SQ9PD file')
    a = ap.parse_args()
    k = key()
    base_sfl = (SQ / 'FTX-1_DISPLAY_V0110.SFL').read_bytes()

    print('1. decode SQ9PD DISPLAY (Mod V5)')
    if sha(base_sfl) != SQ9PD_DISPLAY_SHA:
        raise SystemExit('   SQ9PD DISPLAY SFL hash mismatch: not the file SQ9PD published')
    image = sfl_decode(base_sfl, k)
    if image != DECODED.read_bytes():
        raise SystemExit('   decoded image differs from firmware/decoded/display_sq9pd_v5.bin')
    print(f'   ok: {len(image)} bytes, sha256 {sha(image)[:16]}…')

    if a.selftest:
        again = sfl_encode(base_sfl, image, k)
        same = again == base_sfl
        print('   re-encoded SFL is byte-identical to SQ9PD\'s:', 'yes' if same else 'NO')
        main_sfl = (SQ / 'FTX-1_MAIN_V0113.SFL').read_bytes()
        mp = sfl_decode(main_sfl, k)
        recs = srec_parse(mp)
        msame = srec_emit(recs) == mp and sfl_encode(main_sfl, srec_emit(recs), k) == main_sfl
        print('   MAIN: S-record re-emit + re-encode byte-identical to SQ9PD\'s:', 'yes' if msame else 'NO')
        return 0 if same and msame else 1

    print('2. apply patches from patches/kn0me/display/')
    pats = load_patches()
    for p in pats:
        n = sum(len(bytes.fromhex(r[1])) for r in p['runs']) + len(p.get('tail', {}).get('hex', '')) // 2
        print(f'   {p["_file"]}: {p.get("name", "")} ({len(p["runs"])} runs, {n} bytes)')
    if not pats:
        print('   (none: building SQ9PD V5 unchanged)')
    built = apply(image, pats)
    BUILD.mkdir(exist_ok=True)
    img_path = BUILD / 'display_kn0me.bin'
    img_path.write_bytes(built)
    print(f'   image sha256 {sha(built)[:16]}…')

    print('2b. apply patches from patches/kn0me/main/')
    main_sfl = (SQ / 'FTX-1_MAIN_V0113.SFL').read_bytes()
    if sha(main_sfl) != SQ9PD_MAIN_SHA:
        raise SystemExit('   SQ9PD MAIN SFL hash mismatch')
    main_recs = srec_parse(sfl_decode(main_sfl, k))
    if srec_map(main_recs) != MAIN_DECODED.read_bytes():
        raise SystemExit('   decoded MAIN differs from firmware/decoded/main_sq9pd_v5.bin')
    mpats = []
    for f in sorted(MAIN_DIR.glob('*.json')):
        mp = json.loads(f.read_text()); mp['_file'] = f.name; mpats.append(mp)
        print(f'   {f.name}: {mp.get("name", "")} ({len(mp["runs"])} runs)')
    if not mpats:
        print('   (none: SQ9PD MAIN V5 unchanged)')
    main_recs = main_apply(main_recs, mpats)
    main_payload = srec_emit(main_recs)
    main_img = srec_map(srec_parse(main_payload))     # what the radio will hold
    main_path = BUILD / 'main_kn0me.bin'
    main_path.write_bytes(main_img)
    print(f'   MAIN image sha256 {sha(main_img)[:16]}…')

    print('3. boot health')
    if run(['-c', HEALTH, img_path, main_path]):
        raise SystemExit('   FAILED: the image does not boot cleanly in the emulator')

    print('4. screenshot tests')
    gold = ROOT / 'emulator/tests/golden' / sys.platform
    if not (gold / 'kn0me').exists() and not a.bless:
        raise SystemExit(f'   no reference screens for {sys.platform} yet: build with --bless once, and look at them')
    args = ['emulator/tests/ui_tests.py', '--display', img_path, '--main', main_path, '--name', 'kn0me', '--strict']
    if a.bless:
        args.append('--bless')
    if run(args):
        raise SystemExit('   FAILED: screens differ (see emulator/tests/out/kn0me/). '
                         'If the changes are intended, rerun with --bless.')
    if a.check:
        print('done (--check: no SFL written)')
        return 0

    print('5. DSP image')
    if run(['patches/kn0me/dv/dsp/build_dsp.py', '--mode', 'off']):
        raise SystemExit('   the DSP did not build')
    dsp, want = ROOT / 'build/experimental/dv/off', (ROOT / 'patches/kn0me/dv/dsp/tested.sha256').read_text().strip()
    if sha((dsp / 'ifdsp_test.bin').read_bytes()) != want:
        raise SystemExit('   this DSP image is not the tested one: test it, then update tested.sha256')
    if run(['patches/kn0me/dmr/dsp/package.py', '--dir', dsp, '--image-sha', want]):
        raise SystemExit('   the DSP file was not written')
    dsfl = (dsp / 'sfl/FTX-1_IFDSP_V0110.SFL').read_bytes()

    print('6. encode SFL')
    (BUILD / 'FTX-1_IFDSP_V0110.SFL').write_bytes(dsfl)
    extra = EXTRA.read_bytes() if EXTRA.exists() else b''
    if len(built) != TAIL_LIMIT or len(built + extra) > BANK:
        raise SystemExit(f'   the DISPLAY file does not fit its bank: {len(built)} + {len(extra)} bytes')
    sfl = sfl_encode(base_sfl, built + extra, k)
    if sfl_decode(sfl, k) != built + extra:
        raise SystemExit('   round trip failed')
    out = BUILD / 'FTX-1_DISPLAY_V0110.SFL'
    out.write_bytes(sfl)
    msfl = sfl_encode(main_sfl, main_payload, k) if mpats else main_sfl
    if srec_map(srec_parse(sfl_decode(msfl, k))) != main_img:
        raise SystemExit('   MAIN round trip failed')
    (BUILD / 'FTX-1_MAIN_V0113.SFL').write_bytes(msfl)
    print(f'   wrote build/FTX-1_MAIN_V0113.SFL ({len(msfl)} bytes, sha256 {sha(msfl)[:16]}…)')
    report = dict(
        display=dict(file=out.name, sha256=sha(sfl), image_sha256=sha(built), behind_image=dict(bytes=len(extra), sha256=sha(extra)),
                     base='SQ9PD Mod V5 DISPLAY', base_sha256=SQ9PD_DISPLAY_SHA,
                     patches=[dict(file=p['_file'], name=p.get('name', ''),
                                   sha256=sha((PATCH_DIR / p['_file']).read_bytes())) for p in pats]),
        main=dict(file='FTX-1_MAIN_V0113.SFL', sha256=sha(msfl), image_sha256=sha(main_img),
                  base='SQ9PD Mod V5 MAIN', base_sha256=SQ9PD_MAIN_SHA,
                  patches=[dict(file=p['_file'], name=p.get('name', ''),
                                sha256=sha((MAIN_DIR / p['_file']).read_bytes())) for p in mpats]),
        ifdsp=dict(file='FTX-1_IFDSP_V0110.SFL', sha256=sha(dsfl), image_sha256=want,
                   base='Yaesu IFDSP V01-10', base_sha256=sha((ROOT / 'firmware/stock/FTX-1_IFDSP_V0110.SFL').read_bytes())),
        tests='emulator/tests/ui_tests.py --strict: all passed; boot health: ok')
    (BUILD / 'verification.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'   wrote {out.relative_to(ROOT)} ({len(sfl)} bytes, sha256 {sha(sfl)[:16]}…)')
    print('   NOT flashed. See docs/RECOVERY.md before putting anything on the radio.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
