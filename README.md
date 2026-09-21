# ESP32 Audio Player Project

---

## Project Overview

This project implements a custom-built digital audio and MP3 playback system powered by an ESP32 microcontroller. It features an OLED display interface, micro-SD card storage for media files, and I2S digital audio output controlled via physical tactile buttons or a joystick interface with Spotify-style scrolling lyrics.

---

## Features & Capabilities

* **Audio Streaming via I2S:** Streams MP3 files directly from an SD card to an external DAC using I2S protocol (`BCLK`, `LRC`, and `DOUT` pins).


* **OLED Screen Integration:** Utilizes an Adafruit SSD1306 128x64 display over I2C to show system status, track titles, playlists, and dynamic UI elements.


* **Interactive Controls:** Supports physical navigation buttons for play/pause, next track, and previous track actions, as well as an analog joystick configuration for menu scrolling and volume control.


* **Dynamic UI & Lyrics Display:** Implements playlist menus, track selection screens, and a mock synchronized scrolling lyrics view.



---

## Hardware Pinout Configuration

### OLED Display (I2C)

* **OLED_SDA:** Pin 21


* **OLED_SCL:** Pin 14



### Control Buttons / Inputs

* **Play / Pause Button:** Pin 4 (configured with internal pull-up)


* **Previous Track Button:** Pin 5 (configured with internal pull-up)


* **Next Track Button:** Pin 15 (configured with internal pull-up)


* *(Alternative Joystick Setup)*: Horizontal Axis (`JOY_X`) on Pin 35, Vertical Axis (`JOY_Y`) on Pin 34, and Click Switch (`JOY_SW`) on Pin 15.



### MicroSD Card & Audio DAC

* **SD Card Chip Select (SD_CS):** Pin 33


* **I2S LRC (Left/Right Clock):** Pin 25


* **I2S BCLK (Bit Clock):** Pin 26


* **I2S DOUT (Data Out):** Pin 22



---

## Required Dependencies & Libraries

To compile and run this project in Arduino IDE or PlatformIO, ensure the following libraries are installed (as shown in your environment setup):

* `Adafruit_BusIO`

* `Adafruit_GFX`

* `Adafruit_SSD1306`

* `ESP32-audioI2S` (Audio library for handling MP3 decoding and streaming over I2S)
