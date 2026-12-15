"""
v2 full case (layout rev 3): every printed part, built around the measured boards.

Run:  python chassis.py          writes exports/case/*.step + *.stl (print orientation) and prints a fit check

Parts
  front_shell   face, walls, screen lip + glass and TFT pockets, key opening, switch-plate clips, board fins and
                rails, top-edge ports (headphones, USB-C, microSD), volume-rocker and slide-switch mounts, lid rails
  back_lid      slides in from the bottom on dovetail rails and clicks shut
  switch_plate  holds the five MX switches (snaps into the four clips), stops the tactile strip backing out
  keycap        print five
  rocker        volume rocker bar
  switch_cover  slider cap over the power switch knob
  sd_support    block under the microSD board's free end, with the end wall that takes the card push
  sd_strut      spacer from that end wall down to the switch plate

Coordinates are the front view used by layout_rev3 (x right, y up, origin at the case centre; z = depth from
the face, +z toward the back). Shapes are mirrored to real handedness on export.
"""
import math
import os
import sys
import cadquery as cq
import coupon as C
import form_study as F
import layout_rev3 as L

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "exports", "case")
WC, LC, T, WALL, RC = L.WC, L.LC, L.T, L.WALL, L.RC
XO, YO = WC / 2, LC / 2                 # outer faces
XI, YI = XO - WALL, YO - WALL           # inner wall faces
SKIN = 0.8                              # face skin, and wall thickness along the front round
box = C.box


def rrect(w, h, r, z0, z1, cx=0.0, cy=0.0):
    return C.rbox(w, h, max(r, 0.2), z0, z1, cx, cy)


def plan(d, z0, z1):
    """Case outline inset d from the outside, extruded z0..z1."""
    return rrect(WC - 2 * d, LC - 2 * d, RC - d, z0, z1)


def plan_sketch(d, z):
    w, h = WC - 2 * d, LC - 2 * d
    return cq.Sketch().rect(w, h).vertices().fillet(max(RC - d, 0.2)).moved(cq.Location(cq.Vector(0, 0, z)))


def inner_body(d):
    """The exterior shrunk by d all round (every round shrinks by d); its back is far behind the case."""
    return (F.body(T + 20, RC - d, 0.0, L.R_FRONT - d, L.R_BACK - d, LC - 2 * d, WC - 2 * d)
            .translate((0, 0, d)))


BODY = F.body(T, RC, 0.0, L.R_FRONT, L.R_BACK, LC, WC)

# ------------------------------------------------------------------ back lid geometry
LID_Z = C.Z_LID_IN                      # 19.5: lid inner face (set by the key stack)
SHOULDER = 0.05
DT = 0.8                                # dovetail undercut
LID_IN = 2.8                            # lid edge at its inner face, from the outside (sides and top)
LID_OUT = LID_IN + DT                   # 3.6: lid edge at the back surface; just inside the 3 mm back round
RIM_Z = 17.25                           # walls start leaning in here to carry the lid rails (45-ish deg)
LID_CLR = 0.15                          # per slanted side (coupon lids A / B test 0.10 / 0.20)


def lid_volume(c, cut):
    """Lid volume: dovetail along both sides and the top end, open at the bottom. cut=True = shell pocket."""
    e = 0.5 if cut else 0.0
    z0 = LID_Z - (SHOULDER if cut else 0.0)
    hi, ho = XO - LID_IN - c, XO - LID_OUT - c
    yti, yto = YO - LID_IN - c, YO - LID_OUT - c
    yb, zt = -YO - 3.0, T + e
    sec = [(-hi, z0), (hi, z0), (hi, LID_Z), (ho, zt), (-ho, zt), (-hi, LID_Z)]
    if not cut:
        sec = [sec[0], sec[1], sec[3], sec[4]]
    sides = (cq.Workplane("XZ", origin=(0, YO + 2, 0)).polyline(sec).close().extrude(YO + 2 - yb))
    end = [(yb, z0), (yti, z0), (yti, LID_Z), (yto, zt), (yb, zt)]
    if not cut:
        end = [end[0], end[1], end[3], end[4]]
    endp = cq.Workplane("YZ", origin=(-XO - 2, 0, 0)).polyline(end).close().extrude(WC + 4)
    return sides.intersect(endp)


