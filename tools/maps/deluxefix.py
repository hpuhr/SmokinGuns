"""Mend the deluxe maps' luxels that hold no usable light direction.

Where q3map2 lights a luxel by _minlight (or ambient) alone, its deluxe map holds no direction, or one
along the surface. Daemon shades a lightmapped surface by its normal against that direction, so those
luxels come out black where 1.1 shows the minimum light (dm_lago: the undersides of the shaft's
ledges, about 73k luxels per map). They get the surface's normal. Found and first written in
dm_lago/map.py; build.py runs it after every light.

q3map2 also stores identical lightmap blocks once, and surfaces of different facing then share one deluxe
block: br_farm's mine walls and dm_lago's plank walls read the "up" of a floor elsewhere and render black
in luxel-stepped patches. So a luxel is checked against every triangle on it (tiny curved surfaces, wheel
rims, fit several facings into one luxel); where the direction is bad for any of them it gets the mean of
their normals, turned to one side (Daemon turns a normal that faces away from the light). A surface that
shares luxels with one of more than about 35 degrees other facing elsewhere reads that one's directions
on its whole block: there a direction that leaves it under 0.3 (below which Daemon no longer restores the
lightmap's brightness) is mended too, and so is the block's padding next to it, which bilinear filtering
reads. Luxels of other surfaces come out as before.

patches=True (--patches) also mends the patches' luxels, tessellated here as the engine does (du_highnoon:
the flat patches round the cellar vaults, lit by _minlight alone, held no direction and rendered black).
build.py's light stage runs without it, its package stage with it on the package's copy of the lightmaps.

    deluxefix.py MAP.bsp LIGHTMAP_DIR [--dry] [--patches]
"""
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

FAR = 4  # units between the world points two triangles map a luxel to, beyond which they share it by collapse


def around(a):
    """the sums over the 3x3 luxels around each luxel of an H x W x C array"""
    p = np.pad(a, ((1, 1), (1, 1), (0, 0)))
    h, w = a.shape[:2]
    return sum(p[y:y + h, x:x + w] for y in range(3) for x in range(3))


def patch_mesh(cp, width, height, steps=8):
    """a patch's control points (bsp vertices, width x height) as vertices and triangles: each 3x3 block a
    biquadratic Bezier patch, steps x steps quads (the vertex columns all interpolated alike)"""
    cp = cp.reshape(height, width, -1)
    t = np.linspace(0, 1, steps + 1)
    basis = np.stack([(1 - t) ** 2, 2 * t * (1 - t), t ** 2], 1)
    g = np.arange((steps + 1) ** 2).reshape(steps + 1, steps + 1)
    quad = np.stack([g[:-1, :-1], g[:-1, 1:], g[1:, 1:], g[1:, :-1]], -1).reshape(-1, 4)
    one = np.concatenate([quad[:, [0, 1, 2]], quad[:, [0, 2, 3]]])
    verts, tris = [], []
    for i in range(0, height - 2, 2):
        for j in range(0, width - 2, 2):
            tris.append(one + sum(len(v) for v in verts))
            verts.append(np.einsum("ua,vb,abf->uvf", basis, basis, cp[i:i + 3, j:j + 3]).reshape(-1, cp.shape[2]))
    return np.concatenate(verts), np.concatenate(tris)


