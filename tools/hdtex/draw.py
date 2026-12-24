#!/usr/bin/env python3
"""Redraw 1.1's textures as photos of the same thing, at most 1024 pixels, with the local ComfyUI.

    tools/hdtex/draw.py SET k9|post [--only stem,stem] [--seed N] [--part I/N]     (with ~/image_ai/venv/bin/python)

The method and its functions are those of the ET: Legacy textures (~/image_ai/work/etl_textures/METHOD.md);
this sets SG's work folder and sizes and leaves out the 2048 detail step.
Work folder ~/image_ai/work/sg_hd2: orig/ (1.1's files), maps/SET.tsv (texlist.py), maps/SET_prompts.py, out/SET/.
  k9:   FLUX.2 klein 9B redraw with repainted wrap edges, the largest surfaces first  -> out/SET/s1
        A picture in SAME is a colour variant of another one and takes over its redraw.
        A dark picture is brightened for the drawing and darkened again.
        LINES: {texture: (v or h, strips)} for boards with light lines between them, see darken_lines.
        EDGE: {texture: pixels} cut off all around, for a dark rim that the model takes for the end of the object;
        its drawing is trimmed.
  post: the size, colours, contrast and alpha of the original                        -> out/SET/final, out/SET/cmp
        KEEP: the original already has the final size and stays as it is.
        OUTLINE: plants that keep the outline of the drawing.
Both skip what exists; --only does its pictures again. --part shares post among N processes.
"""
import argparse, json, shutil, sys, time
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

sys.path.insert(0, str(Path.home() / "image_ai/work/etl_textures/tools"))
import etl_hd as E  # noqa: E402

E.BASE = Path.home() / "image_ai/work/sg_hd2"
LONGEST = 1024


def key(rel):
    return rel.rsplit(".", 1)[0]


def final_size(w, h):
    f = max(1.0, min(6.0 if max(w, h) < 160 else 4.0, LONGEST / max(w, h)))
    return max(64, round(w * f / 16) * 16), max(64, round(h * f / 16) * 16)


def listing(m, only):
    spec = E.prompt_module(m)
    info = E.BASE / "maps" / f"{m}.json"
    share = {k: v["share"] for k, v in json.load(open(info)).items()} if info.exists() else {}
    items = sorted(E.items(m, only), key=lambda x: -share.get(key(x[1]), 0))
    return spec, items, {key(l.split("\t")[1]): l.split("\t")[1] for l in open(E.BASE / "maps" / f"{m}.tsv")}


def drawing(root, rel, cutouts):
    im = Image.open(root / rel); rgb = im.convert("RGB"); opaque = None
    if key(rel) in cutouts:
        rgb = Image.composite(rgb, Image.new("RGB", rgb.size), im.getchannel("A"))
        opaque = np.asarray(im.getchannel("A")) > 127
    a = np.asarray(rgb, np.float32)
    seen = a[opaque] if opaque is not None else a.reshape(-1, 3)
    gain = min(90 / max(seen.mean(), 1), 250 / max(np.percentile(seen, 99), 1)) if seen.mean() < 60 else 1.0
    return rgb, max(gain, 1.0)


def k9(m, only, seed):
    spec, items, _ = listing(m, only)
    same, keep, cut = getattr(spec, "SAME", {}), getattr(spec, "KEEP", []), set(spec.CUTOUT)
    flat = set(spec.OBJECT); t0 = time.time()
    todo = [(r, p) for r, p in items if key(p) not in same and key(p) not in keep and (only or not E.stage(m, "s1", p).exists())]
    for n, (root, rel) in enumerate(todo, 1):
        rgb, gain = drawing(root, rel, cut); lines = getattr(spec, "LINES", {}).get(key(rel))
        if lines:
            rgb = darken_lines(rgb, *lines)
        e = getattr(spec, "EDGE", {}).get(key(rel), 0)
        rgb = rgb.crop((e, e, rgb.width - e, rgb.height - e)).resize(rgb.size, Image.BICUBIC) if e else rgb
        size = getattr(spec, "SIZE", {}).get(key(rel)) or final_size(*rgb.size)
        w, h = E.redraw_size(*size)
        bright = Image.fromarray((np.asarray(rgb, np.float32) * gain).clip(0, 255).astype(np.uint8))
        k = min(2.0, w / rgb.size[0])
        ref = bright.resize((round(rgb.size[0] * k), round(rgb.size[1] * k)), Image.BICUBIC)
        prompt = f"Redraw this as a high-resolution photo of {E.desc(spec.D, rel)}. {E.STYLE}"
        new = np.asarray(E.redraw9_at(ref, prompt, w, h, seed), np.float32)
        tx, ty = E.tiling(rgb); seams = not E.names(rel) & flat and (tx or ty)
        if seams:
            new = E.fix_seams9(new, bright, tx, ty, prompt, seed)
        dst = E.stage(m, "s1", rel); dst.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray((new / gain).clip(0, 255).astype(np.uint8)).save(dst)
        print(f"k9 {n}/{len(todo)} {rel} {w}x{h}{' seams' if seams else ''}{f' gain {gain:.1f}' if gain > 1 else ''} {time.time() - t0:.0f}s", flush=True)


