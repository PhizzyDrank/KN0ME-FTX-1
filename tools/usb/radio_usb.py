"""Read and load an FTX-1's memories and settings over USB.

MAIN has Yaesu's own clone commands: `A0R` / `A0W` move blocks of up to 1 KB of its settings EEPROM, `PS9;` restarts
the radio without the usual save (a normal power-off writes MAIN's RAM over what was loaded).  No mod is needed.
An "image" below is the EEPROM from 0 to END, with 0xFF where it was not read."""
import base64, csv, glob, hashlib, io, json, os, re, select, termios, time, fcntl, struct

START, END, WRITE_END = 273, 129011, 126697                     # MAIN reads up to END, writes only to WRITE_END
BLOCK = 1024
CHANNELS, REC, COUNT = 28886, 89, 1099                          # records of channels 1-999 and P-01L to P-50U; then 5 MHz
PARTS = {'memories': ((8313, 10877), (CHANNELS, WRITE_END)),    # lists, groups, current channels, QMB; all records
         'settings': ((START, 8313), (10877, CHANNELS))}
EXISTS, MAP2, MAP3, ALL = 8317, 8458, 8599, 8881                # one bit per channel
GROUPS = (8881, 9022, 9163, 9304, 9445, 9586, 10291)            # ALL, HF, 50, AIR, 144, 430, one more
HF = ((1800000, 2000000), (3500000, 4000000), (5000000, 5500000), (7000000, 7500000), (10000000, 10500000),
      (14000000, 14500000), (18000000, 18500000), (21000000, 21500000), (24500000, 25000000), (28000000, 30000000))
BANDS = [(9022, *b) for b in HF] + [(9163, 50000000, 54000000), (9304, 118000000, 137000000),
                                    (9445, 137000000, 174000001), (9586, 400000000, 470000001)]
VALID = ((30000, 174000001), (400000000, 470000001))
# a new channel, as MAIN's own routine 0xFFED36A5 makes it, with the shift at simplex
NEW = bytes.fromhex('2000400000' '04009600960bb80000' '040096009601f40000' '040096009601f40000' '04009600960c800000'
                    '100096009604000000' '00' '0c00' '0000' '00000000' + '0020' * 12 + '000000000000')
MODES = {0: 'LSB', 1: 'USB', 2: 'CW-L', 3: 'CW-U', 4: 'AM', 5: 'AM-N', 6: 'FM', 7: 'FM-N', 8: 'DATA-L', 9: 'DATA-U',
         10: 'DATA-FM', 11: 'DATA-FM-N', 12: 'RTTY-L', 13: 'RTTY-U', 14: 'PSK', 16: 'AMS', 17: 'C4FM-DN', 18: 'C4FM-VW'}
ALIAS = {'NFM': 'FM-N', 'NAM': 'AM-N', 'CW': 'CW-U', 'CWR': 'CW-L', 'RTTY': 'RTTY-L', 'RTTYR': 'RTTY-U', 'DN': 'C4FM-DN',
         'C4FM': 'C4FM-DN', 'YSF': 'C4FM-DN', 'VW': 'C4FM-VW', 'DIG': 'DATA-U'}
SHIFT = {0: '-', 1: '', 2: '+', 3: 'auto'}
TONE = {0: '', 1: 'Tone', 2: 'TSQL', 3: 'DTCS', 4: 'PR'}
CTCSS = [float(t) for t in '''67.0 69.3 71.9 74.4 77.0 79.7 82.5 85.4 88.5 91.5 94.8 97.4 100.0 103.5 107.2 110.9 114.8
118.8 123.0 127.3 131.8 136.5 141.3 146.2 151.4 156.7 159.8 162.2 165.5 167.9 171.3 173.8 177.3 179.9 183.5 186.2 189.9
192.8 196.6 199.5 203.5 206.5 210.7 218.1 225.7 229.1 233.6 241.8 250.3 254.1'''.split()]
DCS = [int(c) for c in '''23 25 26 31 32 36 43 47 51 53 54 65 71 72 73 74 114 115 116 122 125 131 132 134 143 145 152 155
156 162 165 172 174 205 212 223 225 226 243 244 245 246 251 252 255 261 263 265 266 271 274 306 311 315 325 331 332 343
346 351 356 364 365 371 411 412 413 423 431 432 445 446 452 454 455 462 464 465 466 503 506 516 523 526 532 546 565 606
612 624 627 631 632 654 662 664 703 712 723 731 732 734 743 754'''.split()]
COLUMNS = ['Location', 'Name', 'Frequency', 'Duplex', 'Tone', 'rToneFreq', 'cToneFreq', 'DtcsCode', 'Mode']


