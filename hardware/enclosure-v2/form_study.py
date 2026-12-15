"""Exterior form study for the v2 case (shape only, no internals): rounder plan corners, soft front bevel,
rounded back edge, flush screen glass, pillow keys."""
import sys, math
import cadquery as cq
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import coupon as C
import preview as P

W, L = 62.0, 113.5

def body(T, Rc, bevel, blend, Rb, L=L, Wd=W):
    b = (cq.Workplane("XY").rect(Wd, L).extrude(T).edges("|Z").fillet(Rc))
    if bevel > 0:
        b = b.faces("<Z").edges().chamfer(bevel)            # front face is z=0
        if blend > 0:
            b = b.faces("<Z").edges().fillet(blend)          # soften face/bevel line
    else:
        b = b.faces("<Z").edges().fillet(blend)
    b = b.faces(">Z").edges().fillet(Rb)                    # back edge
    return b

GLASS_T = 1.75      # board front to glass top (stevie, Dec 15)
FRONT_ROUND = 4.0   # stevie Dec 15: softer front edge (was a 1.8 mm 45 deg bevel + 0.8 blends)
MIN_WALL = 0.8


def top_gap(R, glass=GLASS_T, wall=MIN_WALL):
    """Inset of the TFT board's top edge from the outer top surface so its front corner (glass depth)
    keeps `wall` of plastic under a front round of radius R. 0.5 = the flat-wall pocket of layout rev 2."""
    if R <= glass:
        return 0.5
    return max(0.5, R - math.sqrt(max((R - wall) ** 2 - (R - glass) ** 2, 0.0)))


def length(R):
    """Case length: layout rev 2 (113.5 with the board 0.5 from the top) plus what the front round needs."""
    return L + top_gap(R) - 0.5


GLASS_TOP = 7.0     # glass edge to the board's top (non-pin) edge (to confirm; ~6-7)
LIT_TOP = 12.2      # lit area edge to the board's top edge (v1: lit area 8 mm from the pin edge, 40.8 long)


def build(T=20.0, Rc=8.0, bevel=0.0, blend=FRONT_ROUND, Rb=3.0, flush=True, drop=0.0):
    """drop: extra plastic above the screen (mm). The screen, keys and everything below move down with it."""
    Lc = length(blend) + drop
    b = body(T, Rc, bevel, blend, Rb, Lc)
    # screen: TFT pressed to the top wall; glass 34.5 x 48, GLASS_TOP from the board's top edge
    top_in = Lc / 2 - top_gap(blend) - drop    # rounds > ~2 mm push the board down
    gy1 = top_in - GLASS_TOP; gy0 = gy1 - 48.0
    glass = C.box(-34.5 / 2, 34.5 / 2, gy0, gy1, 0, GLASS_T)
    win = C.box(-34.5 / 2 - 0.15, 34.5 / 2 + 0.15, gy0 - 0.15, gy1 + 0.15, -1, 3.0)
    b = b.cut(win)
    # D-pad cross opening + caps
    kc_y = gy0 - 0.0
    tft_bottom = top_in - 61.0
    up_y = tft_bottom - 2.5 - C.KEY / 2
    centres = [(0, up_y), (-16, up_y - 16), (0, up_y - 16), (16, up_y - 16), (0, up_y - 32)]
    for (x, y) in centres:
        b = b.cut(C.rbox(C.KEY + 2 * C.CAP_CLR, C.KEY + 2 * C.CAP_CLR, C.CAP_R + C.CAP_CLR, -1, 3, x, y))
    caps = None
    for (x, y) in centres:
        c = C.pillow_plate(C.CAP_R, C.CAP_EDGE, C.CAP_DOME).translate((x, y, 0))
        caps = c if caps is None else caps.union(c)
    # volume rocker (left), switch cover (right), top ports
    rz = T * 0.42
    rk = C.rbox(1.6, 24, 0.7, 0, 6, -W / 2 - 0.0, top_in - 26)
    rocker = (cq.Workplane("YZ", origin=(-W / 2 - 0.8, top_in - 26, rz)).rect(24, 6).extrude(2.3)
              .edges("|X").fillet(2.0))
    b = b.cut(cq.Workplane("YZ", origin=(-W / 2 - 1, top_in - 26, rz)).rect(24.4, 6.4).extrude(3))
    sw = (cq.Workplane("YZ", origin=(W / 2 - 1.5, top_in - 20, rz)).rect(8, 4).extrude(2.1)
          .edges("|X").fillet(1.5))
    b = b.cut(cq.Workplane("YZ", origin=(W / 2 - 2, top_in - 20, rz)).rect(8.4, 4.4).extrude(3))
    b = b.cut(cq.Workplane("XZ", origin=(-15.5, Lc / 2 + 1, 7.5)).rect(9.0, 3.4).extrude(4).edges("|Y").fillet(1.2))  # USB-C
    b = b.cut(cq.Workplane("XZ", origin=(20.5, Lc / 2 + 1, 9.0)).circle(3.3).extrude(4))                             # jack
    b = b.cut(cq.Workplane("XZ", origin=(18.2, Lc / 2 + 1, 15.8)).rect(11.6, 1.5).extrude(4))                        # SD
    # built in "seen from the front" x; the face looks down -z, so mirror to put +x on the viewer's right
    m = lambda s: s.mirror("YZ")
    return m(b), m(glass), m(caps), m(rocker.union(sw))