def cavity():
    lower = inner_body(SKIN).intersect(plan(WALL, SKIN, RIM_Z + 0.001))
    lean = (cq.Workplane("XY").placeSketch(plan_sketch(WALL, RIM_Z), plan_sketch(LID_OUT, LID_Z - SHOULDER)).loft())
    top = plan(LID_OUT, LID_Z - SHOULDER - 0.001, T + 1)
    # no lean on the bottom wall: the lid slides in over it
    bot = box(-(XO - LID_OUT), XO - LID_OUT, -YI, -YO + LID_OUT + 1.0, RIM_Z, T + 1).intersect(
        plan(WALL, RIM_Z, T + 1))
    return lower.union(lean).union(top).union(bot)


# ------------------------------------------------------------------ screen
GLASS_CLR = 0.15
BOARD_CLR = 0.15
Z_GLASS = L.LIP
Z_BOARD = L.LIP + F.GLASS_T             # board front face (2.05)
Z_BOARD_B = Z_BOARD + 1.6               # board back face (3.65)
BX0, BX1, BY_T, BY_B = L.BOARD
GX0, GX1, GY_B, GY_T = L.GLASS


def screen_keep():
    """Material behind the face around the screen: a frame the TFT board rests on, and a ring around the board
    with crush ribs."""
    fr = box(BX0 - 1.0, BX1 + 1.0, BY_B - 0.8, BY_T + 1.0, SKIN - 0.2, Z_BOARD)
    ring = box(BX0 - 1.2, BX1 + 1.2, BY_B - 0.75, BY_T + 1.15, Z_BOARD - 0.01, Z_BOARD_B)
    ring = ring.cut(box(BX0 - BOARD_CLR, BX1 + BOARD_CLR, BY_B - BOARD_CLR, BY_T + BOARD_CLR, 0, 10))
    for x in (-18.0, 0.0, 18.0):        # crush ribs on the long sides
        for y, s in ((BY_T + BOARD_CLR, -1), (BY_B - BOARD_CLR, 1)):
            ring = ring.union(box(x - 0.6, x + 0.6, min(y, y + s * 0.25), max(y, y + s * 0.25), Z_BOARD, Z_BOARD_B))
    return fr.union(ring)


def screen_cut():
    g = box(GX0 - GLASS_CLR, GX1 + GLASS_CLR, GY_B - GLASS_CLR, GY_T + GLASS_CLR, Z_GLASS, Z_BOARD + 0.01)
    return g.union(L.window_cutter())


# ------------------------------------------------------------------ keys and switch plate
KEY_C = L.KEY_C
PW = 28.8                                # plate half width
PY_T = KEY_C[0][1] + (C.MX_BOTTOM + 0.15 + 0.1) / 2 + 1.2 + 0.05   # top edge, just over the Up pocket wall
PY_B = KEY_C[4][1] - (C.MX_BOTTOM + 0.15 + 0.1) / 2 - 1.0          # bottom edge (thinner pocket wall there)
Z_P0, Z_P1 = C.Z_BODY, C.Z_CRADLE_BACK   # 16.2 .. 17.4
CLIP_Y = (-6.0, -45.5)
CLIP_T, CLIP_W = 1.2, 4.0


def key_cut():
    c = None
    for (x, y) in KEY_C:
        k = rrect(C.KEY + 2 * C.CAP_CLR, C.KEY + 2 * C.CAP_CLR, C.CAP_R + C.CAP_CLR, -1, 3.0, x, y)
        c = k if c is None else c.union(k)
    return c


