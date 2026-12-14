// Builds the real y2k_ui.h on a PC and saves frames, so previews match the firmware.
//   see build.sh
#include "Arduino.h"
#include "Adafruit_GFX.h"
SerialStub Serial;
static uint32_t fakeNow = 0;
uint32_t millis() { return fakeNow; }

enum Dir { NONE, UP, DOWN, LEFT, RIGHT };
enum Click { NO_CLICK, SHORT_CLICK, LONG_CLICK };
struct Track { String path, title, artist, album, year; int style = 0; };
std::vector<Track> tracks;
bool playing = false;
volatile float playProgress = 0;
float volume = 0.25f;
const float VOLUME_MAX = 1.0f, VOLUME_STEP = 0.05f;
uint32_t volumeShownUntil = 0;
int batteryPct = 76;
int cur = 0;
int currentTrack() { return cur; }
int audioLevel() { return playing ? (int)(9000 + 7000 * sin(fakeNow * 0.013) * sin(fakeNow * 0.0021)) : 0; }
void playIndex(int i) { cur = i; playing = true; playProgress = 0; }
void setPaused(bool p) { playing = !p; }
void changeVolume(float d) { volume = std::min(VOLUME_MAX, std::max(0.0f, volume + d)); volumeShownUntil = fakeNow + 1500; }
void skip(int o) { cur = (cur + o + tracks.size()) % tracks.size(); playProgress = 0; }

static uint16_t screen[320 * 240];
void y2kPush(int y, uint16_t *buf, int w, int h) {
  for (int r = 0; r < h && y + r < 320; r++) memcpy(screen + (y + r) * 240, buf + r * w, w * 2);
}
#include "y2k_ui.h"

static FILE *out;
static void frame(int ms) {  // advance time and record one frame shown for ms
  fakeNow += ms;
  if (playing) playProgress = std::min(1.0f, playProgress + ms / 200000.0f);
  y2k::tick();
  fwrite(&ms, 4, 1, out);
  fwrite(screen, 2, 320 * 240, out);
}
static void run(int ms) { for (int t = 0; t < ms; t += 66) frame(66); }

int main(int argc, char **argv) {
  out = fopen(argc > 1 ? argv[1] : "frames.bin", "wb");
  if (argc > 2) {  // cover sheet: every style at 140 px, 3 moments each
    y2k::begin();
    y2k::initWest();
    for (int st = 0; st < y2k::NSTYLES; st++)
      for (int k = 0; k < 3; k++) {
        for (int y = 0; y < 320; y += y2k::BAND) {
          y2k::band->oy = y; y2k::band->noClip();
          y2k::band->fillScreen(0);
          y2k::drawCover(*y2k::band, 50, 90, 140, st, 1000 + k * 237, true);
          y2kPush(y, y2k::band->buf, 240, y2k::BAND);
        }
        int ms = 100; fwrite(&ms, 4, 1, out); fwrite(screen, 2, 320 * 240, out);
      }
    fclose(out);
    return 0;
  }
  const char *names[] = {"/Track 1.mp3", "/Track 2.mp3", "/Track 3.mp3", "/Lana Del Rey - Brooklyn Baby.mp3",
                         "/the feeling.mp3", "/Radiohead - Nude.mp3", "/bebe.mp3"};
  for (auto n : names) { Track t; t.path = n; t.title = String(n).substring(1); t.artist = "Unknown artist"; t.album = "Unknown album"; tracks.push_back(t); }
  std::reverse(tracks.begin(), tracks.end());  // the scan sorts by title; check the reorder
  y2k::applySongInfo();
  y2k::begin();
  run(5600);                       // boot: stitch-in, then a 3 s hold
  y2k::update(NONE, NO_CLICK);
  run(1500);
  for (int k = 0; k < 5; k++) { y2k::update(DOWN, NO_CLICK); run(700); }  // highlight walks down, list scrolls at the edge
  y2k::update(UP, NO_CLICK); run(800);
  y2k::update(NONE, SHORT_CLICK); run(4000);    // play
  y2k::update(RIGHT, NO_CLICK); run(700);       // highlight next
  y2k::update(NONE, SHORT_CLICK); run(3500);    // next song
  y2k::update(DOWN, NO_CLICK); run(700);        // highlight vol+
  y2k::update(NONE, SHORT_CLICK); run(500);
  y2k::update(NONE, SHORT_CLICK); run(900);
  y2k::update(UP, NO_CLICK); run(600);          // back to the transport row
  y2k::update(UP, NO_CLICK); run(900);          // highlight Back (top left)
  y2k::update(NONE, SHORT_CLICK); run(2000);    // back to the list
  y2k::update(UP, NO_CLICK); run(1200);
  y2k::update(UP, NO_CLICK); run(2000);
  fclose(out);
  return 0;
}
