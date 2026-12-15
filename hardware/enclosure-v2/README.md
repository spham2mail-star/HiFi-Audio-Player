# Enclosure v2 (compact prototype): fit coupon

Small test prints of every new fit in the v2 case, printed and checked before the
full case is modelled. `coupon.py` is the parametric model (CadQuery); all part
sizes come from the v2 measurement sheet in the build plan. `exports/` has STEP
files (SolidWorks) and STLs (Cura), already turned to their print orientation.
`preview.py` renders `coupon-parts.png` and `coupon-sections.png`.

```
python coupon.py      # writes exports/
python preview.py     # writes the two PNGs (needs trimesh + shapely)
```

<p align="center">
  <img src="coupon-parts.png" alt="The coupon parts as they sit on the print bed" width="820">
  <img src="coupon-sections.png" alt="Sections through the key stack, the volume rocker and the microSD slot" width="820">
</p>

## What each piece tests

| Print | Tests | How to check |
| --- | --- | --- |
| `coupon_cradle` | Switch pockets 1 / 2 / 3 (+0 / +0.1 / +0.2 mm) with centre-post and pin holes | Press a switch into each pocket. Keep the number that holds it firmly without forcing. |
| `coupon_cap1-3` | Stem socket tight / middle / loose | Push each cap onto a switch. Keep the one that grips without splitting the boss. |
| `coupon_frame` | Face opening, cap height (0.8 mm proud), cradle snap, lid pocket | Snap the cradle in from the back, fit the caps. Keys should not rub the opening and should stop on the switch housing after 3.5 mm. |
| `coupon_lid_A` / `_B` | Dovetail slide and click, 0.1 / 0.2 mm per side | Slide in from the open end until it clicks. Keep the one that slides without rattling. |
| `coupon_rocker` + `_bar` | Volume rocker in the side wall | Solder two 6x6 tactiles on a 4 x 10 hole strip (legs in holes 2 + 4 and 7 + 9, rows 1 + 4). Drop the rocker in from inside, slide the strip down the rails. Each end should click its own button; the middle should click neither. |
| `coupon_sd` | microSD slot, finger dish, HW-125 tray | Lay the HW-125 (header removed) component side up, socket end against the wall. A card should lock with its end just under the dish and release with a fingernail push. |

## Cura (Ender 3 V2, black PLA)

0.2 mm layers (0.12 mm for the keycaps), 3 walls, 20% gyroid, no supports, no brim on
the small parts. Set Initial Layer Horizontal Expansion to -0.1 mm so the first layer
doesn't flare: the lids, caps and cradle are fit parts.

| File | Orientation (as exported) |
| --- | --- |
| frame | Face down |
| cradle | Plate down, pockets up |
| lid_A, lid_B | Outer face down |
| cap1-3 | Top down |
| rocker | Floor down |
| rocker_bar | Outer face down |
| sd | Floor down |

## Still to confirm

- `SD_SOCK_Y`: how far the card centre sits from the HW-125's centre line (set to 0).

# Full case (`chassis.py`, layout rev 3)

Landscape screen, 65.9 x 105.0 x 20.7 mm. Regenerate with `python chassis.py --all`
(fit check + export to `exports/case/`) and `python case_preview.py case-views.png
case-parts.png case-sections.png`. STLs are mirrored to real handedness and already
rotated for printing.

| Print | Qty | Orientation (as exported) | Notes |
| --- | --- | --- | --- |
| `front_shell` | 1 | Face down | 0.16 mm layers, 0.1 mm for the first 3 (screen lip). No supports. Sand the window cove lightly. |
| `back_lid` | 1 | Outer face down | Slides in from the bottom and clicks. |
| `switch_plate` | 1 | Plate down | 5 MX pockets, snaps into 4 clips in the shell. |
| `keycap` | 5 | Top up | 0.12 mm layers, tree supports under the stem boss. |
| `rocker` | 1 | On its side | Volume rocker, left wall. |
| `switch_cover` | 1 | On its side | Slide-switch cover, right wall. |
| `sd_support` | 1 | End wall down | Holds the HW-125's free end. |
| `sd_strut` | 1 | On its side | Carries the card-push load to the switch plate. |

Cura: 3 walls, ~15% gyroid, Initial Layer Horizontal Expansion -0.1 mm.

## Assembly order

1. Slide switch (pins trimmed to ~2 mm) into its fins, then press the cover on.
2. Rocker bar in from inside, then the tactile strip down its rails.
3. TFT face down into the frame (crush ribs hold the board).
4. ESP32, tilted in right edge first.
5. DAC: drop it in, slide it up so the jack enters its hole and the board sits between the left rail and the fin, behind the two stop tabs; then MT3608.
6. Battery, slid left under the rim.
7. TP4056, slid up into the USB-C opening.
8. HW-125, slid up into its rails; then `sd_support` under its free end.
9. Switch plate with switches, snapped into the clips; caps on.
10. `sd_strut`, then the lid from the bottom until it clicks.

Tape the battery against the DAC/MT3608 so the lid doesn't drag wires.

## Report back

Lip/glass/board fit, keys in the opening, plate snap, lid slide + click, USB-C,
headphone plug, SD click-in/out, rocker clicks, slide-switch cover, and how each board
seats (loose / tight / won't go in).
