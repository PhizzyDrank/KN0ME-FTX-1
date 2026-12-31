@ A screen drawn once and lost: "the FUNC page doesn't load, the old one stays".
@ The display draws on the back buffer, flips, and has DMA channel 8 copy the picture now shown (768,000 bytes, image 0x641D4) into
@ the new back buffer.  Yaesu never waits for that copy.  In normal pace it has long ended when the next turn of the main loop
@ (0x4372C, every 33 ms) draws.  After a turn that took longer than that (a whole page), the next follows at once: it draws under the
@ running copy, or flips to a buffer that has not got the page yet and copies that old picture over the new one.  Nobody draws the
@ page again until something on it changes.
@ So: wait for the copy before a turn of the loop, and before another copy starts (screens with loops of their own flip too).  In normal
@ pace that is one read of a register.  Yaesu sets the channel up for one block, no reload (CHCFG 0x01477460): EN (bit 0) and TACT
@ (bit 2) of its status go to 0 at the end.  At most 100,000 reads (10 ms or more), so the display can never hang here.
    .syntax unified
    .arm
    .section .text.hook, "ax"

    .type   copy_wait, %function
copy_wait:                              @ changes the flags only
    push    {r0-r2, lr}
    ldr     r1, =0xE8200424             @ CHSTAT, channel 8
    ldr     r2, =100000
1:  ldr     r0, [r1]
    tst     r0, #5
    popeq   {r0-r2, pc}
    subs    r2, r2, #1
    bne     1b
    pop     {r0-r2, pc}

    .global chaotic_loop_hook
    .type   chaotic_loop_hook, %function
chaotic_loop_hook:                      @ image 0x4372C: "ldrb r0,[r6,#21]; cmp r0,#0"
    push    {r0-r3, r12, lr}
    bl      copy_wait
    bl      chaotic_af_turn             @ the audio picture, what has come of it (af_live.c)
    ldr     r0, =chaotic_info_on        @ SETUP's VERSION page is up: its last two rows (info.c)
    ldrb    r0, [r0]
    cmp     r0, #0
    blne    chaotic_info_turn
    pop     {r0-r3, r12, lr}
    ldrb    r0, [r6, #21]
    cmp     r0, #0
    ldr     pc, =0x60443734

    .global chaotic_copy_hook
    .type   chaotic_copy_hook, %function
chaotic_copy_hook:                      @ image 0x641D4: "mov r3,r0; ldr r0,[pc,#-16]"
    push    {lr}
    bl      copy_wait
    pop     {lr}
    mov     r3, r0
    ldr     r0, =0xE8200428
    ldr     pc, =0x604641DC
    .ltorg
