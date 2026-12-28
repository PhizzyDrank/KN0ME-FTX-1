@ FREQUENCY COLOR: entries from the stock code (see freq.h).
    .syntax unified
    .arm
    .section .text.hook, "ax"
    .macro  entry name
    .global \name
    .type   \name, %function
\name:
    .endm

@ digit painter(now, before, force, slot), image 0x3F330
entry freq_painter_hook
    push    {r0, r1, r3, lr}
    mov     r1, r2
    mov     r2, r3
    bl      freq_digits_begin
    mov     r2, r0
    pop     {r0, r1, r3, lr}
    push    {r0-r8, r9, r10, r11, lr}   @ the two displaced instructions
    mov     r6, r0
    ldr     pc, =0x6043F338

@ colour code (r0) -> RGB565, image 0x3F090.  Callers count on every other register.
entry freq_tint_hook
    push    {r1-r3, r12, lr}
    sub     sp, sp, #4
    bl      freq_tint
    add     sp, sp, #4
    pop     {r1-r3, r12, pc}

@ the two digit routines' entries (digits, frame byte 0xA7, places, masks), images 0x3EF58 and 0x3F0C8: their first two instructions, then on
    .macro  giga name, keep, move, on
entry \name
    push    {r0-r3, r12, lr}
    mov     r1, r2
    bl      freq_giga
    pop     {r0-r3, r12, lr}
    push    {\keep}
    mov     \move, r0
    ldr     pc, =\on
    .endm
    giga    freq_line_one, "r4-r11, lr", r9, 0x6043EF60
    giga    freq_line_two, "r0-r11, lr", r7, 0x6043F0D0

@ the twelve sprite calls of the two digit routines: (fb, y, x, mask, [sp] colour);
@ there r5 = position table, r8 = the line's large masks
entry freq_digit_hook
    ldr     r12, [sp]
    push    {lr}
    sub     sp, sp, #12
    str     r12, [sp]
    str     r5, [sp, #4]
    str     r8, [sp, #8]
    bl      freq_digit
    add     sp, sp, #12
    pop     {pc}

@ D-COLOR(now, before, force), image 0x3A9D0: the C routine takes over
entry freq_dialog_hook
    ldr     r12, =freq_dialog
    bx      r12

@ the painter's tag call (0x3F6A0, bl 0x3F264): tag, slot; r8 = frame byte 0xA7, [sp, #0x8c] = fb
entry freq_tag_hook
    push    {r4, lr}
    mov     r2, r8
    ldr     r3, [sp, #8 + 0x8c]
    bl      freq_tag
    pop     {r4, pc}

@ the painter's name compare (0x3F93C, blx memcmp): new, old, 26; r4 = slot, r8 = frame byte 0xA7
entry freq_name_cmp_hook
    push    {r4, lr}
    sub     sp, sp, #8
    str     r4, [sp]
    mov     r3, r8
    bl      freq_name_cmp
    add     sp, sp, #8
    pop     {r4, pc}

@ the painter's name text (0x3F9D4, bl 0x23D64): its stack arguments stay as they are
entry freq_name_draw_hook
    push    {r0-r4, lr}
    mov     r0, r1
    mov     r1, r8
    bl      freq_name_text
    pop     {r0-r4, lr}
    ldr     r12, [sp, #0xc]                 @ its x: 402 and 404 (slots 7 and 4) are his; in our headers src/mem_row.c writes the name
    bic     r12, r12, #6
    cmp     r12, #400
    bxne    lr
    ldr     r12, =0x60423D64
    bx      r12

@ A-COLOR (af.c).  The AF-FFT's bars, per row (0xC89FC, mov r3, #0): r4 = the row; r0 = the colour
    .section .af, "ax"
entry af_bar_hook
    ldr     r3, =af_bars
    add     r3, r3, r4, lsl #1
    ldrh    r0, [r3]
    mov     r3, #0
    bx      lr

@ the oscilloscope's trace (0xC83AC, movw r0, #0x65F)
entry af_osc_hook
    ldr     r0, =af_osc
    ldrh    r0, [r0]
    bx      lr
