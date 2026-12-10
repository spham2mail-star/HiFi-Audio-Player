"""
Mini MP3 player case: parametric CadQuery model.

Run:  python case.py            (writes STEP + STL into ./out)
Coordinates (mm): X = width (0 = centre), Y = height (0 = bottom outer edge,
+Y = top), Z = depth (0 = back outer face, D = front face).
Front shell = Z >= SPLIT, back shell = Z < SPLIT.
Values marked (est) are typical-module guesses: measure and edit.
"""
import os
import cadquery as cq

# ---------------- Case ----------------
W, H, D = 60.0, 120.0, 28.0
WALL = 2.0
R_CORNER = 8.0          # plan-view corner radius
SPLIT = 12.0            # back shell 0..12, front shell 12..28
CLR = 0.2               # general fit clearance
FACE_IN = D - WALL      # inner surface of the face (26)
BACK_IN = WALL          # inner surface of the back (2)
IX, IY0, IY1 = W / 2 - WALL, WALL, H - WALL   # interior: |x| < 28, 2 < y < 118

# ---------------- OLED 0.96" (glass 25x20 measured; rest est) ----------------
OLED_W, OLED_H, OLED_T = 27.3, 27.8, 3.0
OLED_CY = 100.1
WIN_W, WIN_H, WIN_DY = 24.0, 14.0, 0.0       # window; WIN_DY = active-area offset (est)

# ---------------- Joystick (board 38 x 25 measured, rotated: long side along X) ----------------
JOY_W, JOY_H, JOY_T = 38.0, 25.0, 1.6
JOY_CX, JOY_CY = 0.0, 19.0
STICK_DX, STICK_DY = 0.0, 0.0                # stick offset from board centre (est)
FACE_ABOVE_JOY = 11.7                        # face outer above joystick board top
JOY_TOP = D - FACE_ABOVE_JOY                 # board top face z (16.3)
JOY_HOLE_D = 16.0

# ---------------- Perfboard 28 x 18 holes ----------------
PB_W, PB_H, PB_T = 18 * 2.54, 28 * 2.54, 1.6  # 45.7 x 71.1
PB_TOP_Y = 116.0
PB_FRONT = 19.0                               # solder side (faces OLED)
PB_BACK = PB_FRONT - PB_T                     # component side (faces back), 17.4

# ---------------- ESP32 DevKit 30-pin (hangs behind perfboard on female headers) ----------------
ESP_W, ESP_L = 28.5, 51.0
ESP_CX = -5.0
ESP_TOP_Y = 116.5
HDR_H = 8.5
ESP_PCB_FRONT = PB_BACK - HDR_H               # 8.9
ESP_PCB_BACK = ESP_PCB_FRONT - 1.6            # 7.3
ESP_PARTS = 3.3                               # WROOM can / USB-C height
USB_W, USB_H = 13.0, 7.0
USB_CZ = ESP_PCB_BACK - 3.2 / 2               # centre of the USB-C port

# ---------------- microSD module (est 42 x 24), card slot faces the bottom wall ----------------
SD_W, SD_L, SD_T = 24.0, 42.0, 1.6
SD_Y0 = 2.5
SD_PCB_Z = BACK_IN + 1.5                      # sits on 1.5 mm shoulders
SLOT_W, SLOT_H = 14.0, 3.0
SLOT_CZ = SD_PCB_Z + SD_T + 1.3

# ---------------- Jack (est 12 long x 6 wide x 5 tall), barrel along Y ----------------
JACK_L, JACK_W, JACK_T = 12.0, 6.0, 5.0
JACK_CX = 19.0
JACK_CZ = 21.8
JACK_HOLE = 6.5

# ---------------- Snap hooks ----------------
HOOK_YS = (40.0, 100.0)
HOOK_W, HOOK_T = 8.0, 1.5
HOOK_TIP = 25.2
BUMP_Z0, BUMP_Z1, BUMP_OUT = 22.4, 23.4, 0.8
LIP_H = 1.5

# ---------------- Rail segments along the perfboard edges (gaps at the hooks) ----------------
RAIL_SEGS = [(48.0, 92.0), (106.0, 111.0)]   # right upper segment omitted: the jack pocket supports that corner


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


def l_post(cx, cy, sx, sy, z0, z1, leg=4.0, t=1.2):
    """L-shaped corner locator just outside a board corner at (cx, cy).
    sx, sy = +1/-1: which way is 'outside' the board."""
    xa = cx + sx * CLR
    ya = cy + sy * CLR
    a = box(min(xa, xa + sx * t), max(xa, xa + sx * t),
            min(ya - sy * leg, ya + sy * t), max(ya - sy * leg, ya + sy * t), z0, z1)
    b = box(min(xa - sx * leg, xa + sx * t), max(xa - sx * leg, xa + sx * t),
            min(ya, ya + sy * t), max(ya, ya + sy * t), z0, z1)
    return a.union(b)


