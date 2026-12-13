// Y2K console-style UI for the Mini MP3 player (2.0" ST7789, 240x320 portrait).
//
// Everything is drawn live, 64 rows at a time, into one small off-screen band (30 KB), so
// the whole screen can animate without a full frame buffer. The band supports alpha
// blending, which gives the glassy panels, glows and light ribbons.
//
// The sketch provides, before including this file:
//   tracks (vector<Track> with path/title/artist/album/year/style), playing, playProgress,
//   volume, VOLUME_MAX, VOLUME_STEP, volumeShownUntil, batteryPct, Dir, Click,
//   playIndex(), setPaused(), changeVolume(), skip(), currentTrack(), audioLevel(),
//   and y2kPush(y, pixels, w, h) to send a band to the screen.
#pragma once
#include <math.h>
#include "y2k_assets.h"
#include "stitch_assets.h"
#include "glass_assets.h"

namespace y2k {

const int W = 240, H = 320, BAND = 64;

// ---------------- colour helpers ----------------
static inline uint16_t rgb(int r, int g, int b) {
  r = r < 0 ? 0 : r > 255 ? 255 : r;
  g = g < 0 ? 0 : g > 255 ? 255 : g;
  b = b < 0 ? 0 : b > 255 ? 255 : b;
  return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3);
}
static inline void split(uint16_t c, int &r, int &g, int &b) {
  r = (c >> 11) << 3; g = ((c >> 5) & 63) << 2; b = (c & 31) << 3;
  r |= r >> 5; g |= g >> 6; b |= b >> 5;
}
// a = 0..255 (amount of `top`)
static inline uint16_t mix(uint16_t base, uint16_t top, int a) {
  if (a <= 0) return base;
  if (a >= 255) return top;
  int r1, g1, b1, r2, g2, b2;
  split(base, r1, g1, b1);
  split(top, r2, g2, b2);
  return rgb(r1 + ((r2 - r1) * a >> 8), g1 + ((g2 - g1) * a >> 8), b1 + ((b2 - b1) * a >> 8));
}
static inline uint16_t lerpc(uint16_t a, uint16_t b, float t) { return mix(a, b, (int)(t * 255)); }
static inline float clampf(float v, float a, float b) { return v < a ? a : v > b ? b : v; }

// ---------------- the band canvas ----------------
// A 240 x 64 strip of the screen. Drawing uses screen coordinates; anything outside
// the strip (or the clip rectangle) is skipped.
class Band : public Adafruit_GFX {
 public:
  uint16_t *buf = nullptr;
  int oy = 0;
  int cx0 = 0, cy0 = 0, cx1 = W, cy1 = H;  // clip rectangle, exclusive end

  Band() : Adafruit_GFX(W, H) { buf = (uint16_t *)malloc(W * BAND * 2); }
  bool ok() const { return buf != nullptr; }
  void clip(int x0, int y0, int x1, int y1) { cx0 = x0; cy0 = y0; cx1 = x1; cy1 = y1; }
  void noClip() { clip(0, 0, W, H); }
  int top() const { return max(oy, cy0); }
  int bottom() const { return min(oy + BAND, cy1); }  // exclusive

  inline uint16_t *at(int x, int y) {
    if (x < cx0 || x >= cx1 || y < cy0 || y >= cy1) return nullptr;
    y -= oy;
    if (y < 0 || y >= BAND) return nullptr;
    return buf + y * W + x;
  }
  void drawPixel(int16_t x, int16_t y, uint16_t c) override {
    uint16_t *p = at(x, y);
    if (p) *p = c;
  }
  void drawFastHLine(int16_t x, int16_t y, int16_t w, uint16_t c) override { fillRect(x, y, w, 1, c); }
  void drawFastVLine(int16_t x, int16_t y, int16_t h, uint16_t c) override { fillRect(x, y, 1, h, c); }
  void fillRect(int16_t x, int16_t y, int16_t w, int16_t h, uint16_t c) override {
    int x0 = max((int)x, cx0), x1 = min(x + w, cx1);
    int y0 = max((int)y, top()), y1 = min(y + h, bottom());
    for (int yy = y0; yy < y1; yy++) {
      uint16_t *p = buf + (yy - oy) * W;
      for (int xx = x0; xx < x1; xx++) p[xx] = c;
    }
  }
  void fillScreen(uint16_t c) override { fillRect(0, 0, W, H, c); }

  void blend(int x, int y, uint16_t c, int a) {
    uint16_t *p = at(x, y);
    if (p) *p = mix(*p, c, a);
  }
  void blendRect(int x, int y, int w, int h, uint16_t c, int a) {
    int x0 = max(x, cx0), x1 = min(x + w, cx1);
    int y0 = max(y, top()), y1 = min(y + h, bottom());
    for (int yy = y0; yy < y1; yy++) {
      uint16_t *p = buf + (yy - oy) * W;
      for (int xx = x0; xx < x1; xx++) p[xx] = mix(p[xx], c, a);
    }
  }
  // vertical gradient of colour with alpha a0 at the top to a1 at the bottom
  void blendGrad(int x, int y, int w, int h, uint16_t c0, uint16_t c1, int a0, int a1) {
    for (int yy = max(y, top()); yy < min(y + h, bottom()); yy++) {
      float t = h > 1 ? (float)(yy - y) / (h - 1) : 0;
      blendRect(x, yy, w, 1, lerpc(c0, c1, t), a0 + (int)((a1 - a0) * t));
    }
  }
  bool touches(int y, int h) const { return y < bottom() && y + h > top(); }
};