class Trouble(Exception):
    """Something to tell the user, in their words."""


# ---- the wire ----
class Serial:
    def __init__(self, path, baud):
        self.fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        try:
            # RTS and DTR can key the transmitter (RPTT SELECT): down at once, and not raised again on close
            fcntl.ioctl(self.fd, termios.TIOCMBIC, struct.pack('i', termios.TIOCM_RTS | termios.TIOCM_DTR))
        except OSError:
            pass                                                  # a pseudo terminal has none
        try:
            a = termios.tcgetattr(self.fd)
            a[0] = a[1] = a[3] = 0
            a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL   # 8N1, no flow control, no hang-up on close
            a[4] = a[5] = getattr(termios, f'B{baud}')
            a[6][termios.VMIN] = a[6][termios.VTIME] = 0
            termios.tcsetattr(self.fd, termios.TCSANOW, a)
            termios.tcflush(self.fd, termios.TCIOFLUSH)
        except Exception:
            os.close(self.fd)
            raise

    def write(self, data):
        while data:
            if not select.select([], [self.fd], [], 5)[1]:
                raise Trouble('The USB port takes no data.')
            data = data[os.write(self.fd, data):]

    def read(self, wait):
        """What has come in, waiting up to `wait` seconds for the first byte."""
        if not select.select([self.fd], [], [], wait)[0]:
            return b''
        got = os.read(self.fd, 4096)
        if not got:
            raise OSError('port gone')
        return got

    def close(self):
        try:
            os.close(self.fd)
        except OSError:
            pass


def ports():
    """USB serial ports.  The FTX-1 shows two, its CAT-1 first; the name of Yaesu's WIRES-X interface is usbmodem…"""
    return sorted(p for p in glob.glob('/dev/cu.*') if any(k in p.lower() for k in ('usbserial', 'slab', 'wch')))


def scramble(data, key):
    return bytes(b + key & 255 for b in data)


def sealed(head):
    return head + bytes([sum(head) & 255]) + b';'


class Link:
    """The radio at the other end of `wire` (read, write, close)."""
    WAIT = 5                                                      # a block at 4800 baud takes 2.2 s each way
    PAUSE = 3.2                                                   # longer than any CAT TIME OUT TIMER setting

    def __init__(self, wire):
        self.wire = wire

    def drain(self):
        while self.wire.read(0):
            pass

    def ask(self, text, wait=0.6):
        """A plain CAT question: its answer without the ';', or None."""
        self.drain()
        self.wire.write(text.encode())
        got, end = b'', time.monotonic() + wait
        while time.monotonic() < end:
            got += self.wire.read(max(0, end - time.monotonic()))
            for part in got.split(b';')[:-1]:
                if part.startswith(text[:2].encode()):
                    return part.decode('latin1')
        return None

    def tell(self, text, wait=0.03):
        """A command that sets something: None, or "?" when the radio refuses it."""
        self.drain()
        self.wire.write(text.encode())
        return '?' if b'?;' in self.wire.read(wait) else None

    def clone(self, frame, head, size, wait):
        """Send a clone command; its answer: `size` bytes starting with `head`, or None."""
        self.drain()
        self.wire.write(frame)
        got, end = b'', time.monotonic() + wait
        while time.monotonic() < end:
            got += self.wire.read(max(0, end - time.monotonic()))
            at = got.find(head)
            while at >= 0 and len(got) - at >= size:              # other answers can stand before it
                f = got[at:at + size]
                if f[-1:] == b';' and f[-2] == sum(f[:-2]) & 255:
                    return f
                at = got.find(head, at + 1)
            if b'?;' in got and len(got) < size:
                return None
        return None

    def block(self, addr, data=None, n=BLOCK):
        """Read `n` bytes of the EEPROM, or write `data` there."""
        key = 0x5A
        where = addr.to_bytes(3, 'big') + (n if data is None else len(data)).to_bytes(2, 'big')
        if data is None:
            frame, head, size = b'A0R' + bytes([key]) + scramble(where, key), b'A0R', 1035
        else:
            frame, head, size = b'A0W' + bytes([key]) + scramble(where + data.ljust(BLOCK, b'\0'), key), b'A0W', 7
        for attempt in range(3):
            if attempt:
                time.sleep(self.PAUSE)                            # MAIN forgets a half-received command
            f = self.clone(sealed(frame), head, size, self.WAIT)
            if f is None:
                continue
            if data is not None:
                if f[4] == (f[3] + 6) & 255:
                    return
                continue
            plain = scramble(f[4:1033], -f[3])
            if plain[:5] == where:
                return plain[5:5 + n]
        raise Trouble(f'The radio stopped answering ({"writing" if data is not None else "reading"} at {addr}).')

    def version(self):
        v = self.ask('VE0;')
        return v[3:] if v else '?'

    def image(self, progress=lambda done, all_: None):
        img = bytearray(b'\xff' * END)
        for a in range(START, END, BLOCK):
            n = min(BLOCK, END - a)
            img[a:a + n] = self.block(a, n=n)
            progress(a + n - START, END - START)
        if len(set(img[START:CHANNELS])) < 4:
            raise Trouble('The radio answered, but its memory reads empty.')
        return bytes(img)


