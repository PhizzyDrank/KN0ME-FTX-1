"""MAIN -> DISPLAY link: a frame still being sent is never overwritten by the next.  Writes patches/kn0me/main/070_frame_gap.json.

Yaesu's link task (0xFFED51CA) starts a frame, then sets timer 0x71 to a fixed 30 ms; when it runs out the next frame is copied into
the same transmit buffer (0x1AD46).  At 115200 baud a 384-byte frame (cmd 0x33) lasts 33 ms, so the next one overwrote its tail, checksum
included, and DISPLAY refused it (NAK 15 02 33).  Stock rarely sends two in a row that fast; our live meter readings do.
Two changes.  The pause is length * 3 / 32 ms, at least Yaesu's 30: 36 ms for 384 bytes, 53 for 571; frames up to 330 bytes are as before.
And the task waits for an idle line (0xFFEA6D1E = 1) before it copies: Yaesu asks only afterwards.  A 5-byte answer to a touch, sent between
two long frames, delays the second by 2 ms, enough for the third to cut it.  Both places that copy are covered: new frame and repeat.
Found by tools/dev/monkey.py, seed 11.

And a frame that waits is not overwritten either.  The queue holds one frame: FULL (0x3C8EF) keeps the UI loop (0xFFED5BE2) from making another,
PEND (0x3C8F0) says one waits to go out.  Yaesu clears FULL when an ACK comes, also when that ACK is for the frame before and a new one waits:
the UI loop then wrote the next state frame over it.  A state frame is no loss, the next one says more; a piece of an SD card file (cmd 0x45) is.
One in 80 with SQ9PD's MAIN, up to one in three with ours, which sends more state frames.  Now an ACK, and giving up after three tries, set
FULL to PEND: one instruction each, in place.

    .venv/bin/python tools/dev/make_main_link.py"""
import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]; OUT = ROOT / 'patches/kn0me/main/070_frame_gap.json'
BASE, SITE, SET_TIMER = 0xFFF91300, 0xFFED5265, 0xFFEA517C
GATES, TIMER_DONE, IDLE = (0xFFED51EA, 0xFFED5168), 0xFFEA51F5, 0xFFEA6D1E     # the timer tests just before the two copies: 0 = not now
#         # blank flash after 060; the bsr.a that sets timer 0x71; r1 timer, r2 ms
rel = lambda op, at, to: (bytes([op]) + (to - at & 0xFFFFFF).to_bytes(3, 'little')).hex()
CLEARS, CLEAR, KEEP = (0xFFED4FE6, 0xFFED519B), 'f8e400', 'c1ee01'      # r14 = FULL: mov.b #0, [r14] -> mov.b 1[r14], [r14]
CODE = ('5d0304'        # movu.w 8[r0], r3     the frame's length: the caller's 4[r0], under our return address
        '6333' '6853'   # mul #3, r3 ; shlr #5, r3
        '75531e' '2504' # cmp #30, r3 ; bleu   (never shorter than Yaesu's)
        'ef32')         # mov.l r3, r2
CODE += rel(0x04, BASE + len(CODE) // 2, SET_TIMER)                  # bra.a
GATE = BASE + len(CODE) // 2; g = rel(0x05, GATE, TIMER_DONE) + '6101' + '200c'      # bsr.a ; cmp #0, r1 ; beq ret
g += rel(0x05, GATE + len(g) // 2, IDLE) + '6111' + '2004' + '6601' + '02'            # bsr.a ; cmp #1, r1 ; beq ret ; mov.l #0, r1 ; ret: rts
CODE += g
if __name__ == '__main__':
    OUT.write_text(json.dumps({'name': 'Link to DISPLAY: a frame on the line is never overwritten (MAIN)',
        'description': 'A 384-byte state frame lasts 33 ms; Yaesu writes the next one over it after 30. And an ACK no longer frees the queue while a newer frame waits in it. Built by tools/dev/make_main_link.py.',
        'runs': [['0x%08X' % SITE, rel(0x05, SITE, SET_TIMER), rel(0x05, SITE, BASE)]] + [['0x%08X' % a, rel(0x05, a, TIMER_DONE), rel(0x05, a, GATE)] for a in GATES] + [['0x%08X' % a, CLEAR, KEEP] for a in CLEARS] + [['0x%08X' % BASE, 'ff' * (len(CODE) // 2), CODE]]}, indent=1) + '\n')
    print(len(CODE) // 2, 'bytes ->', OUT.relative_to(ROOT))