Band *band = nullptr;

const uint16_t WHITE = 0xFFFF;

// ---------------- cover styles (one per song) ----------------
enum Deco { SUN, MOON, HEARTS, CLOUDS, FOREST_BG, BUBBLES };
enum Motion { GALLOP, HOP, LEAP };
struct Style {
  const Sprite *spr;
  Motion motion;
  Deco deco;
  uint8_t sky0[3], sky1[3], ground[3], animal[3];
};
const Style STYLES[] = {
  {&HORSE, GALLOP, SUN, {255, 120, 60}, {120, 30, 120}, {40, 10, 50}, {20, 5, 30}},           // 0 sunset
  {&RABBIT, HOP, HEARTS, {255, 170, 220}, {255, 220, 240}, {240, 120, 180}, {120, 20, 80}},  // 1 candy
  {&DEER, LEAP, MOON, {10, 20, 70}, {40, 70, 150}, {10, 15, 40}, {220, 230, 255}},           // 2 night
  {&HORSE, GALLOP, CLOUDS, {150, 200, 255}, {235, 245, 255}, {120, 170, 220}, {40, 60, 110}}, // 3 pastel
  {&RABBIT, HOP, FOREST_BG, {0, 0, 0}, {0, 0, 0}, {30, 60, 10}, {250, 250, 210}},           // 4 forest
  {&DEER, LEAP, BUBBLES, {0, 90, 110}, {0, 30, 50}, {0, 40, 55}, {170, 255, 240}},           // 5 teal
  {&HORSE, GALLOP, SUN, {255, 60, 60}, {60, 0, 20}, {30, 0, 10}, {10, 0, 0}},                // 6 red
};
const int NSTYLES = sizeof(STYLES) / sizeof(STYLES[0]);

static inline uint16_t c3(const uint8_t *v) { return rgb(v[0], v[1], v[2]); }
static inline bool spriteBit(const Sprite &s, int f, int x, int y) {
  int bpr = (s.w + 7) / 8;
  const uint8_t *b = s.bits + (size_t)f * s.h * bpr + y * bpr + x / 8;
  return pgm_read_byte(b) & (0x80 >> (x & 7));
}

// Draws sprite frame f scaled so it is dw pixels wide, bottom-left at (x, yb).
void drawSprite(Band &c, const Sprite &s, int f, int x, int yb, float scale, uint16_t col) {
  int dw = (int)(s.w * scale), dh = (int)(s.h * scale);
  int y0 = yb - dh;
  if (!c.touches(y0, dh)) return;
  for (int dy = max(0, c.top() - y0); dy < dh && y0 + dy < c.bottom(); dy++) {
    int sy = (int)(dy / scale);
    for (int dx = 0; dx < dw; dx++) {
      int sx = (int)(dx / scale);
      if (sx < s.w && sy < s.h && spriteBit(s, f, sx, sy)) c.drawPixel(x + dx, y0 + dy, col);
    }
  }
}

// Muted look: pull every cover pixel halfway to grey, soften contrast and
// add a faint warm (maroon-ish) cast so covers sit quietly on the glass.
const int MUTE_SAT = 110;     // 0..256 colour kept (256 = original)
const int MUTE_FLAT = 40;     // 0..256 pull toward mid-grey (lower contrast)
void muteRect(Band &c, int x, int y, int w, int h) {
  int x0 = max(x, c.cx0), x1 = min(x + w, c.cx1);
  int y0 = max(y, c.top()), y1 = min(y + h, c.bottom());
  for (int yy = y0; yy < y1; yy++) {
    uint16_t *p = c.buf + (yy - c.oy) * W;
    for (int xx = x0; xx < x1; xx++) {
      int r, g, b;
      split(p[xx], r, g, b);
      int l = (r * 77 + g * 150 + b * 29) >> 8;
      r = l + ((r - l) * MUTE_SAT >> 8);
      g = l + ((g - l) * MUTE_SAT >> 8);
      b = l + ((b - l) * MUTE_SAT >> 8);
      r += (118 - r) * MUTE_FLAT >> 8;
      g += (100 - g) * MUTE_FLAT >> 8;
      b += (100 - b) * MUTE_FLAT >> 8;
      p[xx] = rgb(r, g, b);
    }
  }
}

