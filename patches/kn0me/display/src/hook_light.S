@ Where the light theme sets reach Yaesu's painters (light.c): text (0x23D64), raw block (0x6247C); the clear is in hook.S.
    .syntax unified
    .arm
    .section .text.hook, "ax"
    .global chaotic_text_in_hook
    .type   chaotic_text_in_hook, %function
chaotic_text_in_hook:
    push    {r0-r12, lr}                @ the two displaced
    mov     r6, r0
    push    {r0-r3, r12, lr}
    add     r0, sp, #80                 @ 6 + 14 words: his arguments on the stack
    bl      lt_text
    pop     {r0-r3, r12, lr}
    ldr     pc, =0x60423D6C
    .ltorg
@ image 0xC84E0, "cmp r8, #0": his two columns of colours stand on his stack (0x320, 0x500), r4 rows
    .global chaotic_front3d
    .type   chaotic_front3d, %function
chaotic_front3d:
    add     r0, sp, #0x500
    add     ip, sp, #0x320
    push    {r1-r3, lr}
    mov     r1, r0
    mov     r0, ip
    mov     r2, r4
    bl      lt_front3d
    pop     {r1-r3, lr}
    cmp     r8, #0
    bx      lr
    .global chaotic_runs_hook
    .type   chaotic_runs_hook, %function
chaotic_runs_hook:
    push    {r0-r3, r12, lr}
    bl      lt_runs
    cmp     r0, #0
    pop     {r0-r3, r12, lr}
    bxne    lr
    push    {r4-r10, lr}                @ the two displaced
    mov     r5, r3
    ldr     pc, =0x604629BC
    .global chaotic_block_hook
    .type   chaotic_block_hook, %function
chaotic_block_hook:
    push    {r0-r3, r12, lr}
    ldr     r12, [sp, #24]
    ldr     lr, [sp, #28]
    push    {r12, lr}
    bl      lt_block
    add     sp, sp, #8
    cmp     r0, #0
    pop     {r0-r3, r12, lr}
    bxne    lr
    push    {r4-r10, lr}
    mov     r6, r3
    ldr     pc, =0x60462484
    .ltorg
