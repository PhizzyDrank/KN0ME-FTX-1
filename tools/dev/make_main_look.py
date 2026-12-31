"""LOOK and CUSTOMIZE, MAIN's half.  The third piece of make_main_custom.py, which imports this.

What stands now is in the settings it always was in (F-, T-, D-, A-COLOR, GRID, STYLE, the ring's two, METER LOOK).  The C4FM picture is DV METER's, on FM/C4FM.  LOOK_AT says which look
that is, 0xA0 | 0-9; every look has a slot of six bytes (tools/light/looks.py, pack), filled when the look is left, so each keeps its own changes.  An empty
slot (bit 7 of its first byte) is the factory's.  Any other value of LOOK_AT: a radio that never had looks, or was reset; it starts in the first.

The two pages are pages of FUNC, as PMG's picker: the frame's page byte is 5 (LOOK) or 6 (CUSTOMIZE), then the cursor + 1, the look, the open cell (0 none); in the
cells' place six bytes a look, or those of the look in use.  Touch codes W + 0-31 the places of CUSTOMIZE, W + 32-42 those of LOOK."""
import pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT / 'tools/light'), str(ROOT / 'tools/dev')]
from looks import LOOKS, GROUNDS, ACCENTS, CELLS, SIZE, pack, ground_set                       # noqa: E402
LOOK_AT, SLOTS = 0x5099, 0x509E                      # saved
LPAGE, LCUR, LACT = 0x85FFF2, 0x85FFF3, 0x85FFFD     # our RAM: 0, 5 or 6; the cursor; the cell the knob turns + 1
W, NBG, NACC, NCELL = 0x4D1, len(GROUNDS), len(ACCENTS), len(CELLS)
C_ACC, C_CELL = NBG, NBG + NACC; C_DEF, C_BACK = C_CELL + NCELL, C_CELL + NCELL + 1; PLACES = C_BACK + 1; CODES = PLACES + len(LOOKS) + 1
IDS = [0x90, 0x91, 3, 0x9A, 0x98, 0, 0x92, 0x93]     # the cells' function ids; METERS has none
METERS, PICS = 3, 2                                  # METERS' last value, the digital meter's last picture
assert (PLACES, CODES) == (32, 43) and W + CODES <= 0x500 and NBG <= 16