// One animated song cover: backdrop + running animal. s = size in pixels.
void drawCover(Band &c, int x, int y, int s, int style, uint32_t t, bool animate) {
  if (!c.touches(y, s)) return;
  const Style &st = STYLES[((style % NSTYLES) + NSTYLES) % NSTYLES];
  if (!animate) t = 0;
  int sx0 = c.cx0, sy0 = c.cy0, sx1 = c.cx1, sy1 = c.cy1;
  c.clip(max(x, sx0), max(y, sy0), min(x + s, sx1), min(y + s, sy1));
  int groundY = y + s * 80 / 100;
  // sky
  if (st.deco == FOREST_BG) {
    for (int yy = max(y, c.top()); yy < min(y + s, c.bottom()); yy++) {
      int fy = (yy - y) * FOREST_H / s;
      for (int xx = x; xx < x + s; xx++) {
        int fx = (((xx - x) * FOREST_W / s) + (int)(t / 120)) % FOREST_W;  // slow pan
        c.drawPixel(xx, yy, pgm_read_word(FOREST + fy * FOREST_W + fx));
      }
    }
  } else {
    for (int yy = max(y, c.top()); yy < min(groundY, c.bottom()); yy++)
      c.fillRect(x, yy, s, 1, lerpc(c3(st.sky0), c3(st.sky1), (float)(yy - y) / (groundY - y)));
  }
  // decoration
  float u = s / 100.0f;
  switch (st.deco) {
    case SUN: {
      int cx = x + s * 70 / 100, cy = y + s * 42 / 100, r = (int)(18 * u);
      c.fillCircle(cx, cy, r, rgb(255, 230, 150));
      for (int k = 0; k < 4; k++) c.fillRect(cx - r, cy + r / 3 + k * r / 4, 2 * r, max(1, r / 10), c3(st.sky1));  // retro sun stripes
      break;
    }
    case MOON: {
      c.fillCircle(x + s * 75 / 100, y + s * 22 / 100, (int)(11 * u), rgb(250, 245, 220));
      c.fillCircle(x + s * 71 / 100, y + s * 19 / 100, (int)(10 * u), c3(st.sky0));
      for (int k = 0; k < 14; k++) {
        int sx = x + (k * 37 + 11) % s, sy = y + (k * 23 + 7) % (s * 60 / 100);
        if (((t / 200) + k) % 5) c.drawPixel(sx, sy, WHITE);
      }
      break;
    }
    case HEARTS:
      for (int k = 0; k < 5; k++) {
        int hx = x + (k * 29 + 9) % s, hy = y + s * 60 / 100 - (int)((t / 30 + k * 40) % (s * 60 / 100));
        int r = max(1, (int)(2.5f * u));
        c.fillCircle(hx - r, hy, r, rgb(255, 90, 160));
        c.fillCircle(hx + r, hy, r, rgb(255, 90, 160));
        c.fillTriangle(hx - 2 * r, hy, hx + 2 * r, hy, hx, hy + 2 * r + 1, rgb(255, 90, 160));
      }
      break;
    case CLOUDS:
      for (int k = 0; k < 3; k++) {
        int cw = (int)(26 * u), cx = x + s - (int)((t / 40 + k * s / 3) % (s + cw)) , cy = y + (12 + k * 16) * s / 100;
        c.fillRoundRect(cx, cy, cw, (int)(8 * u) + 1, (int)(4 * u), WHITE);
      }
      break;
    case BUBBLES:
      for (int k = 0; k < 8; k++) {
        int bx = x + (k * 31 + 5) % s, by = y + groundY - y - (int)((t / 25 + k * 23) % (groundY - y));
        c.drawCircle(bx, by, max(1, (int)((1 + k % 3) * u)), rgb(160, 255, 240));
      }
      break;
    case FOREST_BG:
      break;
  }
  // ground with scrolling stripes (speed sells the motion)
  if (st.deco != FOREST_BG) {
    for (int yy = max(groundY, c.top()); yy < min(y + s, c.bottom()); yy++) c.fillRect(x, yy, s, 1, c3(st.ground));
    c.fillRect(x, groundY, s, 1, mix(c3(st.ground), WHITE, 90));
  }
  int period = max(6, (int)(18 * u)), off = (int)(t / 12) % period;
  for (int k = -1; k < s / period + 2; k++) {
    int gx = x + k * period - off;
    for (int r = 0; r < 3; r++) {
      int gy = groundY + 3 + r * (s - (groundY - y)) / 4;
      c.blendRect(gx - r * 2, gy, period / 2, 1, WHITE, 50 - r * 12);
    }
  }
  // the animal
  const Sprite &sp = *st.spr;
  float sc;
  int frame = 0, ax, ab = groundY + 1;
  switch (st.motion) {
    case GALLOP:
      sc = s * 0.80f / sp.w;
      frame = (t / 80) % sp.frames;
      ax = x + (s - (int)(sp.w * sc)) / 2;
      break;
    case HOP: {
      sc = s * 0.42f / sp.w;
      frame = (t / 140) % sp.frames;
      float ph = (t % 840) / 840.0f;
      ab -= (int)(fabsf(sinf(ph * 3.14159f)) * s * 0.10f);
      ax = x + (s - (int)(sp.w * sc)) / 2;
      break;
    }
    default: {  // LEAP: one frame bobbing on an arc
      sc = s * 0.74f / sp.h;
      float ph = (t % 1600) / 1600.0f;
      ab = y + s * 92 / 100 - (int)(sinf(ph * 3.14159f) * s * 0.08f);
      ax = x + (s - (int)(sp.w * sc)) / 2;
    }
  }
  // soft shadow, then the animal with a one-pixel dark outline offset
  c.blendRect(ax + (int)(sp.w * sc) / 6, groundY + 1, (int)(sp.w * sc) * 2 / 3, max(1, s / 40), rgb(0, 0, 0), 90);
  drawSprite(c, sp, frame, ax + 1, ab + 1, sc, mix(c3(st.animal), rgb(0, 0, 0), 140));
  drawSprite(c, sp, frame, ax, ab, sc, c3(st.animal));
  muteRect(c, x, y, s, s);
  c.clip(sx0, sy0, sx1, sy1);
}

