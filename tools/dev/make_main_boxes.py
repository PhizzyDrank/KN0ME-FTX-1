"""Build patches/kn0me/main/040_fm_boxes.json (hand-assembled RX):
BCLO and DNR in place of the greyed ATT and DNF boxes, each by Yaesu's own pick, and
the CB key of the BAND screen, and the BUSY CH LOCKOUT menu item.

Places in SQ9PD V5's MAIN:
  STAT   0xFFEDAD89  end of the routine that builds the boxes' AGC byte
  ATTQ   0xFFEF5C38 (upper row), 0xFFEF5D83 (lower row)   the ATT box handler's "greyed?" (0xFFEE54E9)
  DNFQ   0xFFEF61F6 (upper row), 0xFFEF6321 (lower row)   the DNF box handler's "greyed?" (0xFFEC71A0)
  ATTV, DNFV  0xFFEDD1A0, 0xFFEDD2B4   the frame builder's lit key of the ATT / DNF pick
  ATTK   0xFFEF6607, 0xFFEF6638   the ATT pick's OFF / ON keys: their call of the key dispatcher (32 / 33)
  DNFK   0xFFEF67A3, 0xFFEF67EB   the DNF pick's OFF / ON keys (39 / 40)
  GATE   0xFFED10C6  the key-up routine's call of "may I transmit?" (0xFFEC7EDC)
  LVL    0xFFF32A0F  the beep's volume = BEEP LEVEL
  LVA    0xFFF0CC33  SQ9PD's "BEEP LEVEL is 0, skip the beep"
  CBKEY  0xFFE971EC  handler table, widget 0x10F: the CB key (stock: do nothing)

The AGC byte (frame data 0xEB + 0x4C*block) uses bits 0-2; the display masks
them, so the rest is ours:
  bit 3 the ATT box is BCLO     bits 4-7 the DNF box: 0 Yaesu's, 12 LEVEL off, 13 LEVEL on
LEVEL has the DNF box in FM, FM-N and C4FM: its pick is Yaesu's OFF / ON, one switch per
receiver, saved at LEV; LVDSP hands both to the DSP's register (make_main_dv.py).  DNR stays on the soft keys and FUNC's list.

The DNF bits of the byte before it are no use: the display checks them and
refuses the frame (DNF = 3 ends in its FIRMWARE UPDATE screen).

GATE judges a key press once, when it starts: our own transmission and a key
that is already up are never touched.  A refused press sets Yaesu's own latch
0x8013D0 (the time-out timer's), which keeps the transmitter off until the key
is released.  Pressing again within 1.5 s of that transmits anyway.

The refusal's beep is heard at any BEEP LEVEL: LOUD makes LVL and LVA take at
least LEAST for it.  MAIN itself mutes the receiver's audio while a beep plays.

In FM ATTQ and DNFQ answer "not greyed" for our boxes, so Yaesu opens its own
OFF / ON pick, and note the receiver (PICK = receiver + 1 for BCLO, + 3 for DNR).
While that receiver still shows our box, the pick's lit key and its OFF / ON keys
are BCLO's or DNR's; else everything goes to Yaesu's routines as before.

CBKEY marks the open screen as MODE in MAIN's screen byte (0x21D76 in the block at
[0x83B1D0]: 0xFF home, 5 MODE, 12 BAND), so that Yaesu's AM key acts as on the MODE
screen: it switches to AM and closes the window.  Then it tunes like the CAT command FA (or FB): both
refuse while transmitting, and so on.  STAT notes the CB channel the active
receiver is on; after power-up that is channel 19.
"""
import sys, json, ctypes as C, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'emulator' / 'rxmain'), str(ROOT / 'tools' / 'dev')]
from rxcpu import RXCPU                                                 # noqa: E402
import make_main_meters as mm                                           # noqa: E402
from make_main_names import menu_name                                   # noqa: E402
H = bytes.fromhex

