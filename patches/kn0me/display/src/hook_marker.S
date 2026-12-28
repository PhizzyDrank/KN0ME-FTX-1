@ The scope's markers (Yaesu's routine 0x27118, r1 = the scope's mode at [sp, #0x48]: 0 CENTER, 1 CURSOR, 2 FIX;
@ sb = the receive frequency, r5 = the transmit frequency).  In CENTER Yaesu draws only the red TX marker, so with a
@ repeater shift (ARS) or split, the TX off the span, only the red T at the edge was left and nothing at the centre.
@ Its FIX path (0x274D0) draws the green RX marker and line first, then the same red marker or T: CENTER goes there
@ whenever TX and RX differ.  Sent here by tools/redesign.py BRANCHES, in place
@ of 0x273C8's b to SQ9PD's 0x2CB5C0, which goes on as before otherwise (it re-reads r0).
    .syntax unified
    .arm
    .section .text.hook, "ax"
    .global chaotic_rx_marker_hook
    .type   chaotic_rx_marker_hook, %function
chaotic_rx_marker_hook:
    ldr     r0, [sp, #0x48]
    cmp     r0, #0
    bne     1f
    cmp     r9, r5
    ldrne   pc, =0x604274D0
1:  ldr     pc, =0x606CB5C0
    .ltorg

@ The green RX marker's line (Yaesu's FIX path 0x274D0 and split path 0x273EC; also CENTER with a shift, above).
@ Yaesu draws it at a fixed 80 rows from the scope's top (r7 >> 16, Yaesu's table), and SQ9PD moved only the red line
@ to its own spectrum heights (0x2C440C): with SQ9PD's tap on the waterfall the spectrum is 111, 83 or 55 rows, and the
@ green line stopped 31 rows short of the bottom or ran 25 into the waterfall.  Called in place of SQ9PD's `bl 0x2CA1C0` (r1 = the scope's top) just before the line's fill (image 0x27464,
@ 0x27554; tools/redesign.py CALLS), r3 = Yaesu's height: the short line now ends on the flat trace's bottom row, as
@ painted this tick or the last two (chaotic_flat_hook).  Yaesu's long line down the waterfall ([0x607C09C8] single,
@ [0x607C09D0] dual) and the 3D scope (no flat trace) keep Yaesu's height.
    .global chaotic_green_line
    .type   chaotic_green_line, %function
chaotic_green_line:
    ldr     r1, =0x606C3C31             @ SQ9PD's scope top, as 0x2CA1C0
    ldrb    r1, [r1]
    push    {r0, r2}
    ldr     r0, =0x607C09C8
    ldrh    r2, [r0]
    cmp     r3, r2
    ldrhne  r2, [r0, #8]
    cmpne   r3, r2
    beq     9f
    ldr     r0, =chaotic_trace_seen
    ldmia   r0, {r0, r2}                @ bottom, tick
    ldr     r12, =0x607C05BC
    ldr     r12, [r12]
    sub     r12, r12, r2
    cmp     r12, #2
    bhi     9f
    subs    r0, r0, r1
    movgt   r3, r0
9:  pop     {r0, r2}
    bx      lr
    .ltorg
