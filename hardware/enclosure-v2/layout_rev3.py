"""v2 layout rev 3: screen turned sideways (landscape), parts repacked for an iPod-classic-like size.

Coordinates: front view, x to the right, y up, origin at the case centre; z = depth from the face (0) to the back.
  python layout_rev3.py packing.png render.png
"""
import os, sys, math
import cadquery as cq
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch, Circle
import coupon as C
import form_study as F
import preview as P

# ---- shell
R_FRONT = 4.9                       # front edge round (~5; a hair under the 5 mm plan corners so the corners mesh cleanly)
RC = 5.0                            # plan corners (stevie Dec 15: 5 mm to shorten the case, was 8)
R_BACK = 3.0
WALL = 1.2
T = C.Z_BACK                        # depth is set by the MX stack in the key zone (20.7)
LIP = float(os.environ.get("V2_LIP", 0.3))  # printed lip over the glass borders (stevie Dec 15): glass sits 0.3 under
                                            # the face, as close to flush as prints (3 x 0.1 mm layers); shallower = wider case
ZF = 3.6 + LIP                      # first module layer behind the TFT board
G = F.top_gap(R_FRONT, glass=F.GLASS_T + LIP)   # board end to outer surface so the round keeps 0.8 mm over it
PX = 40.8 / 320
# lit area to glass edge: 5.2 at the non-pin end, 2.0 at the pin end -> UI keeps the difference black (25 px)
UI_STRIP_PX = round(((F.LIT_TOP - F.GLASS_TOP) - (F.GLASS_TOP + 48.0 - F.LIT_TOP - 40.8)) / PX)
# TFT pin end LEFT (front view): its pads then sit in the free strip beside the MT3608, so the 8 wires can leave
# the TFT back straight away (with the pins right they were under the ESP32, 0.25 mm behind the TFT). Dec 15.
TFT_PINS = os.environ.get("V2_TFT_PINS", "left")
_bx = -(F.LIT_TOP + (40.8 - UI_STRIP_PX * PX) / 2 - 30.5)
BX = -_bx if TFT_PINS == "left" else _bx        # board shift that centres the picture window
CLR = 0.4                           # part to inner wall
COLS = 34.0 + 28.0 + 0.4            # battery + ESP32 side by side, 0.4 between
WC = max(2 * (30.5 + abs(BX) + G),  # 61 mm TFT board runs across the case
         COLS + 2 * CLR + 2 * WALL)
W_IN = WC - 2 * WALL
R_IN = RC - WALL


def corner_inset(a):
    """How far a part corner must sit from the top wall when it is `a` from the side wall (inner plan corner)."""
    return 0.0 if a >= R_IN else R_IN - math.sqrt(R_IN ** 2 - (R_IN - a) ** 2)


XL, XR = -W_IN / 2, W_IN / 2
# columns: left = battery (back) with DAC + MT3608 in front; right = ESP32 / TP4056 / HW-125 stacked
BAT = (XL + CLR, XL + CLR + 34.0)
ESP = (XR - CLR - 28.0, XR - CLR)
D_TOP = corner_inset(CLR)                         # both tall parts touch the side walls
S = max(D_TOP + 51.0, D_TOP + 51.5) + 0.3         # screen zone, top inner wall to the Up key opening
KEYS = 0.4 + 3 * C.KEY + 2 * C.KEY_GAP + 0.4      # Up opening top to Down opening bottom
BOTTOM = 1.6                                      # Down opening to the outer bottom (as rev 2)
LC = WALL + S + KEYS + BOTTOM
Y_IN = LC / 2 - WALL                              # top inner wall


def yd(d):
    """y of a point d mm below the top inner wall."""
    return Y_IN - d


