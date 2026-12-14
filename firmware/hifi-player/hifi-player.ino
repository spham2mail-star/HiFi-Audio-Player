/*
 * HiFi Audio Player
 * ESP32 DevKit V1 + built-in DAC (GPIO25 = L, GPIO26 = R) or a PCM5102A
 * I2S DAC board (set USE_I2S_DAC below) + 2.0" ST7789 240x320 TFT
 * + analog joystick with click + microSD module.
 *
 * Libraries (Arduino IDE, ESP32 core 3.x):
 *   - arduino-audio-tools  https://github.com/pschatzmann/arduino-audio-tools
 *   - arduino-libhelix     https://github.com/pschatzmann/arduino-libhelix
 *   - Adafruit ST7735 and ST7789 Library + Adafruit GFX (Library Manager)
 * Tools > Partition Scheme: "Huge APP (3MB No OTA)".
 *
 * Controls
 *   Library:     up/down scroll, click = play, right = Now Playing
 *   Now Playing: up/down volume, click = pause/resume, right = next,
 *                left = previous track, hold click = back to Library
 *
 * Y2K UI (USE_Y2K_UI, default on; now the maroon engraved-print look): cross-stitch
 * splash, song list and Now Playing with engraved animated covers.
 *   Songs:       up/down = move the highlight, click = play (or open Now Playing)
 *   Now Playing: stick moves between the buttons (prev, play, next / Back, vol-, vol+),
 *                click = use the highlighted button, hold click = back to the song list
 *
 * Cover-flow UI: if the card has /cf/lib.txt (made on the PC by
 * coverflow/render.py) the player shows the pre-rendered album screens instead:
 *   Albums:      up/down = previous/next album, click or right = open,
 *                left = back to Now Playing (resumes)
 *   Track list:  up/down = pick, click or right = play, left / hold = albums
 *   Now Playing: as above; hold click pauses and returns to the track list
 */

#include <Arduino.h>
#include <SPI.h>
#include <SD.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ST7789.h>
#include <vector>
#include <algorithm>

#include "AudioTools.h"
#include "AudioTools/AudioCodecs/CodecMP3Helix.h"

// ---------------- Pins (see plan doc) ----------------
#define DAC_L      25
#define DAC_R      26
// TFT on its own SPI bus (HSPI); pins chosen to stay clear of the DAC, SD and joystick
#define TFT_SCK    14
#define TFT_MOSI   13
#define TFT_CS     4
#define TFT_DC     22
#define TFT_RST    21
#define TFT_BL     17   // backlight (module pin BLK / BL / LED)
#define TFT_ROTATION 2   // 0 = portrait; use 2 if the picture is upside down
#define TFT_INVERT true // most 2.0" IPS ST7789 modules need inverted colours; set false if colours look negative
#define BAT_ADC    39   // VN: LiPo + through 100k/100k divider (leave unconnected for USB-only)
#define SD_SCK     18
#define SD_MISO    19
#define SD_MOSI    23
#define SD_CS      33
#define JOY_X      35
#define JOY_Y      34
#define JOY_SW     27

// ---------------- Audio output ----------------
// 0 = ESP32 built-in 8-bit DAC on GPIO25/26 through the passive output stage.
// 1 = PCM5102A I2S DAC board (e.g. GY-PCM5102): 16-bit, far less hiss, and it
//     drives earbuds from its own jack. Uses the same two pins plus DIN on 32,
//     so pull the output-stage wires off D25/D26 before switching.
#ifndef USE_I2S_DAC
#define USE_I2S_DAC 1
#endif
// Y2K UI (y2k_ui.h). 0 = the plain list UI.
#ifndef USE_Y2K_UI
#define USE_Y2K_UI 1
#endif

#define I2S_LCK    25   // board pin LCK (word select)
#define I2S_BCK    26   // board pin BCK
#define I2S_DIN    32   // board pin DIN

// ---------------- Tuning ----------------
// Flip these if the joystick is mounted rotated in the case.
#define JOY_SWAP_XY   false     // measured in the case: X/Y not swapped (up y=0, down y=4095, left x=0, right x=4095)
#define JOY_INVERT_X  false
#define JOY_INVERT_Y  true     // KY-023: pushing "up" usually reads low

const int   JOY_LOW        = 800;    // below = pushed one way
const int   JOY_HIGH       = 3300;   // above = pushed the other way
const int   REPEAT_DELAY   = 400;    // ms before auto-repeat when held
const int   REPEAT_RATE    = 120;    // ms between repeats
const int   LONG_PRESS_MS  = 600;
const float VOLUME_START   = 0.25f;  // IEM-safe start; hardware R1 sets the ceiling
const float VOLUME_STEP    = 0.05f;
const float VOLUME_MAX     = 1.0f;
const size_t MAX_TRACKS    = 300;

// Declared up here so the Arduino-generated prototypes can see them.
enum Dir { NONE, UP, DOWN, LEFT, RIGHT };
enum Click { NO_CLICK, SHORT_CLICK, LONG_CLICK };

