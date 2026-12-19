#!/usr/bin/env python3
"""Lower the terrain of the HD skies to a common height above the horizon ("floating ground"), paint over spots,
and draw the suns and moons (tools/hdsky_sun.py).

    tools/hdsky_horizon.py fix [SKY...] [--install]   fix the skies (all when none given)
    tools/hdsky_horizon.py install SKY...             install what fix wrote
    tools/hdsky_horizon.py crops SKY...               1:1 check crops of a fixed sky
    tools/hdsky_horizon.py levels SKY... [--src hd|11]  bands for reading off the level line by eye
    tools/hdsky_horizon.py measure [SKY...] [--src hd|11]   terrain tops of the HD or the 1.1 skies
    tools/hdsky_horizon.py pano SKY... --out DIR [--src hd|11]  band panoramas -30..+50 degrees

After a rebuild of the HD sky package run `tools/hdsky_horizon.py fix --install`: it does all of the below to every
sky that needs it.

The image generator drew several HD skies with their level ground or water (lake, far shore, plain) and their
hills far above eye level, so that in game the ground shows above the maps' walls and roofs. The fix moves the
terrain down, it paints nothing: per azimuth, an elevation remap (the six faces to directions and back at the
faces' own size, bicubic, the cube's neighbours padded in, so the face edges stay seamless) that

  - puts the sky's level line H (top of level ground or water, by eye in LEVEL) at FLAT_CAP (0.5 degrees),
    squeezing the ground below it down to E0 (-60 degrees; nothing lower moves),
  - moves the terrain between H and its top T down with it, unchanged in size, squeezed only where T would still
    be above CAP (20 degrees),
  - zooms the sky above T out from the zenith to close the gap (column_map_sky): tan(z'/2) = K tan(z/2) for the
    zenith angle z, K per azimuth such that T goes to its new place and the zenith stays. The map is conformal:
    clouds keep their shape and only grow (by K, 1.6-1.8 at most, at the zenith), where recipe 1 stretched the
    band above the terrain in elevation only (up to 2.5x: towering, streaked clouds). The skies in SKY_MODE_OF
    keep recipe 1, where the zoom was no better in game.

T is the terrain's top from SegFormer (ADE20K, on the CPU: sky against land, the land connected to the ground),
taken as a smooth upper envelope over azimuth, so the remap has no shear between columns. Night skies (NIGHT)
also get their land above the level line darkened to the mean luminance of 1.1's land, darker still towards the
moon (backlit slopes) and less saturated, bluer (moonlight). SPOTS: things the generator left in a sky (valley2's
leaf) painted over first. Then hdsky_sun.draw() draws the sky's sun or moon where the maps' light comes from.

The cap: 1.1's distant mountain ranges top out at 17-25 degrees (valley 20, drydesertsky 19, rock 18,
alamosky 17.5, nrock 25), its level ground and water at or below 0; its 34-37 degree tops are near cliffs and
hillsides (dasky1, sorbin512, wald). CAP = 20 keeps every HD sky that matched 1.1 as it is.

fix reads the installed faces (build/hdpkg/.../sghd_src.dpkdir), or the HD sky pipeline's lossless PNGs where
they are the same picture, writes WORK/out/<sky>/, measures a remapped sky again (WORK/check/<sky>/band_*.jpg) and
keeps the numbers in WORK/state.json; install backs the installed faces up to WORK/backup/<sky>/<sha of rt>/ (never
overwritten) and copies the new ones in. A sky whose installed faces are this tool's output of the current RECIPE
is skipped; one of an older recipe is made again from its originals (state: "backup"), so the tool can be run
again after a rebuild of the skies or a change of the recipe: a new drawing has no LEVEL (or SPOTS) entry and gets
only its top capped until its level line is read off the bands of the levels command and added to LEVEL. Needs
torch, transformers, cv2, scipy (the image_ai venv).
"""
import argparse, io, json, sys, zipfile
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates

Image.MAX_IMAGE_PIXELS = None
REPO = Path(__file__).resolve().parent.parent
PAK = REPO / "build/sgpx/pkg/smokinguns/sg-pak0.pk3"
HD = REPO / "build/hdpkg/smokinguns/sghd_src.dpkdir"
WORK = Path("/home/sk/tmp/sgassets/sky")  # backups, sky maps, check pictures

# sky name -> path of its faces without _<side>.<ext>
SKIES = {
    "alamosky": "textures/joekari_sky/alamosky", "bleak-outlook512": "env/bleak-outlook512",
    "danight": "env/danight/danight", "dasky1": "env/dasky1/dashsky", "desert": "env/desert",
    "drydesertsky": "env/drydesertsky", "fire-storm512": "env/fire-storm512",
    "lethal_night": "env/train/skies/lethal_night", "mex": "env/mex", "nrock": "env/nrock",
    "redrocksky": "env/redrocksky", "rock": "env/rock", "sb-desert512": "env/sb-desert512",
    "sorbin512": "env/sorbin512", "sundown": "env/sundown", "valley": "env/lake/valley",
    "valley2": "env/lake/valley2", "wald": "env/wald", "winter-solstice512": "env/winter-solstice512",
}

# Cube conventions as tools of the HD sky pipeline found them by reading a cube map back from the GPU:
# Daemon looks the sky up with the world direction (x forward, y left, z up); GL face i is
# np.rot90(file[:, ::-1], rot) of the file with that suffix.
SIDES = [("rt", 1), ("lf", 3), ("bk", 2), ("ft", 0), ("up", 1), ("dn", 1)]  # GL order +X -X +Y -Y +Z -Z
BASIS = np.array([  # major axis, axis of s (column), axis of t (row)
    [(1, 0, 0), (0, 0, -1), (0, -1, 0)], [(-1, 0, 0), (0, 0, 1), (0, -1, 0)],
    [(0, 1, 0), (1, 0, 0), (0, 0, 1)], [(0, -1, 0), (1, 0, 0), (0, 0, -1)],
    [(0, 0, 1), (1, 0, 0), (0, -1, 0)], [(0, 0, -1), (-1, 0, 0), (0, -1, 0)]], np.float64)


def to_gl(a, rot):
    return np.ascontiguousarray(np.rot90(a[:, ::-1], rot))


def from_gl(a, rot):
    return np.ascontiguousarray(np.rot90(a, -rot)[:, ::-1])


def read_rgb(src):
    return np.asarray(Image.open(src).convert("RGB"), np.float32)


def load_11(name):
    """the six faces of the 1.1 sky from the 1.1 pak, GL order, all at the size of the largest"""
    base = SKIES[name]
    z = zipfile.ZipFile(PAK); names = {n.lower(): n for n in z.namelist()}
    ims = []
    for side, _ in SIDES:
        n = next(names[k] for k in (f"{base}_{side}.{x}".lower() for x in ("tga", "jpg", "png")) if k in names)
        ims.append(Image.open(io.BytesIO(z.read(n))).convert("RGB"))
    s = max(im.width for im in ims)
    return [to_gl(np.asarray(im.resize((s, s), Image.LANCZOS) if im.size != (s, s) else im, np.float32), r)
            for im, (_, r) in zip(ims, SIDES)]


def hd_paths(name, root=HD):
    return [root / f"{SKIES[name]}_{s}.webp" for s, _ in SIDES]


def load_files(paths):
    return [to_gl(read_rgb(p), r) for p, (_, r) in zip(paths, SIDES)]


