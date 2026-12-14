// Cover-flow UI: plays the screens that coverflow/render.py pre-rendered to /cf on the SD card.
// See tools/coverflow/README.md for the file format. Included from hifi-player.ino after the player
// commands, so it can use tft, tracks, playIndex() and friends.
//
// Every screen is a "scene" file: frame 0 = whole screen, frames 1..S = shimmer loop steps,
// frames S+1..2S-1 = settle frames back to phase 0. Transitions always run phase 0 -> phase 0,
// so each frame only has to carry the rectangles that change.
#pragma once

namespace cf {

struct Album {
  String title;
  int first;  // index of its first track in `tracks`
  int count;
};

std::vector<Album> albums;
bool active = false;   // true when /cf/lib.txt was found and loaded
int phases = 12;
int stripY = 276;      // Now Playing: progress strip from here to the bottom

// ---------------- clip files ----------------
const int MAX_FRAMES = 64;
const size_t CHUNK = 4096;
static uint8_t chunk[CHUNK];

struct Clip {
  File f;
  uint16_t n = 0;
  uint32_t offs[MAX_FRAMES];

  bool open(const String &path) {
    if (f) f.close();
    n = 0;
    f = SD.open(path.c_str());
    if (!f) { Serial.printf("cf: can't open %s\n", path.c_str()); return false; }
    uint8_t h[8];
    if (f.read(h, 8) != 8 || memcmp(h, "CF1\0", 4) != 0) { f.close(); return false; }
    n = h[4] | (h[5] << 8);
    if (n > MAX_FRAMES) n = MAX_FRAMES;
    f.read((uint8_t *)offs, 4 * n);  // little-endian, same as the ESP32
    return true;
  }

  uint16_t delayOf(int i) {
    if (!f || i >= n) return 0;
    uint8_t d[2];
    f.seek(offs[i]);
    f.read(d, 2);
    return d[0] | (d[1] << 8);
  }

  // Streams frame i straight from the card to the screen. Returns its delay in ms.
  // The TFT and the SD card are on separate SPI buses, so the TFT transaction can stay
  // open while we read.
  uint16_t show(int i) {
    if (!f || i >= n) return 0;
    f.seek(offs[i]);
    uint8_t h[4];
    if (f.read(h, 4) != 4) return 0;
    uint16_t delayMs = h[0] | (h[1] << 8), rects = h[2] | (h[3] << 8);
    for (uint16_t r = 0; r < rects; r++) {
      uint8_t rh[8];
      if (f.read(rh, 8) != 8) return delayMs;
      uint16_t x = rh[0] | (rh[1] << 8), y = rh[2] | (rh[3] << 8);
      uint16_t w = rh[4] | (rh[5] << 8), hgt = rh[6] | (rh[7] << 8);
      uint32_t left = (uint32_t)w * hgt * 2;
      tft.startWrite();
      tft.setAddrWindow(x, y, w, hgt);
      while (left) {
        size_t k = min((size_t)left, CHUNK);
        if (f.read(chunk, k) != (int)k) { left = 0; break; }
        tftSPI.writeBytes(chunk, k);  // pixels are stored big-endian, the ST7789's wire order
        left -= k;
      }
      tft.endWrite();
    }
    return delayMs;
  }

