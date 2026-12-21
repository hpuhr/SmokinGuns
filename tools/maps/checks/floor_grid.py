"""grid.py MAP [--new BSP --lm DIR] [--cell 128] [--top 25]: like rockinv/upgrid.py, with floorstat.py's samples:
area-weighted mean lightmap light of up faces (nz > 0.7; the triangles wind clockwise, so the cross product points down) and of walls (|nz| < 0.3) per CELL cube, build against 1.1;
cells where 1.1 has at least 0.3 cell^2 of that facing and the build has some. Prints the share of area in cells
below 0.9 (--shade S: only cells whose 1.1 mean is below S), then the cells below 0.9 grouped into clusters (cells touching, 26-neighbourhood), largest area first."""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_REPO = _os.path.dirname(_os.path.dirname(_os.path.dirname(_HERE)))
import argparse, sys
import numpy as np
sys.path.insert(0, _HERE)
from floorstat import samples, REPO
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("map"); ap.add_argument("--new"); ap.add_argument("--lm")
ap.add_argument("--cell", type=float, default=128); ap.add_argument("--shade", type=float, default=1e9); ap.add_argument("--top", type=int, default=25)
a = ap.parse_args()
m = a.map
if a.new:
    nb, nl = Path(a.new), Path(a.lm)
else:
    short = (m.split("_", 1)[1]).replace("_", "")
    pk = REPO / f"build/hdpkg/smokinguns/sgmap{short}_src.dpkdir/maps"
    nb, nl = pk / f"{m}.bsp", pk / m
O, _ = samples(REPO / f"build/maps/{m}/orig/{m}.bsp")
N, _ = samples(nb, nl)


def grid(D, sel):
    k = np.floor(D["p"][sel] / a.cell).astype(int)
    keys, inv = np.unique(k, axis=0, return_inverse=True)
    inv = inv.ravel()
    w = np.bincount(inv, weights=D["w"][sel])
    l = np.bincount(inv, weights=D["w"][sel] * D["c"][sel].mean(1))
    return {tuple(kk): (ww, ll / ww) for kk, ww, ll in zip(keys, w, l)}


for lab, f in (("up", lambda n: n[:, 2] < -0.7), ("walls", lambda n: np.abs(n[:, 2]) < 0.3)):
    go, gn = grid(O, f(O["n"])), grid(N, f(N["n"]))
    rows = {k: (go[k], gn[k]) for k in go if k in gn and go[k][0] > a.cell ** 2 * 0.3 and go[k][1] < a.shade}
    tot = sum(o[0] for o, _ in rows.values())
    low = {k: v for k, v in rows.items() if v[1][1] < 0.9 * v[0][1]}
    print(f"{m} {lab}: cells {len(rows)}; area below 0.9: {sum(o[0] for o, _ in low.values()) / max(tot, 1):.1%}")
    # clusters
    left, cl = set(low), []
    while left:
        st = [left.pop()]; c = [st[0]]
        while st:
            x = st.pop()
            for d in np.ndindex(3, 3, 3):
                y = (x[0] + d[0] - 1, x[1] + d[1] - 1, x[2] + d[2] - 1)
                if y in left:
                    left.remove(y); st.append(y); c.append(y)
        cl.append(c)
    cl.sort(key=lambda c: -sum(low[k][0][0] for k in c))
    for c in cl[:a.top]:
        ar = sum(low[k][0][0] for k in c)
        o = sum(low[k][0][0] * low[k][0][1] for k in c) / ar
        n = sum(low[k][0][0] * low[k][1][1] for k in c) / ar
        ks = np.array(c)
        lo, hi = ks.min(0) * a.cell, (ks.max(0) + 1) * a.cell
        print(f"  {len(c):3d} cells  x {lo[0]:.0f}..{hi[0]:.0f} y {lo[1]:.0f}..{hi[1]:.0f} z {lo[2]:.0f}..{hi[2]:.0f}  "
              f"area {ar:8.0f}  1.1 {o:5.1f}  new {n:5.1f}  x{n / o:.2f}")