// ---------------- text ----------------
int textWidth(const GFXfont *f, const String &s) {
  int16_t x1, y1;
  uint16_t w, h;
  band->setFont(f);
  band->setTextSize(1);
  band->getTextBounds(s.c_str(), 0, 100, &x1, &y1, &w, &h);
  return w + x1;
}

String fit(const GFXfont *f, const String &s, int maxW) {
  if (textWidth(f, s) <= maxW) return s;
  String t = s;
  while (t.length() > 1 && textWidth(f, t + "...") > maxW) t.remove(t.length() - 1);
  return t + "...";
}

void text(Band &c, const GFXfont *f, int x, int y, const String &s, uint16_t col) {
  c.setFont(f);
  c.setTextSize(1);
  c.setTextColor(col);
  c.setCursor(x, y);
  c.print(s);
}
void textC(Band &c, const GFXfont *f, int cx, int y, const String &s, uint16_t col) {
  text(c, f, cx - textWidth(f, s) / 2, y, s, col);
}
void textR(Band &c, const GFXfont *f, int rx, int y, const String &s, uint16_t col) {
  text(c, f, rx - textWidth(f, s), y, s, col);
}

// ---------------- maroon frosted glass ----------------
uint16_t INK, INK_SOFT, INK_DIM, ROSE_GLOW, SHADOW;

void initGlass() {
  INK = rgb(255, 244, 240);
  INK_SOFT = rgb(235, 200, 200);
  INK_DIM = rgb(190, 140, 145);
  ROSE_GLOW = rgb(255, 190, 195);
  SHADOW = rgb(10, 0, 4);
}

void drawBackground(Band &c) {
  for (int y = c.top(); y < c.bottom(); y++) memcpy(c.buf + (y - c.oy) * W, GLASS_BG + y * W, W * 2);
}

// Inset of a rounded corner at row dy (0 = top edge) for radius r.
static inline int cornerInset(int dy, int h, int r) {
  int d = dy < r ? r - dy : (dy >= h - r ? dy - (h - r - 1) : 0);
  if (!d) return 0;
  return r - (int)sqrtf((float)(r * r - (d - 0.5f) * (d - 0.5f)));
}

// Fills a rounded rectangle, blending colour col at alpha a (vertical gradient a -> a2).
void blendRound(Band &c, int x, int y, int w, int h, int r, uint16_t col, int a, int a2) {
  for (int yy = max(y, c.top()); yy < min(y + h, c.bottom()); yy++) {
    int in = cornerInset(yy - y, h, r);
    int al = a + (a2 - a) * (yy - y) / max(1, h - 1);
    c.blendRect(x + in, yy, w - 2 * in, 1, col, al);
  }
}

// Outline of a rounded rectangle, brighter along the top like light catching glass.
void edgeRound(Band &c, int x, int y, int w, int h, int r, uint16_t col, int aTop, int aBot) {
  for (int yy = max(y, c.top()); yy < min(y + h, c.bottom()); yy++) {
    int dy = yy - y, in = cornerInset(dy, h, r);
    int al = aTop + (aBot - aTop) * dy / max(1, h - 1);
    if (dy == 0 || dy == h - 1) { c.blendRect(x + in, yy, w - 2 * in, 1, col, al); continue; }
    int inPrev = cornerInset(dy - 1, h, r), inNext = cornerInset(dy + 1, h, r);
    int span = max(1, max(inPrev, inNext) - in);  // the curve's steps
    c.blendRect(x + in, yy, span, 1, col, al);
    c.blendRect(x + w - in - span, yy, span, 1, col, al);
  }
}

// A frosted panel: soft shadow, milky fill, bright top edge.
void panel(Band &c, int x, int y, int w, int h, int r = 14, int fill = 34) {
  if (!c.touches(y - 2, h + 8)) return;
  blendRound(c, x + 1, y + 4, w, h, r, SHADOW, 60, 30);
  blendRound(c, x, y, w, h, r, WHITE, fill + 12, fill - 8);
  blendRound(c, x + 1, y + 1, w - 2, h / 3, r, WHITE, 22, 0);  // sheen on the upper third
  edgeRound(c, x, y, w, h, r, WHITE, 140, 45);
}

