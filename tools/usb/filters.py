"""The tunable receive filters' calibration: twelve bytes of the radio's own, read only.

Nothing here writes, and radio_usb's image, the backups and "Write to the radio" start at 273, far behind them."""
FIRST, COUNT = 21, 12                                             # in the EEPROM's header; per filter: middle, low, high
TOP, VOLTS = 255, 5.0                                             # the converter's highest value here, and its supply
BANDS = (('MAIN', 'VHF', (146.02, 108.02, 173.98)), ('SUB', 'VHF', (146.02, 108.02, 173.98)),
         ('MAIN', 'UHF', (440.02, 400.02, 469.98)), ('SUB', 'UHF', (440.02, 400.02, 469.98)))


def volts(n):
    return round(n * 4 / 1024 * VOLTS, 2)


def table(raw):
    """What the page shows: each filter's points, the room above its highest, and where its line meets the top."""
    out = []
    for k, (rx, band, (fm, fl, fh)) in enumerate(BANDS):
        mid, low, high = raw[3 * k:3 * k + 3]
        good = 0 < low < mid < high                               # more voltage, higher filter: anything else is no calibration
        out.append({'rx': rx, 'band': band, 'points': [{'mhz': f, 'n': n, 'volts': volts(n)} for f, n in ((fl, low), (fm, mid), (fh, high))],
                    'good': good, 'left': TOP - high, 'leftVolts': round(volts(TOP) - volts(high), 2),
                    'top': round(fh + (TOP - high) * (fh - fm) / (high - mid)) if good else None})
    return out


def read(link):
    a, b = (link.block(FIRST, n=COUNT) for _ in range(2))
    if a != b:
        raise ValueError('two readings differ')
    return table(a)