// ---------------- Track list ----------------
struct Track {
  String path;
  String title;
  String artist;
  String album;
  String year;    // filled in by the Y2K UI's song table
  int style = 0;  // which animated cover the Y2K UI draws
};
std::vector<Track> tracks;

// ---------------- ID3 tag reader (v2.3/2.4 + v1 fallback) ----------------
static uint32_t synchsafe(const uint8_t *b) {
  return ((uint32_t)(b[0] & 0x7F) << 21) | ((uint32_t)(b[1] & 0x7F) << 14) |
         ((uint32_t)(b[2] & 0x7F) << 7) | (uint32_t)(b[3] & 0x7F);
}

// Converts an ID3 text frame body to plain ASCII ('?' for anything else).
static String id3Text(const uint8_t *data, size_t len) {
  if (len < 2) return "";
  uint8_t enc = data[0];
  String out;
  size_t i = 1;
  if (enc == 1 || enc == 2) {  // UTF-16 (with BOM) or UTF-16BE
    bool bigEndian = (enc == 2);
    if (enc == 1 && len >= 3) {
      bigEndian = (data[1] == 0xFE && data[2] == 0xFF);
      i = 3;
    }
    for (; i + 1 < len; i += 2) {
      uint16_t c = bigEndian ? (data[i] << 8) | data[i + 1] : (data[i + 1] << 8) | data[i];
      if (c == 0) break;
      out += (c >= 32 && c < 127) ? (char)c : '?';
    }
  } else {  // ISO-8859-1 or UTF-8
    for (; i < len; i++) {
      uint8_t c = data[i];
      if (c == 0) break;
      if (enc == 3 && (c & 0xC0) == 0x80) continue;  // skip UTF-8 continuation bytes
      out += (c >= 32 && c < 127) ? (char)c : '?';
    }
  }
  out.trim();
  return out;
}

static void readId3(File &f, Track &t) {
  uint8_t hdr[10];
  f.seek(0);
  if (f.read(hdr, 10) == 10 && memcmp(hdr, "ID3", 3) == 0) {
    uint8_t ver = hdr[3];
    uint32_t tagEnd = 10 + synchsafe(hdr + 6);
    uint32_t pos = 10;
    if (hdr[5] & 0x40) {  // extended header
      uint8_t e[4];
      f.read(e, 4);
      pos += (ver == 4) ? synchsafe(e) : (4 + ((e[0] << 24) | (e[1] << 16) | (e[2] << 8) | e[3]));
    }
    uint8_t buf[96];
    while (pos + 10 < tagEnd) {
      f.seek(pos);
      uint8_t fh[10];
      if (f.read(fh, 10) != 10 || fh[0] == 0) break;  // padding
      uint32_t size = (ver == 4) ? synchsafe(fh + 4)
                                 : ((uint32_t)fh[4] << 24) | (fh[5] << 16) | (fh[6] << 8) | fh[7];
      if (size == 0 || pos + 10 + size > tagEnd) break;
      String *dst = nullptr;
      if (!memcmp(fh, "TIT2", 4)) dst = &t.title;
      else if (!memcmp(fh, "TPE1", 4)) dst = &t.artist;
      else if (!memcmp(fh, "TALB", 4)) dst = &t.album;
      if (dst) {
        size_t n = min((size_t)size, sizeof(buf));
        f.read(buf, n);
        *dst = id3Text(buf, n);
      }
      if (t.title.length() && t.artist.length() && t.album.length()) break;
      pos += 10 + size;
    }
  }
  // ID3v1 fallback for anything still missing
  if ((!t.title.length() || !t.artist.length() || !t.album.length()) && f.size() > 128) {
    uint8_t v1[128];
    f.seek(f.size() - 128);
    if (f.read(v1, 128) == 128 && memcmp(v1, "TAG", 3) == 0) {
      auto field = [&](int off) {
        char s[31];
        memcpy(s, v1 + off, 30);
        s[30] = 0;
        String r(s);
        r.trim();
        return r;
      };
      if (!t.title.length()) t.title = field(3);
      if (!t.artist.length()) t.artist = field(33);
      if (!t.album.length()) t.album = field(63);
    }
  }
  f.seek(0);
}

static void scanTracks() {
  tracks.clear();
  File root = SD.open("/");
  if (!root) return;
  File f;
  while ((f = root.openNextFile()) && tracks.size() < MAX_TRACKS) {
    String name = f.name();
    int slash = name.lastIndexOf('/');
    if (slash >= 0) name = name.substring(slash + 1);
    String lower = name;
    lower.toLowerCase();
    if (!f.isDirectory() && !name.startsWith(".") && lower.endsWith(".mp3")) {
      Track t;
      t.path = "/" + name;
      readId3(f, t);
      if (!t.title.length()) t.title = name.substring(0, name.length() - 4);
      if (!t.artist.length()) t.artist = "Unknown artist";
      if (!t.album.length()) t.album = "Unknown album";
      tracks.push_back(t);
    }
    f.close();
  }
  root.close();
  std::sort(tracks.begin(), tracks.end(), [](const Track &a, const Track &b) {
    return strcasecmp(a.title.c_str(), b.title.c_str()) < 0;
  });
}

