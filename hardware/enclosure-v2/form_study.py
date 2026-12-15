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

def body(T, Rc, bevel, blend, Rb):
    b = (cq.Workplane("XY").rect(W, L).extrude(T).edges("|Z").fillet(Rc))
    if bevel > 0:
        b = b.faces("<Z").edges().chamfer(bevel)            # front face is z=0
        if blend > 0:
            b = b.faces("<Z").edges().fillet(blend)          # soften face/bevel line
    else:
        b = b.faces("<Z").edges().fillet(blend)
    b = b.faces(">Z").edges().fillet(Rb)                    # back edge
    return b

FRONT_ROUND = 4.0   # stevie Dec 15: softer front edge (was a 1.8 mm 45 deg bevel + 0.8 blends)


def build(T=20.0, Rc=8.0, bevel=0.0, blend=FRONT_ROUND, Rb=3.0, flush=True):
    b = body(T, Rc, bevel, blend, Rb)
    # screen: TFT pressed to the top wall; glass 34.5 x 48, 7 mm from the board's top edge
    top_in = L / 2 - 1.5 + 1.0          # TFT tucked 1 mm into the top wall
    gy1 = top_in - 7.0; gy0 = gy1 - 48.0
    glass = C.box(-34.5 / 2, 34.5 / 2, gy0, gy1, 0, 2.0)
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
    for x, w, h in ((-14.5, 9.0, 3.4), (20.5, 6.6, 6.6), (18.2 - 30, 12.0, 1.6)):
        pass
    z_mid = T * 0.5
    b = b.cut(cq.Workplane("XZ", origin=(-15.5, L / 2 + 1, 7.5)).rect(9.0, 3.4).extrude(4).edges("|Y").fillet(1.2))  # USB-C
    b = b.cut(cq.Workplane("XZ", origin=(20.5, L / 2 + 1, 9.0)).circle(3.3).extrude(4))                             # jack
    b = b.cut(cq.Workplane("XZ", origin=(18.2, L / 2 + 1, 15.8)).rect(11.6, 1.5).extrude(4))                        # SD
    # built in "seen from the front" x; the face looks down -z, so mirror to put +x on the viewer's right
    m = lambda s: s.mirror("YZ")
    return m(b), m(glass), m(caps), m(rocker.union(sw))

if __name__ == "__main__":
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
    fig.suptitle("v2 rounder form study: about 61 x 113 x 20 mm, 8 mm corners, 4 mm front round, 3 mm back round, "
                 "glass flush with the face", fontsize=12, fontweight="bold")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.02, wspace=0.03)
    fig.savefig(out, dpi=120, facecolor=P.BG)
    print(out)
