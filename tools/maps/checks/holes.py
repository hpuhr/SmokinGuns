"""Opaque 1.1 surfaces with nothing drawn in their place in the rebuilt map (holes: culled walls, floors).

  python3 holes.py ORIG.bsp NEW.bsp [skip-regex]

Samples 1.1's world surfaces (opaque shaders, not sky, ground or hills) every STEP units and looks for a
drawn surface of the new bsp within TOL units with a similar facing (or any facing for cull-none shaders,
which we do not know here: both facings count). Clusters of misses with their shaders and bounds.
"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_REPO = _os.path.dirname(_os.path.dirname(_os.path.dirname(_HERE)))
import re, sys
import numpy as np
from scipy.spatial import cKDTree
sys.path.insert(0, _REPO + "/tools/maps")
from bspmodels import read_bsp, surfaces

STEP, TOL = 4.0, 4.0
SKIP = re.compile(sys.argv[3] if len(sys.argv) > 3 else
                  r"sky|blend|grass_phong|snow_phong|glass|water|plant|fern|alpha|flare|sfx|common/|noshader|"
                  r"fence|web|ladder|jailbars|tree|pine|wheel|cartwheel")


def samples(tris, step):
    out_p, out_n = [], []
    for t in tris:
        a, b, c = t
        n = np.cross(b - a, c - a)
        area = np.linalg.norm(n) / 2
        if area < 1e-3:
            continue
        n /= 2 * area
        k = max(1, int(np.ceil(np.sqrt(area) / step * 1.5)))
        u, v = np.meshgrid(np.arange(k + 1), np.arange(k + 1))
        m = u + v <= k
        u, v = u[m] / k, v[m] / k
        # pull the points a little inside the triangle
        w = 1 - u - v
        p = np.outer(w, a) + np.outer(u, b) + np.outer(v, c)
        cen = (a + b + c) / 3
        p = cen + (p - cen) * 0.97
        out_p.append(p)
        out_n.append(np.repeat(n[None], len(p), 0))
    if not out_p:
        return np.zeros((0, 3)), np.zeros((0, 3))
    return np.vstack(out_p), np.vstack(out_n)


def tris_of(bsp, keep):
    T, S = [], []
    for sh, V, I in surfaces(read_bsp(bsp)):
        if len(I) and keep(sh):
            p = V["p"].astype(float)
            T.append(p[I]); S += [sh] * len(I)
    return np.concatenate(T), np.array(S)


old_t, old_s = tris_of(sys.argv[1], lambda s: not SKIP.search(s))
new_t, _ = tris_of(sys.argv[2], lambda s: "sky" not in s)
print("1.1 triangles", len(old_t), "new", len(new_t))
NP, NN = samples(new_t, 1.5)
tree = cKDTree(NP)
miss = []
for i, t in enumerate(old_t):
    p, n = samples([t], STEP)
    if not len(p):
        continue
    near = tree.query_ball_point(p, TOL)
    for j, idx in enumerate(near):
        if not idx or np.abs(NN[idx] @ n[j]).max() < 0.7:
            miss.append((p[j], old_s[i], n[j]))
print("missed sample points", len(miss))
if miss:
    P = np.array([m[0] for m in miss]); S = np.array([m[1] for m in miss]); N = np.array([m[2] for m in miss])
    _, first = np.unique(np.round(P / 2), axis=0, return_index=True)  # overlapping 1.1 triangles count once
    P, S, N = P[first], S[first], N[first]
    t = cKDTree(P)
    pairs = t.query_pairs(STEP * 1.5)
    parent = np.arange(len(P))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for a, b in pairs:
        parent[root(a)] = root(b)
    r = np.array([root(i) for i in range(len(P))])
    groups = sorted((np.nonzero(r == g)[0] for g in np.unique(r)), key=len, reverse=True)
    for g in groups:
        if len(g) < 8:
            continue
        nz = N[g][:, 2].mean()
        far = 0
        for q, nn in zip(P[g], N[g]):
            idx = tree.query_ball_point(q, 12)
            far += not idx or np.abs(NN[idx] @ nn).max() < 0.7
        print(f"{len(g) * STEP ** 2:7.0f} u2  far {far / len(g):4.2f}  nz {nz:5.2f}  {P[g].min(0).round()} .. {P[g].max(0).round()}  "
              f"{sorted(set(s.replace('textures/', '') for s in S[g]))}")