// ---------------- Audio source over our track list ----------------
class TrackSource : public AudioSource {
 public:
  bool begin() override { return true; }

  Stream *selectStream(int index) override {
    if (tracks.empty()) return nullptr;
    int n = tracks.size();
    idx = ((index % n) + n) % n;
    if (file) file.close();
    file = SD.open(tracks[idx].path.c_str());
    if (!file) return nullptr;
    readStart();
    return &file;
  }

  Stream *nextStream(int offset) override { return selectStream(idx + offset); }

  Stream *selectStream(const char *path) override {
    for (size_t i = 0; i < tracks.size(); i++)
      if (tracks[i].path == path) return selectStream((int)i);
    return nullptr;
  }

  int index() override { return idx; }
  const char *toStr() override { return tracks.empty() ? "" : tracks[idx].path.c_str(); }

  // 0..1 position in the current file, for the progress bar
  float progress() {
    if (!file || file.size() <= dataStart) return 0;
    float done = (float)file.position() - (float)dataStart;
    return done / (float)(file.size() - dataStart);
  }

 private:
  File file;
  int idx = 0;
  uint32_t dataStart = 0;

  void readStart() {  // skip ID3v2 so the progress bar starts at 0
    uint8_t h[10];
    dataStart = 0;
    if (file.read(h, 10) == 10 && memcmp(h, "ID3", 3) == 0) dataStart = 10 + synchsafe(h + 6);
    file.seek(0);
  }
};

// Pass-through to the DAC that remembers the loudest decoded sample, so the
// serial log shows whether the decoder is producing sound at all.
class MeterOut : public AudioOutput {
 public:
  explicit MeterOut(AudioStream &out) : out(out) {}
  size_t write(const uint8_t *data, size_t len) override {
    const int16_t *s = (const int16_t *)data;
    for (size_t i = 0; i < len / 2; i++) {
      int16_t a = abs(s[i]);
      if (a > peak) peak = a;
      if (a > blockPeak) blockPeak = a;
    }
    level = blockPeak;  // loudest sample of the latest block, for the UI's level bars
    blockPeak = 0;
    pcmBytes += len;
    return out.write(data, len);  // note: the DAC driver converts data in place
  }
  void setAudioInfo(AudioInfo info) override {
    AudioOutput::setAudioInfo(info);
    Serial.printf("decoder: %d Hz, %d ch, %d bit\n", (int)info.sample_rate, (int)info.channels,
                  (int)info.bits_per_sample);
    out.setAudioInfo(info);
  }
  int availableForWrite() override { return out.availableForWrite(); }
  volatile int16_t peak = 0;
  volatile int16_t level = 0;
  int16_t blockPeak = 0;
  volatile uint32_t pcmBytes = 0;

 private:
  AudioStream &out;
};

TrackSource source;
#if USE_I2S_DAC
I2SStream dacOut;
#else
AnalogAudioStream dacOut;
#endif
MeterOut meter(dacOut);
MP3DecoderHelix mp3;
AudioPlayer player(source, meter, mp3);
#if USE_I2S_DAC
// The PCM5102A puts out about 2.1 V rms at full scale, far too loud for IEMs.
// Cap the top of the range and use a squared curve so the steps feel even.
const float I2S_MAX_GAIN = 0.12f;  // raise this for over-ear headphones
class IemVolume : public VolumeControl {
 public:
  float getVolumeFactor(float v) override { return limit(v) * limit(v) * I2S_MAX_GAIN; }
};
IemVolume outVolume;
#else
// The default "audio pot" curve turns 25% into 5% gain, which is only a few
// steps of the 8-bit DAC and inaudible after the output resistor. Linear keeps
// the on-screen volume honest.
LinearVolumeControl outVolume;
#endif
volatile bool toneOn = false;  // serial 't': 440 Hz test tone straight to the DAC
SemaphoreHandle_t audioLock;
volatile uint32_t audioBytes = 0;  // bytes the player copied, for the serial debug log
volatile float playProgress = 0;   // 0..1, updated by audioTask so the UI never waits on the lock

// Audio runs in its own task so screen redraws never starve the DAC.
void audioTask(void *) {
  static uint8_t silence[1024];
  for (;;) {
    xSemaphoreTake(audioLock, portMAX_DELAY);
    size_t n;
    if (toneOn) {
      // 440 Hz at about a quarter of full scale, both channels, bypassing the decoder.
      static int16_t tone[512];
      static uint32_t phase = 0;
      for (int i = 0; i < 512; i += 2) {
        int16_t v = (int16_t)(8000 * sinf(2 * PI * 440 * (phase++) / 44100.0f));
        tone[i] = v;
        tone[i + 1] = v;
      }
      phase %= 44100;
      n = dacOut.write((uint8_t *)tone, sizeof(tone));
    } else if (player.isActive()) {
      n = player.copy();
    } else {
      // The library's own silence goes out 2 bytes per write, which jams the
      // DAC's DMA, so feed silence ourselves in whole blocks while paused.
      // Refill every time: the driver converts the buffer in place.
      memset(silence, 0, sizeof(silence));  // 0 = mid-rail, so the coupling caps stay charged
      dacOut.write(silence, sizeof(silence));
      n = sizeof(silence);
    }
    playProgress = source.progress();
    xSemaphoreGive(audioLock);
    audioBytes += n;
    // Always yield: without this the task retakes the lock straight away and
    // the UI loop on the other core starves waiting for it.
    vTaskDelay(1);
  }
}

