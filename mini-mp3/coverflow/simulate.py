#!/usr/bin/env python3
r"""
Plays the rendered /cf screens the way the firmware does, with a rough model of
the ESP32's speed, and saves the result as an animated GIF. Use it to preview
the UI and to check timing before copying files to the card.

    python simulate.py E:\ preview.gif --keys "D D C D D D L U"

Keys: U D L R = joystick, C = click, H = hold click, W = wait 3 s.
"""

import argparse
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

W, H = 240, 320
SD_BPS = 1.2e6     # SD over SPI at 16-20 MHz, FAT reads in 4 KB chunks
TFT_BPS = 4.8e6    # ST7789 at 40 MHz


class ClipFile:
    def __init__(self, path):
        self.data = Path(path).read_bytes()
        assert self.data[:4] == b"CF1\0", path
        self.n = struct.unpack_from("<H", self.data, 4)[0]
        self.offs = struct.unpack_from(f"<{self.n}I", self.data, 8)

    def show(self, i, screen):
        """Draw frame i onto screen (HxW uint16). Returns (delay ms, bytes)."""
        p = self.offs[i]
        delay, nr = struct.unpack_from("<HH", self.data, p)
        p += 4
        total = 0
        for _ in range(nr):
            x, y, w, h = struct.unpack_from("<HHHH", self.data, p)
            p += 8
            px = np.frombuffer(self.data, ">u2", w * h, p).reshape(h, w)
            screen[y:y + h, x:x + w] = px
            p += w * h * 2
            total += w * h * 2 + 8
        return delay, total


def to_rgb(screen):
    r = ((screen >> 11) & 31) * 255 // 31
    g = ((screen >> 5) & 63) * 255 // 63
    b = (screen & 31) * 255 // 31
    return Image.fromarray(np.stack([r, g, b], -1).astype(np.uint8))


