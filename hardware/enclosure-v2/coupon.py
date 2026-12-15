"""
v2 compact player: fit coupon. Prints the new fits before the full case.

Run:  python coupon.py      (writes STEP + STL into ./exports)

Parts (all print flat, no supports; orientation in PRINT_ROT):
  coupon_frame   face skin with a 3-key opening, side walls, cradle ledges + snaps,
                 and the dovetail pocket for the sliding back lid (prints face down)
  coupon_cradle  switch cradle: 3 bottom-housing pockets with centre-post and
                 pin holes, three clearances (1 tight, 2 middle, 3 loose)
  coupon_lid_A/B dovetail slide-on back lid with a click finger (A snug, B looser)
  coupon_cap1-3  pillow keycaps, stem sockets tight / middle / loose
  coupon_rocker  left-wall section with the volume-rocker slot, pivot rib and
                 rails for a 4 x 10 hole perfboard strip with 2 tactiles
  coupon_rocker_bar  the rocker itself
  coupon_sd      top-wall section with the microSD slot, finger dish, and a tray
                 with side rails and stop blocks that hold the HW-125 board

Depth convention in the key test (mm): z = 0 is the face's outer surface,
+z goes into the case toward the back lid.
All sizes come from stevie's caliper sheet (plan doc, v2 measurement sheet).
"""
import math
import os
import cadquery as cq

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "exports")

# ---------------- measured parts ----------------
MX_BOTTOM = 14.0        # bottom housing width (row 24)
MX_LEDGE = 15.5         # top housing width at the ledge (row 25)
MX_TO_LEDGE = 5.0       # body bottom -> clip ledge (row 26)
MX_TO_TOP = 11.5        # body bottom -> housing top (row 26)
MX_TO_STEM = 15.0       # body bottom -> stem top (row 26)
MX_PIN = 3.3            # pin length below the body (row 27)
MX_POST = 3.0           # centre post length (row 27)
STEM_ARM, STEM_W = 4.0, 1.3   # stem cross (row 28)

TACT, TACT_H, PLUNGER_H, PLUNGER_D = 6.0, 3.5, 1.5, 3.5   # rows 29-30
PB_T, PITCH = 1.6, 2.54                                  # row 31

SD_W, SD_L, SD_T = 23.5, 42.0, 1.0      # HW-125 board (row 16)
SD_TALL = 2.0                           # tallest part / slot height (rows 16-17)
CARD_PAST = 0.5                         # locked card sticks out past the board edge (row 17)

# ---------------- design values ----------------
WALL = 2.0              # coupon side walls (case: 1.5 face, 2.0 where the lid rails run)
FACE = 0.8              # face skin (stevie Dec 15: thinner front panel; was 1.2)
KEY, KEY_GAP = 15.5, 0.5
PITCH_K = KEY + KEY_GAP
CAP_T = 2.0             # pillow cap plate thickness
CAP_R = 4.5             # cap corner radius (plan view); was 3.0 (stevie: rounder, Dec 14)
CAP_EDGE = 1.6          # cap top-edge round, leaves a 0.4 mm straight side; was 1.0
CAP_DOME = 0.3          # top domes 0.3 mm: centre 0.8 proud, edges 0.5
PROUD = 0.8             # cap top above the face
TRAVEL = MX_TO_STEM - MX_TO_TOP   # cap plate stops on the housing top after 3.5 mm (actuation 1.9)
CAP_CLR = 0.4           # cap to face opening

Z_CAP_TOP = -PROUD
Z_CAP_UNDER = Z_CAP_TOP + CAP_T             # = stem top at rest
Z_HOUSING_TOP = Z_CAP_UNDER + TRAVEL
Z_BODY = Z_HOUSING_TOP + MX_TO_TOP           # switch body bottom = cradle front face
CRADLE_T = 1.2
POCKET_H = 3.0                               # pocket walls stay below the side clips
Z_CRADLE_BACK = Z_BODY + CRADLE_T
PIN_STUB = 1.0                               # trim pins to 1 mm past the cradle
WIRE = 1.6                                   # 22 AWG insulation (row 32)
# behind the cradle: the centre post sticks out MX_POST - CRADLE_T = 1.8, wires lie flat beside it
Z_LID_IN = Z_CRADLE_BACK + max(WIRE + 0.2, MX_POST - CRADLE_T + 0.3)
LID_T = 1.2
Z_BACK = Z_LID_IN + LID_T

