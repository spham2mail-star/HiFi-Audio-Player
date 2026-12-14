"""
HiFi Audio Player case v2: 2.0" ST7789 TFT, PCM5102A DAC, LiPo + TP4056 + MT3608.
Parametric CadQuery model.

Run:  python case.py            (writes STEP + STL into ./out)
Coordinates (mm): X = width (0 = centre), Y = height (0 = bottom outer edge,
+Y = top), Z = depth (0 = back outer face, D = front face).
Front shell = Z >= SPLIT, back shell = Z < SPLIT.
Values marked (est) are typical-module guesses: measure and edit.

Layout, front view:
  top edge:    ESP32 USB-C (left)
  right side:  DAC headphone jack (upper), power slide switch (lower)
  upper face:  TFT window          behind it: perfboard -> ESP32 + DAC (hang on
                                   female headers) -> MT3608 boost on the back
  lower face:  joystick            behind it: TP4056 + SD module on top of the LiPo
  bottom edge: TP4056 charge port (left), SD card slot (right)
"""
import math
import os
import cadquery as cq

# ---------------- Stack-up (sets the depth) ----------------
WALL = 2.0
HDR_H = 2.5             # ESP32 / DAC soldered flat: plastic pin spacer only (measured Dec 11)
PB_T = 1.6
TFT_T = 4.0             # TFT glass + PCB (est)
GLASS_TO_PB = 9.0       # front of the TFT glass to the perfboard solder-side surface, wires pressed flat (measured Dec 13)
TFT_GAP = GLASS_TO_PB - TFT_T
ESP_PARTS = 3.3         # WROOM can / USB-C height under the ESP32 PCB
MT_H = 6.0              # MT3608 incl. trimmer (est)

D = math.ceil(WALL + MT_H + 0.5 + ESP_PARTS + 1.6 + HDR_H + PB_T + TFT_GAP + TFT_T + WALL)
# keep >= 2.5 mm between the joystick board's underside (pins, solder joints) and the SD module
# taped on the battery: needs D >= 29 once the ESP32 / DAC are soldered flat
D = max(D, 29)
W, H = 60.0, 130.0
R_CORNER = 8.0
CLR = 0.2
FACE_IN = D - WALL
BACK_IN = WALL
IX, IY0, IY1 = W / 2 - WALL, WALL, H - WALL
SPLIT = 13.0

# ---------------- TFT 2.0" ST7789 module (38 x 61 measured), pin header at the BOTTOM (matches current UI rotation) ----------------
TFT_W, TFT_H = 38.0, 61.0                     # measured Dec 13
TFT_CY = IY1 - 3.0 - TFT_H / 2                # 3 mm below the top wall
ACT_W, ACT_H = 30.6, 40.8                     # active area of a 2.0" 240x320
ACT_PIN_GAP = 8.0                             # pin-header edge of the PCB to the lit area (measured)
ACT_DY = -TFT_H / 2 + ACT_PIN_GAP + ACT_H / 2   # active-area centre vs module centre (pins at the bottom)
WIN_W, WIN_H = ACT_W + 1.0, ACT_H + 1.0
TFT_BACK = FACE_IN - TFT_T

# ---------------- Perfboard: uncut 50 x 70 board, 18 x 24 holes (perfboard v3) ----------------
PB_W, PB_H = 50.0, 70.0
USB_PAST_PB = 2.0       # ESP32 USB-C face sticks out past the perfboard top edge (measured)
PB_TOP_Y = IY1 - USB_PAST_PB - 0.5
PB_Y0 = PB_TOP_Y - PB_H
PB_FRONT = TFT_BACK - TFT_GAP
PB_BACK = PB_FRONT - PB_T

# ---------------- ESP32 DevKit 30-pin, USB-C at the top ----------------
ESP_W, ESP_L = 29.0, 51.5
ESP_X0 = -PB_W / 2 + 0.7  # ESP32 rows H/R: board edge ~0.7 mm in from the perfboard edge (photo)
ESP_CX = ESP_X0 + ESP_W / 2
ESP_TOP_Y = PB_TOP_Y + 1.5   # ESP32 PCB overhangs the USB end of the perfboard by ~1.5 mm
ESP_PCB_FRONT = PB_BACK - HDR_H
ESP_PCB_BACK = ESP_PCB_FRONT - 1.6
USB_CZ = ESP_PCB_BACK - 1.6
USB_W, USB_H = 13.0, 7.0