# parts: name -> (x0, x1, d0, d1, z0, z1, colour, label)
DAC_X = (BAT[1] - 31.0, BAT[1])
TP_X1 = XR - 4.9
TP_X = (TP_X1 - 18.0, TP_X1)
SD_X = (ESP[0], ESP[0] + 23.5)
PARTS = {
    "dac": (*DAC_X, 1.4, 18.4, ZF, ZF + 7.0, "#7b4fa0", "PCM5102 DAC\n31 x 17, jack up"),
    "mt": (BAT[1] - 30.0, BAT[1], 19.5, 36.5, ZF, ZF + 6.0, "#c0392b", "MT3608\n30 x 17"),
    "esp": (*ESP, D_TOP, D_TOP + 51.5, ZF, ZF + 6.1, "#4d4d4d", "ESP32 DevKit\n28 x 51.5\nUSB end down"),
    "tp": (*TP_X, 0.0, 28.0, ZF + 6.3, ZF + 10.3, "#2f7d4f", "TP4056\n18 x 28\nUSB-C up"),
    "sd": (*SD_X, 0.3, 42.3, ZF + 10.5, ZF + 13.5, "#2c6fa8", "HW-125 microSD\n23.5 x 42\nslot up"),
    "bat": (*BAT, D_TOP, D_TOP + 51.0, ZF + 7.3, ZF + 13.3, "#d9a400", "Battery 603450\n34 x 51"),
}
JACK = (DAC_X[0] + 6.0, ZF + 4.5)                 # x, z: jack 6 mm from the DAC end away from the header
USBC = ((TP_X[0] + TP_X[1]) / 2, ZF + 8.8)
SDSL = ((SD_X[0] + SD_X[1]) / 2, ZF + 12.5)       # card centre (HW-125 offset still to confirm)

# ---- face
# Lit area sits 5.2 mm from the glass edge at the non-pin end and 2.0 at the pin end. The UI keeps a black strip
# on the pin side (STRIP px) so the picture has the same 5.2 mm border both sides; the printed lip then covers
# the glass borders with a window just inside the picture (WIN_IN per side hides tolerances).
if TFT_PINS == "left":                           # glass / lit area left edges, front view
    GX0 = BX - 30.5 + (61.0 - F.GLASS_TOP - 48.0)
    LX0 = BX - 30.5 + (61.0 - F.LIT_TOP - 40.8)
else:
    GX0 = BX - 30.5 + F.GLASS_TOP
    LX0 = BX - 30.5 + F.LIT_TOP
WIN_IN = 0.4
WIN_W = 40.8 - UI_STRIP_PX * PX - 2 * WIN_IN
WIN_H = 30.6 - 2 * WIN_IN
SIDE = WC / 2 - WIN_W / 2                         # face border beside the window
# Screen height on the face. "low" (stevie Dec 15): as close to the keys as the Up key allows: the TFT board's
# bottom edge keeps 0.8 mm of plastic to the Up key opening (glass sits 1.25 inside the board edge).
# "balanced": window's top border = side border.
SCREEN_POS = os.environ.get("V2_SCREEN", "low")
BOARD_TO_KEY = 0.8
FOREHEAD_BAL = SIDE - 1.95 - WIN_IN
FOREHEAD_LOW = WALL + S - (BOARD_TO_KEY + 1.25) - 34.5
FOREHEAD = FOREHEAD_LOW if SCREEN_POS == "low" else FOREHEAD_BAL
GLASS_TOP_Y = LC / 2 - FOREHEAD
BOARD = (BX - 30.5, BX + 30.5, GLASS_TOP_Y + 1.25, GLASS_TOP_Y + 1.25 - 37.0)
GLASS = (GX0, GX0 + 48.0, GLASS_TOP_Y - 34.5, GLASS_TOP_Y)
LIT = (LX0, LX0 + 40.8, GLASS_TOP_Y - 34.5 + 1.95, GLASS_TOP_Y - 1.95)
CONTENT = ((LX0 + UI_STRIP_PX * PX, LX0 + 40.8) if TFT_PINS == "left" else (LX0, LX0 + 40.8 - UI_STRIP_PX * PX)) \
    + (LIT[2], LIT[3])
WIN = (CONTENT[0] + WIN_IN, CONTENT[1] - WIN_IN, LIT[2] + WIN_IN, LIT[3] - WIN_IN)
UP_Y = yd(S) - 0.4 - C.KEY / 2
KEY_C = [(0, UP_Y), (-16, UP_Y - 16), (0, UP_Y - 16), (16, UP_Y - 16), (0, UP_Y - 32)]
ROCKER_Y = UP_Y - 16                              # volume rocker beside the Left key
SWITCH_Y = UP_Y - 16                              # slide switch beside the Right key
CHIN = GLASS[2] - yd(S)


WIN_TOP = LC / 2 - WIN[3]
WIN_TO_KEYS = WIN[2] - yd(S)


def summary():
    sides = (WC / 2 + WIN[0], WC / 2 - WIN[1])
    return dict(W=WC, L=LC, T=T, window=(round(WIN[1] - WIN[0], 2), round(WIN[3] - WIN[2], 2)), win_top=WIN_TOP,
                win_sides=sides, win_to_keys=WIN_TO_KEYS, glass_to_keys=CHIN, ui_strip_px=UI_STRIP_PX,
                picture_px=(320 - UI_STRIP_PX, 240), S=S, d_top=D_TOP)