// A small pill (tabs, buttons, the selected row)
void pill(Band &c, int x, int y, int w, int h, int fill, int edge) {
  blendRound(c, x, y, w, h, h / 2 < 12 ? h / 2 : 12, WHITE, fill, fill * 2 / 3);
  edgeRound(c, x, y, w, h, h / 2 < 12 ? h / 2 : 12, WHITE, edge, edge / 2);
}

void battery(Band &c, int x, int y) {
  if (batteryPct < 0) return;
  uint16_t col = batteryPct > 20 ? INK : rgb(255, 150, 120);
  c.drawRoundRect(x, y, 19, 10, 3, INK_SOFT);
  c.fillRect(x + 19, y + 3, 2, 4, INK_SOFT);
  c.fillRect(x + 2, y + 2, max(1, 15 * batteryPct / 100), 6, col);
}

// Cover with rounded corners: draw it, then paint the corners back with the panel colour
// sampled just outside, so it sits in the glass.
void roundedCover(Band &c, int x, int y, int s, int style, uint32_t t, bool animate, int r) {
  // remember the background at each corner row so the corners can be restored
  drawCover(c, x, y, s, style, t, animate);
  for (int dy = 0; dy < s; dy++) {
    int in = cornerInset(dy, s, r);
    if (!in) continue;
    for (int k = 0; k < in; k++) {
      uint16_t *l = c.at(x + k, y + dy), *rr = c.at(x + s - 1 - k, y + dy);
      uint16_t *ls = c.at(x - 1, y + dy), *rs = c.at(x + s, y + dy);
      if (l && ls) *l = *ls;
      if (rr && rs) *rr = *rs;
    }
  }
  edgeRound(c, x, y, s, s, r, WHITE, 120, 50);
}

// ---------------- cross-stitch (splash) ----------------
uint16_t RED_A, RED_B, THREAD, THREAD_SOFT;

void initStitch() {
  RED_A = rgb(200, 30, 42);
  RED_B = rgb(186, 24, 36);  // weave: alternate pixels a shade darker
  THREAD = rgb(255, 248, 244);
  THREAD_SOFT = rgb(240, 170, 170);
}

void drawFabric(Band &c) {
  for (int y = c.top(); y < c.bottom(); y++) {
    uint16_t *p = c.buf + (y - c.oy) * W;
    for (int x = c.cx0; x < c.cx1; x++) p[x] = ((x ^ y) & 1) ? RED_B : RED_A;
  }
}

static inline bool maskBit(const Mask &m, int x, int y) {
  int bpr = (m.w + 7) / 8;
  return pgm_read_byte(m.bits + y * bpr + x / 8) & (0x80 >> (x & 7));
}

// Stitched mask: each cell is a 2 x 2 patch, a bright thread pixel with softer neighbours.
// Only rows [rowFrom, rowTo) of the mask are drawn (for the stitch-in animation).
void stitchMask(Band &c, const Mask &m, int ox, int oy, int rowFrom = 0, int rowTo = 999) {
  if (!c.touches(oy, m.h * 2)) return;
  int r0 = max(rowFrom, max(0, (c.top() - oy) / 2)), r1 = min(min(rowTo, (int)m.h), (c.bottom() - oy + 1) / 2);
  for (int r = r0; r < r1; r++)
    for (int k = 0; k < m.w; k++)
      if (maskBit(m, k, r)) {
        int x = ox + k * 2, y = oy + r * 2;
        c.drawPixel(x, y, THREAD);
        c.blend(x + 1, y, THREAD_SOFT, 150);
        c.blend(x, y + 1, THREAD_SOFT, 150);
      }
}

// Plain 1-pixel mask (the small print)
void pixelMask(Band &c, const Mask &m, int ox, int oy, uint16_t col, int alpha = 255) {
  if (!c.touches(oy, m.h)) return;
  for (int r = max(0, c.top() - oy); r < m.h && oy + r < c.bottom(); r++)
    for (int k = 0; k < m.w; k++)
      if (maskBit(m, k, r)) c.blend(ox + k, oy + r, col, alpha);
}

// ---------------- state ----------------
enum Mode { BOOT, LIBRARY, PLAYING };
Mode mode = BOOT;
uint32_t modeStart = 0;
int sel = 0;
float scrollY = 0;
bool trackLoaded = false;

const int LIST_X = 8, LIST_Y = 50, LIST_W = 224, LIST_HT = 240;  // the list panel
const int LIST_TOP = LIST_Y + 6, LIST_BOT = LIST_Y + LIST_HT - 6, ROW = 46;

