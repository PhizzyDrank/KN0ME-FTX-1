@ Yaesu's words for what is on: ours instead, in boxes beside the mode key (strip.c) and above the scope (bands.c).  All veneers replace 8 bytes with "ldr pc,[pc,#-4]; .word veneer" (tools/redesign.py HOOKS).
    .syntax unified
    .arm
    .section .text.hook, "ax"

@ Image 0x3FF40, in Yaesu's header tag routine (0x3FE38; r5 = the layout slot, r0 = the slot's new tag byte, fb at
@ [sp, #0x20]), reached when the tag byte changed or a redraw is forced: "cmp r5,#4; cmpne r5,#7", then "beq 0x400B4"
@ skips the tags (NB, DNR, the squelch ring, the tone word, +-).  In the slots of single (0, 1: MAIN or SUB in focus), dual (2, 3)
@ and stacked (8, 9) we draw them instead and skip Yaesu's.  The memory X and the
@ mode box, after 0x400B4, stay Yaesu's.  (The frame is not in the mirror yet: the tag byte comes from here, and the
@ new memory channel from [sp, #0x24], bit 15 = X.)
    .global chaotic_tags_hook
    .type   chaotic_tags_hook, %function
chaotic_tags_hook:
    cmp     r5, #4
    cmpne   r5, #7
    ldreq   pc, =0x604400B4
    cmp     r5, #3                          @ 0-3, 8 and 9 are ours
    bls     3f
    cmp     r5, #8
    cmpne   r5, #9
    ldrne   pc, =0x6043FF4C
3:
    push    {r0-r3, r12, lr}
    mov     r1, r0
    ldr     r0, [sp, #(0x20 + 24)]
    cmp     r5, #1
    ldr     r2, [sp, #(0x08 + 24)]          @ the new frame at the slot's block, for the levels too (strip.c)
    ldr     r12, =chaotic_nb
    str     r2, [r12]
    mov     r3, r5
    bhi     1f
    bl      chaotic_hdr_tags
    b       2f
1:  bl      chaotic_dual_tags
2:
    pop     {r0-r3, r12, lr}
    ldr     pc, =0x604400B4
    .ltorg

@ Image 0x400B4, same routine, where every path meets: "ldr r0,[sp,#8]; ldrb r0,[r0,#0xA4]".  [sp, #8] = the new frame at the slot's block, kept for
@ the exit (0x403DC): the mode box's text, drawn between the two, puts its arguments there (the row was painted from address 0 for one refresh).
    .global chaotic_num_hook
    .type   chaotic_num_hook, %function
chaotic_num_hook:
    push    {r1}
    ldr     r0, [sp, #(8 + 4)]
    ldr     r1, =chaotic_nb
    str     r0, [r1]
    pop     {r1}
    ldrb    r0, [r0, #0xA4]
    ldr     pc, =0x604400BC
    .ltorg

@ Image 0x3FE2C, in Yaesu's memory channel routine (0x3FA20): "bl 0x23D64" writes the number.  r6 = its place's entry in his table 0x607C297C,
@ 4 bytes per layout slot.  Not in our headers: mem_row.c writes it, after the shift's sign.
    .global chaotic_num_text
    .type   chaotic_num_text, %function
chaotic_num_text:
    ldr     r12, =0x607C297C
    sub     r12, r6, r12
    cmp     r12, #(4 * 4)
    bxlo    lr
    cmp     r12, #(8 * 4)
    bxhs    lr
    ldr     pc, =0x60423D64
    .ltorg

@ Image 0x403D8, the tag routine's memory X ("bl 0x62818", r5 = the slot): ours too
    .global chaotic_mem_x
    .type   chaotic_mem_x, %function
chaotic_mem_x:
    cmp     r5, #4
    bxlo    lr
    cmp     r5, #8
    bxhs    lr
    ldr     pc, =0x60462818
    .ltorg

@ Image 0x25234, in the scope caption row's routine (single layout; sb = fb, sl = the row's y, FRAME(0x21) at
@ [sp, #0x26]): "ldrb r0,[sp,#0x26]; mov r7,#0x13" starts PROC, KEYER, MONI and BK-IN, each cleared and drawn in its
@ own place (to 0x25328).  We draw the ones that are on, packed from PROC's place, and go on at 0x25328
@ with the registers as Yaesu leaves them there (r4 = KEYER's bit, r7 = 0x13).
    .global chaotic_cap_hook
    .type   chaotic_cap_hook, %function
chaotic_cap_hook:
    push    {r0-r3, r12, lr}
    mov     r0, sb
    mov     r1, sl
    ldrb    r2, [sp, #(0x26 + 24)]
    bl      chaotic_cap_lamps
    pop     {r0-r3, r12, lr}
    ldrb    r0, [sp, #0x26]
    and     r4, r0, #0x10
    mov     r7, #0x13
    ldr     pc, =0x60425328
    .ltorg

@ Image 0x403DC, the tag routine's one exit ("add sp,sp,#0x5c; pop {r4-r11,pc}"), after Yaesu's memory channel (0x3FA20:
@ clear x 112, 59 x 25) and its memory X (clear x 186, 10 x 18), which run on a mode change even with no channel shown and
@ cut our lamps at x 116 while FUNC is open (no band tag; chaotic_bands, which heals them otherwise, is not called then).
@ Single layout's slots (r5 = 0, 1): put back whatever of them was cut.  fb at [sp, #0x20], the new frame in chaotic_nb.
    .global chaotic_hdr_end_hook
    .type   chaotic_hdr_end_hook, %function
chaotic_hdr_end_hook:
    cmp     r5, #3
    bls     0f
    cmp     r5, #8
    cmpne   r5, #9
    bne     1f
0:  push    {r0-r3, r12, lr}
    ldr     r0, [sp, #(0x20 + 24)]
    ldr     r1, =chaotic_nb
    ldr     r1, [r1]
    mov     r2, r5
    bl      chaotic_mem_row                 @ the shift's sign, the memory channel's number, its X and name
    ldr     r0, [sp, #(0x20 + 24)]
    ldr     r1, =chaotic_nb
    ldr     r1, [r1]
    cmp     r5, #1
    bls     2f
    mov     r2, r5                          @ dual, stacked: their boxes only
    bl      chaotic_dual_heal
    b       3f
2:  bl      chaotic_hdr_heal
3:  pop     {r0-r3, r12, lr}
1:  add     sp, sp, #0x5c
    pop     {r4-r11, pc}
    .ltorg

@ The soft keys' painter, 0x3E040 (r0 = the new frame, r1 = the last one, r2 = paint all; kept at [sp, #0x58] on): where it paints,
@ and its one exit ("add sp,sp,#0x64; pop {r4-r11,pc}").  soft_row.c
    .global chaotic_row_open_hook
    .type   chaotic_row_open_hook, %function
chaotic_row_open_hook:
    ldr     r0, [sp, #0x58]
    ldr     r1, [sp, #0x5c]
    ldr     r2, [sp, #0x60]
    ldr     pc, =chaotic_row_open

    .global chaotic_row_close_hook
    .type   chaotic_row_close_hook, %function
chaotic_row_close_hook:
    bl      chaotic_row_close
    add     sp, sp, #0x64
    pop     {r4-r11, pc}
    .ltorg

@ CLAR's painter, 0x3EBE8 (r0 = the new frame, r1 = the last, r2 = paint all, r3 = the layout slot): "push {r4-r9,sl,fp,lr}; mov r5,r0".
@ strip.c: not at all in single.
    .global chaotic_clar_hook
    .type   chaotic_clar_hook, %function
chaotic_clar_hook:
    push    {r0-r3, r12, lr}
    mov     r1, r3
    bl      chaotic_clar_first
    cmp     r0, #0
    pop     {r0-r3, r12, lr}
    bxne    lr
    push    {r4-r9, sl, fp, lr}
    mov     r5, r0
    ldr     pc, =0x6043EBF0
    .ltorg
