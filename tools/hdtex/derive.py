#!/usr/bin/env python3
"""Normal, occlusion, roughness and metal maps calculated from a finished HD colour picture.

    tools/hdtex/derive.py COLOUR KIND OUT_STEM [--clamp]        (needs numpy, scipy and Pillow)

Writes OUT_STEM_n.png (normal, green pointing down the picture, as Daemon reads normalMap) and
OUT_STEM_orm.png (occlusion red, roughness green, metal blue: Daemon's physicalMap) at half the size.
No model is involved: brightness is read as height, and the relief of every picture of a KIND gets the
same mean slope, so that neighbouring textures look equally deep. The picture tiles unless --clamp or it
has an alpha channel. The method is part 5 of ~/image_ai/work/etl_textures/METHOD.md.

The names end in _n and not _norm: Daemon loads NAME_norm by itself with r_dpMaterial 1 and then reads
green as pointing up.
"""
import argparse
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

#            slope  roughness  metal
KINDS = {
    "stone":  (0.22, 0.85, 0),   # 0.45, as in the Godot port of ET, drew a net of bright ridges in Daemon
    "plaster": (0.12, 0.90, 0),
    "wood":   (0.30, 0.75, 0),
    "metal":  (0.25, 0.50, 0.9),
    "rust":   (0.12, 0.85, 0),   # metal rusty all over: as "metal" it became glossy black lumps
    "ground": (0.45, 0.95, 0),
    "fine":   (0.13, 0.95, 0),   # fine sand and snow
    "leaves": (0.35, 0.60, 0),
    "cloth":  (0.30, 0.90, 0),
    "glass":  (0.05, 0.10, 0),
}
BANDS = (0.75, 1.5, 3, 6, 12, 24, 48)   # blurs in pixels of a 1024 picture


def luminance(rgb):
    return ((rgb / 255) ** 2.2 @ np.array([0.2126, 0.7152, 0.0722])) ** (1 / 2.2)


def height(lum, wrap, solid=None):
    """brightness as height: bright is high, and broad shapes count more than fine ones"""
    mode = "wrap" if wrap else "nearest"
    k = max(lum.shape) / 1024
    if solid is None:
        blur = lambda s: gaussian_filter(lum, s, mode=mode)  # noqa: E731
    else:  # a cutout: only its opaque pixels count
        blur = lambda s: gaussian_filter(lum * solid, s, mode=mode) / np.maximum(gaussian_filter(solid, s, mode=mode), 1e-3)  # noqa: E731
    h, last = np.zeros_like(lum), lum
    for s in BANDS:
        b = blur(s * k)
        h += (last - b) * s ** 0.7
        last = b
    return h


def slopes(h, wrap):
    if wrap:
        return (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2
    gy, gx = np.gradient(h)
    return gx, gy


def occlusion(h, wrap, reach):
    """1 minus the mean sine of the steepest rise in 8 directions within reach pixels"""
    p = 0 if wrap else reach
    a = np.pad(h, p, mode="edge") if p else h
    steps = sorted({max(1, round(reach ** (i / 11))) for i in range(12)})
    total = np.zeros_like(a)
    for dx, dy in ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)):
        rise = np.zeros_like(a)
        for s in steps:
            rise = np.maximum(rise, (np.roll(a, (-dy * s, -dx * s), (0, 1)) - a) / (s * np.hypot(dx, dy)))
        total += rise / np.sqrt(1 + rise ** 2)
    ao = 1 - total / 8
    return ao[p:-p, p:-p] if p else ao


def derive(im, kind, wrap=True):
    slope, rough, metal = KINDS[kind]
    rgb = np.asarray(im.convert("RGB"), float)
    solid = None
    if im.mode == "RGBA":
        solid, wrap = (np.asarray(im.getchannel("A")) > 127).astype(float), False
    lum = luminance(rgb)
    h = height(lum, wrap, solid)
    gx, gy = slopes(h, wrap)
    inside = solid > 0 if solid is not None else np.ones(lum.shape, bool)
    if solid is not None:  # the step from a leaf to the empty part is no slope
        gx, gy = gx * solid, gy * solid
    k = slope / max(np.sqrt((gx ** 2 + gy ** 2)[inside].mean()), 1e-6)
    n = np.stack([-gx * k, -gy * k, np.ones_like(gx)], -1)   # x right, y down
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    ao = occlusion(h * k, wrap, max(4, round(48 * max(lum.shape) / 1024)))
    if solid is not None:
        ao = np.where(inside, ao, 1)
    crevice = np.clip((1 - ao) / 0.5, 0, 1)
    r = np.clip(rough + 0.15 * crevice - 0.15 * (lum - lum[inside].mean()), 0.04, 1)
    m = np.zeros_like(lum)
    if metal:  # rust, coloured and more red than blue, is no metal
        hi, lo = rgb.max(-1), rgb.min(-1)
        rust = np.clip(((hi - lo) / np.maximum(hi, 1) - 0.12) / 0.18, 0, 1) * (rgb[..., 0] > rgb[..., 2])
        m = metal * (1 - rust)
    orm = np.stack([ao, r, m], -1)
    size = (lum.shape[1] // 2, lum.shape[0] // 2)
    save = lambda a: Image.fromarray((a.clip(0, 1) * 255 + 0.5).astype(np.uint8))  # noqa: E731
    return save(n * 0.5 + 0.5), save(orm).resize(size, Image.BOX)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("colour"); ap.add_argument("kind", choices=KINDS); ap.add_argument("out")
    ap.add_argument("--clamp", action="store_true")
    a = ap.parse_args()
    n, orm = derive(Image.open(a.colour), a.kind, not a.clamp)
    n.save(a.out + "_n.png"); orm.save(a.out + "_orm.png")
