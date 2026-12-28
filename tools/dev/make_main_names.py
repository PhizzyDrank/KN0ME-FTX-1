"""SETUP's names written out: writes patches/kn0me/main/090_menu_names.json from docs/menu-names.md.

The words come from that file: a **bold** proposal replaces the name before it, *keep* leaves it; the category keys from its first table.
Change the file, run this again, rebuild.  No code: Yaesu's names are 21-letter strings in tables (one copy per list that shows them),
the category keys 13-letter strings at 0xFFE86544; they are written over in place.  A name that is longer than its row with its value
wraps the value onto a second line, as Yaesu's own TUN/LIN PORT SELECT does.
Some names have other copies outside the menu's tables (Bluetooth beside AUTO / OFF, PR FREQ, AVERAGE, ICON1-3): those are left alone.
Our own two items (BUSY CH LOCKOUT, DV DECODER) take their words from here in make_main_boxes.py and make_main_dv.py (`menu_name`).

    .venv/bin/python tools/dev/make_main_names.py"""
import json, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
DOC, OUT = ROOT / 'docs/menu-names.md', ROOT / 'patches/kn0me/main/090_menu_names.json'
BASE = 0xFFE80000
GROUPS, GROUP_LEN, GROUP_COUNT = 0xFFE86544, 13, 45            # the category keys' words (make_usb_menu.py reads them there too)
MENU_NAMES = range(0xFFE8BB00, 0xFFE8DF00)                    # Yaesu's tables of item names; SQ9PD's records are at 0xFFF88000-0xFFF8B000
SQ9PD = range(0xFFF88000, 0xFFF8B000)


def table():
    doc = DOC.read_text()
    head, names = doc.split('## Names', 1)
    new = dict(re.findall(r'^\| [^|]+ \| ([^|]+?) \| \*\*(.+?)\*\* \|', names, re.M))
    groups = dict(re.findall(r'^\| (.+?) \| (.+?) \| \d+ \|', head, re.M))
    for a, b in new.items():
        assert len(b) <= 21 and b.isascii(), f'{a} -> {b}: 21 letters at most'
    for a, b in groups.items():
        assert len(b) <= GROUP_LEN and b.isascii(), f'{a} -> {b}: {GROUP_LEN} letters at most'
    return new, groups


def menu_name(old):
    """the words for one of our own items"""
    return table()[0].get(old, old)


def main():
    new, groups = table()
    m = (ROOT / 'firmware/decoded/main_sq9pd_v5.bin').read_bytes()
    runs, done = [], set()
    for old, to in new.items():
        if old in ('BUSY CH LOCKOUT', 'VOICE LEVELER', 'DV DECODER'):
            continue                                           # ours: in their own generators
        raw = old.encode().ljust(21); i = -1; hits = []
        while (i := m.find(raw, i + 1)) >= 0:
            if BASE + i in MENU_NAMES or BASE + i in SQ9PD and m[i - 6:i - 3] == b'\1\0\0': hits.append(i)     # his: in a record (his AVERAGE word is not)
        assert hits, f'{old}: not found in the menu tables'
        for i in hits:
            want = to.encode().ljust(21)                      # all of them padded with spaces
            runs.append([f'0x{BASE + i:X}', m[i:i + 21].hex(), want.hex()]); done.add(old)
    for k in range(GROUP_COUNT):
        a = GROUPS - BASE + GROUP_LEN * k; w = m[a:a + GROUP_LEN]; s = w.decode('latin1').strip(' \0')
        if s in groups:
            runs.append([f'0x{GROUPS + GROUP_LEN * k:X}', w.hex(), groups[s].encode().ljust(GROUP_LEN).hex()])
    runs.sort(key=lambda r: int(r[0], 16))
    seen = set()
    for r in runs:
        a = int(r[0], 16)
        assert not seen & set(range(a, a + len(r[1]) // 2)), f'overlap at {r[0]}'
        seen |= set(range(a, a + len(r[1]) // 2))
    OUT.write_text(json.dumps({'name': 'SETUP names written out (MAIN)',
                               'description': 'Yaesu\'s and SQ9PD\'s item names and the category keys, from docs/menu-names.md. Built by tools/dev/make_main_names.py.',
                               'runs': runs}, indent=1) + '\n')
    print(f'{len(done)} names in {len(runs)} runs ({len(seen)} bytes) -> {OUT.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
