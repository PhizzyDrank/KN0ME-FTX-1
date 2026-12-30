"""Whole-radio co-simulation: DISPLAY (RZ/A1H, Unicorn) <-> MAIN (RX651, GNU sim core).

The two firmwares talk over the real panel link: DISPLAY SCIF5 <-> MAIN SCI1.
Both are advanced in lockstep slices so their clocks stay within one slice.
"""
from pathlib import Path as _P
_ROOT = _P(__file__).resolve().parents[1]
import sys, time, collections
sys.path.insert(0, str(_ROOT / 'emulator/rxmain'))
sys.path.insert(0, str(_ROOT / 'emulator'))
import snapshot                                   # records Unicorn hooks so radios can be saved
from mainvm import MainVM
from dspsim import DSPLink


class Link:
    """Stands where MainSim stood: receives DISPLAY TX bytes."""
    def __init__(self, radio):
        self.r = radio
        self.frames = []

    def feed_byte(self, b):                       # DISPLAY -> MAIN
        if self.r.two_core:
            self.r._out_p2m.append(b); self.r.p2m.append((self.r.now, b))
            return
        if self.r.parallel:
            self.r._out_p2m.append(b)             # handed over at the slice boundary
            return
        self.r.p2m.append((self.r.main.now, b))
        self.r.main.sci[1].receive(bytes([b]))


class Radio:
    def __init__(self, display_image=None, main_image=None, two_core=False):
        self.two_core = two_core
        from ftx1vm.board import Board
        from ftx1vm import addrs
        from unicorn.arm_const import UC_ARM_REG_PC
        self.disp = Board(open(display_image or _ROOT / 'firmware/decoded/display.bin', 'rb').read(), log=lambda m: None)
        self.disp.core.uc.reg_write(UC_ARM_REG_PC, addrs.RESET_ENTRY)
        self.p2m, self.m2p = [], []
        self.disp.main = None
        self.disp.scif5.peer = Link(self)
        if two_core:
            from mainproc import MainProcess
            self.mp = MainProcess(main_image)
            self.main = None
            self.now = 0.0
        else:
            self.main = MainVM(main_image)
            self.dsp = [DSPLink(self.main, 4), DSPLink(self.main, 5)]
            self.main.sci[1].on_tx = self._m2p

    def _m2p(self, b):                            # MAIN -> DISPLAY
        self.m2p.append((self.main.now, b))
        if self.parallel:
            self._out_m2p.append(b)
            return
        self.disp.scif5.rx_inject(bytes([b]))

    parallel = False

    # ---- CAT (MAIN's own serial command ports; see rxmain/catlink.py) ----
    def cat_write(self, data, port='CAT1'):
        """Bytes from a computer into MAIN's CAT port (arrive at the port's baud rate)."""
        from catlink import CAT_PORTS
        ch = CAT_PORTS[port]
        if self.two_core:
            self.mp.cat(ch, data)
        else:
            self._cat_hook()
            self.main.sci[ch].receive(bytes(data))

    def cat_read(self, port='CAT1'):
        """Bytes MAIN has sent out of its CAT port since the last call."""
        from catlink import CAT_PORTS
        ch = CAT_PORTS[port]
        if self.two_core:
            rx = getattr(self.mp, 'cat_rx', {})
            return rx.pop(ch, b'')
        self._cat_hook()
        b = bytes(self._cat_buf[ch]); self._cat_buf[ch].clear()
        return b

    def _cat_hook(self):
        if getattr(self, '_cat_buf', None) is None:
            from catlink import CAT_PORTS
            self._cat_buf = {ch: bytearray() for ch in CAT_PORTS.values()}
            for ch, b in self._cat_buf.items():
                self.main.sci[ch].on_tx = b.append

    def signals(self, on=True, tx=None, fixed=None):
        """Meter stand-in (rxmain/signals.py): moving S-meters, and with
        tx=True transmit readings (Po, SWR, ALC, COMP, ID).  `fixed` pins
        bytes by name, e.g. {'S0': 120}.  Not saved in snapshots: call again
        after loading one."""
        if self.two_core:
            self.mp.signals(on, tx, fixed)
            return
        from signals import Signals
        if not hasattr(self, '_signals'):
            self._signals = Signals(self.main)
        if tx is not None: self._signals.tx = bool(tx)
        if fixed is not None: self._signals.fixed = dict(fixed)
        self._signals.enable() if on else self._signals.disable()
        self.main._signals = self._signals
        if getattr(self.main, 'spa1', None) is not None:
            self.main.spa1.meters = self._signals.amp

    optima_on = None                              # None: neither chosen (tests): nothing answers for the amp

    def optima(self, on=True):
        """True: the radio sits on an SPA-1 (Optima).  False: field unit alone.
        MAIN finds out by itself in about a second (rxmain/spa1.py)."""
        self.optima_on = bool(on)
        if self.two_core:
            self.mp.optima(on)
            return
        import spa1
        spa1.attach(self.main, on)

    def supply(self, volts):
        """Volts at MAIN's supply input.  Below 13 V MAIN runs as on its battery (field configuration),
        but it decides that once, at power-up: use controls.booted(supply=...) for a battery radio."""
        if self.two_core:
            self.mp.supply(volts)
        else:
            self.main.adc.supply(volts)

    def ram(self, reads=(), writes=()):
        """Bytes of MAIN's RAM, after the (address, value) writes, whichever process MAIN runs in."""
        if self.two_core: return self.mp.mem(reads, writes)
        lib = self.main.cpu.lib
        for a, v in writes: lib.rxc_write8(a, v)
        return bytes(lib.rxc_read8(a) for a in reads)

    def scope(self, on=True, steady=False):
        """Feed the spectrum and waterfall made-up signals (scope_feed.py)."""
        from scope_feed import ScopeFeed
        if not hasattr(self, '_scope'):
            self._scope = ScopeFeed(self.disp, steady)
        self._scope.steady = steady
        self._scope.start() if on else self._scope.stop()

    def station(self, kind=None):
        """Put a station on the air at the frequency in focus ('ssb', 'cw', 'fm', 'c4fm', 'dmr' ...:
        stations.KINDS), or take it off (None).  Starts the scope's feed, which carries it."""
        from stations import Stations
        if not hasattr(self, '_stations'):
            if kind is None:
                return
            self._stations = Stations(self)
        self._stations.set(kind)
        if kind is not None:
            self.scope(True)
            self._scope.stations = self._stations

    def _air(self, st):
        """What the IF DSP tells MAIN about it (rxmain/air.py)."""
        if self.two_core:
            self.mp.air(st)
        else:
            from air import attach
            attach(self.main, self.dsp, st)

    def card(self, files=None, out=False):
        """An SD card into the slot (ftx1vm/devices/sdcard.py): an SDCard, or {'FTX-1/NAME': bytes} for a new one; out=True takes it out.
        Returns the card.  Not called, the slot stays as it always was here: the switch says a card is in, and nothing answers."""
        from ftx1vm.devices.sdcard import SDCard
        d = self.disp.bus.by_name; sd, pins = d['sdhi0'], d['port'].level
        sd.live, sd.card = True, None if out else files if isinstance(files, SDCard) else SDCard(files or {})
        if sd.card: sd.card.power()
        pins[11] = pins.get(11, 0) & ~0x10 | (0x10 if out else 0)
        return sd.card

    def close(self):
        """Stop the MAIN subprocess (two-core mode)."""
        if self.two_core:
            self.mp.close()
            try:
                self.mp.p.wait(timeout=5)
            except Exception:
                self.mp.p.kill()

    def run(self, ms, slice_ms=1.0, parallel=None):
        """Advance both boards.  parallel=True runs DISPLAY and MAIN on two
        cores at once (both engines drop the GIL); link bytes cross at
        slice boundaries (<= slice_ms extra latency)."""
        import threading
        self.parallel = self.parallel if parallel is None else parallel
        self._out_p2m = getattr(self, '_out_p2m', []); self._out_m2p = []
        t = 0.0
        while t < ms and self.two_core:
            # MAIN (other process) and DISPLAY (here) run the same slice at once
            self.mp.start(slice_ms, bytes(self._out_p2m)); self._out_p2m = []
            self.disp.run(slice_ms)
            out, now = self.mp.finish()
            self.now = now
            if out:
                self.m2p.extend(out)                     # (MAIN time, byte)
                self.disp.scif5.rx_inject(bytes(b for _, b in out))
            t += slice_ms
        while t < ms:
            if self.parallel:
                th = threading.Thread(target=self.main.run_ms, args=(slice_ms,))
                th.start()
                self.disp.run(slice_ms)
                th.join()
                if self._out_p2m:
                    for b in self._out_p2m:
                        self.p2m.append((self.main.now, b))
                    self.main.sci[1].receive(bytes(self._out_p2m)); self._out_p2m = []
                if self._out_m2p:
                    self.disp.scif5.rx_inject(bytes(self._out_m2p)); self._out_m2p = []
            else:
                self.disp.run(slice_ms)
                self.main.run_ms(slice_ms)
            t += slice_ms


