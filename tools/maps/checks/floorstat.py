"""floorstat.py MAP [--pkg DIR] [--save NPZ]: the light floor of 1.1's BSP and of the build.

Samples every lit triangle (lightmapped, not sky/caulk/nodraw/hidden/clip) with about one point per 8x8 units
(each point weighted by its share of the triangle's area), reads the lightmap there (nearest luxel), and reports
per BSP:
  floor   the most common RGB among the dark luxels (mean below the 30th percentile) and its area share
  min     the lowest luxel mean (RGB mean) over lit surfaces; p1 its 1st percentile
  shade   the mean of the luxels darker than 1.5 x 1.1's floor (same threshold for both BSPs)
1.1's points with no lit build surface within 24 units and a like facing (dot > 0.7) are left out (surfaces
the build removed or replaced). "matched" pairs every kept 1.1 point in the shade with the nearest such build
point: the mean of both (a second, noisy check at the same spots).
1.1: work/orig/MAP.bsp (internal 128x128 lightmaps). Build: the package's maps/MAP.bsp and maps/MAP/lm_*.tga."""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_REPO = _os.path.dirname(_os.path.dirname(_os.path.dirname(_HERE)))
import argparse, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

REPO = Path(_REPO + "")
SKIP = ("sky", "caulk", "nodraw", "hidden", "clip", "trigger", "hint", "skip", "origin", "areaportal", "fog")


def lump(b, i):
    o, n = struct.unpack_from("<ii", b, 8 + 8 * i)
    return b[o:o + n]


