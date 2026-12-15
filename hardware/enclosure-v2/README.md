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
