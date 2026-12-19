#!/usr/bin/env python3
"""Give HD cutout textures back the transparency of their Smokin' Guns 1.1 originals.

    tools/hdtex_alpha.py [--check] [--dpkdir DIR] [REL...]

Some HD textures in build/hdpkg came out opaque (alpha 255 everywhere) though their 1.1 originals cut
the picture out with alpha: plant_fern, the spider webs, two wanted posters. Their shaders draw them with
alphaFunc GE128, so the game showed the black background around the leaves, threads and torn paper.

The HD colour images keep the originals' outlines on a black background, so the mask is the original's
alpha scaled up, not a new picture: scaled with a bicubic filter; where it is between 16 and 240 (the
edge, a few HD pixels wide) the HD image decides, leaf where it has colour, cut where it is black; near-black
HD pixels that join the background are cut inside the mask too (the HD webs' threads are thinner than
the original's scaled up), black ones enclosed by colour stay (a poster's lettering); then a feather of
about one pixel, so mipmaps fade the edge. The colour stays as it is.

--check only lists the HD textures whose originals have transparency and the HD ones don't, with the
share of the HD image's coloured pixels that lie inside the scaled original mask; a texture is changed
only when that is at least 0.98, else its outlines moved and it needs a redraw, not a mask.

REL: texture paths in the package (default: the ones checked by hand, see CHECKED). Writes in place.
"""
import argparse, io, sys, zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

REPO = Path(__file__).resolve().parent.parent
DPKDIR = REPO / "build/hdpkg/smokinguns/sghd_src.dpkdir"
PAKS = ["/usr/games/smokinguns/smokinguns/sg_pak0.pk3", "/usr/games/smokinguns/smokinguns/included_fanpak0.pk3"]
# compared at 1:1 with the scaled original alpha: the outlines are the original's
CHECKED = ["textures/sg_plant/plant_fern.tga", "textures/sg_other/misc_web1.tga", "textures/sg_other/misc_web2.tga",
           "textures/sg_pictures/cloth_chicowanted.tga", "textures/sg_pictures/cloth_redwanted.tga"]
MIN_INSIDE = 0.98
DARK = 24  # largest channel below this: the black background, or the dark fade into it


def originals():
    """lower-case path without extension -> (pak, member) of the 1.1 images with alpha"""
    out = {}
    for pak in PAKS:
        z = zipfile.ZipFile(pak)
        for n in z.namelist():
            if n.lower().endswith((".tga", ".png")):
                out.setdefault(n.rsplit(".", 1)[0].lower(), (pak, n))
    return out


def load_orig(origs, rel):
    pak, n = origs[rel.rsplit(".", 1)[0].lower()]
    return Image.open(io.BytesIO(zipfile.ZipFile(pak).read(n))).convert("RGBA")


def mask(orig, hd):
    """the original alpha at the HD size, its edge fitted to the HD image's coloured area, feathered"""
    a = np.asarray(orig.getchannel("A").resize(hd.size, Image.BICUBIC), np.float32)
    lum = np.asarray(hd.convert("RGB"), np.float32).max(axis=2)
    m = a >= 240
    # in the edge band: coloured HD pixels are leaf; the darker the HD pixel, the more of the original's
    # alpha it needs
    m |= (a > 16) & (((a >= 128) & (lum >= DARK)) | ((a >= 32) & (lum >= 2 * DARK)))
    # near-black HD pixels joined to the background outside the mask are background: the colour images
    # fade to black over a pixel or two at the edges, which alphaFunc would show as a dark rim
    labels, _ = ndimage.label(lum < DARK)
    outside = np.unique(labels[(a <= 16) & (labels > 0)])
    m &= ~np.isin(labels, outside)
    return Image.fromarray(m.astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(0.6))


def inside(orig, hd):
    """share of the HD image's coloured pixels inside the scaled original mask"""
    a = np.asarray(orig.getchannel("A").resize(hd.size, Image.BICUBIC)) >= 32
    c = np.asarray(hd.convert("RGB")).max(axis=2) >= 32
    return (a & c).sum() / max(1, c.sum())


def candidates(dpkdir, origs):
    for f in sorted(dpkdir.rglob("*")):
        if f.suffix.lower() not in (".tga", ".png") or not f.is_file():
            continue
        rel = str(f.relative_to(dpkdir))
        if rel.rsplit(".", 1)[0].lower() not in origs:
            continue
        o = load_orig(origs, rel)
        if np.asarray(o.getchannel("A")).min() == 255:
            continue
        hd = Image.open(f)
        if hd.mode == "RGBA" and np.asarray(hd.getchannel("A")).min() < 255:
            continue
        yield rel, o, hd


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("rels", nargs="*")
    ap.add_argument("--dpkdir", type=Path, default=DPKDIR)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    origs = originals()
    if a.check:
        for rel, o, hd in candidates(a.dpkdir, origs):
            print(f"{inside(o, hd):.4f} {rel} {o.size} -> {hd.size}")
        return
    for rel in a.rels or CHECKED:
        f = a.dpkdir / rel
        o, hd = load_orig(origs, rel), Image.open(f)
        hd.load()
        if hd.mode == "RGBA" and np.asarray(hd.getchannel("A")).min() < 255:
            print(f"{rel}: has transparency already, left alone")
            continue
        q = inside(o, hd)
        if q < MIN_INSIDE:
            print(f"{rel}: {q:.4f} of the colour inside the 1.1 mask < {MIN_INSIDE}: the outlines moved, "
                  "needs a redraw; left alone")
            continue
        out = hd.convert("RGB").convert("RGBA")
        out.putalpha(mask(o, hd))
        out.save(f)
        print(f"{rel}: {q:.4f} inside, alpha mean {np.asarray(o.getchannel('A')).mean():.1f} (1.1) -> "
              f"{np.asarray(out.getchannel('A')).mean():.1f}")


if __name__ == "__main__":
    sys.exit(main())