def darken_lines(rgb, way, strips):
    """the thin light lines between boards that 1.1's sharpening left, dark: the model takes them for daylight.
    strips: (from, to) across the boards, or (from, to, start, end), as shares of the picture"""
    a = np.asarray(rgb, np.float32)
    if way == "h":
        a = a.transpose(1, 0, 2)
    lum = a.mean(2); h, w = lum.shape; inside = np.zeros(lum.shape, bool)
    for x0, x1, *run in strips:
        y0, y1 = run or (0, 1)
        inside[int(y0 * h):int(np.ceil(y1 * h)), max(0, int(x0 * w) - 1):int(np.ceil(x1 * w)) + 1] = True
    low = ndi.grey_opening(lum, size=(1, 3))   # without lines of one or two pixels
    thin = inside & (lum - low > 0.12 * lum.mean() + 4)
    dark = 0.45
    if max(x[1] - x[0] for x in strips) > 0.1:   # a whole field of boards: lines that run on take the board's colour
        thin = ndi.binary_dilation(ndi.binary_opening(thin, np.ones((6, 1))), np.ones((5, 1))) & inside; dark = 0.85
    a = np.where(thin[..., None], dark * ndi.grey_opening(a, size=(1, 3, 1)), a)
    a = a.clip(0, 255).astype(np.uint8)
    return Image.fromarray(a.transpose(1, 0, 2) if way == "h" else a)


def fill_cutout(a, original):
    """where the drawing left the black background inside the original's outline: the nearest drawn colour"""
    o = np.asarray(original.convert("RGBA").resize((a.shape[1], a.shape[0]), Image.BICUBIC), np.float32)
    empty = a.max(2) < 9
    wrong = ndi.binary_dilation(empty, iterations=2) & (o[..., 3] > 100) & (o[..., :3].max(2) > 24)
    near = ndi.distance_transform_edt(ndi.binary_dilation(empty, iterations=3), return_indices=True)[1]
    out = a.copy(); out[wrong] = a[near[0], near[1]][wrong]
    return out


def trim(a):
    """cuts off the black background around an object that was drawn a little too small"""
    dark = a.max(2) < 30; rows = np.where(dark.mean(1) < 0.4)[0]; cols = np.where(dark.mean(0) < 0.4)[0]
    return a[rows[0] + 2:rows[-1] - 1, cols[0] + 2:cols[-1] - 1]


def own_outline(drawn, original):
    """a plant drawn on black with the outline of the drawing, in the original's colours"""
    o = np.asarray(original.convert("RGBA"), np.float32); o = o[..., :3][o[..., 3] > 127]
    top = ndi.gaussian_filter(drawn.max(2), 0.6); alpha = ((top - 14) / 26).clip(0, 1); have = alpha > 0.7
    d = drawn[have]; new = (drawn - d.mean(0)) * (o.std() / max(d.std(), 1)).clip(0.8, 1.25) + 0.5 * (o.mean(0) + d.mean(0) * o.mean() / d.mean())
    near = ndi.distance_transform_edt(~have, return_indices=True)[1]
    new = np.where(have[..., None], new, new[near[0], near[1]])
    return Image.fromarray(np.dstack([new, alpha * 255]).clip(0, 255).astype(np.uint8), "RGBA")


def post(m, only, part):
    spec, items, files = listing(m, only)
    same, keep = getattr(spec, "SAME", {}), getattr(spec, "KEEP", [])
    sizes = getattr(spec, "SIZE", {})
    todo = [x for i, x in enumerate(items) if i % part[1] == part[0] and (only or not (E.BASE / "out" / m / "final" / x[1]).exists())]
    ready = set()
    for root, rel in todo:
        if key(rel) in keep:
            dst = E.BASE / "out" / m / "final" / rel; dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy(root / rel, dst)
            continue
        base = files[same[key(rel)]] if key(rel) in same else rel
        src = E.stage(m, "s1", base)
        if not src.exists():
            print("no redraw yet:", rel); continue
        original = Image.open(root / rel); rgb = original.convert("RGB"); tx, ty = E.tiling(Image.open(root / base).convert("RGB"))
        drawn = np.asarray(Image.open(src).convert("RGB"), np.float32)
        drawn = fill_cutout(drawn, original) if key(rel) in spec.CUTOUT and key(rel) not in getattr(spec, "OUTLINE", []) else drawn
        if key(rel) in getattr(spec, "EDGE", {}):
            drawn = trim(drawn)
        new = E.resize_wrap(drawn, *(sizes.get(key(rel)) or final_size(*rgb.size)), tx, ty)
        for stage in ("s2", "s1") if base != rel else ("s2",):   # E.run_post reads both for its comparison picture
            dst = E.stage(m, stage, rel); dst.parent.mkdir(parents=True, exist_ok=True)
            Image.fromarray(new.clip(0, 255).astype(np.uint8)).save(dst)
        ready.add(key(rel))
    if ready:
        E.run_post(m, ready)
    for root, rel in todo:
        if key(rel) in ready & set(getattr(spec, "OUTLINE", [])):
            drawn = np.asarray(Image.open(E.stage(m, "s2", rel)).convert("RGB"), np.float32)
            own_outline(drawn, Image.open(root / rel)).save(E.BASE / "out" / m / "final" / rel)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("set"); ap.add_argument("phase", choices=["k9", "post"])
    ap.add_argument("--only", default=""); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--part", default="0/1")
    a = ap.parse_args()
    only = set(a.only.split(",")) - {""}
    if a.phase == "k9":
        k9(a.set, only, a.seed)
    else:
        post(a.set, only, tuple(int(x) for x in a.part.split("/")))