if __name__ == "__main__" and (len(sys.argv) < 2 or sys.argv[1] not in ("compare", "forehead")):
    out = sys.argv[1] if len(sys.argv) > 1 else "form-study.png"
    b, glass, caps, side = build()
    PLA, GL, KC = (0.20, 0.205, 0.225), (0.05, 0.06, 0.08), (0.24, 0.245, 0.27)
    parts = [(b, PLA, 0.15), (glass, GL, 1.0), (caps, KC, 0.2), (side, KC, 0.2)]
    views = [((0.45, 0.35, -1.0), (0, 1, 0), (0.4, 0.6, -0.7), "front"),
             ((1.0, 0.25, -0.55), (0, 1, 0), (0.6, 0.6, -0.5), "left side: volume rocker"),
             ((-0.35, 1.0, -0.25), (0, 0, -1), (-0.2, 1.0, -0.6), "top edge: charge, headphones, microSD")]
    fig = plt.figure(figsize=(16, 8.2), facecolor=P.BG)
    for i, (d, up, li, t) in enumerate(views):
        ax = fig.add_subplot(1, 3, i + 1, facecolor=P.BG)
        ax.imshow(P.render_multi(parts, d, up, px=950, light=li)); ax.set_axis_off(); ax.set_title(t, fontsize=10.5)
    fig.suptitle(f"v2 rounder form study: about 62 x {length(FRONT_ROUND):.1f} x 20 mm, 8 mm corners, "
                 f"{FRONT_ROUND:g} mm front round, 3 mm back round, glass flush with the face",
                 fontsize=12, fontweight="bold")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.02, wspace=0.03)
    fig.savefig(out, dpi=120, facecolor=P.BG)
    print(out)


