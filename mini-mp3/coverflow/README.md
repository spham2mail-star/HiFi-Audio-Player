# Cover-flow UI (pre-rendered)

The album browser, track list and Now Playing screens are drawn on the PC ahead of time.
The ESP32 just copies the changed rectangles of each frame from the SD card to the screen,
so it doesn't need PSRAM.

## Make the screens

```
pip install pillow numpy mutagen
python render.py E:\                        # E:\ = the SD card, MP3s in its root
python render.py E:\ --photos C:\some\pics  # use your photos as album covers
```

- Albums come from each MP3's ID3 **album** tag. Files with no album go into
  "<artist> singles", or "Unsorted" when they have no artist tag either.
- Covers: the script never uses the real album art. With `--photos`, each album gets one of
  your photos (centre-cropped). Without it, each album gets generated abstract art.
- Run it again whenever the music on the card changes. It replaces `/cf` on the card.
- Size: about 1.4 MB per track plus 2 MB per album (6 demo albums with 32 tracks = 90 MB).

## Preview without the hardware

```
python render.py demo-card --demo        # made-up library
python simulate.py demo-card preview.gif --keys "W D W D W U C W D D W L W"
```

`simulate.py` plays the files the same way the firmware does, with a rough model of the
ESP32's SD (1.2 MB/s) and screen (4.8 MB/s) speed, so the GIF's timing is close to the device's.
The progress bar is only a stand-in in the GIF. Keys: U D L R = joystick, C = click,
H = hold, W = wait 3 s.

## Controls

| Screen | Up / Down | Click or Right | Left | Hold click |
|---|---|---|---|---|
| Albums | previous / next album | open album | back to Now Playing (resumes) | |
| Track list | pick track | play | back to albums | back to albums |
| Now Playing | volume | click: pause / play, right: next track | previous track | pause, back to track list |

There's no browsing while music plays: leaving Now Playing pauses it.

## How the files work

Every frame stores only the rectangles that changed since the frame before it, as big-endian
RGB565 (the ST7789's own byte order). Scene files hold a whole-screen frame, then the shimmer
loop (12 phases: one light band sweeps down the LED grid, then a ~2 s rest), then "settle" frames
that take any phase back to phase 0. Transitions always start and end at phase 0, so they
can also be stored as differences. The full format is in the header comment of `render.py`.

Speed: about 100–150 ms per full-screen frame, mostly SD reading. A 5-frame slide takes
roughly 0.5–0.7 s. The serial log prints each transition's real time (`cf: ... in N ms`).