// Ramp the DAC from 0 V to mid-rail slowly so the coupling caps charge without a thump.
void softStartDac() {
  for (int v = 0; v <= 128; v++) {
    dacWrite(DAC_L, v);
    dacWrite(DAC_R, v);
    delay(6);
  }
  dacDisable(DAC_L);
  dacDisable(DAC_R);
}

// ---------------- Display: 2.0" ST7789 240x320 IPS on its own SPI bus (HSPI) ----------------
// The TFT gets its own bus so long screen redraws never hold up SD reads for the audio task.
// Each screen area is drawn into a small off-screen canvas and pushed in one go: no flicker,
// and no full 150 KB frame buffer (the WROOM has no PSRAM).
SPIClass tftSPI(HSPI);
Adafruit_ST7789 tft(&tftSPI, TFT_CS, TFT_DC, TFT_RST);
bool haveDisplay = true;  // the ST7789 has no ID read-back here; assume it's there

const int SCR_W = 240, SCR_H = 320;
const int HDR_H = 30;                 // header strip
const int ROW_H = 30;                 // library row height
const int LIST_ROWS = 9;              // 9 x 30 = 270 px under the header
const int LIST_Y = HDR_H + 4;

// Colours (RGB565)
const uint16_t C_BG = 0x0000, C_FG = 0xFFFF, C_DIM = 0x8410, C_ACC = 0x07FF /*cyan*/,
               C_SEL = 0x0339 /*deep blue*/, C_HDR = 0x18E3, C_WARN = 0xFD20 /*orange*/,
               C_BAR = 0x2945, C_OK = 0x07E0;

GFXcanvas16 *rowCanvas = nullptr;    // 240 x 30, one list row / one text line
GFXcanvas16 *blockCanvas = nullptr;  // 240 x 96, Now Playing text block

enum Screen { LIBRARY, NOW_PLAYING };
Screen screen = LIBRARY;
Screen drawnScreen = NOW_PLAYING;     // forces a full clear on the first draw
int cursor = 0;
int listTop = 0;
float volume = VOLUME_START;
uint32_t volumeShownUntil = 0;
uint32_t marqueeStart = 0;
bool playing = false;
bool needRedraw = true;
int batteryPct = -1;                   // -1 = no battery reading (USB only / divider not fitted)

// Cache of what each list row shows, so only changed rows are redrawn.
struct RowState { int idx = -2; bool sel = false; bool cur = false; int off = -1; };
RowState rowCache[LIST_ROWS];
int drawnTrack = -1;

static int marqueeOffset(const String &s, int maxChars, bool scroll) {
  if (!scroll || (int)s.length() <= maxChars) return 0;
  int extra = s.length() - maxChars;
  int step = ((millis() - marqueeStart) / 250) % (extra + 8);
  return constrain(step - 4, 0, extra);
}

static void push(GFXcanvas16 *c, int x, int y) {
  tft.drawRGBBitmap(x, y, c->getBuffer(), c->width(), c->height());
}

static void drawBatteryIcon(Adafruit_GFX &g, int x, int y) {
  if (batteryPct < 0) return;
  uint16_t col = batteryPct > 20 ? C_OK : C_WARN;
  g.drawRect(x, y, 26, 13, C_FG);
  g.fillRect(x + 26, y + 4, 3, 5, C_FG);
  g.fillRect(x + 2, y + 2, (22 * batteryPct) / 100, 9, col);
}

void drawHeader(const char *title, const String &right) {
  GFXcanvas16 &c = *rowCanvas;
  c.fillScreen(C_HDR);
  c.setTextSize(2);
  c.setTextColor(C_FG);
  c.setCursor(6, 8);
  c.print(title);
  c.setTextSize(1);
  c.setTextColor(C_DIM);
  c.setCursor(240 - 36 - 6 * right.length(), 12);
  c.print(right);
  drawBatteryIcon(c, 240 - 32, 9);
  push(rowCanvas, 0, 0);
}