def program(M):
    P = M.P; b, li, call, jump, lab, imm, ld, st, ctx = M.b, M.li, M.call, M.jump, M.lab, M.imm, M.ld, M.st, M.ctx
    mov, add, orr, cmp, cmpi, addi, subi, andi, shl, shr, lb, sb, push, pop, mul, sti, scr, RET = (getattr(P, n) for n in 'mov add orr cmp cmpi addi subi andi shl shr lb sb push pop mul sti scr RET'.split())
    OPTS, RV, RM = 0x4E95, 0x4B5D, 0x4B5F
    low5 = lambda r: b('752%x1f' % r); bit7 = lambda r: b('753%x80' % r)
    data = lambda x: b(bytes(x).hex())
    return [
        # what stands now -> six bytes at r2 (r1, r3, r14 used)
        lab('LKG'), *ld(1, M.FREQ), bit7(1), sb(1, 2), *ld(1, M.SCOPE), *ld(3, OPTS), andi(3, 3), shl(3, 5), orr(3, 1), sb(1, 2, 1),
        *ld(1, M.AUDIO_COLOR), low5(1), sb(1, 2, 2),
        *ld(1, M.TEXT_COLOR), *ld(3, M.SCOPE_GRID), shl(3, 4), orr(3, 1), sb(1, 2, 3), *ld(1, RV), *ld(3, RM), shl(3, 4), orr(3, 1), sb(1, 2, 4), *ld(1, M.STYLE_AT), sb(1, 2, 5), RET,
        # six bytes at r2 -> what stands now (r1, r3-r5, r14 used)
        lab('LKS'), lb(2, 1), b('75217f'), *st(M.FREQ, 1), lb(2, 3, 1), mov(3, 1), low5(1), *st(M.SCOPE, 1), shr(3, 5), andi(3, 3),
        call('PICOF'), shl(1, 4), orr(1, 3), bit7(3), *st(OPTS, 3), lb(2, 4, 2), low5(4), *ld(1, M.AUDIO_COLOR), b('7521e0'), orr(4, 1), *st(M.AUDIO_COLOR, 1),
        lb(2, 3, 3), mov(3, 1), andi(1, 15), *st(M.TEXT_COLOR, 1), shr(3, 4), *st(M.SCOPE_GRID, 3), lb(2, 3, 4), mov(3, 1), andi(1, 15), *st(RV, 1), shr(3, 4), *st(RM, 3),
        lb(2, 1, 5), *st(M.STYLE_AT, 1), RET,
        # -> r1 = the look in use; the first power-up with looks, and after a reset: the first of them, as the factory has it
        lab('LKCUR'), *ld(1, LOOK_AT), mov(1, 14), shr(14, 4), cmpi(14, 10), ('bne', 'li0'), andi(1, 15), cmpi(1, len(LOOKS)), ('bgeu', 'li0'), RET,
        lab('li0'), li(14, SLOTS), imm(1, 0), imm(3, SIZE * len(LOOKS)), lab('li1'), sb(1, 14), addi(14, 1), subi(3, 1), ('bne', 'li1'),
        *sti(LOOK_AT, 0xA0), li(2, 'LKDEF'), call('LKS'), call('LKSAVE'), imm(1, 0), RET,
        lab('LKSAVE'), b('fb1ab80b'), jump(M.SAVE_IN),
        # r1 = a look -> r2 = its six bytes as it would come up (not the one in use)
        lab('LKSRC'), mul(1, SIZE), li(2, SLOTS), add(1, 2), lb(2, 3), cmpi(3, 0x80), ('bgeu', 'lr1'), li(2, 'LKDEF'), add(1, 2), lab('lr1'), RET,
        # r1 = a look: into it
        lab('GOTO'), push(6, 7), mov(1, 6), call('LKCUR'), cmp(1, 6), ('beq', 'lg9'), mul(1, SIZE), li(2, SLOTS), add(1, 2), call('LKG'),
        mov(6, 1), bit7(1), b('7531a0'), *st(LOOK_AT, 1), mov(6, 1), call('LKSRC'), call('LKS'), call('LKSAVE'), lab('lg9'), pop(6, 7), RET,
        # the FUNC knob on LOOK, at home
        lab('KST'), call('LKCUR'), *st(M.BARS, 1), li(3, M.BARS), imm(2, len(LOOKS) - 1), b('6601'), call(M.KNOB_STEP), *ld(1, M.BARS), jump('GOTO'),
        # every state frame (PTICK): the first look when there is none; the pages gone when FUNC is; THEME, which 29f could leave on the knob, is LOOK
        lab('LKTICK'), *ld(1, M.FUNC), b('7551%02x' % M.THEME), ('bne', 'lt0'), *sti(M.FUNC, M.SET), lab('lt0'), call('LKCUR'), *ld(1, LPAGE), cmpi(1, 0), ('beq', 'lt9'), *scr(1), cmpi(1, 8), ('beq', 'lt9'), *sti(LPAGE, 0), lab('lt9'), RET,

        # ---- FUNC's frame, after his cells and PMG's rows
        lab('LFR'), call(M.PMG['FRAME']), *ld(1, LPAGE), cmpi(1, 0), ('beq', 'lt9'), *ld(2, M.PAGE), cmpi(2, 0), ('beq', 'lf1'), *sti(LPAGE, 0), RET,
        lab('lf1'), push(6, 8), mov(1, 6), call('LKCUR'), mov(1, 8), li(1, M.BUF + 1 + 0x13E), imm(2, 0), b('fb3a8701'), b('7f88'),       # 391 zeros
        *ld(1, LCUR), addi(1, 1), *ld(2, LACT), li(14, M.BUF + 1 + 0x13A), sb(6, 14), sb(1, 14, 1), sb(8, 14, 2), sb(2, 14, 3),
        li(7, M.BUF + 1 + 0x13E), cmpi(6, 6), ('bne', 'lf2'), mov(7, 2), call('LKG'), ('bra', 'lf9'),
        lab('lf2'), imm(6, 0), lab('lf3'), cmp(6, 8), ('bne', 'lf4'), mov(7, 2), call('LKG'), ('bra', 'lf5'),
        lab('lf4'), mov(6, 1), call('LKSRC'), mov(7, 1), imm(3, SIZE), b('7f8f'), lab('lf5'), addi(7, SIZE), addi(6, 1), cmpi(6, len(LOOKS)), ('bltu', 'lf3'),
        lab('lf9'), pop(6, 8), RET,

        # ---- the ways in and out
        # its tile on the list tapped or pressed
        lab('LOPEN'), call('PCLOSE'), *sti(M.FUNC, M.SET), call('LKCUR'), *st(LCUR, 1), *sti(LACT, 0), *sti(LPAGE, 5), imm(1, 1), jump(M.BEEP),
        # the knob: r1 = the direction -> r1 = 1 if it was for one of our pages
        lab('LKN'), *ld(2, LPAGE), cmpi(2, 0), ('bne', 'lk1'), jump(M.PMG['KNOB']),
        lab('lk1'), mov(1, 3), *ld(1, LACT), cmpi(1, 0), ('beq', 'lk2'), mov(3, 2), call('CSTEP'), ('bra', 'lk9'),
        lab('lk2'), imm(4, C_BACK), cmpi(2, 6), ('beq', 'lk3'), imm(4, len(LOOKS)), lab('lk3'), *ld(1, LCUR), cmpi(3, 0), ('blt', 'lk4'), cmp(4, 1), ('bgeu', 'lk9'), addi(1, 1), ('bra', 'lk5'),
        lab('lk4'), cmpi(1, 0), ('beq', 'lk9'), subi(1, 1), lab('lk5'), *st(LCUR, 1), lab('lk9'), imm(1, 1), RET,
        # its press: what the cursor stands on; with a cell open, done with it
        lab('LPR'), *ld(2, LPAGE), cmpi(2, 0), ('bne', 'lp1'), jump(M.PMG['PRESS']),
        lab('lp1'), *ld(1, LACT), cmpi(1, 0), ('beq', 'lp2'), *sti(LACT, 0), imm(1, 1), call(M.BEEP), ('bra', 'lk9'),
        lab('lp2'), *ld(1, LCUR), cmpi(2, 6), ('beq', 'lp3'), addi(1, PLACES), lab('lp3'), call('LGO'), ('bra', 'lk9'),
        # a tap: r1 = 0 at the press, r2 = the place.  One meant for the other page, on its way when the page changed, does nothing
        lab('LTAP'), cmpi(1, 0), ('bne', 'lx9'), push(6, 6), mov(2, 6), *scr(1), cmpi(1, 8), ('bne', 'lx8'), *ld(1, LPAGE), cmpi(1, 0), ('beq', 'lx8'), cmpi(6, PLACES), ('bgeu', 'lx2'),
        cmpi(1, 6), ('bne', 'lx8'), *st(LCUR, 6), ('bra', 'lx3'), lab('lx2'), cmpi(1, 5), ('bne', 'lx8'), mov(6, 1), subi(1, 15), subi(1, 15), subi(1, PLACES - 30), *st(LCUR, 1),
        lab('lx3'), mov(6, 1), call('LGO'), lab('lx8'), pop(6, 6), lab('lx9'), RET,
        # r1 = the place chosen
        lab('LGO'), push(6, 7), mov(1, 6), imm(1, 1), call(M.BEEP),
        cmpi(6, PLACES), ('bltu', 'go1'), cmpi(6, CODES - 1), ('beq', 'go0'), mov(6, 1), subi(1, 15), subi(1, 15), subi(1, PLACES - 30), call('GOTO'), ('bra', 'go9'),
        lab('go0'), *ld(1, M.STYLE_AT), *st(LCUR, 1), *sti(LACT, 0), *sti(LPAGE, 6), ('bra', 'go9'),
        lab('go1'), cmpi(6, C_CELL), ('bltu', 'go2'), cmpi(6, C_DEF), ('bltu', 'go5'),
        lab('go2'), *sti(LACT, 0), cmpi(6, C_BACK), ('bne', 'go3'), *sti(LPAGE, 5), *sti(LCUR, len(LOOKS)), ('bra', 'go9'),
        lab('go3'), cmpi(6, C_DEF), ('bne', 'go4'), call('LKCUR'), mul(1, SIZE), li(2, 'LKDEF'), add(1, 2), call('LKS'), ('bra', 'go8'),
        lab('go4'), cmpi(6, C_ACC), ('bgeu', 'go6'),
        *ld(7, M.STYLE_AT), *st(M.STYLE_AT, 6), imm(1, 0), cmpi(7, M.PALE), ('bltu', 'gr1'), imm(1, 1), lab('gr1'), imm(2, 0), cmpi(6, M.PALE), ('bltu', 'gr2'), imm(2, 1),        # the ground; its own colours when it is of the other kind
        lab('gr2'), cmp(1, 2), ('beq', 'go8'),
        # an accent goes along, as it is on the other kind of ground (r1 = the kind left)
        li(2, 'LKACC'), cmpi(1, 0), ('beq', 'ga0'), addi(2, 4 * NACC), lab('ga0'), imm(3, NACC),
        lab('ga1'), lb(2, 1), *ld(4, M.FREQ), cmp(4, 1), ('bne', 'ga2'), lb(2, 1, 1), *ld(4, M.TEXT_COLOR), cmp(4, 1), ('bne', 'ga2'), lb(2, 1, 2), *ld(4, M.SCOPE), cmp(4, 1), ('bne', 'ga2'),
        lb(2, 1, 3), *ld(4, M.AUDIO_COLOR), low5(4), cmp(4, 1), ('bne', 'ga2'), cmpi(7, M.PALE), ('bltu', 'ga3'), addi(2, -4 * NACC), ('bra', 'go7'), lab('ga3'), addi(2, 4 * NACC), ('bra', 'go7'),
        lab('ga2'), addi(2, 4), subi(3, 1), ('bne', 'ga1'), li(2, 'LKGND'), mov(6, 1), shl(1, 2), add(1, 2), ('bra', 'go7'),
        lab('go6'), li(2, 'LKACC'), mov(6, 1), subi(1, C_ACC), shl(1, 2), add(1, 2), *ld(1, M.STYLE_AT), cmpi(1, M.PALE), ('bltu', 'go7'), addi(2, 4 * NACC),
        lab('go7'), lb(2, 1), *st(M.FREQ, 1), lb(2, 1, 1), *st(M.TEXT_COLOR, 1), lb(2, 1, 2), *st(M.SCOPE, 1), lb(2, 3, 3), *ld(1, M.AUDIO_COLOR), b('7521e0'), orr(3, 1), *st(M.AUDIO_COLOR, 1),
        lab('go8'), call('LKSAVE'), lab('go9'), pop(6, 7), RET,
        # a cell: open, and on the FUNC knob at home from now on, as a row picked on the list; open already: one step on, after the last the first
        lab('go5'), subi(6, C_CELL - 1) if C_CELL - 1 < 16 else addi(6, -(C_CELL - 1)), *ld(1, LACT), *st(LACT, 6), cmp(1, 6), ('beq', 'gc1'),
        li(14, 'LKIDS'), add(6, 14), lb(14, 1), cmpi(1, 0), ('beq', 'go9'), *st(M.FUNC, 1), ('bra', 'go9'),
        lab('gc1'), mov(6, 1), call('CVAL'), mov(1, 7), mov(6, 1), imm(2, 1), call('CSTEP'), mov(6, 1), call('CVAL'), cmp(1, 7), ('bne', 'go9'),
        imm(7, 40), lab('gc2'), mov(6, 1), b('fb26ff'), call('CSTEP'), subi(7, 1), ('bne', 'gc2'), ('bra', 'go9'),
        # r1 = a cell + 1 -> r1 = its value
        lab('CVAL'), li(14, 'LKIDS'), add(1, 14), lb(14, 14), cmpi(14, 0), ('beq', 'cv1'), mov(14, 1), jump('VALUE'),
        lab('cv1'), *ld(1, OPTS), andi(1, 3), RET,
        # r1 = a cell + 1, r2 = the direction: one step, by the routine the setting has everywhere
        lab('CSTEP'), push(6, 6), mov(1, 6), imm(1, 0), cmpi(2, 0), ('bgt', 'cs1'), imm(1, 1), lab('cs1'), *ctx(M.CTXM, M.K_DIR, 1, True),
        li(14, 'LKIDS'), add(6, 14), lb(14, 1), cmpi(1, 0), ('beq', 'cs2'), call('FIND'), cmpi(14, 0), ('beq', 'cs9'), b('ede103'), b('7f11'), ('bra', 'cs9'),
        lab('cs2'), mov(6, 1), call('CVAL'), *st(M.BARS, 1), li(3, M.BARS), imm(2, METERS), b('6601'), call(M.KNOB_STEP), *ld(2, M.BARS), *ld(1, OPTS),
        b('752170'), orr(2, 1), bit7(1), *st(OPTS, 1),
        lab('cs9'), call('LKSAVE'), pop(6, 6), RET,
        # ---- DV METER on FUNC's FM/C4FM tab: OFF, or the digital meter's picture
        # -> r1 = the picture, 0-2 (r14 used); a byte without our mark has none chosen
        lab('PICOF'), *ld(1, OPTS), cmpi(1, 0x80), ('bltu', 'po0'), shr(1, 4), andi(1, 7), cmpi(1, PICS + 1), ('bltu', 'po1'), lab('po0'), imm(1, 0), lab('po1'), RET,
        # -> r1 = its value, 0 OFF (r14 kept)
        lab('DVGET'), push(14, 14), *ld(1, M.AUDIO_COLOR), shr(1, 6), andi(1, 1), ('bne', 'dg0'), call('PICOF'), addi(1, 1), ('bra', 'dg1'), lab('dg0'), imm(1, 0), lab('dg1'), pop(14, 14), RET,
        # the knob, or a tap on its row.  OFF is bit 6 of A-COLOR's byte and leaves the picture where it was
        lab('KDV'), call('DVGET'), *st(M.BARS, 1), li(3, M.BARS), imm(2, PICS + 1), b('6601'), call(M.KNOB_STEP), *ld(2, M.BARS), *ld(1, M.AUDIO_COLOR), b('7521bf'), cmpi(2, 0), ('bne', 'dvk1'),
        b('753140'), *st(M.AUDIO_COLOR, 1), RET,
        lab('dvk1'), *st(M.AUDIO_COLOR, 1), subi(2, 1), shl(2, 4), *ld(1, OPTS), andi(1, 15), cmpi(1, METERS + 1), ('bltu', 'dvk2'), imm(1, 0), lab('dvk2'), orr(2, 1), bit7(1), *st(OPTS, 1), RET,
        *[x for n in range(CODES) for x in (lab('LT%d' % n), imm(2, n), jump('LTAP'))],
        lab('LKIDS'), data([0] + IDS),
        lab('LKDEF'), data(b''.join(map(pack, LOOKS))),
        lab('LKGND'), data(v for n in range(NBG) for v in ground_set(n, M.PALE)),
        lab('LKACC'), data(v for k in (1, 2) for a in ACCENTS for v in a[k]),
    ]
