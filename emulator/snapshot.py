"""Save and restore a whole emulated radio.

    import snapshot                      # before building any Radio/Board
    snapshot.save(radio, 'snaps/boot.snap')
    radio = snapshot.load('snaps/boot.snap')

A snapshot is the Python object graph (pickled with dill, so the event
queues' lambdas and closures come along) plus the state that lives outside
Python, which plain pickling cannot reach:

  Unicorn (DISPLAY)    guest RAM, CPU context (all modes, CP15, VFP), and the
                       list of hooks / MMIO windows, which are re-registered on
                       the new engine with the restored Python callbacks.
  native BlockCounter  re-attached to the new engine.
  RXCPU (MAIN)         guest memory buffers, the core's registers and
                       interrupt line (rxc_save / rxc_load), MMIO callbacks.
  MainProcess          the two-core MAIN subprocess snapshots itself and a new
                       subprocess is started from that snapshot.

Restoring continues bit-for-bit where the saved radio stopped: a restored
radio and the original produce the same frames.
"""
import io
import marshal
import types
import zlib

import dill

import unicorn
from unicorn.unicorn_py3 import unicorn as _ucmod

MAGIC = b'FTX1SNAP2'

# ---------------------------------------------------------------- recording
# Every hook / MMIO window registered on a Uc is remembered so a restored
# engine can be given the same ones.  Must be installed before boards exist.
_Uc = _ucmod.Uc
if not getattr(_Uc, '_snap_patched', False):
    _hook_add, _mmio_map = _Uc.hook_add, _Uc.mmio_map

    def hook_add(self, htype, callback, user_data=None, begin=1, end=0, aux1=0, aux2=0):
        self.__dict__.setdefault('_snap_rec', []).append(
            ('hook', (htype, callback, user_data, begin, end, aux1, aux2)))
        return _hook_add(self, htype, callback, user_data, begin, end, aux1, aux2)

    def mmio_map(self, address, size, read_cb, read_ud, write_cb, write_ud):
        self.__dict__.setdefault('_snap_rec', []).append(
            ('mmio', (address, size, read_cb, read_ud, write_cb, write_ud)))
        from ftx1vm import fastuc                    # same registration, fewer Python layers per access
        return fastuc.mmio_map(self, address, size, read_cb, read_ud, write_cb, write_ud)

    _Uc.hook_add, _Uc.mmio_map = hook_add, mmio_map
    _Uc._snap_patched = True


def note(uc, kind, obj):
    """Record a non-Python hook (e.g. the native block counter) on uc."""
    uc.__dict__.setdefault('_snap_rec', []).append((kind, obj))


# ------------------------------------------------------------- externals
def _uc_state(uc):
    mmio = {(b, e - 1) for (b, e) in uc._mmio_callbacks}
    regions = []
    for b, e, perms in uc.mem_regions():
        if (b, e) in mmio or any(mb <= b and e <= me for mb, me in mmio):
            continue
        regions.append((b, e - b + 1, perms, bytes(uc.mem_read(b, e - b + 1))))
    return dict(arch=uc._arch, mode=uc._mode, regions=regions,
                ctx=dill.dumps(uc.context_save()))


def _uc_build(st):
    uc = unicorn.Uc(st['arch'], st['mode'])
    for b, size, perms, data in st['regions']:
        uc.mem_map(b, size, perms)
        uc.mem_write(b, data)
    uc.context_restore(dill.loads(st['ctx']))
    return uc


def _uc_replay(uc, rec):
    for kind, args in rec:
        if kind == 'hook':
            uc.hook_add(*args)
        elif kind == 'mmio':
            uc.mmio_map(*args)
        elif kind in ('blockctr', 'native'):
            args._attach(uc)


def _save_code(pickler, obj):
    # dill reads code-object fields that change between Python versions
    # (co_lnotab is gone in 3.15).  A snapshot is loaded by the same Python
    # that wrote it, so marshal (CPython's own code format) is enough.
    pickler.save_reduce(marshal.loads, (marshal.dumps(obj),), obj=obj)