def connect(path, bauds=(38400, 115200, 19200, 9600, 4800)):
    """A Link to the FTX-1 on that port, whatever its CAT RATE."""
    for baud in bauds:
        try:
            wire = Serial(path, baud)
        except OSError as e:
            raise Trouble(f'Can\'t open {path}: {e.strerror}. Is another program using it?') from e
        link = Link(wire)
        try:
            wire.write(b';')
            for _ in range(2):
                if link.ask('ID;') == 'ID0840':
                    link.path, link.baud = path, baud
                    return link
        except OSError:
            pass
        wire.close()
    raise Trouble('No FTX-1 answers on this port. Is the radio on, and is this one of its two ports?')


# ---- files ----
def pack(img, main):
    body = img[START:END]
    return json.dumps({'format': 'ftx1-usb-backup', 'v': 1, 'made': time.strftime('%Y-%m-%d %H:%M'), 'main': main,
                       'start': START, 'sha256': hashlib.sha256(body).hexdigest(),
                       'data': base64.b64encode(body).decode()}, indent=1).encode()


def unpack(raw):
    """(image, what the file says about itself)"""
    try:
        d = json.loads(raw)
        body = base64.b64decode(d['data'], validate=True)
        good = (d['format'], d['v'], d['start'], len(body)) == ('ftx1-usb-backup', 1, START, END - START) \
            and hashlib.sha256(body).hexdigest() == d['sha256']
    except Exception:
        good = False
    if not good:
        raise Trouble('This is not an FTX-1 USB backup, or it is damaged.')
    return b'\xff' * START + body, {k: str(d.get(k, '?')) for k in ('made', 'main')}


# ---- channels ----
def bit(img, table, ch):
    return img[table + (ch - 1 >> 3)] >> (ch - 1 & 7) & 1


def setbit(img, table, ch, on):
    a, m = table + (ch - 1 >> 3), 1 << (ch - 1 & 7)
    img[a] = img[a] | m if on else img[a] & ~m


def record(img, ch):
    a = CHANNELS + REC * (ch - 1)
    return bytes(img[a:a + REC])


def label(ch):
    return str(ch) if ch <= 999 else f'P-{(ch - 998) // 2:02d}{"LU"[ch & 1]}'


def number(text):
    """The channel a Location names ("12", "P-01L"), or None."""
    text = text.strip().upper()
    if text.isdigit() and text.isascii():
        return int(text) if 1 <= int(text) <= 999 else None
    m = re.fullmatch(r'P-?(\d\d?)([LU])', text)
    return 998 + 2 * int(m[1]) + (m[2] == 'U') if m and 1 <= int(m[1]) <= 50 else None


