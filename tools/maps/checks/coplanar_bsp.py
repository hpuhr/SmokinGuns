"""Drawn triangles of a BSP (world planar + trisoup surfaces, so brush faces and baked models alike) that lie
in the plane of a triangle of ANOTHER surface, face the same way and overlap it: z-fighting.

  python3 coplanar_bsp.py BSP [x y z radius]
"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_REPO = _os.path.dirname(_os.path.dirname(_os.path.dirname(_HERE)))
import collections, sys
import numpy as np
sys.path.insert(0, _REPO + "/tools/maps")
from bspmodels import read_bsp, surfaces

bsp = sys.argv[1]
near = np.array([float(v) for v in sys.argv[2:5]]) if len(sys.argv) > 4 else None
rad = float(sys.argv[5]) if len(sys.argv) > 5 else 1e9

T, S, SID = [], [], []
for k, (sh, V, I) in enumerate(surfaces(read_bsp(bsp))):
    if not len(I):
        continue
    t = V["p"][I].astype(float)
    T.append(t); S += [sh] * len(t); SID += [k] * len(t)
T = np.concatenate(T); S = np.array(S); SID = np.array(SID)
c = T.mean(1)
if near is not None:
    keep = np.linalg.norm(c - near, axis=1) < rad
    T, S, SID, c = T[keep], S[keep], SID[keep], c[keep]
n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
a = np.linalg.norm(n, axis=1)
ok = a > 1e-3
T, S, SID, c, n, a = T[ok], S[ok], SID[ok], c[ok], n[ok] / a[ok, None], a[ok] / 2
d = np.einsum("ij,ij->i", n, T[:, 0])
print(len(T), "triangles")

groups = collections.defaultdict(list)
for i in range(len(T)):
    groups[(tuple(np.round(n[i], 1)), int(np.floor(d[i] / 16)))].append(i)


def inside(p, t, nn):
    """points p (k,3) strictly inside triangle t with normal nn"""
    r = np.ones(len(p), bool)
    for e in range(3):
        A, B = t[e], t[(e + 1) % 3]
        r &= np.cross(B - A, p - A) @ nn > 0.05
    return r


hits = []
lo, hi = T.min(1), T.max(1)


def inside_many(p, Ts, nn):
    """for each triangle of Ts (k,3,3): does any probe point of p (m,3) lie strictly inside"""
    r = np.ones((len(Ts), len(p)), bool)
    for e in range(3):
        A, B = Ts[:, e], Ts[:, (e + 1) % 3]
        r &= np.einsum("kmj,j->km", np.cross((B - A)[:, None], p[None] - A[:, None]), nn) > 0.05
    return r.any(1)


for (kn, kd), ids in groups.items():
    cand = []
    for dk in (-1, 0, 1):
        cand += groups.get((kn, kd + dk), [])
    cand = np.array(cand)
    if len(set(SID[cand])) < 2:
        continue
    for i in ids:
        m = (SID[cand] != SID[i]) & (np.abs(n[cand] @ c[i] - d[cand]) < 0.2) & (n[cand] @ n[i] > 0.995)
        o = cand[m]
        if not len(o):
            continue
        o = o[((lo[o] <= hi[i] + 0.1) & (hi[o] >= lo[i] - 0.1)).all(1)]
        if not len(o):
            continue
        P = np.vstack([c[i], 0.5 * c[i] + 0.5 * T[i]])
        if inside_many(P, T[o], n[i]).any():
            j = o[inside_many(P, T[o], n[i])][0]
            hits.append((a[i], i, j))

print(len(hits), "triangles overlap a coplanar triangle of another surface, area", round(sum(h[0] for h in hits)))
pairs = collections.Counter()
area = collections.Counter()
where = collections.defaultdict(list)
for ar, i, j in hits:
    key = tuple(sorted((S[i], S[j])))
    pairs[key] += 1; area[key] += ar; where[key].append(np.round(c[i]).astype(int).tolist())
for key, ar in area.most_common(40):
    w = np.array(where[key])
    print(round(ar), pairs[key], key, 'bbox', w.min(0).tolist(), w.max(0).tolist(), where[key][:3])

import os
if os.environ.get("DETAIL"):
    want = os.environ["DETAIL"]
    for ar, i, j in hits:
        if want in S[i] and want in S[j]:
            print(round(ar), SID[i], SID[j], np.round(T[i], 1).tolist(), np.round(T[j], 1).tolist(), np.round(n[i], 3), np.round(n[j], 3))