  // Plays every frame, holding each for at least its delay.
  void playAll() {
    for (int i = 0; i < n; i++) {
      uint32_t t0 = millis();
      uint16_t d = show(i);
      while (millis() - t0 < d) delay(1);
    }
  }
};

Clip scene, trans;
int phase = 0;
uint32_t nextStep = 0;

// ---------------- library ----------------
bool begin() {
  File f = SD.open("/cf/lib.txt");
  if (!f) return false;
  String line = f.readStringUntil('\n');
  if (!line.startsWith("CF1\t")) { f.close(); return false; }
  {  // CF1 <albums> <tracks> <phases> <stripY>
    int p[4], k = 0, from = 4;
    while (k < 4) {
      int tab = line.indexOf('\t', from);
      p[k++] = line.substring(from, tab < 0 ? line.length() : tab).toInt();
      if (tab < 0) break;
      from = tab + 1;
    }
    if (k >= 3) phases = p[2];
    if (k >= 4) stripY = p[3];
  }
  albums.clear();
  tracks.clear();
  while (f.available() && tracks.size() < MAX_TRACKS) {
    line = f.readStringUntil('\n');
    line.trim();
    if (line.startsWith("A\t")) {
      int t2 = line.indexOf('\t', 2);
      Album a;
      a.count = 0;  // counted from the T lines that follow
      a.title = line.substring(t2 + 1);
      a.first = tracks.size();
      albums.push_back(a);
    } else if (line.startsWith("T\t") && !albums.empty()) {
      int t1 = line.indexOf('\t', 2), t2 = line.indexOf('\t', t1 + 1), t3 = line.indexOf('\t', t2 + 1);
      Track t;
      t.path = line.substring(2, t1);
      t.title = line.substring(t1 + 1, t2);
      t.artist = line.substring(t2 + 1, t3 < 0 ? line.length() : t3);
      t.album = albums.back().title;
      tracks.push_back(t);
      albums.back().count++;
    }
  }
  f.close();
  active = !albums.empty() && !tracks.empty();
  Serial.printf("cf: %u albums, %u tracks, %d shimmer phases\n", (unsigned)albums.size(),
                (unsigned)tracks.size(), phases);
  return active;
}

// ---------------- scenes ----------------
enum Mode { BROWSE, LIST, PLAYING };
Mode mode = BROWSE;
int album = 0, sel = 0;
bool trackLoaded = false;  // something has been played, so "back" to Now Playing makes sense

static String sceneBrowse(int a) { return "/cf/b/" + String(a) + ".cf"; }
static String sceneList(int a, int t) { return "/cf/a/" + String(a) + "/t" + String(t) + ".cf"; }

void enterScene(const String &path, bool cold) {
  scene.open(path);
  phase = 0;
  uint16_t rest = cold ? scene.show(0) : scene.delayOf(0);
  nextStep = millis() + rest;
}

// Brings the shimmer back to phase 0 so a transition can start.
void settle() {
  if (phase) scene.show(phases + phase);
  phase = 0;
}

void transition(const String &clip, const String &next) {
  uint32_t t0 = millis();
  settle();
  if (trans.open(clip)) trans.playAll();
  trans.f.close();
  enterScene(next, false);
  Serial.printf("cf: %s in %u ms\n", clip.c_str(), (unsigned)(millis() - t0));
}

void shimmer() {
  if (mode == PLAYING || millis() < nextStep) return;
  uint16_t d = scene.show(phase + 1);
  phase = (phase + 1) % phases;
  nextStep = millis() + (d < 20 ? 20 : d);
}

// ---------------- Now Playing ----------------
// The background comes from /cf/n/<track>.cf; the strip at the bottom is drawn live
// on top of a copy of that background, so the progress bar never needs the card.
GFXcanvas16 *strip = nullptr;
uint16_t *stripBg = nullptr;  // native-endian copy of the background under the strip
int npTrack = -1;

void loadNowPlaying(int g) {
  Clip c;
  if (!c.open("/cf/n/" + String(g) + ".cf")) return;
  c.show(0);
  // Frame 0 is one full-screen rect: 4 B frame header + 8 B rect header, then pixels.
  if (stripBg) {
    uint32_t px = (uint32_t)SCR_W * (SCR_H - stripY);
    c.f.seek(c.offs[0] + 12 + (uint32_t)stripY * SCR_W * 2);
    c.f.read((uint8_t *)stripBg, px * 2);
    for (uint32_t i = 0; i < px; i++) stripBg[i] = (stripBg[i] >> 8) | (stripBg[i] << 8);
  }
  c.f.close();
  npTrack = g;
}

void drawStrip() {
  if (!strip) return;
  GFXcanvas16 &s = *strip;
  int h = SCR_H - stripY;
  if (stripBg) memcpy(s.getBuffer(), stripBg, (size_t)SCR_W * h * 2);
  else s.fillScreen(C_BG);
  const uint16_t white = 0xFFFF, track = 0x52AA;
  int y = h / 2;
  if (millis() < volumeShownUntil) {
    s.setTextSize(1);
    s.setTextColor(white);
    s.setCursor(20, y - 3);
    s.print("VOL");
    s.fillRoundRect(46, y - 2, 174, 4, 2, track);
    s.fillRoundRect(46, y - 2, max(4, (int)(174 * volume / VOLUME_MAX)), 4, 2, white);
  } else {
    float p = constrain((float)playProgress, 0.0f, 1.0f);
    int x0 = 38, len = 182, px = x0 + (int)(len * p);
    // play / pause glyph
    if (playing) { s.fillRect(18, y - 5, 3, 11, white); s.fillRect(24, y - 5, 3, 11, white); }
    else s.fillTriangle(18, y - 6, 18, y + 6, 28, y, white);
    s.fillRoundRect(x0, y - 1, len, 3, 1, track);
    s.fillRoundRect(x0, y - 1, max(3, px - x0), 3, 1, white);
    s.fillCircle(px, y, 4, white);
  }
  tft.drawRGBBitmap(0, stripY, s.getBuffer(), SCR_W, h);
}

void showPlaying() {
  mode = PLAYING;
  loadNowPlaying(source.index());
  drawStrip();
}

// ---------------- input ----------------
void start() {
  int h = SCR_H - stripY;
  strip = new GFXcanvas16(SCR_W, h);
  if (strip && !strip->getBuffer()) { delete strip; strip = nullptr; }
  stripBg = (uint16_t *)malloc((size_t)SCR_W * h * 2);
  mode = BROWSE;
  album = 0;
  enterScene(sceneBrowse(0), true);
}

void update(Dir d, Click c) {
  if (mode == BROWSE) {
    if (d == DOWN && album + 1 < (int)albums.size()) {
      transition("/cf/b/" + String(album) + "n.cf", sceneBrowse(album + 1));
      album++;
    } else if (d == UP && album > 0) {
      transition("/cf/b/" + String(album) + "p.cf", sceneBrowse(album - 1));
      album--;
    } else if (c == SHORT_CLICK || d == RIGHT) {
      sel = 0;
      transition("/cf/a/" + String(album) + "/o.cf", sceneList(album, 0));
      mode = LIST;
    } else if (d == LEFT && trackLoaded) {
      setPaused(false);
      showPlaying();
    }
  } else if (mode == LIST) {
    const Album &a = albums[album];
    if (d == DOWN && sel + 1 < a.count) {
      transition("/cf/a/" + String(album) + "/d" + String(sel) + ".cf", sceneList(album, sel + 1));
      sel++;
    } else if (d == UP && sel > 0) {
      transition("/cf/a/" + String(album) + "/u" + String(sel) + ".cf", sceneList(album, sel - 1));
      sel--;
    } else if (d == LEFT || c == LONG_CLICK) {
      transition("/cf/a/" + String(album) + "/c" + String(sel) + ".cf", sceneBrowse(album));
      mode = BROWSE;
    } else if (c == SHORT_CLICK || d == RIGHT) {
      scene.f.close();
      playIndex(a.first + sel);
      trackLoaded = true;
      showPlaying();
    }
  } else {  // PLAYING
    if (d == UP) changeVolume(+VOLUME_STEP);
    if (d == DOWN) changeVolume(-VOLUME_STEP);
    if (d == RIGHT) skip(+1);
    if (d == LEFT) skip(-1);
    if (c == SHORT_CLICK) setPaused(playing);
    if (c == LONG_CLICK) {
      // No browsing during playback: pause, then show the track's album list.
      setPaused(true);
      int g = source.index();
      for (int i = 0; i < (int)albums.size(); i++)
        if (g >= albums[i].first && g < albums[i].first + albums[i].count) { album = i; sel = g - albums[i].first; }
      mode = LIST;
      enterScene(sceneList(album, sel), true);
      return;
    }
    if (d != NONE || c != NO_CLICK) drawStrip();
  }
}

// Called every loop: shimmer while browsing, progress strip while playing.
void tick() {
  static uint32_t lastStrip = 0;
  if (mode != PLAYING) { shimmer(); return; }
  if (source.index() != npTrack) {  // auto-advance or skip: new background
    loadNowPlaying(source.index());
    drawStrip();
  }
  if (millis() - lastStrip > 250) { lastStrip = millis(); drawStrip(); }
}

}  // namespace cf