def owner(d):
    major = np.argmax(np.abs(d), -1)
    return major * 2 + (np.take_along_axis(d, major[..., None], -1)[..., 0] < 0)


def plane(i, d):
    ma, S, T = BASIS[i]; m = d @ ma; mm = np.where(m > 1e-9, m, 1)
    return (d @ S) / mm, (d @ T) / mm


def sample(faces, d, order=1):
    """colour of the cube at directions d (..., 3)"""
    out = np.zeros(d.shape[:-1] + (3,), np.float32); gl = owner(d)
    for i in range(6):
        m = gl == i
        if not m.any():
            continue
        n = faces[i].shape[0]; u, v = plane(i, d[m])
        col = (u + 1) / 2 * n - 0.5; row = (v + 1) / 2 * n - 0.5
        out[m] = np.stack([map_coordinates(faces[i][..., c], [row, col], order=order, mode="nearest")
                           for c in range(3)], -1)
    return out


def azel_dirs(az, el):
    """directions for azimuth az (degrees, 0 = +x forward, counter-clockwise from above, i.e. towards +y left)
    and elevation el (degrees); az and el broadcast"""
    a, e = np.radians(az), np.radians(el)
    return np.stack(np.broadcast_arrays(np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)), -1)


def pano_az(w):
    return 360 - (np.arange(w) + 0.5) / w * 360


def panorama(faces, w, el0, el1, order=1):
    """equirectangular band as seen turning right: column x at azimuth 360 - (x + 0.5) / w * 360, rows el1 .. el0
    (top down), the same angular density in rows as in columns"""
    h = int(round((el1 - el0) / 360 * w))
    az = pano_az(w)
    out = np.zeros((h, w, 3), np.float32)
    for r0 in range(0, h, 128):
        el = el1 - (np.arange(r0, min(r0 + 128, h)) + 0.5) / h * (el1 - el0)
        out[r0:r0 + 128] = sample(faces, azel_dirs(az[None], el[:, None]), order)
    return out


SEG_MODEL = "nvidia/segformer-b5-finetuned-ade-640-640"  # ADE20K: class 2 is sky
SEG_EL = (-30, 70)  # band of the sky map (degrees)


def view_dirs(az, el, n, fov=90):
    """directions of an n x n pinhole view looking at azimuth az, elevation el (rows top down)"""
    f = 1 / np.tan(np.radians(fov / 2)); c = ((np.arange(n) + 0.5) / n * 2 - 1)
    x, y = np.meshgrid(c, -c)
    a, e = np.radians(az), np.radians(el)
    fwd = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])
    left = np.array([-np.sin(a), np.cos(a), 0.0]); up = np.cross(fwd, left)
    d = f * fwd[None, None] - x[..., None] * left[None, None] + y[..., None] * up[None, None]
    return d / np.linalg.norm(d, axis=-1, keepdims=True)


def level(img):
    """local contrast evened out (CLAHE on lightness): dark hills against a night sky show as they do by day"""
    import cv2
    lab = cv2.cvtColor((np.clip(img, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2LAB)
    lab[..., 0] = cv2.createCLAHE(clipLimit=4.0, tileGridSize=(4, 4)).apply(lab[..., 0])
    return cv2.cvtColor(lab, cv2.COLOR_LAB2RGB).astype(np.float32) / 255


FLAT = (3, 6, 9, 13, 21, 26, 29, 46, 52, 60, 91, 94, 128)  # ADE20K floor road grass earth water sea field sand path
                                                          # river dirt-track land lake: level ground and water


def sky_map(faces, w=2048, n=640, views=12):
    """probabilities (2, h, w) of sky and of level ground or water (0..1) on the band SEG_EL, columns as panorama(),
    from SegFormer (ADE20K) run on the CPU over `views` pinhole views (90 degrees) around the horizon, each looking
    15 degrees up, the picture levelled to a common exposure first (night skies)"""
    import os
    os.environ.setdefault("CUDA_VISIBLE_DEVICES", ""); os.environ.setdefault("HF_HUB_OFFLINE", "1")
    import torch
    from transformers import SegformerForSemanticSegmentation
    torch.set_num_threads(8)
    model = SegformerForSemanticSegmentation.from_pretrained(SEG_MODEL, local_files_only=True).eval()
    el0, el1 = SEG_EL; h = int(round((el1 - el0) / 360 * w))
    az = pano_az(w); el = el1 - (np.arange(h) + 0.5) / h * (el1 - el0)
    D = azel_dirs(az[None], el[:, None])
    acc = np.zeros((2, h, w), np.float32); wsum = np.zeros((h, w), np.float32)
    mean, std = np.array([0.485, 0.456, 0.406]), np.array([0.229, 0.224, 0.225])
    for k in range(views):
        vaz, vel = k * 360 / views, 15.0
        img = sample(faces, view_dirs(vaz, vel, n)) / 255
        img = level(img)
        x = torch.from_numpy(((img - mean) / std).transpose(2, 0, 1)[None].astype(np.float32))
        with torch.no_grad():
            lg = model(pixel_values=x).logits
            lg = torch.nn.functional.interpolate(lg, size=(n, n), mode="bilinear", align_corners=False)
            sm = torch.softmax(lg, 1)[0]
            p = (sm[2].numpy(), sm[list(FLAT)].sum(0).numpy())
        # where the band's directions fall in this view
        a, e = np.radians(vaz), np.radians(vel)
        fwd = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])
        left = np.array([-np.sin(a), np.cos(a), 0.0]); up = np.cross(fwd, left)
        z = D @ fwd; ok = z > 0.3; zz = np.where(ok, z, 1)
        u = -(D @ left) / zz; v = (D @ up) / zz  # tan of the view angles; the view spans [-1, 1]
        ok &= (np.abs(u) < 0.98) & (np.abs(v) < 0.98)
        col = (u + 1) / 2 * n - 0.5; row = (1 - v) / 2 * n - 0.5
        wt = (1 - np.abs(u[ok])) * (1 - np.abs(v[ok])) + 1e-3  # trust a view's middle most
        for c in range(2):
            acc[c][ok] += map_coordinates(p[c], [row[ok], col[ok]], order=1, mode="nearest") * wt
        wsum[ok] += wt
        print(f"  view {k + 1}/{views}", end="\r", file=sys.stderr, flush=True)
    return np.where(wsum > 0, acc / np.maximum(wsum, 1e-6), np.array([1.0, 0.0])[:, None, None])


def terrain_top(m, thr=0.15, gap=0.5, start=-10.0):
    """per column of a sky map: elevation of the terrain's top, the top of the land (sky p < thr, or level ground,
    which takes in water that mirrors the sky) that reaches up without a break from `start` degrees; breaks of up to
    `gap` degrees are bridged. Land comes out of the model near 0; clouds it takes for land between 0.2 and 0.6, so
    the low threshold keeps them out, and land floating in the sky (dark clouds, nebulae) is not connected"""
    from scipy.ndimage import binary_closing
    if m.ndim == 2:
        m = np.stack([m, np.zeros_like(m)])
    el0, el1 = SEG_EL; h = m.shape[1]; ppd = h / (el1 - el0)
    land = (m[0] < thr) | (m[1] > 0.5)
    k = max(1, int(round(gap * ppd)))
    land = binary_closing(np.pad(land, ((k, k), (0, 0)), mode="edge"), np.ones((2 * k + 1, 1), bool))[k:-k]
    r0 = int((el1 - start) * ppd)
    rows = np.arange(h)[:, None]
    sky = ~land & (rows <= r0)
    last = np.where(sky.any(0), h - 1 - np.argmax(sky[::-1], 0), -1)  # lowest sky row at or above start
    return np.where(last >= r0, start, el1 - (last + 1) / ppd)