def row(rec, ch):
    """A channel as a line of the CSV file."""
    name = ''.join(chr(c) if 32 <= c < 127 else '?' for c in struct.unpack('>12H', rec[59:83])).rstrip()
    tone = CTCSS[rec[51]] if rec[51] < len(CTCSS) else CTCSS[12]
    return {'Location': label(ch), 'Name': name, 'Frequency': f'{int.from_bytes(rec[55:59], "big") / 1e6:.6f}',
            'Duplex': SHIFT[rec[2] >> 6], 'Tone': TONE.get(rec[3] & 7, '?'), 'rToneFreq': f'{tone:.1f}',
            'cToneFreq': f'{tone:.1f}', 'DtcsCode': f'{DCS[rec[52]] if rec[52] < len(DCS) else 23:03d}',
            'Mode': MODES.get(rec[0] & 31, '?')}


def channels(img):
    return [row(record(img, ch), ch) for ch in range(1, COUNT + 1)
            if bit(img, EXISTS, ch) and any(record(img, ch)[55:59]) and record(img, ch)[55:59] != b'\xff' * 4]


def to_csv(img):
    out = io.StringIO()
    w = csv.DictWriter(out, COLUMNS, lineterminator='\r\n')
    w.writeheader()
    w.writerows(channels(img))
    return out.getvalue().encode()


def nearest(table, text, what):
    v = float(text)
    if v not in table:
        raise ValueError(f'the radio has no {what} {text}')
    return table.index(v)


def edit(rec, line, have):
    """`rec` with what `line` says; `have` is the line for `rec` as it is, or None for a new channel."""
    # a column the list does not have leaves a channel's field alone
    get = lambda k: (have[k] if line.get(k) is None and have and k in have else line.get(k) or '').strip()
    changed = lambda k: have is None or get(k) != have[k]
    r = bytearray(rec)
    try:
        hz = round(float(get('Frequency')) * 1e6)
    except (ValueError, OverflowError):
        raise ValueError(f'"{get("Frequency")}" is not a frequency in MHz') from None
    if not any(a <= hz < b for a, b in VALID):
        raise ValueError(f'{get("Frequency")} MHz is outside the radio\'s range')
    r[55:59] = hz.to_bytes(4, 'big')
    if changed('Mode'):
        m = get('Mode').upper() or 'FM'
        m = ALIAS.get(m, m)
        if m not in MODES.values():
            raise ValueError(f'the radio has no mode "{get("Mode")}"')
        r[0] = r[0] & ~31 | next(k for k, v in MODES.items() if v == m)
    if changed('Duplex'):
        d = get('Duplex').lower()
        if d not in SHIFT.values():
            raise ValueError(f'a memory channel can\'t hold the shift "{d}"')
        if not (d == '' and have is not None and have['Duplex'] == 'auto'):
            r[2] = r[2] & 63 | next(k for k, v in SHIFT.items() if v == d) << 6
    t = get('Tone')
    if t not in TONE.values() and changed('Tone'):
        raise ValueError(f'a memory channel can\'t hold the tone setting "{t}"')
    if changed('Tone'):
        r[3] = r[3] & ~7 | next(k for k, v in TONE.items() if v == t)
    # the radio keeps one tone for both directions: the column that counts is the one the setting uses
    key = 'cToneFreq' if t == 'TSQL' else 'rToneFreq'
    if t in ('Tone', 'TSQL') and (get(key) or have is None) and (changed(key) or r[51] >= len(CTCSS)):
        r[51] = nearest(CTCSS, get(key) or '100.0', 'CTCSS tone')
    if t == 'DTCS':
        if get('DtcsPolarity') not in ('', 'NN'):
            raise ValueError('reversed DCS is a setting of the radio, not of a channel')
        if changed('DtcsCode'):
            r[52] = nearest(DCS, get('DtcsCode') or '23', 'DCS code')
    if changed('Name'):
        name = ''.join(c for c in get('Name') if 32 <= ord(c) < 127)[:12].ljust(12)
        r[59:83] = struct.pack('>12H', *map(ord, name))
    return bytes(r)


