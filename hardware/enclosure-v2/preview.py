"""
Renders for the v2 fit coupon: the parts in print orientation, and section views
of the key stack, the volume rocker and the microSD slot with stand-in parts.

Run:  python preview.py [out_dir]     (needs cadquery, matplotlib, trimesh, shapely)
"""
import os
import sys
import tempfile

import cadquery as cq
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import trimesh
from matplotlib.patches import Polygon as MPoly

import coupon as C

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
PLA = (0.16, 0.16, 0.18)
BG = "#f4f2ee"


def mesh(shape):
    verts, tris = shape.val().tessellate(0.02, 0.15)
    v = np.array([(q.x, q.y, q.z) for q in verts])
    return v, np.array(tris)


def render(shape, elev=30, azim=-55, px=900, ss=2, base=(0.30, 0.31, 0.35)):
    """Small z-buffer rasteriser: flat shading plus crease / silhouette outlines."""
    v, t = mesh(shape)
    e, a = np.radians(elev), np.radians(azim)
    d = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])   # toward the camera
    r = np.array([-np.sin(a), np.cos(a), 0.0])
    u = np.cross(d, r)
    sx, sy, dz = v @ r, v @ u, v @ d
    W = px * ss
    span = max(sx.max() - sx.min(), sy.max() - sy.min())
    k = W * 0.9 / span
    X = (sx - (sx.max() + sx.min()) / 2) * k + W / 2
    Y = W / 2 - (sy - (sy.max() + sy.min()) / 2) * k
    tri = v[t]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    zbuf = np.full((W, W), -np.inf)
    nbuf = np.zeros((W, W, 3))
    for i in np.nonzero(n @ d > 1e-6)[0]:
        (a0, a1, a2) = t[i]
        xs, ys = X[[a0, a1, a2]], Y[[a0, a1, a2]]
        x0, x1 = int(max(np.floor(xs.min()), 0)), int(min(np.ceil(xs.max()), W - 1))
        y0, y1 = int(max(np.floor(ys.min()), 0)), int(min(np.ceil(ys.max()), W - 1))
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        den = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
        if abs(den) < 1e-12:
            continue
        w0 = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / den
        w1 = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / den
        w2 = 1 - w0 - w1
        m = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not m.any():
            continue
        z = w0 * dz[a0] + w1 * dz[a1] + w2 * dz[a2]
        sub = zbuf[y0:y1 + 1, x0:x1 + 1]
        m &= z > sub
        sub[m] = z[m]
        nbuf[y0:y1 + 1, x0:x1 + 1][m] = n[i]
    hit = np.isfinite(zbuf)
    light = np.array([-0.35, -0.55, 0.75]) @ np.array([r, u, d]).T * 0 + np.array([-0.35, -0.55, 0.75])
    light /= np.linalg.norm(light)
    lam = np.clip(nbuf @ light, 0, 1)
    rim = np.clip(nbuf @ d, 0, 1)
    shade = 0.42 + 0.48 * lam + 0.18 * rim ** 4
    img = np.ones((W, W, 3)) * np.array(matplotlib.colors.to_rgb(BG))
    img[hit] = np.clip(np.array(base)[None, :] * shade[hit][:, None] * 1.55, 0, 1)
    # outlines: silhouette + creases
    edge = np.zeros((W, W), bool)
    for dy_, dx_ in ((0, 1), (1, 0)):
        h2 = np.roll(np.roll(hit, -dy_, 0), -dx_, 1)
        n2 = np.roll(np.roll(nbuf, -dy_, 0), -dx_, 1)
        z2 = np.roll(np.roll(zbuf, -dy_, 0), -dx_, 1)
        crease = (np.sum(nbuf * n2, axis=2) < 0.85) & hit & h2
        jump = hit & h2 & (np.abs(np.nan_to_num(zbuf - z2, posinf=0, neginf=0)) > 0.25)
        edge |= (hit ^ h2) | crease | jump
    edge = edge | np.roll(edge, 1, 0) | np.roll(edge, 1, 1) if ss > 1 else edge
    img[edge] = img[edge] * 0.35
    img = img.reshape(px, ss, px, ss, 3).mean(axis=(1, 3))
    # crop to content
    rows = np.where((np.abs(img - img[0, 0]).sum(2) > 0.02).any(1))[0]
    cols = np.where((np.abs(img - img[0, 0]).sum(2) > 0.02).any(0))[0]
    pad = 12
    img = img[max(rows[0] - pad, 0):rows[-1] + pad, max(cols[0] - pad, 0):cols[-1] + pad]
    return img