CLEARS = (0.0, 0.1, 0.2)        # added to pocket / hole sizes for variants 1, 2, 3
STEM_SOCK = (1.35, 1.42, 1.50)  # cross slot width per cap
STEM_LEN = (4.10, 4.20, 4.30)

# MX footprint, top view of the switch, centre post at 0,0 (Cherry datasheet)
MX_PINS = ((-3.81, 2.54), (2.54, 5.08))
POST_D, PIN_D = 4.0, 1.5


def box(x0, x1, y0, y1, z0, z1):
    return (cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False)
            .translate((x0, y0, z0)))


def rbox(w, h, r, z0, z1, cx=0.0, cy=0.0):
    return (cq.Workplane("XY").workplane(offset=z0).center(cx, cy)
            .rect(w, h).extrude(z1 - z0).edges("|Z").fillet(r))


def label(part, text, x, y, z, size=3.0, depth=0.4, plane="XY"):
    """Engrave text `depth` deep into a face whose outward normal is the plane's normal.
    plane="-XY" is for faces that look down -Z (reads right when viewed from below)."""
    if plane == "-XY":
        wp = cq.Workplane(cq.Plane(origin=(x, y, z), xDir=(1, 0, 0), normal=(0, 0, -1)))
    else:
        wp = cq.Workplane(plane, origin=(x, y, z))
    t = wp.text(text, size, -depth, combine=False, halign="center", valign="center")
    return part.cut(t)


# ======================= key test =======================
N = 3
IN_W = N * PITCH_K - KEY_GAP + 2 * 1.2 + 0.4     # cradle pockets + their walls + clearance
IN_H = KEY + 2 * 1.2 + 2.0
OUT_W, OUT_H = IN_W + 2 * WALL, IN_H + 2 * WALL
KX = [(i - 1) * PITCH_K for i in range(N)]       # key centres


DT = 0.8                # dovetail undercut per side (lid edge hides under the wall)
DT_SHOULDER = 0.05      # lid floor clearance
LID_CLR = (0.10, 0.20)  # lid A (snug) / lid B (loose), per slanted side


def dovetail(c, cut):
    """Back-lid volume: dovetail on both long walls and the closed (-X) end, open at +X.
    c = clearance taken off every slanted side. cut=True gives the frame's pocket."""
    e = 0.01 if cut else 0.0
    z0 = Z_LID_IN - (DT_SHOULDER if cut else 0.0)
    x_end = OUT_W / 2 + (1.0 if cut else 0.0)
    hi, ho = IN_H / 2 + DT - c, IN_H / 2 - c
    def pts(seq):      # drop the shoulder step when it has no height (the lid)
        return [p for i, p in enumerate(seq) if i == 0 or p != seq[i - 1]][:len(seq) - (seq[-1] == seq[0])]
    side = (cq.Workplane("YZ", origin=(-OUT_W, 0, 0))
            .polyline(pts([(-hi, z0), (hi, z0), (hi, Z_LID_IN), (ho, Z_BACK + e), (-ho, Z_BACK + e), (-hi, Z_LID_IN)]))
            .close().extrude(OUT_W + x_end))
    xi, xo = -IN_W / 2 - DT + c, -IN_W / 2 + c
    end = (cq.Workplane("XZ", origin=(0, OUT_H, 0))
           .polyline(pts([(xi, z0), (x_end, z0), (x_end, Z_BACK + e), (xo, Z_BACK + e), (xi, Z_LID_IN)]))
           .close().extrude(2 * OUT_H))
    return side.intersect(end)


CLICK_X = OUT_W / 2 - 1.0   # click bump / notch centre, on the open end wall