BASE = 0xFFF8C500                 # blank flash after the ring colour table (0xFFF8C300-0xFFF8C408)
# Our RAM: the last 256 bytes of the RX651's expansion RAM.  MAIN refers to nothing above 0x83FE00
# and its start-up code does not clear it, so a marker tells our bytes from power-up noise.
RAM, MAGIC = 0x85FF00, 0x4F4C4342
PASS, ARMED, LEVEL, LOUD = 5, 6, 7, 9         # this press is judged; refused a moment ago; last DNR level x2; its beep
LASTCB, TEXT = 12, 16                      # the last CB channel, Hz; the digits for TUNE
AMMETER = 0x4B22                          # CUSTOM page's AMMETER: 0 TX ONLY, 1 ALWAYS. A byte of Yaesu's saved settings no code names
SCOPE_GRID = 0x4AA5                       # CUSTOM page's GRID: 0 YAESU, 1 QUIET, 2 HORIZON, 3 OPEN. A byte of the saved settings nobody uses
LEV = 0x4AA1                              # LEVEL: bit 0 MAIN, bit 1 SUB, in the order SETUP names them. Another byte of the saved settings nobody uses (0x4AA7 is not free: 1 from the factory)
BCLO, SPOTS = 0x4E93, 0x4E94             # BCLO's switch, 0 / 1; the CUSTOM page's SPOTS, 0-5. Saved, in two bytes nobody uses (23d and 23e did: any other value is OFF)
HIDE = 0x4E9E                             # HIDE STACKED VIEW: 1 = MAIN/SUB goes from dual straight to single. A saved byte nobody uses (only 23d and 23e did)
LOOKS = 0x4E95                            # METER LOOK (bits 0-3) and C4FM PICTURE (bits 4-6), bit 7: chosen at least once. A saved byte nobody uses (23d and 23e did, without bit 7)
from make_main_meters import V_LOOK, V_PIC, W_LOOK                      # noqa: E402  the two values as SETUP has them, our RAM; the touch code of look 0, picture 0 is 4 on
LOOK_NAMES, PIC_NAMES = (b'NEEDLE', b'LED', b'ARC', b'DIGITS'), (b'COLUMNS', b'CURVE', b'TRACKS')
NB_OF, DNR_OF, MONI_AT = 0xFFEC6FA5, 0xFFEC6D1D, 0xFFEC8C5B      # (receiver): NB's level, DNR's; (): where the mode's MONI level is, 0 none
PROC_LV, SPEED = 5201 + 15342, 5201 + 15370  # PROCESSOR's level, 0 OFF; KEYER's speed, wpm
from make_main_meters import LEVELS                                     # noqa: E402
VIEW = 0x50F0                             # the layout, twice (0x50F0, 0x50F1): 0 single MAIN, 5 single SUB, 2 dual, 3 stacked, 4 PMG
MODE_OF, SAVE_IN = 0xFFEC670F, 0xFFF307FB  # (receiver): its mode code; (ms): save the settings then
PICK = 49
PARK_TICK = 0xFFF93600                              # make_main_custom.py, BASE2: PARK FUNC's look, once a frame
SENT = 56                                           # data 0xA1 as STAT puts it together: SPOTS (bits 0-2, bit 7 when not 0), BCLO on (bit 3); the meter stub sends it
REGISTER, LAST_ITEM = 0xFFF06CA6, 0xFFF8A051  # MAIN's "add this menu item" (r1 = its 60-byte record); SQ9PD's call for its last one
KNOB_STEP, TEXT_FIELD, ITEM_F3 = 0xFFF08039, 0xFFF0C763, 0xFFF159F4    # Yaesu's: (min, max, address); a value's text; as every item
LEAST = 30                                # Yaesu's default BEEP LEVEL
# Yaesu's routines
MAY_TX, ACTIVE, BEEP = 0xFFEC7EDC, 0xFFEC6639, 0xFFEA65FD
DNF_OF, VHF_OF = 0xFFEC71A0, 0xFFEE54E9   # (receiver): 0xFF = no DNF in this mode (the FM family); 1 = VHF/UHF (no ATT)
ATT_OF = 0xFFEC6C2B                      # (receiver): its ATT, for the pick's highlighted key
DNR_LOCK1, DNR_LOCK2 = 0xFFF88C00, 0xFFEC69E1   # not 0 = the FUNC knob refuses DNR (C4FM, DATA-FM)
SQL_SHUT = 0xFFECF48E                     # (receiver): 1 = FM squelch closed, whatever the tone squelch says
T_START, T_DONE = 0xFFEA517C, 0xFFEA51F5  # timers, milliseconds
T_TXEND, T_AGAIN = 102, 174               # 90 ms after transmitting (the BUSY lamp waits for it too); 174 is BCLO's, ours (not used by Yaesu or SQ9PD)
REQ, KEYED, LATCH = 0x17B54, 0x3C8CD, 0x8013D0
FREQ_OF = 0xFFEC67C3                      # (receiver): Hz
KEYS, NOTHING, K_CB = 0xFFE96DB0, 0xFFEF465C, 0x10F       # MAIN's handler per touch widget
SCREEN, LIT, CURSOR = 138614, 138634, 139225        # in the screen block: 12 = BAND is open; its lit key; the red frame's key
PICKED, COMMIT = 139219, 0xFFEEEF94      # 1 = a band key was tapped: tune to the frame's key when the window closes; (key): that tuning
BAND_OF, BAND_KEY = 0xFFEF158B, 0xFFEEEFB9  # the active frequency's band key; (key): what a band key does
VFO_MEM, GEN = 5201 + 15856, 11           # per receiver: 1 VFO, 2 memory, 3 MT; 70/GEN, the key of 27 MHz
PRESS, K_AM = 0xFFEEE205, 0x124           # (key): what Yaesu's mode keys do
TUNE, CAT_ERROR = 0xFFEB022D, 0x14B44     # (text "FAnnnnnnnnn", 1 = set, 4 MAIN / 5 SUB); its "?;" flag
CLOSE_MS = 300                              # BAND and MODE: from a tap to the window's close
CB_LO, CB_HI = 26960000, 27410000          # where CB, not 70/GEN, is the lit band
CB1, CB40, CB19 = 26965000, 27405000, 27185000
BEEPING, BEEP_LEVEL = 0x8600, 0x4ACC       # 0 = no beep now; the menu setting


def call(a): return ('call', a)
def jump(a): return ('jump', a)
def b(h): return ('', H(h))
def ldb(addr): return ('', H('fbe2') + addr.to_bytes(4, 'little') + H('58ee'))      # movu.b [addr], r14
def scr(off, r, store=False):                         # a byte of MAIN's screen block ([0x83B1D0] + off) <-> r; r14 and r15 go
    return ('', H('fbe2d0b18300ecee' 'fbfe') + off.to_bytes(3, 'little') + H('fe0ef%x' % r if store else 'fecef%x' % r))
def num(v): return ('', (v & 0xFFFFFFFF).to_bytes(4, 'little'))
def imm(r, v): return ('', bytes([0x75, 0x40 | r, v]))                              # mov.l #v, r


AMPV, AMPS = 0x85FF33, (b'TX ONLY', b'ALWAYS', b'TX DIGIT', b'ON DIGIT')      # make_main_custom.py's BARS, a scratch byte
ONOFF = (b'OFF', b'ON')
LVNAMES = (b'OFF', b'MAIN', b'SUB', b'MAIN+SUB')            # SETUP's VOICE LEVELER: which receivers' LEVEL is on
def table(words): return b''.join(w.ljust(21) for w in words)


def formatter(label, value, names, words):
    """as Yaesu's (0xFFF0E480): r1 kept, the value in 1[r0]; r3 = the factory row, r2 = the longest word, r4 = the rows (21 letters each)"""
    return [(label + ':', b''), b('6080'), b('a009'), b('3d0100'), ('', H('fbe2') + value.to_bytes(4, 'little')), b('c6e0000001'),
            b('6e45'), b('6603'), b('66%X2' % max(map(len, words))), b('66%X4' % len(words)), b('fb52'), ('abs', names), jump(TEXT_FIELD)]