// ---------------- screens ----------------
// Splash: red cloth, the vine stitches itself in from the bottom, then the name from the top.
const uint32_t BOOT_MS = 3400;
void drawBoot(Band &c, uint32_t t) {
  drawFabric(c);
  int vineRows = (int)(VINE.h * clampf(t / 1300.0f, 0, 1));
  stitchMask(c, VINE, 0, 0, max(VINE.h - vineRows, 17), VINE.h);  // keep the top 34 px clear for the small print
  int tx = W - TITLE_V.w * 2 - 6, ty = 40;
  if (t > 900) stitchMask(c, TITLE_V, tx, ty, 0, (int)((t - 900) / 7));
  if (t > 1900) {
    int a = (int)clampf((t - 1900) / 500.0f * 255, 0, 255);
    pixelMask(c, TOP_A, W - TOP_A.w - 8, 10, THREAD, a);
    pixelMask(c, TOP_B, W - TOP_B.w - 8, 21, THREAD_SOFT, a);
  }
  if (t < 300) c.blendRect(0, 0, W, H, 0, 255 - (int)(t * 255 / 300));
}

void header(Band &c, const String &title, const String &right) {
  if (!c.touches(0, 46)) return;
  panel(c, 8, 8, W - 16, 34, 17, 30);
  text(c, &InterSemi13, 22, 30, title, INK);
  int rx = W - 22;
  if (batteryPct >= 0) { battery(c, rx - 21, 20); rx -= 30; }
  textR(c, &InterReg9, rx, 29, right, INK_SOFT);
}

void drawLibrary(Band &c, uint32_t t) {
  drawBackground(c);
  int n = tracks.size();
  header(c, "Library", String(n) + " songs");
  panel(c, LIST_X, LIST_Y, LIST_W, LIST_HT, 16, 26);
  c.clip(LIST_X + 2, LIST_TOP, LIST_X + LIST_W - 2, LIST_BOT);
  for (int i = 0; i < n; i++) {
    int y = LIST_TOP + i * ROW - (int)scrollY;
    if (!c.touches(y, ROW) || y > LIST_BOT || y + ROW < LIST_TOP) continue;
    bool s = (i == sel);
    if (s) {
      pill(c, LIST_X + 6, y + 2, LIST_W - 12, ROW - 4, 46, 150);
      c.blendRect(LIST_X + 16, y + ROW - 3, LIST_W - 32, 1, ROSE_GLOW, 70);  // glow under the pill
    }
    roundedCover(c, LIST_X + 12, y + 6, 34, tracks[i].style, t, s, 7);
    int tx = LIST_X + 54, tw = LIST_W - 54 - 22;
    text(c, &InterSemi13, tx, y + 21, fit(&InterSemi13, tracks[i].title, tw), s ? INK : INK_SOFT);
    String meta = tracks[i].artist + (tracks[i].album.length() ? " - " + tracks[i].album : "");
    text(c, &InterReg9, tx, y + 36, fit(&InterReg9, meta, tw), s ? INK_SOFT : INK_DIM);
    if (i == currentTrack() && trackLoaded) {  // now playing: three little bars
      for (int k = 0; k < 3; k++) {
        int h = playing ? 3 + (int)(4 * (1 + sinf(t * 0.012f + k * 1.9f))) : 3;
        c.fillRect(LIST_X + LIST_W - 18 + k * 4, y + 26 - h, 2, h, INK);
      }
    }
  }
  c.noClip();
  if (n * ROW > LIST_BOT - LIST_TOP) {  // slim scroll indicator inside the panel
    int span = LIST_BOT - LIST_TOP - 8, total = max(1, n * ROW - (LIST_BOT - LIST_TOP));
    int th = span * (LIST_BOT - LIST_TOP) / (n * ROW), y0 = LIST_TOP + 4 + (int)((span - th) * scrollY / total);
    blendRound(c, LIST_X + LIST_W - 6, y0, 3, th, 1, WHITE, 150, 150);
  }
  // hint pills
  if (c.touches(294, 26)) {
    pill(c, 8, 296, 96, 20, 30, 110);
    c.drawCircle(22, 306, 4, INK);
    c.fillCircle(22, 306, 2, INK);
    text(c, &InterMed10, 31, 310, "Play", INK);
    if (trackLoaded) {
      pill(c, 112, 296, 120, 20, 30, 110);
      c.fillTriangle(124, 302, 124, 310, 129, 306, INK);
      text(c, &InterMed10, 135, 310, "Now Playing", INK);
    }
  }
  if (n == 0) textC(c, &InterMed10, W / 2, 160, "No MP3s on the card", INK);
}