def frame():
    """Face skin, walls, cradle ledges + snaps, dovetail lid pocket. Prints face down as modelled."""
    shell = box(-OUT_W / 2, OUT_W / 2, -OUT_H / 2, OUT_H / 2, 0, Z_BACK)
    shell = shell.cut(box(-IN_W / 2, IN_W / 2, -IN_H / 2, IN_H / 2, FACE, Z_BACK + 1))
    # one opening for all three caps, like the real cross opening (no webs between keys)
    ow, oh = N * PITCH_K - KEY_GAP + 2 * CAP_CLR, KEY + 2 * CAP_CLR
    shell = shell.cut(rbox(ow, oh, CAP_R + CAP_CLR, -1, FACE + 1))
    for s in (-1, 1):
        y_in = s * IN_H / 2
        # cradle front stop: ledges on the long walls
        shell = shell.union(box(-IN_W / 2, IN_W / 2, min(y_in, y_in - s * 1.0), max(y_in, y_in - s * 1.0),
                                Z_BODY - 2.0, Z_BODY))
        # snap bumps behind the cradle (0.35 mm, ramped on the insertion side)
        prof = [(y_in, Z_CRADLE_BACK), (y_in - s * 0.35, Z_CRADLE_BACK + 0.15),
                (y_in - s * 0.35, Z_CRADLE_BACK + 0.35), (y_in, Z_CRADLE_BACK + 1.2)]
        shell = shell.union(cq.Workplane("YZ", origin=(-8, 0, 0)).polyline(prof).close().extrude(16))
    shell = shell.cut(dovetail(0.0, True))
    # click: V notch across the open end wall top, under the lid's flex finger
    zs = Z_LID_IN - DT_SHOULDER
    notch = (cq.Workplane("XZ", origin=(0, 4.5, 0))
             .polyline([(CLICK_X - 0.6, zs + 0.01), (CLICK_X + 0.6, zs + 0.01), (CLICK_X, zs - 0.45)])
             .close().extrude(9.0))
    shell = shell.cut(notch)
    shell = label(shell, "v2 KEY", 0, -OUT_H / 2 + 0.01, Z_BACK / 2, size=3.5, depth=0.4, plane="XZ")
    return shell


def lid(c):
    p = dovetail(c, False)
    # flex finger at the open end: two slots, 11 mm long, 8 mm wide finger
    for y0 in (-4.6, 4.0):
        p = p.cut(box(OUT_W / 2 - 11, OUT_W / 2 + 1, y0, y0 + 0.6, Z_LID_IN - 1, Z_BACK + 1))
    bump = (cq.Workplane("XZ", origin=(0, 3.5, 0))
            .polyline([(CLICK_X - 0.45, Z_LID_IN + 0.01), (CLICK_X + 0.45, Z_LID_IN + 0.01), (CLICK_X, Z_LID_IN - 0.3)])
            .close().extrude(7.0))
    p = p.union(bump)
    # thumb grip ridges on the finger
    for i in range(3):
        x = OUT_W / 2 - 3.2 - i * 1.6
        p = p.cut(box(x, x + 0.7, -3.4, 3.4, Z_BACK - 0.3, Z_BACK + 1))
    p = label(p, "A" if c == LID_CLR[0] else "B", -IN_W / 2 + 6, 0, Z_LID_IN, size=4, depth=0.3, plane="-XY")
    return p


def cradle():
    w, h = IN_W - 0.3, IN_H - 0.3
    c = box(-w / 2, w / 2, -h / 2, h / 2, Z_BODY, Z_CRADLE_BACK)
    for i, x in enumerate(KX):
        k = CLEARS[i]
        pin = MX_BOTTOM + 0.15 + k            # pocket opening
        c = c.union(box(x - pin / 2 - 1.2, x + pin / 2 + 1.2, -pin / 2 - 1.2, pin / 2 + 1.2, Z_BODY - POCKET_H, Z_BODY))
        c = c.cut(box(x - pin / 2, x + pin / 2, -pin / 2, pin / 2, Z_BODY - POCKET_H - 1, Z_BODY))
        c = c.cut(cq.Workplane("XY").workplane(offset=Z_BODY - 1).center(x, 0)
                  .circle((POST_D + 0.1 + k) / 2).extrude(CRADLE_T + 2))
        for px, py in MX_PINS:
            c = c.cut(cq.Workplane("XY").workplane(offset=Z_BODY - 1).center(x + px, py)
                      .circle((PIN_D + 0.2 + k) / 2).extrude(CRADLE_T + 2))
        c = label(c, str(i + 1), x + 4.5, -4.5, Z_CRADLE_BACK, size=3.0, depth=0.4)
    return c


