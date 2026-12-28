/* The two sample loops of LEVEL, on Yaesu's float unit. Windowed ABI. aed registers are free across calls, as in Yaesu's code. */
    .text
    .align 4
    .global lev_power
    .type lev_power,@function
lev_power:                          /* (x) -> bits of the sum of 48 squares */
    entry   a1, 32
    const.s aed0, 0
    movi    a3, 48
1:  ae_l32.ip aed1, a2, 4
    mul.s   aed1, aed1, aed1
    add.s   aed0, aed0, aed1
    addi    a3, a3, -1
    bnez    a3, 1b
    rfr     a2, aed0
    retw
    .align 4
    .global lev_apply
    .type lev_apply,@function
    .literal .L48, 0x3CAAAAAB       /* 1 / 48 */
lev_apply:                          /* (x, g, to): a straight line from g to `to` over the block */
    entry   a1, 32
    wfr     aed1, a3
    wfr     aed2, a4
    l32r    a5, .L48
    wfr     aed3, a5
    sub.s   aed2, aed2, aed1
    mul.s   aed2, aed2, aed3
    movi    a3, 48
1:  add.s   aed1, aed1, aed2
    ae_l32.i aed0, a2, 0
    mul.s   aed0, aed0, aed1
    ae_s32.l.ip aed0, a2, 4
    addi    a3, a3, -1
    bnez    a3, 1b
    retw