# ---------------------------------------------------------------- drawing
def outline(ax):
    ax.add_patch(FancyBboxPatch((-WC / 2, -LC / 2), WC, LC, boxstyle=f"round,pad=0,rounding_size={RC}",
                                fc="#f4f4f4", ec="black", lw=1.4, zorder=0))
    ax.add_patch(FancyBboxPatch((-W_IN / 2, -LC / 2 + WALL), W_IN, LC - 2 * WALL,
                                boxstyle=f"round,pad=0,rounding_size={R_IN}", fc="none", ec="#999", lw=0.6,
                                ls=(0, (2, 2)), zorder=0))
    ax.set_xlim(-WC / 2 - 12, WC / 2 + 12); ax.set_ylim(-LC / 2 - 6, LC / 2 + 14)
    ax.set_aspect("equal"); ax.axis("off")


def rect(ax, x0, x1, y0, y1, col, text="", alpha=0.92, fs=7.2, tc="white", z=2, hatch=None):
    ax.add_patch(Rectangle((min(x0, x1), min(y0, y1)), abs(x1 - x0), abs(y1 - y0), fc=col, ec="black", lw=0.7,
                           alpha=alpha, zorder=z, hatch=hatch))
    if text:
        ax.text((x0 + x1) / 2, (y0 + y1) / 2, text, ha="center", va="center", fontsize=fs, color=tc, zorder=z + 1)


def part(ax, k, alpha=0.92, text=None, hatch=None, z=2):
    x0, x1, d0, d1, z0, z1, col, lab = PARTS[k]
    rect(ax, x0, x1, yd(d0), yd(d1), col, lab if text is None else text, alpha=alpha, hatch=hatch, z=z,
         tc="black" if k == "bat" else "white")


def switches(ax, alpha=0.35):
    for x, y in KEY_C:
        rect(ax, x - 7.8, x + 7.8, y - 7.8, y + 7.8, "#888888", alpha=alpha, z=1)


def port_mark(ax, x, w, text, dy=6):
    rect(ax, x - w / 2, x + w / 2, LC / 2 - 1.2, LC / 2 + 1.2, "black", z=5)
    ax.annotate(text, (x, LC / 2 + 1.2), (x, LC / 2 + dy), ha="center", fontsize=7.2,
                arrowprops=dict(arrowstyle="-", lw=0.6))


def side_controls(ax):
    # volume rocker (left wall) with its two tactiles; slide switch (right wall)
    rect(ax, -WC / 2 - 0.8, -WC / 2 + 1.5, ROCKER_Y - 12, ROCKER_Y + 12, "#e67e22", z=4)
    for s in (-1, 1):
        rect(ax, -WC / 2 + 3.0, -WC / 2 + 6.5, ROCKER_Y + s * 10 - 3, ROCKER_Y + s * 10 + 3, "#e67e22",
             "+" if s > 0 else "-", fs=8, z=4)
    rect(ax, -WC / 2 + 6.5, -WC / 2 + 8.1, ROCKER_Y - 14, ROCKER_Y + 14, "#2f7d4f", z=4)
    ax.text(-WC / 2 - 2, ROCKER_Y, "volume\nrocker", ha="right", va="center", fontsize=7.2)
    rect(ax, WC / 2 - 1.5, WC / 2 + 0.6, SWITCH_Y - 3, SWITCH_Y + 3, "#16a085", z=4)
    rect(ax, WC / 2 - 5.5, WC / 2 - 1.5, SWITCH_Y - 4.5, SWITCH_Y + 4.5, "#16a085", z=4)
    ax.text(WC / 2 + 2, SWITCH_Y, "power\nslide\nswitch", ha="left", va="center", fontsize=7.2)