def _norm(v):
    v = np.asarray(v, float); return v / np.linalg.norm(v)

def render_multi(parts, d, up, px=1000, ss=2, light=(-0.4, 0.6, -0.7), bg=None):
    """parts: [(cq shape, rgb base, gloss)] ; d = direction toward the camera."""
    d = _norm(d); r = _norm(np.cross(up, d)); u = np.cross(d, r)
    meshes = [(mesh(s), np.array(c), g) for s, c, g in parts]
    allv = np.vstack([m[0][0] for m in meshes])
    sx_all, sy_all = allv @ r, allv @ u
    W = px * ss
    span = max(sx_all.max() - sx_all.min(), sy_all.max() - sy_all.min())
    k = W * 0.9 / span
    cx, cy = (sx_all.max() + sx_all.min()) / 2, (sy_all.max() + sy_all.min()) / 2
    zbuf = np.full((W, W), -np.inf); nbuf = np.zeros((W, W, 3)); cbuf = np.zeros((W, W, 3)); gbuf = np.zeros((W, W))
    for (v, t), base, gloss in meshes:
        X = (v @ r - cx) * k + W / 2; Y = W / 2 - (v @ u - cy) * k; dz = v @ d
        tri = v[t]; n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        for i in np.nonzero(n @ d > 1e-6)[0]:
            a0, a1, a2 = t[i]; xs, ys = X[[a0, a1, a2]], Y[[a0, a1, a2]]
            x0, x1 = int(max(np.floor(xs.min()), 0)), int(min(np.ceil(xs.max()), W - 1))
            y0, y1 = int(max(np.floor(ys.min()), 0)), int(min(np.ceil(ys.max()), W - 1))
            if x1 < x0 or y1 < y0: continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            den = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
            if abs(den) < 1e-12: continue
            w0 = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / den
            w1 = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / den
            w2 = 1 - w0 - w1
            m = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
            if not m.any(): continue
            z = w0 * dz[a0] + w1 * dz[a1] + w2 * dz[a2]
            sub = zbuf[y0:y1 + 1, x0:x1 + 1]; m &= z > sub
            sub[m] = z[m]
            nbuf[y0:y1 + 1, x0:x1 + 1][m] = n[i]; cbuf[y0:y1 + 1, x0:x1 + 1][m] = base; gbuf[y0:y1 + 1, x0:x1 + 1][m] = gloss
    hit = np.isfinite(zbuf)
    L = _norm(light); H = _norm(L + d)
    lam = np.clip(nbuf @ L, 0, 1); spec = np.clip(nbuf @ H, 0, 1) ** 40
    rim = np.clip(nbuf @ d, 0, 1)
    shade = 0.45 + 0.5 * lam + 0.12 * rim ** 4
    bgc = np.array(matplotlib.colors.to_rgb(bg or BG))
    img = np.ones((W, W, 3)) * bgc
    img[hit] = np.clip(cbuf[hit] * shade[hit][:, None] * 1.5 + (gbuf[hit] * spec[hit])[:, None] * 0.9, 0, 1)
    edge = np.zeros((W, W), bool)
    for dy_, dx_ in ((0, 1), (1, 0)):
        h2 = np.roll(np.roll(hit, -dy_, 0), -dx_, 1); n2 = np.roll(np.roll(nbuf, -dy_, 0), -dx_, 1)
        z2 = np.roll(np.roll(zbuf, -dy_, 0), -dx_, 1)
        crease = (np.sum(nbuf * n2, axis=2) < 0.8) & hit & h2
        with np.errstate(invalid="ignore"):
            jump = hit & h2 & (np.abs(np.where(hit & h2, zbuf - z2, 0)) > 0.3)
        edge |= (hit ^ h2) | crease | jump
    img[edge] *= 0.4
    img = img.reshape(px, ss, px, ss, 3).mean(axis=(1, 3))
    rows = np.where((np.abs(img - bgc).sum(2) > 0.02).any(1))[0]; cols = np.where((np.abs(img - bgc).sum(2) > 0.02).any(0))[0]
    pad = 14
    return img[max(rows[0] - pad, 0):rows[-1] + pad, max(cols[0] - pad, 0):cols[-1] + pad]


