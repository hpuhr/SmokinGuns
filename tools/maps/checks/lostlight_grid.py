"""grid.py WHICH AXIS SIGN PLANE A0 A1 B0 B1 STEP: lightmap luminance on a grid over a plane (rays along -SIGN*AXIS
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_REPO = _os.path.dirname(_os.path.dirname(_os.path.dirname(_HERE)))
from 3 units in front of PLANE; first hit within 8 units), WHICH old|new"""
import sys, re
which, ax, sg, pl = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
a0, a1, b0, b1, st = map(float, sys.argv[5:10])
sys.argv = sys.argv[:1] + ["lamp", "8"]
src = open(_HERE + "/lampprobe.py").read()
src = re.sub(r"\nL = .*", "", src.split("g = np.random")[0])
exec(src)
if which == "old":
    bb = (W/"orig/dm_dry.bsp").read_bytes(); olm = np.frombuffer(lump(bb, 14), np.uint8).reshape(-1, 128, 128, 3).astype(float)
    lmf = lambda k: olm[k] if 0 <= k < len(olm) else None
else:
    bb = (W/"maps/dm_dry.bsp").read_bytes(); files = sorted((W/"maps/dm_dry").glob("lm_*.tga")); cache = {}
    def lmf(k):
        if k < 0 or k % 2 or k >= len(files): return None
        if k not in cache: cache[k] = np.asarray(Image.open(files[k]).convert("RGB")).astype(float)
        return cache[k]
T = tris(bb, lmf)
oth = [i for i in range(3) if i != ax]
d = np.zeros(3); d[ax] = -sg
for b in np.arange(b1, b0 - 0.1, -st):
    row = []
    for a in np.arange(a0, a1 + 0.1, st):
        o = np.zeros(3); o[ax] = pl + sg * 3; o[oth[0]] = a; o[oth[1]] = b
        v = probe(T, lmf, o, [d])
        row.append("%4d" % (v + 13 if v else -1))
    print("%6.0f" % b, "".join(row))
