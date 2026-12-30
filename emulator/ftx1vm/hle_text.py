"""Stand-in for the stock text renderer (DISPLAY 0x23D64).

The radio's UI text is drawn by DynaComware's DigiType engine from a font
blob in the display board's QSPI flash (memory-mapped at 0x18000000, table at
0x18004000).  That flash is factory-programmed and is NOT part of the .SFL
update, so in the emulator the font open at 0x23880 fails, the font handle at
0x607C07A8 stays NULL and every label (mode, softkeys, menus) draws nothing.

This hook keeps the firmware's own layout -- string, position, size, colour,
alignment and target framebuffer all come from the stock call -- and only
substitutes the glyph rasteriser (Roboto Condensed Bold, OFL).  On the real
radio the native font is used; nothing here goes into a patch.

Stock call: r0=framebuffer r1=u16 glyphs r2=count r3=font px
            sp[0]=line px  sp[1]=fg RGB565  sp[2]=bg RGB565  sp[3]=x  sp[4]=y
            sp[5]=align (0 centre, bit0 left, bit2 right) ...
"""
import struct
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
                               UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_R6)

TEXT_FN = 0x23D64
W, H = 800, 480
FONT = Path(__file__).with_name("fonts") / "Roboto-VF.ttf"
# Calibrated against a real FTX-1 screenshot (SQ9PD site/images/main.png):
# the size argument is the em in pixels (size 20 -> 14 px caps), the top of
# the capitals sits 1 px below y, baseline = y + 0.70*size, and the real face
# is ~6 % wider than Roboto at weight 800.
SCALE = 1.0
CAP = 0.70
HSTRETCH = 1.0
TRACK = 0.075          # extra letter spacing, fraction of size (real face is airier)
WEIGHT, WIDTH = 700, 100


