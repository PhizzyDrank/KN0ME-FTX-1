@ SCOPE GRID (scope_grid.c): the two line calls in Yaesu's flat scope grid painter (0x3D618), sent here by
@ tools/redesign.py CALLS.  There r5 = the line's number, r8 = the scope's kind, r0-r3 = fb, y, x, length,
@ [sp] = thickness, [sp, #4] = colour.  Both are set again before every call, so [sp] can carry the number.  Look 0 is Yaesu's: on to the stock routine with nothing touched.
    .syntax unified
    .thumb
    .section .text.hook, "ax"

@ Kinds 2 and 3 are MULTI's oscilloscope and AF-FFT: measuring grids, always Yaesu's.
    .macro  stock_if_not_ours to
    ldr     r12, =chaotic_grid_look
    ldrb    r12, [r12]
    cmp     r12, #0
    it      ne
    cmpne   r8, #2
    it      ne
    cmpne   r8, #3
    it      eq
    ldreq   pc, =\to
    .endm

    .global chaotic_grid_v_hook
    .type   chaotic_grid_v_hook, %function
    .thumb_func
chaotic_grid_v_hook:
    stock_if_not_ours 0x60462AD0
    str     r5, [sp]
    b.w     chaotic_grid_v

@ the horizontals' call goes through SQ9PD's 0x2CA400, which leaves out every second one in the band scope
    .global chaotic_grid_h_hook
    .type   chaotic_grid_h_hook, %function
    .thumb_func
chaotic_grid_h_hook:
    stock_if_not_ours 0x606CA400
    tst     r5, #1
    it      ne
    bxne    lr
    str     r5, [sp]
    b.w     chaotic_grid_h
    .ltorg

@ Image 0x2C3A74: SQ9PD's grid for EXPAND, drawn over the trace with every update (its only caller: 0x2CA060).
@ With a look of ours it is left out: ours is on GR0, under the trace, and only looked after (chaotic_grid_over).
    .arm
    .global chaotic_grid_over_hook
    .type   chaotic_grid_over_hook, %function
chaotic_grid_over_hook:
    ldr     r12, =chaotic_grid_look
    ldrb    r12, [r12]
    cmp     r12, #0
    ldrne   pc, =chaotic_grid_over
    push    {r4-r11, lr}                @ the two displaced instructions
    add     r11, sp, #0x1c
    ldr     pc, =0x606C3A7C
    .ltorg
