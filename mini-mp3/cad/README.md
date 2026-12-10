# Case CAD

`case.py` is the parametric model (CadQuery). `out/` has STEP files (open in
SolidWorks; they import as solid bodies you can edit with features) and STLs for Cura.
Edit the numbers at the top of `case.py` and run `python case.py` to regenerate.

| File | What | Cura orientation |
| --- | --- | --- |
| front_shell | Face, OLED window, joystick opening, jack + USB-C cutouts | Face down on the bed |
| back_shell | Back, snap hooks, SD slot, clamp ribs | Open side up |
| thumb_cap | Low-profile joystick cap | Flat top down |
| socket_test | Three cap sockets, 1.2 / 1.3 / 1.4 mm (1 / 2 / 3 notches) | Flat down |
| coupon_oled | OLED window, locators and clips cut from the front shell | Face down |
| coupon_hook_front / _back | One hook and its window | As the shells |

Layout (front view): OLED top, joystick bottom, 3.5 mm jack and USB-C on the top
edge, SD card slot on the bottom edge. Outside size 60 x 120 x 28 mm.

Cura (Ender 3 V2, PLA): 0.2 mm layers, 3 walls, 20% gyroid, 210-215 C nozzle,
60 C bed, no supports needed. Thumb cap at 0.12 mm layers.

Interference check: the shells, OLED, joystick board, perfboard, ESP32 (on 8.5 mm
female headers), SD module and jack envelopes don't overlap in the closed case.
Keep perfboard parts within 21 mm of the board's centre line (the outer 1.5 mm
strips are clamped by ribs).
