#!/bin/sh
# Usage: GFX=/path/to/Adafruit-GFX-Library/src ./build.sh   -> preview.gif
set -e
cd "$(dirname "$0")"
g++ -std=gnu++17 -O2 -DARDUINO=100 -Istubs -I"$GFX" -I../../../firmware/hifi-player preview.cpp "$GFX/Adafruit_GFX.cpp" -o /tmp/y2k_preview
/tmp/y2k_preview /tmp/y2k_frames.bin
python3 to_gif.py /tmp/y2k_frames.bin preview.gif
