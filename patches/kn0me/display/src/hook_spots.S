@ image 0x3D348: the scale routine's "bl 0x62504", the clear of the numbers'
@ row before it draws them.  Where chaotic_scale_pos has moved them (single
@ layout), spots.c owns that row: neither the clear nor the numbers happen,
@ the routine returns (0x3D430: add sp, #0x24; pop).  Else the clear as before.
@ r12 is free here: we sit on a call.
    .syntax unified
    .arm
    .section .text.hook, "ax"
    .global chaotic_nonum_hook
    .type   chaotic_nonum_hook, %function
chaotic_nonum_hook:
    ldr     r12, =chaotic_no_numbers
    ldrb    r12, [r12]
    cmp     r12, #0
    ldrne   lr, =0x6043D430
    bxne    lr
    ldr     pc, =0x60462504         @ its stack argument is still in place
    .ltorg