def plate_clips():
    """Four C-clips standing up from the face: a ledge the plate sits on and a ramped hook behind it."""
    out = None
    for s in (-1, 1):
        for yc in CLIP_Y:
            x0 = PW + 0.15
            arm = box(x0, x0 + CLIP_T, yc - CLIP_W / 2, yc + CLIP_W / 2, 0.5, Z_P1 + 0.9)
            ledge = box(PW - 0.6, x0 + 0.01, yc - CLIP_W / 2, yc + CLIP_W / 2, Z_P0 - 1.0, Z_P0)
            hook = (cq.Workplane("XZ", origin=(0, yc + CLIP_W / 2, 0))
                    .polyline([(x0 + 0.01, Z_P1 + 0.05), (PW - 0.35, Z_P1 + 0.05), (PW - 0.35, Z_P1 + 0.35),
                               (x0 + 0.01, Z_P1 + 0.9)]).close().extrude(CLIP_W))
            c = arm.union(ledge).union(hook)
            if s < 0:
                c = c.mirror("YZ")
            out = c if out is None else out.union(c)
    return out


def switch_plate():
    k = 0.1                                       # middle pocket clearance (coupon pocket 2)
    pin = C.MX_BOTTOM + 0.15 + k
    p = box(-PW, PW, PY_B, PY_T, Z_P0, Z_P1)
    for (x, y) in KEY_C:
        wb = 1.0 if y < -40 else 1.2              # thinner wall under the Down switch (bottom wall is close)
        p = p.union(box(x - pin / 2 - 1.2, x + pin / 2 + 1.2, y - pin / 2 - wb, y + pin / 2 + 1.2,
                        Z_P0 - C.POCKET_H, Z_P0))
    for (x, y) in KEY_C:
        p = p.cut(box(x - pin / 2, x + pin / 2, y - pin / 2, y + pin / 2, Z_P0 - C.POCKET_H - 1, Z_P0))
        p = p.cut(cq.Workplane("XY").workplane(offset=Z_P0 - 1).center(x, y)
                  .circle((C.POST_D + 0.1 + k) / 2).extrude(C.CRADLE_T + 2))
        for px, py in C.MX_PINS:
            p = p.cut(cq.Workplane("XY").workplane(offset=Z_P0 - 1).center(x + px, y + py)
                      .circle((C.PIN_D + 0.2 + k) / 2).extrude(C.CRADLE_T + 2))
    # tabs that stop the volume tactile strip sliding back out of its rails
    for yt in (L.ROCKER_Y + 11.0, L.ROCKER_Y - 11.0):
        p = p.union(box(-XO + R_PB + 0.1, -XO + R_PB + 1.5, yt - 0.75, yt + 0.75, R_STRIP_Z1 + 0.15, Z_P0 + 0.01))
    # wire slots beside the Sel switch
    for x in (-8.6, 8.6):
        p = p.cut(rrect(2.4, 9.0, 1.1, Z_P0 - 1, Z_P1 + 1, x, KEY_C[2][1] + 9.0))
    return p


# ------------------------------------------------------------------ volume rocker (left wall)
# local frame of coupon.py: X into the case from the outer wall face, Y along the rocker, strip across 0..STRIP_W
R_LIP_T, R_LIP_Z, R_GAP = 0.5, 0.6, 0.6
R_XLIP = WALL + R_LIP_T                   # 1.7
R_XPL = R_XLIP + R_GAP                    # plunger tips 2.3
R_PB = R_XPL + C.PLUNGER_H + C.TACT_H     # strip front face 7.3
R_ZC = 8.0                                # rocker centre depth
R_Z0 = R_ZC - C.STRIP_W / 2               # strip spans R_Z0 .. R_Z0 + STRIP_W
R_STRIP_Z1 = R_Z0 + C.STRIP_W
RY = L.ROCKER_Y


