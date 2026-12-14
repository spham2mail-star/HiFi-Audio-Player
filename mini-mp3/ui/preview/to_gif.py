import sys, struct
import numpy as np
from PIL import Image
data = open(sys.argv[1], 'rb').read()
n = 4 + 320 * 240 * 2
frames, durs = [], []
scale = int(sys.argv[3]) if len(sys.argv) > 3 else 2
for i in range(0, len(data), n):
    ms = struct.unpack_from('<i', data, i)[0]
    px = np.frombuffer(data, '<u2', 320 * 240, i + 4).reshape(320, 240)
    r = ((px >> 11) & 31) * 255 // 31; g = ((px >> 5) & 63) * 255 // 63; b = (px & 31) * 255 // 31
    im = Image.fromarray(np.stack([r, g, b], -1).astype(np.uint8)).resize((240 * scale, 320 * scale), Image.NEAREST)
    frames.append(im); durs.append(ms)
frames[0].save(sys.argv[2], save_all=True, append_images=frames[1:], duration=durs, loop=0)
print(len(frames), 'frames')