def flat_top(m, top, thr=0.5, run=1.0):
    """per column: elevation of the top of the level ground or water (the far shore, the plain's far edge): the
    highest row at most the terrain's top below which level ground goes on for `run` degrees; NaN where none"""
    el0, el1 = SEG_EL; h = m.shape[1]; ppd = h / (el1 - el0)
    flat = m[1] > thr
    k = max(1, int(round(run * ppd)))
    c = np.cumsum(np.concatenate([np.zeros((1, m.shape[2])), flat], 0), 0)
    runs = (c[k:] - c[:-k]) == k
    rows = np.arange(runs.shape[0])[:, None]
    runs &= rows >= ((el1 - top) * ppd)[None].astype(int)
    first = np.argmax(runs, 0)
    return np.where(runs.any(0), el1 - first / ppd, np.nan)


def cached_sky_map(name, src, faces, paths=None):
    """sky_map of a sky (sky, level ground), kept in WORK/maps keyed by the files' sizes and times (1.1: by name)"""
    import hashlib
    key = "11" if src == "11" else hashlib.sha1("".join(f"{p}{p.stat().st_size}{p.stat().st_mtime_ns}"
                                                          for p in paths).encode()).hexdigest()[:12]
    f = WORK / "maps" / f"{name}_{src}_{key}_2.npy"
    if f.exists() and f.stat().st_size:
        return np.load(f).astype(np.float32)
    old = f.with_name(f.name.replace("_2.npy", ".npy"))  # of an earlier version: sky only (enough for 1.1)
    if src == "11" and old.exists() and old.stat().st_size:
        m = np.load(old).astype(np.float32)
        return np.stack([m, np.zeros_like(m)])
    m = sky_map(faces); f.parent.mkdir(parents=True, exist_ok=True); np.save(f, m.astype(np.float16))
    return m


def overlay(faces, top, path, lines=(), w=4096, flat=None):
    """the band -30..+50 with the terrain top (red), the top of level ground (green), level lines (yellow every
    5 degrees, given lines cyan)"""
    el0, el1 = -30, 50
    pano = panorama(faces, w, el0, el1); h = pano.shape[0]; ppd = h / (el1 - el0)
    t = np.interp(np.arange(w), (np.arange(len(top)) + 0.5) * w / len(top) - 0.5, top, period=w)
    yy = np.clip(((el1 - t) * ppd).astype(int), 0, h - 1)
    for e in range(el0, el1 + 1, 5):
        y = int((el1 - e) * ppd)
        if 0 <= y < h:
            pano[y, ::8] = (255, 255, 0) if e else (255, 255, 255)
    for e in lines:
        y = int((el1 - e) * ppd); pano[y, ::3] = (0, 255, 255)
    for d in (-1, 0, 1):
        pano[np.clip(yy + d, 0, h - 1), np.arange(w)] = (255, 0, 0)
    if flat is not None:
        x = (np.arange(len(flat)) + 0.5) * w / len(flat) - 0.5
        ok = np.isfinite(flat); xs = np.arange(w)
        f = np.interp(xs, x[ok], flat[ok], period=w)
        near = np.abs(xs[:, None] - x[ok][None]).min(1) < 2 * w / len(flat)
        fy = np.clip(((el1 - f) * ppd).astype(int), 0, h - 1)
        for d in (-1, 0, 1):
            pano[np.clip(fy + d, 0, h - 1)[near], xs[near]] = (0, 255, 0)
    save(pano, path, quality=90)


def stats(top):
    return {"p10": float(np.percentile(top, 10)), "median": float(np.median(top)),
            "p90": float(np.percentile(top, 90)), "max": float(top.max())}


# --- the remap -------------------------------------------------------------------------------------------
# Two marks per azimuth: the level line H (top of level ground or water: far shore, the plain's far edge; one value
# per sky, the HD drawings put their whole horizon too high, not single hills) and the terrain's top T (upper
# envelope over azimuth). The ground below H is squeezed so that H lands at FLAT_CAP; the terrain between H and T
# moves down with it and keeps its size, squeezed only where its top would still be above CAP; the sky above T is
# stretched down to close the gap, easing back to unchanged by the band's top S (>= SKY_TOP).
CAP = 20.0         # degrees: the terrain's top is brought down to at most this (from 1.1's skies, see measure11)
FLAT_CAP = 0.5     # degrees: level ground and water end at most this high
TOL = 0.5          # a sky with its level line at most FLAT_CAP + TOL and its top at most CAP + TOL stays as it is
E0, E0_EASE = -60.0, 15.0  # nothing below E0 moves; the squeeze of the ground sets in over E0_EASE degrees above it
TOP_EASE, SKY_EASE = 1.0, 10.0  # the change of slope at H and at T (+-degrees); the stretch of the sky eases out
                                # over SKY_EASE degrees below the band's top
SKY_TOP = 40.0     # sky above this stays where it is ...
MAX_STRETCH = 2.5  # ... unless the sky between the terrain and SKY_TOP would be stretched more than this; then
                   # the band reaches higher, as far as SKY_MAX
SKY_MAX = 80.0
ENV_REACH, ENV_SIGMA = 30.0, 12.0  # degrees of azimuth: the terrain's top as an upper envelope, so that no peak
                                 # is left above CAP, smooth across azimuth (no shear between columns)
AZN, EL_STEP = 1440, 0.02   # the map's table: azimuth bins, elevation step (degrees)
EL_LO, EL_HI = -90.0, 90.0
# level line per sky where the detection (flat_top) is not to be trusted, from the band pictures by eye; keyed by
# the sky's name and the first 10 hex digits of the sha1 of its _rt face, so that a new drawing is measured afresh
LEVEL = {
    "dasky1:88ac1cdc11": 25.0,     # far shore of the lake (+20..+25)
    "valley2:4b8feee88d": 25.0,    # far shore of the lake (+22..+25)
    "danight:7661c4e6c6": 2.5,     # far edge of the valley plain (-3..+2.5)
    "nrock:8e864f4926": 11.5,      # far edge of the plain at the mountains' feet (+7..+11.5)
    "sorbin512:366a401701": 4.0,   # desert horizon (+2..+5)
    "wald:fa83a112d5": 24.0,       # valley floor beyond the meadow (+23..+25)
    "sundown:c93124ba93": 4.0,     # far edge of the plain (+3..+5)
    "alamosky:2eac05fc5b": 1.5,    # far edge of the dune plain (+1..+2)
    # at or below the horizon already
    "bleak-outlook512:40fdf53025": -4.0, "desert:faa3a745bc": -2.0, "drydesertsky:335f3b2b97": 0.0,
    "fire-storm512:fc797e2af7": 0.0, "mex:91021cb3c2": -2.0, "redrocksky:650bb9ee1f": -1.0, "rock:14a7c1269d": 0.0,
    "sb-desert512:f4ec811091": 0.0, "valley:3282d2a81b": -2.5, "winter-solstice512:0017cc76f4": -0.5,
}
NO_GROUND = {"lethal_night"}  # star field all round: nothing to measure


