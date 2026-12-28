"""Build MAIN->panel radio-state frames (cmd 0x20) from named fields.

Every offset here was found in the emulator by flipping one byte at a time
and watching what the stock firmware draws .  Offsets index the 314-byte data field (after the cmd
byte).  "VFO block" k = 0 (main) / 1 (sub) starts at 0xA2 + 76*k.
"""
import json
from pathlib import Path

MODES = ["LSB", "USB", "CW-L", "CW-U", "AM", "AM-N", "FM", "FM-N", "DATA-L",
         "DATA-U", "DATA-FM", "D-FM-N", "RTTY-L", "RTTY-U", "PSK"]
SOFTKEY_FUNCS = {int(k): v for k, v in json.loads(
    (Path(__file__).with_name("softkey_functions.json")).read_text()).items()}
FUNC_ID = {v: k for k, v in sorted(SOFTKEY_FUNCS.items(), reverse=True)}

SIZE_20 = 314
VFO = 0xA2           # block base, stride 76
STRIDE = 76

# header flags: (offset, bit) -> what lights up (screen region)
FLAGS = {
    "warning":    (0x19, 0x01),   # yellow triangle, top-left
    "rec":        (0x1A, 0x10),   # REC (red), top bar
    "vox":        (0x1A, 0x80),   # VOX, top bar
    "sd":         (0x1B, 0x10),   # SD card icon, top right
    "atas":       (0x22, 0x10),   # ATAS (red), top bar
    "proc":       (0x21, 0x10),   # PROC under ATT row
    "dnr":        (0xC7, 0x80),   # DNR tag above the meter (main VFO block)
    "clar_rx":    (0xC4, 0x01),   # CLAR RX + offset readout
    "vfo_tag":    (0xA3, 0x01),   # blue "VFO" tag, top-left
    "dots":       (0xA6, 0x80),   # 14.074.000 decimal points
    "amp":        (0xEA, 0x80),   # AMP replaces IPO in the ATT row
}


def bcd_freq(hz):
    s = f"{int(hz):010d}"
    return bytes(int(s[i:i + 2], 16) for i in range(0, 10, 2))


def state_frame(*, freq_a=14_074_000, freq_b=7_074_000, mode_a="USB", mode_b="LSB",
                mem_ch=None, softkeys=None, softkey_values=None, selected_key=None,
                flags=(), layout=0, dual=False):
    d = bytearray(SIZE_20)
    d[0] = layout
    for k, (f, m) in enumerate(((freq_a, mode_a), (freq_b, mode_b))):
        base = VFO + STRIDE * k
        d[base] = MODES.index(m) if isinstance(m, str) else m
        d[base + 5:base + 10] = bcd_freq(f)
    if mem_ch is not None:
        d[0xA4:0xA6] = int(mem_ch).to_bytes(2, "big")
    for k, fn in enumerate(softkeys or []):
        d[0x25 + 14 * k] = FUNC_ID.get(fn, fn) if isinstance(fn, str) else fn
    for k, txt in enumerate(softkey_values or []):
        if txt:
            raw = txt.encode("ascii")[:12]
            d[0x26 + 14 * k:0x26 + 14 * k + len(raw)] = raw
    if selected_key is not None:
        d[0x23] = selected_key + 1
    for name in flags:
        off, bit = FLAGS[name]
        d[off] |= bit
    return bytes(d)