# ---------------- GY-PCM5102 board (~17.5 x 32), header A1-F1, jack out the RIGHT wall (front view) ----------------
DAC_W, DAC_L = 17.5, 32.0
DAC_X0 = -PB_W / 2 + 31.0
DAC_TOP_Y = PB_TOP_Y - 1.8
DAC_PCB_FRONT = PB_BACK - HDR_H
DAC_PCB_BACK = DAC_PCB_FRONT - 1.6
JACK_H = 5.0
JACK_Y = PB_TOP_Y - 30.0      # jack centre, 30 mm from the USB end of the perfboard (measured)
JACK_PAST_PB = 1.5            # jack body sticks out past the perfboard edge (measured)
MOD_SIDE_H = 10.0             # tallest part on the module side, from the perfboard surface (measured)
JACK_CZ = DAC_PCB_BACK - JACK_H / 2
JACK_HOLE = 7.0               # 0.25 mm extra each side: jack height on the DAC is estimated

# ---------------- MT3608 boost (est 17 x 37 x 6) behind the ESP32 ----------------
MT_W, MT_L = 17.0, 37.0
MT_X0, MT_Y0 = ESP_X0 + 2, PB_Y0 + 14

# ---------------- LiPo 603450 (6 x 34 x 50), flat on the back ----------------
BAT_W, BAT_L, BAT_T = 50.0, 34.0, 6.0
BAT_Y0 = 5.0
BAT_TOP = BACK_IN + BAT_T

# ---------------- TP4056 (est 17 x 26 x 4.5 incl. USB) and SD module (24 x 42) on the battery ----------------
TP_W, TP_L, TP_PCB, TP_PORT_H = 17.0, 26.0, 1.6, 3.2
TP_X0 = -23.0
PORT_CZ = BAT_TOP + 0.3 + TP_PCB + TP_PORT_H / 2
SD_W, SD_L = 24.0, 50.0      # HW-125: 42 mm board + ~8 mm straight header pins
SD_X0 = TP_X0 + TP_W + 2.0
SLOT_W, SLOT_H = 14.0, 3.0
SLOT_CZ = BAT_TOP + 0.3 + 1.6 + 1.3

# ---------------- Joystick (board 38 x 25 measured, rotated 90 deg) ----------------
JOY_W, JOY_H, JOY_T = 38.0, 25.0, 1.6
JOY_CX, JOY_CY = 0.0, PB_Y0 - 22.0
STICK_DX, STICK_DY = 0.0, 0.0                 # stick offset from board centre (est)
FACE_ABOVE_JOY = 11.7
JOY_TOP = D - FACE_ABOVE_JOY
JOY_HOLE_D = 16.0

# ---------------- Slide switch on the right wall ----------------
SW_Y, SW_CZ = 22.0, BAT_TOP + 5.0
SW_BODY = (8.8, 4.0, 4.0)                     # along Y, along X (into the case), along Z (est SS12D00)
SW_SLOT = (6.0, 3.0)                          # lever slot (Y x Z)

# ---------------- Snap hooks ----------------
HOOK_YS = (PB_Y0 - 9.0, PB_Y0 + 20.0)
HOOK_W, HOOK_T = 8.0, 1.5
HOOK_TIP = FACE_IN - 0.8
BUMP_Z1 = HOOK_TIP - 1.8
BUMP_Z0 = BUMP_Z1 - 1.0
BUMP_OUT = 0.8
LIP_H = 1.5
RAIL_SEGS = [(PB_Y0 + 1, HOOK_YS[1] - 6), (HOOK_YS[1] + 6, PB_TOP_Y)]


