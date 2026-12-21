"""ringred.py MAP --new BSP --lm DIR X,Y,Z ...: red-channel excess over the floor in bands 8-32, 32-64, 64-96 around
each point, 1.1 / build (one load for all points)"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_REPO = _os.path.dirname(_os.path.dirname(_os.path.dirname(_HERE)))
import sys
import numpy as np
sys.path.insert(0, _HERE)
from floorstat import samples, REPO
m = sys.argv[1]; nb, nl = sys.argv[3], sys.argv[5]; pts = [np.array(list(map(float, p.split(",")))) for p in sys.argv[6:]]
ob = REPO / f"build/maps/{m}/orig/{m}.bsp"
A = samples(ob, step=4)[0]; B = samples(nb, nl, step=4)[0]
for p0 in pts:
    row = []
    for lo, hi in ((8, 32), (32, 64), (64, 96)):
        v = []
        for S in (A, B):
            P, n, c = S["p"], -S["n"], S["c"][:, 0]
            r = np.linalg.norm(P - p0, axis=1); k = (r >= lo) & (r < hi) & ((n * (p0 - P)).sum(1) > 0)
            v.append(c[k].mean() if k.any() else np.nan)
        row.append("%5.0f/%-5.0f" % tuple(v))
    print(" ".join("%g" % x for x in p0), " ".join(row))
