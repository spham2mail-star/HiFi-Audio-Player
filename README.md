# High Fidelity Audio Player

A pocket MP3 player built around an ESP32, by Steven Pham.

The current build is the **perforated board prototype** (`mini-mp3/`): an ESP32 DevKit
soldered to a 50 x 70 mm perfboard with a PCM5102A DAC, a 2.0" IPS screen, a
clickable thumbstick and a LiPo battery, all in a 3D-printed case
(60 x 130 x 29 mm). It plays MP3s from a microSD card to wired earphones.

---

## Features

* **Hi-fi output:** PCM5102A I2S DAC (16-bit, 44.1 kHz) with its own 3.5 mm jack.
* **2.0" 240 x 320 IPS screen** (ST7789) with a custom animated UI:
  * Cross-stitch start screen that holds for 3 seconds.
  * Maroon "engraved print" Library and Now Playing screens with cream serif type.
  * Animated pixel-art covers (horse, rabbit, deer) drawn as two-tone engravings,
    and a small landscape strip with a rider crossing it.
  * Battery indicator top right on every screen.
* **Thumbstick navigation:** the stick moves a highlight, a press selects.
* **microSD library:** up to 300 MP3s in the card's root folder, named from their ID3 tags.
* **Battery powered:** 1200 mAh LiPo, USB-C charging, power switch.

---

## Hardware

| Part | Notes |
| --- | --- |
| ESP32 DevKit V1 (WROOM-32, USB-C) | Main board |
| GY-PCM5102 (PCM5102A) | I2S DAC with 3.5 mm jack |
| 2.0" ST7789 IPS TFT, 240 x 320, SPI | Screen |
| KY-023 style joystick module | Navigation + click |
| microSD module (HW-125) | Storage |
| 3.7 V 1200 mAh LiPo (603450, JST PH) | Battery |
| TP4056 (USB-C) | Charger |
| MT3608 (USB-C) | Boost to 5.0 V for VIN |
| Slide switch, 2 x 100k + 100 nF | Power switch, battery sense divider |
| 50 x 70 mm perfboard (18 x 24 holes) | Board |

### Pinout

| Function | GPIO |
| --- | --- |
| I2S DAC LCK / BCK / DIN | 25 / 26 / 32 |
| TFT SCK / MOSI (HSPI) | 14 / 13 |
| TFT CS / DC / RST / BL | 4 / 22 / 21 / 17 |
| SD SCK / MISO / MOSI / CS | 18 / 19 / 23 / 33 |
| Joystick X / Y / click | 35 / 34 / 27 |
| Battery sense | 39 (VN), through a 100k / 100k divider |

### Power

LiPo -> TP4056 -> slide switch -> MT3608 (set to 5.0 V before connecting) -> ESP32 VIN.
Charge through the TP4056's USB-C port. The ESP32's own USB-C is for flashing.

---

## Controls

| Screen | Stick | Press | Hold press |
| --- | --- | --- | --- |
| Library | Up / down moves the highlight | Play the song (or open Now Playing if it's already playing) | |
| Now Playing | Moves between Back, previous, play/pause, next, volume - and + | Use the highlighted button | Back to the Library |

---

## SD card

FAT32, MP3 files in the root folder (subfolders are skipped). The player reads the
title, artist and album from each file's ID3 tags, or uses the file name if there are
none, so `Artist - Title.mp3` is a good naming scheme. 44.1 kHz stereo, 128-320 kbps
works best.

---

## Building the firmware

1. Arduino IDE, Boards Manager: **esp32 by Espressif** 3.x, board *ESP32 Dev Module*.
2. Tools > Partition Scheme: **Huge APP (3MB No OTA)**.
3. Libraries: **Adafruit GFX**, **Adafruit ST7735 and ST7789**, plus
   [arduino-audio-tools](https://github.com/pschatzmann/arduino-audio-tools) and
   [arduino-libhelix](https://github.com/pschatzmann/arduino-libhelix) (add as ZIP).
4. Open `mini-mp3/mini-mp3.ino` and upload. Serial monitor at 115200 baud.

Settings at the top of the sketch: `TFT_ROTATION` (2 = flipped for the case),
`JOY_SWAP_XY` / `JOY_INVERT_X` / `JOY_INVERT_Y` (stick direction), `USE_I2S_DAC`.

---

## Repository layout

| Path | What it is |
| --- | --- |
| `mini-mp3/mini-mp3.ino` | Player firmware |
| `mini-mp3/y2k_ui.h` | Screen UI (drawn live in 64-row strips) |
| `mini-mp3/*_assets.h` | Generated fonts, sprites and artwork |
| `mini-mp3/ui/` | Asset generators, source art and a PC preview of the UI |
| `mini-mp3/cad/` | Parametric case model |
| `mini-mp3/perfboard/` | Perfboard layout |
| `sketch_*.ino` | Earlier OLED + button test sketches |

---

## Fonts

Rye, Old Standard TT and Great Vibes are used under the SIL Open Font License (see `mini-mp3/ui/fonts/`).