# ======================= Shell blanks =======================
outer = rrect(W, H, R_CORNER, 0, D)
outer = outer.faces(">Z").edges().fillet(2.0).faces("<Z").edges().fillet(1.0)
inner = rrect(W - 2 * WALL, H - 2 * WALL, R_CORNER - WALL, BACK_IN, FACE_IN)
hollow = outer.cut(inner)
front = hollow.intersect(box(-50, 50, -10, 130, SPLIT, D + 1))
back = hollow.intersect(box(-50, 50, -10, 130, -1, SPLIT))

# ======================= FRONT SHELL =======================
# OLED window, 45 deg chamfer on the outside
win_cy = OLED_CY + WIN_DY
win = (cq.Workplane("XY").workplane(offset=FACE_IN - 0.1).center(0, win_cy)
       .rect(WIN_W, WIN_H).workplane(offset=WALL + 0.2 - 0.1)
       .rect(WIN_W + 2.4, WIN_H + 2.4).loft())
front = front.cut(win)

# OLED corner locators + two side clips
ox0, ox1 = -OLED_W / 2, OLED_W / 2
oy0, oy1 = OLED_CY - OLED_H / 2, OLED_CY + OLED_H / 2
oz_back = FACE_IN - OLED_T
for cx, sx in ((ox0, -1), (ox1, 1)):
    for cy, sy in ((oy0, -1), (oy1, 1)):
        front = front.union(l_post(cx, cy, sx, sy, oz_back - 0.8, FACE_IN + 0.01))
CLIP_T, CLIP_W, CLIP_BUMP = 0.8, 6.0, 0.5
clip_bot = PB_FRONT + 0.6
for sx in (-1, 1):
    xo = sx * (OLED_W / 2 + CLR)
    arm = box(min(xo, xo + sx * CLIP_T), max(xo, xo + sx * CLIP_T),
              OLED_CY - CLIP_W / 2, OLED_CY + CLIP_W / 2, clip_bot, FACE_IN + 0.01)
    # catch: flat face at the PCB back, ramp toward the tip
    pts = [(xo, oz_back - 0.1), (xo - sx * CLIP_BUMP, oz_back - 0.1), (xo, clip_bot)]
    bump = (cq.Workplane("XZ", origin=(0, OLED_CY + CLIP_W / 2, 0))
            .polyline(pts).close().extrude(CLIP_W))
    front = front.union(arm).union(bump)

# Joystick: face opening + corner posts with shoulders (board is clamped from behind)
stick_x, stick_y = JOY_CX + STICK_DX, JOY_CY + STICK_DY
front = front.cut(cq.Workplane("XY").workplane(offset=FACE_IN - 1)
                  .center(stick_x, stick_y).circle(JOY_HOLE_D / 2).extrude(WALL + 2))
front = front.cut(cq.Workplane("XY").workplane(offset=D - 0.8)
                  .center(stick_x, stick_y).circle(JOY_HOLE_D / 2 + 0.8).extrude(2))  # chamfer-ish relief
jx0, jx1 = JOY_CX - JOY_W / 2, JOY_CX + JOY_W / 2
jy0, jy1 = JOY_CY - JOY_H / 2, JOY_CY + JOY_H / 2
for cx, sx in ((jx0, -1), (jx1, 1)):
    for cy, sy in ((jy0, -1), (jy1, 1)):
        front = front.union(l_post(cx, cy, sx, sy, JOY_TOP - JOY_T - 0.5, FACE_IN + 0.01))
        # shoulder: 2.5 mm square pad over the board corner, stops at the board's top face
        px0 = cx - sx * 2.5 if sx > 0 else cx
        py0 = cy - sy * 2.5 if sy > 0 else cy
        front = front.union(box(px0, px0 + 2.5, py0, py0 + 2.5, JOY_TOP, FACE_IN + 0.01))

# Perfboard ledge rails: the solder side rests on these at z = PB_FRONT
pb_y0 = PB_TOP_Y - PB_H
for sx in (-1, 1):
    for (ya, yb) in (RAIL_SEGS if sx < 0 else RAIL_SEGS[:1]):
        xa, xb = sx * (PB_W / 2 - 1.0), sx * (IX + 0.5)
        front = front.union(box(min(xa, xb), max(xa, xb), ya, yb, PB_FRONT, FACE_IN + 0.01))