def box(x0, x1, y0, y1, z0, z1):
    return (cq.Workplane("XY")
            .box(x1 - x0, y1 - y0, z1 - z0, centered=False)
            .translate((x0, y0, z0)))


def rrect(w, h, r, z0, z1, cy=H / 2):
    return (cq.Workplane("XY").workplane(offset=z0).center(0, cy)
            .rect(w, h).extrude(z1 - z0).edges("|Z").fillet(r))


def cyl_y(d, x, z, y0, y1):
    return (cq.Workplane("XZ", origin=(0, y1, 0)).center(x, z)
            .circle(d / 2).extrude(y1 - y0))


def cyl_x(d, y, z, x0, x1):
    return (cq.Workplane("YZ", origin=(x0, 0, 0)).center(y, z)
            .circle(d / 2).extrude(x1 - x0))


def l_post(cx, cy, sx, sy, z0, z1, leg=4.0, t=1.2):
    """L-shaped corner locator just outside a board corner (sx, sy = which way is outside)."""
    xa, ya = cx + sx * CLR, cy + sy * CLR
    a = box(min(xa, xa + sx * t), max(xa, xa + sx * t),
            min(ya - sy * leg, ya + sy * t), max(ya - sy * leg, ya + sy * t), z0, z1)
    b = box(min(xa - sx * leg, xa + sx * t), max(xa - sx * leg, xa + sx * t),
            min(ya, ya + sy * t), max(ya, ya + sy * t), z0, z1)
    return a.union(b)


CLIP_GUSSET = 2.0   # triangular root fillet where a clip meets the face (Dec 13: a 0.8 mm TFT clip snapped)


def side_clips(shell, cx, cy, half_w, catch_z, bottom_z, along="x", w=8.0, t=1.2, bump=0.4):
    """Two cantilever clips hanging from the face that catch a board's back face."""
    g = CLIP_GUSSET
    for s in (-1, 1):
        if along == "x":
            xo = cx + s * (half_w + CLR)
            arm = box(min(xo, xo + s * t), max(xo, xo + s * t), cy - w / 2, cy + w / 2, bottom_z, FACE_IN + 0.01)
            pts = [(xo, catch_z), (xo - s * bump, catch_z), (xo, bottom_z)]
            bmp = cq.Workplane("XZ", origin=(0, cy + w / 2, 0)).polyline(pts).close().extrude(w)
            xt = xo + s * t
            gus = (cq.Workplane("XZ", origin=(0, cy + w / 2, 0))
                   .polyline([(xt, FACE_IN + 0.01), (xt + s * g, FACE_IN + 0.01), (xt, FACE_IN - g)]).close().extrude(w))
        else:
            yo = cy + s * (half_w + CLR)
            arm = box(cx - w / 2, cx + w / 2, min(yo, yo + s * t), max(yo, yo + s * t), bottom_z, FACE_IN + 0.01)
            pts = [(yo, catch_z), (yo - s * bump, catch_z), (yo, bottom_z)]
            bmp = (cq.Workplane("YZ", origin=(cx - w / 2, 0, 0)).polyline(pts).close().extrude(w))
            yt = yo + s * t
            gus = (cq.Workplane("YZ", origin=(cx - w / 2, 0, 0))
                   .polyline([(yt, FACE_IN + 0.01), (yt + s * g, FACE_IN + 0.01), (yt, FACE_IN - g)]).close().extrude(w))
        shell = shell.union(arm).union(bmp).union(gus)
    return shell


# ======================= Shell blanks =======================
outer = rrect(W, H, R_CORNER, 0, D)
outer = outer.faces(">Z").edges().fillet(2.0).faces("<Z").edges().fillet(1.0)
inner = rrect(W - 2 * WALL, H - 2 * WALL, R_CORNER - WALL, BACK_IN, FACE_IN)
hollow = outer.cut(inner)
front = hollow.intersect(box(-50, 50, -10, H + 10, SPLIT, D + 1))
back = hollow.intersect(box(-50, 50, -10, H + 10, -1, SPLIT))