void drawPlaying(Band &c, uint32_t t) {
  drawBackground(c);
  int i = currentTrack();
  if (i < 0 || i >= (int)tracks.size()) return;
  const Track &tr = tracks[i];
  header(c, playing ? "Now Playing" : "Paused", String(i + 1) + " of " + String(tracks.size()));
  // the card: cover, title, artist
  const int cx = 12, cy = 50, cw = W - 24, ch = 196;
  panel(c, cx, cy, cw, ch, 18, 30);
  const int cs = 128, covX = (W - cs) / 2, covY = cy + 10;
  if (c.touches(covY, cs + 8)) {
    blendRound(c, covX + 2, covY + 6, cs, cs, 12, SHADOW, 90, 40);
    roundedCover(c, covX, covY, cs, tr.style, t, playing, 12);
  }
  int tw = textWidth(&InterSemi13, tr.title);
  c.clip(cx + 10, cy + 140, cx + cw - 10, cy + ch);
  if (tw <= cw - 24) textC(c, &InterSemi13, W / 2, cy + 160, tr.title, INK);
  else {  // long titles glide across
    int loop = tw + 40, off = (int)((t / 35) % loop);
    text(c, &InterSemi13, cx + 12 - off, cy + 160, tr.title, INK);
    text(c, &InterSemi13, cx + 12 - off + loop, cy + 160, tr.title, INK);
  }
  c.noClip();
  textC(c, &InterMed10, W / 2, cy + 176, fit(&InterMed10, tr.artist, cw - 24), INK_SOFT);
  String m = tr.album + (tr.year.length() ? " - " + tr.year : "");
  textC(c, &InterReg9, W / 2, cy + 190, fit(&InterReg9, m, cw - 24), INK_DIM);
  // progress
  const int py = 254;
  if (c.touches(py, 30)) {
    panel(c, 12, py, W - 24, 28, 14, 26);
    float p = clampf(playProgress, 0, 1);
    int x0 = 28, len = W - 56, kx = x0 + (int)(len * p);
    blendRound(c, x0, py + 13, len, 3, 1, WHITE, 60, 60);
    blendRound(c, x0, py + 13, max(3, kx - x0), 3, 1, WHITE, 230, 230);
    for (int k = 4; k >= 1; k--) c.fillCircle(kx, py + 14, 4 + k, mix(c.at(kx, py + 14) ? *c.at(kx, py + 14) : 0, ROSE_GLOW, 40));
    c.fillCircle(kx, py + 14, 5, INK);
  }
  // transport pills
  if (c.touches(288, 30)) {
    int y = 290;
    pill(c, 40, y, 44, 24, 26, 100);
    pill(c, 98, y, 44, 24, 46, 150);
    pill(c, 156, y, 44, 24, 26, 100);
    int m1 = 62, m2 = 120, m3 = 178, yc = y + 12;
    c.fillTriangle(m1, yc - 5, m1, yc + 5, m1 - 7, yc, INK);
    c.fillTriangle(m1 + 6, yc - 5, m1 + 6, yc + 5, m1 - 1, yc, INK);
    if (playing) { c.fillRect(m2 - 5, yc - 6, 3, 12, INK); c.fillRect(m2 + 2, yc - 6, 3, 12, INK); }
    else c.fillTriangle(m2 - 4, yc - 6, m2 - 4, yc + 6, m2 + 6, yc, INK);
    c.fillTriangle(m3 - 6, yc - 5, m3 - 6, yc + 5, m3 + 1, yc, INK);
    c.fillTriangle(m3, yc - 5, m3, yc + 5, m3 + 7, yc, INK);
  }
  // volume pop-up
  if (millis() < volumeShownUntil && c.touches(118, 50)) {
    panel(c, 30, 120, 180, 44, 16, 70);
    text(c, &InterMed10, 44, 137, "Volume", INK);
    int lv = (int)(volume * 20 / VOLUME_MAX + 0.5f);
    textR(c, &InterMed10, 196, 137, String(lv * 5) + "%", INK_SOFT);
    blendRound(c, 44, 146, 152, 4, 2, WHITE, 60, 60);
    blendRound(c, 44, 146, max(4, 152 * lv / 20), 4, 2, WHITE, 240, 240);
  }
}

// ---------------- frame loop ----------------
void render() {
  uint32_t now = millis();
  uint32_t t = now - (mode == BOOT ? modeStart : 0);
  for (int y = 0; y < H; y += BAND) {
    band->oy = y;
    band->noClip();
    if (mode == BOOT) drawBoot(*band, t);
    else if (mode == LIBRARY) drawLibrary(*band, now);
    else drawPlaying(*band, now);
    y2kPush(y, band->buf, W, BAND);
  }
}

bool begin() {
  band = new Band();
  if (!band->ok()) return false;
  band->setTextWrap(false);
  initGlass();
  initStitch();
  mode = BOOT;
  modeStart = millis();
  return true;
}

void update(Dir d, Click c) {
  int n = tracks.size();
  if (mode == BOOT) {
    if (millis() - modeStart > BOOT_MS || c != NO_CLICK) mode = LIBRARY;
    return;
  }
  if (mode == LIBRARY) {
    if (d == UP && sel > 0) sel--;
    if (d == DOWN && sel + 1 < n) sel++;
    if (c == SHORT_CLICK && n) {
      playIndex(sel);
      trackLoaded = true;
      mode = PLAYING;
    }
    if (d == RIGHT && trackLoaded) mode = PLAYING;
  } else {
    if (d == UP) changeVolume(+VOLUME_STEP);
    if (d == DOWN) changeVolume(-VOLUME_STEP);
    if (d == RIGHT) skip(+1);
    if (d == LEFT) skip(-1);
    if (c == SHORT_CLICK) setPaused(playing);
    if (c == LONG_CLICK) {  // back to the list, music keeps playing
      sel = currentTrack();
      mode = LIBRARY;
    }
  }
}

