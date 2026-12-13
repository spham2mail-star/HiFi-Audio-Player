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
#include <Fonts/FreeSansBold9pt7b.h>
#include <Fonts/FreeSansBoldOblique12pt7b.h>
#include "y2k_assets.h"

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

// ---------------- palette ----------------
const uint16_t WHITE = 0xFFFF;
uint16_t C_CYAN, C_ICE, C_DIM, C_NAVY, C_DEEP, C_SHADOW;
uint16_t bgRow[H];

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
  c.clip(sx0, sy0, sx1, sy1);
}

// ---------------- text ----------------
const uint16_t KEY = 0x0841;  // marker colour for chrome text (never used elsewhere)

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

// Classic 5x7 pixel font, y = top of the text
void small(Band &c, int x, int y, const String &s, uint16_t col, int size = 1) {
  c.setFont(nullptr);
  c.setTextSize(size);
  c.setTextColor(col);
  c.setCursor(x, y);
  c.print(s);
}

// Chrome lettering: drop shadow, then a white-to-steel gradient with a dark horizon line.
void chrome(Band &c, const GFXfont *f, int x, int y, const String &s) {
  text(c, f, x + 1, y + 2, s, C_SHADOW);
  int16_t bx, by;
  uint16_t bw, bh;
  c.setFont(f);
  c.getTextBounds(s.c_str(), x, y, &bx, &by, &bw, &bh);
  text(c, f, x, y, s, KEY);
  for (int yy = max((int)by, c.top()); yy < min(by + bh, c.bottom()); yy++) {
    float t = (float)(yy - by) / max(1, bh - 1);
    uint16_t col;
    if (t < 0.45f) col = lerpc(WHITE, rgb(175, 205, 240), t / 0.45f);
    else if (t < 0.55f) col = rgb(45, 75, 140);
    else col = lerpc(rgb(90, 150, 225), rgb(225, 245, 255), (t - 0.55f) / 0.45f);
    for (int xx = bx; xx < bx + bw; xx++) {
      uint16_t *p = c.at(xx, yy);
      if (p && *p == KEY) *p = col;
    }
  }
}

// ---------------- background ----------------
struct Particle { uint8_t x0, speed, phase, size; };
Particle parts[22];

void initBackground() {
  C_CYAN = rgb(70, 210, 255);
  C_ICE = rgb(190, 225, 255);
  C_DIM = rgb(110, 140, 185);
  C_NAVY = rgb(10, 30, 75);
  C_DEEP = rgb(3, 6, 18);
  C_SHADOW = rgb(0, 8, 30);
  for (int y = 0; y < H; y++) {
    float t = (float)y / (H - 1);
    uint16_t c = t < 0.55f ? lerpc(rgb(4, 10, 32), rgb(14, 48, 110), t / 0.55f)
                           : lerpc(rgb(14, 48, 110), rgb(2, 5, 16), (t - 0.55f) / 0.45f);
    if (y & 1) c = mix(c, 0, 40);  // scanlines
    bgRow[y] = c;
  }
  for (int i = 0; i < 22; i++) parts[i] = {(uint8_t)((i * 97 + 13) % 240), (uint8_t)(6 + (i * 7) % 14),
                                            (uint8_t)((i * 53) % 255), (uint8_t)(1 + (i % 3 == 0))};
}

void drawBackground(Band &c, uint32_t t) {
  for (int y = c.top(); y < c.bottom(); y++) c.fillRect(0, y, W, 1, bgRow[y]);
  // three slow light ribbons
  for (int k = 0; k < 3; k++) {
    float base = 225 + k * 22, amp = 16 + k * 6, kx = 0.018f + k * 0.006f, w = 0.0006f + k * 0.00025f;
    for (int x = 0; x < W; x++) {
      int y = (int)(base + amp * sinf(x * kx + t * w + k * 1.7f));
      c.blend(x, y, C_CYAN, 70 - k * 15);
      c.blend(x, y + 1, C_CYAN, 25);
    }
  }
  // drifting particles
  for (auto &p : parts) {
    int y = H + 10 - (int)((t * p.speed / 1000 + p.phase * 2) % (H + 20));
    int x = p.x0 + (int)(6 * sinf(t * 0.001f + p.phase));
    int a = 120 + (int)(100 * sinf(t * 0.004f + p.phase));
    c.blend(x, y, WHITE, a);
    if (p.size > 1) {
      c.blend(x + 1, y, C_CYAN, a / 2);
      c.blend(x - 1, y, C_CYAN, a / 2);
      c.blend(x, y + 1, C_CYAN, a / 2);
      c.blend(x, y - 1, C_CYAN, a / 2);
    }
  }
}