# ======================= FRONT SHELL =======================
# TFT window with 45 deg chamfer outside
win_cy = TFT_CY + ACT_DY
win = (cq.Workplane("XY").workplane(offset=FACE_IN - 0.1).center(0, win_cy)
       .rect(WIN_W, WIN_H).workplane(offset=WALL + 0.1)
       .rect(WIN_W + 2.4, WIN_H + 2.4).loft())
front = front.cut(win)

# TFT locators + clips
tx0, tx1 = -TFT_W / 2, TFT_W / 2
ty0, ty1 = TFT_CY - TFT_H / 2, TFT_CY + TFT_H / 2
for cx, sx in ((tx0, -1), (tx1, 1)):
    for cy, sy in ((ty0, -1), (ty1, 1)):
        front = front.union(l_post(cx, cy, sx, sy, TFT_BACK - 0.8, FACE_IN + 0.01))
front = side_clips(front, 0, TFT_CY, TFT_W / 2, TFT_BACK - 0.1, PB_FRONT + 0.6, "x")

# Joystick opening + corner posts with shoulders + two clips on its long edges
stick_x, stick_y = JOY_CX + STICK_DX, JOY_CY + STICK_DY
front = front.cut(cq.Workplane("XY").workplane(offset=FACE_IN - 1)
                  .center(stick_x, stick_y).circle(JOY_HOLE_D / 2).extrude(WALL + 2))
jx0, jx1 = JOY_CX - JOY_W / 2, JOY_CX + JOY_W / 2
jy0, jy1 = JOY_CY - JOY_H / 2, JOY_CY + JOY_H / 2
for cx, sx in ((jx0, -1), (jx1, 1)):
    for cy, sy in ((jy0, -1), (jy1, 1)):
        front = front.union(l_post(cx, cy, sx, sy, JOY_TOP - JOY_T - 0.5, FACE_IN + 0.01))
        px0 = cx - 2.5 if sx > 0 else cx
        py0 = cy - 2.5 if sy > 0 else cy
        front = front.union(box(px0, px0 + 2.5, py0, py0 + 2.5, JOY_TOP, FACE_IN + 0.01))
front = side_clips(front, JOY_CX - 8, JOY_CY, JOY_H / 2, JOY_TOP - JOY_T - 0.1,
                   JOY_TOP - JOY_T - 1.6, "y", w=8.0, t=1.2, bump=0.5)

# Perfboard ledges (solder side rests on them)
for sx in (-1, 1):
    for (ya, yb) in RAIL_SEGS:
        xa, xb = sx * (PB_W / 2 - 1.0), sx * (IX + 0.5)
        front = front.union(box(min(xa, xb), max(xa, xb), ya, yb, PB_FRONT, FACE_IN + 0.01))
        # side fence: locates the narrower 18-hole board left/right
        fa, fb = sx * (PB_W / 2 + CLR), sx * (IX + 0.5)
        front = front.union(box(min(fa, fb), max(fa, fb), ya, yb, max(PB_BACK + 0.4, SPLIT + 0.5), PB_FRONT))

# Hook windows
for sx in (-1, 1):
    for hy in HOOK_YS:
        x0, x1 = (IX - 0.5, W / 2 + 1) if sx > 0 else (-W / 2 - 1, -IX + 0.5)
        front = front.cut(box(x0, x1, hy - HOOK_W / 2 - 0.2, hy + HOOK_W / 2 + 0.2,
                              BUMP_Z0 - 0.2, HOOK_TIP + 0.2))

# ======================= openings through both shells =======================
usb = box(ESP_CX - USB_W / 2, ESP_CX + USB_W / 2, IY1 - 1, H + 1,
          USB_CZ - USB_H / 2, USB_CZ + USB_H / 2).edges("|Y").fillet(1.5)
jack = cyl_x(JACK_HOLE, JACK_Y, JACK_CZ, IX - 1, W / 2 + 1)
jack_cb = cyl_x(9.0, JACK_Y, JACK_CZ, W / 2 - 1.0, W / 2 + 1)      # 1 mm counterbore for the plug collar
tp_port = box(TP_X0 + TP_W / 2 - 6.5, TP_X0 + TP_W / 2 + 6.5, -1, IY0 + 1,
              PORT_CZ - 3.5, PORT_CZ + 3.5).edges("|Y").fillet(1.5)
