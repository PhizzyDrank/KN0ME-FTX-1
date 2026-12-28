@ The inner loops of fast.c, and the way into the flat scope's trace.  ldm / stm on word-aligned addresses only: the
@ framebuffer is strongly ordered memory.
    .syntax unified
    .arm
    .section .text.hook, "ax"

@ Image 0xC88EC, in the flat trace's painter (0xC8898): its heights are ready at sp, r0 = sp + x (the first one),
@ r6 = fb, r7 = y, r4 = x, r9 = x + w (> x), r5 = rows.  Its two nested loops become one call; on at its exit, 0xC899C.
    .global chaotic_flat_hook
    .type   chaotic_flat_hook, %function
chaotic_flat_hook:
    add     r1, r7, r5                  @ its bottom row and the tick, for the green RX marker's line (hook_marker.S)
    ldr     r3, =0x607C05BC
    ldr     r3, [r3]
    ldr     r2, =chaotic_trace_seen
    stmia   r2, {r1, r3}
    mov     r1, #800
    mla     r1, r7, r1, r4
    add     r1, r6, r1, lsl #1          @ the first pixel
    sub     r2, r9, r4                  @ w
    mov     r3, r5                      @ rows
    ldr     r12, =0x604C89A4            @ Yaesu's literal: where the trace's colour is
    ldr     r12, [r12]
    ldrh    r12, [r12]
    sub     sp, sp, #8
    str     r12, [sp]
    str     r4, [sp, #4]                @ x
    bl      chaotic_flat
    add     sp, sp, #8
    ldr     pc, =0x604C899C
    .ltorg

@ Image 0x247EC, in the painter of the filter's live spectrum (0x247A8): heights at sp, r7 = fb, r5 = y * 800, r8 = x,
@ r4 = w, r9 = rows (> 0), [sp, #200] = the rows' colours, r6 = the picture's size (2, 3: every other height).
    .global chaotic_filter_hook
    .type   chaotic_filter_hook, %function
chaotic_filter_hook:
    mov     r0, sp
    add     r1, r5, r8
    add     r1, r7, r1, lsl #1
    mov     r2, r4
    mov     r3, r9
    ldr     r12, [sp, #200]
    sub     r6, r6, #2
    cmp     r6, #1
    movls   r6, #2
    movhi   r6, #1
    sub     sp, sp, #8
    str     r12, [sp]
    str     r6, [sp, #4]
    bl      chaotic_filter_trace
    add     sp, sp, #8
    ldr     pc, =0x60424860
    .ltorg

@ Image 0xC8A00, in the AF-FFT's painter, its loop along a row: r9 = heights, r5 = fb, ip = the row's first pixel, r1 = x,
@ r2 = x + w, r8 = rows, r4 = the row, r0 = its colour (A-COLOR's hook just before).  r2 and ip stay for the next row.
    .global chaotic_af_row_hook
    .type   chaotic_af_row_hook, %function
chaotic_af_row_hook:
    push    {r2, r12}
    sub     sp, sp, #8
    stm     sp, {r0, r4}                @ colour, row
    sub     r2, r2, r1                  @ w
    add     r1, r1, r12
    add     r1, r5, r1, lsl #1
    sub     r3, r8, r4                  @ threshold
    mov     r0, r9
    bl      chaotic_af_row
    add     sp, sp, #8
    pop     {r2, r12}
    ldr     pc, =0x604C8A34

@ Image 0xC83B0, in the oscilloscope's painter: r3 = heights, r7 = fb, r9 = y * 800, r5 = x, ip = x + w, r8 = rows,
@ r0 = colour (A-COLOR's hook just before).
    .global chaotic_osc_hook
    .type   chaotic_osc_hook, %function
chaotic_osc_hook:
    sub     sp, sp, #8
    str     r0, [sp]
    mov     r0, r3
    add     r1, r5, r9
    add     r1, r7, r1, lsl #1
    sub     r2, r12, r5
    mov     r3, r8
    bl      chaotic_osc
    add     sp, sp, #8
    ldr     pc, =0x604C841C
    .ltorg

@ (d, lows, highs, row twice, [sp] = colour twice, fours): 4 pixels a turn
    .global chaotic_osc_row
    .type   chaotic_osc_row, %function
chaotic_osc_row:
    push    {r4-r11, lr}
    ldr     r4, [sp, #36]
    ldr     r5, [sp, #40]
    mov     lr, #0
1:  ldm     r1!, {r6, r7}
    ldm     r2!, {r8, r9}
    usub16  r10, r3, r6                 @ GE: the row is at or above the low
    sel     r6, r4, lr
    usub16  r10, r8, r3                 @ GE: and at or under the high
    sel     r6, r6, lr
    usub16  r10, r3, r7
    sel     r7, r4, lr
    usub16  r10, r9, r3
    sel     r7, r7, lr
    subs    r5, r5, #1
    stm     r0!, {r6, r7}
    bne     1b
    pop     {r4-r11, pc}

@ (d, heights, threshold twice, colour twice, [sp] = eights): 8 pixels a turn, each colour or black
    .global chaotic_flat_row
    .type   chaotic_flat_row, %function
chaotic_flat_row:
    push    {r4-r8, lr}
    ldr     r12, [sp, #24]
    mov     lr, #0
1:  ldm     r1!, {r4-r7}
    usub16  r8, r4, r2                  @ GE where the height reaches this row
    sel     r4, r3, lr
    usub16  r8, r5, r2
    sel     r5, r3, lr
    usub16  r8, r6, r2
    sel     r6, r3, lr
    usub16  r8, r7, r2
    sel     r7, r3, lr
    subs    r12, r12, #1
    stm     r0!, {r4-r7}
    bne     1b
    pop     {r4-r8, pc}

@ (d, colour twice, eights)
    .global chaotic_fill_row
    .type   chaotic_fill_row, %function
chaotic_fill_row:
    push    {r4, lr}
    mov     r3, r1
    mov     r12, r1
    mov     lr, r1
1:  subs    r2, r2, #1
    stm     r0!, {r1, r3, r12, lr}
    bne     1b
    pop     {r4, pc}
