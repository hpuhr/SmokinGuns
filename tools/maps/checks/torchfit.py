"""torchfit.py MAP: the crypt torches' light, refitted. For each torch: luxels within 128 units (1.1 and the
packaged build), the current points' modelled contribution K * s * cos / d^2 (no occlusion; K by regression of the
build's excess over the floor on it), then side points a and a wall point b (OFF units in front of the wall, at the
flame's middle) by least squares on the 0-16 / 16-32 / 32-64 / 64-128 band means against 1.1"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_REPO = _os.path.dirname(_os.path.dirname(_os.path.dirname(_HERE)))
import sys, importlib.util
import numpy as np
from pathlib import Path
sys.path.insert(0, _HERE); sys.path.insert(0, _REPO + "/tools/maps")
from floorstat import samples, REPO
from scipy.optimize import nnls
M = sys.argv[1]; OFF = float(sys.argv[2]) if len(sys.argv) > 2 else 2
spec = importlib.util.spec_from_file_location("g", f"{REPO}/tools/maps/dm_ghosttown/map.py"); g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
W = REPO / f"build/maps/{M}"
src = (W / f"{M}_decompiled.map").read_text()
pts = g.light_points(src, W / f"orig/{M}.bsp"); S = g.light_sources(src)
pk = REPO / "build/hdpkg/smokinguns/sgmapghosttown_src.dpkdir/maps"
O = samples(W / f"orig/{M}.bsp", step=3)[0]; N = samples(pk / f"{M}.bsp", pk / M, step=3)[0]
B = [0, 16, 32, 64, 128]
def contrib(S_, P):
    p, n = S_["p"], -S_["n"]; d = P - p; r2 = (d * d).sum(1); cos = np.clip((n * d).sum(1) / np.sqrt(r2), 0, 1)
    return cos / np.maximum(r2, 4)
def bands(S_, c, v):
    r = np.linalg.norm(S_["p"] - c, axis=1); out = []
    for i in range(4):
        k = (r >= B[i]) & (r < B[i + 1]) & ((-S_["n"] * (c - S_["p"])).sum(1) > 0); out.append(v[k].mean() if k.any() else np.nan)
    return np.array(out)
for key in [k for k in pts if k[1] in ((1868, 232, -84), (1868, 475, -84), (2049, 448, -84), (2050, 259, -84))]:
    sh, c0 = key; lo, hi = S[key]; c = (lo + hi) / 2; P = pts[key]; s_now = g.LIGHTS[c0] / len(P)
    # the wall side: the axis with no point
    cand = {(0, 1): c + [(hi - lo)[0] / 2 + 2, 0, 0], (0, -1): c - [(hi - lo)[0] / 2 + 2, 0, 0],
            (1, 1): c + [0, (hi - lo)[1] / 2 + 2, 0], (1, -1): c - [0, (hi - lo)[1] / 2 + 2, 0]}
    wall = [k for k, q in cand.items() if not any(np.allclose(q, p, atol=0.2) for p in P)][0]
    ax, sg = wall; w = c.copy()
    # the wall's face: march from the middle towards the wall side until 1.1's solid
    sol = g.solid_brushes(W / f"orig/{M}.bsp")
    t = 0.0
    while not any((s_[:, :3] @ (c + sg * t * np.eye(3)[ax]) - s_[:, 3] < -0.1).all() for s_ in sol) and t < 30: t += 0.25
    w = c + sg * max(t - OFF, 0) * np.eye(3)[ax]
    near_o = np.linalg.norm(O["p"] - c, axis=1) < 128; near_n = np.linalg.norm(N["p"] - c, axis=1) < 128
    So = {k: v[near_o] for k, v in O.items()}; Sn = {k: v[near_n] for k, v in N.items()}
    vo, vn = So["c"].mean(1), Sn["c"].mean(1)
    cur = sum(contrib(Sn, p) for p in P) * s_now
    floor = 10.0
    K = np.sum((vn - floor) * cur) / np.sum(cur * cur)
    side_n = sum(contrib(Sn, p) for p in P) * K; wall_n = contrib(Sn, w) * K
    base = vn - cur * K  # the build without this torch
    bo, bb, bs, bw = bands(So, c, vo), bands(Sn, c, base), bands(Sn, c, side_n), bands(Sn, c, wall_n)
    A = np.stack([bs, bw], 1); y = bo - bb
    wts = np.array([1, 2, 2, 1.0])
    (a, b), _ = nnls(A * wts[:, None], y * wts)
    pred = bb + A @ [a, b]
    print(key[1], "wall point", np.round(w, 1).tolist(), f"K {K:.0f}; now each side {s_now:.2f}: fit side {a:.2f} wall {b:.2f}")
    print("   bands 1.1", np.round(bo, 1), " build", np.round(bands(Sn, c, vn), 1), " fit", np.round(pred, 1), " x", np.round(pred / bo, 2))