def packing(out):
    fig, axs = plt.subplots(1, 4, figsize=(21, 9.6), gridspec_kw=dict(width_ratios=[1, 1, 1, 1.05]))
    # 1 face
    ax = axs[0]; outline(ax)
    rect(ax, BOARD[0], BOARD[1], BOARD[2], BOARD[3], "#6c8ebf", alpha=0.55)
    rect(ax, GLASS[0], GLASS[1], GLASS[2], GLASS[3], "#2b2b2b", alpha=0.35)
    rect(ax, WIN[0], WIN[1], WIN[2], WIN[3], "#9ecae1",
         f"window {WIN[1] - WIN[0]:.1f} x {WIN[3] - WIN[2]:.1f}\n(lip covers the glass borders)", tc="black")
    ax.text(BOARD[1] - 2, (BOARD[2] + BOARD[3]) / 2, "pins", rotation=90, ha="center", va="center", fontsize=6.5)
    for (x, y), t in zip(KEY_C, ["Up", "Left", "Sel", "Right", "Down"]):
        ax.add_patch(FancyBboxPatch((x - C.KEY / 2, y - C.KEY / 2), C.KEY, C.KEY,
                                    boxstyle=f"round,pad=0,rounding_size={C.CAP_R}", fc="#777", ec="black", lw=0.7))
        ax.text(x, y, t, ha="center", va="center", fontsize=7.5, color="white")
    side_controls(ax)
    s = summary()
    ax.annotate("", (-WC / 2, -LC / 2 - 3), (WC / 2, -LC / 2 - 3), arrowprops=dict(arrowstyle="<->", lw=0.8))
    ax.text(0, -LC / 2 - 4, f"{WC:.1f} mm", ha="center", va="top", fontsize=8)
    ax.annotate("", (WC / 2 + 9, -LC / 2), (WC / 2 + 9, LC / 2), arrowprops=dict(arrowstyle="<->", lw=0.8))
    ax.text(WC / 2 + 10, -10, f"{LC:.1f} mm", rotation=90, va="center", fontsize=8)
    ax.text(0, LC / 2 + 5, f"around the window: top {WIN_TOP:.1f}, sides {s['win_sides'][0]:.1f} / "
            f"{s['win_sides'][1]:.1f}, to keys {WIN_TO_KEYS:.1f}", ha="center", fontsize=7.2)
    ax.set_title("1. Face: screen sideways, keys as before", fontsize=11, fontweight="bold")
    # 2 front layer
    ax = axs[1]; outline(ax); switches(ax)
    for k in ("dac", "mt", "esp"):
        part(ax, k)
    ax.set_title(f"2. Front layer, behind the screen\n(z {ZF:.1f} to {PARTS['dac'][5]:.1f} mm)", fontsize=11,
                 fontweight="bold")
    x0, x1 = PARTS["esp"][0], PARTS["esp"][1]
    rect(ax, (x0 + x1) / 2 - 4.5, (x0 + x1) / 2 + 4.5, yd(PARTS["esp"][3]), yd(PARTS["esp"][3] + 2.0), "#999",
         z=3)
    ax.annotate("ESP32 USB dips into\nthe empty corner\nbeside the Up key", ((x0 + x1) / 2, yd(S + 1.5)),
                ((x0 + x1) / 2 + 4, yd(S + 14)), fontsize=6.8, ha="center",
                arrowprops=dict(arrowstyle="-", lw=0.6))
    port_mark(ax, JACK[0], 6.6, "headphones")
    ax.text(-15, yd(47), "free: wires", ha="center", fontsize=7, color="#555")
    # 3 back layers
    ax = axs[2]; outline(ax); switches(ax)
    part(ax, "bat")
    part(ax, "sd", text="")
    x0, x1, d0, d1 = PARTS["sd"][:4]
    ax.text((x0 + x1) / 2, yd(36), f"HW-125 microSD\n23.5 x 42, slot up\n(back, z {PARTS['sd'][4]:.1f}-"
            f"{PARTS['sd'][5]:.1f})", ha="center",
            va="center", fontsize=7, color="white", zorder=5)
    part(ax, "tp", alpha=0.85, text=f"TP4056\n18 x 28\nUSB-C up\n(z {PARTS['tp'][4]:.1f}-{PARTS['tp'][5]:.1f},"
         "\nin front of SD)", z=4)
    port_mark(ax, USBC[0] + 2.5, 9.0, "charge (upper)\n+ microSD (lower)", dy=9)
    ax.text(-14.5, yd(53.5), "protection board end", ha="center", fontsize=6.5)
    ax.set_title(f"3. Back layers (z {PARTS['tp'][4]:.1f} to {PARTS['sd'][5]:.1f} mm)\n"
                 "battery left; TP4056 over HW-125 right", fontsize=11, fontweight="bold")
    # 4 top edge + depth stacks
    ax = axs[3]; ax.set_aspect("equal"); ax.axis("off")
    ax.add_patch(FancyBboxPatch((-WC / 2, 0), WC, T, boxstyle=f"round,pad=0,rounding_size={R_BACK}", fc="#f4f4f4",
                                ec="black", lw=1.2))
    ax.add_patch(Circle((JACK[0], JACK[1]), 3.3, fc="black"))
    rect(ax, USBC[0] - 4.5, USBC[0] + 4.5, USBC[1] - 1.7, USBC[1] + 1.7, "black")
    rect(ax, SDSL[0] - 5.8, SDSL[0] + 5.8, SDSL[1] - 0.75, SDSL[1] + 0.75, "black")
    ax.text(0, -2.5, "face", ha="center", fontsize=7.5, color="#555")
    ax.text(JACK[0], 13.5, "headphones", ha="center", fontsize=7)
    ax.text(USBC[0] + 12, USBC[1], "charge", ha="left", va="center", fontsize=7)
    ax.text(SDSL[0] + 12, SDSL[1] + 0.3, "microSD", ha="left", va="center", fontsize=7)
    ax.text(0, T + 3.5, "top edge (looking down at it, face at the top)", ha="center", fontsize=8.5,
            fontweight="bold")
    # depth stacks
    y0 = T + 12
    P_ = PARTS
    cols = [("left column", [("lip", 0, LIP, "#33353b"), ("TFT", LIP, LIP + 3.35, "#6c8ebf"),
                             ("DAC / MT3608", ZF, P_["dac"][5], "#7b4fa0"),
                             ("battery", P_["bat"][4], P_["bat"][5], "#d9a400"),
                             ("wires", P_["bat"][5], 19.5, "#eeeeee"), ("lid", 19.5, T, "#555")]),
            ("right column", [("lip", 0, LIP, "#33353b"), ("TFT", LIP, LIP + 3.35, "#6c8ebf"),
                              ("ESP32", ZF, P_["esp"][5], "#4d4d4d"),
                              ("TP4056", P_["tp"][4], P_["tp"][5], "#2f7d4f"),
                              ("HW-125", P_["sd"][4], P_["sd"][5], "#2c6fa8"),
                              ("wires", P_["sd"][5], 19.5, "#eeeeee"), ("lid", 19.5, T, "#555")]),
            ("key zone", [("cap", -0.8, 1.2, "#777"), ("MX switch", 4.7, 16.2, "#bbbbbb"),
                          ("cradle", 16.2, 17.4, "#3a3a44"), ("wires", 17.4, 19.5, "#eeeeee"),
                          ("lid", 19.5, T, "#555")])]
    for i, (name, stack) in enumerate(cols):
        x = -WC / 2 + i * 23
        ax.text(x + 9, y0 - 1.5, name, ha="center", fontsize=8, fontweight="bold")
        for lab, z0, z1, col in stack:
            ax.add_patch(Rectangle((x, y0 + z0), 18, z1 - z0, fc=col, ec="black", lw=0.5))
            if z1 - z0 >= 1.9:
                ax.text(x + 9, y0 + (z0 + z1) / 2, lab, ha="center", va="center", fontsize=6.5,
                        color="black" if col in ("#eeeeee", "#d9a400", "#bbbbbb", "#6c8ebf") else "white")
    ax.text(0, y0 + T + 3, f"depth {T:.1f} mm, set by the key switches (same as before)", ha="center",
            fontsize=7.5)
    ax.set_xlim(-WC / 2 - 4, WC / 2 + 14); ax.set_ylim(y0 + T + 6, -8)
    ax.set_title("4. Top edge ports and depth", fontsize=11, fontweight="bold")
    fig.suptitle(f"v2 layout rev 3, landscape screen: {WC:.1f} x {LC:.1f} x {T:.1f} mm   "
                 f"(iPod classic 61.8 x 103.5 x 10.5)", fontsize=14, fontweight="bold")
    fig.text(0.5, 0.012, "Grey squares = key switches (full depth, nothing behind them). Dashed = inside of the walls; "
             f"the {RC:g} mm corners push the battery and ESP32 {D_TOP:.1f} mm down from the top wall.",
             ha="center", fontsize=9)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.04, wspace=0.05)
    fig.savefig(out, dpi=115)
    print(out)