def fix(bsp_path, lm_dir, dry=False, patches=False):
    """give the bad deluxe luxels of every lightmapped surface the surface's normal; returns their number"""
    b = Path(bsp_path).read_bytes()
    lump = [struct.unpack_from("<ii", b, 8 + 8 * i) for i in range(17)]
    verts = np.frombuffer(b[lump[10][0]:lump[10][0] + lump[10][1]], np.float32).reshape(-1, 11)
    index = np.frombuffer(b[lump[11][0]:lump[11][0] + lump[11][1]], np.int32)
    tris = {}  # lightmap file number: triangles (vertex numbers) of each surface
    extra = []  # the patches' tessellated vertices, numbered on after the bsp's
    for k in range(lump[13][1] // 104):
        s = struct.unpack_from("<12i", b, lump[13][0] + k * 104)
        if s[2] in (1, 3) and s[7] >= 0 and s[6]:
            tris.setdefault(s[7], []).append(index[s[5]:s[5] + s[6]].reshape(-1, 3) + s[3])
        elif patches and s[2] == 2 and s[7] >= 0:
            width, height = struct.unpack_from("<2i", b, lump[13][0] + k * 104 + 96)
            v, t = patch_mesh(verts[s[3]:s[3] + s[4], :10].astype(np.float64), width, height)
            tris.setdefault(s[7], []).append(t + len(verts) + sum(len(x) for x in extra))
            extra.append(np.pad(v, ((0, 0), (0, 1))).astype(np.float32))
    if extra:
        verts = np.concatenate([verts] + extra)
    changed = 0
    for lm, surfs in tris.items():
        f = Path(lm_dir) / f"lm_{lm + 1:04d}.tga"  # the deluxe map follows its lightmap
        if not f.exists():
            continue
        deluxe = Image.open(f)
        w, h = deluxe.size
        pix = np.asarray(deluxe.convert("RGB")).astype(np.float32)
        d = pix / 127.5 - 1
        length = np.linalg.norm(d, axis=2)
        unit = d / np.maximum(length, 1e-6)[..., None]
        last = np.zeros((h, w, 3), np.float32)  # the normal of the last triangle drawn on a luxel
        first = np.zeros((h, w, 3), np.float32)  # that of the first one drawn on it
        nsum = np.zeros((h, w, 3), np.float32)  # the normals on it, turned to the first's side
        count = np.zeros((h, w), np.int32)
        worst = np.ones((h, w), np.float32)  # the smallest |dot(direction, normal)| of those
        where = np.zeros((h, w, 3), np.float32)  # the first one's point in the world at the luxel
        far = np.zeros((h, w), bool)  # another surface's lies elsewhere: a collapsed lightmap block
        owner = np.full((h, w), -1, np.int32)  # the first one's surface
        units = []  # a flat surface is drawn at once; a curved one triangle by triangle
        for k, t in enumerate(surfs):
            normals = verts[t, 7:10].mean(1)
            normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-6)
            if np.abs(normals - normals[0]).max() < 1e-3:
                units.append((k, t, normals))
            else:
                units += [(k, t[i:i + 1], normals[i:i + 1]) for i in range(len(t))]
        drawn = []  # (surface, luxel window, its luxels there)
        for k, t, normals in units:
            uv = verts[t, 5:7] * (w, h) - 0.5
            x0, y0 = np.maximum(np.floor(uv.reshape(-1, 2).min(0)).astype(int) - 1, 0)
            x1, y1 = np.minimum(np.ceil(uv.reshape(-1, 2).max(0)).astype(int) + 2, (w, h))
            if x1 <= x0 or y1 <= y0:
                continue
            ids = Image.new("I", (x1 - x0, y1 - y0), 0)
            draw = ImageDraw.Draw(ids)
            for i, p in enumerate(uv - (x0, y0)):
                draw.polygon([tuple(q) for q in p], fill=i + 1, outline=i + 1)
            ids = np.asarray(ids)
            on = ids > 0
            if not on.any():
                continue
            n = normals[ids[on] - 1]
            drawn.append((k, (slice(y0, y1), slice(x0, x1)), on))
            # the world point each triangle maps the luxel to (its centroid where its lightmap is a dot)
            tuv, txyz = (uv - (x0, y0))[ids[on] - 1], verts[t[ids[on] - 1], 0:3]
            e1, e2, q = tuv[:, 1] - tuv[:, 0], tuv[:, 2] - tuv[:, 0], np.argwhere(on)[:, ::-1] - tuv[:, 0]
            det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
            ok = np.abs(det) > 1e-6
            det = np.where(ok, det, 1)
            b1 = (q[:, 0] * e2[:, 1] - q[:, 1] * e2[:, 0]) / det
            b2 = (e1[:, 0] * q[:, 1] - e1[:, 1] * q[:, 0]) / det
            pos = np.where(ok[:, None], txyz[:, 0] + b1[:, None] * (txyz[:, 1] - txyz[:, 0])
                           + b2[:, None] * (txyz[:, 2] - txyz[:, 0]), txyz.mean(1))
            sub = (slice(y0, y1), slice(x0, x1))
            new = on & (count[sub] == 0)
            far[sub][on] |= ((count[sub][on] > 0) & (owner[sub][on] != k)
                             & (np.linalg.norm(pos - where[sub][on], axis=1) > FAR))
            where[sub][on] = np.where((count[sub][on] == 0)[:, None], pos, where[sub][on])
            owner[sub][new] = k
            first[sub][new] = normals[ids[new] - 1]
            side = np.where((n * first[sub][on]).sum(1, keepdims=True) < 0, -1, 1)
            last[sub][on] = n
            nsum[sub][on] += n * side
            count[sub] += on
            worst[sub][on] = np.minimum(worst[sub][on], np.abs((unit[sub][on] * n).sum(1)))
        spread = np.linalg.norm(nsum, axis=2)
        # a surface that shares luxels with one of another facing elsewhere reads that one's directions on
        # all its luxels, not only on those both draw on: q3map2 stored the whole block once
        collapsed = far & (spread < 0.95 * count)
        moved = {k for k, sub, on in drawn if (on & collapsed[sub]).any()}
        alien = np.zeros((h, w), bool)
        for k, sub, on in drawn:
            if k in moved:
                alien[sub] |= on
        bad = (count > 0) & ((length < 0.5) | (worst < 0.05) | (alien & (worst < 0.3)))
        mean = nsum / np.maximum(spread, 1e-6)[..., None]
        n = np.where(((count > 1) & (spread > 0.5))[..., None], mean, last)
        out = pix.copy()
        out[bad] = np.clip((n[bad] + 1) * 127.5, 0, 255).round()
        # bilinear filtering also reads the block's padding next to them, which holds the other one's
        # directions too: it gets the mean of the mended directions around it
        a = alien[..., None]
        ring = (count == 0) & (around(a.astype(np.float32))[..., 0] > 0)
        if ring.any():
            fixed = out / 127.5 - 1
            fixed /= np.maximum(np.linalg.norm(fixed, axis=2, keepdims=True), 1e-6)
            nd, nn = around(fixed * a), around(n * a)
            nd_len = np.linalg.norm(nd, axis=2)
            nn /= np.maximum(np.linalg.norm(nn, axis=2, keepdims=True), 1e-6)
            pad = ring & (nd_len > 0.1) & ((length < 0.5) | (np.abs((unit * nn).sum(2)) < 0.3))
            out[pad] = np.clip((nd[pad] / nd_len[pad][:, None] + 1) * 127.5, 0, 255).round()
            bad |= pad
        bad &= (out != pix).any(2)  # count only the luxels that change: a second run changes none
        if bad.any() and not dry:
            Image.fromarray(out.astype(np.uint8)).save(f, orientation=deluxe.info.get("orientation", -1))
        changed += int(bad.sum())
    return changed


if __name__ == "__main__":
    print(fix(sys.argv[1], sys.argv[2], dry="--dry" in sys.argv, patches="--patches" in sys.argv))