class Sim:
    def __init__(self, card):
        self.cf = Path(card) / "cf"
        lines = (self.cf / "lib.txt").read_text(encoding="utf-8").splitlines()
        hdr = lines[0].split("\t")
        self.phases, self.strip_y = int(hdr[3]), int(hdr[4])
        self.albums = []   # track counts
        for l in lines[1:]:
            if l.startswith("A\t"):
                self.albums.append(int(l.split("\t")[1]))
        self.screen = np.zeros((H, W), np.uint16)
        self.frames = []   # (PIL image, ms)
        self.scene = None
        self.phase = 0
        self.state = ("browse", 0, 0)

    # --- low level, mirrors the firmware --------------------------------
    def emit(self, delay, nbytes):
        cost = nbytes / SD_BPS * 1000 + nbytes / TFT_BPS * 1000
        self.frames.append((to_rgb(self.screen), max(delay, cost)))

    def clip(self, rel):
        return ClipFile(self.cf / rel)

    def enter_scene(self, rel, cold):
        self.scene = self.clip(rel)
        self.phase = 0
        self.rest = True
        if cold:
            d, b = self.scene.show(0, self.screen)
            self.emit(0, b)

    def settle(self):
        if self.phase:
            d, b = self.scene.show(self.phases + self.phase, self.screen)
            self.emit(0, b)
            self.phase = 0
        self.rest = False

    def play(self, rel):
        c = self.clip(rel)
        for i in range(c.n):
            d, b = c.show(i, self.screen)
            self.emit(d, b)

    def idle(self, ms):
        if self.rest and self.phase == 0 and self.frames:   # phase 0 rests before the next sweep
            rest = min(ms, 2200)
            im, d = self.frames[-1]
            self.frames[-1] = (im, d + rest)
            ms -= rest
            if ms <= 0:
                return
        self.rest = False
        while ms > 0:
            d, b = self.scene.show(self.phase + 1, self.screen)
            self.phase = (self.phase + 1) % self.phases
            # the frame stays up for its delay (time until the next step)
            self.emit(d, b)
            ms -= max(d, 1)

    # --- navigation -----------------------------------------------------
    def key(self, k):
        kind, a, t = self.state
        if k == "W":
            return self.idle(3000)
        if kind == "browse":
            if k == "D" and a + 1 < len(self.albums):
                self.settle(); self.play(f"b/{a}n.cf"); self.enter_scene(f"b/{a + 1}.cf", False)
                self.state = ("browse", a + 1, 0)
            elif k == "U" and a > 0:
                self.settle(); self.play(f"b/{a}p.cf"); self.enter_scene(f"b/{a - 1}.cf", False)
                self.state = ("browse", a - 1, 0)
            elif k in "CR":
                self.settle(); self.play(f"a/{a}/o.cf"); self.enter_scene(f"a/{a}/t0.cf", False)
                self.state = ("list", a, 0)
        elif kind == "list":
            n = self.albums[a]
            if k == "D" and t + 1 < n:
                self.settle(); self.play(f"a/{a}/d{t}.cf"); self.enter_scene(f"a/{a}/t{t + 1}.cf", False)
                self.state = ("list", a, t + 1)
            elif k == "U" and t > 0:
                self.settle(); self.play(f"a/{a}/u{t}.cf"); self.enter_scene(f"a/{a}/t{t - 1}.cf", False)
                self.state = ("list", a, t - 1)
            elif k in "LH":
                self.settle(); self.play(f"a/{a}/c{t}.cf"); self.enter_scene(f"b/{a}.cf", False)
                self.state = ("browse", a, 0)
            elif k in "CR":
                g = sum(self.albums[:a]) + t
                d, b = self.clip(f"n/{g}.cf").show(0, self.screen)
                self.draw_strip(0.0)
                self.emit(0, b)
                for p in (0.1, 0.2, 0.3):
                    self.draw_strip(p)
                    self.emit(1000, 0)
                self.state = ("np", a, t)
        elif kind == "np" and k in "HL":
            self.enter_scene(f"a/{a}/t{t}.cf", True)
            self.state = ("list", a, t)

    def draw_strip(self, p):
        """Stand-in for the firmware's progress strip (drawn live with GFX)."""
        img = to_rgb(self.screen)
        d = ImageDraw.Draw(img)
        y = self.strip_y + 20
        d.rounded_rectangle([20, y - 1, 220, y + 1], 1, fill=(90, 90, 100))
        d.rounded_rectangle([20, y - 1, 20 + 200 * p, y + 1], 1, fill=(255, 255, 255))
        d.ellipse([20 + 200 * p - 4, y - 4, 20 + 200 * p + 4, y + 4], fill=(255, 255, 255))
        arr = np.asarray(img).astype(np.uint16)
        self.screen[:] = ((arr[..., 0] >> 3) << 11) | ((arr[..., 1] >> 2) << 5) | (arr[..., 2] >> 3)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("card")
    ap.add_argument("gif")
    ap.add_argument("--keys", default="W D W D W U C W D D W L W")
    ap.add_argument("--scale", type=int, default=1)
    args = ap.parse_args()
    s = Sim(args.card)
    s.enter_scene("b/0.cf", True)
    for k in args.keys.split():
        s.key(k)
        s.idle(400)
    imgs, durs = [], []
    for im, ms in s.frames:
        if args.scale > 1:
            im = im.resize((W * args.scale, H * args.scale), Image.NEAREST)
        imgs.append(im)
        durs.append(max(20, int(round(ms / 10)) * 10))
    imgs[0].save(args.gif, save_all=True, append_images=imgs[1:], duration=durs, loop=0, optimize=False)
    slides = [ms for im, ms in s.frames if ms > 40 and ms < 400]
    print(f"{len(imgs)} frames, {sum(durs) / 1000:.1f} s; transition frames avg {np.mean(slides):.0f} ms" if slides else "")


if __name__ == "__main__":
    main()
