# Mini MP3 Player

Quick side build: ESP32 DevKit V1 (USB-C, USB power) playing MP3s from microSD
through the ESP32's built-in DAC to a 3.5 mm jack, with an SSD1306 OLED menu
and a clickable joystick. Full plan, wiring and enclosure: see the project plan doc.

## Pinout

| Function | GPIO |
| --- | --- |
| DAC left / right | 25 / 26 (through the output stage: 470R, 22nF, 100uF, 10k bleed) |
| OLED SDA / SCL | 21 / 22 |
| SD SCK / MISO / MOSI / CS | 18 / 19 / 23 / 33 |
| Joystick VRx / VRy / SW | 35 / 34 / 27 (joystick powered from 3V3) |

## Build (Arduino IDE)

1. Boards Manager: **esp32 by Espressif**, version 3.x. Board: *ESP32 Dev Module*.
2. Tools > Partition Scheme: **Huge APP (3MB No OTA)**.
3. Libraries: install **Adafruit SSD1306** and **Adafruit GFX** from Library Manager.
   Download ZIPs of [arduino-audio-tools](https://github.com/pschatzmann/arduino-audio-tools)
   and [arduino-libhelix](https://github.com/pschatzmann/arduino-libhelix) and add them with
   Sketch > Include Library > Add .ZIP Library.
4. Open `mini-mp3/mini-mp3.ino` and upload. Serial monitor at 115200 lists the tracks found.

## SD card

FAT32, MP3 files in the root folder. The list shows the ID3 title (or the file name)
sorted A to Z; artist and album come from the ID3 tags.

## Controls

| Screen | Up / Down | Click | Hold click | Right | Left |
| --- | --- | --- | --- | --- | --- |
| Library | Scroll | Play song | | Now Playing | |
| Now Playing | Volume | Pause / resume | Back to Library | Next track | Previous track |

If directions come out rotated after mounting the joystick, change
`JOY_SWAP_XY`, `JOY_INVERT_X` and `JOY_INVERT_Y` at the top of the sketch.

## Safety

Volume starts at 25%. Don't wear the earphones at power-up; the firmware ramps
the DAC slowly, but the coupling caps can still thump.

## Serial debug

At 115200 baud the sketch logs joystick moves and clicks, plus playback stats while
a song plays. Send `p` to play the selected song, `n` for the next track and `j` to
toggle a live readout of the raw joystick values (handy for setting the flags above).