sd_slot = box(SD_X0 + SD_W / 2 - SLOT_W / 2, SD_X0 + SD_W / 2 + SLOT_W / 2, -1, IY0 + 1,
              SLOT_CZ - SLOT_H / 2, SLOT_CZ + SLOT_H / 2)
sd_notch = (cq.Workplane("XZ", origin=(0, 0.01, 0)).center(SD_X0 + SD_W / 2, SLOT_CZ)
            .ellipse(9, 4).extrude(-1.0))
sw_slot = box(IX - 1, W / 2 + 1, SW_Y - SW_SLOT[0] / 2, SW_Y + SW_SLOT[0] / 2,
              SW_CZ - SW_SLOT[1] / 2, SW_CZ + SW_SLOT[1] / 2)
OPENINGS = (usb, jack, jack_cb, tp_port, sd_slot, sd_notch, sw_slot)
for cut in OPENINGS:
    front = front.cut(cut)
    back = back.cut(cut)

# ======================= BACK SHELL =======================
# Alignment lips along the two long walls only (the short walls carry ports).
# The right-hand lip stops short of the headphone jack, which pokes out past the perfboard edge.
for sx in (-1, 1):
    xo = sx * (IX - CLR)
    segs = [(20, H - 20)] if sx < 0 else [(20, JACK_Y - 8), (JACK_Y + 8, H - 20)]
    for ya, yb in segs:
        if yb - ya < 4:
            continue
        back = back.union(box(min(xo, xo - sx * 1.0), max(xo, xo - sx * 1.0), ya, yb, SPLIT - 1, SPLIT + LIP_H))
        # root strip below the split ties the lip and hook arms into the wall
        back = back.union(box(min(xo - sx * 1.5, sx * (IX + 0.5)), max(xo - sx * 1.5, sx * (IX + 0.5)),
                              ya, yb, SPLIT - 3, SPLIT))

for sx in (-1, 1):
    for hy in HOOK_YS:
        xo = sx * (IX - CLR)
        xi = xo - sx * HOOK_T
        arm = box(min(xo, xi), max(xo, xi), hy - HOOK_W / 2, hy + HOOK_W / 2, SPLIT - 1, HOOK_TIP)
        pts = [(xo, BUMP_Z0), (xo + sx * BUMP_OUT, BUMP_Z0), (xo + sx * BUMP_OUT, BUMP_Z1), (xo, HOOK_TIP)]
        bump = cq.Workplane("XZ", origin=(0, hy + HOOK_W / 2, 0)).polyline(pts).close().extrude(HOOK_W)
        back = back.union(arm).union(bump)

# Battery pocket: 3 mm ribs around the cell
bx0, bx1, by0, by1 = -BAT_W / 2 - CLR, BAT_W / 2 + CLR, BAT_Y0 - CLR, BAT_Y0 + BAT_L + CLR
for rib in (box(bx0 - 1.2, bx0, by0 + 4, by1 - 4, BACK_IN - 0.01, BACK_IN + 3),
            box(bx1, bx1 + 1.2, by0 + 4, by1 - 4, BACK_IN - 0.01, BACK_IN + 3),
            box(-15, 15, by1, by1 + 1.2, BACK_IN - 0.01, BACK_IN + 3)):
    back = back.union(rib)

# Guides on the bottom wall that line up the TP4056 port and SD slot (boards sit on the battery, taped)
for gx in (TP_X0 - 1.2, TP_X0 + TP_W, SD_X0 - 1.2, SD_X0 + SD_W):
    back = back.union(box(gx, gx + 1.2, IY0 - 0.01, IY0 + 5, BAT_TOP + 0.3, SPLIT - 0.5))

