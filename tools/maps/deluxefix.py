"""Mend the deluxe maps' luxels that hold no usable light direction.

Where q3map2 lights a luxel by _minlight (or ambient) alone, its deluxe map holds no direction, or one
along the surface. Daemon shades a lightmapped surface by its normal against that direction, so those
luxels come out black where 1.1 shows the minimum light (dm_lago: the undersides of the shaft's
ledges, about 73k luxels per map). They get the surface's normal. Found and first written in
dm_lago/map.py; build.py runs it after every light.

    deluxefix.py MAP.bsp LIGHTMAP_DIR [--dry]
"""
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def fix(bsp_path, lm_dir, dry=False):
    """give the bad deluxe luxels of every lightmapped surface the surface's normal; returns their number"""
    b = Path(bsp_path).read_bytes()
    lump = [struct.unpack_from("<ii", b, 8 + 8 * i) for i in range(17)]
    verts = np.frombuffer(b[lump[10][0]:lump[10][0] + lump[10][1]], np.float32).reshape(-1, 11)
    index = np.frombuffer(b[lump[11][0]:lump[11][0] + lump[11][1]], np.int32)
    tris = {}  # lightmap file number: triangles (vertex numbers)
    for k in range(lump[13][1] // 104):
        s = struct.unpack_from("<12i", b, lump[13][0] + k * 104)
        if s[2] in (1, 3) and s[7] >= 0 and s[6]:
            tris.setdefault(s[7], []).append(index[s[5]:s[5] + s[6]].reshape(-1, 3) + s[3])
    changed = 0
    for lm, t in tris.items():
        f = Path(lm_dir) / f"lm_{lm + 1:04d}.tga"  # the deluxe map follows its lightmap
        if not f.exists():
            continue
        deluxe = Image.open(f)
        w, h = deluxe.size
        t = np.concatenate(t)
        ids = Image.new("I", (w, h), 0)
        draw = ImageDraw.Draw(ids)
        for i, tri in enumerate(t):
            draw.polygon([tuple(p) for p in verts[tri, 5:7] * (w, h) - 0.5], fill=i + 1, outline=i + 1)
        ids = np.asarray(ids)
        normals = verts[t, 7:10].mean(1)
        normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-6)
        pix = np.asarray(deluxe.convert("RGB")).astype(np.float32)
        d = pix / 127.5 - 1
        length = np.linalg.norm(d, axis=2)
        n = normals[np.maximum(ids - 1, 0)]
        bad = (ids > 0) & ((length < 0.5) | (np.abs((d * n).sum(2)) < 0.05 * np.maximum(length, 1e-6)))
        if bad.any() and not dry:
            pix[bad] = np.clip((n[bad] + 1) * 127.5, 0, 255)
            Image.fromarray(pix.round().astype(np.uint8)).save(f, orientation=deluxe.info.get("orientation", -1))
        changed += int(bad.sum())
    return changed


if __name__ == "__main__":
    print(fix(sys.argv[1], sys.argv[2], dry="--dry" in sys.argv))
