"""Pack the tested DSP image as build/experimental/dmr/sfl/FTX-1_IFDSP_V0110.SFL.  Needs --image-sha: the hash of the image the tests ran on.

The name and version are stock on purpose, so stock can always go back over it.  Nothing here talks to a radio.
"""
import argparse, hashlib, json, pathlib, re, struct, sys, zlib
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[3]; OUT = ROOT / 'build/experimental/dmr'
sys.path.insert(0, str(ROOT / 'tools')); import kn0me_build as cb
STOCK_SHA = '477afb2ae9f8d04ed5c7f1036eb7f84e23c98593edc9458db14be6351335f3e0'
sha = lambda b: hashlib.sha256(b).hexdigest()


def split(raw):
    m = re.search(rb'\r\nID +([0-9]+) +([0-9A-F]{8})', raw[:cb.HDR])
    if not m or int(m[1]) != len(raw): raise SystemExit('SFL header: tag or length wrong')
    if zlib.crc32(cb.CRC_SEED, zlib.crc32(raw[cb.HDR:])) & 0xFFFFFFFF != int(m[2], 16): raise SystemExit('SFL CRC wrong')
    return m


def decode(raw, k): split(raw); return bytes((v - k[i % len(k)]) & 255 for i, v in enumerate(raw[cb.HDR:]))


def encode(stock, image, k):
    body = bytes((v + k[i % len(k)]) & 255 for i, v in enumerate(image)); hdr = bytearray(stock[:cb.HDR]); m = split(stock)
    n = str(cb.HDR + len(body)).encode()
    if len(n) != m.end(1) - m.start(1): raise SystemExit('length field width changed')
    hdr[m.start(1):m.end(1)] = n; hdr[m.start(2):m.end(2)] = b'%08X' % (zlib.crc32(cb.CRC_SEED, zlib.crc32(body)) & 0xFFFFFFFF)
    out = bytes(hdr) + body; split(out); return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--image-sha', required=True); ap.add_argument('--dir', type=pathlib.Path, help='another build folder, e.g. build/experimental/dv/p25'); a = ap.parse_args(); k = cb.key()
    OUT = (a.dir or OUT).resolve(); image = OUT / ('ifdsp_test.bin' if a.dir else 'ifdsp_dmr_test.bin')
    stock = (ROOT / 'firmware/stock/FTX-1_IFDSP_V0110.SFL').read_bytes(); img = image.read_bytes()
    if sha(stock) != STOCK_SHA: raise SystemExit('stock IFDSP file is not V01-10')
    if encode(stock, decode(stock, k), k) != stock: raise SystemExit('codec does not reproduce the stock file')
    if sha(img) != a.image_sha: raise SystemExit('image is not the one that was tested')
    raw = encode(stock, img, k)
    if decode(raw, k) != img: raise SystemExit('decode mismatch')
    d = OUT / 'sfl'; d.mkdir(exist_ok=True); (d / 'FTX-1_IFDSP_V0110.SFL').write_bytes(raw)
    (d / 'verification.json').write_text(json.dumps({'EXPERIMENTAL IFDSP sfl': sha(raw), 'image': sha(img), 'stock IFDSP sfl (recovery)': STOCK_SHA, 'bytes': len(raw)}, indent=1))
    print('wrote', d / 'FTX-1_IFDSP_V0110.SFL', len(raw), 'bytes, sha256', sha(raw))