def rx(X):
    return -XO + X


def rocker_keep():
    fin = box(rx(R_XPL), rx(R_PB - 0.3), RY - 1.0, RY + 1.0, 0.5, R_STRIP_Z1)
    out = fin
    for s in (-1, 1):
        y0 = RY + s * (C.STRIP_L / 2 + 0.15)
        rail = box(rx(R_PB - 1.5), rx(R_PB + C.PB_T + 1.5), min(y0, y0 + s * 3.0), max(y0, y0 + s * 3.0),
                   0.5, R_STRIP_Z1 + 2.0)
        rail = rail.cut(box(rx(R_PB - 0.2), rx(R_PB + C.PB_T), min(y0 - s * 0.01, y0 + s * 1.2),
                            max(y0 - s * 0.01, y0 + s * 1.2), R_Z0 - 0.5, R_STRIP_Z1 + 3.0))
        out = out.union(rail)
    return out


def rocker_cut():
    return box(-XO - 1, -XI + 0.01, RY - C.BAR_L / 2 - C.SLOT_CLR, RY + C.BAR_L / 2 + C.SLOT_CLR,
               R_ZC - C.BAR_H / 2 - C.SLOT_CLR, R_ZC + C.BAR_H / 2 + C.SLOT_CLR)


def rocker_bar():
    z0, z1 = R_ZC - C.BAR_H / 2, R_ZC + C.BAR_H / 2
    b = box(rx(-C.BAR_OUT), rx(WALL), RY - C.BAR_L / 2, RY + C.BAR_L / 2, z0, z1)
    b = b.edges("|Z and <X").fillet(1.2)
    b = b.union(box(rx(WALL), rx(R_XLIP), RY - C.LIP_L / 2, RY + C.LIP_L / 2, z0 - R_LIP_Z, z1 + R_LIP_Z))
    ridge = (cq.Workplane("XY", origin=(0, 0, z0))
             .polyline([(rx(R_XLIP - 0.01), RY - 1.2), (rx(R_XPL - 0.15), RY - 0.3), (rx(R_XPL - 0.15), RY + 0.3),
                        (rx(R_XLIP - 0.01), RY + 1.2)]).close().extrude(C.BAR_H))
    b = b.union(ridge)
    ty = C.TACT_Y / 2
    for s in (-1, 1):
        b = b.union(box(rx(R_XLIP - 0.01), rx(R_XPL - 0.05), RY + s * ty - 1.5, RY + s * ty + 1.5,
                        R_ZC - 1.5, R_ZC + 1.5))
    b = b.union(box(rx(WALL - 0.01), rx(R_XLIP), RY - ty - 1.5, RY + ty + 1.5, R_ZC - 1.5, R_ZC + 1.5))
    b = b.cut(box(rx(-C.BAR_OUT - 1), rx(-C.BAR_OUT + 0.4), RY - 0.6, RY + 0.6, z0 - 1, z1 + 1))
    return b


# ------------------------------------------------------------------ slide switch (right wall), SS12D00
SW_L, SW_W, SW_H = 8.5, 3.5, 3.5          # body length (along y), across (z), depth (x)
SW_KNOB, SW_KNOB_OUT, SW_TRAVEL = 1.5, 2.0, 1.5
SY, SZ = L.SWITCH_Y, 9.0
COVER_T, COVER_L, COVER_H = 0.8, 7.0, 4.0
REC_L, REC_H = COVER_L + SW_TRAVEL + 0.4, COVER_H + 0.4
SOCK_D = 0.5
X_REC = XO - COVER_T                      # recess floor
X_SWF = X_REC + SOCK_D - 0.1 - SW_KNOB_OUT    # switch body face (knob side): knob tip 0.4 into the cover
X_SWB = X_SWF - SW_H                      # body back (pin side)