def envelope(top):
    """upper envelope of a terrain-top profile (columns as pano_az), smooth, at AZN bins of azimuth 0..360"""
    from scipy.ndimage import gaussian_filter1d, maximum_filter1d
    w = len(top)
    t = np.interp((np.arange(AZN) + 0.5) * 360 / AZN, pano_az(w)[::-1], top[::-1], period=360)
    k = AZN / 360
    env = gaussian_filter1d(maximum_filter1d(t, int(2 * ENV_REACH * k) | 1, mode="wrap"), ENV_SIGMA * k, mode="wrap")
    for _ in range(4):  # no part of the profile left above the envelope
        env = gaussian_filter1d(np.maximum(env, t + 0.2), 2 * k, mode="wrap")
    return env


def smoothstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def targets(H, T):
    """new level line, new terrain top and the band's top for level line H, terrain top T"""
    H2 = min(H, FLAT_CAP)
    T2 = min(T - (H - H2), CAP)
    S = float(np.clip(max(SKY_TOP, T + (T - T2) / (MAX_STRETCH - 1) + SKY_EASE / 2), SKY_TOP, SKY_MAX))
    return H2, T2, S


def column_map(e, H, T):
    """new elevation of old elevations e for level line H, terrain top T; e unchanged where nothing moves"""
    T = max(T, H + 4 * TOP_EASE)
    H2, T2, S = targets(H, T)
    if H2 >= H - 1e-6 and T2 >= T - 1e-6:
        return e.copy()
    up = lambda x, w: smoothstep((e - (x - w)) / (2 * w))  # 0 below x - w, 1 above x + w
    w1 = smoothstep((e - E0) / E0_EASE) * (1 - up(H, TOP_EASE))
    w2 = up(H, TOP_EASE) * (1 - up(T, TOP_EASE))
    w3 = up(T, TOP_EASE) * (1 - smoothstep((e - (S - SKY_EASE)) / SKY_EASE))
    I = [np.concatenate([[0], np.cumsum((w[1:] + w[:-1]) / 2) * EL_STEP]) for w in (w1, w2, w3)]
    M = np.array([[np.interp(x, e, Ik) for Ik in I] for x in (H, T, S)])
    c = np.linalg.solve(M, [H2 - H, T2 - T, 0.0])
    return e + sum(ck * Ik for ck, Ik in zip(c, I))


SKY_MODE = "zoom"  # the sky above the terrain: zoomed out from the zenith (column_map_sky), or "stretch"
SKY_MODE_OF = {  # skies kept on the stretch (recipe 1): the zoom did not make them better in game
    "alamosky": "stretch",  # a thin strip of sky stretched; the zoom changed next to nothing
    "nrock": "stretch",  # a clear night sky: nothing to unstretch, the zoom only made the moon bigger
}
SKY_P = 2.0  # the sky above the terrain: tan(z' / SKY_P) = K tan(z / SKY_P) for zenith angles z; 2 is conformal


def sky_slope(e, K, p=None):
    """d new elevation / d old elevation of the sky map tan(z' / p) = K tan(z / p), z = 90 - e (degrees)"""
    p = p or SKY_P
    t = np.tan(np.radians(np.clip(90 - e, 0, 179) / p))
    return K * (1 + t * t) / (1 + K * K * t * t)


def column_map_sky(e, H, T):
    """as column_map, but the sky above the terrain's top is zoomed out from the zenith, not stretched in elevation
    only: tan(z' / SKY_P) = K tan(z / SKY_P) for the zenith angle z, conformal for SKY_P 2 (clouds keep their shape,
    get bigger the nearer the zenith: K there), K such that the zenith stays; the terrain band as in column_map"""
    T = max(T, H + 4 * TOP_EASE)
    H2, T2, _ = targets(H, T)
    if H2 >= H - 1e-6 and T2 >= T - 1e-6:
        return e.copy()
    up = lambda x, w: smoothstep((e - (x - w)) / (2 * w))
    w1 = smoothstep((e - E0) / E0_EASE) * (1 - up(H, TOP_EASE))
    w2 = up(H, TOP_EASE) * (1 - up(T, TOP_EASE))
    u3 = up(T, TOP_EASE)
    cum = lambda s: np.concatenate([[0], np.cumsum((s[1:] + s[:-1]) / 2) * EL_STEP])
    I1, I2 = cum(w1), cum(w2)
    at = lambda I, x: np.interp(x, e, I)

    def solve(K):
        base = (1 - u3) + u3 * sky_slope(e, K)
        I0 = cum(base)
        M = np.array([[at(I1, x), at(I2, x)] for x in (H, T)])
        c = np.linalg.solve(M, [H2 - (EL_LO + at(I0, H)), T2 - (EL_LO + at(I0, T))])
        return EL_LO + I0 + c[0] * I1 + c[1] * I2

    p = SKY_P; k0 = np.tan(np.radians((90 - T2) / p)) / np.tan(np.radians((90 - T) / p))
    lo, hi = k0 / 2, k0 * 2
    for _ in range(50):  # the zenith stays: F(90) = 90 (F(90) grows with K)
        K = (lo + hi) / 2; F = solve(K)
        lo, hi = (K, hi) if F[-1] < EL_HI else (lo, K)
    return solve((lo + hi) / 2)


def forward(env, H, mode=SKY_MODE):
    """forward map old elevation -> new elevation per azimuth bin: (AZN, NE) on the grid EL_LO..EL_HI"""
    e = np.arange(EL_LO, EL_HI + EL_STEP / 2, EL_STEP)
    cm = column_map_sky if mode == "zoom" else column_map
    F = np.stack([cm(e, H, T) for T in env])
    slope = np.diff(F, axis=1) / EL_STEP
    assert slope.min() > 0.1, f"remap folds over (slope {slope.min():.3f})"
    return e, F


def inverse(e, F):
    """table G[az bin, new elevation index] = old elevation, on the same grid"""
    G = np.empty_like(F)
    for i in range(len(F)):
        G[i] = np.interp(e, F[i], e) if not np.array_equal(F[i], e) else e
    return G


def lookup(G, az, el):
    """old elevation for directions at azimuth az, new elevation el (degrees), from the table (bilinear, wrap)"""
    x = (az % 360) / 360 * AZN - 0.5
    y = (np.clip(el, EL_LO, EL_HI) - EL_LO) / EL_STEP
    e = np.arange(G.shape[1]) * EL_STEP + EL_LO
    D = G - e[None]; D = np.concatenate([D[-1:], D, D[:1]], 0)  # the shift; 0 outside the table
    return el + map_coordinates(D, [x + 1, y], order=1, mode="nearest")


PAD = 4


def padded(faces):
    """the faces with PAD pixels of their neighbours around them, for cubic sampling across the edges"""
    out = []
    for i, f in enumerate(faces):
        n = f.shape[0]; P = np.zeros((n + 2 * PAD, n + 2 * PAD, 3), np.float32); P[PAD:-PAD, PAD:-PAD] = f
        c = ((np.arange(-PAD, n + PAD) + 0.5) / n * 2 - 1)
        t, s_ = np.meshgrid(c, c, indexing="ij")
        ring = np.ones(t.shape, bool); ring[PAD:-PAD, PAD:-PAD] = False
        ma, S, T = BASIS[i]
        d = ma[None] + s_[ring][:, None] * S[None] + t[ring][:, None] * T[None]
        P[ring] = sample(faces, d / np.linalg.norm(d, axis=1, keepdims=True))
        out.append(P)
    return out


