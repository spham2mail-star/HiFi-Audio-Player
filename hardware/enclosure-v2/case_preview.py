"""Renders for the full v2 case (chassis.py): assembly views, the printed parts, and sections with the boards.

  python case_preview.py views.png parts.png sections.png
"""
import sys
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import cadquery as cq
import chassis as K
import coupon as C
import layout_rev3 as L
import preview as P

PLA, LIDC, GL, KC, LT = (0.20, 0.205, 0.225), (0.24, 0.245, 0.27), (0.05, 0.06, 0.08), (0.27, 0.275, 0.30), \
    (0.20, 0.36, 0.62)
rgb = lambda h: tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
m = lambda s: s.mirror("YZ")


def caps():
    out = None
    for (x, y) in K.KEY_C:
        c = C.cap(1).translate((x, y, 0))
        out = c if out is None else out.union(c)
    return out


def switches():
    out = None
    for (x, y) in K.KEY_C:
        s = K.box(x - 7.0, x + 7.0, y - 7.0, y + 7.0, C.Z_BODY - 5.0, C.Z_BODY)
        s = s.union(K.box(x - 7.75, x + 7.75, y - 7.75, y + 7.75, C.Z_HOUSING_TOP, C.Z_BODY - 5.0))
        out = s if out is None else out.union(s)
    return out


def boards():
    o = K.occupants()
    cols = {k: rgb(v[6]) for k, v in L.PARTS.items()}
    cols.update(tft_board=rgb("#4f7fbf"), tact_strip=rgb("#2f7d4f"), slide_sw=rgb("#c9a227"))
    return [(o[k], cols[k], 0.2) for k in ("dac", "mt", "esp", "tp", "sd", "bat", "tft_board", "tact_strip",
                                          "slide_sw")]


def views(out, ps):
    glass = K.box(K.GX0, K.GX1, K.GY_B, K.GY_T, K.Z_GLASS, K.Z_BOARD)
    lit = K.box(*L.CONTENT, K.Z_GLASS - 0.02, K.Z_GLASS)
    front = [(m(ps["front_shell"]), PLA, .15), (m(glass), GL, 1.0), (m(lit), LT, .1), (m(caps()), KC, .2),
             (m(ps["rocker"]), KC, .2), (m(ps["switch_cover"]), KC, .2), (m(ps["back_lid"]), LIDC, .15)]
    inside = ([(m(ps["front_shell"]), PLA, .15), (m(ps["switch_plate"]), rgb("#5a5f6a"), .1),
               (m(ps["sd_support"]), rgb("#8a6fb0"), .1), (m(ps["sd_strut"]), rgb("#8a6fb0"), .1),
               (m(ps["rocker"]), KC, .2)]
              + [(m(s), c, g) for s, c, g in boards()])
    shell_only = [(m(ps["front_shell"]), PLA, .15), (m(ps["rocker"]), KC, .2), (m(ps["switch_cover"]), KC, .2)]
    fig = plt.figure(figsize=(20, 10.5), facecolor=P.BG)
    gs = fig.add_gridspec(1, 4, wspace=0.03)
    shots = [(front, (0.45, 0.35, -1.0), (0, 1, 0), (0.4, 0.6, -0.7), "front, screen on"),
             (front, (-0.5, 0.35, 1.0), (0, 1, 0), (-0.3, 0.6, 0.8), "back, lid on"),
             (shell_only, (0.15, -0.2, 1.0), (0, 1, 0), (0.3, 0.5, 0.8), "front shell from the back:\nclips, fins, rails"),
             (inside, (0.15, -0.2, 1.0), (0, 1, 0), (0.3, 0.5, 0.8), "lid off: boards, switch plate,\nSD support")]
    for i, (parts, d, up, li, t) in enumerate(shots):
        ax = fig.add_subplot(gs[i], facecolor=P.BG)
        ax.imshow(P.render_multi(parts, d, up, px=1000, light=li)); ax.set_axis_off()
        ax.set_title(t, fontsize=12)
    fig.suptitle(f"v2 case, layout rev 3: {L.WC:.1f} x {L.LC:.1f} x {L.T:.1f} mm, all printed parts",
                 fontsize=15, fontweight="bold")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.88, bottom=0.02)
    fig.savefig(out, dpi=100, facecolor=P.BG)
    print(out)


NOTES = {
    "front_shell": "face down, 0.1 mm first layers\nfor the screen lip",
    "back_lid": "outer face down",
    "switch_plate": "plate down, pockets up",
    "keycap": "print 5, top down, 0.12 mm layers",
    "rocker": "outer face down",
    "switch_cover": "outer face down",
    "sd_support": "on its side, flush face down",
    "sd_strut": "flat",
}