// Call every loop; redraws at about 15 fps.
void tick() {
  static uint32_t last = 0;
  if (millis() - last < 60) return;
  last = millis();
  // ease the list toward the selected row
  float target = sel * ROW - (LIST_BOT - LIST_TOP - ROW) / 2.0f;
  float maxS = max(0.0f, (float)tracks.size() * ROW - (LIST_BOT - LIST_TOP));
  target = clampf(target, 0, maxS);
  scrollY += (target - scrollY) * 0.4f;
  if (fabsf(target - scrollY) < 0.5f) scrollY = target;
  render();
}

// ---------------- song info ----------------
// stevie's 7 songs: fixes title/artist/album and picks a cover. A file matches when its
// name or ID3 title contains one of the keys; "#N" matches "track N" / "track_0N" etc.
struct Meta { const char *keys, *title, *artist, *album, *year; int style; };
const Meta SONGS[] = {
  {"sutphin|#1", "Sutphin Boulevard (Alternate Version)", "Blood Orange", "Coastal Grooves", "2011", 0},
  {"sugar|#2", "SUGAR", "BROCKHAMPTON", "GINGER", "2019", 1},
  {"hold me down|#3", "Hold Me Down", "Daniel Caesar", "Freudian", "2017", 2},
  {"brooklyn", "Brooklyn Baby", "Lana Del Rey", "Ultraviolence", "2014", 3},
  {"feeling", "The Feeling", "Steve Lacy", "Oh Yeah?", "2026", 4},
  {"nude", "Nude", "Radiohead", "In Rainbows", "2007", 5},
  {"bebe", "Bebe", "Steve Lacy", "Oh Yeah?", "2026", 6},
};
const int NSONGS = sizeof(SONGS) / sizeof(SONGS[0]);

static bool matchNumber(const String &hay, int n) {
  int from = 0;
  while (true) {
    int k = hay.indexOf("track", from);
    if (k < 0) return false;
    int j = k + 5;
    while (j < (int)hay.length() && (hay[j] == ' ' || hay[j] == '_' || hay[j] == '-' || hay[j] == '0')) j++;
    int v = 0, digits = 0;
    while (j < (int)hay.length() && isdigit((unsigned char)hay[j])) { v = v * 10 + (hay[j] - '0'); j++; digits++; }
    if (digits && v == n) return true;
    from = k + 5;
  }
}

static bool matches(const String &hay, const char *keys, bool numbers) {
  String ks(keys);
  int from = 0;
  while (from <= (int)ks.length()) {
    int bar = ks.indexOf('|', from);
    String k = ks.substring(from, bar < 0 ? ks.length() : bar);
    if (k.length()) {
      if (k[0] == '#') { if (numbers && matchNumber(hay, k.substring(1).toInt())) return true; }
      else if (!numbers && hay.indexOf(k) >= 0) return true;
    }
    if (bar < 0) break;
    from = bar + 1;
  }
  return false;
}

// Rewrites the tags of known songs and sorts the list: known songs in order, then the rest.
void applySongInfo() {
  std::vector<int> rank(tracks.size(), 1000);
  for (int pass = 0; pass < 2; pass++) {
    for (size_t i = 0; i < tracks.size(); i++) {
      if (rank[i] < 1000) continue;
      String name = tracks[i].path;
      name.toLowerCase();
      String hay = name + " " + tracks[i].title;
      hay.toLowerCase();
      for (int m = 0; m < NSONGS; m++) {
        bool taken = false;
        for (size_t j = 0; j < tracks.size(); j++) if (rank[j] == m) taken = true;
        if (taken || !matches(hay, SONGS[m].keys, pass == 1)) continue;
        rank[i] = m;
        Track &t = tracks[i];
        t.title = SONGS[m].title;
        t.artist = SONGS[m].artist;
        t.album = SONGS[m].album;
        t.year = SONGS[m].year;
        t.style = SONGS[m].style;
        break;
      }
    }
  }
  for (size_t i = 0; i < tracks.size(); i++) if (rank[i] == 1000) tracks[i].style = (int)(i % NSTYLES);
  std::vector<size_t> order(tracks.size());
  for (size_t i = 0; i < order.size(); i++) order[i] = i;
  std::stable_sort(order.begin(), order.end(), [&](size_t a, size_t b) { return rank[a] < rank[b]; });
  std::vector<Track> sorted;
  for (size_t i : order) sorted.push_back(tracks[i]);
  tracks.swap(sorted);
  for (auto &t : tracks) Serial.printf("  y2k: %s | %s | %s (cover %d)\n", t.title.c_str(), t.artist.c_str(), t.album.c_str(), t.style);
}

}  // namespace y2k