# ---------------------------------------------------------------- 3D exterior
LIP_PROFILE = os.environ.get("V2_LIP_PROFILE", "cove")
# "cove" (stevie Dec 15, 7 AM): the face eases down into the window along a wide S-curve, tangent to the face and
# levelling out over the glass, ending in a thin LIP_EDGE step at the window. No steep wall.
# "round": the earlier 1.5 mm quarter round that meets the glass vertically.
LIP_COVE = float(os.environ.get("V2_LIP_COVE", 6.0))   # how far the cove spreads across the face
LIP_COVE_BOTTOM = float(os.environ.get("V2_LIP_COVE_BOTTOM", 4.0)) or None  # narrower cove on the key side (None = same)
LIP_EDGE = 0.1                                         # plastic left at the window edge (one 0.1 mm layer)
LIP_ROUND = 1.5                                        # "round" profile only
WIN_R = 0.5         # window corner radius at the glass (stevie: corners need not be round; grows with the cove)


def lip_profile():
    """(d, z) points of the lip surface from the window edge (d = 0) out to the face (z = 0)."""
    if LIP_PROFILE == "round":
        return [(LIP_ROUND * (1 - math.cos(t)), LIP * (1 - math.sin(t)))
                for t in [math.pi / 2 * k / 8 for k in range(9)]], LIP_ROUND
    dep = LIP - LIP_EDGE
    return [(LIP_COVE * k / 16, dep * (1 + math.cos(math.pi * k / 16)) / 2) for k in range(17)], LIP_COVE