def sample_cubic(pfaces, d):
    """colour at directions d (N, 3) from padded faces, bicubic"""
    import cv2
    out = np.zeros((len(d), 3), np.float32); gl = owner(d)
    for i in range(6):
        m = np.nonzero(gl == i)[0]
        if not len(m):
            continue
        n = pfaces[i].shape[0] - 2 * PAD; u, v = plane(i, d[m])
        col = ((u + 1) / 2 * n - 0.5 + PAD).astype(np.float32); row = ((v + 1) / 2 * n - 0.5 + PAD).astype(np.float32)
        for a in range(0, len(m), 4096 * 512):
            c, r = col[a:a + 4096 * 512], row[a:a + 4096 * 512]; k = len(c); W = 4096; H = -(-k // W)
            cc = np.zeros(H * W, np.float32); rr = np.zeros(H * W, np.float32); cc[:k] = c; rr[:k] = r
            res = cv2.remap(pfaces[i], cc.reshape(H, W), rr.reshape(H, W), cv2.INTER_CUBIC,
                            borderMode=cv2.BORDER_REPLICATE)
            out[m[a:a + k]] = res.reshape(-1, 3)[:k]
    return out


def face_dirs(i, n):
    c = ((np.arange(n) + 0.5) / n * 2 - 1)
    t, s_ = np.meshgrid(c, c, indexing="ij")
    ma, S, T = BASIS[i]
    d = ma[None, None] + s_[..., None] * S[None, None] + t[..., None] * T[None, None]
    return d / np.linalg.norm(d, axis=-1, keepdims=True)


def remap_faces(faces, G):
    """the cube with every direction (az, el) showing what was at (az, G(az, el)); faces untouched by the map come
    back as None"""
    pf = padded(faces); out = []
    for i, f in enumerate(faces):
        n = f.shape[0]; d = face_dirs(i, n)
        az = np.degrees(np.arctan2(d[..., 1], d[..., 0])) % 360
        el = np.degrees(np.arcsin(np.clip(d[..., 2], -1, 1)))
        old = lookup(G, az, el)
        ch = np.abs(old - el) > 1e-3
        if not ch.any():
            out.append(None); continue
        gy, gx = np.gradient(el); pix = np.hypot(gx, gy)  # degrees of elevation per pixel
        k = (lookup(G, az, el + 0.05) - lookup(G, az, el - 0.05)) / 0.1  # old degrees per new degree
        idx = np.nonzero(ch.ravel())[0]
        A, E, P, K = az.ravel()[idx], el.ravel()[idx], pix.ravel()[idx], k.ravel()[idx]
        squeezed = K > 1.15  # squeezed content: several samples over the pixel's footprint (no aliasing)
        val = np.zeros((len(idx), 3), np.float32)
        q = ~squeezed
        val[q] = sample_cubic(pf, azel_dirs(A[q], lookup(G, A[q], E[q])).reshape(-1, 3))
        q = squeezed; ts = (-0.375, -0.125, 0.125, 0.375)
        for t in ts:
            val[q] += sample_cubic(pf, azel_dirs(A[q], lookup(G, A[q], E[q] + t * P[q])).reshape(-1, 3)) / len(ts)
        g = f.reshape(-1, 3).copy(); g[idx] = val; out.append(g.reshape(f.shape))
        print(f"  face {SIDES[i][0]}: {len(idx) / n / n:.0%} of it remapped", file=sys.stderr, flush=True)
    return out


# --- a sky -----------------------------------------------------------------------------------------------
SKYPY_OUT = Path("/home/sk/tmp/sgsky/out")  # the HD sky pipeline's lossless faces: <stem>/4096g/<stem>_<side>.png
STATE = WORK / "state.json"  # per sky: the hashes of the faces this tool installed, the tops before and after


def sha(p):
    import hashlib
    return hashlib.sha1(Path(p).read_bytes()).hexdigest()


def source(name, paths=None):
    """the HD faces (GL order) at paths (default: the installed ones) and the paths; the HD sky pipeline's lossless
    PNGs instead when they are the same picture (one WebP encoding less)"""
    paths = paths or hd_paths(name)
    faces = load_files(paths)
    stem = Path(SKIES[name]).name; pngs = [SKYPY_OUT / stem / "4096g" / f"{stem}_{s}.png" for s, _ in SIDES]
    if all(p.exists() for p in pngs):
        alt = load_files(pngs)
        if all(a.shape == b.shape and np.abs(a - b).mean() < 1.5 for a, b in zip(faces, alt)):
            return alt, paths, "png"
    return faces, paths, "webp"


def luminance(a):
    lin = (np.clip(a, 0, 255) / 255) ** 2.2
    return lin @ np.array([0.2126, 0.7152, 0.0722])


def level_line(name, m, top, paths):
    """the sky's level line (degrees) and how it was found: LEVEL, else the median of the detected top of level
    ground over the columns that show some (0 when under a tenth of them do)"""
    key = f"{name}:{sha(paths[0])[:10]}"
    if key in LEVEL:
        return LEVEL[key], "by eye"
    ft = flat_top(m, top); fl = ft[np.isfinite(ft)]
    hint = f"{np.median(fl):+.1f} detected in {len(fl) / len(ft):.0%} of the columns" if len(fl) else "none detected"
    print(f"  {name}: level line not set by eye for this drawing ({key}); taken as 0 (only the terrain's top is "
          f"capped). The detection ({hint}) mistakes dunes and hillsides for level ground: check "
          f"{WORK / 'levels'} (eye.py) and add the value to LEVEL", file=sys.stderr)
    return 0.0, f"not set (detection: {hint})"


RECIPE = 2  # what fix() does; faces installed by an older recipe are made again from the ones it started from
           # 1: the sky above the terrain stretched in elevation (up to MAX_STRETCH); 2: zoomed out from the
           # zenith (column_map_sky), spots, suns and moons (hdsky_sun.py)


def recipe_of(name):
    """the recipe a sky gets: 1 for the skies SKY_MODE_OF keeps on the stretch"""
    return 1 if SKY_MODE_OF.get(name, SKY_MODE) == "stretch" else RECIPE


def fix(name, install=False):
    """the sky's faces remapped (floating ground), its spots painted over, a night sky's land darkened, its sun or
    moon drawn (tools/hdsky_sun.py): WORK/out/<sky>/, the numbers in STATE"""
    import hdsky_sun
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    paths = hd_paths(name)
    if not all(p.exists() for p in paths):
        print(f"{name}: no HD faces"); return
    entry = state.get(name, {})
    now = {s: sha(p) for p, (s, _) in zip(paths, SIDES)}
    ours = "faces" in entry and now == entry["faces"]
    recipe, mode = recipe_of(name), SKY_MODE_OF.get(name, SKY_MODE)
    if ours and entry.get("installed_recipe", entry.get("recipe", 1)) == recipe:
        print(f"{name}: already fixed (the installed faces are this tool's)"); return
    # an older recipe's faces: start again from the ones it started from (its backup)
    start = [Path(entry["backup"]) / p.name for p in paths] if ours else paths
    faces, start, kind = source(name, start)
    key = f"{name}:{sha(start[0])[:10]}"
    work = [f.copy() for f in faces]; did = []
    if key in SPOTS:
        work = clean_spots(work, SPOTS[key]); did.append("spots")
    G = None; info = {"recipe": recipe, "source": kind}
    if name not in NO_GROUND:
        m = cached_sky_map(name, "hd", faces, start); top = terrain_top(m)
        env = envelope(top); night = name in NIGHT
        H, how = level_line(name, m, top, start)
        print(f"{name} ({kind}): terrain top {' '.join(f'{k} {v:+.1f}' for k, v in stats(top).items())}; "
              f"level line {H:+.1f} ({how})", flush=True)
        if H > FLAT_CAP + TOL or env.max() > CAP + TOL or night:
            G = inverse(*forward(env, H, mode)); new = remap_faces(work, G)
            work = [n if n is not None else f for n, f in zip(new, work)]; did.append("remap")
            if night:
                new, info["night"] = darken(name, faces, work, G, m, top, H); work = new; did.append("night")
            info |= {"cap": CAP, "flat_cap": FLAT_CAP, "level_line": H, "level_how": how,
                     "level_after": targets(H, H + 10)[0], "before": stats(top), "envelope": env.round(3).tolist(),
                     "profile_before": top[::4].round(2).tolist(), "sky_mode": mode, "sky_p": SKY_P}
    if name in hdsky_sun.SUNS:
        work, info["sun"] = hdsky_sun.draw(name, work, face_dirs, sample); did.append("sun")
        info["sun_spec"] = {k: v for k, v in hdsky_sun.SUNS[name].items()}
    changed = [i for i, (w, f) in enumerate(zip(work, faces)) if np.abs(w - f).max() > 0.5]
    if not changed:
        print(f"{name}: nothing to change"); return
    out = WORK / "out" / name; out.mkdir(parents=True, exist_ok=True)
    written = {}
    for i in changed:
        (s, r), p = SIDES[i], paths[i]
        dst = out / p.name
        Image.fromarray(np.clip(from_gl(work[i], r), 0, 255).round().astype(np.uint8)).save(dst, quality=95, method=6)
        written[s] = dst
    print(f"{name}: {', '.join(did)}; wrote {', '.join(written)}", flush=True)
    if G is not None:  # the result measured again, from the written WebP files
        after = [to_gl(read_rgb(written[s]), r) if s in written else f for (s, r), f in zip(SIDES, faces)]
        m2 = sky_map(after); top2 = terrain_top(m2); ft2 = flat_top(m2, top2)
        print(f"{name}: after {' '.join(f'{k} {v:+.1f}' for k, v in stats(top2).items())}", flush=True)
        overlay(faces, top, WORK / "check" / name / "band_before.jpg", lines=(CAP, FLAT_CAP), flat=flat_top(m, top))
        overlay(after, top2, WORK / "check" / name / "band_after.jpg", lines=(CAP, FLAT_CAP), flat=ft2)
        info |= {"after": stats(top2), "profile_after": top2[::4].round(2).tolist()}
    kept = {k: v for k, v in entry.items() if k in ("faces", "backup", "backups", "installed_recipe")}
    if "faces" in entry:  # what is installed now (an entry of recipe 1 did not say)
        kept.setdefault("installed_recipe", entry.get("recipe", 1))
    entry = kept | info | {
        "did": did, "written": {s: str(p) for s, p in written.items()},
        "source_faces": {s: sha(p) for p, (s, _) in zip(start, SIDES)}, "replaces": now}
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    state[name] = entry; STATE.write_text(json.dumps(state, indent=1))
    if install:
        install_fix(name)


def install_fix(name):
    """the faces fix() wrote for a sky into the HD package, the installed faces backed up first (WORK/backup/<sky>/
    <sha of the face rt>/, never overwritten); only if the installed faces are still the ones fix() saw"""
    import shutil
    state = json.loads(STATE.read_text()); entry = state[name]; paths = hd_paths(name)
    now = {s: sha(p) for p, (s, _) in zip(paths, SIDES)}
    if now == entry.get("faces") and entry.get("installed_recipe") == entry.get("recipe", 1):
        print(f"{name}: already installed"); return
    if now != entry.get("replaces", entry["source_faces"]):
        sys.exit(f"{name}: the installed faces are not the ones the fix saw; run fix again")
    bdir = WORK / "backup" / name / now["rt"][:10]
    bdir.mkdir(parents=True, exist_ok=True)
    for p in paths:
        if not (bdir / p.name).exists():
            shutil.copyfile(p, bdir / p.name)
        assert sha(bdir / p.name) == now[p.stem.rsplit("_", 1)[1]], f"backup {bdir / p.name} differs"
    for s, src in entry["written"].items():
        shutil.copyfile(src, HD / f"{SKIES[name]}_{s}.webp")
    entry["faces"] = {s: sha(p) for p, (s, _) in zip(paths, SIDES)}
    entry["installed_recipe"] = entry.get("recipe", 1)
    if now == entry["source_faces"] or "backup" not in entry:  # the originals' backup (a recipe's own stays)
        entry["backup"] = str(bdir)
    entry.setdefault("backups", [])
    if str(bdir) not in entry["backups"]:
        entry["backups"].append(str(bdir))
    STATE.write_text(json.dumps(state, indent=1))
    print(f"{name}: installed {', '.join(entry['written'])}; the faces it replaced in {bdir}")


# small things the image generator left in a sky, per drawing (keyed as LEVEL): (azimuth, elevation, radius in
# degrees) around each; painted over from the sky around them (before the remap)
SPOTS = {
    "valley2:4b8feee88d": [(161.0, 54.9, 1.2)],  # a dark leaf in the storm cloud
}


def clean_spots(faces, spots, dark=5.0):
    """the faces with what stands out darker than its surroundings (by `dark` of 255, against a median over twice
    the spot's size) inside each spot painted over from the pixels around it (cv2.inpaint, on a gnomonic view at
    the faces' resolution, so a spot on a face edge comes out the same on both faces)"""
    import cv2
    from scipy.ndimage import median_filter, binary_dilation
    out = [f.copy() for f in faces]; n0 = faces[0].shape[0]; ppd = n0 / 90
    for az, el, rad in spots:
        half = rad * 1.6; n = int(2 * half * ppd) | 1
        fov = 2 * np.degrees(np.arctan(np.radians(half)))
        d = view_dirs(az, el, n, fov)
        img = sample(faces, d.reshape(-1, 3), 1).reshape(n, n, 3)
        lum = img.mean(-1)
        bg = median_filter(lum, size=int(rad * ppd) | 1, mode="nearest")
        yy, xx = np.mgrid[:n, :n]; inside = np.hypot(yy - n / 2, xx - n / 2) < rad * ppd
        mask = binary_dilation((bg - lum > dark) & inside, iterations=6)
        if not mask.any():
            continue
        fill = cv2.inpaint(np.clip(img, 0, 255).astype(np.uint8), mask.astype(np.uint8) * 255, 6, cv2.INPAINT_TELEA)
        soft = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 1.5)
        res = img * (1 - soft[..., None]) + fill.astype(np.float32) * soft[..., None]
        a, e = np.radians(az), np.radians(el)
        fwd = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])
        left = np.array([-np.sin(a), np.cos(a), 0.0]); up = np.cross(fwd, left); f = 1 / np.tan(np.radians(fov / 2))
        for i, face in enumerate(out):
            dd = face_dirs(i, face.shape[0]); z = dd @ fwd
            ok = z > np.cos(np.radians(half * 1.5))
            if not ok.any():
                continue
            idx = np.nonzero(ok.ravel())[0]; q = dd.reshape(-1, 3)[idx]; zz = q @ fwd
            u = -(q @ left) / zz * f; v = (q @ up) / zz * f
            col = (u + 1) / 2 * n - 0.5; row = (1 - v) / 2 * n - 0.5
            w = map_coordinates(soft, [row, col], order=1, mode="constant", cval=0)
            sel = w > 1e-3
            if not sel.any():
                continue
            new = np.stack([map_coordinates(res[..., c], [row[sel], col[sel]], order=1) for c in range(3)], -1)
            flat = face.reshape(-1, 3); flat[idx[sel]] = new
        print(f"  spot at {az:g}/{el:g}: {int(mask.sum())} pixels painted over", file=sys.stderr, flush=True)
    return out