def _rr_wire(w, rr, z):
    h = w / 2
    wire = cq.Wire.makePolygon([cq.Vector(-h, -h, z), cq.Vector(h, -h, z), cq.Vector(h, h, z), cq.Vector(-h, h, z)],
                               close=True)
    f = cq.Face.makeFromWires(wire)
    return f.fillet2D(min(rr, h * 0.999), f.Vertices()).outerWire()


def pillow_plate(r, edge, dome):
    """Cap plate with a spherical dome blending into the edge round (lofted through
    rounded squares whose corner radius shrinks toward the top)."""
    h = KEY / 2
    R = (h ** 2 + dome ** 2) / (2 * dome)
    rho_t = h - edge
    for _ in range(5):                       # where the dome meets the edge round, tangent
        a0 = math.atan(rho_t / R)
        rho_t = h - edge * (1 - math.sin(a0))
    z_t = rho_t ** 2 / (2 * R)
    cz = z_t + edge * math.cos(a0)
    prof = [(0.8 + (rho_t - 0.8) * k / 14, 0.0) for k in range(15)]
    prof = [(p, p ** 2 / (2 * R)) for p, _ in prof]
    for k in range(1, 9):
        a = a0 + (math.pi / 2 - a0) * k / 8
        prof.append((h - edge + edge * math.sin(a), cz - edge * math.cos(a)))
    wires = [_rr_wire(2 * p, max(r * p / h, 0.25), Z_CAP_TOP + dz) for p, dz in prof]
    top = cq.Solid.makeLoft(wires, False)
    side = rbox(KEY, KEY, r, Z_CAP_TOP + prof[-1][1], Z_CAP_UNDER).val()
    return cq.Workplane("XY").add(top.fuse(side).clean())


def cap(i, r=None, edge=None, dome=None):
    r = CAP_R if r is None else r
    edge = CAP_EDGE if edge is None else edge
    dome = CAP_DOME if dome is None else dome
    w = STEM_SOCK[i]
    L = STEM_LEN[i]
    if dome > 0:
        body = pillow_plate(r, edge, dome)
    else:
        body = rbox(KEY, KEY, r, Z_CAP_TOP, Z_CAP_UNDER).faces("<Z").edges().fillet(edge)
    boss = (cq.Workplane("XY").workplane(offset=Z_CAP_UNDER).circle(5.5 / 2)
            .extrude(TRAVEL - 0.2))
    boss = boss.faces(">Z").edges().chamfer(0.3)
    sock = (cq.Workplane("XY").workplane(offset=Z_CAP_UNDER).rect(L, w).extrude(TRAVEL)
            .union(cq.Workplane("XY").workplane(offset=Z_CAP_UNDER).rect(w, L).extrude(TRAVEL)))
    c = body.union(boss).cut(sock)
    c = label(c, str(i + 1), 4.2, -4.2, Z_CAP_UNDER, size=2.5, depth=0.3)
    return c