def draw_part(ax, shape, title, note, **kw):
    img = render(shape, **kw)
    ax.imshow(img, interpolation="lanczos")
    ax.set_axis_off()
    ax.set_title(title, fontsize=11, fontweight="bold", pad=4)
    bb = shape.val().BoundingBox()
    ax.text(0.5, -0.03, f"{note}\n{bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm",
            transform=ax.transAxes, ha="center", va="top", fontsize=8.5, color="#333")


VIEW = {"coupon_cap1": 40, "coupon_lid_A": 40, "coupon_lid_B": -40}


def parts_sheet(ps):
    order = [("coupon_frame", "frame", "face down"),
             ("coupon_cradle", "switch cradle", "plate down, pockets up"),
             ("coupon_lid_A", "lid A (snug)", "outer face down"),
             ("coupon_lid_B", "lid B (looser)", "outer face down"),
             ("coupon_cap1", "keycaps 1 / 2 / 3", "top down (x3, one each)"),
             ("coupon_rocker", "rocker wall", "floor down"),
             ("coupon_rocker_bar", "rocker", "outer face down"),
             ("coupon_sd", "SD slot + tray", "floor down")]
    fig = plt.figure(figsize=(16, 9), facecolor=BG)
    for i, (k, t, note) in enumerate(order):
        ax = fig.add_subplot(2, 4, i + 1, facecolor=BG)
        s = ps[k]
        rot = C.PRINT_ROT.get(k)
        if rot:
            s = s.rotate((0, 0, 0), rot[0], rot[1])
        draw_part(ax, s, t, "prints " + note, elev=VIEW.get(k, 32), azim=-55)
    fig.suptitle("v2 fit coupon: 10 prints, shown as they sit on the bed (black PLA, no supports)",
                 fontsize=13, fontweight="bold", y=0.98)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.92, bottom=0.05, wspace=0.02, hspace=0.18)
    p = os.path.join(OUT, "coupon-parts.png")
    fig.savefig(p, dpi=130, facecolor=BG)
    plt.close(fig)
    return p


# ---------------- stand-in parts for the sections ----------------
def mx_switch(x, pressed=0.0):
    zb, zt = C.Z_BODY, C.Z_HOUSING_TOP
    s = C.box(x - 7, x + 7, -7, 7, zb - C.MX_TO_LEDGE, zb)                       # bottom housing
    s = s.union(C.box(x - 7.75, x + 7.75, -7.75, 7.75, zt, zb - C.MX_TO_LEDGE))   # top housing
    s = s.union(cq.Workplane("XY").workplane(offset=zb).center(x, 0).circle(2).extrude(C.MX_POST))
    stem = C.box(x - 2, x + 2, -0.65, 0.65, C.Z_CAP_UNDER, zt + 1).union(
        C.box(x - 0.65, x + 0.65, -2, 2, C.Z_CAP_UNDER, zt + 1))
    return s, stem.translate((0, 0, pressed))


def tactiles():
    out = []
    for s in (-1, 1):
        y = s * C.TACT_Y / 2
        body = C.box(C.X_PLUNGER + C.PLUNGER_H, C.X_PB, y - 3, y + 3, C.RZ - 3, C.RZ + 3)
        plunger = (cq.Workplane("YZ", origin=(C.X_PLUNGER, 0, 0)).center(y, C.RZ)
                   .circle(C.PLUNGER_D / 2).extrude(C.PLUNGER_H))
        out.append(body.union(plunger))
    strip = C.box(C.X_PB, C.X_PB + C.PB_T, -C.STRIP_L / 2, C.STRIP_L / 2, 0, C.STRIP_W)
    return out, strip


