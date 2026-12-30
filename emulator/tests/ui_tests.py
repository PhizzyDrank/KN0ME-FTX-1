"""Screenshot regression tests: scripted input from the boot snapshot,
compared pixel-for-pixel with the reference images in tests/golden/<platform>/.
References are per platform (linux, darwin): text is drawn by the host's
FreeType, which differs between versions by a pixel at glyph edges.

    python emulator/tests/ui_tests.py              # run all
    python emulator/tests/ui_tests.py mode_popup   # run some (by name prefix)
    python emulator/tests/ui_tests.py --bless      # accept current output as reference
    python emulator/tests/ui_tests.py --stock      # stock firmware instead of SQ9PD
    python emulator/tests/ui_tests.py --list
    python emulator/tests/ui_tests.py --strict     # missing reference = failure (build pipeline)
    python emulator/tests/ui_tests.py --display build/display.bin --name kn0me
                                                   # test a built image (own reference set)

On a mismatch it writes tests/out/<shot>_actual.png and <shot>_diff.png
(changed pixels in magenta over a dimmed copy) and exits non-zero.
A test passes only if every one of its shots matches exactly.
"""
import multiprocessing
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from controls import booted, Panel, register  # noqa: E402

import numpy as np                            # noqa: E402
from PIL import Image                         # noqa: E402

BATTERY = ('boot', dict(supply=11.1))         # a scenario's first step: boot on battery (field configuration)
FIXED = dict(S0=170, S1=100, VDD=203, ID=170, TEMP=60, PO=180, SWR=80, ALC=90, COMP=110)      # steady readings
FIELD = dict(FIXED, TEMP=20, VDD=163, PO=139, SWR=20)   # on the battery: 11.1 V, 6 W (its limit there), a good match, cool
FIELD_UNIT = [BATTERY, ('optima', False), ('run', 1500)]   # MAIN notices the SPA-1 is gone after about a second