def switch_keep():
    out = None
    for s in (-1, 1):
        yi = SY + s * (SW_L / 2 + 0.1)
        fin = box(X_SWB - 1.1, XI - 0.3, min(yi, yi + s * 1.0), max(yi, yi + s * 1.0), 0.5, SZ + SW_W / 2 + 1.5)
        ledge = box(X_SWF, XI - 0.3, min(yi, yi - s * 1.2), max(yi, yi - s * 1.2), SZ - SW_W / 2, SZ + SW_W / 2)
        bump = (cq.Workplane("XY", origin=(0, 0, SZ - SW_W / 2))
                .polyline([(X_SWB - 0.05, yi), (X_SWB - 0.05, yi - s * 0.3), (X_SWB - 0.4, yi - s * 0.3),
                           (X_SWB - 1.1, yi)]).close().extrude(SW_W))
        p = fin.union(ledge).union(bump)
        out = p if out is None else out.union(p)
    return out


def switch_cut():
    rec = (cq.Workplane("YZ", origin=(X_REC, 0, 0)).center(SY, SZ).rect(REC_L, REC_H).extrude(2)
           .edges("|X").fillet(1.0))
    slot = (cq.Workplane("YZ", origin=(XI - 0.5, 0, 0)).center(SY, SZ)
            .rect(SW_KNOB + SW_TRAVEL + 0.4, SW_KNOB + 0.3).extrude(2))
    return rec.union(slot)


def switch_cover():
    c = (cq.Workplane("YZ", origin=(X_REC + 0.05, 0, 0)).center(SY, SZ).rect(COVER_L, COVER_H)
         .extrude(XO - X_REC - 0.05).edges("|X").fillet(0.9))
    c = c.faces(">X").edges().fillet(0.3)
    sock = (cq.Workplane("YZ", origin=(X_REC - 0.5, 0, 0)).center(SY, SZ)
            .rect(SW_KNOB + 0.1, SW_KNOB + 0.1).extrude(0.55 + SOCK_D))
    return c.cut(sock)


# ------------------------------------------------------------------ boards: fins, rails, ports
P = L.PARTS
FIN_X = (2.7, 3.3)                         # between the left and right columns


def board_keep():
    fin = box(FIN_X[0], FIN_X[1], BY_T + BOARD_CLR + 0.01, YI + 0.01, 0.5, 17.2)
    sx0, sx1, sd0 = P["sd"][0], P["sd"][1], P["sd"][2]
    sz0 = P["sd"][4]
    tx0, tx1 = P["tp"][0], P["tp"][1]
    ry0 = YI - 10.0
    out = fin
    # HW-125 rails hanging from the top wall: lips over the board's side edges
    out = out.union(box(FIN_X[1] - 0.01, sx0 + 0.5, ry0, YI + 0.01, sz0 + 1.05, sz0 + 1.6))
    right = box(sx1 + 0.05, sx1 + 0.85, ry0, YI + 0.01, P["tp"][4], sz0 + 1.6)
    right = right.union(box(sx1 - 0.5, sx1 + 0.06, ry0, YI + 0.01, sz0 + 1.05, sz0 + 1.6))
    out = out.union(right)
    # HW-125 stops at its socket end (board edge 0.3 under the top wall)
    for xa, xb in ((sx0, sx0 + 1.6), (sx1 - 1.6, sx1)):
        out = out.union(box(xa, xb, L.yd(sd0), YI + 0.01, sz0, sz0 + 1.0))
    # TP4056: left rail (its right edge shares the HW-125 rail)
    out = out.union(box(tx0 - 0.6, tx0 - 0.05, YI - 14.0, YI + 0.01, P["tp"][4], P["tp"][4] + 3.0))
    # DAC slot: the column fin guides its right edge; a left rail hangs from the top wall, and two stop tabs
    # behind its inner edge (in the gap before the MT3608) take the headphone-plug push.
    dx0, dx1 = P["dac"][0], P["dac"][1]
    dz0 = P["dac"][4]
    d_in = L.yd(P["dac"][3])                    # DAC inner edge
    m_top = L.yd(P["mt"][2])                    # MT3608 top edge
    ys0, ys1 = m_top + 0.1, d_in - 0.05
    out = out.union(box(dx0 - 1.2, dx0 - 0.08, ys0, YI + 0.01, Z_BOARD_B + 0.1, dz0 + 3.0))
    out = out.union(box(dx0 - 1.2, dx0 + 2.5, ys0, ys1, Z_BOARD_B + 0.1, dz0 + 2.0))
    out = out.union(box(dx1 - 2.2, FIN_X[0] + 0.01, ys0, ys1, Z_BOARD_B + 0.1, dz0 + 2.0))
    return out