void drawLibrary(bool full) {
  String pos = tracks.empty() ? String("") : String(cursor + 1) + "/" + String(tracks.size());
  static String lastPos;
  static int lastBatt = -2;
  if (full || pos != lastPos || batteryPct != lastBatt) {
    drawHeader("Library", pos);
    lastPos = pos;
    lastBatt = batteryPct;
  }
  if (tracks.empty()) {
    if (full) {
      tft.setTextSize(2);
      tft.setTextColor(C_DIM);
      tft.setCursor(10, 120);
      tft.print("No MP3s in the");
      tft.setCursor(10, 144);
      tft.print("SD card root");
    }
    return;
  }
  if (cursor < listTop) listTop = cursor;
  if (cursor >= listTop + LIST_ROWS) listTop = cursor - LIST_ROWS + 1;
  for (int r = 0; r < LIST_ROWS; r++) {
    int i = listTop + r;
    RowState want;
    want.idx = i < (int)tracks.size() ? i : -1;
    want.sel = (i == cursor);
    want.cur = playing && i == source.index();
    want.off = want.idx >= 0 ? marqueeOffset(tracks[i].title, 17, want.sel) : 0;
    RowState &have = rowCache[r];
    if (!full && have.idx == want.idx && have.sel == want.sel && have.cur == want.cur && have.off == want.off) continue;
    have = want;
    GFXcanvas16 &c = *rowCanvas;
    c.fillScreen(want.sel ? C_SEL : C_BG);
    if (want.idx >= 0) {
      c.setTextSize(2);
      c.setTextColor(want.cur ? C_ACC : C_FG);
      c.setCursor(6, 8);
      c.print(want.cur ? ">" : " ");
      c.setCursor(24, 8);
      c.print(tracks[i].title.substring(want.off, want.off + 17));
      if (!want.sel) c.drawFastHLine(6, ROW_H - 1, 228, C_BAR);
    }
    push(rowCanvas, 0, LIST_Y + r * ROW_H);
  }
}

// A simple music-note badge stands in for album art.
static void drawArt(int track) {
  const int x = 60, y = HDR_H + 14, s = 120;
  uint16_t hue[] = {0x3A9F, 0xF8B2, 0x07F0, 0xFC60, 0x8A5F, 0x05BF};
  uint16_t col = hue[track % 6];
  tft.fillRoundRect(x, y, s, s, 12, col);
  tft.fillCircle(x + 46, y + 84, 14, C_BG);
  tft.fillCircle(x + 86, y + 74, 14, C_BG);
  tft.fillRect(x + 56, y + 30, 5, 54, C_BG);
  tft.fillRect(x + 96, y + 20, 5, 54, C_BG);
  tft.fillRect(x + 56, y + 26, 45, 10, C_BG);
}

void drawNowPlaying(bool full) {
  if (tracks.empty()) return;
  int ti = source.index();
  const Track &t = tracks[ti];
  String pos = String(ti + 1) + "/" + String(tracks.size());
  static String lastHdr;
  static int lastBatt = -2;
  String hdr = String(playing ? "P" : "p") + pos;
  if (full || hdr != lastHdr || batteryPct != lastBatt) {
    drawHeader(playing ? "Playing" : "Paused", pos);
    lastHdr = hdr;
    lastBatt = batteryPct;
  }
  if (full || ti != drawnTrack) {
    tft.fillRect(0, HDR_H, SCR_W, 150, C_BG);
    drawArt(ti);
    drawnTrack = ti;
  }
  // Title / artist / album block (marquee scrolls long lines)
  GFXcanvas16 &b = *blockCanvas;
  b.fillScreen(C_BG);
  b.setTextSize(2);
  b.setTextColor(C_FG);
  int o = marqueeOffset(t.title, 19, true);
  b.setCursor(6, 8);
  b.print(t.title.substring(o, o + 19));
  b.setTextColor(C_ACC);
  o = marqueeOffset(t.artist, 19, true);
  b.setCursor(6, 38);
  b.print(t.artist.substring(o, o + 19));
  b.setTextColor(C_DIM);
  o = marqueeOffset(t.album, 19, true);
  b.setCursor(6, 68);
  b.print(t.album.substring(o, o + 19));
  push(blockCanvas, 0, 184);
  // Bottom strip: volume popup or progress bar
  GFXcanvas16 &c = *rowCanvas;
  c.fillScreen(C_BG);
  if (millis() < volumeShownUntil) {
    c.setTextSize(2);
    c.setTextColor(C_FG);
    c.setCursor(6, 8);
    c.print("Vol");
    c.drawRect(50, 8, 184, 16, C_FG);
    c.fillRect(52, 10, (int)(180 * volume / VOLUME_MAX), 12, C_ACC);
  } else {
    float p = constrain((float)playProgress, 0.0f, 1.0f);
    c.fillRoundRect(6, 12, 228, 8, 4, C_BAR);
    c.fillRoundRect(6, 12, max(8, (int)(228 * p)), 8, 4, C_ACC);
  }
  push(rowCanvas, 0, 286);
}

void redraw() {
  if (!haveDisplay) return;
  bool full = (screen != drawnScreen);
  if (full) {
    tft.fillScreen(C_BG);
    for (auto &r : rowCache) r = RowState();
    drawnTrack = -1;
    drawnScreen = screen;
  }
  if (screen == LIBRARY) drawLibrary(full);
  else drawNowPlaying(full);
}

