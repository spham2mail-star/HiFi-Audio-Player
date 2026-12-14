# Case CAD (v3: fits the Dec 13 perfboard build)

`case.py` is the parametric model (CadQuery). `out/` has STEP files (open in
SolidWorks as editable solid bodies) and STLs for Cura. Edit the numbers at the
top of `case.py` and run `python case.py` to regenerate.

Outside size 60 x 130 x 29 mm, with the ESP32 and DAC soldered flat to the uncut
50 x 70 mm perfboard (18 x 24 holes, perfboard v3). The DAC jack pokes out the right-hand
wall (seen from the screen); the TFT sits with its pin header at the bottom, matching the
current UI rotation. Positions marked "photo est" were scaled from build photos: measure and edit.

| Edge | What |
| --- | --- |
| Top | ESP32 USB-C (flashing) |
| Front | TFT window (top), joystick (bottom) |
| Bottom | TP4056 charge port, SD card slot |
| Right side | Headphone jack (upper), power slide switch (lower) |

Inside, front to back: TFT -> perfboard -> ESP32 + DAC soldered flat ->
MT3608 on the back. Under the joystick: LiPo flat on the back, with the TP4056
and SD module taped on top of it, pushed against the bottom wall guides.

| File | Cura orientation |
| --- | --- |
| front_shell | Face down |
| back_shell | Open side up |
| thumb_cap | Face (dish) down, 0.12 mm layers, supports touching build plate inside the dish; sand the face smooth |
| socket_test | Flat down |
| coupon_tft, coupon_hook_front/_back | As the shells; print these first |

Cura (Ender 3 V2, PLA): 0.2 mm layers, 3 walls, 20% gyroid, 210-215 C, bed 60 C,
no supports. Front shell about 3 h, back shell about 2.5 h (estimate).
Enable "Print Thin Walls"; Z seam "Sharpest Corner"; brim 3 mm on the shells (PLA corners lift on a 130 mm part).

Estimated sizes to measure when the parts arrive: TFT module (36 x 58 x 4,
active-area offset `ACT_DY`), PCM5102A board (20 x 32, jack position), TP4056
(17 x 26), MT3608 (17 x 37 x 6), slide switch. The interference check finds no
overlaps between the shells and these module envelopes.
