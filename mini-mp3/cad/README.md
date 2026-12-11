# Case CAD (v2: 2.0" TFT, PCM5102A, LiPo)

`case.py` is the parametric model (CadQuery). `out/` has STEP files (open in
SolidWorks as editable solid bodies) and STLs for Cura. Edit the numbers at the
top of `case.py` and run `python case.py` to regenerate.

Outside size 60 x 130 x 29 mm, with the ESP32 and DAC soldered flat to the perfboard
(`HDR_H = 2.5`). The perfboard is 18 x 24 holes (about 46.5 x 61.5 mm, `PB_W`, `PB_H`);
side fences on the front-shell ledges locate it. Measure the cut board and update both.

| Edge | What |
| --- | --- |
| Top | ESP32 USB-C (flashing), PCM5102A headphone jack |
| Front | TFT window (top), joystick (bottom) |
| Bottom | TP4056 charge port, SD card slot |
| Right side | Power slide switch |

Inside, front to back: TFT -> perfboard -> ESP32 + DAC soldered flat ->
MT3608 on the back. Under the joystick: LiPo flat on the back, with the TP4056
and SD module taped on top of it, pushed against the bottom wall guides.

| File | Cura orientation |
| --- | --- |
| front_shell | Face down |
| back_shell | Open side up |
| thumb_cap | Flat top down, 0.12 mm layers |
| socket_test | Flat down |
| coupon_tft, coupon_hook_front/_back | As the shells; print these first |

Cura (Ender 3 V2, PLA): 0.2 mm layers, 3 walls, 20% gyroid, 210-215 C, bed 60 C,
no supports. Front shell about 3 h, back shell about 2.5 h (estimate).

Estimated sizes to measure when the parts arrive: TFT module (36 x 58 x 4,
active-area offset `ACT_DY`), PCM5102A board (20 x 32, jack position), TP4056
(17 x 26), MT3608 (17 x 37 x 6), slide switch. The interference check finds no
overlaps between the shells and these module envelopes.