def samples(bsp, lmdir=None, step=8.0, seed=1):
    """points (N,3), normals (N,3), weights (N,), colours (N,3), shader index (N,), shader names"""
    b = Path(bsp).read_bytes()
    sh = [lump(b, 1)[i*72:i*72+64].split(b"\0")[0].decode() for i in range(len(lump(b, 1)) // 72)]
    V = np.frombuffer(lump(b, 10), np.dtype([("p", "<f4", 3), ("st", "<f4", 2), ("lm", "<f4", 2),
                                                ("n", "<f4", 3), ("c", "u1", 4)]))
    I = np.frombuffer(lump(b, 11), np.int32)
    S = lump(b, 13)
    if lmdir:
        files = sorted(Path(lmdir).glob("lm_*.tga"))
        lms = {}
        def LM(k):
            if k < 0 or k >= len(files) or k % 2:
                return None
            if k not in lms:
                lms[k] = np.asarray(Image.open(files[k]).convert("RGB"))
            return lms[k]
    else:
        arr = np.frombuffer(lump(b, 14), np.uint8).reshape(-1, 128, 128, 3)
        LM = lambda k: arr[k] if 0 <= k < len(arr) else None
    rng = np.random.default_rng(seed)
    out = {k: [] for k in "p n w c s".split()}
    for s in range(len(S) // 104):
        si, _, typ, fv, nv, fi, ni, lmn = struct.unpack_from("<8i", S, s * 104)
        name = sh[si].lower()
        if not ni or typ not in (1, 2, 3) or lmn < 0 or any(k in name for k in SKIP):
            continue
        lm = LM(lmn)
        if lm is None:
            continue
        tri = I[fi:fi + ni].reshape(-1, 3) + fv
        P = V["p"][tri].astype(float)
        UV = V["lm"][tri].astype(float)
        cr = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
        area = 0.5 * np.linalg.norm(cr, axis=1)
        ok = area > 1e-3
        P, UV, cr, area = P[ok], UV[ok], cr[ok], area[ok]
        if not len(P):
            continue
        nrm = cr / (2 * area[:, None])
        cnt = np.maximum(1, np.round(area / step ** 2).astype(int))
        k = np.repeat(np.arange(len(P)), cnt)
        r1, r2 = rng.random(len(k)), rng.random(len(k))
        flip = r1 + r2 > 1
        r1[flip], r2[flip] = 1 - r1[flip], 1 - r2[flip]
        w0 = 1 - r1 - r2
        pts = P[k, 0] * w0[:, None] + P[k, 1] * r1[:, None] + P[k, 2] * r2[:, None]
        uv = UV[k, 0] * w0[:, None] + UV[k, 1] * r1[:, None] + UV[k, 2] * r2[:, None]
        h, w = lm.shape[:2]
        col = lm[np.clip((uv[:, 1] * h).astype(int), 0, h - 1), np.clip((uv[:, 0] * w).astype(int), 0, w - 1)]
        out["p"].append(pts); out["n"].append(nrm[k]); out["w"].append((area / cnt)[k])
        out["c"].append(col.astype(float)); out["s"].append(np.full(len(k), si))
    return ({k: np.concatenate(v) for k, v in out.items()}, sh)


def floor_of(c, w):
    m = c.mean(1)
    dark = m <= np.quantile(m, 0.3)
    q = np.round(c[dark]).astype(int)
    keys, inv = np.unique(q, axis=0, return_inverse=True)
    sums = np.bincount(inv.ravel(), weights=w[dark])
    j = sums.argmax()
    return tuple(int(x) for x in keys[j]), sums[j] / w.sum()


def wq(x, w, q):
    o = np.argsort(x)
    cw = np.cumsum(w[o]) / w.sum()
    return x[o][np.searchsorted(cw, q)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("map")
    ap.add_argument("--pkg")
    ap.add_argument("--new", help="build BSP (default: the package's)")
    ap.add_argument("--lm", help="build lightmap dir")
    ap.add_argument("--save")
    a = ap.parse_args()
    name = a.map
    orig = REPO / f"build/maps/{name}/orig/{name}.bsp"
    if a.new:
        nb, nl = Path(a.new), Path(a.lm)
    else:
        short = (name.split("_", 1)[1] if "_" in name else name).replace("_", "")
        pk = Path(a.pkg) if a.pkg else REPO / f"build/hdpkg/smokinguns/sgmap{short}_src.dpkdir"
        nb, nl = pk / f"maps/{name}.bsp", pk / f"maps/{name}"
    O, osh = samples(orig)
    N, nsh = samples(nb, nl)
    tree = cKDTree(N["p"])
    d, j = tree.query(O["p"], k=8, distance_upper_bound=24)
    jj = np.where(np.isfinite(d), j, 0)
    dots = (N["n"][jj] * O["n"][:, None, :]).sum(2)
    good = np.isfinite(d) & (dots > 0.7)
    keep = good.any(1)
    first = np.where(keep, good.argmax(1), 0)
    match = jj[np.arange(len(jj)), first]
    res = {}
    for lab, D, sel in (("1.1", O, keep), ("1.1all", O, np.ones(len(O["w"]), bool)), ("build", N, None)):
        c = D["c"] if sel is None else D["c"][sel]
        w = D["w"] if sel is None else D["w"][sel]
        f, share = floor_of(c, w)
        m = c.mean(1)
        res[lab] = dict(floor=f, share=share, min=m.min(), p1=wq(m, w, 0.01), p05=wq(m, w, 0.005), black=w[m < 1].sum() / w.sum(), mean=np.average(m, weights=w),
                        area=w.sum(), m=m, w=w)
    thr = 1.5 * np.mean(res["1.1"]["floor"])
    for lab in res:
        r = res[lab]
        sh_ = r["m"] < thr
        r["shade"] = np.average(r["m"][sh_], weights=r["w"][sh_]) if sh_.any() else np.nan
        r["shade_share"] = r["w"][sh_].sum() / r["w"].sum()
    om = O["c"][keep].mean(1); nm = N["c"][match[keep]].mean(1); ow = O["w"][keep]
    shd = om < thr
    if not shd.any():
        shd = om <= np.quantile(om, 0.1)
        print("  (no 1.1 point below the threshold: matched over 1.1's darkest tenth)")
    mo, mn = np.average(om[shd], weights=ow[shd]), np.average(nm[shd], weights=ow[shd])
    lowfrac = ow[shd][nm[shd] < om[shd] * 0.95].sum() / ow[shd].sum()
    med = wq(nm[shd] / np.maximum(om[shd], 1), ow[shd], 0.5)
    print(f"{name}: 1.1 area kept {res['1.1']['area']/res['1.1all']['area']:.0%}, shade threshold {thr:.1f}")
    for lab in ("1.1all", "1.1", "build"):
        r = res[lab]
        print(f"  {lab:6s} floor {tuple(r['floor'])} {r['share']:5.1%}  min {r['min']:5.1f} black {r['black']:.2%} p0.5 {r['p05']:5.1f}  p1 {r['p1']:5.1f}  "
              f"shade {r['shade']:5.1f} ({r['shade_share']:5.1%})  mean {r['mean']:5.1f}")
    print(f"  matched shade: 1.1 {mo:5.1f}  build {mn:5.1f}  x{mn/mo:.2f}  median ratio x{med:.2f}, {lowfrac:.0%} of it >5% darker)")
    print(f"  RESULT {name} | {tuple(res['1.1']['floor'])} {res['1.1']['share']:.0%} | {res['1.1']['p05']:.1f} | "
          f"{tuple(res['build']['floor'])} {res['build']['share']:.0%} | {res['build']['min']:.1f} | "
          f"{res['1.1']['shade']:.1f} | {res['build']['shade']:.1f} | x{res['build']['shade']/res['1.1']['shade']:.2f}"
          f" | x{med:.2f} | {lowfrac:.0%}")
    pq = lambda m, w: " ".join(f"{wq(m, w, q):5.1f}" for q in (0.1, 0.25, 0.4, 0.5))
    print(f"  percentiles 10/25/40/50: 1.1 {pq(res['1.1']['m'], res['1.1']['w'])}   build {pq(res['build']['m'], res['build']['w'])}")
    d40 = om <= wq(om, ow, 0.4)
    print(f"  matched over 1.1's darkest 40%: 1.1 {np.average(om[d40], weights=ow[d40]):5.1f}  "
          f"build {np.average(nm[d40], weights=ow[d40]):5.1f}")
    if a.save:
        np.savez(a.save, op=O["p"][keep], oc=O["c"][keep], ow=ow, nc=N["c"][match[keep]], np_=N["p"][match[keep]])


if __name__ == "__main__":
    main()