class _Pickler(dill.Pickler):
    dispatch = dill.Pickler.dispatch.copy()
    dispatch[types.CodeType] = _save_code

    def __init__(self, f, ext):
        super().__init__(f, recurse=True)
        self.ext = ext                                  # id -> (tag, obj)

    def persistent_id(self, obj):
        from rxcpu import RXCPU
        from mainproc import MainProcess
        from ftx1vm.native import BlockCounter
        if isinstance(obj, _Uc):
            tag = 'uc'
        elif isinstance(obj, RXCPU):
            tag = 'rx'
        elif isinstance(obj, MainProcess):
            tag = 'mp'
        elif isinstance(obj, BlockCounter):
            tag = 'bc'
        else:
            return None
        self.ext[id(obj)] = (tag, obj)
        return (tag, id(obj))


class _Unpickler(dill.Unpickler):
    def __init__(self, f, objs):
        super().__init__(f)
        self.objs = objs

    def persistent_load(self, pid):
        return self.objs[pid[1]]


def dumps(radio):
    ext = {}
    buf = io.BytesIO()
    _Pickler(buf, ext).dump(radio)
    graph = buf.getvalue()
    # externals; their callbacks/hook lists are Python objects that belong in
    # the graph, so they are pickled together with it (second pass, same ids)
    states = {}
    for key, (tag, obj) in ext.items():
        if tag == 'uc':
            states[key] = ('uc', _uc_state(obj))
        elif tag == 'rx':
            states[key] = ('rx', obj.save_state())
        elif tag == 'mp':
            states[key] = ('mp', obj.save_state())
        elif tag == 'bc':
            states[key] = ('bc', dict(path=obj._path, pmu_cfg=getattr(obj, '_pmu_cfg', None),
                                      pmu_state=obj.pmu_state()))
    hooks = {key: obj.__dict__.get('_snap_rec', []) for key, (tag, obj) in ext.items() if tag == 'uc'}
    cbs = {key: obj.callbacks() for key, (tag, obj) in ext.items() if tag == 'rx'}
    buf2 = io.BytesIO()
    _Pickler(buf2, ext).dump((radio, hooks, cbs))
    return MAGIC + zlib.compress(dill.dumps((states, buf2.getvalue())), 1)


def loads(blob):
    from rxcpu import RXCPU
    from mainproc import MainProcess
    from ftx1vm.native import BlockCounter
    assert blob.startswith(MAGIC), 'not a KN0ME-FTX-1 snapshot (or an older format)'
    states, graph = dill.loads(zlib.decompress(blob[len(MAGIC):]))
    objs = {}
    for key, (tag, st) in states.items():
        if tag == 'uc':
            objs[key] = _uc_build(st)
        elif tag == 'rx':
            objs[key] = RXCPU.from_state(st)
        elif tag == 'mp':
            objs[key] = MainProcess.from_state(st)
        elif tag == 'bc':
            objs[key] = bc = BlockCounter.__new__(BlockCounter)
            if isinstance(st, str):
                st = dict(path=st)
            bc._path = st['path']
            if st.get('pmu_cfg') is not None:
                bc._pmu_cfg, bc._pmu_state = st['pmu_cfg'], st['pmu_state']
    radio, hooks, cbs = _Unpickler(io.BytesIO(graph), objs).load()
    for key, rec in hooks.items():
        uc = objs[key]
        uc.__dict__['_snap_rec'] = []
        _uc_replay(uc, rec)
    for key, cb in cbs.items():
        objs[key].set_callbacks(cb)
    return radio


def save(radio, path):
    blob = dumps(radio)
    with open(path, 'wb') as f:
        f.write(blob)
    return len(blob)


def load(path):
    with open(path, 'rb') as f:
        return loads(f.read())