def port_cut():
    jx, jz = L.JACK
    jack = (cq.Workplane("XZ", origin=(0, YO + 1, 0)).center(jx, jz).circle(3.0).extrude(3))
    jack = jack.union(box(jx - 3.15, jx + 3.15, YI - 0.5, L.yd(P["dac"][2]) + 2.0 + 0.05, jz - 2.65, jz + 2.65))
    ux, uz = L.USBC
    usb = (cq.Workplane("XZ", origin=(0, YO + 1, 0)).center(ux, uz).rect(8.6, 3.5).extrude(3)
           .edges("|Y").fillet(1.0))
    sx, sz = L.SDSL
    sx += C.SD_SOCK_Y
    sd = box(sx - C.SLOT_W / 2, sx + C.SLOT_W / 2, YI - 0.5, YO + 1, sz - C.SLOT_T / 2, sz + C.SLOT_T / 2)
    # dish kept above the USB-C opening (TP4056 sits right in front of the HW-125, so the two openings stack)
    return jack.union(usb).union(sd).union(sd_dish(sx, sz + 0.4, wz=3.0))


def sd_dish(x, z, wx=12.0, wz=5.0, d=0.8, n=7):
    """Ellipsoidal finger dish in the top face over the card slot (lofted ellipses, depth d)."""
    secs = []
    for k in range(n + 1):
        t = 0.15 + 0.85 * k / n                       # fraction of the depth, from the bottom of the dish up
        f = math.sqrt(1 - (1 - t) ** 2)
        secs.append((YO - d + t * d, wx / 2 * f, wz / 2 * f))
    secs.append((YO + 0.6, wx / 2 * 1.08, wz / 2 * 1.08))
    wp = None
    sk = [cq.Sketch().ellipse(a, b).moved(cq.Location(cq.Vector(x, y, z), cq.Vector(1, 0, 0), -90))
          for y, a, b in secs]
    return cq.Workplane("XY").placeSketch(*sk).loft()


SD_END = L.yd(P["sd"][3])                       # HW-125 free end (pad end)
SD_E0 = SD_END - 1.3


def sd_support():
    """Block that slides in under the microSD board's free end (after the board is in its rails): it rests on the
    ESP32, and its end wall stops the board when a card is pushed. The ESP32's left pad row stays clear below."""
    sx0, sx1 = P["sd"][0], P["sd"][1]
    z_e = P["esp"][5] + 0.05                     # ESP32 back
    z_s = P["sd"][4] - 0.05                      # HW-125 front
    top = L.yd(P["tp"][3]) - 0.1                 # just under the TP4056's end
    base = box(9.0, sx1, SD_E0, top, z_e, z_s)
    wall = box(sx0, sx1, SD_E0, SD_END - 0.05, z_s - 0.01, P["sd"][5] - 0.2)
    return base.union(wall)


def sd_strut():
    """Drops in behind the support's end wall and carries the card push to the switch plate's top edge."""
    return box(12.0, 20.0, PY_T + 0.1, SD_E0 - 0.05, P["sd"][4], LID_Z - 0.3)