def file_away(out, ch, new=False):
    """The bits of a channel's groups, as MAIN sets them when it stores one (0xFFEB387F)."""
    if new:
        setbit(out, MAP2, ch, 0)
        setbit(out, MAP3, ch, 0)
    hz = int.from_bytes(record(out, ch)[55:59], 'big')
    for t in GROUPS:
        setbit(out, t, ch, t == ALL or any(g == t and a <= hz < b for g, a, b in BANDS))


def take_away(out, ch):
    for t in (EXISTS, MAP2, MAP3, *GROUPS):
        setbit(out, t, ch, 0)


def put(out, ch, line):
    """Put a line of a list into channel `ch` of `out` (a bytearray); one without a frequency takes the channel away.
    ValueError says what the radio can't hold."""
    there = bit(out, EXISTS, ch)
    if 'Frequency' in line and not (line['Frequency'] or '').strip():
        if ch == 1:
            raise ValueError('the radio always keeps channel 1')
        if there:
            take_away(out, ch)
        return
    old = record(out, ch) if there else NEW
    new = edit(old, line, row(old, ch) if there else None)
    a = CHANNELS + REC * (ch - 1)
    out[a:a + REC] = new
    if not there or old[55:59] != new[55:59]:
        file_away(out, ch, not there)
    setbit(out, EXISTS, ch, 1)


def arrange(out, pairs):
    """Give channels new numbers: [(from, to)].  ValueError if one would land on a channel that stays."""
    was, to = [a for a, _ in pairs], [b for _, b in pairs]
    if len(set(was)) != len(was) or len(set(to)) != len(to) or not all(bit(out, EXISTS, a) for a in was):
        raise ValueError('these numbers do not fit together')
    if any(bit(out, EXISTS, b) and b not in was for b in to):
        raise ValueError('that number is taken')
    if 1 in was and 1 not in to:
        raise ValueError('the radio always keeps channel 1')
    tables = (EXISTS, MAP2, MAP3, *GROUPS)
    held = [(record(out, a), [bit(out, t, a) for t in tables]) for a in was]
    for a in was:
        take_away(out, a)
    for b, (rec, bits) in zip(to, held):
        out[CHANNELS + REC * (b - 1):CHANNELS + REC * b] = rec
        for t, v in zip(tables, bits):
            setbit(out, t, b, v)


# ---- repair ----
# Builds before the SD card fix stamped the meter block into every 256 bytes of a memory list saved to the SD card;
# loading that file put the stamps into the radio.
def stamps(img):
    """(addresses, bytes of one stamp)."""
    found = {}
    i = img.find(b'\xc5', 8313)
    while i >= 0:
        sig = img[i:i + 10]
        if img[i + 256:i + 266] == sig and sig[5:] != sig[:5]:
            found.setdefault((sig, i % 256), []).append(i)
        i = img.find(b'\xc5', i + 1)
    if not found:
        return [], b''
    (sig, _), _ = max(found.items(), key=lambda kv: len(kv[1]))
    at = [i for i in range(8313, WRITE_END) if img[i] == 0xC5 and img[i:i + 10] == sig]
    return (at, sig) if len(at) >= 8 else ([], b'')


def usual(hz):
    """The mode index most used at a frequency."""
    name = 'FM' if hz >= 29500000 else 'USB' if hz >= 10000000 else 'LSB'
    return next(k for k, v in MODES.items() if v == name)


