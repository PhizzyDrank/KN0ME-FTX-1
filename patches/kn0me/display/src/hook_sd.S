@ The turn's number to sd.c: r4 in his wait for a command's turn (0x6821C), r6 in the one for an answer (0x683B8).
    .syntax unified
    .arm
    .section .text5.hook, "ax"
    .global chaotic_sd_busy
    .type   chaotic_sd_busy, %function
chaotic_sd_busy:
    mov     r0, r4
    ldr     pc, =chaotic_sd_turn
    .global chaotic_sd_answer
    .type   chaotic_sd_answer, %function
chaotic_sd_answer:
    mov     r0, r6
    ldr     pc, =chaotic_sd_turn
    .ltorg
