#!/usr/bin/env python3
r"""
Cover-flow pre-renderer for the HiFi Audio Player (2.0" ST7789, 240x320 portrait).

Reads the MP3s in the root of the SD card, groups them into albums by their
ID3 album tag, gives every album a cover (from your photos, or generated art
until you add some) and renders every screen the player can show as ready-to-
push RGB565 frames under /cf on the card. The ESP32 only copies rectangles from
these files to the screen.

    pip install pillow numpy mutagen
    python render.py E:\                      # SD card drive (MP3s in its root)
    python render.py E:\ --photos C:\pics     # use your photos as covers
    python render.py out --demo               # fake library, for previews

File format (.cf "clip", little-endian):
    "CF1\0", u16 frame count, u16 reserved, u32 offset[frame count]
    frame: u16 delay ms, u16 rect count, then per rect
           u16 x, y, w, h + w*h big-endian RGB565 pixels (ST7789 wire order)
Each frame only holds the rectangles that changed since the frame before it.

Scene files (album/track numbers from 0) hold: frame 0 = whole screen,
frames 1..S = one step of the shimmer loop each (phase k-1 -> k, phase S = 0),
frames S+1..2S-1 = "settle" frames that take phase 1..S-1 back to phase 0.
Every transition starts from and ends at phase 0 of its scenes.

    /cf/lib.txt         albums and tracks (the firmware's play order)
    /cf/b/<a>.cf        album browser, album a selected (scene)
    /cf/b/<a>n.cf       slide a -> a+1      /cf/b/<a>p.cf  slide a -> a-1
    /cf/a/<a>/o.cf      open album a (browser -> track list, track 0)
    /cf/a/<a>/t<t>.cf   track list, track t highlighted (scene)
    /cf/a/<a>/d<t>.cf   highlight t -> t+1  /cf/a/<a>/u<t>.cf  t -> t-1
    /cf/a/<a>/c<t>.cf   close album from track t (track list -> browser)
    /cf/n/<g>.cf        Now Playing background for global track g (1 frame)
"""

import argparse
import hashlib
import math
import os
import random
import shutil
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

W, H = 240, 320
PHASES = 12                 # shimmer loop length (phase 0 = resting, no light band)
REST_MS = 2200              # pause between light sweeps
SWEEP_MS = 150              # per band step -> ~1.6 s sweep
SLIDE_MS = 35               # minimum per transition frame (SD speed sets the real pace)
NP_STRIP_Y = 276            # Now Playing: firmware draws the progress/volume strip below this
HERE = Path(__file__).resolve().parent
FONTS = HERE / "fonts"

# ---------------------------------------------------------------- helpers

def font(weight, size):
    return ImageFont.truetype(str(FONTS / f"Inter-{weight}.otf"), size)


F_TITLE = font("SemiBold", 17)
F_SUB = font("Regular", 12)
F_SUB2 = font("Regular", 11)
F_HINT = font("Medium", 10)
F_LTITLE = font("SemiBold", 16)
F_ROW = font("Medium", 13)
F_ROWSUB = font("Regular", 10)
F_NPTITLE = font("SemiBold", 17)


