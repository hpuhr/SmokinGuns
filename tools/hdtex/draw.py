#!/usr/bin/env python3
"""Redraw 1.1's textures as photos of the same thing, at most 1024 pixels, with the local ComfyUI.

    tools/hdtex/draw.py SET k9|post [--only stem,stem] [--seed N] [--part I/N]     (with ~/image_ai/venv/bin/python)

The method and its functions are those of the ET: Legacy textures (~/image_ai/work/etl_textures/METHOD.md);
this sets SG's work folder and sizes and leaves out the 2048 detail step.
Work folder ~/image_ai/work/sg_hd2: orig/ (1.1's files), maps/SET.tsv (texlist.py), maps/SET_prompts.py, out/SET/.
  k9:   FLUX.2 klein 9B redraw with repainted wrap edges, the largest surfaces first  -> out/SET/s1
        A picture in SAME is a colour variant of another one and takes over its redraw.
        A dark picture is brightened for the drawing and darkened again.
  post: the size, colours, contrast and alpha of the original                        -> out/SET/final, out/SET/cmp
        KEEP: the original already has the final size and stays as it is.
Both skip what exists; --only does its pictures again. --part shares post among N processes.
"""
import argparse, json, shutil, sys, time
from pathlib import Path
import numpy as np
from PIL import Image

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
        rgb, gain = drawing(root, rel, cut)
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
        rgb = Image.open(root / rel).convert("RGB"); tx, ty = E.tiling(Image.open(root / base).convert("RGB"))
        new = E.resize_wrap(np.asarray(Image.open(src).convert("RGB"), np.float32), *(sizes.get(key(rel)) or final_size(*rgb.size)), tx, ty)
        for stage in ("s2", "s1") if base != rel else ("s2",):   # E.run_post reads both for its comparison picture
            dst = E.stage(m, stage, rel); dst.parent.mkdir(parents=True, exist_ok=True)
            Image.fromarray(new.clip(0, 255).astype(np.uint8)).save(dst)
        ready.add(key(rel))
    if ready:
        E.run_post(m, ready)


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
