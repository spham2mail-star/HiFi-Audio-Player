#!/usr/bin/env python3
"""
Cross-stitch art for the splash and the song menu: ../stitch_assets.h

    pip install pillow numpy
    python make_stitch.py

Everything is a 1-bit mask. Stitch masks use one cell per 2 x 2 screen pixels (the
firmware draws each cell as a small stitch). Text masks for the small print are
1 cell = 1 pixel. The vines are drawn here from curves (original art, inspired by
the red cross-stitch book cover stevie liked). The script lettering is Great Vibes (OFL).
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "stitch_assets.h"
SCRIPT = HERE / "fonts" / "GreatVibes-Regular.ttf"
SMALL = HERE.parent / "coverflow" / "fonts" / "Inter-Medium.otf"
SS = 12  # supersampling per cell

# Name options: big script word, small line along it, top-right line
TITLES = [
    ("Steven's", "HIGH FIDELITY AUDIO PLAYER", "HI-FI  ·  VOLUME 1"),
    ("Hi-Fi", "STEVEN'S AUDIO PLAYER", "HIGH FIDELITY  ·  NO. 1"),
    ("Stitch-Fi", "STEVEN'S HIGH FIDELITY PLAYER", "HI-FI  ·  VOLUME 1"),
]


class Pen:
    def __init__(self, w, h, k=1.0):
        self.w, self.h, self.k = w, h, k
        self.im = Image.new("L", (w * SS, h * SS), 0)
        self.d = ImageDraw.Draw(self.im)

    def S(self, pts):
        return [(x * SS * self.k, y * SS * self.k) for x, y in pts]

    def line(self, pts, w, col=255):
        self.d.line(self.S(pts), fill=col, width=max(1, int(w * SS * self.k)), joint="curve")

    def mask(self, thr=70):
        return np.asarray(self.im.resize((self.w, self.h), Image.BOX)) > thr


def bez(p, n=80):
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = p
    ts = np.linspace(0, 1, n)
    return [((1 - t) ** 3 * x0 + 3 * (1 - t) ** 2 * t * x1 + 3 * (1 - t) * t * t * x2 + t ** 3 * x3,
             (1 - t) ** 3 * y0 + 3 * (1 - t) ** 2 * t * y1 + 3 * (1 - t) * t * t * y2 + t ** 3 * y3) for t in ts]


def leaf(p, x, y, ang, L, wd):
    pts = [(L * (1 - math.cos(t)) / 2, wd * math.sin(t)) for t in np.linspace(0, math.pi, 24)]
    pts += [(L * (1 - math.cos(t)) / 2, -wd * 0.7 * math.sin(t)) for t in np.linspace(math.pi, 0, 24)]
    ca, sa = math.cos(ang), math.sin(ang)
    p.d.polygon(p.S([(x + a * ca - b * sa, y + a * sa + b * ca) for a, b in pts]), fill=255)
    p.line([(x + L * 0.15 * ca, y + L * 0.15 * sa), (x + L * 0.85 * ca, y + L * 0.85 * sa)], 0.8, 0)


def carnation(p, x, y, ang, size):
    ca, sa = math.cos(ang), math.sin(ang)
    R = lambda a, b: (x + a * ca - b * sa, y + a * sa + b * ca)
    p.d.polygon(p.S([R(0, -1.5), R(size * 0.45, -1.3), R(size * 0.45, 1.3), R(0, 1.5)]), fill=255)
    for k in range(-2, 3):
        a = k * 0.38
        tip = R(size * 0.45 + size * 0.62 * math.cos(a), size * 0.62 * math.sin(a))
        p.line([R(size * 0.45, 0), tip], 1.3)
        for j in (-1, 1):
            p.line([tip, R(size * 0.45 + size * 0.48 * math.cos(a + j * 0.16), size * 0.48 * math.sin(a + j * 0.16))], 0.9)


def spiral(p, cx, cy, r0, turns, sign=1):
    pts = []
    for t in np.linspace(0, turns * 2 * math.pi, 120):
        r = r0 * (1 - t / (turns * 2 * math.pi) * 0.85)
        pts.append((cx + r * math.cos(sign * t), cy + r * math.sin(sign * t)))
    p.line(pts, 1.1)


def dot(p, x, y, r=1.2):
    p.d.ellipse(p.S([(x - r, y - r), (x + r, y + r)]), fill=255)


def vine_splash():
    """Full-height vine for the splash, left two thirds of the screen (120 x 160 cells)."""
    p = Pen(120, 160, 1.5)
    stem = bez([(22, 104), (2, 92), (4, 72), (18, 64)]) + bez([(18, 64), (32, 56), (10, 44), (8, 32)]) + \
        bez([(8, 32), (6, 18), (18, 8), (30, 4)])
    p.line(stem, 1.6)
    spiral(p, 26, 96, 7, 1.4)
    p.line(bez([(18, 64), (30, 66), (38, 74), (44, 82)]), 1.2)
    p.line(bez([(9, 40), (16, 36), (22, 30), (26, 26)]), 1.1)
    for x, y, a, L, w in [(5, 86, -2.4, 9, 2.6), (8, 74, 0.5, 8, 2.4), (14, 58, -2.6, 9, 2.6), (20, 50, -0.4, 8, 2.2),
                          (6, 46, -2.8, 8, 2.4), (10, 22, -2.2, 7, 2.2), (14, 14, -0.9, 7, 2.0), (30, 70, 0.9, 7, 2.2),
                          (36, 72, -0.6, 6, 2.0)]:
        leaf(p, x, y, a, L, w)
    carnation(p, 30, 4, -0.15, 9)
    carnation(p, 44, 82, 0.9, 9)
    carnation(p, 26, 26, -0.8, 7)
    for x, y in [(12, 100), (34, 90), (2, 60)]:
        dot(p, x, y)
    return p.mask()


def vine_strip():
    """Narrow vine for the left edge of the song menu (22 x 160 cells)."""
    p = Pen(22, 160)
    pts = [(10 + 6 * math.sin(y / 14.0), y) for y in np.linspace(-2, 162, 200)]
    p.line(pts, 1.4)
    for k, y in enumerate(range(8, 160, 13)):
        x = 10 + 6 * math.sin(y / 14.0)
        side = 1 if k % 2 else -1
        leaf(p, x, y, (0.35 if side > 0 else math.pi - 0.35) - 0.5, 8, 2.3)
    carnation(p, 13, 52, -1.2, 8)
    carnation(p, 8, 118, -1.9, 8)
    spiral(p, 12, 88, 5, 1.2, -1)
    return p.mask()


def script_mask(text, cells_high, rotate=0, stroke=1):
    f = ImageFont.truetype(str(SCRIPT), cells_high * SS)
    sw = stroke * SS // 2
    bb = f.getbbox(text, stroke_width=sw)
    im = Image.new("L", (bb[2] - bb[0] + SS * 4, bb[3] - bb[1] + SS * 4), 0)
    ImageDraw.Draw(im).text((-bb[0] + SS * 2, -bb[1] + SS * 2), text, font=f, fill=255, stroke_width=sw, stroke_fill=255)
    if rotate:
        im = im.rotate(rotate, expand=True)
    w, h = im.size
    return trim(np.asarray(im.resize((max(1, w // SS), max(1, h // SS)), Image.BOX)) > 80)


def fit_script(text, max_w, max_h, rotate=0):
    for size in range(60, 8, -1):
        m = script_mask(text, size, rotate)
        if m.shape[1] <= max_w and m.shape[0] <= max_h:
            return m
    return m


def small_mask(text, px=9, rotate=0):
    f = ImageFont.truetype(str(SMALL), px * 3)
    bb = f.getbbox(text)
    im = Image.new("L", (bb[2] - bb[0] + 6, bb[3] - bb[1] + 6), 0)
    ImageDraw.Draw(im).text((-bb[0] + 3, -bb[1] + 3), text, font=f, fill=255)
    im = im.resize((im.width // 3, im.height // 3), Image.BOX)
    if rotate:
        im = im.rotate(rotate, expand=True)
    return trim(np.asarray(im) > 110)


def trim(m):
    rows, cols = np.where(m.any(1))[0], np.where(m.any(0))[0]
    return m[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]


def pack(m):
    h, w = m.shape
    bpr = (w + 7) // 8
    out = bytearray(h * bpr)
    for y, x in zip(*np.where(m)):
        out[y * bpr + x // 8] |= 0x80 >> (x % 8)
    return out


def emit(lines, name, m):
    data = pack(m)
    body = ",\n  ".join(", ".join(f"0x{v:02X}" for v in data[i:i + 24]) for i in range(0, len(data), 24))
    lines.append(f"static const uint8_t {name}_BITS[] PROGMEM = {{\n  {body}\n}};")
    lines.append(f"static const Mask {name} = {{{m.shape[1]}, {m.shape[0]}, {name}_BITS}};\n")


def main():
    lines = ["// Generated by ui/make_stitch.py. Do not edit by hand.", "#pragma once", "#include <stdint.h>", "",
             "struct Mask { uint8_t w, h; const uint8_t *bits; };  // 1 bit per cell, MSB first", ""]
    emit(lines, "VINE", vine_splash())
    emit(lines, "STRIP", vine_strip())
    for i, (big, sub, top) in enumerate(TITLES):
        emit(lines, f"TITLE_V{i}", fit_script(big, 50, 140, rotate=-90))  # splash, reads top to bottom
        emit(lines, f"TITLE_H{i}", fit_script(big, 88, 22))               # menu header
        emit(lines, f"SUB_V{i}", small_mask(sub, rotate=-90))
        emit(lines, f"SUB_H{i}", small_mask(sub, px=8))
        emit(lines, f"TOP{i}", small_mask(top))
    lines.append("static const Mask *const TITLE_V[] = {&TITLE_V0, &TITLE_V1, &TITLE_V2};")
    lines.append("static const Mask *const TITLE_H[] = {&TITLE_H0, &TITLE_H1, &TITLE_H2};")
    lines.append("static const Mask *const SUB_V[] = {&SUB_V0, &SUB_V1, &SUB_V2};")
    lines.append("static const Mask *const SUB_H[] = {&SUB_H0, &SUB_H1, &SUB_H2};")
    lines.append("static const Mask *const TOP[] = {&TOP0, &TOP1, &TOP2};")
    OUT.write_text("\n".join(lines) + "\n")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