def window_cutter():
    """Window through the lip, its edge following lip_profile() all the way round. The cove can be narrower on the
    bottom (key) side, where the face has only WIN_TO_KEYS of room."""
    cx, cy = (WIN[0] + WIN[1]) / 2, (WIN[2] + WIN[3]) / 2
    w, h = WIN[1] - WIN[0], WIN[3] - WIN[2]
    pts, spread = lip_profile()
    kb = (LIP_COVE_BOTTOM / spread) if (LIP_COVE_BOTTOM and LIP_PROFILE != "round") else 1.0

    def rr(d, z):
        db = d * kb
        return (cq.Sketch().rect(w + 2 * d, h + d + db).vertices().fillet(WIN_R + min(d, db))
                .moved(cq.Location(cq.Vector(cx, cy + (d - db) / 2, z))))

    secs = [rr(d, z) for d, z in pts]
    flare = cq.Workplane("XY").placeSketch(*secs[::-1]).loft()          # face first
    z_edge = pts[0][1]
    edge = (cq.Workplane("XY").workplane(offset=z_edge - 0.001).center(cx, cy)
            .sketch().rect(w, h).vertices().fillet(WIN_R).finalize().extrude(LIP + 0.01 - z_edge + 0.001))
    top = cq.Workplane("XY").placeSketch(rr(spread, -1.0)).extrude(1.0001)
    return flare.union(edge).union(top)


def build():
    b = F.body(T, RC, 0.0, R_FRONT, R_BACK, LC, WC)
    g = C.box(GLASS[0], GLASS[1], GLASS[2], GLASS[3], LIP, LIP + F.GLASS_T)
    b = b.cut(C.box(GLASS[0] - 0.15, GLASS[1] + 0.15, GLASS[2] - 0.15, GLASS[3] + 0.15, LIP, 3.0 + LIP))
    b = b.cut(window_cutter())
    lit = C.box(CONTENT[0], CONTENT[1], CONTENT[2], CONTENT[3], LIP - 0.02, LIP)
    caps = None
    for (x, y) in KEY_C:
        b = b.cut(C.rbox(C.KEY + 2 * C.CAP_CLR, C.KEY + 2 * C.CAP_CLR, C.CAP_R + C.CAP_CLR, -1, 3, x, y))
        c = C.pillow_plate(C.CAP_R, C.CAP_EDGE, C.CAP_DOME).translate((x, y, 0))
        caps = c if caps is None else caps.union(c)
    rz = 9.0
    rocker = (cq.Workplane("YZ", origin=(-WC / 2 - 0.8, ROCKER_Y, rz)).rect(24, 6).extrude(2.3)
              .edges("|X").fillet(2.0))
    b = b.cut(cq.Workplane("YZ", origin=(-WC / 2 - 1, ROCKER_Y, rz)).rect(24.4, 6.4).extrude(3))
    sw = (cq.Workplane("YZ", origin=(WC / 2 - 1.5, SWITCH_Y, rz)).rect(8, 4).extrude(2.1).edges("|X").fillet(1.5))
    b = b.cut(cq.Workplane("YZ", origin=(WC / 2 - 2, SWITCH_Y, rz)).rect(8.4, 4.4).extrude(3))
    b = b.cut(cq.Workplane("XZ", origin=(JACK[0], LC / 2 + 1, JACK[1])).circle(3.3).extrude(4))
    b = b.cut(cq.Workplane("XZ", origin=(USBC[0], LC / 2 + 1, USBC[1])).rect(9.0, 3.4).extrude(4)
              .edges("|Y").fillet(1.2))
    b = b.cut(cq.Workplane("XZ", origin=(SDSL[0], LC / 2 + 1, SDSL[1])).rect(11.6, 1.5).extrude(4))
    m = lambda s: s.mirror("YZ")
    return m(b), m(g), m(caps), m(rocker.union(sw)), m(lit)


