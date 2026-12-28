@ The BAND screen's painter has drawn its 15 keys and is about to frame the lit
@ one: "mov r1, #3" at image 0x3BCDC.  [sp, #0x40] = fb; it saved lr itself.
@ MAIN's flags for CB are in the frame it draws from.
    .syntax unified
    .arm
    .section .text.hook, "ax"
    .global chaotic_cb_hook
    .type   chaotic_cb_hook, %function
@ chaotic_cb_key returns 1 when it framed the CB key itself: then Yaesu's frame
@ is skipped, to the painter's end 0x3BD1C.
chaotic_cb_hook:
    ldr     r0, [sp, #0x40]
    push    {r4, lr}
    bl      chaotic_cb_key
    cmp     r0, #0
    mov     r1, #3
    pop     {r4, lr}
    addne   lr, lr, #(0x3BD1C - 0x3BCE0)
    bx      lr