# Jack pocket (open toward the back; the perfboard closes it) + hole in top wall
jk_x0, jk_x1 = JACK_CX - JACK_W / 2 - CLR, JACK_CX + JACK_W / 2 + CLR
jk_z0, jk_z1 = JACK_CZ - JACK_T / 2 - CLR, JACK_CZ + JACK_T / 2 + CLR
jk_y0 = IY1 - JACK_L - CLR
pocket_outer = box(jk_x0 - 1.2, jk_x1 + 1.2, jk_y0 - 1.2, IY1 + 0.5, PB_FRONT, FACE_IN + 0.01)
pocket_inner = box(jk_x0, jk_x1, jk_y0, IY1 + 1, PB_FRONT, FACE_IN - 0.0)
front = front.union(pocket_outer).cut(pocket_inner.intersect(box(-50, 50, 0, 130, PB_FRONT, jk_z1)))
front = front.cut(box(jk_x0, jk_x1, jk_y0, IY1 + 1, PB_FRONT, jk_z1))
front = front.cut(cyl_y(JACK_HOLE, JACK_CX, JACK_CZ, IY1 - 1, H + 1))
front = front.cut(cq.Workplane("XZ", origin=(0, H + 0.01, 0)).center(JACK_CX, JACK_CZ)
                  .circle(4.5).extrude(1.0))                      # 9 mm counterbore, 1 mm deep

# Hook windows in the front shell side walls
for sx in (-1, 1):
    for hy in HOOK_YS:
        x0, x1 = (IX - 0.5, W / 2 + 1) if sx > 0 else (-W / 2 - 1, -IX + 0.5)
        front = front.cut(box(x0, x1, hy - HOOK_W / 2 - 0.2, hy + HOOK_W / 2 + 0.2,
                              BUMP_Z0 - 0.2, HOOK_TIP + 0.2))

# USB-C opening (top wall) may reach above the split: cut from both shells
usb = box(ESP_CX - USB_W / 2, ESP_CX + USB_W / 2, IY1 - 1, H + 1,
          USB_CZ - USB_H / 2, USB_CZ + USB_H / 2).edges("|Y").fillet(1.5)
front = front.cut(usb)

# ======================= BACK SHELL =======================
back = back.cut(usb)

# Lip ring that slides inside the front shell
lip = (rrect(W - 2 * WALL - 2 * CLR, H - 2 * WALL - 2 * CLR, R_CORNER - WALL - CLR, SPLIT - 1, SPLIT + LIP_H)
       .cut(rrect(W - 2 * WALL - 2 * CLR - 2.0, H - 2 * WALL - 2 * CLR - 2.0,
                  R_CORNER - WALL - CLR - 1.0, SPLIT - 2, SPLIT + LIP_H + 1)))
back = back.union(lip)

# Cantilever snap hooks
for sx in (-1, 1):
    for hy in HOOK_YS:
        xo = sx * (IX - CLR)                     # outer face of the arm
        xi = xo - sx * HOOK_T
        arm = box(min(xo, xi), max(xo, xi), hy - HOOK_W / 2, hy + HOOK_W / 2, SPLIT - 1, HOOK_TIP)
        pts = [(xo, BUMP_Z0), (xo + sx * BUMP_OUT, BUMP_Z0), (xo + sx * BUMP_OUT, BUMP_Z1), (xo, HOOK_TIP)]
        bump = (cq.Workplane("XZ", origin=(0, hy + HOOK_W / 2, 0))
                .polyline(pts).close().extrude(HOOK_W))
        back = back.union(arm).union(bump)

# Perfboard clamp ribs (press on the component side, outside the ESP32/parts area)
for sx in (-1, 1):
    for (ya, yb) in (RAIL_SEGS if sx < 0 else RAIL_SEGS[:1]):
        xa, xb = sx * (PB_W / 2 - 1.5), sx * (IX - CLR - 0.5)
        back = back.union(box(min(xa, xb), max(xa, xb), ya, yb, BACK_IN - 0.01, PB_BACK - CLR))

# Joystick back posts at the board corners (outside the SD module)
for cx, sx in ((jx0, -1), (jx1, 1)):
    for cy, sy in ((jy0, -1), (jy1, 1)):
        px0 = cx - sx * 3.0 if sx > 0 else cx
        py0 = cy - sy * 3.0 if sy > 0 else cy
        back = back.union(box(px0, px0 + 3.0, py0, py0 + 3.0, BACK_IN - 0.01, JOY_TOP - JOY_T - CLR))

# SD module: corner locators with 1.5 mm shoulders, card slot in the bottom wall
sx0, sx1 = -SD_W / 2, SD_W / 2
sy0, sy1 = SD_Y0, SD_Y0 + SD_L
for cx, ssx in ((sx0, -1), (sx1, 1)):
    for cy, ssy in ((sy0, -1), (sy1, 1)):
        if ssy < 0:
            continue   # slot end sits against the bottom wall
        back = back.union(l_post(cx, cy, ssx, ssy, BACK_IN - 0.01, SD_PCB_Z + SD_T + 1.0))
        px0 = cx - ssx * 2.5 if ssx > 0 else cx
        back = back.union(box(px0, px0 + 2.5, cy - 2.5, cy, BACK_IN - 0.01, SD_PCB_Z))
