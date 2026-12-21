"""Split a side-by-side 1.1|Daemon pair into tiles: each tile stacks the same region of 1.1 (top) over Daemon
(bottom) at 1:1, so colour or brightness differences per region are easy to see.
  pairtiles.py PAIR.jpg OUTPREFIX [cols]"""
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert("RGB")
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 2
w, h = im.size
hw = w // 2
tw = hw // cols
for c in range(cols):
    a = im.crop((c * tw, 0, (c + 1) * tw, h))
    b = im.crop((hw + c * tw, 0, hw + (c + 1) * tw, h))
    t = Image.new("RGB", (tw, 2 * h + 6), (255, 255, 255))
    t.paste(a, (0, 0)); t.paste(b, (0, h + 6))
    t.save(f"{sys.argv[2]}_{c}.png")