# Each scenario: list of steps.  ('shot', name) captures the screen.
# Readings held still: with moving ones 8-15 screens differed after every change of timing, were blessed each time, and hid what a
# planted fault did to them.  Moving readings are redraw_equiv.py's, meter_looks.py's and ui_event_stress.py's work.
STILL = {'S0': 150, 'S1': 60, 'VDD': 203, 'ID': 90, 'TEMP': 60}
ON_AIR = {'S0': 150, 'S1': 60, 'VDD': 203, 'ID': 120, 'TEMP': 60, 'PO': 150, 'PO2': 150, 'SWR': 40, 'SWR2': 40, 'ALC': 60, 'COMP': 90}
SCENARIOS = {
    'home': [('run', 300), ('shot', 'home')],
    'mode_popup': [('tap', 750, 45), ('shot', 'mode_popup'),
                   ('tap', 280, 175), ('shot', 'mode_usb')],
    'sub_meter_tap': [('tap', 140, 100), ('run', 1500), ('shot', 'sub_meter_tap')],
    'softkey_rfpower': [('tap', 200, 445), ('shot', 'softkey_rfpower')],
    'page_key': [('key', 'PAGE'), ('shot', 'page_2'), ('key', 'PAGE'), ('shot', 'page_3')],
    'main_sub': [('key', 'MAIN/SUB'), ('shot', 'main_sub_swapped')],
    'dial_up': [('dial', 20), ('shot', 'dial_up_20')],
    'knob1_down': [('knob', 1, -5), ('shot', 'knob1_down_5')],
    'vm_key': [('key', 'V/M'), ('shot', 'vm_memory')],
    'func_menu': [('key', 'FUNC', ), ('shot', 'func_menu')],
    'extension_setting': [('setup_key', 630),
                          ('run', 500), ('shot', 'extension_setting')],
    'signal_meters': [('signals', True, False, STILL), ('run', 1500), ('shot', 'signal_meters')],
    # KN0ME ICOM meters (skipped on images without the payload).  MOX is the
    # FUNC page 1/3 MOX tile; the signal stand-in supplies the TX readings.
    'icom_rx': [('style', 1), ('signals', True, False, STILL), ('run', 1500), ('shot', 'icom_rx')],
    'icom_tx': [('style', 1), ('signals', True, True, ON_AIR), ('cat', 'TX1;'), ('run', 500),     # by CAT: MOX from FUNC leaves the list over the meters
                ('run', 1500), ('shot', 'icom_tx'),                                       # (MAIN takes no FUNC key on the air)
                ('signals', True, True, {**ON_AIR, 'ALC': 170, 'SWR': 140}), ('run', 1000), ('shot', 'icom_tx_alarm')],
    'icom_layouts': [('style', 1), ('signals', True, False, STILL), ('key', 'MAIN/SUB'), ('run', 800), ('shot', 'icom_stacked'),
                     ('key', 'MAIN/SUB'), ('run', 800), ('shot', 'icom_single')],
    # Meter gestures: each long press shows the next picture (needle, LED, ARC, DIGITS, needle; PASSBAND left the
    # cycle with the UI redesign);
    # a short tap on the needle still opens the stock TX meter dialog.
    'meter_long_press': [('signals', True, False, STILL), ('run', 1000),
                         ('tap', 140, 175, 1200), ('run', 800), ('shot', 'long_press_icom'),
                         ('tap', 140, 175, 1200), ('run', 800), ('shot', 'look_arc'),
                         ('tap', 140, 175, 1200), ('run', 800), ('shot', 'look_digits'),
                         ('tap', 140, 175, 1200), ('run', 800), ('shot', 'long_press_yaesu'),
                         ('tap', 140, 175), ('run', 300), ('shot', 'yaesu_tap_dialog')],
    'meter_looks_tx': [('style', 1), ('signals', True, True, FIXED), ('cat', 'TX1;'), ('run', 1500),
                       ('tap', 540, 175, 1200), ('run', 800), ('shot', 'look_arc_tx'),
                       ('tap', 540, 175, 1200), ('run', 800), ('shot', 'look_digits_tx')],
    'icom_peak_tap': [('style', 1), ('signals', True, False, STILL), ('run', 1500),
                      ('tap', 140, 175), ('signals', True, False, {**STILL, 'S0': 190}), ('run', 1000), ('signals', True, False, STILL), ('run', 1200), ('shot', 'icom_peak_hold'),     # amber: hold
                      ('tap', 540, 175), ('run', 600), ('shot', 'icom_peak_off')],      # no tick
    'icom_back_to_yaesu': [('style', 1), ('signals', True, False, STILL), ('run', 800), ('style', 0), ('run', 1500),
                           ('shot', 'icom_back_to_yaesu')],
    # FM transmit shows PO and SWR only; the Id/Vd boxes leave room for the stock tags (TSQ, NB) and for CLAR
    'icom_fm': [('style', 1), ('signals', True, False, FIXED), ('cat', 'FA145500000;MD04;CT02;'), ('run', 1000), ('shot', 'boxes_tsq'),
                ('cat', 'TX1;'), ('run', 1500), ('shot', 'icom_fm_tx')],
    'box_tags': [('style', 0), ('signals', True, False, FIXED), ('func', 0x49, 1), ('knob', 3, -3), ('run', 2600),
                 ('key', 'FUNC', 1500), ('run', 800), ('shot', 'boxes_nb'), ('key', 'V/M'), ('run', 800), ('shot', 'boxes_memory'),
                 ('key', 'V/M'), ('key', 'MAIN/SUB'), ('key', 'MAIN/SUB'), ('key', 'CLAR'), ('run', 800), ('shot', 'boxes_clar_single')],
    # FREQUENCY COLOR: teal, then grey, then the violet gradient: dialog and digits
    'freq_colors': [('style', 0), ('custom', 2), ('run', 300), ('tap', 243, 291), ('run', 700), ('shot', 'freq_teal'),
                    ('custom', 2), ('run', 300), ('tap', 309, 291), ('run', 300),
                    ('custom', 2), ('run', 300), ('shot', 'freq_grey_dialog'),
                    ('tap', 573, 364), ('run', 700), ('shot', 'freq_gradient')],
    'custom_page': [('style', 0), ('custom', None), ('run', 300), ('shot', 'custom_page'), ('custom', 1), ('run', 300), ('shot', 'custom_scope_colors'),
                    ('tap', 735, 415), ('run', 700), ('custom', 21), ('run', 300), ('shot', 'custom_banner')],
    # LOOK and CUSTOMIZE: the page, a dark look, a light one, each with its CUSTOMIZE
    'looks': [('style', 0), ('look', False), ('shot', 'look_page'), ('look', True), ('shot', 'look_customize'),
              ('look', False), ('tap', 100, 396), ('run', 900), ('shot', 'look_page_light'), ('look', True), ('shot', 'look_customize_light'),
              ('key', 'FUNC', 1500), ('run', 5000), ('shot', 'look_teletype')],
    'text_color': [('style', 0), ('custom', 3), ('run', 300), ('tap', 478, 282), ('run', 700), ('key', 'MAIN/SUB'), ('run', 600), ('key', 'MAIN/SUB'),
                   ('run', 800), ('shot', 'text_teal_single'), ('custom', 3), ('run', 300), ('shot', 'text_teal_dialog')],
    # Field configuration: the field unit alone, on its battery from power-up (BATTERY:
    # MAIN decides once, at power-up) and no SPA-1.  The emulator has no pack, so the battery icon shows one level.
    'field_home': [*FIELD_UNIT, ('shot', 'field_home')],
    'field_rx': [*FIELD_UNIT, ('style', 1), ('signals', True, False, FIELD), ('run', 1500), ('shot', 'field_icom_rx'),
                 ('key', 'MAIN/SUB'), ('key', 'MAIN/SUB'), ('run', 800), ('shot', 'field_icom_single')],
    'field_tx': [*FIELD_UNIT, ('style', 1), ('signals', True, True, FIELD), ('cat', 'TX1;'), ('run', 1500),
                 ('shot', 'field_icom_tx'), ('style', 0), ('run', 1500), ('shot', 'field_yaesu_tx'), ('cat', 'TX0;')],
    'field_fm_tx': [*FIELD_UNIT, ('style', 1), ('signals', True, True, FIELD), ('cat', 'FA145500000;MD04;'),
                    ('run', 800), ('cat', 'TX1;'), ('run', 1500), ('shot', 'field_fm_tx'), ('cat', 'TX0;')],
}