def repair(img):
    """(image without the stamps, notes).  Lists and groups are worked out again from the channels that are sound."""
    at, sig = stamps(img)
    if not at:
        return img, []
    # its length: what stands out where a stamp lies in empty, all-FF records
    sizes = [next(n for n in range(10, 60) if img[i + n:i + n + 6] == b'\xff' * 6) for i in at
             if img[i - 8:i] == b'\xff' * 8 and b'\xff' * 6 in img[i + 10:i + 66]]
    size = max(set(sizes), key=sizes.count) if sizes else 38
    out, notes = bytearray(img), []
    bad = set()
    for lane in {(i - at[0]) % 256 for i in at}:                  # some were partly written over since: same steps, same bytes
        base = [i for i in at if (i - at[0]) % 256 == lane]
        for i in range(base[0] % 256, WRITE_END, 256):
            if i < 8313 or (i not in at and not base[0] - 512 <= i <= base[-1] + 512):
                continue
            whole = img[i:i + 10] == sig
            if whole:
                bad.update(range(i, i + size))
            elif img[i + 5:i + 10] == sig[5:]:
                k = i + 5
                while k > i and img[k - 1] == sig[k - 1 - i]:
                    k -= 1
                bad.update(range(k, i + size))
            elif img[i + 1:i + 6] == sig[1:6]:
                bad.update(range(i + 1, i + size))
    plain = NEW[:51] + b'\x0c' + bytes(7) + NEW[59:]           # no tone, no clarifier, no frequency, a blank name
    for k in range(8313, 10432):
        if k in bad:
            out[k] = 0
    for q in range(5):                                            # QMB: five records of the same kind
        a = 10432 + REC * q
        for k in range(a, a + REC):
            if k in bad:
                out[k] = plain[k - a]
        hz = int.from_bytes(out[a + 55:a + 59], 'big')
        if not any(x <= hz < y for x, y in VALID):
            out[a + 55:a + 59] = (29300000).to_bytes(4, 'big')    # the radio's factory QMB
            notes.append(f'QMB {q + 1}: its frequency is lost, now 29.300 MHz.')
    for i in sorted(k for k in bad if 10877 <= k < CHANNELS and k - 1 not in bad):
        ctx = [(i + d, d) for d in (*range(-12, 0), *range(size, size + 12))]
        fit = max(range(REC), key=lambda p: sum(img[k] == plain[(p + d) % REC] for k, d in ctx))
        if sum(img[k] == plain[(fit + d) % REC] for k, d in ctx) >= 18 and fit + size <= 55:
            out[i:i + size] = bytes(plain[fit + d] for d in range(size))
        else:
            notes.append(f'{size} bytes of the radio\'s working state at {i} can\'t be worked out; left as they are.')
            out[i:i + size] = img[i:i + size]
    for ch in range(1, (WRITE_END - CHANNELS) // REC + 1):
        a = CHANNELS + REC * (ch - 1)
        rec, hit = record(img, ch), [k for k in range(a, a + REC) if k in bad]
        hz = int.from_bytes(rec[55:59], 'big')
        sound = any(x <= hz < y for x, y in VALID) and not any(a + 55 <= k < a + 59 for k in hit) and (rec[0] & 31 in MODES or a in hit)
        unsure = ch <= COUNT and EXISTS + (ch - 1) // 8 in bad    # whether it was in use is lost: a sound one is kept
        there = sound and ((a + 3 in hit or rec[3] & 7 in TONE) and (a + 51 in hit or rec[51] < len(CTCSS)) and bool(row(rec, ch)['Name']) if unsure else bit(img, EXISTS, ch) == 1)
        if there and unsure:
            notes.append(f'Channel {label(ch)} may be one you had removed: remove it again if so.')
        if hit:
            for k in hit:
                out[k] = plain[k - a] if sound else 0xFF
            if not sound and rec.count(0xFF) > 60:
                out[a:a + REC] = b'\xff' * REC
            if sound and a in hit:
                out[a] = NEW[0] & 0xE0 | usual(hz)
                if there:
                    notes.append(f'Channel {label(ch)}: its mode is lost, now {MODES[usual(hz)]}.')
            if there and (a + 3 in hit or rec[3] & 7 and (a + 51 in hit or a + 52 in hit)):
                notes.append(f'Channel {label(ch)}: its tone is lost, set it again.')
            if there and a + 2 in hit:
                notes.append(f'Channel {label(ch)}: its repeater shift is lost, set it again.')
            if there and any(a + 59 <= k < a + 83 for k in hit):
                name = row(record(out, ch), ch)['Name']
                notes.append(f'Channel {label(ch)}: part of its name is lost, now "{name}".')
        if ch <= COUNT:
            if there:
                setbit(out, EXISTS, ch, 1)
                file_away(out, ch)
            else:
                take_away(out, ch)
    return bytes(out), [f'{len(at)} damaged places found and cleaned.'] + notes


def from_csv(raw, img):
    """(image with the list loaded into it, notes).  Channels that are not in the list stay as they are."""
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = raw.decode('latin1')
    try:
        sep = csv.Sniffer().sniff(text.split('\n', 1)[0], ',;\t').delimiter
    except csv.Error:
        sep = ','
    reader = csv.DictReader(io.StringIO(text), delimiter=sep)
    heads = [h.strip() for h in reader.fieldnames or []]
    if not {'Location', 'Frequency'} <= set(heads):
        raise Trouble('This list has no Location and Frequency columns. Save a list from the radio to see the format.')
    reader.fieldnames = heads
    out, notes, seen, offsets = bytearray(img), [], set(), 0
    for line in reader:
        line = {k: v for k, v in line.items() if isinstance(v, str) and k}
        where = (line.get('Location') or '').strip()
        if not any((v or '').strip() for v in line.values()):
            continue
        ch = number(where)
        if not ch:
            notes.append(f'Location "{where}": left out, the radio has channels 1 to 999 and P-01L to P-50U.')
            continue
        if ch in seen:
            notes.append(f'Channel {where}: listed twice, the first one counts.')
            continue
        seen.add(ch)
        try:
            put(out, ch, line)
        except ValueError as e:
            notes.append(f'Channel {where}: left as it is, {e}.' if not (line.get('Frequency') or '').strip() else f'Channel {where}: left out, {e}.')
            continue
        if (line.get('Duplex') or '').strip() in ('+', '-'):
            try:
                f, o = float(line['Frequency']), float(line.get('Offset') or 0)
                offsets += bool(o) and o != (5.0 if f > 400 else 0.6 if f > 100 else 1.0 if f > 40 else 0.1)
            except ValueError:
                pass
    if offsets:
        notes.append(f'{offsets} channel(s) with an unusual repeater offset: the radio has one offset per band '
                     '(RADIO SETTING, MODE FM, RPT SHIFT), not one per channel. Check those before transmitting.')
    if not seen:
        raise Trouble('This list has no channels.')
    return bytes(out), notes


# ---- loading ----
def merge(now, wanted, parts):
    """`now` with the chosen parts of `wanted`."""
    out = bytearray(now)
    for p in parts:
        for a, b in PARTS[p]:
            out[a:b] = wanted[a:b]
    return bytes(out)


def patch(now, was, work):
    """`now` with what was edited between `was` and `work`, bit by bit: the lists hold eight channels in a byte."""
    out = bytearray(now)
    for i in range(START, WRITE_END):
        if was[i] != work[i]:
            in_list = EXISTS <= i < 10432
            out[i] = now[i] & ~(was[i] ^ work[i]) | work[i] & (was[i] ^ work[i]) if in_list else work[i]
    return bytes(out)


def spans(now, then):
    """[(address, bytes)]: what has to be written.  A frame is always a whole block long, so changes within one go together."""
    out, a = [], None
    diff = [i for i in range(START, WRITE_END) if now[i] != then[i]] if now != then else []
    for i in diff:
        if a is not None and i - a < BLOCK:
            last = i
            continue
        if a is not None:
            out.append((a, then[a:last + 1]))
        a = last = i
    if a is not None:
        out.append((a, then[a:last + 1]))
    return out


def summary(now, then):
    """What a load would change."""
    a, b = ({r['Location']: (r, record(i, number(r['Location']))) for r in channels(i)} for i in (now, then))
    return {'added': len(b.keys() - a.keys()), 'removed': len(a.keys() - b.keys()),
            'changed': sum(a[k] != b[k] for k in a.keys() & b.keys()), 'channels': len(b),
            'settings': sum(now[i] != then[i] for p, q in PARTS['settings'] for i in range(p, q)),
            'bytes': sum(len(d) for _, d in spans(now, then))}


def load(link, now, then, progress=lambda done, all_: None):
    """Write the differences, read each one back, then restart the radio."""
    todo = spans(now, then)
    for k, (a, data) in enumerate(todo):
        for attempt in range(3):
            link.block(a, data)
            if link.block(a, n=len(data)) == data:
                break
        else:
            raise Trouble(f'The radio did not keep what was written (at {a}).')
        progress(k + 1, len(todo))
    if todo:
        link.wire.write(b'PS9;')                                  # restart, and don't save the old settings over these