prog = [
    # ---- r14 = our RAM, cleared the first time (r5, r15 used)
    ('INIT:', b''),
    ('', H('fbe2') + RAM.to_bytes(4, 'little')), ('', H('fbf2') + MAGIC.to_bytes(4, 'little')),
    b('ece5'),                                           # mov.l [r14], r5
    b('475f'), ('beq', 'i1'),                            # cmp r5, r15
    b('e3ef'), b('6605'), b('e7e501'), b('e7e502'), b('e7e503'),      # mov.l r15,[r14] ; mov.l #0,r5 ; mov.l r5,4[r14] ; 8[r14] ; 12[r14]
    ('', bytes([0xF9, 0xE4, PICK, 0])),                  # no pick of ours
    ('i1:', b''), b('02'),

    # ---- r1 = receiver: Z when FM family
    ('ISFM:', b''), call(DNF_OF), b('7551ff'), b('02'),

    # ---- r1 = receiver: Z when the DNR box works in its mode
    # ---- r1 = receiver: Z when LEVEL works in its mode: FM 6, FM-N 7, C4FM and its kin 16-19
    ('LVOK:', b''), call(MODE_OF), b('6161'), ('beq', 'o9'), b('6171'), ('beq', 'o9'), b('7111f0'), b('6821'), ('o9:', b''), b('02'),
    # ---- r1 = receiver: its LEVEL, 0 or 1
    ('LVGET:', b''), b('fd74d101'), ('', H('fbe2') + LEV.to_bytes(4, 'little')), b('58e2'), b('fd6012'), b('6412'), b('ef21'), b('02'),
    # ---- r1 = both for the DSP: bit 6 its first receiver (MAIN), bit 7 the second (SUB); not in DATA-FM, which it cannot tell from FM
    ('LVDSP:', b''), b('6e67'), b('6607'), b('6616'),
    ('u1:', b''), b('ef61'), ('sub', 'LVOK'), ('bne', 'u2'), b('ef61'), ('sub', 'LVGET'), b('fd6261'), b('5717'),
    ('u2:', b''), b('6016'), ('bc', 'u1'),               # receiver 1, then 0 (sub: carry while it did not borrow)
    b('ef71'), b('6421'), b('6c51'), b('6417'), b('6c77'), b('5771'), b('6f67'), b('02'),

    # ---- the AGC byte: 3[r0] receiver, 1[r0] = the byte, +8 after the pushes
    ('STAT:', b''),
    b('6e67'), b('59060b'), b('590709'),                 # pushm r6-r7 ; movu.b 11[r0], r6 ; movu.b 9[r0], r7
    b('ef61'), ('sub', 'ISFM'), ('bne', 's9'),
    b('ef61'), call(VHF_OF), b('6111'), ('bne', 's1'),
    b('7837'),                                           # bset #3: the ATT box is BCLO's
    ('s1:', b''),
    b('ef61'), ('sub', 'LVOK'), ('bne', 's9'), b('ef61'), ('sub', 'LVGET'), b('62c1'), b('6c41'), b('5717'),      # the DNF box: (LEVEL + 12) << 4
    ('s9:', b''), call(PARK_TICK), ('sub', 'VIEWS'), ('sub', 'LVLS'), ('sub', 'LOOKIN'),
    ('', H('fbe2') + BCLO.to_bytes(4, 'little')), b('58e2'), b('6112'), ('bgtu', 's5'),       # r2 = BCLO
    ('s4:', b''), ('', H('fbe2') + SPOTS.to_bytes(4, 'little')), b('58e1'), b('6151'), ('bgtu', 's6'), b('6101'), ('beq', 's7'), b('7871'),       # r1 = SPOTS ; not 0: bset #7, r1
    ('s7:', b''), ('sub', 'INIT'), b('6c32'), b('5721'), ('', bytes([0xC7, 0xE1, SENT])),   # | BCLO on << 3 ; mov.b r1, SENT[r14]
    ('s8:', b''), b('c70709'), ('sub', 'TRACK'), b('6f67'),                # mov.b r7, 9[r0] ; popm
    b('c5000102'), jump(0xFFEDAD8D),                     # the displaced mov.b 1[r0], 2[r0]
    ('s5:', b''), b('f8e400'), b('6602'), ('bra', 's4'), ('s6:', b''), b('f8e400'), b('6601'), ('bra', 's7'),

    # ---- the MAIN/SUB key in dual (0xFFEFDAAE): on to stacked, or straight to single, SQ9PD's own way during an SWR SCAN
    ('NEXTV:', b''), ldb(HIDE), b('611e'), ('bne', 'x1'), jump(0xFFEFDACC), ('x1:', b''), jump(0xFFF89C88),
    # ---- once a frame: stacked while it is hidden (it was up when the setting changed, at power-up, before PMG) becomes dual
    # any other value is OFF: 23d and 23e kept a choice of SCOPE LINE's in this byte, and from there the knob never came to ON
    ('VIEWS:', b''), ldb(HIDE), b('611e'), ('bgtu', 'x3'), ('bne', 'x2'), ldb(VIEW + 1), b('613e'), ('bne', 'x2'),
    ('', H('fbe2') + VIEW.to_bytes(4, 'little')), b('f8e402'), b('f9e40102'), ('x2:', b''), b('02'),
    ('x3:', b''), ('', H('fbe2') + HIDE.to_bytes(4, 'little')), b('f8e400'), b('02'),

    # ---- r6 = receiver: the levels beside its indicators (strip.c, bands.c) into our RAM, five bytes make_main_line.py puts into the frame at data 0x2A:
    # NB | DNR << 4 of SUB, of MAIN, then PROC, the keyer's speed, MONI (0: the mode has none)
    ('LVLS:', b''), b('ef61'), call(NB_OF), b('7ea1'), b('ef61'), call(DNR_OF), b('7eb2'), b('6c41'), b('5721'),
    ('', H('fbe2') + LEVELS.to_bytes(4, 'little')), b('fe06e1'),        # mov.b r1, [r6, r14]
    ('', H('fb12') + PROC_LV.to_bytes(4, 'little')), b('5811'), b('c7e102'), ('', H('fb12') + SPEED.to_bytes(4, 'little')), b('5811'), b('c7e103'),
    b('7eae'), call(MONI_AT), b('7ebe'), b('6101'), ('beq', 'lv4'), b('5811'), ('lv4:', b''), b('c7e104'), b('02'),

    # ---- METER LOOK and C4FM PICTURE: SETUP's knob turns the two RAM bytes, LOOKS keeps them. Once a frame: LOOKS -> RAM; a number nobody knows is 0
    ('LOOKIN:', b''), ('sub', 'INIT'), ('', H('fbf2') + LOOKS.to_bytes(4, 'little')), b('58f1'), b('fd74c180'), ('bne', 'lk0'), b('6601'), ('lk0:', b''),
    b('ef12'), b('64f2'), b('6132'), ('bgtu', 'lk1'), ('lk2:', b''), ('', bytes([0xC7, 0xE2, V_LOOK - RAM])),
    b('6841'), b('6471'), b('6121'), ('bgtu', 'lk3'), ('lk4:', b''), ('', bytes([0xC7, 0xE1, V_PIC - RAM])), b('02'),
    ('lk1:', b''), b('6602'), ('bra', 'lk2'), ('lk3:', b''), b('6601'), ('bra', 'lk4'),
    ('LOOKOUT:', b''), ldb(V_PIC), b('6c4e'), b('ef e1'.replace(' ', '')), ldb(V_LOOK), b('57e1'), b('753180'),      # RAM -> LOOKS, bit 7
    ('', H('fbe2') + LOOKS.to_bytes(4, 'little')), b('c3e1'), b('02'),
    # the display's report of a hold: its new look, 0-3, or picture, 0-2 (style.c); r1 = 0 at the press, as a tap's
    *[x for n in range(7) for x in ((f'LK{n}:', b''), b('66%d2' % (n if n < 4 else n - 4)), ('', H('fb32') + (V_LOOK if n < 4 else V_PIC).to_bytes(4, 'little')), ('bra', 'lk5'))],
    ('lk5:', b''), b('6101'), ('bne', 'lk6'), b('c332'), ('sub', 'LOOKOUT'), b('fb1ab80b'), jump(SAVE_IN), ('lk6:', b''), b('02'),      # 3000 ms, as his menus

    # ---- the box handlers' checks (r1 = receiver): in FM they let Yaesu open its own pick and note it in PICK
    ('ATTQ:', b''), b('7ea6'), b('ef16'), ('sub', 'INIT'), ('', bytes([0xF9, 0xE4, PICK, 0])),
    b('ef61'), ('sub', 'ISFM'), ('bne', 'q9'),
    b('ef61'), call(VHF_OF), b('6111'), ('bne', 'q9'),
    b('ef61'), b('6211'), ('bra', 'q7'),                # PICK = receiver + 1: the ATT pick is BCLO's
    ('q9:', b''), b('ef61'), b('7eb6'), jump(VHF_OF),    # as Yaesu: 1 = greyed
    ('DNFQ:', b''), b('7ea6'), b('ef16'), ('sub', 'INIT'), ('', bytes([0xF9, 0xE4, PICK, 0])),
    b('ef61'), ('sub', 'LVOK'), ('bne', 'q8'),
    b('ef61'), b('6231'),                                # PICK = receiver + 3: the DNF pick is LEVEL's
    ('q7:', b''), ('sub', 'INIT'), ('', bytes([0xC7, 0xE1, PICK])), b('6601'), b('7eb6'), b('02'),
    ('q8:', b''), b('ef61'), b('7eb6'), jump(DNF_OF),    # as Yaesu: 0xFF = greyed

    # ---- r1 = the receiver whose BCLO (PA) or DNR (PD) pick is open, else 0xFF
    ('PA:', b''), b('7ea6'), ('sub', 'INIT'), ('', bytes([0x59, 0xE6, PICK])), b('6016'), b('6116'), ('bgtu', 'p9'),
    b('ef61'), ('sub', 'ISFM'), ('bne', 'p9'),
    b('ef61'), call(VHF_OF), b('6111'), ('bne', 'p9'), ('bra', 'p8'),
    ('PD:', b''), b('7ea6'), ('sub', 'INIT'), ('', bytes([0x59, 0xE6, PICK])), b('6036'), b('6116'), ('bgtu', 'p9'),
    b('ef61'), ('sub', 'LVOK'), ('bne', 'p9'),
    ('p8:', b''), b('ef61'), b('7eb6'), b('02'),
    ('p9:', b''), b('7541ff'), b('7eb6'), b('02'),

    # ---- the frame's highlighted key (r1 = receiver): BCLO or DNR, off 0 / on 1
    ('ATTV:', b''), b('7ea7'), b('ef17'), ('sub', 'PA'), b('7551ff'), ('beq', 'v9'),
    ('', H('fbe2') + BCLO.to_bytes(4, 'little')), b('58e1'), b('7eb7'), b('02'),
    ('v9:', b''), b('ef71'), b('7eb7'), jump(ATT_OF),
    ('DNFV:', b''), b('7ea7'), b('ef17'), ('sub', 'PD'), b('7551ff'), ('beq', 'w9'),
    ('sub', 'LVGET'), b('7eb7'), b('02'),
    ('w9:', b''), b('ef71'), b('7eb7'), jump(DNF_OF),

    # ---- the pick's OFF / ON keys (r1 = Yaesu's key code)
    ('ATTK:', b''), b('7ea7'), b('ef17'), ('sub', 'PA'), b('7551ff'), ('beq', 'y9'),
    ('sub', 'INIT'), b('ef71'), b('7111e0'), b('f9e40600'), ('', H('fbe2') + BCLO.to_bytes(4, 'little')), b('c3e1'),     # not refused just now ; BCLO = code - 32
    b('fb1ab80b'), call(SAVE_IN),                        # saved in 3 s, as a menu item
    ('yb:', b''), b('6611'), call(BEEP), b('7eb7'), b('02'),
    ('y9:', b''), b('ef71'), b('7eb7'), jump(PRESS),
    ('DNFK:', b''), b('7ea7'), b('ef17'), ('sub', 'PD'), b('7551ff'), ('beq', 'z9'),
    b('fd74d101'), b('6612'), b('fd6212'), ('', H('fbe2') + LEV.to_bytes(4, 'little')), b('58e3'), b('5723'),      # r3 = LEV with this receiver's bit set
    b('755728'), ('beq', 'ze'), b('fc3723'),             # 40 ON: so be it; 39 OFF: the bit away again
    ('ze:', b''), b('c3e3'), b('fb1ab80b'), call(SAVE_IN), b('6611'), call(BEEP), b('7eb7'), b('02'),      # saved in 3 s, as a menu item
    ('z9:', b''), b('ef71'), b('7eb7'), jump(PRESS),

    # ---- may I transmit?  r1 = frequency
    ('GATE:', b''), call(MAY_TX), b('6101'), ('bne', 'g0'), b('02'),
    ('g0:', b''), b('7ea6'), ('sub', 'INIT'), b('efe6'),
    ldb(REQ), b('610e'), ('bne', 'g1'),
    b('f9640500'),                                       # key up: the next press is a new one
    ldb(BEEPING), b('610e'), ('bne', 'g8'),
    b('f9640900'), ('bra', 'g8'),                        # the refusal's beep is over
    ('g1:', b''),
    ldb(BCLO), b('610e'), ('beq', 'g8'),               # BCLO off
    b('596e05'), b('610e'), ('bne', 'g8'),               # this press is judged already
    ldb(KEYED), b('610e'), ('bne', 'g8'),                # already transmitting
    b('6621'), call(ACTIVE), b('7ea1'), ('sub', 'ISFM'), b('7eb1'), ('bne', 'g7'),
    b('7ea1'), call(VHF_OF), b('6111'), b('7eb1'), ('bne', 'g7'),
    b('7ea1'), imm(1, T_TXEND), call(T_DONE), b('6101'), b('7eb1'), ('beq', 'g7'),
    call(SQL_SHUT), b('6101'), ('bne', 'g7'),
    b('596e06'), b('610e'), ('beq', 'no'),               # busy; refused just now?
    imm(1, T_AGAIN), call(T_DONE), b('6101'), ('bne', 'no'),
    b('f9640600'),                                       # yes: the second press goes through
    ('g7:', b''), b('f9640501'),
    ('g8:', b''), b('6611'), ('g9:', b''), b('7eb6'), b('02'),
    ('no:', b''), b('f9640601'), b('fb2adc05'), imm(1, T_AGAIN), call(T_START),
    ('', H('fbe2') + LATCH.to_bytes(4, 'little')), b('f8e401'),
    b('f9640901'), b('6631'), call(BEEP), b('6601'), ('bra', 'g9'),

    # ---- r1 = the beep's volume
    ('LVL:', b''), ('sub', 'INIT'), b('59e209'),         # movu.b 9[r14], r2
    ('', H('fbea') + BEEP_LEVEL.to_bytes(2, 'little')), b('58e1'),      # mov.l #, r14 ; movu.b [r14], r1
    b('6102'), ('beq', 'l1'),
    ('', bytes([0x75, 0x51, LEAST])), ('bc', 'l1'), imm(1, LEAST),     # cmp #, r1 ; BGEU
    ('l1:', b''), b('02'),

    # ---- r14 = address of "0 = skip this beep" (r1 kept)
    ('LVA:', b''), ('sub', 'INIT'), b('59ef09'), b('629e'), b('610f'), ('bne', 'l2'),   # movu.b 9[r14], r15 ; add #9, r14
    ('', H('fbea') + BEEP_LEVEL.to_bytes(2, 'little')),
    ('l2:', b''), b('02'),

    # ---- r6 = receiver: keep its frequency if it is the active one, on a CB channel
    ('TRACK:', b''), b('ef61'), call(FREQ_OF),
    b('7012'), num(-CB1), b('7402'), num(CB40 - CB1), ('bgtu', 't9'),          # add #, r1, r2 ; cmp #, r2
    b('ef23'), b('fd78931027'), b('ef34'), b('76141027'), b('4742'), ('bne', 't9'),    # r3 = r2 / 10 kHz, no remainder
    b('755317'), ('bgtu', 't5'),                         # up to channel 23, five steps are no channels: 3, 8, 13, 18, 23
    b('ef34'), b('6224'), b('ef45'), b('fd749505'), b('751505'), b('4754'), ('beq', 't9'),
    ('t5:', b''), b('7ea1'), b('6621'), call(ACTIVE), b('ef12'), b('7eb1'), b('4726'), ('bne', 't9'),
    ('sub', 'INIT'), b('e7e103'),
    ('t9:', b''), b('02'),

    # ---- the CB key: r1 = 1 pressed, 0 released (Yaesu's mode keys act on the release)
    ('k3:', b''), b('6631'), call(BEEP), ('k0:', b''), b('02'),
    ('CBKEY:', b''), b('6101'), ('bne', 'k0'),
    b('fbe2d0b18300'), b('ecee'), b('fbfe761d02'), b('fecefe'), b('61ce'), ('bne', 'k0'),     # the BAND screen is up
    b('fbe2d0b18300'), b('ecee'), b('59eeca'), b('755e22'), ('beq', 'k3'), b('755e23'), ('beq', 'k3'),   # as the AM key
    b('6621'), call(ACTIVE), b('7011') , num(VFO_MEM), b('581e'), b('611e'), ('beq', 'k6'),   # add #, r1, r1 ; movu.b [r1], r14
    b('66b1'), call(BAND_KEY),                           # a memory channel: to the VFO first, as Yaesu's band keys do (else it is detuned, MT)
    ('k6:', b''),
    b('fbe2d0b18300'), b('ecee'), b('fbfe761d02'), b('6655'), b('fe0ef5'),      # MAIN's screen byte: MODE (5), so that
    b('7ea6'), b('fb1a') , ('', K_AM.to_bytes(2, 'little')), call(PRESS),         # the AM key acts as there, and closes it
    b('fbe2d0b18300'), b('ecee'), b('fbfe761d02'), b('fecefe'), b('615e'), ('bne', 'k5'),     # refused: still open,
    b('fbe2d0b18300'), b('ecee'), b('fbfe761d02'), b('66c5'), b('fe0ef5'),      # so BAND (12) again
    ('k5:', b''),
    ('sub', 'INIT'), b('ede603'), b('6106'), ('bne', 'k1'), b('fb62'), num(CB19),             # mov.l 12[r14], r6
    ('k1:', b''), b('71e21b'), b('6693'),                # r2 = behind the 9 digits
    ('k2:', b''), b('ef64'), b('ef65'), b('fd74950a'), b('ef51'), b('75110a'), b('4314'), b('753430'),
    b('7122ff'), b('c324'), b('ef56'), b('6013'), ('bne', 'k2'),
    b('6641'), call(ACTIVE), b('ef16'), b('6621'), call(ACTIVE), b('4761'), b('6643'), ('beq', 'k4'), b('6653'),
    ('k4:', b''), ('', H('fbe2') + CAT_ERROR.to_bytes(4, 'little')), b('f8e400'),
    ('sub', 'INIT'), b('71e110'), b('6612'), call(TUNE), b('7eb6'),
    ldb(CAT_ERROR), b('610e'), ('beq', 'k8'),
    ('', H('fbe2') + CAT_ERROR.to_bytes(4, 'little')), b('f8e400'),
    b('6631'), call(BEEP), b('02'),
    ('k8:', b''), b('66f5'), scr(LIT, 5, True), scr(CURSOR, 5, True), b('02'),   # CB lit and framed until the window closes (the AM key moved the frame)

    # ---- the BAND window opens: r1 = its lit key and the frame's, CB (15) on 26.96-27.41 MHz (r6 kept)
    ('BANDOF:', b''), call(BAND_OF), b('61b1'), ('bne', 'n9'), b('6621'), call(ACTIVE), call(FREQ_OF),
    b('7012'), num(-CB_LO), b('7402'), num(CB_HI - CB_LO), b('66b1'), ('bgtu', 'n9'), b('66f1'),
    ('n9:', b''), b('02'),

    # ---- BAND's part of the frame: lit key, 0, the red frame's key.  DISPLAY drops a frame with a key above 14 or
    # a low nibble in the 0 (0xC8E00): so CB goes out as 70/GEN or 430, with a flag in the high one (bit 4 framed, 5 lit).
    ('BANDF:', b''), scr(LIT, 1), scr(CURSOR, 2), b('6603'),
    b('61f1'), ('bne', 'f1'), b('66b1'), b('7853'),
    ('f1:', b''), b('61f2'), ('bne', 'f2'), b('66e2'), b('7843'),
    ('f2:', b''), b('fbe2c0b50100'), b('cbe13c01'), b('cbe33d01'), b('cbe23e01'), b('6704'),

    # ---- FUNC pressed in the BAND window: on CB, its key
    ('KPRESS:', b''), scr(CURSOR, 14), b('61fe'), ('bne', 'p1'), b('6601'), ('sub', 'CBKEY'), b('6702'),
    ('p1:', b''), b('fbe2d0b18300'), jump(0xFFEF1933),

    # ---- a band key tapped (Yaesu's 0xFFEEEE57, in place of its beep): tune now, not when its timer closes the window
    # (0xFFF303C8); the window stays CLOSE_MS, as MODE's, and the close finds nothing left to do (r1 = 1)
    ('BANDTAP:', b''), call(BEEP), scr(CURSOR, 1), call(COMMIT), b('6605'), scr(PICKED, 5, True), b('02'),

    # ---- the filter box or the signal panel touched in FM and C4FM (Yaesu's 0xFFEF4FD3): no MODE CHECK banner, no error beep
    #.  The banner also took the place of an open window (BAND, MODE, a value box): that is closed here
    ('NOCHECK:', b''), scr(SCREEN, 1), b('75519e'), ('beq', 'nc1'), call(0xFFF303C8), ('nc1:', b''), jump(0xFFEF5053),

    # ---- a SETUP key's category count (Yaesu's 0xFFF1A099) walks the item records in the order they were registered and
    # counts each change of category: items added after Yaesu's (ours: DIGITAL VOICE DECODER, BUSY CH LOCKOUT; SQ9PD's SCOPE
    # items) counted their category twice, and MULTI walked on past the last key into another key's categories (RADIO SETTING
    # past WIRES-X: CW's two, an empty list; the radio hung there for seconds).  A category counts only above the last counted.
    # 7[r0] = the last counted (255: none yet), r14 = the record
    ('CATN:', b''), b('b189'), b('7551ff'), ('beq', 'c1'),   # movu.b 7[r0], r1 ; cmp #255, r1
    b('45e104'), ('bc', 'c2'),                           # cmp 4[r14].b, r1: last >= this one, not a new category
    ('c1:', b''), jump(0xFFF1A0EF),
    ('c2:', b''), jump(0xFFF1A14F),

    # ---- the BUSY CH LOCKOUT menu item: registered after SQ9PD's last SCOPE item, with Yaesu's own routines.
    # (AMMETER, SCOPE SPOTS and SCOPE GRID were here until they got cells on FUNC's CUSTOM page: make_main_custom.py)
    ('MENU:', b''), call(REGISTER),                      # SQ9PD's last item, as before (r1 = its record)
    ('sub', 'INIT'),
    b('710104'), b('fb22'), ('abs', 'BLREC'), b('fb363c'), b('7f8f'),     # add #4, r0, r1 (the caller's buffer) ; mov.l #rec, r2 ; mov.l #60, r3 ; smovf
    b('710104'), call(REGISTER),
    b('710104'), b('fb22'), ('abs', 'LVREC'), b('fb363c'), b('7f8f'), b('710104'), call(REGISTER),
    b('710104'), b('fb22'), ('abs', 'HVREC'), b('fb363c'), b('7f8f'), b('710104'), call(REGISTER),
    b('710104'), b('fb22'), ('abs', 'MLREC'), b('fb363c'), b('7f8f'), b('710104'), call(REGISTER), b('710104'), b('fb22'), ('abs', 'CPREC'), b('fb363c'), b('7f8f'), b('710104'), call(REGISTER),
    b('710104'), b('fb22'), ('abs', 'AMREC'), b('fb363c'), b('7f8f'), b('710104'), call(REGISTER), b('02'),
    ('HVKNOB:', b''), ('', H('fb32') + HIDE.to_bytes(4, 'little')), b('6612'), b('6601'), jump(KNOB_STEP),
    *formatter('HVTEXT', HIDE, 'ONOFF', ONOFF), ('HVREC:', b''), ('', bytes(60)),
    ('BLKNOB:', b''), ('', H('fb32') + BCLO.to_bytes(4, 'little')), b('6612'), b('6601'), jump(KNOB_STEP),       # the BCLO box's own switch
    *formatter('BLTEXT', BCLO, 'ONOFF', ONOFF),
    ('ONOFF:', b''), ('', table(ONOFF)),
    ('LVKNOB:', b''), ('', H('fb32') + LEV.to_bytes(4, 'little')), b('6632'), b('6601'), jump(KNOB_STEP),
       *formatter('LVTEXT', LEV, 'LVNAMES', LVNAMES), ('LVNAMES:', b''), ('', table(LVNAMES)), ('LVREC:', b''), ('', bytes(60)),
    ('MLKNOB:', b''), ('', H('fb32') + V_LOOK.to_bytes(4, 'little')), b('6632'), b('6601'), call(KNOB_STEP), ('sub', 'LOOKOUT'), b('02'),
    *formatter('MLTEXT', V_LOOK, 'MLNAMES', LOOK_NAMES), ('MLNAMES:', b''), ('', table(LOOK_NAMES)), ('MLREC:', b''), ('', bytes(60)),
    ('CPKNOB:', b''), ('', H('fb32') + V_PIC.to_bytes(4, 'little')), b('6622'), b('6601'), call(KNOB_STEP), ('sub', 'LOOKOUT'), b('02'),
    *formatter('CPTEXT', V_PIC, 'CPNAMES', PIC_NAMES), ('CPNAMES:', b''), ('', table(PIC_NAMES)), ('CPREC:', b''), ('', bytes(60)),
    # AMMETER, bits 0-1 of its byte (it made room on FUNC's CUSTOM page for the theme set): by way of a byte of our RAM
    ('AMIN:', b''), ldb(AMMETER), b('643e'), ('', H('fbf2') + AMPV.to_bytes(4, 'little')), b('c3fe'), b('02'),
    ('AMKNOB:', b''), ('sub', 'AMIN'), ('', H('fb32') + AMPV.to_bytes(4, 'little')), b('6632'), b('6601'), call(KNOB_STEP),
    ldb(AMPV), b('efe1'), ldb(AMMETER), b('752efc'), b('571e'), ('', H('fbf2') + AMMETER.to_bytes(4, 'little')), b('c3fe'), b('02'),
    ('AMTEXT:', b''), ('sub', 'AMIN'), *formatter('AMTXT2', AMPV, 'AMNAMES', AMPS), ('AMNAMES:', b''), ('', table(AMPS)), ('AMREC:', b''), ('', bytes(60)),
    ('BLREC:', b''), ('', bytes(60)),                   # filled in by main(): it needs the addresses above
]


