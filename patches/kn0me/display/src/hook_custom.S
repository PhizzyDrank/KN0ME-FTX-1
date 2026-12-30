@ image 0x38E68, FUNC's cell painter, "bgt" for ids over 0x83: our CUSTOM cells (0x90-0x9F) go where a name and a value
@ are drawn (0x393AC), the rest on as before.  tools/redesign.py, BRANCHES.
    .syntax unified
    .arm
    .section .text.hook, "ax"
    .global chaotic_func_id_hook
    .type   chaotic_func_id_hook, %function
chaotic_func_id_hook:
    cmp     r4, #0x90
    ldrlt   pc, =0x60438E80
    cmp     r4, #0x9F
    ldrle   pc, =0x604393AC
    ldr     pc, =0x60438E80
    .ltorg

@ image 0x397D0 and 0x398E4, the value banner: our functions take D-LEVEL's box and places (r4 = 0) and their own name.
@ So does D-COLOR (id 3), which Yaesu gave a dialog and no banner: the FUNC knob at home steps it in one now (make_main_custom.py).
@ sb = the frame; r0, r2 are in use at the second.
    .global chaotic_banner_id
    .type   chaotic_banner_id, %function
chaotic_banner_id:
    ldrb    r4, [r9, #0x13c]
    cmp     r4, #3
    moveq   r4, #0
    sub     r1, r4, #0x90
    cmp     r1, #15
    movls   r4, #0
    bx      lr
    .global chaotic_banner_name
    .type   chaotic_banner_name, %function
chaotic_banner_name:
    ldrb    r1, [r9, #0x13c]
    sub     r3, r1, #0x90
    cmp     r3, #15
    bls     1f
    cmp     r1, #3
    movne   r1, r4
1:  ldr     r1, [r0, r1, lsl #2]
    bx      lr

@ LOCK (the power key) takes every input from the FUNC knob, on every screen. LOCK is the state frame's 0x19 bit 3 (MAIN's 0x50FA).
@ Its turn: encoder 3's interrupt (0x10A94) has added the click to its count (0x607C0164) and calls 0x107B4 (r0 = 3,
@ r1 = the click) at 0x10AE4; locked, the click is taken back off and the record says 0.
    .global chaotic_lock_turn
    .type   chaotic_lock_turn, %function
chaotic_lock_turn:
    ldr     r2, =0x60935BCE
    ldrb    r2, [r2]
    tst     r2, #8
    beq     1f
    ldr     r2, =0x607C0164
    ldrb    r3, [r2]
    sub     r3, r3, r1
    strb    r3, [r2]
    mov     r1, #0
1:  ldr     r12, =0x604107B4
    bx      r12
@ ... and no word to MAIN of it: the interrupt's last step, its event to the knobs' task (b 0x7A1E0 at 0x10B18),
@ is left out. (r1 = 2 there; the click is already taken back above.)
    .global chaotic_lock_event
    .type   chaotic_lock_event, %function
chaotic_lock_event:
    ldr     r12, =0x60935BCE
    ldrb    r12, [r12]
    tst     r12, #8
    bxne    lr
    ldr     r12, =0x6047A1E0
    bx      r12
@ Its press: the front keys go to MAIN through 0x128B0 (r0 = the key's code, 0x0322 the FUNC knob's; r1 = 1 down,
@ 2 held, 0 up); locked, the knob's press goes nowhere. Its release goes exactly when its press did: LOCK can come on, or go,
@ while the knob is held, and MAIN held it on until the next press.
    .global chaotic_lock_press
    .type   chaotic_lock_press, %function
chaotic_lock_press:
    movw    r12, #0x0322
    cmp     r0, r12
    bne     1f
    push    {r2, r3}
    ldr     r2, =chaotic_lock_down
    ldr     r12, =0x60935BCE
    ldrb    r12, [r12]
    mvn     r12, r12, lsr #3
    and     r12, r12, #1            @ 1: not locked
    cmp     r1, #1
    strbeq  r12, [r2]               @ down (1): sent unless locked
    ldrb    r3, [r2]                @ up (0): sent if the press was
    andhi   r3, r3, r12             @ held (2): that, and not locked by now
    cmp     r1, #0
    strbeq  r1, [r2]
    cmp     r3, #0
    pop     {r2, r3}
    bxeq    lr
1:  ldr     r12, =0x604CEFCC
    bx      r12
    .ltorg

    .thumb
@ VISUALIZER's BARS, once Yaesu's routine has made the list of heights. The AF-FFT's (0xC89D0, bl 0x23244): r2 = the list
    .global chaotic_af_fft_hook
    .type   chaotic_af_fft_hook, %function
    .thumb_func
chaotic_af_fft_hook:
    push    {r4, lr}
    mov     r4, r2
    ldr     r12, =0x60423244
    blx     r12
    push    {r0, r1}
    mov     r0, r4
    mov     r1, #-1
    bl      chaotic_af_columns
    pop     {r0, r1}
    pop     {r4, pc}

@ the filter's (0x247D4, bl 0x23278): r1 = the list; r6 = the layout's mode, r8 = x
    .global chaotic_af_filter_hook
    .type   chaotic_af_filter_hook, %function
    .thumb_func
chaotic_af_filter_hook:
    push    {r4, lr}
    mov     r4, r1
    ldr     r12, =0x60423278
    blx     r12
    push    {r0, r1}
    mov     r0, r4
    mov     r1, r6
    mov     r2, r8
    bl      chaotic_af_columns
    pop     {r0, r1}
    pop     {r4, pc}
    .ltorg

@ The soft keys' names, in place of `bl 0x29C300` at 0x3E488 (SQ9PD's: draw_text, with EDIT for the first key's name while bit 6 of
@ its flags is set; r6 = key, r8 = the frame). The first key's name is left out unless it is EDIT; the bars (custom.c) say the rest.
    .arm
    .global chaotic_page_label
    .type   chaotic_page_label, %function