def sd_parts():
    board = C.box(C.TW, C.TW + C.SD_L, -C.SD_W / 2, C.SD_W / 2, C.Z_BOARD, C.Z_BOARD + C.SD_T)
    sock = C.box(C.TW, C.TW + 15, C.SD_SOCK_Y - 7, C.SD_SOCK_Y + 7, C.Z_BOARD + C.SD_T, C.Z_BOARD + C.SD_T + C.SD_TALL)
    x0 = C.TW - C.CARD_PAST
    card = C.box(x0, x0 + 15, C.SD_SOCK_Y - 5.5, C.SD_SOCK_Y + 5.5, C.Z_CARD - 0.5, C.Z_CARD + 0.5)
    return board, sock, card


def section(shape, origin, normal, axes):
    """Cut a cadquery shape with a plane; return shapely polygons in the chosen 2D axes."""
    with tempfile.NamedTemporaryFile(suffix=".stl", delete=False) as f:
        path = f.name
    cq.exporters.export(shape, path, tolerance=0.01, angularTolerance=0.1)
    m = trimesh.load(path)
    os.unlink(path)
    sec = m.section(plane_origin=origin, plane_normal=normal)
    if sec is None:
        return []
    polys = []
    for ent in sec.discrete:
        pts = ent[:, axes]
        if len(pts) >= 3:
            polys.append(pts)
    return polys


def fill(ax, polys, color, alpha=1.0, z=1, hatch=None, ec="none"):
    # draw with even-odd so holes show: biggest loops first, holes painted with background
    from shapely.geometry import Polygon
    geo = None
    for p in polys:
        g = Polygon(p).buffer(0)
        geo = g if geo is None else geo.symmetric_difference(g)
    if geo is None:
        return
    geoms = getattr(geo, "geoms", [geo])
    for g in geoms:
        if g.is_empty or g.geom_type != "Polygon":
            continue
        ax.add_patch(MPoly(np.array(g.exterior.coords), closed=True, fc=color, ec=ec, lw=0.4, alpha=alpha,
                           zorder=z, hatch=hatch))
        for hole in g.interiors:
            ax.add_patch(MPoly(np.array(hole.coords), closed=True, fc=BG, ec="none", zorder=z + 0.01))


def key_section(ax, ps):
    fr, cr, lid = ps["coupon_frame"], ps["coupon_cradle"], ps["coupon_lid_A"]
    XZ = (0, 2)
    org, nrm = (0, 0, 0), (0, 1, 0)
    for k in range(3):
        sw, stem = mx_switch(C.KX[k], pressed=C.TRAVEL if k == 2 else 0)
        fill(ax, section(sw, org, nrm, XZ), "#c9d3df", z=1)
        fill(ax, section(stem, org, nrm, XZ), "#8fa7c4", z=2)
        cap = ps[f"coupon_cap{k + 1}"].translate((C.KX[k], 0, C.TRAVEL if k == 2 else 0))
        fill(ax, section(cap, org, nrm, XZ), "#555b66", z=3)
    fill(ax, section(fr, org, nrm, XZ), PLA, z=4)
    fill(ax, section(cr, org, nrm, XZ), "#3a3a44", z=4)
    fill(ax, section(lid, org, nrm, XZ), "#2a2a30", z=4)
    ax.set_xlim(-C.OUT_W / 2 - 4, C.OUT_W / 2 + 4); ax.set_ylim(C.Z_BACK + 2.5, -4.5)
    notes = [(-0.8, "cap top 0.8 proud"), (C.FACE, "face skin 1.2"), (C.Z_HOUSING_TOP, "travel stop 3.5 (housing top)"),
             (C.Z_BODY, "cradle front"), (C.Z_CRADLE_BACK, "cradle back"), (C.Z_LID_IN, "lid inside"),
             (C.Z_BACK, f"back {C.Z_BACK:.1f}")]
    for z, t in notes:
        ax.axhline(z, color="#b33", lw=0.4, ls=(0, (3, 3)), zorder=0)
        ax.text(C.OUT_W / 2 + 4.3, z, f"{z:.1f}  {t}", fontsize=7, va="center", color="#933")
    ax.text(C.KX[2], -2.2, "pressed", ha="center", fontsize=8, color="#333")
    ax.text(C.KX[0], -2.2, "at rest", ha="center", fontsize=8, color="#333")
    ax.set_title("Key stack, section through the switch centres (mm from the face)", fontsize=10, fontweight="bold")
    ax.set_aspect("equal"); ax.tick_params(labelsize=7)