// ---------------- Battery (LiPo through a 100k/100k divider on GPIO39) ----------------
void readBattery() {
  static uint32_t last = 0;
  static float vf = 0;
  if (millis() - last < 2000 && vf > 0) return;
  last = millis();
  int mv = analogReadMilliVolts(BAT_ADC);
  float v = mv * 2.0f / 1000.0f;                                // undo the divider
  static uint32_t lastLog = 0;
  if (millis() - lastLog > 10000 || lastLog == 0) {             // shows up in the serial monitor
    lastLog = millis();
    Serial.printf("batt: pin %d mV -> %.2f V, pct %d\n", mv, v, batteryPct);
  }
  if (v < 2.5f) { batteryPct = -1; return; }                    // nothing connected
  vf = (vf <= 0) ? v : vf * 0.8f + v * 0.2f;
  // Rough LiPo curve: 3.3 V = empty, 4.15 V = full
  int pct = (int)((vf - 3.3f) / (4.15f - 3.3f) * 100.0f);
  pct = constrain(pct, 0, 100);
  if (pct != batteryPct) { batteryPct = pct; needRedraw = true; }
}

// ---------------- Joystick ----------------

Dir readDir() {
  int x = analogRead(JOY_X);
  int y = analogRead(JOY_Y);
  if (JOY_SWAP_XY) std::swap(x, y);
  if (JOY_INVERT_X) x = 4095 - x;
  if (JOY_INVERT_Y) y = 4095 - y;
  int dx = x - 2048, dy = y - 2048;
  if (abs(dx) > abs(dy)) {
    if (x > JOY_HIGH) return RIGHT;
    if (x < JOY_LOW) return LEFT;
  } else {
    if (y > JOY_HIGH) return UP;
    if (y < JOY_LOW) return DOWN;
  }
  return NONE;
}

// Returns a direction once on push, then repeats while held.
Dir pollDir() {
  static Dir last = NONE;
  static uint32_t nextRepeat = 0;
  Dir d = readDir();
  uint32_t now = millis();
  if (d != last) {
    last = d;
    nextRepeat = now + REPEAT_DELAY;
    return d;
  }
  if (d != NONE && (d == UP || d == DOWN) && now >= nextRepeat) {
    nextRepeat = now + REPEAT_RATE;
    return d;
  }
  return NONE;
}

Click pollClick() {
  static bool down = false, longFired = false;
  static uint32_t downAt = 0, lastChange = 0;
  bool pressed = digitalRead(JOY_SW) == LOW;
  uint32_t now = millis();
  if (pressed != down && now - lastChange > 30) {  // 30 ms debounce
    lastChange = now;
    down = pressed;
    if (down) {
      downAt = now;
      longFired = false;
    } else if (!longFired) {
      return SHORT_CLICK;
    }
  }
  if (down && !longFired && now - downAt > LONG_PRESS_MS) {
    longFired = true;
    return LONG_CLICK;
  }
  return NO_CLICK;
}

// ---------------- Player commands (always under the audio lock) ----------------
void playIndex(int i) {
  xSemaphoreTake(audioLock, portMAX_DELAY);
  player.setIndex(i);
  playing = true;
  xSemaphoreGive(audioLock);
  marqueeStart = millis();
}

void setPaused(bool pause) {
  xSemaphoreTake(audioLock, portMAX_DELAY);
  player.setActive(!pause);
  playing = !pause;
  xSemaphoreGive(audioLock);
}

void changeVolume(float delta) {
  volume = constrain(volume + delta, 0.0f, VOLUME_MAX);
  xSemaphoreTake(audioLock, portMAX_DELAY);
  player.setVolume(volume);
  xSemaphoreGive(audioLock);
  volumeShownUntil = millis() + 1500;
}

void skip(int offset) {
  xSemaphoreTake(audioLock, portMAX_DELAY);
  if (offset > 0) player.next(offset);
  else player.previous(-offset);
  playing = true;
  xSemaphoreGive(audioLock);
  marqueeStart = millis();
}

#include "coverflow.h"

// ---------------- Y2K UI glue ----------------
int currentTrack() { return source.index(); }
int audioLevel() { return playing ? meter.level : 0; }
void y2kPush(int y, uint16_t *buf, int w, int h) { tft.drawRGBBitmap(0, y, buf, w, h); }
#include "y2k_ui.h"
bool y2kActive = false;

// ---------------- Setup / loop ----------------
void showMessage(const char *line1, const char *line2 = "") {
  Serial.printf("%s %s\n", line1, line2);
  if (!haveDisplay) return;
  tft.fillScreen(C_BG);
  tft.setTextSize(3);
  tft.setTextColor(C_ACC);
  tft.setCursor(10, 120);
  tft.print(line1);
  tft.setTextSize(2);
  tft.setTextColor(C_FG);
  tft.setCursor(10, 160);
  tft.print(line2);
  drawnScreen = (Screen)-1;  // next redraw() clears the screen
}

void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.println("--- HiFi Audio Player booting ---");

#if !USE_I2S_DAC
  softStartDac();
