"""Run MAIN in its own OS process so it and DISPLAY use two cores with no
shared interpreter lock.  Protocol over a multiprocessing Pipe:
  ('run', ms, bytes_from_panel) -> ('ok', bytes_to_panel, now_ns, {cat_ch: bytes_out})
  ('cat', ch, bytes)             -> no reply (bytes into MAIN's CAT port, SCI ch)
  ('stat',)                      -> dict
  ('save',)                      -> snapshot bytes of this MAIN
  ('signals', on[, (tx, fixed)]) -> 'ok'  (meter stand-in, signals.py)
  ('optima', on)                 -> 'ok'  (SPA-1 amplifier attached or not, spa1.py)
  ('supply', volts)              -> 'ok'  (what MAIN's supply input reads, adc.py)
  ('mem', reads, writes)         -> bytes read, after the (address, value) writes (MAIN's RAM)
  ('air', state or None)         -> no reply (the station on the air, air.py)
  ('quit',)
Started with a snapshot path as argv[4], it resumes from that instead of booting.
"""
import sys, os


def serve(conn, main_image, rxvm_dir, snap=None):
    import signal
    signal.signal(signal.SIGINT, signal.SIG_IGN)       # Ctrl-C is the parent's to handle
    sys.path.insert(0, rxvm_dir)
    sys.path.insert(0, os.path.dirname(rxvm_dir))
    from mainvm import MainVM
    from dspsim import DSPLink
    import snapshot
    if snap:
        with open(snap, 'rb') as f:
            vm, dsp = snapshot.loads(f.read())
        os.unlink(snap)
    else:
        vm = MainVM(main_image)
        dsp = [DSPLink(vm, 4), DSPLink(vm, 5)]
    out = []
    vm.sci[1].on_tx = lambda b: out.append((vm.now, b))
    from catlink import CAT_PORTS
    cat_out = {ch: bytearray() for ch in CAT_PORTS.values()}
    for ch in cat_out:
        vm.sci[ch].on_tx = cat_out[ch].append
    while True:
        try:
            msg = conn.recv()
        except (EOFError, OSError):                  # parent gone: just stop
            break
        if msg[0] == 'run':
            _, ms, data = msg
            if data:
                vm.sci[1].receive(data)
            vm.run_ms(ms)
            cats = {ch: bytes(b) for ch, b in cat_out.items() if b}
            for b in cat_out.values():
                b.clear()
            conn.send(('ok', out[:], vm.now, cats)); out.clear()
        elif msg[0] == 'cat':
            vm.sci[msg[1]].receive(msg[2])
        elif msg[0] == 'signals':
            from signals import Signals
            sig = getattr(vm, '_signals', None) or Signals(vm)
            vm._signals = sig
            sig.enable() if msg[1] else sig.disable()
            if len(msg) > 2:
                tx, fixed = msg[2]
                if tx is not None: sig.tx = bool(tx)
                if fixed is not None: sig.fixed = dict(fixed)
            if getattr(vm, 'spa1', None) is not None:
                vm.spa1.meters = sig.amp
            conn.send('ok')
        elif msg[0] == 'optima':
            import spa1
            spa1.attach(vm, msg[1])
            conn.send('ok')
        elif msg[0] == 'supply':
            vm.adc.supply(msg[1])
            conn.send('ok')
        elif msg[0] == 'mem':
            for a, v in msg[2]: vm.cpu.lib.rxc_write8(a, v)
            conn.send(bytes(vm.cpu.lib.rxc_read8(a) for a in msg[1]))
        elif msg[0] == 'air':
            import air
            air.attach(vm, dsp, msg[1])
        elif msg[0] == 'save':
            saved = {ch: vm.sci[ch].on_tx for ch in [1] + list(cat_out)}
            for ch in saved:
                vm.sci[ch].on_tx = None
            conn.send(snapshot.dumps((vm, dsp)))
            for ch, f in saved.items():
                vm.sci[ch].on_tx = f
        elif msg[0] == 'stat':
            conn.send(dict(undef=vm.cpu.undef(), insns=vm.insns, cycles=vm.cycles, now=vm.now,
                           dsp=[l[2] for d in dsp for l in d.log]))
        else:
            break


class MainProcess:
    def __init__(self, main_image=None, snap=None):
        import socket, subprocess
        from multiprocessing.connection import Connection
        a, b = socket.socketpair()
        here = os.path.dirname(os.path.abspath(__file__))
        self.main_image = main_image
        self.p = subprocess.Popen([sys.executable, os.path.abspath(__file__), str(b.fileno()),
                                   main_image or '', here] + ([snap] if snap else []), pass_fds=[b.fileno()])
        b.close()
        self.conn = Connection(a.detach())

    # ---- snapshots (see emulator/snapshot.py) ----
    def save_state(self):
        self.conn.send(('save',))
        return dict(image=self.main_image, snap=self.conn.recv())

    @classmethod
    def from_state(cls, st):
        import tempfile
        fd, path = tempfile.mkstemp(suffix='.mainsnap')
        with os.fdopen(fd, 'wb') as f:
            f.write(st['snap'])
        return cls(st['image'], snap=path)

    def start(self, ms, data):
        self.conn.send(('run', ms, bytes(data)))

    def finish(self):
        _, out, now, cats = self.conn.recv()
        self.cat_rx = getattr(self, 'cat_rx', {})
        for ch, b in cats.items():
            self.cat_rx[ch] = self.cat_rx.get(ch, b'') + b
        return out, now

    def cat(self, ch, data):
        self.conn.send(('cat', ch, bytes(data)))

    def signals(self, on, tx=None, fixed=None):
        self.conn.send(('signals', bool(on), (tx, fixed))); return self.conn.recv()

    def optima(self, on):
        self.conn.send(('optima', bool(on))); return self.conn.recv()

    def supply(self, volts):
        self.conn.send(('supply', float(volts))); return self.conn.recv()

    def mem(self, reads=(), writes=()):
        self.conn.send(('mem', tuple(reads), tuple(writes))); return self.conn.recv()

    def air(self, st):
        self.conn.send(('air', st))

    def stat(self):
        self.conn.send(('stat',)); return self.conn.recv()

    def close(self):
        try:
            self.conn.send(('quit',))
        except Exception:
            pass


if __name__ == '__main__':
    from multiprocessing.connection import Connection
    serve(Connection(int(sys.argv[1])), sys.argv[2] or None, sys.argv[3],
          sys.argv[4] if len(sys.argv) > 4 else None)