def ease(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def lerp(a, b, u):
    return a + (b - a) * u


def text_w(f, s):
    return f.getlength(s)


def ellipsize(f, s, width):
    if text_w(f, s) <= width:
        return s
    while s and text_w(f, s + "…") > width:
        s = s[:-1]
    return s.rstrip() + "…"


def wrap(f, s, width, lines=2):
    words, out, cur = s.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if text_w(f, t) <= width or not cur:
            cur = t
        else:
            out.append(cur)
            cur = w
    if cur:
        out.append(cur)
    if len(out) > lines:
        out = out[:lines - 1] + [" ".join(out[lines - 1:])]
    return [ellipsize(f, l, width) for l in out]


def layer():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def blend_layer(dst, src, alpha):
    """alpha-composite src onto dst with an extra opacity factor"""
    if alpha <= 0.003:
        return
    if alpha < 0.997:
        a = src.getchannel("A").point(lambda v: int(v * alpha))
        src = src.copy()
        src.putalpha(a)
    dst.alpha_composite(src)


# ---------------------------------------------------------------- covers

def generated_cover(seed_text, size=320):
    """Placeholder abstract art, stable per album name."""
    rnd = random.Random(hashlib.md5(seed_text.encode()).hexdigest())
    h1 = rnd.random()
    h2 = (h1 + rnd.uniform(0.15, 0.5)) % 1.0

    def hsv(h, s, v):
        import colorsys
        return tuple(int(c * 255) for c in colorsys.hsv_to_rgb(h, s, v))

    c1, c2 = hsv(h1, rnd.uniform(0.5, 0.9), rnd.uniform(0.55, 0.95)), hsv(h2, rnd.uniform(0.4, 0.9), rnd.uniform(0.2, 0.6))
    y = np.linspace(0, 1, size)[:, None, None]
    x = np.linspace(0, 1, size)[None, :, None]
    t = np.clip(0.6 * y + 0.4 * x, 0, 1)
    img = (np.array(c1) * (1 - t) + np.array(c2) * t).astype(np.uint8)
    im = Image.fromarray(img, "RGB").convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")
    for _ in range(rnd.randint(3, 7)):
        col = hsv((h1 + rnd.uniform(-0.2, 0.6)) % 1, rnd.uniform(0.2, 1), rnd.uniform(0.3, 1)) + (rnd.randint(90, 220),)
        kind = rnd.random()
        cx, cy, r = rnd.uniform(0, size), rnd.uniform(0, size), rnd.uniform(size * 0.08, size * 0.4)
        if kind < 0.45:
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
        elif kind < 0.75:
            d.rectangle([cx - r, cy - r * 0.3, cx + r, cy + r * 0.3], fill=col)
        else:
            for k in range(rnd.randint(3, 8)):
                yy = cy + k * r * 0.18
                d.line([(0, yy), (size, yy - r * 0.5)], fill=col, width=max(2, int(r * 0.05)))
    im = im.convert("RGB").filter(ImageFilter.GaussianBlur(0.6))
    noise = np.random.default_rng(int(h1 * 1e6)).normal(0, 7, (size, size, 1))
    arr = np.clip(np.asarray(im).astype(np.float32) + noise, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def theme_image(size=320):
    """The browser's own blue glow (same for every album, so slides stay cheap)."""
    im = Image.new("RGB", (size, size), (4, 10, 30))
    d = ImageDraw.Draw(im)
    for cx, cy, r, col in [(60, 230, 90, (60, 140, 255)), (170, 120, 70, (30, 80, 200)),
                           (40, 70, 60, (90, 170, 255)), (240, 260, 80, (20, 60, 170)),
                           (120, 300, 60, (120, 200, 255))]:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    return im.filter(ImageFilter.GaussianBlur(30))


def photo_cover(path, size=320):
    im = Image.open(path)
    im = ImageOps.exif_transpose(im).convert("RGB")
    return ImageOps.fit(im, (size, size), Image.LANCZOS)


def rounded_mask(s, r):
    m = Image.new("L", (s * 4, s * 4), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, s * 4 - 1, s * 4 - 1], r * 4, fill=255)
    return m.resize((s, s), Image.LANCZOS)


def tint_of(cover):
    small = np.asarray(cover.resize((24, 24))).reshape(-1, 3).astype(np.float32)
    sat = small.max(1) - small.min(1)
    w = sat ** 2 + 1
    return (small * w[:, None]).sum(0) / w.sum()


# ---------------------------------------------------------------- background

def _grid_mask():
    yy, xx = np.mgrid[0:H, 0:W]
    dx, dy = (xx % 4) - 1.5, (yy % 4) - 1.5
    dot = np.exp(-(dx * dx + dy * dy) / 1.4)
    return (0.25 + 0.75 * dot)[..., None].astype(np.float32)


GRID = _grid_mask()
YS = np.arange(H, dtype=np.float32)[:, None, None]


def glow_base(cover, style):
    """Dark LED-grid glow made from the cover (float32 HxWx3, 0..255)."""
    src = cover
    if style == "list":
        src = ImageOps.mirror(cover)
    small = src.resize((12, 16), Image.BILINEAR).filter(ImageFilter.GaussianBlur(1.2))
    big = np.asarray(small.resize((W, H), Image.BICUBIC)).astype(np.float32) / 255
    lum = big.mean(2, keepdims=True)
    big = np.clip(lum + (big - lum) * 1.6, 0, 1)                  # more colour
    big = big ** 1.35                                               # dark, with bright blobs
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    if style == "browse":   # brightest under the cover stack, fades to the right
        v = np.exp(-(((xx - 60) / 150) ** 2 + ((yy - 150) / 190) ** 2))
        gain = 1.7
    elif style == "list":   # glow pools bottom-left under the track list
        v = np.exp(-(((xx - 50) / 170) ** 2 + ((yy - 250) / 170) ** 2))
        gain = 2.1
    else:                   # now playing: centred on the cover
        v = np.exp(-(((xx - 120) / 170) ** 2 + ((yy - 120) / 190) ** 2))
        gain = 1.8
    out = big * v[..., None] * gain * GRID * 255
    return out.astype(np.float32)


def with_band(bg, phase, tint):
    """Slow shimmer: a soft band of light sweeps down the LED grid."""
    if phase == 0:
        return bg
    yc = -40 + (phase - 1) * (H + 80) / (PHASES - 2)
    band = np.exp(-((YS - yc) / 22) ** 2)
    glow = (0.35 * tint + 20)[None, None, :] * GRID
    return np.minimum(bg * (1 + 1.4 * band) + band * glow, 255)


# ---------------------------------------------------------------- RGB565

BAYER = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) + 0.5) / 16
DITHER = np.tile(BAYER, (H // 4, W // 4))[..., None]


def to565(rgb):
    """float/uint8 HxWx3 -> uint16 HxW, ordered dither so the glow doesn't band."""
    f = rgb.astype(np.float32)
    r = np.clip(np.floor(f[..., 0:1] / 8 + DITHER - 0.5), 0, 31)
    g = np.clip(np.floor(f[..., 1:2] / 4 + DITHER - 0.5), 0, 63)
    b = np.clip(np.floor(f[..., 2:3] / 8 + DITHER - 0.5), 0, 31)
    return ((r.astype(np.uint16) << 11) | (g.astype(np.uint16) << 5) | b.astype(np.uint16))[..., 0]


def from565(px):
    r = ((px >> 11) & 31) * 255 // 31
    g = ((px >> 5) & 63) * 255 // 63
    b = (px & 31) * 255 // 31
    return np.stack([r, g, b], -1).astype(np.uint8)


def composite(bg, fg):
    a = np.asarray(fg).astype(np.float32) / 255
    return bg * (1 - a[..., 3:4]) + a[..., :3] * 255 * a[..., 3:4]


# ---------------------------------------------------------------- clip writer

TILE = 16


def diff_rects(prev, cur):
    """Changed area as rectangles: runs of changed 16x16 tiles per tile row,
    stacked rows with the same span merged, then trimmed to the changed pixels."""
    if prev is None:
        return [(0, 0, W, H)]
    ch = prev != cur
    tiles = ch.reshape(H // TILE, TILE, W // TILE, TILE).any((1, 3))
    spans = []   # (ty, tx0, tx1)
    for ty in range(tiles.shape[0]):
        row = list(tiles[ty]) + [False]
        tx = 0
        while tx < len(row) - 1:
            if not row[tx]:
                tx += 1
                continue
            start = tx
            while row[tx] or (tx + 1 < len(row) and row[tx + 1]):   # bridge 1-tile gaps
                tx += 1
            spans.append((ty, start, tx))
    rects = []
    for ty, x0, x1 in spans:   # merge vertically when the span repeats
        if rects and rects[-1][2] == x0 and rects[-1][3] == x1 and rects[-1][1] == ty:
            rects[-1][1] = ty + 1
        else:
            rects.append([ty, ty + 1, x0, x1])
    out = []
    for ty0, ty1, x0, x1 in rects:
        y0, y1, xa, xb = ty0 * TILE, ty1 * TILE, x0 * TILE, x1 * TILE
        sub = ch[y0:y1, xa:xb]
        rs, cs = np.where(sub.any(1))[0], np.where(sub.any(0))[0]
        out.append((xa + int(cs[0]), y0 + int(rs[0]), int(cs[-1] - cs[0] + 1), int(rs[-1] - rs[0] + 1)))
    return out


class Clip:
    def __init__(self):
        self.frames = []   # (delay, bytes)
        self.prev = None
        self.pixels = 0

    def add(self, img565, delay, prev=None, key=False):
        """Append a frame. prev overrides what is assumed to be on screen."""
        base = None if key else (prev if prev is not None else self.prev)
        rects = diff_rects(base, img565)
        out = [struct.pack("<HH", delay, len(rects))]
        for x, y, w, h in rects:
            out.append(struct.pack("<HHHH", x, y, w, h))
            out.append(img565[y:y + h, x:x + w].astype(">u2").tobytes())
            self.pixels += w * h
        self.frames.append(b"".join(out))
        self.prev = img565

    def save(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        n = len(self.frames)
        off = 8 + 4 * n
        offs = []
        for f in self.frames:
            offs.append(off)
            off += len(f)
        with open(path, "wb") as fh:
            fh.write(b"CF1\0" + struct.pack("<HH", n, 0) + struct.pack(f"<{n}I", *offs))
            for f in self.frames:
                fh.write(f)
        return off


def scene_clip(render_phase):
    """Keyframe + shimmer loop + settle frames for one steady screen."""
    imgs = [to565(render_phase(p)) for p in range(PHASES)]
    c = Clip()
    c.add(imgs[0], REST_MS, key=True)
    for k in range(1, PHASES + 1):
        delay = REST_MS if k == PHASES else SWEEP_MS
        c.add(imgs[k % PHASES], delay, prev=imgs[k - 1])
    for p in range(1, PHASES):
        c.add(imgs[0], 0, prev=imgs[p])
    return c, imgs[0]


def transition_clip(start565, frames):
    c = Clip()
    c.prev = start565
    for f in frames:
        c.add(to565(f), SLIDE_MS)
    return c


# ---------------------------------------------------------------- library

class Album:
    def __init__(self, title, artist, year):
        self.title, self.artist, self.year = title, artist, year
        self.tracks = []   # dicts: path, title, artist


def scan_library(root):
    from mutagen.easyid3 import EasyID3
    from mutagen.id3 import ID3NoHeaderError
    albums = {}
    files = sorted(p for p in Path(root).iterdir()
                   if p.is_file() and p.suffix.lower() == ".mp3" and not p.name.startswith("."))
    for p in files:
        try:
            tags = EasyID3(p)
        except (ID3NoHeaderError, Exception):
            tags = {}
        get = lambda k: (tags.get(k) or [""])[0].strip()
        title = get("title") or p.stem
        artist = get("artist") or "Unknown artist"
        album = get("album") or (f"{artist} singles" if get("artist") else "Unsorted")
        year = get("date")[:4]
        try:
            num = int(get("tracknumber").split("/")[0])
        except ValueError:
            num = 999
        a = albums.setdefault(album.lower(), Album(album, get("albumartist") or artist, year))
        a.year = a.year or year
        a.tracks.append({"path": "/" + p.name, "title": title, "artist": artist, "num": num})
    out = sorted(albums.values(), key=lambda a: a.title.lower())
    for a in out:
        a.tracks.sort(key=lambda t: (t["num"], t["title"].lower()))
    return out


DEMO = [
    ("Glass Harbor", "Juno Vale", "2019", ["Low Tide", "Lanterns", "Salt in the Air", "North Pier", "Undertow", "Gulls"]),
    ("Night Bus Home", "The Quiet Arcade", "2021", ["Route 9", "Sodium Lights", "Last Stop", "Window Seat"]),
    ("Paper Moons", "Mira Okafor", "2016", ["Origami", "Halfway Up", "Paper Moons", "Fold", "Crease", "Kite", "Static Bloom"]),
    ("Velvet Static", "Arlo & the Hum", "2023", ["Tuning", "Velvet", "Hiss", "Dial Tone", "Signal Lost"]),
    ("Second Summer", "Pale Orchard", "2018", ["Heatwave", "Cicadas", "Porch Light", "Second Summer"]),
    ("Weightless", "Kenji Hart", "2020", ["Orbit", "Drift", "Zero G", "Re-entry", "Splashdown", "Home"]),
]


def demo_library():
    out = []
    for t, ar, y, tr in DEMO:
        a = Album(t, ar, y)
        a.tracks = [{"path": f"/{t} - {s}.mp3", "title": s, "artist": ar, "num": i} for i, s in enumerate(tr)]
        out.append(a)
    return out


# ---------------------------------------------------------------- screens

BROWSE_SLOTS = {   # d (album offset from selected): x, y, size, brightness
    -2: (-70, -150, 88, 0.35),
    -1: (-34, -30, 96, 0.55),
    0: (22, 50, 150, 1.0),
    1: (-34, 198, 96, 0.55),
    2: (-70, 330, 88, 0.35),
}
LIST_COVER = (132, 16, 96)
ROW_Y0, ROW_H, ROWS_VIS = 126, 38, 5


def slot(d):
    d = max(-2.0, min(2.0, d))
    lo = math.floor(d)
    hi = min(lo + 1, 2)
    u = d - lo
    a, b = BROWSE_SLOTS[lo], BROWSE_SLOTS[hi]
    return tuple(lerp(a[i], b[i], u) for i in range(4))


class Renderer:
    def __init__(self, albums, covers):
        self.albums = albums
        self.covers = covers
        self.tints = [tint_of(c) for c in covers]
        self.theme = theme_image()
        self.theme_tint = tint_of(self.theme)
        self._bg = {}
        self._cover_cache = {}

    def bg(self, i, style):
        key = ("theme", style) if style == "browse" else (i, style)
        if key not in self._bg:
            if len(self._bg) > 12:
                self._bg.clear()
            self._bg[key] = glow_base(self.theme if style == "browse" else self.covers[i], style)
        return self._bg[key]

    def cover_img(self, i, size, bright=1.0):
        size = max(4, int(round(size)))
        b = round(bright, 2)
        key = (i, size, b)
        if key not in self._cover_cache:
            if len(self._cover_cache) > 400:
                self._cover_cache.clear()
            im = self.covers[i].resize((size, size), Image.LANCZOS)
            if b < 1:
                im = Image.fromarray((np.asarray(im).astype(np.float32) * b).astype(np.uint8))
            im = im.convert("RGBA")
            im.putalpha(rounded_mask(size, max(3, size * 0.06)))
            self._cover_cache[key] = im
        return self._cover_cache[key]

    def draw_cover(self, fg, i, x, y, s, bright=1.0, alpha=1.0, shadow=False):
        if alpha <= 0.003 or x + s < 0 or y + s < 0 or x >= W or y >= H:
            return
        L = layer()
        if shadow:
            sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(sh).rounded_rectangle([x + 4, y + 8, x + s + 4, y + s + 10], 10, fill=(0, 0, 0, 170))
            L.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
        L.alpha_composite(self.cover_img(i, s, bright), (int(round(x)), int(round(y))))
        blend_layer(fg, L, alpha)

    # --- album browser -------------------------------------------------
    def browse_fg(self, f, fade=1.0, open_u=0.0, opened=None):
        """f = continuous selected-album position. open_u > 0 morphs toward the track list."""
        fg = layer()
        n = len(self.albums)
        sel = int(round(f))
        idx = [k for k in range(n) if abs(k - f) < 2.6]
        idx.sort(key=lambda k: -abs(k - f))
        for k in idx:
            x, y, s, b = slot(k - f)
            if open_u > 0 and k == opened:
                continue
            self.draw_cover(fg, k, x - 150 * ease(open_u), y, s, b, alpha=fade * (1 - ease(open_u)),
                            shadow=abs(k - f) < 0.5)
        if open_u > 0 and opened is not None:
            x0, y0, s0, _ = slot(opened - f)
            u = ease(open_u)
            self.draw_cover(fg, opened, lerp(x0, LIST_COVER[0], u), lerp(y0, LIST_COVER[1], u),
                            lerp(s0, LIST_COVER[2], u), shadow=True)
        # text of the albums near the centre, sliding with the stack
        ta = max(0.0, 1 - 2.2 * open_u) * fade
        for k in range(n):
            d = k - f
            a = max(0.0, 1 - abs(d) / 0.45) * ta
            if a <= 0:
                continue
            self.draw_browse_text(fg, k, 218 - d * 34, a)
        # scroll bar + hints
        ui = (1 - ease(open_u)) * fade
        L = layer()
        dr = ImageDraw.Draw(L)
        dr.line([(233, 40), (233, 280)], fill=(255, 255, 255, 50), width=1)
        if n > 1:
            pos = 40 + (240 - 36) * (f / (n - 1))
            dr.rounded_rectangle([232, pos, 234, pos + 36], 1, fill=(255, 255, 255, 200))
        self.draw_hints(dr, [("●", "Open"), ("◀", "Back")])
        blend_layer(fg, L, ui)
        return fg

    def draw_browse_text(self, fg, k, y, alpha):
        a = self.albums[k]
        L = layer()
        dr = ImageDraw.Draw(L)
        lines = wrap(F_TITLE, a.title, 146, 2)
        for j, l in enumerate(lines):
            dr.text((78, y + j * 21), l, font=F_TITLE, fill=(255, 255, 255, 255))
        yy = y + len(lines) * 21 + 3
        dr.text((78, yy), ellipsize(F_SUB, a.artist, 146), font=F_SUB, fill=(200, 200, 205, 255))
        sub = f"Album • {a.year}" if a.year else f"Album • {len(a.tracks)} songs"
        dr.text((78, yy + 17), sub, font=F_SUB2, fill=(150, 150, 158, 255))
        blend_layer(fg, L, alpha)

    def draw_hints(self, dr, items):
        y = 302
        x = 226
        for glyph, label in reversed(items):
            tw = text_w(F_HINT, label)
            x -= tw
            dr.text((x, y), label, font=F_HINT, fill=(220, 220, 225, 230))
            x -= 14
            cx, cy = x + 5, y + 7
            if glyph == "●":
                dr.ellipse([cx - 4, cy - 4, cx + 4, cy + 4], outline=(220, 220, 225, 230), width=1)
                dr.ellipse([cx - 2, cy - 2, cx + 2, cy + 2], fill=(220, 220, 225, 230))
            else:
                dr.polygon([(cx + 3, cy - 4), (cx + 3, cy + 4), (cx - 4, cy)], fill=(220, 220, 225, 230))
            x -= 10

    def browse_frame(self, f, phase=0, open_u=0.0, opened=None):
        bg = self.bg(0, "browse")
        if open_u > 0:
            # swap the glow over the last two frames only: fewer full-screen frames to stream
            w = min(1.0, max(0.0, (open_u - 0.7) / 0.3))
            if w > 0:
                bg = bg * (1 - w) + self.bg(opened, "list") * w
        bg = with_band(bg, phase, self.theme_tint)
        fg = self.browse_fg(f, open_u=open_u, opened=opened)
        if open_u > 0:
            self.list_fg_into(fg, opened, 0, 0.0, open_u)
        return composite(bg, fg)

    # --- track list ----------------------------------------------------
    def list_fg_into(self, fg, i, sel, scroll, appear=1.0, cover=True):
        a = self.albums[i]
        if cover and appear >= 1.0:
            self.draw_cover(fg, i, *LIST_COVER, shadow=True)
        ta = max(0.0, (appear - 0.4) / 0.6)
        L = layer()
        dr = ImageDraw.Draw(L)
        lines = wrap(F_LTITLE, a.title, 110, 2)
        y = 24 if len(lines) == 1 else 14
        for j, l in enumerate(lines):
            dr.text((12, y + j * 20), l, font=F_LTITLE, fill=(255, 255, 255, 255))
        uy = y + len(lines) * 20 + 6
        dr.line([(12, uy), (12 + 110 * ease(appear), uy)], fill=(255, 255, 255, 220), width=1)
        dr.text((12, uy + 8), ellipsize(F_SUB, a.artist, 112), font=F_SUB, fill=(200, 200, 205, 255))
        meta = " • ".join(x for x in [a.year, f"{len(a.tracks)} songs"] if x)
        dr.text((12, uy + 25), meta, font=F_SUB2, fill=(150, 150, 158, 255))
        blend_layer(fg, L, ta)
        # rows, clipped to the list area
        R = layer()
        dr = ImageDraw.Draw(R)
        top = ROW_Y0
        hy = top + (sel - scroll) * ROW_H
        if appear >= 1.0:
            dr.rounded_rectangle([8, hy + 1, 226, hy + ROW_H - 3], 6, fill=(255, 255, 255, 26),
                                 outline=(255, 255, 255, 70), width=1)
        for r, t in enumerate(a.tracks):
            y = top + (r - scroll) * ROW_H
            if y < top - ROW_H or y > H:
                continue
            ra = min(1.0, max(0.0, (appear - 0.3 - 0.08 * (r - scroll)) / 0.4))
            if ra <= 0:
                continue
            RL = layer()
            d2 = ImageDraw.Draw(RL)
            xo = -24 * (1 - ra)
            d2.text((18 + xo, y + 5), ellipsize(F_ROW, t["title"], 196), font=F_ROW, fill=(255, 255, 255, 255))
            d2.text((18 + xo, y + 22), ellipsize(F_ROWSUB, t["artist"], 196), font=F_ROWSUB, fill=(160, 160, 168, 255))
            blend_layer(R, RL, ra)
        # clip to the list window
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).rectangle([0, top - 2, W, H], fill=255)
        R.putalpha(Image.fromarray(np.minimum(np.asarray(R.getchannel("A")), np.asarray(mask))))
        fg.alpha_composite(R)
        # scroll bar for long lists
        n = len(a.tracks)
        if n > ROWS_VIS and appear >= 1.0:
            dr = ImageDraw.Draw(fg)
            span = H - top - 8
            th = span * ROWS_VIS / n
            ty = top + (span - th) * scroll / (n - ROWS_VIS)
            dr.line([(233, top), (233, top + span)], fill=(255, 255, 255, 40))
            dr.rectangle([232, ty, 234, ty + th], fill=(255, 255, 255, 170))

    @staticmethod
    def scroll_for(n, t):
        return max(0, min(t - 2, n - ROWS_VIS)) if n > ROWS_VIS else 0

    def list_frame(self, i, sel, scroll, phase=0):
        fg = layer()
        self.list_fg_into(fg, i, sel, scroll)
        return composite(with_band(self.bg(i, "list"), phase, self.tints[i]), fg)

    # --- now playing ---------------------------------------------------
    def np_frame(self, i, t):
        a = self.albums[i]
        tr = a.tracks[t]
        fg = layer()
        self.draw_cover(fg, i, 36, 20, 168, shadow=True)
        L = layer()
        dr = ImageDraw.Draw(L)
        lines = wrap(F_NPTITLE, tr["title"], 216, 2)
        y = 200
        for l in lines:
            dr.text((120 - text_w(F_NPTITLE, l) / 2, y), l, font=F_NPTITLE, fill=(255, 255, 255, 255))
            y += 21
        s = ellipsize(F_SUB, tr["artist"], 216)
        dr.text((120 - text_w(F_SUB, s) / 2, y + 3), s, font=F_SUB, fill=(200, 200, 205, 255))
        s = ellipsize(F_SUB2, f"{a.title}  •  {t + 1} of {len(a.tracks)}", 216)
        dr.text((120 - text_w(F_SUB2, s) / 2, y + 21), s, font=F_SUB2, fill=(150, 150, 158, 255))
        fg.alpha_composite(L)
        bg = self.bg(i, "np").copy()
        bg[NP_STRIP_Y:] *= 0.55   # a little darker where the progress bar goes
        return composite(bg, fg)


# ---------------------------------------------------------------- build

SLIDE_STEPS = [0.18, 0.45, 0.72, 0.9, 1.0]   # "short slide": 5 frames, eased
OPEN_STEPS = [0.15, 0.38, 0.62, 0.85, 1.0]


def build(out_root, albums, covers, log=print):
    cf = Path(out_root) / "cf"
    if cf.exists():
        if not (cf / "lib.txt").exists():
            sys.exit(f"{cf} exists but isn't ours (no lib.txt); not touching it")
        shutil.rmtree(cf)
    cf.mkdir(parents=True)
    R = Renderer(albums, covers)
    n = len(albums)
    total = 0

    # lib.txt: the firmware's play order and screen counts
    with open(cf / "lib.txt", "w", encoding="utf-8", newline="\n") as fh:
        ntr = sum(len(a.tracks) for a in albums)
        fh.write(f"CF1\t{n}\t{ntr}\t{PHASES}\t{NP_STRIP_Y}\n")
        for a in albums:
            fh.write(f"A\t{len(a.tracks)}\t{a.title}\n")
            for t in a.tracks:
                fh.write(f"T\t{t['path']}\t{t['title']}\t{t['artist']}\n")

    browse0 = {}
    for i in range(n):
        log(f"[{i + 1}/{n}] {albums[i].title} ({len(albums[i].tracks)} tracks)")
        c, browse0[i] = scene_clip(lambda p, i=i: R.browse_frame(i, p))
        total += c.save(cf / "b" / f"{i}.cf")
    g = 0
    for i, a in enumerate(albums):
        start = browse0[i]
        if i + 1 < n:
            total += transition_clip(start, [R.browse_frame(i + u) for u in SLIDE_STEPS]).save(cf / "b" / f"{i}n.cf")
        if i > 0:
            total += transition_clip(start, [R.browse_frame(i - u) for u in SLIDE_STEPS]).save(cf / "b" / f"{i}p.cf")
        # open: browser -> list (track 0)
        open_frames = [R.browse_frame(i, open_u=u, opened=i) for u in OPEN_STEPS[:-1]]
        open_frames.append(R.list_frame(i, 0, 0))
        total += transition_clip(start, open_frames).save(cf / "a" / str(i) / "o.cf")
        nt = len(a.tracks)
        list0 = {}
        for t in range(nt):
            sc = R.scroll_for(nt, t)
            c, list0[t] = scene_clip(lambda p, t=t, sc=sc: R.list_frame(i, t, sc, p))
            total += c.save(cf / "a" / str(i) / f"t{t}.cf")
        for t in range(nt):
            sc = R.scroll_for(nt, t)
            for nb, tag in ((t + 1, "d"), (t - 1, "u")):
                if 0 <= nb < nt:
                    sc2 = R.scroll_for(nt, nb)
                    mid = R.list_frame(i, (t + nb) / 2, (sc + sc2) / 2)
                    total += transition_clip(list0[t], [mid, from565_f(list0[nb])]).save(cf / "a" / str(i) / f"{tag}{t}.cf")
            # close: list (track t) -> browser; the open animation run backwards
            close = [R.browse_frame(i, open_u=u, opened=i) for u in reversed(OPEN_STEPS[:-1])]
            close.append(from565_f(browse0[i]))
            total += transition_clip(list0[t], close).save(cf / "a" / str(i) / f"c{t}.cf")
            # now playing background
            c = Clip()
            c.add(to565(R.np_frame(i, t)), 0, key=True)
            total += c.save(cf / "n" / f"{g}.cf")
            g += 1
    log(f"wrote {total / 1e6:.1f} MB to {cf}")
    return R


def from565_f(img565):
    return from565(img565).astype(np.float32)


def load_covers(albums, photos):
    if photos:
        exts = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".heic"}
        pics = sorted(p for p in Path(photos).iterdir() if p.suffix.lower() in exts)
        if not pics:
            sys.exit(f"no photos found in {photos}")
        random.Random(42).shuffle(pics)
        return [photo_cover(pics[i % len(pics)]) for i in range(len(albums))]
    return [generated_cover(a.title + a.artist) for a in albums]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("card", help="SD card root (MP3s are read from here, /cf is written here)")
    ap.add_argument("--photos", help="folder of photos to use as album covers")
    ap.add_argument("--demo", action="store_true", help="use a made-up library instead of the MP3s")
    args = ap.parse_args()
    albums = demo_library() if args.demo else scan_library(args.card)
    if not albums:
        sys.exit("no MP3s found in the card root")
    build(args.card, albums, load_covers(albums, args.photos))


if __name__ == "__main__":
    main()