def build_landscape(R=6.0, forehead=9.5, chin=None, Lc=None, T=20.0, Rc=8.0, Rb=3.0):
    """Screen turned sideways (iPod-style). The 61 mm board now runs across the case, so the width is set by
    the board plus what the front round needs at both ends. Give chin (screen to Up key) or the case length."""
    g = top_gap(R)
    Wc = 61.0 + 2 * g
    dpad = 0.4 + 3 * C.KEY + 2 * 0.5 + 0.4 + 1.6        # Up opening top to case bottom
    if Lc is None:
        Lc = forehead + 34.5 + chin + dpad
    b = body(T, Rc, 0.0, R, Rb, Lc, Wc)
    gy1 = Lc / 2 - forehead; gy0 = gy1 - 34.5
    gx1 = 30.5 - GLASS_TOP; gx0 = gx1 - 48.0              # board centred; non-pin end at +x
    glass = C.box(gx0, gx1, gy0, gy1, 0, GLASS_T)
    b = b.cut(C.box(gx0 - 0.15, gx1 + 0.15, gy0 - 0.15, gy1 + 0.15, -1, 3.0))
    lx1 = 30.5 - LIT_TOP
    lit = C.box(lx1 - 40.8, lx1, gy0 + 1.95, gy0 + 1.95 + 30.6, -0.02, 0.0)
    up_y = -Lc / 2 + 1.6 + 0.4 + C.KEY / 2 + 32
    centres = [(0, up_y), (-16, up_y - 16), (0, up_y - 16), (16, up_y - 16), (0, up_y - 32)]
    caps = None
    for (x, y) in centres:
        b = b.cut(C.rbox(C.KEY + 2 * C.CAP_CLR, C.KEY + 2 * C.CAP_CLR, C.CAP_R + C.CAP_CLR, -1, 3, x, y))
        c = C.pillow_plate(C.CAP_R, C.CAP_EDGE, C.CAP_DOME).translate((x, y, 0))
        caps = c if caps is None else caps.union(c)
    rz, ry = T * 0.42, Lc / 2 - 29
    rocker = (cq.Workplane("YZ", origin=(-Wc / 2 - 0.8, ry, rz)).rect(24, 6).extrude(2.3).edges("|X").fillet(2.0))
    b = b.cut(cq.Workplane("YZ", origin=(-Wc / 2 - 1, ry, rz)).rect(24.4, 6.4).extrude(3))
    sw = (cq.Workplane("YZ", origin=(Wc / 2 - 1.5, ry + 6, rz)).rect(8, 4).extrude(2.1).edges("|X").fillet(1.5))
    b = b.cut(cq.Workplane("YZ", origin=(Wc / 2 - 2, ry + 6, rz)).rect(8.4, 4.4).extrude(3))
    b = b.cut(cq.Workplane("XZ", origin=(-15.5, Lc / 2 + 1, 7.5)).rect(9.0, 3.4).extrude(4).edges("|Y").fillet(1.2))
    b = b.cut(cq.Workplane("XZ", origin=(20.5, Lc / 2 + 1, 9.0)).circle(3.3).extrude(4))
    b = b.cut(cq.Workplane("XZ", origin=(18.2, Lc / 2 + 1, 15.8)).rect(11.6, 1.5).extrude(4))
    m = lambda s: s.mirror("YZ")
    return m(b), m(glass), m(caps), m(rocker.union(sw)), m(lit), Wc, Lc


def borders(R, drop=0.0):
    """(forehead, side) plastic widths around the glass and around the lit area."""
    g = top_gap(R) + drop
    return (g + GLASS_TOP, (W - 34.5) / 2), (g + LIT_TOP, (W - 30.6) / 2)


def compare_forehead(out, R=6.0, drops=(0.0, 2.0, 3.75)):
    """Straight-on views: screen off (glass) and on (lit area) for several amounts of extra forehead."""
    PLA, GL, KC, LIT = (0.20, 0.205, 0.225), (0.05, 0.06, 0.08), (0.24, 0.245, 0.27), (0.20, 0.36, 0.62)
    n = len(drops)
    fig = plt.figure(figsize=(5.0 * n, 18.4), facecolor=P.BG)
    for j, dr in enumerate(drops):
        b, glass, caps, side = build(blend=R, drop=dr)
        Lc = length(R) + dr
        top_in = Lc / 2 - top_gap(R) - dr
        lit = C.box(-30.6 / 2, 30.6 / 2, top_in - LIT_TOP - 40.8, top_in - LIT_TOP, -0.02, 0.0)
        (fg, sg), (fl, sl) = borders(R, dr)
        for i, on in enumerate((False, True)):
            parts = [(b, PLA, 0.15), (glass, GL, 1.0), (caps, KC, 0.2), (side, KC, 0.2)]
            if on:
                parts.append((lit, LIT, 0.1))
            ax = fig.add_subplot(2, n, i * n + j + 1, facecolor=P.BG)
            img = P.render_multi(parts, (0.0, 0.0, -1.0), (0, 1, 0), px=900, light=(0.35, 0.55, -0.75))
            mmpx = Lc / (0.9 * 900)                      # same scale for every option (render fits the length)
            h, w = img.shape[:2]
            x0, y0 = (70 - w * mmpx) / 2, 124 - h * mmpx
            ax.imshow(img, extent=[x0, x0 + w * mmpx, y0 + h * mmpx, y0])
            ax.set_xlim(0, 70); ax.set_ylim(124, 0); ax.set_aspect("equal"); ax.set_axis_off()
            if on:
                ax.set_title(f"screen on: above the picture {fl:.1f} mm, sides {sl:.1f} mm", fontsize=10.5)
            else:
                name = "now" if dr == 0 else f"screen {dr:g} mm lower"
                ax.set_title(f"{name}: 62 x {Lc:.1f} mm\nscreen off: above the glass {fg:.1f} mm, sides {sg:.2f} mm",
                             fontsize=11.5, fontweight="bold")
    fig.suptitle(f"v2 forehead vs sides ({R:g} mm front round, all at the same scale). "
                 "Lowering the screen adds the same amount of length", fontsize=13, y=0.993)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.945, bottom=0.01, wspace=0.04, hspace=0.1)
    fig.savefig(out, dpi=100, facecolor=P.BG)
    print(out)