# night skies whose terrain is to be as dark as 1.1's (the HD drawing lit its hills like a moonlit day); then, as
# moonlight: the land towards the moon (whose slopes face away from it) darker still, by up to `back` (linear), and
# all of it less saturated (`desat`) and bluer (`tint`, linear factors)
NIGHT = {"danight": {"moon_az": 266.5, "back": 0.6, "back_reach": 70.0, "desat": 0.55, "tint": (0.85, 0.95, 1.2)}}


NIGHT_FADE = 3.0  # degrees: the darkening fades in over this much below the level line (the plain is dark enough)


def landness(m, az, el):
    """how much land (0..1) the sky map m says is at azimuth az, elevation el"""
    m = m[0] if m.ndim == 3 else m
    el0, el1 = SEG_EL; h, w = m.shape
    x = (360 - az % 360) / 360 * w - 0.5; y = (el1 - el) / (el1 - el0) * h - 0.5
    mp = np.concatenate([m[:, -1:], m, m[:, :1]], 1)
    p = map_coordinates(mp, [y, x + 1], order=1, mode="nearest")
    return np.clip((0.5 - p) / 0.4, 0, 1)


def top_at(top, az):
    """a terrain-top profile (columns as pano_az) at azimuths az"""
    w = len(top); x = (360 - az % 360) / 360 * w - 0.5
    return np.interp(x, np.arange(w), top, period=w)