def render(out):
    PLA, GL, KC, LT = (0.20, 0.205, 0.225), (0.05, 0.06, 0.08), (0.24, 0.245, 0.27), (0.20, 0.36, 0.62)
    b, g, caps, side, lit = build()
    on = [(b, PLA, 0.15), (g, GL, 1.0), (caps, KC, 0.2), (side, KC, 0.2), (lit, LT, 0.1)]
    off = on[:4]
    fig = plt.figure(figsize=(19, 8.6), facecolor=P.BG)
    gs = fig.add_gridspec(1, 4, width_ratios=[1, 1, 1.25, 1.25], wspace=0.04)
    H, WX = 112, 72

    def put(ax, img, span, title):
        mmpx = span / (0.9 * 900)
        h, w = img.shape[:2]
        x0, y0 = (WX - w * mmpx) / 2, H - 2 - h * mmpx
        ax.imshow(img, extent=[x0, x0 + w * mmpx, y0 + h * mmpx, y0])
        ax.set_xlim(0, WX); ax.set_ylim(H, 0); ax.set_aspect("equal"); ax.set_axis_off()
        ax.set_title(title, fontsize=10.5)

    put(fig.add_subplot(gs[0], facecolor=P.BG),
        P.render_multi(on, (0, 0, -1.0), (0, 1, 0), px=900, light=(0.35, 0.55, -0.75)), LC,
        f"v2 rev 3: {WC:.1f} x {LC:.1f} x {T:.1f} mm\n(screen on)")
    ax = fig.add_subplot(gs[1], facecolor=P.BG)
    IW, IL = 61.8, 103.5
    x0, y0 = (WX - IW) / 2, H - 2 - IL
    ax.add_patch(FancyBboxPatch((x0, y0), IW, IL, boxstyle="round,pad=0,rounding_size=8", fc="#c9ccd2", ec="#8a8f99"))
    ax.add_patch(Rectangle((x0 + (IW - 50.8) / 2, y0 + 9.0), 50.8, 38.1, fc="#4a7fd0", ec="#2d3440"))
    ax.add_patch(Circle((x0 + IW / 2, y0 + IL - 27.5), 18.75, fc="#eceef1", ec="#8a8f99"))
    ax.add_patch(Circle((x0 + IW / 2, y0 + IL - 27.5), 6.5, fc="#c9ccd2", ec="#8a8f99"))
    ax.set_xlim(0, WX); ax.set_ylim(H, 0); ax.set_aspect("equal"); ax.set_axis_off()
    ax.set_title("iPod classic, same scale\n61.8 x 103.5 x 10.5 mm", fontsize=10.5)
    for k, (d, up, li, t) in enumerate((((0.45, 0.35, -1.0), (0, 1, 0), (0.4, 0.6, -0.7), "front, screen off"),
                                        ((-0.35, 1.0, -0.35), (0, 0, -1), (-0.2, 1.0, -0.6),
                                         "top edge: headphones, charge, microSD"))):
        ax = fig.add_subplot(gs[2 + k], facecolor=P.BG)
        ax.imshow(P.render_multi(off, d, up, px=900, light=li)); ax.set_axis_off(); ax.set_title(t, fontsize=10.5)
    fig.suptitle("v2 rev 3 with the screen sideways, next to the iPod classic", fontsize=14, fontweight="bold")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.88, bottom=0.02)
    fig.savefig(out, dpi=110, facecolor=P.BG)
    print(out)


