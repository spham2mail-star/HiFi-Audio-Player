// Maroon "engraved print" UI for the HiFi Audio Player (2.0" ST7789, 240x320 portrait).
// Cross-stitch splash, then a dotted maroon sky with cream engraved type, two-tone
// engraved animal covers and a small landscape strip with a rider. The stick moves a
// highlight and a press uses it.
//
// Everything is drawn live, 64 rows at a time, into one small off-screen band (30 KB), so
// the whole screen can animate without a full frame buffer.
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
#include "west_assets.h"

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
  {&HORSE, GALLOP, SUN, {255, 225, 200}, {250, 170, 150}, {30, 0, 10}, {10, 0, 0}},           // 6 red dusk (light sky so the horse reads)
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

// ---------------- maroon print palette ----------------
uint16_t SKY, SKY_DOT, PAPER, INKC;

void initWest() {
  SKY = rgb(72, 10, 18);       // deep maroon, pushed darker (the IPS panel shows colours lighter)
  SKY_DOT = rgb(102, 34, 42);  // the fine dot screen on the sky
  PAPER = rgb(238, 224, 196);  // cream
  INKC = rgb(64, 8, 16);       // ink on the cream
}

// Turns the colour cover into a two-tone engraving: dark areas become solid ink, mid tones
// become horizontal engraved lines, light areas stay paper.
void engraveRect(Band &c, int x, int y, int w, int h) {
  static const uint8_t THR[3] = {72, 150, 222};
  int x0 = max(x, c.cx0), x1 = min(x + w, c.cx1);
  int y0 = max(y, c.top()), y1 = min(y + h, c.bottom());
  for (int yy = y0; yy < y1; yy++) {
    uint16_t *p = c.buf + (yy - c.oy) * W;
    int base = THR[(yy - y) % 3];
    for (int xx = x0; xx < x1; xx++) {
      int r, g, b;
      split(p[xx], r, g, b);
      int l = (r * 77 + g * 150 + b * 29) >> 8;
      int th = base + ((((xx - x) * 7 + (yy - y) * 3) >> 1) % 5 - 2) * 4;  // slight wobble, like a burin
      p[xx] = l < th ? INKC : PAPER;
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
  engraveRect(c, x, y, s, s);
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

// ---------------- cross-stitch (splash) ----------------
uint16_t RED_A, RED_B, THREAD, THREAD_SOFT;

void initStitch() {
  RED_A = rgb(72, 10, 18);  // deep maroon, darker
  RED_B = rgb(64, 8, 15);  // weave: alternate pixels a shade darker
  THREAD = rgb(238, 224, 196);
  THREAD_SOFT = rgb(190, 150, 140);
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

// ---------------- maroon print pieces ----------------
// Sky: maroon with a fine dot screen.
void drawSky(Band &c) {
  for (int y = c.top(); y < c.bottom(); y++) {
    uint16_t *p = c.buf + (y - c.oy) * W;
    for (int x = 0; x < W; x++) p[x] = SKY;
    if (y % 3 == 0)
      for (int x = (y / 3) & 1 ? 1 : 0; x < W; x += 3) p[x] = SKY_DOT;
  }
}

// Battery, always shown top right. With no reading (USB only) it shows a little bolt.
void battery(Band &c, int x, int y, uint16_t col) {
  c.drawRect(x, y, 18, 9, col);
  c.fillRect(x + 18, y + 3, 2, 3, col);
  if (batteryPct >= 0) {
    bool low = batteryPct <= 20;
    if (!low || (millis() / 500) % 2) c.fillRect(x + 2, y + 2, max(1, 14 * batteryPct / 100), 5, col);
  } else {
    c.drawLine(x + 10, y + 1, x + 7, y + 4, col);
    c.drawLine(x + 7, y + 4, x + 11, y + 4, col);
    c.drawLine(x + 11, y + 4, x + 8, y + 7, col);
  }
}

// Title left, small italic note + battery right, engraved rule(s) underneath.
void header(Band &c, const GFXfont *f, int base, const String &title, const String &right, int ruleY, bool twoRules, int titleX = 10) {
  if (!c.touches(0, ruleY + 3)) return;
  text(c, f, titleX, base, title, PAPER);
  battery(c, W - 28, base - 12, PAPER);
  textR(c, &SerifI11, W - 36, base - 2, right, PAPER);
  c.fillRect(8, ruleY, W - 16, 1, PAPER);
  if (twoRules) c.fillRect(8, ruleY + 2, W - 16, 1, PAPER);
}

// The engraved landscape strip with the rider crossing it.
const int LAND_Y = H - 48;
void drawLand(Band &c, uint32_t t) {
  if (!c.touches(LAND_Y, 48)) return;
  for (int r = max(0, c.top() - LAND_Y); r < LAND.h && LAND_Y + r < c.bottom(); r++) {
    uint16_t *p = c.buf + (LAND_Y + r - c.oy) * W;
    for (int x = 0; x < LAND.w; x++)
      if (maskBit(LAND, x, r)) p[x] = PAPER;
  }
  // rider: horse from the pixel chart plus a few pixels of cowboy
  int span = W + 60, x = (int)((t / 70) % span) - 40, y = LAND_Y + 40 - HORSE.h;
  int f = (t / 90) % HORSE.frames;
  for (int sy = 0; sy < HORSE.h; sy++)
    for (int sx = 0; sx < HORSE.w; sx++)
      if (spriteBit(HORSE, f, sx, sy)) c.drawPixel(x + sx, y + sy, INKC);
  int bob = (f / 2) % 2;
  c.fillRect(x + 12, y - 7 + bob, 4, 9, INKC);   // body
  c.fillRect(x + 12, y - 10 + bob, 4, 3, INKC);  // head
  c.fillRect(x + 10, y - 11 + bob, 8, 1, INKC);  // hat brim
  c.fillRect(x + 12, y - 13 + bob, 4, 2, INKC);  // hat crown
}

// ---------------- state ----------------
enum Mode { BOOT, LIBRARY, PLAYING };
Mode mode = BOOT;
uint32_t modeStart = 0;
int sel = 0;    // highlighted song in the Library
int focus = 1;  // highlighted button on Now Playing: 0 prev, 1 play, 2 next, 3 back, 4 vol-, 5 vol+
float scrollY = 0, scrollTarget = 0;
bool trackLoaded = false;

const int LIST_TOP = 40, LIST_BOT = LAND_Y - 2, ROW = 44;

// ---------------- screens ----------------
// Splash: maroon cloth, the vine stitches itself in, then the name and the small print.
// Everything is fully shown by BOOT_SHOWN, then it holds for 3 s so it can be read.
const uint32_t BOOT_SHOWN = 2400, BOOT_MS = BOOT_SHOWN + 3000;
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

void framedCover(Band &c, int x, int y, int s, int style, uint32_t t, bool animate) {
  drawCover(c, x, y, s, style, t, animate);
  c.drawRect(x, y, s, s, INKC);
}

void nowBars(Band &c, int x, int y, uint32_t t, uint16_t col) {  // three little bars
  for (int k = 0; k < 3; k++) {
    int h = playing ? 3 + (int)(4 * (1 + sinf(t * 0.012f + k * 1.9f))) : 3;
    c.fillRect(x + k * 4, y - h, 2, h, col);
  }
}

void drawLibrary(Band &c, uint32_t t) {
  drawSky(c);
  int n = tracks.size();
  header(c, &RyeHead18, 26, "Library", String(n) + " songs", 33, true);
  c.clip(0, LIST_TOP, W, LIST_BOT);
  for (int i = 0; i < n; i++) {
    int y = LIST_TOP + 2 + i * ROW - (int)scrollY;
    if (!c.touches(y, ROW) || y > LIST_BOT || y + ROW < LIST_TOP) continue;
    bool s = (i == sel);
    uint16_t fg = s ? INKC : PAPER;
    if (s) {
      c.fillRect(6, y, W - 12, ROW - 3, PAPER);
      c.drawRect(8, y + 2, W - 16, ROW - 7, INKC);
      c.fillTriangle(W - 16, y + 15, W - 16, y + 25, W - 11, y + 20, INKC);
    }
    framedCover(c, 13, y + 5, 31, tracks[i].style, t, s);
    int tx = 52, tw = W - 52 - 30;
    text(c, &SerifB14, tx, y + 18, fit(&SerifB14, tracks[i].title, tw), fg);
    String meta = tracks[i].artist + (tracks[i].album.length() ? " ` " + tracks[i].album : "");
    text(c, &SerifR11, tx, y + 33, fit(&SerifR11, meta, tw), fg);
    if (i == currentTrack() && trackLoaded) nowBars(c, W - 32, y + 24, t, fg);
  }
  c.noClip();
  if (n * ROW > LIST_BOT - LIST_TOP) {  // thin scroll mark on the right edge
    int span = LIST_BOT - LIST_TOP - 6, total = max(1, n * ROW - (LIST_BOT - LIST_TOP));
    int th = max(8, span * (LIST_BOT - LIST_TOP) / (n * ROW)), y0 = LIST_TOP + 3 + (int)((span - th) * scrollY / total);
    c.fillRect(W - 3, y0, 2, th, PAPER);
  }
  if (n == 0) textC(c, &SerifI11, W / 2, 150, "No MP3s on the card", PAPER);
  drawLand(c, t);
}

// Now Playing buttons, in focus order (Back sits in the header)
struct Btn { int16_t x, y, w, h; };
const Btn BTN[6] = {{24, 240, 58, 28}, {91, 240, 58, 28}, {158, 240, 58, 28},
                    {6, 6, 54, 22}, {40, 280, 26, 26}, {174, 280, 26, 26}};

void drawButton(Band &c, int i) {
  const Btn &b = BTN[i];
  if (!c.touches(b.y, b.h)) return;
  bool f = (i == focus);
  uint16_t fg = f ? INKC : PAPER;
  if (f) {
    c.fillRect(b.x, b.y, b.w, b.h, PAPER);
    c.drawRect(b.x + 2, b.y + 2, b.w - 4, b.h - 4, INKC);
  } else c.drawRect(b.x, b.y, b.w, b.h, PAPER);
  int cx = b.x + b.w / 2, cy = b.y + b.h / 2;
  switch (i) {
    case 0: c.fillRect(cx - 8, cy - 5, 2, 11, fg); c.fillTriangle(cx + 6, cy - 6, cx + 6, cy + 6, cx - 5, cy, fg); break;
    case 1:
      if (playing) { c.fillRect(cx - 5, cy - 6, 4, 13, fg); c.fillRect(cx + 2, cy - 6, 4, 13, fg); }
      else c.fillTriangle(cx - 4, cy - 7, cx - 4, cy + 7, cx + 7, cy, fg);
      break;
    case 2: c.fillRect(cx + 7, cy - 5, 2, 11, fg); c.fillTriangle(cx - 5, cy - 6, cx - 5, cy + 6, cx + 6, cy, fg); break;
    case 3:
      c.fillTriangle(b.x + 7, cy, b.x + 11, cy - 4, b.x + 11, cy + 4, fg);
      text(c, &SerifB14, b.x + 15, cy + 5, "Back", fg);
      break;
    case 4: c.fillRect(cx - 5, cy, 11, 2, fg); break;
    case 5: c.fillRect(cx - 5, cy, 11, 2, fg); c.fillRect(cx - 1, cy - 5, 2, 11, fg); break;
  }
}

void drawPlaying(Band &c, uint32_t t) {
  drawSky(c);
  int i = currentTrack();
  if (i < 0 || i >= (int)tracks.size()) return;
  const Track &tr = tracks[i];
  header(c, &RyeHead15, 22, playing ? "Now Playing" : "Paused", String(i + 1) + "/" + String(tracks.size()), 32, false, 68);
  drawButton(c, 3);  // Back, top left
  const int cs = 120, covX = (W - cs) / 2, covY = 40;
  if (c.touches(covY - 3, cs + 6)) {
    c.drawRect(covX - 3, covY - 3, cs + 6, cs + 6, PAPER);  // engraved double frame
    framedCover(c, covX, covY, cs, tr.style, t, playing);
  }
  int tw = textWidth(&SerifB17, tr.title);
  c.clip(10, 164, W - 10, 190);
  if (tw <= W - 24) textC(c, &SerifB17, W / 2, 182, tr.title, PAPER);
  else {  // long titles glide across
    int loop = tw + 40, off = (int)((t / 35) % loop);
    text(c, &SerifB17, 12 - off, 182, tr.title, PAPER);
    text(c, &SerifB17, 12 - off + loop, 182, tr.title, PAPER);
  }
  c.noClip();
  textC(c, &SerifR12, W / 2, 199, fit(&SerifR12, tr.artist, W - 24), PAPER);
  String m = tr.album + (tr.year.length() ? " ` " + tr.year : "");
  textC(c, &SerifI11, W / 2, 214, fit(&SerifI11, m, W - 24), PAPER);
  // progress
  if (c.touches(220, 12)) {
    float p = clampf(playProgress, 0, 1);
    int x0 = 20, len = W - 40, kx = x0 + (int)(len * p);
    c.fillRect(x0, 226, len, 1, PAPER);
    c.fillRect(x0, 225, kx - x0, 3, PAPER);
    c.fillCircle(kx, 226, 4, PAPER);
  }
  for (int k = 0; k < 6; k++) if (k != 3) drawButton(c, k);
  // volume level between - and +
  if (c.touches(280, 26)) {
    int lv = (int)(volume * 8 / VOLUME_MAX + 0.5f);
    for (int k = 0; k < 8; k++) {
      int h = 4 + k * 2, x = 88 + k * 8, yb = 300;
      if (k < lv) c.fillRect(x, yb - h, 5, h, PAPER);
      else c.drawRect(x, yb - h, 5, h, PAPER);
    }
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
  initWest();
  initStitch();
  mode = BOOT;
  modeStart = millis();
  return true;
}

// Stick moves the highlight, press uses it.
void update(Dir d, Click c) {
  int n = tracks.size();
  if (mode == BOOT) {
    uint32_t t = millis() - modeStart;
    if (t > BOOT_MS || (c != NO_CLICK && t > BOOT_SHOWN)) mode = LIBRARY;
    return;
  }
  if (mode == LIBRARY) {
    if (d == UP && sel > 0) sel--;
    if (d == DOWN && sel + 1 < n) sel++;
    if (c == SHORT_CLICK && n) {
      if (!(trackLoaded && sel == currentTrack())) playIndex(sel);  // the playing song just opens Now Playing
      trackLoaded = true;
      focus = 1;
      mode = PLAYING;
    }
  } else {
    // button layout: Back (3) top left / prev 0, play 1, next 2 / vol- 4, vol+ 5
    static const int8_t L[6] = {0, 0, 1, 3, 4, 4}, R[6] = {1, 2, 2, 3, 5, 5};
    static const int8_t U[6] = {3, 3, 3, 3, 0, 2}, D[6] = {4, 4, 5, 1, 4, 5};
    if (d == LEFT) focus = L[focus];
    if (d == RIGHT) focus = R[focus];
    if (d == UP) focus = U[focus];
    if (d == DOWN) focus = D[focus];
    if (c == SHORT_CLICK) {
      switch (focus) {
        case 0: skip(-1); break;
        case 1: setPaused(playing); break;
        case 2: skip(+1); break;
        case 3: sel = currentTrack(); mode = LIBRARY; break;
        case 4: changeVolume(-VOLUME_STEP); break;
        case 5: changeVolume(+VOLUME_STEP); break;
      }
    }
    if (c == LONG_CLICK) {  // shortcut back to the list, music keeps playing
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
  // the list only scrolls when the highlight reaches its top or bottom edge
  float view = LIST_BOT - LIST_TOP - 4;
  if (sel * ROW < scrollTarget) scrollTarget = sel * ROW;
  if (sel * ROW + ROW > scrollTarget + view) scrollTarget = sel * ROW + ROW - view;
  float maxS = max(0.0f, (float)tracks.size() * ROW - view);
  scrollTarget = clampf(scrollTarget, 0, maxS);
  scrollY += (scrollTarget - scrollY) * 0.45f;
  if (fabsf(scrollTarget - scrollY) < 0.5f) scrollY = scrollTarget;
  render();
}

// ---------------- song info ----------------
// The 7 songs on the card: fixes title/artist/album and picks a cover. A file matches when its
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