NIGHT_BLUR = (1.0, 4.0)  # degrees (elevation, azimuth): the darkening's weight blurred, no steps where the sky
                         # map changes its mind (hazy slopes in the glow it takes for sky)


def night_weights(m, top, H):
    """the darkening's weight (0..1) on the sky map's grid (old coordinates): land above the level line (fading in
    over NIGHT_FADE degrees) up to the terrain's top, blurred by NIGHT_BLUR"""
    from scipy.ndimage import gaussian_filter
    el0, el1 = SEG_EL; h, w = m.shape[1:]; ppd = h / (el1 - el0)
    el = (el1 - (np.arange(h) + 0.5) / ppd)[:, None]
    land = np.clip((0.5 - m[0]) / 0.4, 0, 1)
    wgt = land * smoothstep((el - (H - NIGHT_FADE)) / NIGHT_FADE) * smoothstep((top[None] + 1.0 - el) / 1.5)
    wgt = np.pad(wgt, ((0, 0), (w, w)), mode="wrap")
    return gaussian_filter(wgt, (NIGHT_BLUR[0] * ppd, NIGHT_BLUR[1] * w / 360))[:, w:-w]


def weight_at(W, az, el):
    """night_weights W at azimuth az, old elevation el"""
    el0, el1 = SEG_EL; h, w = W.shape
    x = (360 - az % 360) / 360 * w - 0.5; y = (el1 - el) / (el1 - el0) * h - 0.5
    Wp = np.concatenate([W[:, -1:], W, W[:, :1]], 1)
    return map_coordinates(Wp, [y, x + 1], order=1, mode="nearest")


def land_lum(faces, sel_at, G=None, w=2048):
    """mean linear luminance where sel_at(az, old elevation) > 0.5 (weighted by it); with G, the faces are remapped
    ones and the old elevations are looked up through G"""
    el0, el1 = -40.0, 50.0; h = int((el1 - el0) / 360 * w)
    az = pano_az(w)[None].repeat(h, 0); el = (el1 - (np.arange(h) + 0.5) / h * (el1 - el0))[:, None].repeat(w, 1)
    p = panorama(faces, w, el0, el1)
    old = lookup(G, az, el) if G is not None else el
    k = sel_at(az, old); k = np.where(k > 0.5, k, 0)
    return float((luminance(p) * k).sum() / max(k.sum(), 1e-6)), float((k > 0).mean())


def darken(name, faces, new, G, m, top, H):
    """the land above the level line (the lit hills, the mountains behind) scaled in linear light so that its mean
    luminance is that of 1.1's land"""
    f11 = load_11(name); m11 = cached_sky_map(name, "11", f11); top11 = terrain_top(m11)
    target, c11 = land_lum(f11, lambda az, el: landness(m11, az, el) * (el >= -20) * (el <= top_at(top11, az) - 0.5))
    W = night_weights(m, top, H)
    cube = [n if n is not None else f for n, f in zip(new, faces)]
    have, c = land_lum(cube, lambda az, el: weight_at(W, az, el), G)
    g = min(1.0, target / max(have, 1e-6))
    print(f"  {name}: land luminance {have:.4f} ({c:.0%} of the band), 1.1 {target:.4f} ({c11:.0%}): land x {g:.3f}"
          " (linear)", file=sys.stderr, flush=True)
    out = []
    for i, f in enumerate(cube):
        n = f.shape[0]; d = face_dirs(i, n)
        az = np.degrees(np.arctan2(d[..., 1], d[..., 0])) % 360
        el = np.degrees(np.arcsin(np.clip(d[..., 2], -1, 1)))
        cand = (el > H - NIGHT_FADE - 25) & (el < 60)  # old elevations above H - NIGHT_FADE lie in here
        idx = np.nonzero(cand.ravel())[0]
        A, E = az.ravel()[idx], el.ravel()[idx]
        k = np.clip(weight_at(W, A, lookup(G, A, E)), 0, 1)
        keep = k > 1e-3; idx, k = idx[keep], k[keep]
        if not len(idx):
            out.append(new[i]); continue
        lin = (np.clip(f.reshape(-1, 3)[idx], 0, 255) / 255) ** 2.2
        p = NIGHT[name]
        da = np.radians((A[keep] - p["moon_az"] + 180) % 360 - 180)
        toward = smoothstep((np.cos(da) - np.cos(np.radians(p["back_reach"]))) / (1 - np.cos(np.radians(p["back_reach"]))))
        lin *= (1 - k + k * g * (1 - p["back"] * toward))[:, None]
        y = lin @ np.array([0.2126, 0.7152, 0.0722])
        mono = y[:, None] * np.array(p["tint"])[None]
        lin = lin * (1 - k * p["desat"])[:, None] + mono * (k * p["desat"])[:, None]
        r = f.reshape(-1, 3).copy(); r[idx] = lin ** (1 / 2.2) * 255
        out.append(r.reshape(f.shape))
    return out, {"land_lum_hd": have, "land_lum_11": target, "gain": g}