# MT3608 pocket ribs behind the ESP32
mx0, mx1, my0, my1 = MT_X0 - CLR, MT_X0 + MT_W + CLR, MT_Y0 - CLR, MT_Y0 + MT_L + CLR
for rib in (box(mx0 - 1.2, mx0, my0, my1, BACK_IN - 0.01, BACK_IN + 2.5),
            box(mx1, mx1 + 1.2, my0, my1, BACK_IN - 0.01, BACK_IN + 2.5),
            box(mx0 - 1.2, mx1 + 1.2, my0 - 1.2, my0, BACK_IN - 0.01, BACK_IN + 2.5)):
    back = back.union(rib)

# Perfboard clamp posts at the two bottom corners (outside the ESP32 / DAC footprints)
for sx in (-1, 1):
    x0 = sx * (PB_W / 2 - 4.0)
    back = back.union(box(min(x0, sx * (PB_W / 2 - 0.5)), max(x0, sx * (PB_W / 2 - 0.5)),
                          PB_Y0 + 0.5, PB_Y0 + 4.0, BACK_IN - 0.01, PB_BACK - CLR))

# Slide-switch pocket on the right wall
sbx = IX - SW_BODY[1] - CLR
back = back.union(box(sbx - 1.2, IX - CLR, SW_Y - SW_BODY[0] / 2 - 1.4, SW_Y + SW_BODY[0] / 2 + 1.4,
                      SW_CZ - SW_BODY[2] / 2 - 1.2, SW_CZ + SW_BODY[2] / 2 + 1.2))
# open toward the inside (Dec 13: the old pocket was closed on all sides, so the switch could not go in);
# the switch slides in from inside the case, lever first, its pins and wires stay pointing inward
back = back.cut(box(sbx - 1.3, IX + 0.02, SW_Y - SW_BODY[0] / 2 - CLR, SW_Y + SW_BODY[0] / 2 + CLR,
                    SW_CZ - SW_BODY[2] / 2 - CLR, SW_CZ + SW_BODY[2] / 2 + CLR))
back = back.cut(sw_slot)
for cut in OPENINGS:          # re-cut: ribs / lips added after the first cut must not block a port
    front = front.cut(cut)
    back = back.cut(cut)

# ======================= THUMB CAP + test pieces =======================
STICK_A, STICK_B, SOCKET_CLR = 2.0, 1.0, 0.15
CAP_D, CAP_T, BOSS_A, BOSS_B, BOSS_L, SOCKET_DEPTH = 18.0, 4.5, 5.0, 4.0, 6.0, 5.0


DISH_D, DISH_DEPTH = 14.0, 0.9   # concave thumb dish (style A, chosen Dec 13); 4.5 mm thick for sanding


def thumb_cap():
    disc = cq.Workplane("XY").circle(CAP_D / 2).extrude(CAP_T).edges(">Z").chamfer(1.0)   # 45 deg: prints clean face down, sand round
    r = (DISH_D ** 2 / 4 + DISH_DEPTH ** 2) / (2 * DISH_DEPTH)
    disc = disc.cut(cq.Workplane("XY").sphere(r).translate((0, 0, CAP_T + r - DISH_DEPTH)))
    boss = cq.Workplane("XY").rect(BOSS_A, BOSS_B).extrude(-BOSS_L)
    sock = (cq.Workplane("XY").workplane(offset=-BOSS_L)
            .rect(STICK_A + 2 * SOCKET_CLR, STICK_B + 2 * SOCKET_CLR).extrude(SOCKET_DEPTH))
    return disc.union(boss).cut(sock)


cap = thumb_cap()
socket_test = None
for i, wb in enumerate((1.2, 1.3, 1.4)):
    blk = (cq.Workplane("XY").rect(BOSS_A + 2, BOSS_B + 2).extrude(SOCKET_DEPTH + 1)
           .cut(cq.Workplane("XY").workplane(offset=1).rect(STICK_A + 0.3, wb).extrude(SOCKET_DEPTH + 1)))
    for n in range(i + 1):
        blk = blk.cut(box(-3.5 + n * 1.5, -3.0 + n * 1.5, BOSS_B / 2 + 0.5, BOSS_B / 2 + 1.1, 0, SOCKET_DEPTH + 2))
    blk = blk.translate((i * 10, 0, 0))
    socket_test = blk if socket_test is None else socket_test.union(blk)