PATCH = HERE.parents[1] / 'patches/kn0me/display/020_icom_meters.json'
HOOK = 0x60461B64                             # stock meter routine, hooked by the payload


def chaotic_symbol(r, name):
    """Address of a payload symbol, or None if this image has no payload."""
    import json
    uc = r.disp.core.uc
    if bytes(uc.mem_read(HOOK, 4)) != bytes.fromhex('04f01fe5') or not PATCH.exists():
        return None
    sym = json.loads(PATCH.read_text()).get('symbols', {}).get(name)
    return int(sym, 16) if sym else None


def boot_of(steps):
    """booted() options of a scenario: its ('boot', {...}) first step, if any."""
    return steps[0][1] if steps and steps[0][0] == 'boot' else {}


def run_scenario(name, steps, fw):
    r = booted(fw, **boot_of(steps))
    p = Panel(r)
    shots = {}
    try:
        for st in steps:
            op, *a = st
            if op == 'boot':
                pass                           # done by booted() above
            elif op == 'run':
                p.run(*a)
            elif op == 'tap':
                p.tap(*a)
            elif op == 'custom':               # FUNC's CUSTOM page, and a tap on what was this cell
                p.custom(*a)
            elif op == 'look':                 # FUNC -> LOOK, or on to CUSTOMIZE
                p.look_page(*a); p.run(300)
            elif op == 'func':                 # FUNC's list: a function by id, on its page
                p.func_tap(a[0], page=a[1])
            elif op == 'setup_key':            # FUNC's SETUP keys, by the x of their old grid cell
                p.setup_key(*a)
            elif op == 'key':
                p.key(*a)
            elif op == 'dial':
                p.dial(*a)
            elif op == 'knob':
                p.knob(*a)
            elif op == 'cat':
                r.cat_write(a[0].encode())
            elif op == 'signals':
                r.signals(*a)
            elif op == 'optima':               # True: on the SPA-1; False: the field unit alone
                r.optima(*a)
            elif op == 'style':                # METER STYLE: 0 YAESU, 1 ICOM (RAM poke)
                addr = chaotic_symbol(r, 'chaotic_meter_style')
                if addr is None:
                    return None                # image without the KN0ME payload
                r.disp.core.uc.mem_write(addr, bytes([a[0]]))
            elif op == 'shot':
                shots[a[0]] = p.shot()
            else:
                raise ValueError(f'{name}: unknown step {st}')
    finally:
        r.close()
    return shots


