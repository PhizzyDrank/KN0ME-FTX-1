#!/usr/bin/env python3
"""Build patches/kn0me/main/050_redesign.json: the UI redesign's MAIN half.

  * SETUP's DEFAULT key: puts the selected item back to its factory value (tools/dev/main_default.py).

It is computed over MAIN as the earlier patches (010-040) leave it, and they assert what they replace.

    .venv/bin/python tools/dev/make_main_redesign.py"""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools/dev'), str(ROOT / 'tools')]
import main_default                                    # noqa: E402
import kn0me_build as cb                                          # noqa: E402

OUT = ROOT / 'patches/kn0me/main/050_redesign.json'


def main():
    m = bytearray(cb.MAIN_DECODED.read_bytes())
    for f in sorted((ROOT / 'patches/kn0me/main').glob('*.json')):
        if f == OUT: continue
        for off, old, new in json.loads(f.read_text())['runs']:
            a, old, new = int(off, 0) - cb.MAIN_BASE, bytes.fromhex(old), bytes.fromhex(new)
            assert m[a:a + len(old)] == old, f'{f.name}: {off}'
            m[a:a + len(new)] = new
    runs = []
    for part in (main_default,):
        for at, old, new in part.runs(bytes(m)):
            a = at - cb.MAIN_BASE
            assert m[a:a + len(old)] == old, f'{part.__name__}: 0x{at:X}'
            m[a:a + len(new)] = new
            runs.append(['0x%08X' % at, old.hex(), new.hex()])
    OUT.write_text(json.dumps({
        'name': 'UI redesign, MAIN half: DEFAULT key',
        'description': "SETUP's DEFAULT key (code at 0xFFF8E000, handler slot of widget 0x1438). Built by tools/dev/make_main_redesign.py "
                       "from tools/dev/main_default.py.",
        'runs': runs}, indent=1) + '\n')
    print(f'{len(runs)} runs, {sum(len(r[1]) // 2 for r in runs)} bytes -> {OUT.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