# ======================= volume rocker =======================
# X = into the case from the outer wall face, Y = along the rocker, Z = across it (case thickness)
# Tactiles (6x6, 3.5 body + 1.5 plunger) sit on a 4 x 10 hole strip: legs 3 holes x 2 holes,
# centres 5 holes (12.7 mm) apart, both on the strip's centre line.
RW = 1.5                      # side wall thickness in the case
BAR_L, BAR_H, BAR_OUT = 24.0, 6.0, 0.8
LIP, LIP_L = 0.7, 8.0         # retaining lip, centre only so the ends can rock
SLOT_CLR = 0.2
TACT_Y = 5 * PITCH            # 12.7 mm between tactile centres
STRIP_L, STRIP_W = 10 * PITCH, 4 * PITCH
RZ = STRIP_W / 2              # rocker centre = strip centre line
X_LIP = RW + LIP              # lip back face (lip front rests on the wall's inner face)
X_PLUNGER = X_LIP + 0.8       # plunger tips; posts stop 0.05 short, pivot ridge 0.15 short
X_PB = X_PLUNGER + PLUNGER_H + TACT_H     # strip front face


def rocker_wall():
    yl = STRIP_L / 2 + 3.5
    w = box(0, RW, -yl, yl, -2.0, STRIP_W + 2.0)
    w = w.cut(box(-1, RW + 1, -BAR_L / 2 - SLOT_CLR, BAR_L / 2 + SLOT_CLR,
                  RZ - BAR_H / 2 - SLOT_CLR, RZ + BAR_H / 2 + SLOT_CLR))
    w = w.union(box(RW, X_PB + PB_T + 3.0, -yl, yl, -2.0, 0))              # floor
    w = w.union(box(X_PLUNGER, X_PB - 0.3, -1.0, 1.0, 0, STRIP_W))         # pivot rib
    # strip rails at both ends; the press pushes the strip back onto the slot's back face
    for s in (-1, 1):
        y0 = s * (STRIP_L / 2 + 0.15)
        rail = box(X_PB - 1.5, X_PB + PB_T + 1.5, min(y0, y0 + s * 3.0), max(y0, y0 + s * 3.0), 0, STRIP_W + 2.0)
        rail = rail.cut(box(X_PB - 0.2, X_PB + PB_T, min(y0 - s * 0.01, y0 + s * 1.2), max(y0 - s * 0.01, y0 + s * 1.2),
                            0, STRIP_W + 3.0))
        w = w.union(rail)
    w = label(w, "VOL", X_PB / 2 + 2, -yl + 0.01, -1.0, size=2.2, depth=0.4, plane="XZ")
    return w


def rocker_bar():
    z0, z1 = RZ - BAR_H / 2, RZ + BAR_H / 2
    b = box(-BAR_OUT, RW, -BAR_L / 2, BAR_L / 2, z0, z1)
    b = b.edges("|Z and <X").fillet(1.2)
    b = b.union(box(RW, X_LIP, -LIP_L / 2, LIP_L / 2, z0 - LIP, z1 + LIP))
    ridge = (cq.Workplane("XY", origin=(0, 0, z0))
             .polyline([(X_LIP - 0.01, -1.2), (X_PLUNGER - 0.15, -0.3), (X_PLUNGER - 0.15, 0.3), (X_LIP - 0.01, 1.2)])
             .close().extrude(BAR_H))
    b = b.union(ridge)
    for s in (-1, 1):
        b = b.union(box(X_LIP - 0.01, X_PLUNGER - 0.05, s * TACT_Y / 2 - 1.5, s * TACT_Y / 2 + 1.5, RZ - 1.5, RZ + 1.5))
    # post arms: posts sit past the lip's ends, so carry them on a rib behind the bar
    b = b.union(box(RW - 0.01, X_LIP, -TACT_Y / 2 - 1.5, TACT_Y / 2 + 1.5, RZ - 1.5, RZ + 1.5))
    # centre notch so the pivot can be felt
    b = b.cut(box(-BAR_OUT - 1, -BAR_OUT + 0.4, -0.6, 0.6, z0 - 1, z1 + 1))
    return b


# ======================= microSD slot =======================
# X = into the case from the top wall's outer face, Y = across, Z = up from the tray floor
TW = 1.5
CARD_W, CARD_T = 11.0, 1.0
SLOT_W, SLOT_T = CARD_W + 0.6, CARD_T + 0.5
SD_SOCK_Y = 0.0                  # card centre offset from the board centre line (TO MEASURE)
Z_BOARD = 1.0                    # board bottom above the tray floor (standoff ribs)
Z_CARD = Z_BOARD + SD_T + SD_TALL / 2
# locked card end = board edge + 0.5 = 1.0 mm under the outer surface; the dish is 0.8 deep,
# so a fingernail meets the card 0.2 mm below the dish and can push it to release
DISH_D, DISH_W = 0.8, 10.0