// Glass panel with a bright top edge
void glass(Band &c, int x, int y, int w, int h, int alpha = 70) {
  c.blendGrad(x, y, w, h, rgb(60, 130, 230), rgb(10, 30, 80), alpha, alpha / 2);
  c.blendRect(x, y, w, 1, WHITE, 110);
  c.blendRect(x, y + h - 1, w, 1, C_CYAN, 90);
}

void battery(Band &c, int x, int y) {
  if (batteryPct < 0) return;
  uint16_t col = batteryPct > 20 ? C_CYAN : rgb(255, 120, 60);
  c.drawRect(x, y, 18, 9, C_ICE);
  c.fillRect(x + 18, y + 2, 2, 5, C_ICE);
  c.fillRect(x + 2, y + 2, 14 * batteryPct / 100, 5, col);
}

// ---------------- state ----------------
enum Mode { BOOT, LIBRARY, PLAYING };
Mode mode = BOOT;
uint32_t modeStart = 0;
int sel = 0;
float scrollY = 0;
bool trackLoaded = false;
float bars[20], barPeak[20];

const int HDR = 40, LIST_TOP = 44, LIST_BOT = 292, ROW = 56;

String two(int n) { return n < 10 ? "0" + String(n) : String(n); }

// ---------------- screens ----------------
void drawBoot(Band &c, uint32_t t) {
  drawBackground(c, t + 4000);
  // light streak across the middle
  float sx = -80 + t * 0.22f;
  for (int y = 150; y < 158; y++)
    for (int x = 0; x < W; x++) {
      float d = fabsf(x - sx) / 90.0f + fabsf(y - 154) / 3.5f;
      if (d < 1) c.blend(x, y, WHITE, (int)(255 * (1 - d) * (1 - d)));
    }
  if (t > 450) {
    String title = "MINI MP3";
    int tw = textWidth(&FreeSansBoldOblique12pt7b, title);
    int reveal = (int)((t - 450) * 0.45f);
    c.clip(0, 0, (W - tw) / 2 + reveal, H);
    chrome(c, &FreeSansBoldOblique12pt7b, (W - tw) / 2, 146, title);
    c.noClip();
  }
  if (t > 1100 && ((t / 300) % 2 || t > 1900)) {
    String s = "DIGITAL AUDIO SYSTEM";
    small(c, (W - 6 * s.length()) / 2, 168, s, C_ICE);
  }
  // fade in from black
  if (t < 600) c.blendRect(0, 0, W, H, 0, 255 - (int)(t * 255 / 600));
}