back = back.union(box(sx0, sx0 + 2.5, sy0 + 2, sy0 + 4.5, BACK_IN - 0.01, SD_PCB_Z))
back = back.union(box(sx1 - 2.5, sx1, sy0 + 2, sy0 + 4.5, BACK_IN - 0.01, SD_PCB_Z))
slot = box(-SLOT_W / 2, SLOT_W / 2, -1, IY0 + 1, SLOT_CZ - SLOT_H / 2, SLOT_CZ + SLOT_H / 2)
back = back.cut(slot)
# finger notch under the slot
back = back.cut(cq.Workplane("XZ", origin=(0, 0.01, 0)).center(0, SLOT_CZ)
                .ellipse(9, 4).extrude(-1.0).intersect(box(-20, 20, -1, 1.2, 0, SPLIT)))

# ======================= THUMB CAP =======================
STICK_A, STICK_B, SOCKET_CLR = 2.0, 1.0, 0.15
CAP_D, CAP_T, BOSS_A, BOSS_B, BOSS_L, SOCKET_DEPTH = 18.0, 3.0, 5.0, 4.0, 6.0, 5.0


def thumb_cap(gap_b=STICK_B + 2 * SOCKET_CLR, gap_a=STICK_A + 2 * SOCKET_CLR):
    disc = cq.Workplane("XY").circle(CAP_D / 2).extrude(CAP_T).edges(">Z").chamfer(0.6)
    boss = cq.Workplane("XY").rect(BOSS_A, BOSS_B).extrude(-BOSS_L)
    sock = cq.Workplane("XY").workplane(offset=-BOSS_L).rect(gap_a, gap_b).extrude(SOCKET_DEPTH)
    return disc.union(boss).cut(sock)


cap = thumb_cap()

# Socket fit test: three slot widths 1.2 / 1.3 / 1.4 mm (labelled by notches 1/2/3)
socket_test = None
for i, wb in enumerate((1.2, 1.3, 1.4)):
    blk = (cq.Workplane("XY").rect(BOSS_A + 2, BOSS_B + 2).extrude(SOCKET_DEPTH + 1)
           .cut(cq.Workplane("XY").workplane(offset=1).rect(STICK_A + 0.3, wb).extrude(SOCKET_DEPTH + 1)))
    for n in range(i + 1):
        blk = blk.cut(box(-3.5 + n * 1.5, -3.0 + n * 1.5, BOSS_B / 2 + 0.5, BOSS_B / 2 + 1.1, 0, SOCKET_DEPTH + 2))
    blk = blk.translate((i * 10, 0, 0))
    socket_test = blk if socket_test is None else socket_test.union(blk)

# ======================= FIT-TEST COUPON =======================
# Slices of the real shells: OLED area (window, locators, clips) and one hook + window.
coupon_front = front.intersect(box(-22, 22, OLED_CY - 19, OLED_CY + 19, SPLIT, D + 1))
hook_front = front.intersect(box(18, 31, 32, 48, SPLIT, D + 1))
hook_back = back.intersect(box(18, 31, 32, 48, -1, D + 1))


# ======================= Module envelopes (for the interference check) =======================
def envelopes():
    env = {}
    env["oled"] = box(ox0, ox1, oy0, oy1, oz_back, FACE_IN)
    env["joystick_board"] = box(jx0, jx1, jy0, jy1, JOY_TOP - JOY_T, JOY_TOP)
    env["perfboard"] = box(-PB_W / 2, PB_W / 2, pb_y0, PB_TOP_Y, PB_BACK, PB_FRONT)
    env["esp32"] = box(ESP_CX - ESP_W / 2, ESP_CX + ESP_W / 2, ESP_TOP_Y - ESP_L, ESP_TOP_Y,
                       ESP_PCB_BACK - ESP_PARTS, PB_BACK)
    env["sd_module"] = box(sx0, sx1, sy0, sy1, SD_PCB_Z, SD_PCB_Z + SD_T + 2.6)
    env["jack"] = box(JACK_CX - JACK_W / 2, JACK_CX + JACK_W / 2, IY1 - JACK_L, IY1,
                      JACK_CZ - JACK_T / 2, JACK_CZ + JACK_T / 2)
    return env


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
    os.makedirs(out, exist_ok=True)
    parts = {
        "front_shell": front, "back_shell": back, "thumb_cap": cap,
        "socket_test": socket_test, "coupon_oled": coupon_front,
        "coupon_hook_front": hook_front, "coupon_hook_back": hook_back,
    }
    for name, part in parts.items():
        cq.exporters.export(part, os.path.join(out, name + ".step"))
        cq.exporters.export(part, os.path.join(out, name + ".stl"), tolerance=0.02, angularTolerance=0.1)
        print("wrote", name)