def _rgb(c):
    return np.array([((c >> 11) & 31) * 255 // 31, ((c >> 5) & 63) * 255 // 63, (c & 31) * 255 // 31], np.float32)


class TextHLE:
    def __init__(self, core, log=print):
        self.core = core
        self.fonts = {}
        self.calls = []            # (text, x, y, size, fg, align) for probes
        self.record = False
        core.uc.hook_add(__import__("unicorn").UC_HOOK_CODE, self._hook,
                         begin=0x60400000 + TEXT_FN, end=0x60400000 + TEXT_FN)
        core.uc.hook_add(__import__("unicorn").UC_HOOK_CODE, self._hook_past_veneer,
                         begin=0x60400000 + TEXT_FN + 8, end=0x60400000 + TEXT_FN + 8)

    def __getstate__(self):
        # Pillow pickles a FreeTypeFont as path and size only: a font restored
        # from a snapshot lost set_variation_by_axes and drew text narrower than
        # a live run did.  Leave the cache out; font() rebuilds it with the axes.
        return {**self.__dict__, 'fonts': {}}

    def __setstate__(self, state):
        self.__dict__.update(state, fonts={})       # older snapshots carry the narrow fonts

    def font(self, px):
        f = self.fonts.get(px)
        if f is None:
            f = ImageFont.truetype(str(FONT), px)
            try:
                f.set_variation_by_axes([WEIGHT, WIDTH])
            except Exception:
                pass
            self.fonts[px] = f
        return f

    def _hook_past_veneer(self, uc, _a, _s, _u):
        """A build that hooks the text routine comes back here,
        past its first two instructions: undo them, then draw."""
        sp = uc.reg_read(UC_ARM_REG_SP)
        saved = struct.unpack("<14I", uc.mem_read(sp, 56))       # push {r0-r12, lr}; mov r6, r0
        uc.reg_write(UC_ARM_REG_R6, saved[6])
        uc.reg_write(UC_ARM_REG_LR, saved[13])
        uc.reg_write(UC_ARM_REG_SP, sp + 56)
        self._render(uc)

    def _hook(self, uc, _a, _s, _u):
        if bytes(uc.mem_read(0x60400000 + TEXT_FN, 4)) != b"\x04\xf0\x1f\xe5":     # ldr pc, [pc, #-4]: a veneer
            self._render(uc)

    def _render(self, uc):
        fb, gp, n, size = (uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3))
        sp = uc.reg_read(UC_ARM_REG_SP)
        line, fg, bg, x, y, align = struct.unpack("<6i", uc.mem_read(sp, 24))
        if 0 < n < 256 and 0 < size < 200:
            text = bytes(uc.mem_read(gp, 2 * n)).decode("utf-16le", "replace").rstrip("\x00")
            if self.record:
                self.calls.append((text, x, y, size, line, fg & 0xFFFF, align))
            try:
                self.draw(uc, fb, text, x, y, size, line, fg & 0xFFFF, align, bg & 0xFFFF)
            except Exception:
                pass
        uc.reg_write(UC_ARM_REG_R0, 0)
        self.core._goto(uc, uc.reg_read(UC_ARM_REG_LR))

    def draw(self, uc, fb, text, x, y, size, line, fg, align, bg=0):
        if not text.strip() or not (0x60000000 <= fb < 0x60A00000):
            return
        f = self.font(max(6, round(size * SCALE)))
        l, t, r, b = f.getbbox(text, anchor="ls")
        track = TRACK * size
        width = sum(f.getlength(ch) for ch in text) + track * (len(text) - 1)
        mw, mh = int(width - l + 6), b - t + 4
        mask = Image.new("L", (mw, mh))
        d = ImageDraw.Draw(mask); pen = 2 - l
        for ch in text:                                   # per-glyph for tracking
            d.text((pen, 2 - t), ch, font=f, fill=255, anchor="ls")
            pen += f.getlength(ch) + track
        bb = mask.getbbox()
        if bb:
            mask = mask.crop((0, 0, bb[2] + 2, mh)); mw = mask.size[0]
        if HSTRETCH != 1.0:
            mw = max(1, round(mw * HSTRETCH))
            mask = mask.resize((mw, mh), Image.LANCZOS)
        tw = mw - 4
        if align & 1:
            x0 = x
        elif align & 4:
            x0 = x - tw
        else:
            x0 = x - tw // 2
        base = y + round(CAP * size)
        bx, by = x0 - 2, base + t - 2
        cx0, cy0, cx1, cy1 = max(bx, 0), max(by, 0), min(bx + mw, W), min(by + mh, H)
        if cx1 <= cx0 or cy1 <= cy0:
            return
        a = np.asarray(mask, np.float32)[cy0 - by:cy1 - by, cx0 - bx:cx1 - bx, None] / 255.0
        col = _rgb(fg)
        rows = cy1 - cy0
        off0 = fb + 2 * (cy0 * W + cx0)
        px = np.frombuffer(bytes(uc.mem_read(fb + 2 * cy0 * W, 2 * W * rows)), "<u2").reshape(rows, W)[:, cx0:cx1].astype(np.uint32)
        if bg: px[(px == 0) & (a[..., 0] > 0)] = bg      # over nothing the edges are mixed with the background the caller names, as in the radio
        cur = np.stack([((px >> 11) & 31) * 255 / 31, ((px >> 5) & 63) * 255 / 63, (px & 31) * 255 / 31], 2)
        out = (cur * (1 - a) + col * a).round().astype(np.uint32)
        v = (((out[..., 0] * 31 // 255) << 11) | ((out[..., 1] * 63 // 255) << 5) | (out[..., 2] * 31 // 255)).astype("<u2")
        # Layers above GR0 key out pure black (0x0000) as transparent, so
        # black glyph pixels would punch holes in pop-ups; use the darkest
        # non-key colour instead.
        v[(v == 0) & (a[..., 0] > 0)] = 0x0001
        # Untouched pixels stay exactly as they were: the 565 -> 8 bit -> 565
        # round trip above loses a step (0x3186 grey became 0x2986), which drew
        # faint boxes around text on grey backgrounds.
        keep = a[..., 0] == 0
        v[keep] = px[keep].astype("<u2")
        for i in range(rows):
            uc.mem_write(fb + 2 * ((cy0 + i) * W + cx0), v[i].tobytes())