def screen_detail(out):
    """Close-up of the covered screen: face view (screen on) and a section through the window's side edge."""
    PLA, GL, KC, LT = (0.20, 0.205, 0.225), (0.05, 0.06, 0.08), (0.24, 0.245, 0.27), (0.20, 0.36, 0.62)
    b, g, caps, side, lit = build()
    fig = plt.figure(figsize=(16, 6.4), facecolor=P.BG)
    gs = fig.add_gridspec(1, 2, width_ratios=[1, 1.25], wspace=0.08)
    ax = fig.add_subplot(gs[0], facecolor=P.BG)
    img = P.render_multi([(b, PLA, .15), (g, GL, 1), (caps, KC, .2), (side, KC, .2), (lit, LT, .1)],
                         (0.25, 0.2, -1.0), (0, 1, 0), px=1000, light=(0.35, 0.55, -0.75))
    ax.imshow(img[: int(img.shape[0] * 0.55)]); ax.set_axis_off()
    ax.set_title(f"screen on: window {WIN[1] - WIN[0]:.1f} x {WIN[3] - WIN[2]:.1f} mm, soft cove edge,\n"
                 f"face: {WIN_TOP:.1f} mm above it, {SIDE:.1f} mm beside it, {WIN_TO_KEYS:.1f} mm to the keys",
                 fontsize=11)
    # section across the window's edge (front view x; model is mirrored so cut at -x)
    ax = fig.add_subplot(gs[1], facecolor=P.BG)
    yc = (WIN[2] + WIN[3]) / 2
    org, nrm, XZ = (0, yc, 0), (0, 1, 0), (0, 2)
    flip = lambda polys: [p * [-1, 1] for p in polys]
    P.fill(ax, flip(P.section(b, org, nrm, XZ)), "#33353b", z=2)
    P.fill(ax, flip(P.section(g, org, nrm, XZ)), "#0d0f14", z=2)
    ax.add_patch(Rectangle((BOARD[0], LIP + F.GLASS_T), 61.0, 1.6, fc="#4f7fbf", ec="none", zorder=2))
    ax.add_patch(Rectangle((CONTENT[0], LIP), CONTENT[1] - CONTENT[0], 0.15, fc="#4a7fd0", zorder=3))
    ax.add_patch(Rectangle((CONTENT[1], LIP), LIT[1] - CONTENT[1], 0.15, fc="#7a1f1f", zorder=3))
    ax.set_xlim(WIN[1] - 1.8, WIN[1] + 7.6); ax.set_ylim(LIP + 2.5, -1.6); ax.set_aspect("equal")
    ann = dict(fontsize=8.5, color="#222", arrowprops=dict(arrowstyle="-", lw=0.6, color="#555"))
    ax.annotate("picture shows\nthrough the window", (WIN[1] - 0.9, LIP + 0.08), (WIN[1] - 0.9, -1.05), ha="center",
                **ann)
    spread = lip_profile()[1]
    ax.annotate(f"printed lip {LIP:g} mm deep, {spread:g} mm soft cove\n({LIP_COVE_BOTTOM or spread:g} mm on the key side)",
                (WIN[1] + spread * 0.7, 0.12), (WIN[1] + spread * 0.7 + 1.0, -1.05), ha="center", **ann)
    ax.annotate(f"UI black strip\n{UI_STRIP_PX} px (red)", ((CONTENT[1] + LIT[1]) / 2, LIP + 0.1),
                ((CONTENT[1] + LIT[1]) / 2, -1.05), ha="center", **ann)
    ax.annotate("glass border\n2.0 mm", (LIT[1] + 0.9, LIP + 0.15), (LIT[1] + 1.1, LIP + 0.9), ha="center",
                fontsize=8.5, color="white", arrowprops=dict(arrowstyle="-", lw=0.6, color="#aaa"))
    ax.text(WIN[1] + 0.2, LIP + F.GLASS_T + 0.3, "TFT board", fontsize=8.5, color="white", va="center")
    ax.text(WIN[1] + 0.2, LIP + 1.0, "glass", fontsize=8.5, color="white", va="center")
    ax.tick_params(labelsize=7); ax.set_xlabel("mm from the centre line", fontsize=8)
    ax.set_title("section through the window's side edge (face at the top, true scale)", fontsize=11)
    fig.suptitle("Covered screen borders: UI strip + printed lip that eases into the window", fontsize=13.5,
                 fontweight="bold")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.86, bottom=0.08)
    fig.savefig(out, dpi=110, facecolor=P.BG)
    print(out)


if __name__ == "__main__":
    print(summary())
    packing(sys.argv[1] if len(sys.argv) > 1 else "layout-rev3.png")
    if len(sys.argv) > 2:
        render(sys.argv[2])
    if len(sys.argv) > 3:
        screen_detail(sys.argv[3])