void drawLibrary(Band &c, uint32_t t) {
  drawBackground(c, t);
  int n = tracks.size();
  // header
  if (c.touches(0, HDR)) {
    glass(c, 0, 0, W, HDR - 2, 90);
    chrome(c, &FreeSansBoldOblique12pt7b, 10, 28, "MUSIC");
    small(c, 104, 18, two(n) + " SONGS", C_ICE);
    battery(c, 212, 15);
  }
  // list
  c.clip(0, LIST_TOP, W, LIST_BOT);
  for (int i = 0; i < n; i++) {
    int y = LIST_TOP + i * ROW - (int)scrollY;
    if (!c.touches(y, ROW) || y > LIST_BOT || y + ROW < LIST_TOP) continue;
    bool s = (i == sel);
    if (s) {
      float pulse = 0.5f + 0.5f * sinf(t * 0.006f);
      c.blendGrad(4, y + 2, W - 8, ROW - 4, rgb(80, 170, 255), rgb(20, 60, 160), 110, 50);
      uint16_t edge = lerpc(C_CYAN, WHITE, pulse);
      c.drawRoundRect(4, y + 2, W - 8, ROW - 4, 4, edge);
      c.blendRect(6, y + 3, W - 12, 1, WHITE, 120);
      int ax = 224 + (int)(2 * sinf(t * 0.01f));
      c.fillTriangle(ax, y + 22, ax, y + 34, ax + 6, y + 28, edge);
    }
    // icon in a bevelled frame
    c.fillRect(10, y + 5, 46, 46, s ? WHITE : rgb(60, 90, 140));
    drawCover(c, 11, y + 6, 44, tracks[i].style, t, s);
    if (!s) c.blendRect(11, y + 6, 44, 44, C_DEEP, 90);
    int tx = 64, tw = 150;
    text(c, &FreeSansBold9pt7b, tx, y + 21, fit(&FreeSansBold9pt7b, tracks[i].title, tw), s ? WHITE : rgb(200, 215, 240));
    small(c, tx, y + 28, fit(nullptr, tracks[i].artist, tw), s ? C_CYAN : C_DIM);
    String meta = tracks[i].album + (tracks[i].year.length() ? " - " + tracks[i].year : "");
    small(c, tx, y + 39, fit(nullptr, meta, tw), s ? C_ICE : rgb(80, 105, 150));
    if (i == currentTrack() && trackLoaded) {  // now-playing marker
      int a = playing ? 160 + (int)(95 * sinf(t * 0.01f)) : 120;
      c.blendRect(tx - 6, y + 10, 3, 34, C_CYAN, a);
    }
  }
  c.noClip();
  // scroll bar
  int span = LIST_BOT - LIST_TOP - 8, total = max(1, n * ROW - (LIST_BOT - LIST_TOP));
  if (n * ROW > LIST_BOT - LIST_TOP) {
    c.blendRect(236, LIST_TOP + 4, 2, span, WHITE, 40);
    int th = span * (LIST_BOT - LIST_TOP) / (n * ROW);
    c.fillRect(236, LIST_TOP + 4 + (int)((span - th) * scrollY / total), 2, th, C_CYAN);
  }
  // footer hints
  if (c.touches(LIST_BOT, H - LIST_BOT)) {
    c.blendRect(0, LIST_BOT + 2, W, 1, C_CYAN, 120);
    c.drawCircle(14, 306, 4, C_ICE);
    c.fillCircle(14, 306, 2, C_ICE);
    small(c, 22, 303, "PLAY", C_ICE);
    if (trackLoaded) {
      c.fillTriangle(150, 302, 150, 310, 155, 306, C_ICE);
      small(c, 160, 303, "NOW PLAYING", C_ICE);
    }
    if (n == 0) small(c, 20, 150, "NO MP3S IN THE SD CARD ROOT", C_ICE);
  }
}

