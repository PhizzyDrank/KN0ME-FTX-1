@ KN0ME-FTX-1: the BCLO and LEVEL boxes (fm_boxes.c), two places in the stock
@ box painter, each reached through "ldr pc, [pc, #-4]; .word veneer".
    .syntax unified
    .arm
    .section .text.hook, "ax"

@ box painter (ATT / IPO / DNF / AGC), image 0x3EA44: the box r4 is wiped, its
@ label and value come next.  r0-r3 and r12 are free here.
    .global chaotic_fm_box_hook
    .type   chaotic_fm_box_hook, %function
chaotic_fm_box_hook:
    ldr     r0, [sp, #16]               @ framebuffer
    mov     r1, r8                      @ this row's boxes
    ldr     r2, [sp, #20]               @ state of the row's receiver
    mov     r3, r4
    bl      chaotic_fm_box
    cmp     r0, #0
    ldrne   pc, =0x6043EB10             @ ours: next box
    cmp     r4, #2                      @ the displaced pair
    ldreq   pc, =0x6043EA4C
    ldr     pc, =0x6043EA58

@ the same, image 0x3E9B8: a box whose value is the same is repainted when the
@ byte before AGC changed.  Ours are in the AGC byte and, BCLO's switch, in data
@ 0xA1: chaotic_fm_box_same looks at all three, and at the gain for AGC's (agc_key.c).
    .global chaotic_fm_box_changed_hook
    .type   chaotic_fm_box_changed_hook, %function
chaotic_fm_box_changed_hook:
    push    {r2, r3, r12, lr}
    ldr     r0, [sp, #36]               @ new state (sp + 20 before the push); r10 = the last one
    mov     r1, r10
    mov     r2, r4                      @ the box
    mov     r3, r8                      @ this row's boxes
    bl      chaotic_fm_box_same
    cmp     r0, #0
    pop     {r2, r3, r12, lr}
    ldrne   pc, =0x6043EB10
    ldr     pc, =0x6043E9CC
    .ltorg
