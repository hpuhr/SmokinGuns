#!/usr/bin/env python3
"""Redraw 1.1's textures as photos of the same thing, at most 1024 pixels, with the local ComfyUI.

    tools/hdtex/draw.py SET k9|post [--only stem,stem] [--seed N]      (with ~/image_ai/venv/bin/python)

The method and its functions are those of the ET: Legacy textures (~/image_ai/work/etl_textures/METHOD.md);
this only sets SG's work folder and size, and leaves out the 2048 detail step.
Work folder ~/image_ai/work/sg_hd2: orig/ (1.1's files), maps/SET.tsv, maps/SET_prompts.py, out/SET/.
  k9:   FLUX.2 klein 9B redraw with repainted wrap edges       -> out/SET/s1
  post: the size, colours, contrast and alpha of the original  -> out/SET/final, out/SET/cmp
"""
import argparse, sys
from pathlib import Path
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path.home() / "image_ai/work/etl_textures/tools"))
import etl_hd as E  # noqa: E402

E.BASE = Path.home() / "image_ai/work/sg_hd2"
LONGEST = 1024


def final_size(w, h):
    f = min(4.0, LONGEST / max(w, h))
    return max(64, round(w * f / 16) * 16), max(64, round(h * f / 16) * 16)


E.final_size = final_size


def shrink(m, only):
    """the redraw (1 megapixel) at the final size"""
    for root, rel in E.items(m, only):
        src = E.stage(m, "s1", rel)
        if not src.exists():
            continue
        rgb = Image.open(root / rel).convert("RGB")
        tx, ty = E.tiling(rgb)
        new = E.resize_wrap(np.asarray(Image.open(src).convert("RGB"), np.float32), *final_size(*rgb.size), tx, ty)
        dst = E.stage(m, "s2", rel); dst.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(new.clip(0, 255).astype(np.uint8)).save(dst)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("set"); ap.add_argument("phase", choices=["k9", "post"])
    ap.add_argument("--only", default=""); ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    only = set(a.only.split(",")) - {""}
    if a.phase == "k9":
        E.run_k9(a.set, only, a.seed)
    else:
        shrink(a.set, only); E.run_post(a.set, only)