def crop(faces, az_c, el_c, wpx=1200, hpx=700, ppd=None):
    """a 1:1 equirectangular crop (as seen turning right) centred at az_c, el_c"""
    ppd = ppd or faces[0].shape[0] / 90
    az = az_c + (wpx / 2 - np.arange(wpx) - 0.5) / ppd; el = el_c + (hpx / 2 - np.arange(hpx) - 0.5) / ppd
    return sample(faces, azel_dirs(az[None], el[:, None]))


def boost(a):
    """contrast stretched per crop (seams and steps)"""
    lo, hi = np.percentile(a, 1), np.percentile(a, 99)
    return (a - lo) / max(hi - lo, 1) * 255


def after_faces(name):
    st = json.loads(STATE.read_text())[name]
    before = load_files([Path(st["backup"]) / p.name for p in hd_paths(name)]) if "backup" in st else source(name)[0]
    after = [to_gl(read_rgb(st["written"][s]), r) if s in st["written"] else f for (s, r), f in zip(SIDES, before)]
    return before, after, st


def crops(name):
    """WORK/check/<sky>/: 1:1 crops (1200 x 700 px, the faces' own resolution) after and before the fix at the four
    face edges and the four face middles around the azimuth: at +3 degrees (the new horizon and terrain), +25 (the
    stretched sky) and +45 (the edge of the face up); the ones after also with boosted contrast (seams, steps)"""
    before, after, st = after_faces(name)
    G = inverse(*forward(np.array(st["envelope"]), st["level_line"], st.get("sky_mode", "stretch")))
    d = WORK / "check" / name; d.mkdir(parents=True, exist_ok=True)
    for az in range(0, 360, 45):
        kind = "edge" if az % 90 else "mid"
        for el in (3, 25, 45):
            for tag, f in (("after", after), ("before", before)):
                c = crop(f, az, el)
                save(c, d / f"{kind}{az:03d}_el{el:02d}_{tag}.png")
                if tag == "after":
                    save(boost(c), d / f"{kind}{az:03d}_el{el:02d}_{tag}_boost.png")
            # the original around the content that the crop after shows (the same picture where the map only
            # moves it; squeezed or stretched by the map's slope elsewhere)
            old = float(lookup(G, np.array([float(az)]), np.array([float(el)]))[0])
            save(crop(before, az, old), d / f"{kind}{az:03d}_el{el:02d}_before_samecontent.png")
    print(d)


def level_bands(name, src="hd"):
    """WORK/levels/<sky>_<src>_eye{0,1}.png: the band -10..+30, 3072 px wide in two halves, contrast levelled,
    ticks every degree (labels every 5) and azimuths every 30: for reading off a sky's level line"""
    from PIL import ImageDraw
    f = load_11(name) if src == "11" else load_files(hd_paths(name))
    el0, el1, w = -10, 30, 3072
    p = panorama(f, w, el0, el1) / 255
    p = np.clip(p / max(np.percentile(p, 99.5), 1e-3), 0, 1) ** 0.6
    hgt = p.shape[0]; ppd = hgt / (el1 - el0)
    im = Image.fromarray((p * 255).astype(np.uint8)); d = ImageDraw.Draw(im)
    for e in range(el0, el1 + 1):
        y = int((el1 - e) * ppd)
        for x in range(0, w, 24 if e % 5 else 8):
            d.line((x, y, x + (3 if e % 5 else 5), y), fill=(255, 0, 0) if e == 0 else (255, 255, 0))
        if e % 5 == 0:
            for x in range(0, w, 256):
                d.text((x + 2, y - 11), f"{e:+d}", fill=(255, 255, 0))
    for k in range(12):
        x = int((360 - k * 30) % 360 / 360 * w)
        d.text((x + 2, hgt - 24), f"az{k * 30}", fill=(0, 255, 255)); d.line((x, hgt - 30, x, hgt), fill=(0, 255, 255))
    out = WORK / "levels"; out.mkdir(parents=True, exist_ok=True)
    for i in range(2):
        im.crop((i * w // 2, 0, (i + 1) * w // 2, hgt)).save(out / f"{name}_{src}_eye{i}.png")
    print(out / f"{name}_{src}_eye[01].png")


def save(a, path, **kw):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(a, 0, 255).round().astype(np.uint8)).save(path, **kw)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pano"); p.add_argument("names", nargs="+"); p.add_argument("--out", required=True)
    p.add_argument("--w", type=int, default=4096); p.add_argument("--src", default="hd")
    p = sub.add_parser("seg"); p.add_argument("names", nargs="+"); p.add_argument("--out", required=True)
    p.add_argument("--src", default="hd")
    p = sub.add_parser("measure"); p.add_argument("names", nargs="*"); p.add_argument("--src", default="hd")
    p = sub.add_parser("fix"); p.add_argument("names", nargs="*"); p.add_argument("--install", action="store_true")
    p = sub.add_parser("crops"); p.add_argument("names", nargs="+")
    p = sub.add_parser("install"); p.add_argument("names", nargs="+")
    p = sub.add_parser("levels"); p.add_argument("names", nargs="+"); p.add_argument("--src", default="hd")
    a = ap.parse_args()
    if a.cmd == "pano":
        for n in a.names:
            f = load_11(n) if a.src == "11" else load_files(hd_paths(n))
            save(panorama(f, a.w, -30, 50), f"{a.out}/{n}_{a.src}.png")
    elif a.cmd == "fix":
        for n in a.names or SKIES:
            fix(n, a.install)
    elif a.cmd == "levels":
        for n in a.names:
            level_bands(n, a.src)
    elif a.cmd == "install":
        for n in a.names:
            install_fix(n)
    elif a.cmd == "crops":
        for n in a.names:
            crops(n)
    elif a.cmd == "measure":
        res = {}
        for n in a.names or SKIES:
            paths = None if a.src == "11" else hd_paths(n)
            f = load_11(n) if a.src == "11" else load_files(paths)
            m = cached_sky_map(n, a.src, f, paths); top = terrain_top(m); ft = flat_top(m, top)
            fl = ft[np.isfinite(ft)]
            res[n] = stats(top) | {"flat_p50": float(np.median(fl)) if len(fl) else None,
                                   "flat_p80": float(np.percentile(fl, 80)) if len(fl) else None,
                                   "flat_cover": float(len(fl) / len(ft)),
                                   "profile": top[::4].round(2).tolist(),
                                   "flat_profile": np.nan_to_num(ft[::4], nan=-99).round(2).tolist()}
            overlay(f, top, WORK / "measure" / f"{n}_{a.src}.jpg", flat=ft if a.src != "11" else None)
            print(n, " ".join(f"{k} {v:+.1f}" for k, v in res[n].items() if isinstance(v, float)), flush=True)
        out = WORK / "measure" / f"tops_{a.src}.json"
        old = json.loads(out.read_text()) if out.exists() else {}
        out.write_text(json.dumps(old | res, indent=0))
    elif a.cmd == "seg":
        for n in a.names:
            f = load_11(n) if a.src == "11" else load_files(hd_paths(n))
            m = sky_map(f)
            np.save(f"{a.out}/{n}_{a.src}_sky.npy", m.astype(np.float16))
            pano = panorama(f, m.shape[1], *SEG_EL)
            save(np.concatenate([pano, np.repeat(m[..., None] * 255, 3, -1)], 0), f"{a.out}/{n}_{a.src}_sky.jpg", quality=88)


if __name__ == "__main__":
    main()
