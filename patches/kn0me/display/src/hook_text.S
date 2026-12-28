@ Yaesu's text routine (0x23D64) puts the highest glyph of each string on y: its first loop keeps the smallest top of the
@ string's glyphs at [sp, #0x53C], and every glyph is drawn at y + its own top - that.  A round digit (0 3 6 8 9) stands a
@ pixel higher than a flat one (1 4 7), so a reading that changes went up and down with its digits.  Here, just after that loop (image 0x2406C):
@   chaotic_text_top 0: as Yaesu's (every text but our readouts);
@   > 0: this top for the whole string, whatever is in it;
@   -1: only measure: the string's own top is left there, and nothing is drawn (Yaesu's own way out, 0x23F84).
    .syntax unified
    .arm
    .section .text.hook, "ax"
    .global chaotic_text_top_hook
    .type   chaotic_text_top_hook, %function
chaotic_text_top_hook:
    movw    r4, #0x518                  @ the two displaced
    add     r4, sp, r4
    ldr     r0, =chaotic_text_top
    ldr     r1, [r0]
    cmp     r1, #0
    strgt   r1, [sp, #0x53C]
    ldrge   pc, =0x60424074
    ldr     r1, [sp, #0x53C]
    str     r1, [r0]
    ldr     pc, =0x60423F84
    .ltorg
