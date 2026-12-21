"""halo.py MAP VARIANT_DIR [--cell 128]: where a variant (light change) differs from the build, per cell of up faces
and walls: cells the variant lifted by more than 15%, with the build's, the variant's and 1.1's mean. A halo outside a
window shows as lifted cells that end above 1.1 (var/1.1 > 1.3 flagged)"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_REPO = _os.path.dirname(_os.path.dirname(_os.path.dirname(_HERE)))
import argparse, sys
import numpy as np
sys.path.insert(0, _HERE)
from floorstat import samples, REPO
from pathlib import Path
ap = argparse.ArgumentParser(); ap.add_argument("map"); ap.add_argument("var"); ap.add_argument("--cell", type=float, default=128)
a = ap.parse_args(); m = a.map
short = (m.split("_", 1)[1]).replace("_", "")
pk = REPO / f"build/hdpkg/smokinguns/sgmap{short}_src.dpkdir/maps"
O, _ = samples(REPO / f"build/maps/{m}/orig/{m}.bsp")
B, _ = samples(pk / f"{m}.bsp", pk / m)
V, _ = samples(Path(a.var) / f"maps/{m}.bsp", Path(a.var) / f"maps/{m}")
def grid(D, sel):
    k = np.floor(D["p"][sel] / a.cell).astype(int)
    keys, inv = np.unique(k, axis=0, return_inverse=True); inv = inv.ravel()
    w = np.bincount(inv, weights=D["w"][sel]); l = np.bincount(inv, weights=D["w"][sel] * D["c"][sel].mean(1))
    return {tuple(kk): (ww, ll / ww) for kk, ww, ll in zip(keys, w, l)}
for lab, f in (("up", lambda n: n[:, 2] < -0.7), ("walls", lambda n: np.abs(n[:, 2]) < 0.3)):
    go, gb, gv = grid(O, f(O["n"])), grid(B, f(B["n"])), grid(V, f(V["n"]))
    ks = [k for k in gb if k in gv and k in go and gb[k][0] > a.cell ** 2 * 0.3]
    up = [k for k in ks if gv[k][1] > 1.15 * gb[k][1]]
    hot = [k for k in up if gv[k][1] > 1.3 * go[k][1]]
    r = lambda D, kk: np.array([D[k][1] for k in kk])
    print(f"{m} {lab}: {len(ks)} cells, lifted >15%: {len(up)}, of those above 1.3x 1.1: {len(hot)}")
    if up:
        print(f"   lifted cells: build/1.1 median {np.median(r(gb, up) / r(go, up)):.2f}, variant/1.1 median {np.median(r(gv, up) / r(go, up)):.2f}")
    for k in sorted(hot, key=lambda k: -gv[k][1] / go[k][1])[:12]:
        c = np.array(k) * a.cell
        print(f"   hot {c[0]:.0f} {c[1]:.0f} {c[2]:.0f}: 1.1 {go[k][1]:.1f} build {gb[k][1]:.1f} variant {gv[k][1]:.1f}")