chaotic_page_label:
    cmp     r6, #0
    bne     1f
    ldrb    ip, [r8, #0x25]
    and     ip, ip, #0x40
    push    {r0}
    ldr     r0, =chaotic_page_word
    strb    ip, [r0]
    ldrb    r0, [r8, #0x28]             @ PAGE's "1/4"?  If not the key is another's: SQ9PD's BW in SWR SCAN
    teq     r0, #'/'
    orrne   ip, ip, #1
    pop     {r0}
    cmp     ip, #0
    bxeq    lr
1:  ldr     pc, =0x6069C300
    .ltorg

@ Yaesu's selection frame, 0x634A4 (its ldrd r4, r5: thickness, colour; r0 is loaded later, r1-r3 are live)
    .arm
    .global chaotic_frame_hook
    .type   chaotic_frame_hook, %function
chaotic_frame_hook:
    ldrd    r4, r5, [sp, #0x44]
    push    {r1, r2, r3, lr}
    mov     r0, r5
    blx     chaotic_frame_colour
    mov     r5, r0
    pop     {r1, r2, r3, pc}
    .ltorg

@ Header words (0x3FA20): fp = the tag under them (0 RX, 1 TXRX), for chaotic_tag; and the needle's greyed dial (0x61FC4, a branch)
    .arm
    .global chaotic_tag_who
    .type   chaotic_tag_who, %function
chaotic_tag_who:
    cmp     r4, #1                  @ the slot: 0, 1 the single layout
    mov     r12, #1
    movls   r12, #3
    b       1f
    .global chaotic_tag_what
    .type   chaotic_tag_what, %function
chaotic_tag_what:
    mov     r12, #0
1:  push    {r4, lr}
    push    {r11, r12}              @ the fifth and sixth: tag, who
    bl      chaotic_tag
    add     sp, sp, #8
    pop     {r4, pc}
    .global chaotic_dial_sprite
    .type   chaotic_dial_sprite, %function
chaotic_dial_sprite:
    ldr     pc, =chaotic_dial
    .ltorg