void drawPlaying(Band &c, uint32_t t) {
  drawBackground(c, t);
  int i = currentTrack();
  if (i < 0 || i >= (int)tracks.size()) return;
  const Track &tr = tracks[i];
  // header
  if (c.touches(0, 24)) {
    c.blendRect(0, 0, W, 22, 0, 90);
    small(c, 8, 8, playing ? "NOW PLAYING" : "PAUSED", playing ? C_CYAN : rgb(255, 180, 80));
    small(c, 160, 8, two(i + 1) + "/" + two(tracks.size()), C_ICE);
    battery(c, 212, 7);
    c.blendRect(0, 22, W, 1, C_CYAN, 100);
  }
  // cover with glow frame
  const int cs = 140, cx = (W - cs) / 2, cy = 32;
  if (c.touches(cy - 6, cs + 12)) {
    float pulse = 0.5f + 0.5f * sinf(t * 0.004f);
    for (int k = 1; k <= 5; k++) c.blendRect(cx - k, cy - k, cs + 2 * k, cs + 2 * k, C_CYAN, (int)((26 - k * 4) * (0.6f + 0.4f * pulse)));
    c.drawRect(cx - 1, cy - 1, cs + 2, cs + 2, WHITE);
    drawCover(c, cx, cy, cs, tr.style, t, playing);
    c.blendGrad(cx, cy, cs, cs / 3, WHITE, WHITE, 45, 0);  // glossy shine
  }
  // title (scrolls when too long), artist, album
  const GFXfont *tf = &FreeSansBold9pt7b;
  int tw = textWidth(tf, tr.title);
  c.clip(10, 176, W - 10, 206);
  if (tw <= W - 20) chrome(c, tf, (W - tw) / 2, 196, tr.title);
  else {
    int loop = tw + 40, off = (int)((t / 30) % loop);
    chrome(c, tf, 10 - off, 196, tr.title);
    chrome(c, tf, 10 - off + loop, 196, tr.title);
  }
  c.noClip();
  String a = fit(nullptr, tr.artist, 220);
  small(c, (W - 6 * a.length()) / 2, 206, a, C_CYAN);
  String m = fit(nullptr, tr.album + (tr.year.length() ? " - " + tr.year : ""), 220);
  small(c, (W - 6 * m.length()) / 2, 218, m, C_DIM);
  // progress capsule
  float p = clampf(playProgress, 0, 1);
  const int px = 20, py = 236, pw = 200;
  if (c.touches(py - 6, 14)) {
    c.fillRoundRect(px, py, pw, 7, 3, rgb(5, 15, 40));
    c.drawRoundRect(px - 1, py - 1, pw + 2, 9, 4, rgb(60, 100, 170));
    int fw = max(6, (int)(pw * p));
    for (int x = 0; x < fw; x++) c.fillRect(px + x, py + 1, 1, 5, lerpc(rgb(30, 120, 255), C_CYAN, (float)x / pw));
    c.blendRect(px + 2, py + 1, fw - 4, 1, WHITE, 140);
    c.fillCircle(px + fw, py + 3, 5, WHITE);
    c.drawCircle(px + fw, py + 3, 6, C_CYAN);
  }
  // level bars
  const int by = 296, bh = 40, nb = 20;
  if (c.touches(by - bh, bh + 2)) {
    for (int k = 0; k < nb; k++) {
      int h = (int)(bars[k] * bh);
      int x = 12 + k * 11;
      for (int s = 0; s < h; s += 3) c.fillRect(x, by - s - 2, 8, 2, lerpc(rgb(30, 90, 255), C_CYAN, (float)s / bh));
      int ph = (int)(barPeak[k] * bh);
      if (ph > 2) c.fillRect(x, by - ph - 2, 8, 1, WHITE);
    }
  }
  // footer: transport state + volume
  if (c.touches(300, 20)) {
    c.blendRect(0, 299, W, 1, C_CYAN, 100);
    if (playing) { c.fillRect(10, 305, 3, 10, C_ICE); c.fillRect(16, 305, 3, 10, C_ICE); }
    else c.fillTriangle(10, 304, 10, 315, 19, 310, C_ICE);
    small(c, 26, 307, playing ? "PAUSE" : "PLAY", C_ICE);
    small(c, 170, 307, "VOL " + two((int)(volume * 20 / VOLUME_MAX + 0.5f)), C_ICE);
  }
  // volume pop-up
  if (millis() < volumeShownUntil && c.touches(120, 44)) {
    glass(c, 30, 120, 180, 40, 150);
    small(c, 42, 128, "VOLUME", C_ICE);
    int lv = (int)(volume * 20 / VOLUME_MAX + 0.5f);
    for (int k = 0; k < 20; k++) c.fillRect(42 + k * 8, 140, 6, 12, k < lv ? lerpc(rgb(30, 120, 255), WHITE, k / 20.0f) : rgb(20, 40, 80));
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

void updateBars() {
  float level = playing ? clampf(sqrtf(audioLevel() / 32768.0f) * 1.15f, 0, 1) : 0;
  uint32_t t = millis();
  for (int k = 0; k < 20; k++) {
    float shape = 0.55f + 0.45f * sinf(t * (0.004f + k * 0.0009f) + k * 1.3f);
    float tilt = 1.0f - k * 0.025f;  // a little more energy in the "bass" end
    float target = clampf(level * shape * tilt, 0, 1);
    bars[k] = target > bars[k] ? bars[k] + (target - bars[k]) * 0.6f : bars[k] * 0.82f;
    barPeak[k] = bars[k] > barPeak[k] ? bars[k] : max(0.0f, barPeak[k] - 0.015f);
  }
}

bool begin() {
  band = new Band();
  if (!band->ok()) return false;
  band->setTextWrap(false);
  initBackground();
  mode = BOOT;
  modeStart = millis();
  return true;
}

void update(Dir d, Click c) {
  int n = tracks.size();
  if (mode == BOOT) {
    if (millis() - modeStart > 2400 || c != NO_CLICK) mode = LIBRARY;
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
  updateBars();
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