#endif

  pinMode(JOY_SW, INPUT_PULLUP);
  // Core 3.x reads the joystick pins at 11 dB (full 0-3.3 V range) by default.

  pinMode(TFT_BL, OUTPUT);
  digitalWrite(TFT_BL, HIGH);
  tftSPI.begin(TFT_SCK, -1, TFT_MOSI, TFT_CS);
  tft.init(240, 320);
  tft.setSPISpeed(40000000);
  tft.setRotation(TFT_ROTATION);
  tft.invertDisplay(TFT_INVERT);
  rowCanvas = new GFXcanvas16(SCR_W, ROW_H);
  blockCanvas = new GFXcanvas16(SCR_W, 96);
  if (!rowCanvas || !rowCanvas->getBuffer() || !blockCanvas || !blockCanvas->getBuffer()) {
    Serial.println("Not enough RAM for display canvases, display off");
    haveDisplay = false;
  }
  showMessage("HiFi Player", "Reading SD...");

  SPI.begin(SD_SCK, SD_MISO, SD_MOSI, SD_CS);
  // Breadboard wiring often can't do fast SPI, so step the clock down until the card mounts.
  const uint32_t sdSpeeds[] = {16000000, 8000000, 4000000, 1000000};
  bool sdOk = false;
  for (uint32_t hz : sdSpeeds) {
    if (SD.begin(SD_CS, SPI, hz)) {
      Serial.printf("SD mounted at %u MHz, type %d, %llu MB\n", (unsigned)(hz / 1000000),
                    (int)SD.cardType(), SD.cardSize() / (1024 * 1024));
      sdOk = true;
      break;
    }
    Serial.printf("SD mount failed at %u MHz\n", (unsigned)(hz / 1000000));
    SD.end();
    delay(100);
  }
  if (!sdOk) {
    showMessage("SD card error", "Check wiring/FAT32");
    while (true) delay(1000);
  }
  if (cf::begin()) {
    // Pre-rendered UI: the classic Now Playing text canvas isn't needed, give its RAM back.
    delete blockCanvas;
    blockCanvas = nullptr;
  } else {
    scanTracks();
#if USE_Y2K_UI
    y2k::applySongInfo();  // fixes the 7 known songs' tags and picks their covers
#endif
  }
  Serial.printf("Found %u tracks\n", (unsigned)tracks.size());
  for (auto &t : tracks) Serial.printf("  %s | %s | %s\n", t.title.c_str(), t.artist.c_str(), t.album.c_str());

  AudioToolsLogger.begin(Serial, AudioToolsLogLevel::Warning);
  auto cfg = dacOut.defaultConfig(TX_MODE);
  cfg.sample_rate = 44100;
  cfg.channels = 2;
  cfg.bits_per_sample = 16;
#if USE_I2S_DAC
  cfg.pin_ws = I2S_LCK;
  cfg.pin_bck = I2S_BCK;
  cfg.pin_data = I2S_DIN;
  cfg.pin_mck = -1;  // the PCM5102A makes its own clock when its SCK pin is grounded
#else
  // both DACs: GPIO25 left, GPIO26 right
  cfg.timeout = pdMS_TO_TICKS(200);  // never block forever, so the UI can't freeze on a DAC stall
#endif
  dacOut.begin(cfg);
  Serial.println(USE_I2S_DAC ? "audio out: PCM5102A over I2S" : "audio out: built-in DAC");

  audioLock = xSemaphoreCreateMutex();
  // Both of these make the library write silence 2 bytes at a time, which jams
  // the DAC; audioTask() writes the silence instead.
  player.setSilenceOnInactive(false);
  player.setAutoFade(false);
  player.setVolumeControl(outVolume);
  player.setVolume(volume);
  player.setAutoNext(true);
  if (!tracks.empty()) player.begin(0, false);  // load first track, paused

  // Core 0 is free with Wi-Fi off; the UI loop stays on core 1.
  xTaskCreatePinnedToCore(audioTask, "audio", 8192, nullptr, 5, nullptr, 0);
  needRedraw = true;
  if (cf::active && haveDisplay) cf::start();
#if USE_Y2K_UI
  if (!cf::active && haveDisplay) {
    // The Y2K UI draws through its own 30 KB band; the classic canvases aren't needed.
    delete rowCanvas;
    rowCanvas = nullptr;
    delete blockCanvas;
    blockCanvas = nullptr;
    y2kActive = y2k::begin();
    if (!y2kActive) Serial.println("Y2K UI: not enough RAM, using the plain UI");
    if (!y2kActive) {
      rowCanvas = new GFXcanvas16(SCR_W, ROW_H);
      blockCanvas = new GFXcanvas16(SCR_W, 96);
    }
  }
#endif
}

// ---------------- Serial debug ----------------
// Commands at 115200: p = play selected, n = next, j = toggle joystick log,
// t = toggle 440 Hz test tone, i = show each file's first audio bytes.
bool joyLog = false;
bool probeOn = false;  // serial 'm': measure the signal on PROBE_PIN
uint32_t lastProbe = 0;
#define PROBE_PIN 36   // VP: input-only ADC1 pin, unused by the player