def assemble():
    """mm.assemble plus calls: `call`/`jump` to an address, `sub` to a label."""
    size = lambda k, v: 4 if k in ('call', 'jump', 'sub', 'abs') else (3 if k.endswith('.w') else 2) if k in mm.OP else len(v)
    labels, pc = {}, 0
    names = [k for k, _ in prog if k.endswith(':')]; assert len(names) == len(set(names)), 'a label twice'
    for k, v in prog:
        if k.endswith(':'): labels[k[:-1]] = pc
        else: pc += size(k, v)
    out = bytearray()
    for k, v in prog:
        if k.endswith(':'): continue
        pc = len(out)
        if k == 'abs': out += (BASE + labels[v]).to_bytes(4, 'little')
        elif k in ('call', 'jump', 'sub'):
            to = labels[v] if k == 'sub' else v - BASE
            out += bytes([4 if k == 'jump' else 5]) + (to - pc & 0xFFFFFF).to_bytes(3, 'little')
        elif k in mm.OP: out += bytes([mm.OP[k]]) + (labels[v] - pc).to_bytes(1 + k.endswith('.w'), 'little', signed=True)
        else: out += v
    return bytes(out), {k: BASE + v for k, v in labels.items()}


def main(show=False):
    code, at = assemble()
    for tag, menu, cat, index, name, value, last in (('BL', 0, 2, 36, menu_name('BUSY CH LOCKOUT').encode(), BCLO, 1),
            ('LV', 0, 2, 37, menu_name('VOICE LEVELER').encode(), LEV, 3),      # RADIO SETTING, MODE FM
            ('HV', 3, 16, 8, menu_name('HIDE STACKED VIEW').encode(), HIDE, 1),       # DISPLAY SETTING, DISPLAY, after LED DIMMER
            ('AM', 3, 16, 9, b'AMMETER', AMPV, 3),
            ('ML', 3, 22, 0, menu_name('METER LOOK').encode(), V_LOOK, 3), ('CP', 3, 22, 1, menu_name('C4FM PICTURE').encode(), V_PIC, 2)):      # METER, above SQ9PD's four of GHOST
        rec = bytearray(bytes([1, 0, 0, menu, cat, index]) + name.ljust(21) + bytes(33))
        for o, v in ((28, at[tag + 'TEXT']), (32, at[tag + 'KNOB']), (36, ITEM_F3), (48, value)): rec[o:o + 4] = v.to_bytes(4, 'little')
        rec[42] = last; rec[55] = 1                         # last value; as SQ9PD's and Yaesu's records
        at_rec = at[tag + 'REC'] - BASE
        assert code[at_rec:at_rec + 60] == bytes(60)
        code = code[:at_rec] + bytes(rec) + code[at_rec + 60:]
    assert BASE + len(code) <= 0xFFF8E000                # SETUP's DEFAULT key (main_default.py)
    if show:
        cpu = RXCPU(); buf = cpu.map(BASE & ~0xFFF, 0x2000)
        C.memmove(C.addressof(buf) + (BASE & 0xFFF), code, len(code)); print(cpu.dis(BASE, 330))
        print({k: hex(v) for k, v in at.items() if k.isupper()})
    to = lambda op, site, label: (bytes([op]) + (at[label] - site & 0xFFFFFF).to_bytes(3, 'little')).hex()
    runs = [['0xFFEDAD89', 'c5000102', to(4, 0xFFEDAD89, 'STAT')],
            ['0xFFEF5C38', '05b1f8fe', to(5, 0xFFEF5C38, 'ATTQ')],     # the box handlers' checks, upper and lower row
            ['0xFFEF5D83', '0566f7fe', to(5, 0xFFEF5D83, 'ATTQ')],
            ['0xFFEF61F6', '05aa0ffd', to(5, 0xFFEF61F6, 'DNFQ')],
            ['0xFFEF6321', '057f0efd', to(5, 0xFFEF6321, 'DNFQ')],
            ['0xFFEDD1A0', '058b9afe', to(5, 0xFFEDD1A0, 'ATTV')],     # the frame's highlighted key
            ['0xFFEDD2B4', '05ec9efe', to(5, 0xFFEDD2B4, 'DNFV')],
            ['0xFFEF6607', '05fe7bff', to(5, 0xFFEF6607, 'ATTK')],     # the pick's OFF / ON keys
            ['0xFFEF6638', '05cd7bff', to(5, 0xFFEF6638, 'ATTK')],
            ['0xFFEF67A3', '05627aff', to(5, 0xFFEF67A3, 'DNFK')],
            ['0xFFEF67EB', '051a7aff', to(5, 0xFFEF67EB, 'DNFK')],
            ['0xFFED10C6', '05166eff', to(5, 0xFFED10C6, 'GATE')],
            ['0xFFF0CC33', 'fbeacc4a', to(5, 0xFFF0CC33, 'LVA')],
            ['0xFFF32A0F', '5ae17b36', to(5, 0xFFF32A0F, 'LVL')],
            ['0xFFEFDAAE', '04dac108', to(4, 0xFFEFDAAE, 'NEXTV')],    # MAIN/SUB, dual to stacked
            ['0x%08X' % LAST_ITEM, '0555ccf7', to(5, LAST_ITEM, 'MENU')],
            ['0x%08X' % (KEYS + 4 * K_CB), NOTHING.to_bytes(4, 'little').hex(), at['CBKEY'].to_bytes(4, 'little').hex()],
            *[['0x%08X' % (KEYS + 4 * (W_LOOK + n)), NOTHING.to_bytes(4, 'little').hex(), at[f'LK{n}'].to_bytes(4, 'little').hex()] for n in range(7)],
            *[['0x%08X' % (0xFFF895F0 + 60 * n), '01000003%02x%02x' % (22, n), '01000003%02x%02x' % (22, n + 2)] for n in range(4)],      # GHOST's, two rows down
            ['0xFFEFBEE8', '05a356ff', to(5, 0xFFEFBEE8, 'BANDOF')],
            ['0xFFEDD4EF', 'fbe2c0b1', to(4, 0xFFEDD4EF, 'BANDF')],
            ['0xFFEF192D', 'fbe2d0b1', to(4, 0xFFEF192D, 'KPRESS')],
            ['0xFFF2D0CC', '0e', '0f'],                                # the FUNC knob goes one key further, to CB
            ['0xFFEF503D', '66c3fb22', to(4, 0xFFEF503D, 'NOCHECK')],  # a tap or hold on the filter box in FM and C4FM: no MODE CHECK
            ['0xFFEEEF2A', '05d376fb', to(5, 0xFFEEEF2A, 'BANDTAP')],  # a band key tunes when tapped
            # the BAND and MODE windows close this long after a tap, 1000 ms at Yaesu's.  The second one is only
            # the 19 MODE keys (codes 0x120-0x132), and CB, which presses AM
            ['0xFFEEEF22', 'e803', CLOSE_MS.to_bytes(2, 'little').hex()], ['0xFFEEE4B1', 'e803', CLOSE_MS.to_bytes(2, 'little').hex()],
            ['0xFFF1A0E8', 'b18945e1042062', to(4, 0xFFF1A0E8, 'CATN') + '030303'],   # each SETUP key's category count
            ['0x%08X' % BASE, 'ff' * len(code), code.hex()]]
    out = ROOT / 'patches/kn0me/main/040_fm_boxes.json'
    out.write_text(json.dumps({
        'name': 'BCLO and DNR boxes, CB key, BUSY CH LOCKOUT menu item (MAIN)',
        'description': 'In FM the greyed DNF box opens Yaesu\'s OFF / ON pick for DNR, and on VHF/UHF the greyed ATT box '
                       'opens its pick for a busy channel lockout. CB key on the BAND screen. SCOPE SPOTS goes out as bit 7 of the AGC byte. MODE FM > BUSY CH LOCKOUT. Built by tools/dev/make_main_boxes.py.',
        'runs': runs}, indent=1) + '\n')
    print(len(code), 'bytes ->', out.relative_to(ROOT))


if __name__ == '__main__':
    main('-v' in sys.argv)
