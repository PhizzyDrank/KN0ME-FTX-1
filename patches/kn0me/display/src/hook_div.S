@ Division: Yaesu's own routines in place of GCC's, which took 1,264 bytes of the hole.  0x604BDF20 is his signed one (232 callers),
@ quotient in r0, remainder in r1, as the ARM ABI has it for all four; past its two sign checks, at 0x604BDF28, it takes any
@ unsigned numbers.  Divided by 0: 0.
    .syntax unified
    .arm
    .section .text.hook, "ax"
    .global __aeabi_idiv, __aeabi_idivmod, __aeabi_uidiv, __aeabi_uidivmod
    .type   __aeabi_idiv, %function
    .type   __aeabi_idivmod, %function
    .type   __aeabi_uidiv, %function
    .type   __aeabi_uidivmod, %function
__aeabi_idiv:
__aeabi_idivmod:
    ldr     pc, [pc, #-4]
    .word   0x604BDF20
__aeabi_uidiv:
__aeabi_uidivmod:
    ldr     pc, [pc, #-4]
    .word   0x604BDF28

@ memcpy, which the compiler asks for since -mno-unaligned-access: Yaesu's (0xBDC20), whose r0 does not come back as C has it
    .section .text.hook, "ax"
    .arm
    .global memcpy
    .type   memcpy, %function
memcpy:
    push    {r0, lr}
    ldr     r12, =0x604BDC20
    blx     r12
    pop     {r0, pc}
    .ltorg