def frames(log, gap_ns=200_000):
    out, cur, last = [], bytearray(), None
    for t, b in log:
        if cur and t - last > gap_ns:
            out.append((round(start / 1e6, 1), bytes(cur))); cur = bytearray()
        if not cur: start = t
        cur.append(b); last = t
    if cur: out.append((round(start / 1e6, 1), bytes(cur)))
    return out


if __name__ == '__main__':
    # python emulator/radio.py [ms] [--sq9pd] [--1core]
    #   --sq9pd: SQ9PD Mod V5 (MAIN + DISPLAY);  --1core: run MAIN in this process
    sq = '--sq9pd' in sys.argv
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    fw = _ROOT / 'firmware/decoded'
    two = '--1core' not in sys.argv                # MAIN in its own process (default)
    r = (Radio(display_image=str(fw / 'display_sq9pd_v5.bin'), main_image=str(fw / 'main_sq9pd_v5.bin'), two_core=two)
         if sq else Radio(two_core=two))
    ms = float(args[0]) if args else 6000
    t0 = time.time(); r.run(ms); dt = time.time() - t0
    print(f'{ms} ms of radio time in {dt:.1f}s')
    pm, mp = frames(r.p2m), frames(r.m2p)
    print('PANEL->MAIN', len(pm), 'frames; cmds', collections.Counter(f[1][0] for f in pm))
    for f in pm[:12]: print('  ', f[0], f[1][:24].hex(' '))
    print('MAIN->PANEL', len(mp), 'frames; cmds', collections.Counter(f[1][0] for f in mp))
    for f in mp[:8]: print('  ', f[0], len(f[1]), f[1][:24].hex(' '))
    print('MAIN unimplemented opcodes (count, last pc, id):', [hex(x) for x in (r.mp.stat()['undef'] if r.two_core else r.main.cpu.undef())])
    r.disp.composite().save(str(_ROOT / ('screenshots/radio_sq9pd.png' if sq else 'screenshots/radio_stock.png')))