coupon_tft = front.intersect(box(-24, 24, TFT_CY - 33, TFT_CY + 33, SPLIT, D + 1))
hook_front = front.intersect(box(18, 31, HOOK_YS[0] - 8, HOOK_YS[0] + 8, SPLIT, D + 1))
hook_back = back.intersect(box(18, 31, HOOK_YS[0] - 8, HOOK_YS[0] + 8, -1, D + 1))


# ======================= Module envelopes =======================
def envelopes():
    e = {}
    e["tft"] = box(tx0, tx1, ty0, ty1, TFT_BACK, FACE_IN)
    e["joystick_board"] = box(jx0, jx1, jy0, jy1, JOY_TOP - JOY_T - 2.0, JOY_TOP)   # incl. 2 mm of pins
    e["joystick_block"] = box(JOY_CX - 6.5, JOY_CX + 6.5, JOY_CY - 6.5, JOY_CY + 6.5, JOY_TOP, JOY_TOP + 6.4)
    e["module_side"] = box(-PB_W / 2, PB_W / 2, PB_Y0, PB_TOP_Y, PB_BACK - MOD_SIDE_H, PB_BACK)  # tallest part anywhere
    e["perfboard"] = box(-PB_W / 2, PB_W / 2, PB_Y0, PB_TOP_Y, PB_BACK, PB_FRONT)
    e["esp32"] = box(ESP_X0, ESP_X0 + ESP_W, ESP_TOP_Y - ESP_L, ESP_TOP_Y, ESP_PCB_BACK - ESP_PARTS, PB_BACK)
    e["dac"] = box(DAC_X0, DAC_X0 + DAC_W, DAC_TOP_Y - DAC_L, DAC_TOP_Y, DAC_PCB_BACK, PB_BACK)
    e["jack"] = box(DAC_X0 + DAC_W - 12, PB_W / 2 + JACK_PAST_PB, JACK_Y - 3, JACK_Y + 3,
                    DAC_PCB_BACK - JACK_H, DAC_PCB_BACK)
    e["usb_c"] = box(ESP_CX - 4.5, ESP_CX + 4.5, ESP_TOP_Y - 7, PB_TOP_Y + USB_PAST_PB,
                     USB_CZ - 1.6, USB_CZ + 1.6)
    e["mt3608"] = box(MT_X0, MT_X0 + MT_W, MT_Y0, MT_Y0 + MT_L, BACK_IN, BACK_IN + MT_H)
    e["battery"] = box(-BAT_W / 2, BAT_W / 2, BAT_Y0, BAT_Y0 + BAT_L, BACK_IN, BAT_TOP)
    e["tp4056"] = box(TP_X0, TP_X0 + TP_W, IY0 + 0.3, IY0 + 0.3 + TP_L, BAT_TOP + 0.3,
                      BAT_TOP + 0.3 + TP_PCB + TP_PORT_H)
    e["sd_module"] = box(SD_X0, SD_X0 + SD_W, IY0 + 0.3, IY0 + 0.3 + SD_L, BAT_TOP + 0.3, BAT_TOP + 0.3 + 4.5)
    e["switch"] = box(IX - SW_BODY[1], IX, SW_Y - SW_BODY[0] / 2, SW_Y + SW_BODY[0] / 2,
                      SW_CZ - SW_BODY[2] / 2, SW_CZ + SW_BODY[2] / 2)
    return e


if __name__ == "__main__":
    print(f"Case {W:.0f} x {H:.0f} x {D} mm")
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "exports")
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):
        os.remove(os.path.join(out, f))
    parts = {"front_shell": front, "back_shell": back, "thumb_cap": cap, "socket_test": socket_test,
             "coupon_tft": coupon_tft, "coupon_hook_front": hook_front, "coupon_hook_back": hook_back}
    for name, part in parts.items():
        cq.exporters.export(part, os.path.join(out, name + ".step"))
        cq.exporters.export(part, os.path.join(out, name + ".stl"), tolerance=0.02, angularTolerance=0.1)
        print("wrote", name)