def sd_coupon():
    yw = SD_W / 2 + 3.0
    c = box(0, TW, -yw, yw, -1.5, Z_CARD + 5.0).union(box(TW, TW + SD_L + 3.0, -yw, yw, -1.5, 0))
    for s in (-1, 1):
        # standoff ribs under the board, side rails beside it
        c = c.union(box(TW + 3, TW + SD_L - 3, s * (SD_W / 2 - 2) - 0.6, s * (SD_W / 2 - 2) + 0.6, 0, Z_BOARD))
        lip_y = s * (SD_W / 2 + 0.2)
        c = c.union(box(TW, TW + SD_L + 0.4, min(lip_y, lip_y + s * 1.5), max(lip_y, lip_y + s * 1.5),
                        0, Z_BOARD + SD_T + 0.8))
        # stop blocks at the far corners take the push (the middle stays free for the 6 wires)
        c = c.union(box(TW + SD_L + 0.2, TW + SD_L + 2.2, min(s * 5.5, s * yw), max(s * 5.5, s * yw),
                        0, Z_BOARD + SD_T + 1.5))
    c = c.cut(box(-1, TW + 1, SD_SOCK_Y - SLOT_W / 2, SD_SOCK_Y + SLOT_W / 2,
                  Z_CARD - SLOT_T / 2, Z_CARD + SLOT_T / 2))
    r = (DISH_W ** 2 / 4 + DISH_D ** 2) / (2 * DISH_D)
    c = c.cut(cq.Workplane("XY").sphere(r).translate((DISH_D - r, SD_SOCK_Y, Z_CARD)))
    c = label(c, "SD", TW + SD_L / 2, 0, 0, size=4, depth=0.4)
    return c


# ======================= export =======================
def export(name, shape, rot=None):
    os.makedirs(OUT, exist_ok=True)
    if rot:
        shape = shape.rotate((0, 0, 0), rot[0], rot[1])
    cq.exporters.export(shape, os.path.join(OUT, name + ".step"))
    cq.exporters.export(shape, os.path.join(OUT, name + ".stl"), tolerance=0.02, angularTolerance=0.1)
    return shape


def build():
    parts = {}
    parts["coupon_frame"] = frame()
    parts["coupon_cradle"] = cradle()
    parts["coupon_lid_A"] = lid(LID_CLR[0])
    parts["coupon_lid_B"] = lid(LID_CLR[1])
    for i in range(3):
        parts[f"coupon_cap{i + 1}"] = cap(i)
    parts["coupon_rocker"] = rocker_wall()
    parts["coupon_rocker_bar"] = rocker_bar()
    parts["coupon_sd"] = sd_coupon()
    return parts


# print orientation (axis, degrees); parts not listed already print as modelled
PRINT_ROT = {"coupon_cradle": ((1, 0, 0), 180),      # plate on the bed, pockets up
             "coupon_lid_A": ((1, 0, 0), 180),       # outer face on the bed
             "coupon_lid_B": ((1, 0, 0), 180),
             "coupon_rocker_bar": ((0, 1, 0), -90)}  # outer face on the bed


if __name__ == "__main__":
    ps = build()
    for n, s in ps.items():
        rot = PRINT_ROT.get(n)
        s = export(n, s, rot)
        bb = s.val().BoundingBox()
        print(f"{n:20s} {bb.xlen:6.1f} x {bb.ylen:6.1f} x {bb.zlen:6.1f}")
    print(f"key stack: cap top {Z_CAP_TOP}, housing top {Z_HOUSING_TOP}, body {Z_BODY}, "
          f"cradle back {Z_CRADLE_BACK:.1f}, lid in {Z_LID_IN:.1f}, back {Z_BACK:.1f}")