// Prints where the audio data starts in each file and its first bytes.
// A real MP3 frame starts with FF Ex/Fx; anything else means the file isn't MP3.
void dumpFileInfo() {
  xSemaphoreTake(audioLock, portMAX_DELAY);
  for (auto &t : tracks) {
    File f = SD.open(t.path.c_str());
    if (!f) { Serial.printf("  %s: can't open\n", t.path.c_str()); continue; }
    uint8_t h[10];
    uint32_t start = 0;
    if (f.read(h, 10) == 10 && memcmp(h, "ID3", 3) == 0) start = 10 + synchsafe(h + 6);
    f.seek(start);
    uint8_t b[8] = {0};
    f.read(b, 8);
    Serial.printf("  %s: %u bytes, audio at %u: %02X %02X %02X %02X %02X %02X %02X %02X\n",
                  t.path.c_str(), (unsigned)f.size(), (unsigned)start, b[0], b[1], b[2], b[3], b[4],
                  b[5], b[6], b[7]);
    f.close();
  }
  xSemaphoreGive(audioLock);
}

void serialDebug() {
  static uint32_t lastJoy = 0, lastAudio = 0;
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == 'p' && !tracks.empty()) { playIndex(cursor); screen = NOW_PLAYING; needRedraw = true; }
    if (ch == 'n' && !tracks.empty()) { skip(+1); needRedraw = true; }
    if (ch == 'j') joyLog = !joyLog;
    if (ch == 't') { toneOn = !toneOn; Serial.printf("test tone %s\n", toneOn ? "on" : "off"); }
    if (ch == 'i') dumpFileInfo();
    if (ch == 'm') { probeOn = !probeOn; Serial.printf("probe %s\n", probeOn ? "on" : "off"); }
  }
  // Probe: a jumper from any point in the output stage to VP (GPIO36, input
  // only) shows whether the audio signal reaches that point.
  if (probeOn && millis() - lastProbe >= 500) {
    lastProbe = millis();
    int mn = 99999, mx = 0;
    long sum = 0;
    const int N = 2000;
    for (int k = 0; k < N; k++) {
      int v = analogReadMilliVolts(PROBE_PIN);
      mn = min(mn, v);
      mx = max(mx, v);
      sum += v;
    }
    Serial.printf("probe GPIO36: min %d mV, avg %ld mV, max %d mV, swing %d mV\n", mn, sum / N, mx, mx - mn);
  }
  if (joyLog && millis() - lastJoy >= 250) {
    lastJoy = millis();
    Serial.printf("joy x=%4d y=%4d sw=%d\n", analogRead(JOY_X), analogRead(JOY_Y), digitalRead(JOY_SW));
  }
  if (millis() - lastAudio >= 1000) {
    lastAudio = millis();
    static uint32_t lastBytes = 0, lastPcm = 0;
    uint32_t b = audioBytes, pcm = meter.pcmBytes;
    if (playing)
      Serial.printf("audio: mp3 %u B/s, pcm %u B/s, peak %d, active=%d, track=%d, vol=%.2f\n",
                    (unsigned)(b - lastBytes), (unsigned)(pcm - lastPcm), (int)meter.peak,
                    (int)player.isActive(), source.index(), volume);
    meter.peak = 0;
    lastBytes = b;
    lastPcm = pcm;
  }
}

void loop() {
  static uint32_t lastDraw = 0;
  static int lastIndex = -1;
  serialDebug();
  Dir d = pollDir();
  Click c = pollClick();
  if (d != NONE) Serial.printf("dir %d\n", (int)d);
  if (c != NO_CLICK) Serial.printf("click %d\n", (int)c);

  if (y2kActive) {
    y2k::update(d, c);
    y2k::tick();
    readBattery();
    delay(2);
    return;
  }

  if (cf::active && haveDisplay) {
    cf::update(d, c);
    cf::tick();
    readBattery();
    delay(5);
    return;
  }

  if (!tracks.empty()) {
    if (screen == LIBRARY) {
      if (d == UP && cursor > 0) { cursor--; marqueeStart = millis(); needRedraw = true; }
      if (d == DOWN && cursor < (int)tracks.size() - 1) { cursor++; marqueeStart = millis(); needRedraw = true; }
      if (d == RIGHT && playing) { screen = NOW_PLAYING; needRedraw = true; }
      if (c == SHORT_CLICK) { playIndex(cursor); screen = NOW_PLAYING; needRedraw = true; }
    } else {
      if (d == UP) { changeVolume(+VOLUME_STEP); needRedraw = true; }
      if (d == DOWN) { changeVolume(-VOLUME_STEP); needRedraw = true; }
      if (d == RIGHT) { skip(+1); needRedraw = true; }
      if (d == LEFT) { skip(-1); needRedraw = true; }
      if (c == SHORT_CLICK) { setPaused(playing); needRedraw = true; }
      // Hold click = back: works whichever way the joystick ends up mounted.
      if (c == LONG_CLICK) { cursor = source.index(); screen = LIBRARY; marqueeStart = millis(); needRedraw = true; }
    }
  }

  // Auto-advance changes the track behind our back; restart the marquee.
  if (source.index() != lastIndex) {
    lastIndex = source.index();
    marqueeStart = millis();
    needRedraw = true;
  }

  readBattery();

  // Redraw on input, and ~4x per second for marquee/progress.
  if (needRedraw || millis() - lastDraw > 250) {
    redraw();
    lastDraw = millis();
    needRedraw = false;
  }
  delay(10);
}