# ------------------------------------------------------------------ shell and lid
def front_shell():
    keep = (screen_keep().union(plate_clips()).union(rocker_keep()).union(switch_keep()).union(board_keep()))
    cav = cavity().cut(keep)
    s = BODY.cut(cav)
    s = s.cut(lid_volume(0.0, True))
    s = s.cut(screen_cut())
    s = s.cut(key_cut())
    s = s.cut(rocker_cut())
    s = s.cut(switch_cut())
    s = s.cut(port_cut())
    return s


CATCH_Y = -YI + 0.05                          # catch face on the lid's finger, just inside the bottom wall


def back_lid():
    lid = lid_volume(LID_CLR, False).intersect(BODY)
    yb = -YO
    for x0 in (-4.6, 4.0):                    # flex finger
        lid = lid.cut(box(x0, x0 + 0.6, yb - 1, yb + 12.0, LID_Z - 1, T + 1))
    bump = (cq.Workplane("YZ", origin=(-3.5, 0, 0))
            .polyline([(CATCH_Y, LID_Z + 0.01), (CATCH_Y, LID_Z - 0.4), (CATCH_Y + 0.35, LID_Z - 0.4),
                       (CATCH_Y + 0.85, LID_Z + 0.01)]).close().extrude(7.0))
    lid = lid.union(bump)
    for i in range(3):                        # thumb grip
        y = yb + 2.2 + i * 1.6
        lid = lid.cut(box(-3.2, 3.2, y, y + 0.7, T - 0.3, T + 1))
    return lid


# ------------------------------------------------------------------ fit check
def occupants():
    """Boards, screen, switches and the parts the case must clear, as simple solids."""
    o = {}
    for k, (x0, x1, d0, d1, z0, z1, *_r) in P.items():
        o[k] = box(x0, x1, L.yd(d1), L.yd(d0), z0, z1)
    jx, jz = L.JACK
    o["jack"] = box(jx - 3.0, jx + 3.0, L.yd(P["dac"][2]), L.yd(P["dac"][2]) + 2.0, jz - 2.5, jz + 2.5)
    o["usb_c"] = box(L.USBC[0] - 4.0, L.USBC[0] + 4.0, YI - 0.01, YI + 1.0, L.USBC[1] - 1.5, L.USBC[1] + 1.5)
    o["esp_usb"] = box(17.42 - 4.0, 17.42 + 4.0, L.yd(P["esp"][3]) - 2.0, L.yd(P["esp"][3]), 3.9, 7.1)
    o["sd_card"] = box(L.SDSL[0] - 5.5, L.SDSL[0] + 5.5, L.yd(P["sd"][2]) - 10, L.yd(P["sd"][2]) + 0.5,
                       L.SDSL[1] - 0.5, L.SDSL[1] + 0.5)
    o["tft_board"] = box(BX0, BX1, BY_B, BY_T, Z_BOARD, Z_BOARD_B)
    o["tft_glass"] = box(GX0, GX1, GY_B, GY_T, Z_GLASS, Z_BOARD)
    for i, (x, y) in enumerate(KEY_C):
        sw = box(x - 7.0, x + 7.0, y - 7.0, y + 7.0, C.Z_BODY - 5.0, C.Z_BODY)
        sw = sw.union(box(x - 7.75, x + 7.75, y - 7.75, y + 7.75, C.Z_HOUSING_TOP, C.Z_BODY - 5.0))
        sw = sw.union(cq.Workplane("XY").workplane(offset=C.Z_BODY).center(x, y).circle(2.0).extrude(C.MX_POST))
        o[f"mx{i}"] = sw
        o[f"cap{i}"] = (cq.Workplane("XY").add(C.cap(1).val()).translate((x, y, 0)))
        o[f"cap{i}_pressed"] = o[f"cap{i}"].translate((0, 0, C.TRAVEL))
    o["tact_strip"] = box(rx(R_PB), rx(R_PB + C.PB_T), RY - C.STRIP_L / 2, RY + C.STRIP_L / 2, R_Z0, R_STRIP_Z1)
    for s in (-1, 1):
        o[f"tact{s}"] = box(rx(R_XPL + C.PLUNGER_H), rx(R_PB), RY + s * C.TACT_Y / 2 - 3, RY + s * C.TACT_Y / 2 + 3,
                            R_ZC - 3, R_ZC + 3)
    o["slide_sw"] = box(X_SWB, X_SWF, SY - SW_L / 2, SY + SW_L / 2, SZ - SW_W / 2, SZ + SW_W / 2)
    o["slide_knob"] = box(X_SWF, X_SWF + SW_KNOB_OUT, SY - SW_KNOB / 2 - 0.75, SY + SW_KNOB / 2 - 0.75,
                          SZ - SW_KNOB / 2, SZ + SW_KNOB / 2)
    return o