def parts_sheet(out, ps):
    order = ["front_shell", "back_lid", "switch_plate", "keycap", "rocker", "switch_cover", "sd_support",
             "sd_strut"]
    fig = plt.figure(figsize=(20, 9.5), facecolor=P.BG)
    gs = fig.add_gridspec(2, 5, wspace=0.05, hspace=0.25)
    for i, n in enumerate(order):
        s = ps[n] if n == "keycap" else m(ps[n])
        bb = s.val().BoundingBox()
        ax = fig.add_subplot(gs[i // 4, i % 4], facecolor=P.BG)
        d = (0.5, -0.8, 0.75) if n not in ("back_lid", "switch_plate") else (0.5, -0.8, -0.75)
        ax.imshow(P.render_multi([(s, PLA if n != "keycap" else KC, .15)], d, (0, 0, 1) if d[2] > 0 else (0, 0, -1),
                                 px=800, light=(0.3, -0.5, 0.8) if d[2] > 0 else (0.3, -0.5, -0.8)))
        ax.set_axis_off()
        ax.set_title(f"{n}  {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm\n{NOTES[n]}", fontsize=11)
    ax = fig.add_subplot(gs[:, 4], facecolor=P.BG); ax.set_axis_off()
    ax.text(0, 0.95, "Print list (black PLA)", fontsize=13, fontweight="bold", va="top")
    rows = ["front shell x1", "back lid x1", "switch plate x1", "keycap x5", "rocker x1", "switch cover x1",
            "SD support x1", "SD strut x1"]
    for k, r in enumerate(rows):
        ax.text(0, 0.82 - k * 0.09, r, fontsize=12, va="top")
    fig.suptitle("v2 case: the printed parts", fontsize=15, fontweight="bold")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.02)
    fig.savefig(out, dpi=100, facecolor=P.BG)
    print(out)


def sec(ax, ps, origin, normal, axes, title, flipx=False, extra=()):
    f = (lambda polys: [p * [-1, 1] for p in polys]) if flipx else (lambda polys: polys)
    P.fill(ax, f(P.section(ps["front_shell"], origin, normal, axes)), "#33353b", z=2)
    P.fill(ax, f(P.section(ps["back_lid"], origin, normal, axes)), "#5d606a", z=2)
    P.fill(ax, f(P.section(ps["switch_plate"], origin, normal, axes)), "#5a6f9a", z=2)
    P.fill(ax, f(P.section(ps["sd_support"], origin, normal, axes)), "#8a6fb0", z=2)
    P.fill(ax, f(P.section(ps["sd_strut"], origin, normal, axes)), "#8a6fb0", z=2)
    P.fill(ax, f(P.section(ps["rocker"], origin, normal, axes)), "#777", z=2)
    P.fill(ax, f(P.section(ps["switch_cover"], origin, normal, axes)), "#777", z=2)
    o = K.occupants()
    cols = {k: v[6] for k, v in L.PARTS.items()}
    cols.update(tft_board="#4f7fbf", tft_glass="#16324f", jack="#b08fd0", usb_c="#9fd0a5", sd_card="#e0e0e0",
                tact_strip="#2f7d4f", slide_sw="#c9a227", slide_knob="#c9a227", esp_usb="#777")
    for k in list(cols) + [f"mx{i}" for i in range(5)] + ["tact-1", "tact1"]:
        if k not in o:
            continue
        polys = f(P.section(o[k], origin, normal, axes))
        P.fill(ax, polys, cols.get(k, "#bbbbbb"), alpha=0.85, z=1.5)
    ax.set_aspect("equal"); ax.tick_params(labelsize=7)
    ax.set_title(title, fontsize=11)


def sections(out, ps):
    fig = plt.figure(figsize=(20, 12), facecolor=P.BG)
    gs = fig.add_gridspec(2, 2, hspace=0.25, wspace=0.08)
    ax = fig.add_subplot(gs[0, 0], facecolor=P.BG)
    yc = 20.0
    sec(ax, ps, (0, yc, 0), (0, 1, 0), [0, 2], f"across the screen zone (y = {yc:g}): TFT, DAC / MT3608, battery | "
                                                 "ESP32, TP4056, microSD")
    ax.set_xlim(-34, 34); ax.set_ylim(21.5, -1.5)
    ax = fig.add_subplot(gs[0, 1], facecolor=P.BG)
    sec(ax, ps, (0, L.ROCKER_Y, 0), (0, 1, 0), [0, 2], "across the Left / Sel / Right keys: rocker (left), "
                                                       "slide switch (right)")
    ax.set_xlim(-34, 34); ax.set_ylim(21.5, -1.5)
    ax = fig.add_subplot(gs[1, 0], facecolor=P.BG)
    x = L.USBC[0]
    sec(ax, ps, (x, 0, 0), (1, 0, 0), [1, 2], f"along the right column (x = {x:.1f}): USB-C + microSD at the top, "
                                              "Up / Sel / Down keys")
    ax.set_xlim(-54, 54); ax.set_ylim(21.5, -1.5)
    ax = fig.add_subplot(gs[1, 1], facecolor=P.BG)
    x = L.JACK[0]
    sec(ax, ps, (x, 0, 0), (1, 0, 0), [1, 2], f"along the left column (x = {x:.1f}): headphone jack, DAC, battery")
    ax.set_xlim(-54, 54); ax.set_ylim(21.5, -1.5)
    fig.suptitle("v2 case sections (front view x, depth down; face at the top). Dark = printed parts, colour = boards",
                 fontsize=14, fontweight="bold")
    fig.subplots_adjust(left=0.04, right=0.99, top=0.92, bottom=0.04)
    fig.savefig(out, dpi=100, facecolor=P.BG)
    print(out)


if __name__ == "__main__":
    ps = K.build()
    views(sys.argv[1] if len(sys.argv) > 1 else "case-views.png", ps)
    if len(sys.argv) > 2:
        parts_sheet(sys.argv[2], ps)
    if len(sys.argv) > 3:
        sections(sys.argv[3], ps)
