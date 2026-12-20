"""Compare a relit map's light with its 1.1 light, per facing, and warn where they differ.

q3map2 today relights most 1.1 maps much as they shipped (dm_fort), but not all: dm_newtown's 1.1 light is
orange and falls from high in the north-east, so its north-facing walls are the bright ones, while the
relight from the same sky shaders puts the orange sun in the south. The sky shader's sun was changed after
1.1's compile. Brighter bounce, sky light or a colour grade cannot move light to the other side of a
house; the fix is a compile-only sky shader in the map's map.py with the sun 1.1 had (see the README).

For up, down, north, south, east and west, the area-weighted mean lightmap colour of the lit surfaces
facing that way is measured in both BSPs (1.1's internal 128x128 lightmaps; the relight's external
maps/<map>/lm_*.tga, where a surface's lightmap number is the file's and the odd files are deluxe maps).
A facing whose light above the minimum light is off by more than a factor 1 + `tolerance` is reported as a
warning. The bar is wide on purpose: remastered geometry shifts the means by itself (dm_fort's round
palisade logs and bevels put part of each wall's area in its own shade: its vertical facings read 0.62 to
0.72 of 1.1's although the map looks like its 1.1), while a wrong sun moves them by 2 to 5 (dm_newtown). New lightmapped outdoor surfaces move them too: dm_lake's
pine branches (as models) and terrain slopes warn on one facing although each of 1.1's own shaders keeps
its light pattern. Comparing only shaders both maps share is worse: those are mostly the hidden or shaded
leftovers of the replaced ground. A warning means: look at the pictures and at the sky shaders.

The light is measured above a floor, 1.1's minimum light (FLOOR, 13, by default): a map whose 1.1 floor is
another gives its own as LIGHT_FLOOR in its map.py (dm_ghosttown: 9.9, its _ambient 9 on the faces no light
reaches), else a facing lit little above the floor reads far off (dm_steamboat: 15 against 19 alone is x0.45).

    lightcheck.py MAP.bsp LIGHTMAP_DIR ORIGINAL_1.1.bsp [FLOOR]
"""
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

LIGHTMAPS, DRAWVERTS, DRAWINDEXES, SURFACES = 14, 10, 11, 13
FACINGS = ("up", "down", "N", "S", "E", "W")
AXES = np.array([[0, 0, 1], [0, 0, -1], [0, 1, 0], [0, -1, 0], [1, 0, 0], [-1, 0, 0]], float)
FLOOR = 13.0


def lump(b, i):
    o, n = struct.unpack_from("<ii", b, 8 + 8 * i)
    return b[o:o + n]


def facing_means(b, lightmap):
    """area-weighted mean lightmap colour per facing (weights n_k^2) and the area per facing;
    lightmap(k) gives lightmap k as an HxWx3 array or None"""
    verts = np.frombuffer(lump(b, DRAWVERTS), np.float32).reshape(-1, 11)
    idx = np.frombuffer(lump(b, DRAWINDEXES), np.int32)
    sb = lump(b, SURFACES)
    acc, wsum = np.zeros((6, 3)), np.zeros(6)
    for s in range(len(sb) // 104):
        _, _, typ, fv, nv, fi, ni, lmn = struct.unpack_from("<8i", sb, s * 104)
        lm = lightmap(lmn) if typ in (1, 3) and lmn >= 0 and ni else None
        if lm is None:
            continue
        n = verts[fv:fv + nv, 7:10].mean(0)
        if np.linalg.norm(n) < 1e-6:
            continue
        n /= np.linalg.norm(n)
        tri = idx[fi:fi + ni].reshape(-1, 3) + fv
        P, uv = verts[tri][:, :, 0:3], verts[tri][:, :, 5:7].mean(1)
        area = 0.5 * np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1)
        h, w = lm.shape[:2]
        col = lm[np.clip((uv[:, 1] * h).astype(int), 0, h - 1), np.clip((uv[:, 0] * w).astype(int), 0, w - 1)]
        fw = np.maximum(AXES @ n, 0) ** 2
        acc += fw[:, None] * (col * area[:, None]).sum(0)[None]
        wsum += fw * area.sum()
    return acc / np.maximum(wsum, 1)[:, None], wsum


def check(bsp_path, lm_dir, old_bsp, floor=FLOOR, tolerance=1.0, report=print):
    """report 1.1's and the relight's light per facing; returns the facings that differ"""
    files = sorted(Path(lm_dir).glob("lm_*.tga"))
    cache = {}

    def new_lm(k):
        if k >= len(files) or k % 2:
            return None
        if k not in cache:
            cache[k] = np.asarray(Image.open(files[k]).convert("RGB")).astype(float)
        return cache[k]

    old_lms = np.frombuffer(lump(old_bsp, LIGHTMAPS), np.uint8).reshape(-1, 128, 128, 3).astype(float)
    new_m, new_a = facing_means(Path(bsp_path).read_bytes(), new_lm)
    old_m, old_a = facing_means(old_bsp, lambda k: old_lms[k] if k < len(old_lms) else None)
    off, lines = [], []
    for i, f in enumerate(FACINGS):
        # light above the ambient floor; a facing darker than the floor counts as none, not negative
        a, b = max(old_m[i].mean() - floor, 0), max(new_m[i].mean() - floor, 0)
        ratio = (b + 1) / (a + 1)
        bad = old_a[i] > 1e4 and new_a[i] > 1e4 and a > 3 and abs(np.log(ratio)) > np.log(1 + tolerance)
        off += [f] if bad else []
        lines.append(f"  {f:4s} 1.1 {np.round(old_m[i], 1)}  relight {np.round(new_m[i], 1)}  x{ratio:.2f}"
                     + ("  <-- differs" if bad else ""))
    report("light check per facing (mean lightmap colour of lit surfaces):\n" + "\n".join(lines) +
           (f"\nWARNING light differs from 1.1 on {', '.join(off)}: check the sky shaders' suns" if off else ""))
    return off


if __name__ == "__main__":
    check(sys.argv[1], sys.argv[2], Path(sys.argv[3]).read_bytes(),
          floor=float(sys.argv[4]) if len(sys.argv) > 4 else FLOOR)
