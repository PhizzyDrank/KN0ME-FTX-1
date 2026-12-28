/* Entry points for the three patched calls in Yaesu's DSP program. Windowed ABI, like the code around them. */
    .section .entry,"ax"
    .align 4
/* 0x21F3AE: stock `call8 0x236210` (filter, out, in, n). Run it, then hand its output to the DMR front end. */
    .global dmr_fir_hook
    .type dmr_fir_hook,@function
    .literal .Lfir, 0x236210
    .literal .Lbuf, dmr_pcm
    .literal .Lsmp, dmr_samples
    .literal .Lraw, dmr_raw
dmr_fir_hook:
    entry   a1, 32
    bgeui   a5, 64, 4f              /* the input first: the filter may write over it */
    beqz    a5, 4f
    l32r    a7, .Lraw
    mov     a6, a4
    mov     a9, a5
3:  ae_l32.ip aed0, a6, 4           /* float -> integer x 4096 */
    trunc.s a8, aed0, 12
    clamps  a8, a8, 15
    s16i    a8, a7, 0
    addi    a7, a7, 2
    addi    a9, a9, -1
    bnez    a9, 3b
4:
    mov     a10, a2
    mov     a11, a3
    mov     a12, a4
    mov     a13, a5
    l32r    a8, .Lfir
    callx8  a8
    mov     a6, a10                 /* stock return value */
    bgeui   a5, 64, 2f              /* buffer holds 64; stock passes 32 */
    beqz    a5, 2f
    l32r    a7, .Lbuf
    mov     a4, a5
1:  ae_l32.ip aed0, a3, 4           /* float -> integer x 16384, limited to 16 bits */
    trunc.s a8, aed0, 14
    clamps  a8, a8, 15
    s16i    a8, a7, 0
    addi    a7, a7, 2
    addi    a4, a4, -1
    bnez    a4, 1b
    mov     a10, a2                 /* the filter handle tells which receiver this is */
    mov     a11, a5
    l32r    a8, .Lsmp
    callx8  a8
2:  mov     a2, a6
    retw

/* 0x223EA0: stock `call8 0x228EE4` (receiver) in the frame task. Our queue message is DMR_MSG. */
    .align 4
    .global dmr_task_hook
    .type dmr_task_hook,@function
    .literal .Lfrm, 0x228EE4
    .literal .Ltsk, dmr_task
dmr_task_hook:
    entry   a1, 32
    movi    a9, 0x444               /* DMR_MSG */
    mov     a10, a2
    l32r    a8, .Lfrm
    bne     a2, a9, 3f
    l32r    a8, .Ltsk
3:  callx8  a8
    mov     a2, a10
    retw

/* 0x21F750: stock `call8 0x228AD4` (receiver; the symbol, not yet sliced, in aed0). Run it, then show the symbol to glue.c. */
    .align 4
    .global fus_hook
    .type fus_hook,@function
    .literal .Lsym, 0x228AD4
    .literal .Lfus, fus_symbol
fus_hook:
    entry   a1, 32
    trunc.s a3, aed0, 14            /* before the call: it may use aed0 */
    mov     a10, a2
    l32r    a8, .Lsym
    callx8  a8
    mov     a4, a10                 /* stock return value */
    mov     a10, a2
    mov     a11, a3
    l32r    a8, .Lfus
    callx8  a8
    mov     a2, a4
    retw
