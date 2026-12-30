@ Entry from the stock meter routine (image 0x61B64), reached through
@ "ldr pc, [pc, #-4]; .word chaotic_meter_hook" written over its first two
@ instructions (push {r3-r11, lr}; mov r6, r0).
    .syntax unified
    .arm
    .section .text.hook, "ax"
    .word   chaotic_tag_glyph       @ the payload's first word, 0x6069DB10: read by freq/tag.c
    .global chaotic_meter_hook
    .type   chaotic_meter_hook, %function
chaotic_meter_hook:
    push    {r0-r3, r12, lr}
    bl      chaotic_meter
    cmp     r0, #0
    pop     {r0-r3, r12, lr}
    bxne    lr                      @ drawn: return to the stock caller
    push    {r3-r11, lr}            @ the two displaced instructions
    mov     r6, r0
    ldr     pc, =0x60461B6C         @ continue the stock routine
    .ltorg

@ Touch-down entry (image 0x43E28: push {r4-r7, lr}; mov r5, r0), r0 = x, r1 = y.
    .global chaotic_touch_hook
    .type   chaotic_touch_hook, %function
chaotic_touch_hook:
    push    {r0-r3, r12, lr}
    bl      chaotic_touch
    cmp     r0, #0
    pop     {r0-r3, r12, lr}
    bxne    lr                      @ our tile: swallow the touch
    push    {r4-r7, lr}             @ the two displaced instructions
    mov     r5, r0
    ldr     pc, =0x60443E30
    .ltorg

@ Touch report to MAIN (image 0x232E0: push {r4-r10, lr}; mov r4, r1),
@ r0 = 1 press / 0 release, r1 = widget.  Hooked at the entry so every
@ caller (nine call sites) is covered.  A dropped report returns 0, as the
@ stock routine does when it has nothing to send.
    .global chaotic_send_hook
    .type   chaotic_send_hook, %function
chaotic_send_hook:
    push    {r0-r3, r12, lr}
    bl      chaotic_send_filter
    cmp     r0, #0
    pop     {r0-r3, r12, lr}
    movne   r0, #0
    bxne    lr                      @ dropped
    push    {r4-r10, lr}            @ the two displaced instructions
    mov     r4, r1
    ldr     pc, =0x604232E8
    .ltorg

@ The stock touch report itself, past the hook: chaotic_send_raw(press,
@ widget, r2) sends a report MAIN would have got (a meter press held back
@ until the finger lifted).  The stock epilogue returns to the caller.
    .global chaotic_send_raw
    .type   chaotic_send_raw, %function
chaotic_send_raw:
    push    {r4-r10, lr}            @ the two instructions the hook displaced
    mov     r4, r1
    ldr     pc, =0x604232E8
    .ltorg

@ Stock dial art (image 0x61F00: push {r4-r9, lr}; mov r6, r0), r0 = slot.
    .global chaotic_art_hook
    .type   chaotic_art_hook, %function
chaotic_art_hook:
    push    {r0-r3, r12, lr}
    bl      chaotic_art
    cmp     r0, #0
    pop     {r0-r3, r12, lr}
    bxne    lr                      @ ICOM: cleared, no dial
    push    {r4-r9, lr}             @ the two displaced instructions
    mov     r6, r0
    ldr     pc, =0x60461F08
    .ltorg

@ Stock VOL row (image 0x61E20: push {r4-r10, lr}; mov r7, r0), r0 = slot.
@ Runs the stock routine to the end, then chaotic_vol_after(slot).
    .global chaotic_vol_hook
    .type   chaotic_vol_hook, %function
chaotic_vol_hook:
    push    {r0-r3, r12, lr}
    bl      chaotic_vol_ours
    cmp     r0, #0
    pop     {r0-r3, r12, lr}
    bxne    lr
    push    {r0-r2, lr}
    bl      1f
    ldr     r0, [sp]
    bl      chaotic_vol_after
    pop     {r0-r2, pc}
1:  push    {r4-r10, lr}            @ the two displaced instructions
    mov     r7, r0
    ldr     pc, =0x60461E28         @ returns to the bl above
    .ltorg

@ Stock rectangle clear (image 0x62504: push {r4-r8, lr}; lsl r7, r3, #1),
@ r0 = fb, r1 = y, r2 = x, r3 = w, [sp] = h.  The stock code erases labels
@ and meter areas with it on layout, mode and menu changes; chaotic_damage
@ marks whatever of ours it touches for a full redraw, then the clear runs.
    .global chaotic_clear_hook
    .type   chaotic_clear_hook, %function
chaotic_clear_hook:
    push    {r0-r3, r12, lr}
    ldr     r12, [sp, #24]          @ h, the stock stack argument
    sub     sp, sp, #8
    str     r12, [sp]
    bl      chaotic_damage
    add     sp, sp, #8
    ldm     sp, {r0-r3}
    ldr     r12, [sp, #24]
    sub     sp, sp, #8
    str     r12, [sp]
    bl      lt_clear
    add     sp, sp, #8
    cmp     r0, #0
    pop     {r0-r3, r12, lr}
    bxne    lr
    push    {r4-r8, lr}             @ the two displaced instructions
    lsl     r7, r3, #1
    ldr     pc, =0x6046250C
    .ltorg
