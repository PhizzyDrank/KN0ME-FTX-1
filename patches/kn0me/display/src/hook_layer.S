@ The menu layer (pop-ups, SETUP, dialogs: buffers 3 and 4, 0x60000000 / 0x60232800) is double-buffered, and after every flip
@ (0x60B44, 30 a second) Yaesu copies it whole, 768,000 bytes, to bring the back buffer up to date.  It changes only when a menu
@ opens, closes or is redrawn: all the other copies write what is already there.  Here the copy is made only
@ after somebody may have drawn on the layer:
@   whoever asks for its address (fb_from_handle, handles 3 and 4: the words of its jump table), but for the flip itself and for
@   two that ask on every tick: the screen painter at 0x42024, and the VFO painter at 0x41104, which drops the answer at once;
@   the screen painter's own two clears of the whole layer (0x42390, 0x42760).
@ Two copies follow each, one more than needed, and one in every 32 flips is made whatever happened (once a second).
    .syntax unified
    .arm
    .section .text.hook, "ax"

    .global chaotic_layer_ask3, chaotic_layer_ask4, chaotic_layer_clear, chaotic_layer_copy
    .type   chaotic_layer_ask3, %function
    .type   chaotic_layer_ask4, %function
    .type   chaotic_layer_clear, %function
    .type   chaotic_layer_copy, %function

chaotic_layer_ask3:                     @ r0 and r1 are free, as in Yaesu's; nothing else is touched but the flags
    ldr     r1, =0x60460B44
    sub     r1, lr, r1
    cmp     r1, #0x340                  @ 0x60B44-0x60E83: the flips
    ldrlo   pc, =0x60444900
    ldr     r1, =0x60442028             @ the screen painter
    cmp     r1, lr
    ldrne   r1, =0x60441108             @ the VFO painter
    cmpne   r1, lr
    ldrne   r1, =layer_pend
    movne   r0, #2
    strne   r0, [r1]
    ldr     pc, =0x60444900

chaotic_layer_ask4:                     @ r0 and r1 are free, as in Yaesu's; nothing else is touched but the flags
    ldr     r1, =0x60460B44
    sub     r1, lr, r1
    cmp     r1, #0x340                  @ 0x60B44-0x60E83: the flips
    ldrlo   pc, =0x60444908
    ldr     r1, =0x60442028             @ the screen painter
    cmp     r1, lr
    ldrne   r1, =0x60441108             @ the VFO painter
    cmpne   r1, lr
    ldrne   r1, =layer_pend
    movne   r0, #2
    strne   r0, [r1]
    ldr     pc, =0x60444908

chaotic_layer_clear:                    @ in place of blx 0xBDD14 (r0 buffer, r1 size)
    ldr     r2, =layer_pend
    mov     r3, #2
    str     r3, [r2]
    ldr     pc, =0x604BDD15

chaotic_layer_copy:                     @ in place of the flip's b 0xBDC20 (r0 to, r1 from, r2 size)
    ldr     r3, =layer_pend
    ldr     ip, [r3]
    subs    ip, ip, #1
    strpl   ip, [r3]
    bpl     1f
    ldr     ip, [r3, #4]
    subs    ip, ip, #1
    strpl   ip, [r3, #4]
    bxpl    lr
1:  mov     ip, #31
    str     ip, [r3, #4]
    ldr     pc, =0x604BDC20
    .ltorg

    .data
    .align  2
    .global layer_pend
layer_pend:
    .word   2, 31                       @ copies still to make; flips left until one is made anyway
