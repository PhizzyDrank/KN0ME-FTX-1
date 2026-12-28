"""Expose the emulated radio's CAT port to real ham software.

Two ways in, both feeding MAIN's own CAT port (rxmain/catlink.py):
  TCP   localhost:4533  raw byte stream ("network serial").  Hamlib:
        rigctld -m <FTX-1 model> -r localhost:4533 ; flrig/others: TCP serial.
  PTY   a pseudo-terminal (macOS/Linux) printed at start, e.g. /dev/ttys012.
        Point WSJT-X / flrig at it like a USB serial port (any baud).

Used by webui.py (--cat), or standalone:  python emulator/catbridge.py [--stock]
"""
import os
import select
import socket
import sys
import threading


class CatBridge:
    def __init__(self, submit, port='CAT1', tcp=4533, pty=True):
        """submit(bytes) must hand bytes to the radio from the emulator thread."""
        self.submit, self.port = submit, port
        self.clients = []
        self.lock = threading.Lock()
        self.pty_master = None
        if tcp:
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                srv.bind(('127.0.0.1', tcp))
                srv.listen(4)
            except OSError as e:             # another emulator has it: the radio works without
                srv.close()
                print(f'CAT: no TCP, localhost:{tcp} is not free ({e.strerror}). Is another emulator still running?', flush=True)
            else:
                threading.Thread(target=self._accept, args=(srv,), daemon=True).start()
                print(f'CAT: TCP localhost:{tcp} ({port})')
        if pty and hasattr(os, 'openpty'):
            import tty
            m, s = os.openpty()
            tty.setraw(s)
            self.pty_master, self._pty_slave = m, s      # keep the slave open
            threading.Thread(target=self._pump_pty, daemon=True).start()
            print(f'CAT: serial device {os.ttyname(s)} ({port})')

    def _accept(self, srv):
        while True:
            c, _ = srv.accept()
            with self.lock:
                self.clients.append(c)
            threading.Thread(target=self._pump_sock, args=(c,), daemon=True).start()

    def _pump_sock(self, c):
        try:
            while True:
                d = c.recv(4096)
                if not d:
                    break
                self.submit(d)
        except OSError:
            pass
        with self.lock:
            if c in self.clients:
                self.clients.remove(c)
        c.close()

    def _pump_pty(self):
        while True:
            r, _, _ = select.select([self.pty_master], [], [])
            try:
                d = os.read(self.pty_master, 4096)
            except OSError:
                return
            if d:
                self.submit(d)

    def deliver(self, data):
        """Bytes MAIN sent out of the CAT port: to every client."""
        if not data:
            return
        with self.lock:
            for c in list(self.clients):
                try:
                    c.sendall(data)
                except OSError:
                    self.clients.remove(c)
        if self.pty_master is not None:
            try:
                os.write(self.pty_master, data)
            except OSError:
                pass


if __name__ == '__main__':
    import queue, time
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from controls import booted
    r = booted('stock' if '--stock' in sys.argv else 'sq9pd')
    q = queue.Queue()
    br = CatBridge(q.put)
    t0, ms = time.time(), 0.0
    print('running (Ctrl-C to quit)')
    while True:
        while not q.empty():
            r.cat_write(q.get())
        r.run(2.0); ms += 2.0
        br.deliver(r.cat_read())
        ahead = ms / 1000 - (time.time() - t0)
        if ahead > 0.005:
            time.sleep(ahead)
