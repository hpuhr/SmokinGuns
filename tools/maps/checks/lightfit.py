"""fit.py T1[,T2...] X0 X1 Y0 Y1 Z0 Z1 [--radius R] [--step S]: 1.1's lost spotlights aimed at the info_nulls T1.. :
fit the light origins and intensities to 1.1's lightmap minus the build's (matched luxels in the box) with q3map2's
point-spot model (photons = light x 7500, / dist^2, x cos of incidence, cut at the cone (radius + 16) / |target - light|
with a 32-unit soft edge), no occlusion; a constant offset absorbs the rest. Coordinate descent over the lights."""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_REPO = _os.path.dirname(_os.path.dirname(_os.path.dirname(_HERE)))
import argparse, re, struct, sys
import numpy as np
from pathlib import Path
from scipy.spatial import cKDTree
from scipy.optimize import nnls
sys.path.insert(0, _HERE)
from floorstat import samples, REPO
ap = argparse.ArgumentParser(); ap.add_argument("targets"); ap.add_argument("box", nargs=6, type=float)
ap.add_argument("--radius", type=float, default=64); ap.add_argument("--step", type=float, default=16)
ap.add_argument("--reach", type=float, default=320); ap.add_argument("--shaders", default=""); ap.add_argument("--maxv", type=float, default=200); ap.add_argument("--point", action="store_true"); ap.add_argument("--new"); ap.add_argument("--lm")
a = ap.parse_args(); m = "dm_alamo_2"
orig = REPO / f"build/maps/{m}/orig/{m}.bsp"
b = orig.read_bytes(); o, n = struct.unpack_from("<ii", b, 8); ent = b[o:o + n].decode("latin-1")
T = {}
for e in re.findall(r"\{[^{}]*\}", ent):
    tn = re.search(r'"targetname" "([^"]+)"', e); org = re.search(r'"origin" "([^"]+)"', e)
    if tn and org and "info_null" in e: T[tn[1]] = np.array([float(x) for x in org[1].split()])
names = a.targets.split(",")
pk = REPO / "build/hdpkg/smokinguns/sgmapalamo2_src.dpkdir/maps"
nb, nl = (Path(a.new), Path(a.lm)) if a.new else (pk / f"{m}.bsp", pk / m)
O, osh = samples(orig); N, _ = samples(nb, nl)
bx = np.array(a.box).reshape(3, 2)
s = np.all((O["p"] >= bx[:, 0]) & (O["p"] < bx[:, 1]), 1)
if a.shaders:
    s &= np.array([bool(re.search(a.shaders, osh[i])) for i in range(len(osh))])[O["s"]]
t = cKDTree(N["p"]); d, j = t.query(O["p"][s], k=8, distance_upper_bound=24)
jj = np.where(np.isfinite(d), j, 0)
good = np.isfinite(d) & ((N["n"][jj] * O["n"][s][:, None, :]).sum(2) > 0.7)
keep = good.any(1); match = jj[np.arange(len(jj)), good.argmax(1)]
P = O["p"][s][keep]; Nn = -O["n"][s][keep]; W = O["w"][s][keep]
y11 = O["c"][s][keep].mean(1); yb = N["c"][match[keep]].mean(1)
ok = y11 < a.maxv
P, Nn, W, y11, yb = P[ok], Nn[ok], W[ok], y11[ok], yb[ok]
y = y11 - yb
print(f"{len(P)} luxels; 1.1 mean {np.average(y11, weights=W):.1f} build {np.average(yb, weights=W):.1f}")


def contrib(L, tgt, radius):
    D = L - P; dist = np.linalg.norm(D, axis=1); dist = np.maximum(dist, 8)
    cosi = np.clip((Nn * D).sum(1) / dist, 0, 1)
    ax = (tgt - L) / np.linalg.norm(tgt - L)
    dbn = ((P - L) * ax).sum(1)
    rad = (radius + 16) / np.linalg.norm(tgt - L) * dbn
    sr = np.linalg.norm((P - L) - dbn[:, None] * ax, axis=1)
    f = np.where(dbn > 0, np.clip((rad - sr) / 32, 0, 1), 0) if not a.point else 1.0
    return 7500 * cosi * f / dist ** 2


def solve(cols):
    A = np.c_[np.ones(len(P)), np.array(cols).T] * np.sqrt(W)[:, None]
    # offset may be negative: split it
    A2 = np.c_[-A[:, :1], A]
    x, r = nnls(A2, y * np.sqrt(W))
    return np.r_[x[1] - x[0], x[2:]], r


Ls = {nm: T[nm] + np.array([0, 0, 40.0]) for nm in names}
st = a.step
for it in range(1 if len(names) == 1 else 2):
    for nm in names:
        tgt = T[nm]; best = None
        others = [contrib(Ls[o], T[o], a.radius) for o in names if o != nm]
        rng = np.arange(-a.reach, a.reach + 1, st)
        zr = np.arange(bx[2, 0] + 8, bx[2, 1] - 7, st)
        for dx in rng:
            for dy in rng:
                for z in zr:
                    L = np.array([tgt[0] + dx, tgt[1] + dy, z])
                    if not np.all((L > bx[:, 0]) & (L < bx[:, 1])) or np.linalg.norm(L - tgt) < 16: continue
                    x, r = solve(others + [contrib(L, tgt, a.radius)])
                    if best is None or r < best[0]: best = (r, L)
        Ls[nm] = best[1]
    x, r = solve([contrib(Ls[o], T[o], a.radius) for o in names])
    print(f"pass {it}: residual {r:.0f} (none: {np.sqrt((W * (y - np.average(y, weights=W)) ** 2).sum()):.0f}) offset {x[0]:.1f}")
for nm, I in zip(names, x[1:]):
    print(f"  {nm} target {T[nm]} light at {Ls[nm]} intensity {I:.0f}")
