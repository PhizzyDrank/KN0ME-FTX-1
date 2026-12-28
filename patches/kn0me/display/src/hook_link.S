@ The line to MAIN: link.c has the story.  Sent here by tools/redesign.py (HOOKS, CALLS, BRANCHES).
@ - chaotic_link_lost, in place of 0x15548's beq back to the wait: a touch or key MAIN never answers, after the fourth silence.  Yaesu's task
@   (0x154CC) left its "waiting" flag (0x607C02BD) up, and with that up nothing is ever sent again: the picture alive, touch and keys dead
@   . Now it does what an ACK does (0x1539C), and the next one waiting goes out
@ - chaotic_link_refused, in place of 0x15430's b 0x14468: four refusals restarted the display.  Now the same
@ - chaotic_link_send / _acked / _knob: his send routine (0x1464C), an ACK (0x1539C), the knob's (0x14D30), one task at a time
@ - chaotic_rx: his receive task's read (0xC995C)
    .syntax unified
    .arm
    .equ    link, 0x607C02B8
    .equ    wait, 0x604154DC
    .section .text5.hook, "ax"

    .global chaotic_link_lost
    .type   chaotic_link_lost, %function
chaotic_link_lost:
    bl      chaotic_link_keep
    cmp     r0, #0
    ldrne   pc, =0x60415560             @ his repeat
    bl      chaotic_link_acked
    ldr     pc, =wait

    .global chaotic_link_refused
    .type   chaotic_link_refused, %function
chaotic_link_refused:
    push    {r4, lr}
    ldr     r4, =link
    bl      chaotic_link_keep
    cmp     r0, #0
    ldrne   pc, =0x60415434             @ his repeat, which pops them
    pop     {r4, lr}
    b       chaotic_link_acked

    .macro  locked name
    .global \name
    .type   \name, %function
\name:
    push    {r4, r5, r6, lr}
    mov     r5, r0
    mov     r6, r1
    bl      chaotic_link_lock
    mov     r4, r0
    mov     r0, r5
    mov     r1, r6
    bl      1f
    mov     r5, r0
    mov     r0, r4
    bl      chaotic_link_unlock
    mov     r0, r5
    pop     {r4, r5, r6, pc}
1:
    .endm

    locked  chaotic_link_send
    push    {r4, r5, r6, r7, r8, r9, r10, lr}
    mov     r10, r0
    ldr     pc, =0x60414654
    locked  chaotic_link_acked
    push    {r4, r5, r6, lr}
    bl      chaotic_link_fresh
    ldr     r4, =link
    ldr     pc, =0x604153A4
    locked  chaotic_link_knob
    push    {r4, r5, r6, r7, r8, r9, r10, lr}
    mov     r5, r0
    ldr     pc, =0x60414D38

    .global chaotic_rx
    .type   chaotic_rx, %function
chaotic_rx:
    ldr     r12, =chaotic_rx_lost
    ldrb    r12, [r12]
    cmp     r12, #0
    bne     1f
    ldr     r12, =0x6041C834
    blx     r12
    cmn     r0, #50
    cmpne   r0, #0
    cmpne   r0, #6
    ldreq   pc, =0x604C9960
1:  bl      chaotic_rx_drain
    ldr     pc, =0x604C9AE4             @ his start of a new frame

    .global chaotic_rx_refuse           @ his refusal (0xC9B5C) of a frame that did not add up: the place is lost
    .type   chaotic_rx_refuse, %function
chaotic_rx_refuse:
    ldr     r12, =chaotic_rx_lost
    mov     r1, #1
    strb    r1, [r12]
    ldr     pc, =0x604C9B5C
    .ltorg
