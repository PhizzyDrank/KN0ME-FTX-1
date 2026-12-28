@ SETUP's ground (rd_setup.c): Yaesu's `bl 0x31090` at image 0x3117C has the frame in r5 and passes nothing.
    .syntax unified
    .arm
    .section .text.hook, "ax"
    .global chaotic_rd_ground_hook
    .type   chaotic_rd_ground_hook, %function
chaotic_rd_ground_hook:
    mov     r0, r5
    ldr     pc, =chaotic_rd_ground
    .ltorg
