"""groundholes.py ORIG.bsp NEW.bsp [REGEX] [DZ]: 1.1's ground faces (REGEX, default stone_to_sand) sampled every 4
units; a sample is a hole when the new map draws no upward surface within DZ (default 30) units above or below it
(holes.py's 4-unit test can't take the new ground's displacement). Clusters of holes with their bounds."""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_REPO = _os.path.dirname(_os.path.dirname(_os.path.dirname(_HERE)))
import re, sys
import numpy as np
from scipy import ndimage
sys.path.insert(0, _REPO + "/tools/maps")
from bspmodels import read_bsp, surfaces
rx = re.compile(sys.argv[3] if len(sys.argv) > 3 else "stone_to_sand")
DZ = float(sys.argv[4]) if len(sys.argv) > 4 else 30
def tris(bsp, keep):
    T = [V["p"].astype(float)[I] for sh, V, I in surfaces(read_bsp(bsp)) if len(I) and keep(sh)]
    return np.concatenate(T)
old = tris(sys.argv[1], lambda s: bool(rx.search(s)))
new = tris(sys.argv[2], lambda s: "sky" not in s and "sg_sfx" not in s)
def up(t):
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); return n[:, 2] / np.maximum(np.linalg.norm(n, axis=1), 1e-9)
old = old[np.abs(up(old)) > 0.3]
P = []
for a, b, c in old:
    ar = np.linalg.norm(np.cross(b - a, c - a)) / 2
    if ar < 1: continue
    k = max(1, int(np.ceil(np.sqrt(ar) / 4 * 1.5)))
    u, v = np.meshgrid(np.arange(k + 1), np.arange(k + 1)); m = u + v <= k
    u, v = u[m] / k, v[m] / k; w = 1 - u - v
    cen = (a + b + c) / 3
    P.append(cen + (np.outer(w, a) + np.outer(u, b) + np.outer(v, c) - cen) * 0.97)
P = np.unique(np.round(np.vstack(P), 1), axis=0)
new = new[np.abs(up(new)) > 0.05]
CELL = 32.0
cells = {}
lo = new[:, :, :2].min(1); hi = new[:, :, :2].max(1)
for i, (l, h) in enumerate(zip(np.floor(lo / CELL).astype(int), np.floor(hi / CELL).astype(int))):
    for x in range(l[0], h[0] + 1):
        for y in range(l[1], h[1] + 1):
            cells.setdefault((x, y), []).append(i)
hole = np.zeros(len(P), bool)
key = np.floor(P[:, :2] / CELL).astype(int)
order = np.lexsort((key[:, 1], key[:, 0]))
from itertools import groupby
for k, grp in groupby(order, key=lambda i: (key[i, 0], key[i, 1])):
    g = np.array(list(grp)); ids = cells.get(k, [])
    if not ids: hole[g] = True; continue
    T = new[ids]; q = P[g]
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    d = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    ok = np.abs(d) > 1e-9; a, b, c, d = a[ok], b[ok], c[ok], d[ok]
    l1 = ((b[:, 1] - c[:, 1])[None] * (q[:, 0, None] - c[None, :, 0]) + (c[:, 0] - b[:, 0])[None] * (q[:, 1, None] - c[None, :, 1])) / d
    l2 = ((c[:, 1] - a[:, 1])[None] * (q[:, 0, None] - c[None, :, 0]) + (a[:, 0] - c[:, 0])[None] * (q[:, 1, None] - c[None, :, 1])) / d
    l3 = 1 - l1 - l2
    inside = (l1 >= -1e-4) & (l2 >= -1e-4) & (l3 >= -1e-4)
    z = l1 * a[None, :, 2] + l2 * b[None, :, 2] + l3 * c[None, :, 2]
    hole[g] = ~(inside & (np.abs(z - q[:, 2, None]) < DZ)).any(1)
H = P[hole]
print("1.1 ground samples", len(P), "holes", len(H))
if len(H):
    # clusters: samples within 6 units
    from scipy.spatial import cKDTree
    pairs = cKDTree(H).query_pairs(6, output_type="ndarray")
    import scipy.sparse as sp, scipy.sparse.csgraph as cg
    g = sp.coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(H), len(H)))
    n, lab = cg.connected_components(g, directed=False)
    out = sorted(((np.sum(lab == i), H[lab == i].min(0), H[lab == i].max(0)) for i in range(n)), key=lambda x: -x[0])
    for cnt, l, h in out[:40]:
        print("%5d samples (~%d u2)  %s .. %s" % (cnt, cnt * 16, np.round(l).astype(int), np.round(h).astype(int)))