def vol(a, b):
    try:
        v = a.intersect(b).val().Volume()
    except Exception:
        return 0.0
    return v


def fit_check(parts):
    occ = occupants()
    bad = []
    for pn, ps in parts.items():
        if pn == "keycap":
            continue
        for on, os_ in occ.items():
            if pn == "rocker" and on.startswith("tact"):
                continue
            if pn == "switch_cover" and on == "slide_knob":
                continue
            v = vol(ps, os_)
            if v > 0.02:
                bad.append((pn, on, round(v, 3)))
    # printed parts against each other (assembled)
    names = [n for n in parts if n != "keycap"]
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            v = vol(parts[a], parts[b])
            if v > 0.02:
                bad.append((a, b, round(v, 3)))
    return bad


# ------------------------------------------------------------------ export
def build():
    return {
        "front_shell": front_shell(),
        "back_lid": back_lid(),
        "switch_plate": switch_plate(),
        "keycap": C.cap(1),
        "rocker": rocker_bar(),
        "switch_cover": switch_cover(),
        "sd_support": sd_support(),
        "sd_strut": sd_strut(),
    }


PRINT_ROT = {"back_lid": ((1, 0, 0), 180),        # outer face on the bed
             "sd_support": ((1, 0, 0), 90),       # end-wall face on the bed: everything rises from it
             "keycap": ((1, 0, 0), 180),          # top up, tree supports under the cap plate
             "switch_plate": ((1, 0, 0), 180),    # plate on the bed, pockets up
             "rocker": ((0, 1, 0), 90),           # outer face on the bed (after the mirror it faces -x)
             "switch_cover": ((0, 1, 0), -90)}    # outer face on the bed


def export(name, shape):
    os.makedirs(OUT, exist_ok=True)
    s = shape.mirror("YZ") if name != "keycap" else shape
    if name in PRINT_ROT:
        ax, ang = PRINT_ROT[name]
        s = s.rotate((0, 0, 0), ax, ang)
    bb = s.val().BoundingBox()
    s = s.translate((-bb.center.x, -bb.center.y, -bb.zmin))
    cq.exporters.export(s, os.path.join(OUT, name + ".step"))
    cq.exporters.export(s, os.path.join(OUT, name + ".stl"), tolerance=0.02, angularTolerance=0.1)
    bb = s.val().BoundingBox()
    return bb


if __name__ == "__main__":
    parts = build()
    for n, s in parts.items():
        print(f"{n:14s} valid={s.val().isValid()}  volume={s.val().Volume():8.0f} mm3")
    if "--check" in sys.argv or "--all" in sys.argv:
        bad = fit_check(parts)
        print("clashes:" if bad else "no clashes")
        for b in bad:
            print("  ", b)
    if "--export" in sys.argv or "--all" in sys.argv:
        for n, s in parts.items():
            bb = export(n, s)
            print(f"exported {n:14s} {bb.xlen:6.1f} x {bb.ylen:6.1f} x {bb.zlen:6.1f}")
