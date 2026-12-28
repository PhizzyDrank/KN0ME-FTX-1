@ The stock code draws the scope's caption row (CENTER FINE3 SPAN 500kHz) every
@ UI tick, and only while that row is on screen.  Its "bl 0x62504" at image
@ 0x25360 clears the first caption; r0 = fb, r1 = the row's y.  That call comes
@ here instead, and the clear goes on as if nothing happened.
    .syntax unified
    .arm
    .section .text.hook, "ax"
    .global chaotic_bands_hook
    .type   chaotic_bands_hook, %function
chaotic_bands_hook:
    push    {r0-r3, r12, lr}
    bl      chaotic_bands
    ldm     sp, {r0, r1}
    bl      chaotic_scope_line      @ 1: a picture of ours is there instead (scope_line.inc)
    cmp     r0, #0
    pop     {r0-r3, r12, lr}
    ldreq   pc, =0x60462504         @ its stack argument is still in place
    ldr     pc, =0x60425454         @ past Yaesu's three captions: where he goes himself when they are not to be drawn (0x25330)
    .ltorg

@ The numbers under the scope's scale line.  SQ9PD's code at image 0x2CA170 gets
@ their place with "bl 0x2CA4C0" (r0 = {x, y}, r4 = the new frame): now from us.
    .global chaotic_scale_hook
    .type   chaotic_scale_hook, %function
chaotic_scale_hook:
    push    {r4, lr}
    ldr     r12, =0x606CA4C0
    blx     r12
    mov     r1, r4
    bl      chaotic_scale_pos
    pop     {r4, pc}

@ image 0x3D1F4, "mov r5, r2" in the routine that draws one frequency from its
@ last digit back: r2 = x, r3 = Hz.  Its caller's r12 and lr are saved.
    .global chaotic_freq_hook
    .type   chaotic_freq_hook, %function
chaotic_freq_hook:
    push    {r0-r3, r12, lr}
    mov     r0, r2
    mov     r1, r3
    bl      chaotic_freq_x
    mov     r5, r0
    pop     {r0-r3, r12, pc}
    .ltorg
