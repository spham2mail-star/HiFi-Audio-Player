# Firmware

Arduino firmware for the player: an ESP32 DevKit V1 (USB-C) playing MP3s from microSD through a
PCM5102A I2S DAC (or the ESP32's built-in DAC for breadboard tests) to a 3.5 mm
jack, with a 2.0" ST7789 240x320 IPS screen, a clickable joystick and a LiPo battery.

## Pinout

| Function | GPIO |
| --- | --- |
| Built-in DAC left / right | 25 / 26 (output stage: 2 x 220R in series, 100uF, 10k bleed) |
| I2S DAC LCK / BCK / DIN | 25 / 26 / 32 (`USE_I2S_DAC 1`) |
| TFT SCL / SDA (HSPI) | 14 / 13 |
| TFT CS / DC / RES / BLK | 4 / 22 / 21 / 17 (TFT VCC 3V3) |
| Battery sense | 39 (LiPo + through 100k/100k divider to GND) |
| SD SCK / MISO / MOSI / CS | 18 / 19 / 23 / 33 |
| Joystick VRx / VRy / SW | 35 / 34 / 27 (joystick powered from 3V3) |

## Power

LiPo 603450 (JST PH) -> TP4056 charger module (B+ / B-) -> slide switch ->
MT3608 boost (set to 5.0 V with its trimmer **before** connecting) -> ESP32 VIN.
GND common. Charge through the TP4056's own USB port; the ESP32's USB-C is for
flashing. Don't power from the boost and the ESP32's USB at the same time.

## Display

If colours look like a photo negative, set `TFT_INVERT false`. `TFT_ROTATION` is 2
for the case (screen flipped 180 degrees); use 0 on the breadboard if it shows upside down.

## PCM5102A I2S DAC

The built-in DAC is 8-bit and hisses. A PCM5102A board (for example GY-PCM5102,
with its own 3.5 mm jack) replaces it and the whole passive output stage. Set
`#define USE_I2S_DAC 1` at the top of the sketch, pull the output-stage wires off
D25/D26, and wire the board:

| Board pin | Connect to |
| --- | --- |
| VCC | VIN (5 V) |
| GND | GND |
| LCK | GPIO25 |
| BCK | GPIO26 |
| DIN | GPIO32 |
| SCK (or SCL) | GND (the chip then makes its own clock) |
| FMT, FLT, DMP | GND, unless solder pads on the back already set them |
| XMT | 3V3 (unmutes the output), unless a pad on the back already sets it |

The PCM5102A is much louder than the built-in DAC, so the sketch caps its gain
(`I2S_MAX_GAIN`) for IEMs. Start with the earphones out and the volume low.

**Never** use a MAX98357A here: it is a bridged speaker amp, and a headphone jack
would short one of its outputs to ground.

## Build (Arduino IDE)

1. Boards Manager: **esp32 by Espressif**, version 3.x. Board: *ESP32 Dev Module*.
2. Tools > Partition Scheme: **Huge APP (3MB No OTA)**.
3. Libraries: install **Adafruit ST7735 and ST7789 Library** and **Adafruit GFX** from Library Manager.
   Download ZIPs of [arduino-audio-tools](https://github.com/pschatzmann/arduino-audio-tools)
   and [arduino-libhelix](https://github.com/pschatzmann/arduino-libhelix) and add them with
   Sketch > Include Library > Add .ZIP Library.
4. Open `hifi-player/hifi-player.ino` and upload. Serial monitor at 115200 lists the tracks found.

## SD card

FAT32, MP3 files in the root folder (subfolders are skipped). Title, artist and album
come from the ID3 tags, or the file name if there are none (`Artist - Title.mp3`).
The seven songs in the song table at the bottom of `y2k_ui.h` get their own covers and
come first; the rest follow A to Z and reuse the covers.

## Controls

The stick moves a highlight and a press uses it.

| Screen | Stick | Press | Hold press |
| --- | --- | --- | --- |
| Library | Up / down moves the highlight | Play the song (opens Now Playing if it is already playing) | |
| Now Playing | Moves between Back (top left), previous, play/pause, next, volume - / + | Use the highlighted button | Back to Library |

If directions come out rotated after mounting the joystick, change
`JOY_SWAP_XY`, `JOY_INVERT_X` and `JOY_INVERT_Y` at the top of the sketch (in the case:
no swap, Y inverted). The UI itself is described in [`tools/ui-assets/README.md`](../tools/ui-assets/README.md).

## Safety

Volume starts at 25%. Don't wear the earphones at power-up; the firmware ramps
the DAC slowly, but the coupling caps can still thump.

## Serial debug

At 115200 baud the sketch logs joystick moves and clicks, the battery divider reading
every 10 s, plus playback stats while a song plays. Send `p` to play the selected song, `n` for the next track and `j` to
toggle a live readout of the raw joystick values (handy for setting the flags above).
`t` toggles a 440 Hz test tone, `i` prints each file's header bytes, and `m` reads the
voltage on VP (GPIO36) twice a second: put a jumper from VP to any point in the
output stage to see whether the signal gets there.