def rocker_section(ax, ps):
    XY = (0, 1)
    org, nrm = (0, 0, C.RZ), (0, 0, 1)
    tacts, strip = tactiles()
    for t in tacts:
        fill(ax, section(t, org, nrm, XY), "#c9d3df", z=1)
    fill(ax, section(strip, org, nrm, XY), "#4f8a4f", z=1)
    fill(ax, section(ps["coupon_rocker"], org, nrm, XY), PLA, z=3)
    fill(ax, section(ps["coupon_rocker_bar"], org, nrm, XY), "#555b66", z=3)
    ax.set_xlim(-3, C.X_PB + C.PB_T + 5); ax.set_ylim(-C.STRIP_L / 2 - 5, C.STRIP_L / 2 + 5)
    ax.text(-2.5, 0, "outside", rotation=90, va="center", fontsize=8)
    ax.text(C.X_PB + C.PB_T + 1.8, 0, "4 x 10 hole strip", rotation=90, ha="center", va="center", fontsize=7)
    ax.text(C.X_PLUNGER + 2.6, -C.TACT_Y / 2, "6x6\ntactile", ha="center", va="center", fontsize=6.5)
    ax.text(C.X_PLUNGER + 2.6, 0, "pivot\nrib", ha="center", va="center", fontsize=6.5, color="w")
    ax.set_title("Volume rocker, section at its centre line", fontsize=10, fontweight="bold")
    ax.set_aspect("equal"); ax.tick_params(labelsize=7)


def sd_section(ax, ps):
    XZ = (0, 2)
    org, nrm = (0, C.SD_SOCK_Y, 0), (0, 1, 0)
    board, sock, card = sd_parts()
    fill(ax, section(board, org, nrm, XZ), "#2f5fa8", z=1)
    fill(ax, section(sock, org, nrm, XZ), "#b8bcc4", z=1)
    fill(ax, section(card, org, nrm, XZ), "#d9a441", z=2)
    fill(ax, section(ps["coupon_sd"], org, nrm, XZ), PLA, z=3)
    ax.set_xlim(-3, 22); ax.set_ylim(-2.5, C.Z_CARD + 6)
    ax.annotate("card end 1.0 under the surface,\n0.2 under the 0.8 mm finger dish", (C.TW - 0.5, C.Z_CARD),
                (5, C.Z_CARD + 4.6), fontsize=7, arrowprops=dict(arrowstyle="->", lw=0.6))
    ax.text(10, C.Z_BOARD + 0.5, "HW-125", color="w", fontsize=7, va="center", zorder=5)
    ax.text(-2.6, C.Z_CARD, "top edge", rotation=90, va="center", fontsize=8)
    ax.set_title("microSD slot, section through the card (card locked in)", fontsize=10, fontweight="bold")
    ax.set_aspect("equal"); ax.tick_params(labelsize=7)


def sections_sheet(ps):
    fig = plt.figure(figsize=(16, 9.2), facecolor=BG)
    gs = fig.add_gridspec(2, 2, height_ratios=[1.15, 1], width_ratios=[1.25, 1])
    key_section(fig.add_subplot(gs[0, :], facecolor=BG), ps)
    rocker_section(fig.add_subplot(gs[1, 0], facecolor=BG), ps)
    sd_section(fig.add_subplot(gs[1, 1], facecolor=BG), ps)
    fig.suptitle("v2 fit coupon: how the parts sit (light blue = switch / tactile stand-ins, gold = microSD card)",
                 fontsize=12, fontweight="bold", y=0.985)
    fig.subplots_adjust(left=0.04, right=0.93, top=0.93, bottom=0.05, hspace=0.25, wspace=0.12)
    p = os.path.join(OUT, "coupon-sections.png")
    fig.savefig(p, dpi=130, facecolor=BG)
    plt.close(fig)
    return p


if __name__ == "__main__":
    ps = C.build()
    print(parts_sheet(ps))
    print(sections_sheet(ps))