def timed(job):
    """A scenario in a process of its own (the RX core is one per process): (name, seconds, shots)."""
    name, fw, opts = job
    if '--display' in opts:
        register(fw, opts['--display'], opts.get('--main'))
    t = time.time()
    shots = run_scenario(name, SCENARIOS[name], fw)
    return name, time.time() - t, shots


def diff_image(gold, act):
    g = np.asarray(gold.convert('RGB'), np.int16)
    a = np.asarray(act.convert('RGB'), np.int16)
    mask = np.any(g != a, axis=2)
    out = (a * 0.35).astype(np.uint8)
    out[mask] = (255, 0, 255)
    return int(mask.sum()), Image.fromarray(out)


def main(argv):
    bless = '--bless' in argv
    strict = '--strict' in argv              # a missing reference is a failure
    fw = 'stock' if '--stock' in argv else 'sq9pd'
    opts = {}
    rest = []
    it = iter(argv)
    for a in it:
        if a in ('--display', '--name', '--main'):
            opts[a] = next(it)
        else:
            rest.append(a)
    if '--display' in opts:
        fw = opts.get('--name', 'custom')
        register(fw, opts['--display'], opts.get('--main'))
    names = [a for a in rest if not a.startswith('--')]
    if '--list' in argv:
        for n, steps in SCENARIOS.items():
            print(n, ' '.join(s[1] for s in steps if s[0] == 'shot'))
        return 0
    gold_dir = HERE / 'golden' / sys.platform / fw
    out_dir = HERE / 'out' / fw
    gold_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    for kw in {tuple(sorted(boot_of(st).items())) for n, st in SCENARIOS.items()
               if not names or any(n.startswith(x) for x in names)}:
        booted(fw, **dict(kw)).close()        # build/refresh each snapshot once (DC, battery)
    failed = 0
    jobs = [(n, fw, opts) for n in SCENARIOS if not names or any(n.startswith(x) for x in names)]
    pool = multiprocessing.get_context('spawn').Pool(min(6, len(jobs) or 1), maxtasksperchild=1)      # the snapshots are there
    for name, took, shots in pool.imap(timed, jobs, chunksize=1):
        if shots is None:
            print(f'{name:18s}  skipped (no KN0ME payload in this image)', flush=True)
            continue
        verdicts = []
        for shot, img in shots.items():
            gp = gold_dir / f'{shot}.png'
            if bless or not gp.exists():
                if strict and not bless:
                    failed += 1
                    img.save(out_dir / f'{shot}_actual.png')
                    verdicts.append(f'{shot}: FAIL (no reference; review {shot}_actual.png, then --bless)')
                    continue
                img.save(gp)
                verdicts.append(f'{shot}: {"blessed" if bless else "new reference"}')
                continue
            # NAME@2.png: a second right state (which of two frames MAIN sent last before the shot, by the millisecond of keying)
            n, d = min((diff_image(Image.open(g), img) for g in [gp, *sorted(gold_dir.glob(f'{shot}@*.png'))]), key=lambda x: x[0])
            if n:
                failed += 1
                img.save(out_dir / f'{shot}_actual.png')
                d.save(out_dir / f'{shot}_diff.png')
                verdicts.append(f'{shot}: FAIL ({n} px differ)')
            else:
                verdicts.append(f'{shot}: ok')
        print(f'{name:18s} {took:5.1f} s  ' + '; '.join(verdicts), flush=True)
    print('FAILED' if failed else 'all passed', f'({failed} shot(s) differ)' if failed else '')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
