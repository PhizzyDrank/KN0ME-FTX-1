"""The radio's settings by name, in an image of its EEPROM (menu.json, made by tools/dev/make_usb_menu.py)."""
import json, re
from pathlib import Path

MENU = json.loads((Path(__file__).parent / 'menu.json').read_text())
ITEMS, LISTS = MENU['items'], MENU['lists']
for k, i in enumerate(ITEMS):
    i['id'] = k
    if i.get('factory', 0) is None:
        i['factory'] = i['base'] // i['div'] % i['mod']
        i.pop('ex', None)                                         # EX shows their raw byte, set or not: no use
LISTS[:] = [[t.replace('\xdf', '\xb0') for t in x] for x in LISTS]


def degrees(raw):
    """"N  36\xdf12.34'(20\")" -> 36.205667"""
    m = re.fullmatch(r'([NSEW]) *(\d+)\xdf(\d\d\.\d\d)\'.*', raw, re.S)
    return (-1 if m[1] in 'SW' else 1) * (int(m[2]) + float(m[3]) / 60) if m else None


def position(deg, lat):
    if not abs(deg) <= (90 if lat else 180):
        raise ValueError(f'between {-90 if lat else -180} and {90 if lat else 180} degrees')
    d, hundredths = divmod(round(abs(deg) * 6000), 6000)
    side = ('NS' if lat else 'EW')[deg < 0]
    return (f'{side}  {d:02d}' if lat else f'{side} {d:03d}') + f'\xdf{hundredths // 100:02d}.{hundredths % 100:02d}\'({hundredths % 100 * 60 // 100:02d}")'


def get(img, i):
    """An item's value as the page shows it: the number of a pick (None: not one of its values), a text, MHz or degrees."""
    at = i['at']
    if i['kind'] == 'pick':
        if 'mod' in i:
            b = img[at] if img[at - len(i['tag']):at] == i['tag'].encode() else i['base']
            if i['name'] == 'GHOST SOURCE' and b & 0xFE != 0xA0:
                b = i['base']
            if 'mark' in i and not b & i['mark']:       # nothing chosen yet
                b = i['base']
            v = b // i['div'] % i['mod']
        else:
            v = int.from_bytes(img[at:at + 1 + i.get('wide', 0)], 'big', signed=i['first'] < 0)
        return v if 0 <= v - i['first'] < len(LISTS[i['list']]) else None
    raw = bytes(img[at:at + i['size']])
    if i['kind'] == 'hz':
        return f'{int.from_bytes(raw, "big") / 1e6:.6f}'
    if i['kind'] in ('lat', 'lon'):
        d = degrees(raw.decode('latin1'))
        return '' if d is None else f'{d:.5f}'
    return raw.split(b'\0')[0].decode('latin1').rstrip()


def put(img, i, value):
    """Set it in `img` (a bytearray).  ValueError says what is wrong with the value."""
    at = i['at']
    if i['kind'] == 'pick':
        n = len(LISTS[i['list']])
        if type(value) is not int or not 0 <= value - i['first'] < n:
            raise ValueError('not one of its values')
        if value == get(img, i):
            return
        if 'mod' in i:
            tag = i['tag'].encode()
            if img[at - len(tag):at] != tag:
                img[at - len(tag):at] = tag
                img[at] = i['base']
            if i['name'] == 'GHOST SOURCE' and img[at] & 0xFE != 0xA0:
                img[at] = i['base']
            if 'mark' in i and not img[at] & i['mark']:
                img[at] = i['base']
            img[at] += (value - img[at] // i['div'] % i['mod']) * i['div']
        else:
            size = 1 + i.get('wide', 0)
            img[at:at + size] = value.to_bytes(size, 'big', signed=value < 0)
        return
    value = str(value)
    if i['kind'] == 'hz':
        try:
            hz = round(float(value) * 1e6)
        except (ValueError, OverflowError):
            raise ValueError('a frequency in MHz') from None
        lo, hi = (430, 450) if i['name'].startswith('UHF') else (144, 148)
        if not lo * 10 ** 6 <= hz <= hi * 10 ** 6:
            raise ValueError(f'{lo} to {hi} MHz')
        raw = hz.to_bytes(4, 'big')
    elif i['kind'] in ('lat', 'lon'):
        try:
            deg = float(value)
        except ValueError:
            raise ValueError('decimal degrees, such as 35.4321 or -83.4412') from None
        raw = position(deg, i['kind'] == 'lat').encode('latin1')
    else:
        if any(not 32 <= ord(c) < 127 for c in value):
            raise ValueError('plain letters, digits and signs only')
        if len(value) > i['size']:
            raise ValueError(f'{i["size"]} characters at most')
        # what Yaesu fills the rest with: blanks, its wildcards, or nothing
        if i['name'].startswith('MESSAGE GROUP'):
            value = value.ljust(i['size'], '*') if value else '-' * i['size']
        elif i['factory'][-1] == ' ' or i['name'].startswith('BULLETIN'):
            value = value.ljust(i['size'])
        raw = value.encode().ljust(i['size'], b'\0')
    if bytes(img[at:at + len(raw)]) != raw:
        img[at:at + len(raw)] = raw


def shown(img, i):
    v = get(img, i)
    if i['kind'] == 'pick':
        return '?' if v is None else LISTS[i['list']][v - i['first']]
    return v


def changes(a, b):
    """[(where, name, before, after)] for every setting that differs."""
    return [(i['group'], i['name'], shown(a, i), shown(b, i)) for i in ITEMS if get(a, i) != get(b, i)]