def compare(radii, out):
    """Side-by-side front-round options at the length each one needs, with profile sections at x = 0."""
    PLA, GL, KC = (0.20, 0.205, 0.225), (0.05, 0.06, 0.08), (0.24, 0.245, 0.27)
    view = ((0.45, 0.35, -1.0), (0, 1, 0), (0.4, 0.6, -0.7))
    n = len(radii)
    fig = plt.figure(figsize=(5.6 * n, 11.6), facecolor=P.BG)
    gs = fig.add_gridspec(2, 2 * n, height_ratios=[2.6, 0.75], hspace=0.1, wspace=0.16)
    for j, R in enumerate(radii):
        b, glass, caps, side = build(blend=R)
        Lc, g = length(R), top_gap(R)
        top_in = Lc / 2 - g
        ax = fig.add_subplot(gs[0, 2 * j:2 * j + 2], facecolor=P.BG)
        ax.imshow(P.render_multi([(b, PLA, 0.15), (glass, GL, 1.0), (caps, KC, 0.2), (side, KC, 0.2)],
                                 *view[:2], px=900, light=view[2])); ax.set_axis_off()
        ax.set_title(f"{R:g} mm front round\n61.9 x {Lc:.1f} x 20 mm  (+{Lc - L:.1f} long)", fontsize=12.5,
                     fontweight="bold")
        org, nrm, YZ = (0, 0, 0), (1, 0, 0), (1, 2)
        sec_b, sec_g, sec_c = P.section(b, org, nrm, YZ), P.section(glass, org, nrm, YZ), P.section(caps, org, nrm, YZ)
        # top end: TFT board corner under the round; bottom end: Down key over the round
        drop = R - math.sqrt(R * R - (R - 2.0) ** 2) if R > 2.0 else 0.0
        panels = [(-Lc / 2 - 1.0, -Lc / 2 + 10.5, f"bottom: face drops {drop:.1f} mm\nunder the Down key's edge"),
                  (Lc / 2 - 10.5, Lc / 2 + 1.0, f"top: TFT board corner\nkeeps {MIN_WALL} mm of wall")]
        for r, (y0, y1, t) in enumerate(panels):
            a = fig.add_subplot(gs[1, 2 * j + r], facecolor=P.BG)
            P.fill(a, sec_b, "#33353b", z=1)
            P.fill(a, sec_c, "#7d8492", z=3)
            P.fill(a, sec_g, "#0d0f14", z=3)
            a.add_patch(plt.Rectangle((top_in - 61, GLASS_T), 61, 1.6, fc="#4f7fbf", ec="none", zorder=4))
            a.axhline(0, color="#b33", lw=0.5, ls=(0, (3, 3)), zorder=0)
            a.set_xlim(y0, y1); a.set_ylim(8.5, -2.0); a.set_aspect("equal")
            a.set_title(t, fontsize=9.5); a.tick_params(labelsize=6.5)
            a.set_yticks([0, 4, 8])
    fig.suptitle("v2 front-round options: 8 mm corners, 3 mm back round, glass flush (1.75 mm). "
                 "Sections at the centre line: blue = TFT board, red dashes = face", fontsize=12.5)
    fig.subplots_adjust(left=0.02, right=0.99, top=0.92, bottom=0.03)
    fig.savefig(out, dpi=110, facecolor=P.BG)
    print(out)


if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[1] == "forehead":
    compare_forehead(sys.argv[2], drops=[float(d) for d in sys.argv[3:]] or (0.0, 2.0, 3.75))

if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[1] == "compare":
    compare([float(r) for r in sys.argv[3:]] or [5, 6, 7], sys.argv[2])
