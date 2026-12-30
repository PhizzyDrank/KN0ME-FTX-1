#!/usr/bin/env python3
"""Compile the KN0ME DISPLAY payload (patches/kn0me/display/src) and write
patches/kn0me/display/020_icom_meters.json: a hook over the stock meter
routine plus the payload, written into an erased (0xFF) hole of SQ9PD V5.

  python3 tools/build_display_payload.py [--style yaesu|icom]

--style sets the METER STYLE the radio starts with (default yaesu: the
default build behaves like SQ9PD V5 until the setting is changed)."""
import argparse, json, struct, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'patches/kn0me/display/src'
OUT = ROOT / 'build/payload'
PATCH = ROOT / 'patches/kn0me/display/020_icom_meters.json'
DECODED = ROOT / 'firmware/decoded/display_sq9pd_v5.bin'
BASE = 0x60400000
# SQ9PD V5 fills the image tail (0x2C2FBC-0x2D0000) with its own code, so the
# payload lives in the largest erased run of the block V5 reclaimed at
# 0x290CFE: 0x29DB08-0x2B435C is 0xFF in the image, and nothing reads or
# writes it at runtime (emulator watch over menus, layouts, scope, TX).
TAIL = 0x29DB10                     # 16-byte aligned start inside the hole
LIMIT = 0x2ADE00                    # the hole runs to 0x2B435C; its top holds tools/dev/make_freq_colors.py's tables
MORE = {'.more1': (0x2CB6A0, 0x2CF800),        # erased in V5's tail; scope.c's code from here to 0x2CFFF8 (make_freq_colors.py)
        '.more2': (0x2AF300, 0x2B1000),        # erased, between the D-COLOR tables and the caption row's letters (060)
        '.more4': (0x2C9370, 0x2C99F8),        # erased, between two of SQ9PD's functions; nothing refers to it
        '.more5': (0x12C658, 0x12F148),        # not erased: the pixels of FUNC's old PAGE tile, shown by nobody (redesign_finish.py, SAME)
        '.light': (0x1F46E0, 0x2106A0),       # not erased: the pixels of Yaesu's D-COLOR tiles, shown by nobody (light.c)
        '.more3': (0xD2BB0, 0xD8DF0)}          # not erased: Yaesu's logo, 25 KB of runs and pixels, his start-up and saver draw ours now (splash.c)
HOOK = 0x61B64
HOOK_OLD = bytes.fromhex('f84f2de9' '0060a0e1')     # push {r3-r11,lr}; mov r6, r0
TOUCH = 0x43E28                                     # touch-down entry (x, y)
TOUCH_OLD = bytes.fromhex('f0402de9' '0050a0e1')    # push {r4-r7,lr}; mov r5, r0
ART = 0x61F00                                       # dial art: push {r4-r9,lr}; mov r6, r0
ART_OLD = bytes.fromhex('f0432de9' '0060a0e1')
VOLROW = 0x61E20                                    # VOL row: push {r4-r10,lr}; mov r7, r0
VOLROW_OLD = bytes.fromhex('f0472de9' '0070a0e1')
CLEAR = 0x62504                                     # rect clear: push {r4-r8,lr}; lsl r7, r3, #1
CLEAR_OLD = bytes.fromhex('f0412de9' '8370a0e1')
SEND = 0x232E0                                      # report touch to MAIN: push {r4-r10,lr}; mov r4, r1
SEND_OLD = bytes.fromhex('f0472de9' '0140a0e1')
CLOCK = 0x40E6A                                     # SQ9PD clock (Thumb), dead after this
CLOCK_END = 0x40F88                                 # V5 epilogue: add sp,#0x14; pop {r4-r11,pc}
# BCLO and DNR boxes, in the stock box painter
BOX_CHANGED, BOX_CHANGED_OLD = 0x3E9B8, bytes.fromhex('14009de5' 'eb10dae5')   # ldr r0, [sp, #20]; ldrb r1, [r10, #235]
BOX, BOX_OLD = 0x3EA44, bytes.fromhex('020054e3' '0200001a')                   # cmp r4, #2; bne
# band strip and tag: bl 0x62504, the scope caption row's first clear
BANDS, BANDS_OLD = 0x25360, bytes.fromhex('67f400eb')
# the numbers under the scope's scale line: where they go (bl 0x2CA4C0), and a frequency's x (mov r5, r2)
SCALE, SCALE_OLD = 0x2CA178, bytes.fromhex('d00000eb')
FREQ_X, FREQ_X_OLD = 0x3D1F4, bytes.fromhex('0250a0e1')
# ... and their clear (bl 0x62504): where we moved them, the spots take the room and neither happens
NUMCLEAR, NUMCLEAR_OLD = 0x3D348, bytes.fromhex('6d9400eb')
# the spot table and lettering (section .spots): blank top of the hole, above the D-COLOR tables
SPOTS, SPOTS_END = 0x2B2000, 0x2B306C               # above it: HOME's and MT's panels (tools/redesign_finish.py PANEL_HOME)
# CB key on the BAND screen: its painter (mov r1, #3), and the touch code's key table and count
CB_DRAW, CB_DRAW_OLD = 0x3BCDC, bytes.fromhex('0310a0e3')
CB_KEYS, CB_KEYS_OLD = 0xC6D2C, bytes.fromhex('0cd94d60')
CB_COUNT, CB_COUNT_OLD, CB_COUNT_NEW = 0xC6CD4, bytes.fromhex('1030a0e3'), bytes.fromhex('1130a0e3')
# MODE screen: Yaesu counts 33 entries in a table of 20, so its search runs on into other tables (dead soft keys)
MODE_COUNT, MODE_COUNT_OLD, MODE_COUNT_NEW = 0xC6BD4, bytes.fromhex('2130a0e3'), bytes.fromhex('1430a0e3')
CC = 'arm-none-eabi-'


def sh(*cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f'{" ".join(cmd)}\n{r.stdout}{r.stderr}')
    return r.stdout


def thumb_bl(at, to):
    off = to - (at + 4)
    assert -(1 << 24) <= off < (1 << 24) and off % 2 == 0
    s = 1 if off < 0 else 0
    off &= (1 << 25) - 1
    i1, i2 = (off >> 23) & 1, (off >> 22) & 1
    j1, j2 = (1 - i1) ^ s, (1 - i2) ^ s
    hi = 0xF000 | (s << 10) | ((off >> 12) & 0x3FF)
    lo = 0xD000 | (j1 << 13) | (j2 << 11) | ((off >> 1) & 0x7FF)
    return struct.pack('<HH', hi, lo)


def arm_b(at, to, cond=0xE, link=False):
    off = (to - (at + 8)) >> 2
    assert -(1 << 23) <= off < (1 << 23) and to % 4 == 0
    return struct.pack('<I', (cond << 28) | (0x0B000000 if link else 0x0A000000) | (off & 0xFFFFFF))


def thumb_b(at, to):                 # 16-bit B (T2), +-2 KB
    off = to - (at + 4)
    assert -2048 <= off < 2048 and off % 2 == 0
    return struct.pack('<H', 0xE000 | ((off >> 1) & 0x7FF))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--style', choices=('yaesu', 'icom'), default='yaesu')
    ap.add_argument('--probe', action='store_true', help='a test build: the decoder line shows level, syncs, voice frames and mute')
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    img = DECODED.read_bytes()
    assert img[HOOK:HOOK + 8] == HOOK_OLD, 'stock meter routine not where expected'
    assert img[TAIL - 8:LIMIT] == b'\xff' * (LIMIT - TAIL + 8), 'payload hole is not erased in this base'
    flags = ['-mcpu=cortex-a9', '-mthumb', '-mfloat-abi=soft', '-Os', '-ffreestanding', '-mno-unaligned-access',      # words to strongly ordered memory: an unaligned one faults on the radio only
            
             '-fno-zero-initialized-in-bss', '-fno-common', '-ffunction-sections', '-Wall', '-Werror',
             f'-DKN0ME_DEFAULT_STYLE={1 if a.style == "icom" else 0}']
    if a.probe: flags.append('-DDV_PROBE')
    objs = []
    for src in sorted(SRC.glob('*.c')) + sorted(SRC.glob('*.S')):
        o = OUT / (src.stem + '.o')
        sh(CC + 'gcc', *flags, '-c', str(src), '-o', str(o))
        objs.append(str(o))
    elf = OUT / 'payload.elf'
    sh(CC + 'gcc', *flags, '-nostdlib', '-T', str(SRC / 'payload.ld'), *objs, '-lgcc',
       '-Wl,--gc-sections', '-Wl,-e,chaotic_meter_hook', '-Wl,-u,chaotic_topbar', '-Wl,-u,chaotic_touch_hook', '-Wl,-u,chaotic_send_hook', '-Wl,-u,chaotic_art_hook', '-Wl,-u,chaotic_vol_hook', '-Wl,-u,chaotic_clear_hook', '-Wl,-u,chaotic_band_keys', '-Wl,-u,chaotic_link_send', '-o', str(elf))
    sh(CC + 'objcopy', '-O', 'binary', '-j', '.payload', str(elf), str(OUT / 'payload.bin'))
    blob = (OUT / 'payload.bin').read_bytes()
    syms = {}
    for line in sh(CC + 'nm', str(elf)).splitlines():
        p = line.split()
        if len(p) == 3: syms[p[2]] = int(p[0], 16)
    for line in sh(CC + 'readelf', '-sW', str(elf)).splitlines():     # nm hides the Thumb bit
        p = line.split()
        if len(p) == 8 and p[3] == 'FUNC': syms[p[7]] = int(p[1], 16)
    entry = syms['chaotic_meter_hook']
    assert entry == BASE + TAIL + 4, hex(entry)          # after the word freq/tag.c reads (hook.S)
    assert TAIL + len(blob) <= LIMIT, f'payload too big: {len(blob)} bytes'
    hook_new = bytes.fromhex('04f01fe5') + struct.pack('<I', entry)   # ldr pc,[pc,#-4]; .word entry
    touch_new = bytes.fromhex('04f01fe5') + struct.pack('<I', syms['chaotic_touch_hook'])
    assert img[TOUCH:TOUCH + 8] == TOUCH_OLD
    assert img[ART:ART + 8] == ART_OLD and img[VOLROW:VOLROW + 8] == VOLROW_OLD
    assert img[CLEAR:CLEAR + 8] == CLEAR_OLD, img[CLEAR:CLEAR + 8].hex()
    ldr_pc = lambda sym: bytes.fromhex('04f01fe5') + struct.pack('<I', syms[sym])
    assert img[SEND:SEND + 8] == SEND_OLD, img[SEND:SEND + 8].hex()
    send_old, send_new = SEND_OLD, ldr_pc('chaotic_send_hook')
    for off, old in ((BOX_CHANGED, BOX_CHANGED_OLD), (BOX, BOX_OLD), (BANDS, BANDS_OLD), (SCALE, SCALE_OLD), (FREQ_X, FREQ_X_OLD), (NUMCLEAR, NUMCLEAR_OLD),
                     (CB_DRAW, CB_DRAW_OLD), (CB_KEYS, CB_KEYS_OLD), (CB_COUNT, CB_COUNT_OLD), (MODE_COUNT, MODE_COUNT_OLD)):
        assert img[off:off + len(old)] == old, hex(off)
    # a build may leave the bands out (no room)
    bands = [['0x%X' % at, old.hex(), arm_b(BASE + at, syms[to], link=True).hex()] for at, old, to in
             ((BANDS, BANDS_OLD, 'chaotic_bands_hook'), (SCALE, SCALE_OLD, 'chaotic_scale_hook'), (FREQ_X, FREQ_X_OLD, 'chaotic_freq_hook'), (NUMCLEAR, NUMCLEAR_OLD, 'chaotic_nonum_hook'))] \
        if 'chaotic_bands_hook' in syms else []
    spots = []
    if 'chaotic_nonum_hook' in syms:
        sh(CC + 'objcopy', '-O', 'binary', '-j', '.spots', str(elf), str(OUT / 'spots.bin'))
        tab = (OUT / 'spots.bin').read_bytes()
        assert SPOTS + len(tab) <= SPOTS_END and img[SPOTS:SPOTS + len(tab)] == b'\xff' * len(tab), 'spot tables: no room'
        spots = [['0x%X' % SPOTS, 'ff' * len(tab), tab.hex()]]
    # read-only data in two more erased spans of V5 (payload.ld): MORE1 in V5's old tail, MORE2 beside the D-COLOR tables
    for sec, (at, end) in MORE.items():
        sh(CC + 'objcopy', '-O', 'binary', '-j', sec, str(elf), str(OUT / (sec[1:] + '.bin')))
        data = (OUT / (sec[1:] + '.bin')).read_bytes() if (OUT / (sec[1:] + '.bin')).exists() else b''
        vma = [int(l.split()[3], 16) for l in sh(CC + 'objdump', '-h', str(elf)).splitlines() if len(l.split()) > 3 and l.split()[1] == sec]
        assert not data or vma == [BASE + at], f'{sec}: linked at {vma}, written at 0x{BASE + at:X}'     # an alignment can move it
        if sec in ('.more3', '.more5', '.light'):
            if sec == '.more3': assert struct.unpack_from('<HHIII', img, 0xD8E88) == (486, 56, 353, BASE + 0xD2BAA, BASE + 0xD312E), 'the logo is not there'
            elif sec == '.more5': assert struct.unpack_from('<HHIII', img, 0xD97A4) == (110, 50, 5, BASE + 0x12C656, BASE + 0x12C66A), 'the PAGE tile is not there'
            assert at + len(data) <= end, f'{sec}: no room'
            spots.append(['0x%X' % at, img[at:end].hex(), data.hex() + 'ff' * (end - at - len(data))])
        else:
            assert at + len(data) <= end and img[at:at + len(data)] == b'\xff' * len(data), f'{sec}: no room'
            if data: spots.append(['0x%X' % at, 'ff' * len(data), data.hex()])
        print(f'{sec}: {len(data)} B at 0x{at:X} ({end - at - len(data)} B left)')
    import redesign                                  # the UI redesign's runs outside the payload (tools/redesign.py)
    rd = [['0x%X' % at, old.hex(), new.hex()] for at, old, new in redesign.runs(img, syms)]
    # clock -> mov r0, r4 (the bar's framebuffer); bl chaotic_topbar; b epilogue
    topbar = syms['chaotic_topbar'] & ~1             # Thumb; BL from Thumb wants the even address
    assert img[CLOCK:CLOCK + 2] == bytes.fromhex('4f49')        # V5: ldr r1, [pc, #0x13c]
    assert img[CLOCK_END:CLOCK_END + 6] == bytes.fromhex('05b0bde8f08f')
    clock_new = bytes.fromhex('2046') + thumb_bl(BASE + CLOCK + 2, topbar) \
        + thumb_b(BASE + CLOCK + 6, BASE + CLOCK_END)
    patch = {
        'name': 'ICOM-style meters in three looks, meter long-press switch, VD/ID/TEMP in the top bar, BCLO and DNR boxes, band strip and tag, CB key',
        'description': 'For SQ9PD V5. Hook over the stock needle meter routine (0x61B64), SQ9PD\'s top-bar clock (0x40E6A) '
                       'replaced by VD/ID/TEMP, the touch-down entry (0x43E28) and touch report to MAIN (0x232E0) for '
                       'meter taps (tap: peak mode in ICOM style; long press: the next of needle and looks), the dial art '
                       '(0x61F00) and VOL row (0x61E20) for ICOM style, the rectangle clear (0x62504) to notice '
                       'stock erasures over KN0ME drawings (they are drawn only when they change), the box painter (0x3E9B8, 0x3EA44) for BCLO and DNR in FM, '
                       'the scope caption row (0x25360) for the band strip and tag, the scale numbers\' clear (0x3D348) for the spots under it, the BAND screen (0x3BCDC, 0xC6CD4, 0xC6D2C) for the CB key, the MODE screen\'s key count (0xC6BD4), and the payload from '
                       'patches/kn0me/display/src, written at image offset 0x29DB10 (RAM 0x6069DB10) '
                       'into an erased hole of SQ9PD V5\'s reclaimed block. '
                       f'Built by tools/build_display_payload.py --style {a.style}. '
                       f'Style flag chaotic_meter_style at 0x{syms["chaotic_meter_style"]:08X}.',
        'runs': [['0x%X' % HOOK, HOOK_OLD.hex(), hook_new.hex()],
                 ['0x%X' % CLOCK, img[CLOCK:CLOCK + len(clock_new)].hex(), clock_new.hex()],
                 ['0x%X' % TOUCH, TOUCH_OLD.hex(), touch_new.hex()],
                 ['0x%X' % SEND, send_old.hex(), send_new.hex()],
                 ['0x%X' % ART, ART_OLD.hex(), ldr_pc('chaotic_art_hook').hex()],
                 ['0x%X' % VOLROW, VOLROW_OLD.hex(), ldr_pc('chaotic_vol_hook').hex()],
                 ['0x%X' % CLEAR, CLEAR_OLD.hex(), ldr_pc('chaotic_clear_hook').hex()],
                 ['0x%X' % BOX_CHANGED, BOX_CHANGED_OLD.hex(), ldr_pc('chaotic_fm_box_changed_hook').hex()],
                 ['0x%X' % BOX, BOX_OLD.hex(), ldr_pc('chaotic_fm_box_hook').hex()],
                 *bands,
                 ['0x%X' % CB_DRAW, CB_DRAW_OLD.hex(), arm_b(BASE + CB_DRAW, syms['chaotic_cb_hook'], link=True).hex()],
                 ['0x%X' % CB_KEYS, CB_KEYS_OLD.hex(), struct.pack('<I', syms['chaotic_band_keys']).hex()],
                 ['0x%X' % CB_COUNT, CB_COUNT_OLD.hex(), CB_COUNT_NEW.hex()],
                 ['0x%X' % MODE_COUNT, MODE_COUNT_OLD.hex(), MODE_COUNT_NEW.hex()],
                 ['0x%X' % TAIL, img[TAIL:TAIL + len(blob)].hex(), blob.hex()],
                 *spots, *rd],
        'symbols': {k: '0x%08X' % v for k, v in syms.items() if k.startswith('chaotic_')},
    }
    PATCH.write_text(json.dumps(patch, indent=1) + '\n')
    print(f'payload {len(blob)} bytes at 0x{BASE + TAIL:08X}; {LIMIT - TAIL - len(blob)} bytes of the hole left')
    print('wrote', PATCH.relative_to(ROOT))


if __name__ == '__main__':
    main()
