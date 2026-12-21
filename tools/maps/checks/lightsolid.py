"""lightsolid.py MAP PKG...: light entities of build/maps/MAP's .map that sit inside a solid brush (detail too) of the
packaged bsp: q3map2 traces from them start in the brush, and they light nothing"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_REPO = _os.path.dirname(_os.path.dirname(_os.path.dirname(_HERE)))
import re, struct, sys
import numpy as np
sys.path.insert(0, _HERE)
from floorstat import lump
H = _REPO + "/build"
def in_brush(path, P, mask=1):
    b = open(path, "rb").read()
    planes = np.frombuffer(lump(b, 2), np.float32).reshape(-1, 4)
    br = np.frombuffer(lump(b, 8), np.int32).reshape(-1, 3); bs = np.frombuffer(lump(b, 9), np.int32).reshape(-1, 2)
    s = lump(b, 1); cont = np.array([struct.unpack_from("<i", s, i * 72 + 68)[0] for i in range(len(s) // 72)])
    names = [s[i*72:i*72+64].split(b"\0")[0].decode() for i in range(len(s) // 72)]
    out = [None] * len(P)
    for fs, ns, si in br:
        if not cont[si] & mask: continue
        pl = planes[bs[fs:fs + ns, 0]]
        d = P @ pl[:, :3].T - pl[:, 3]
        for i in np.nonzero((d < -0.1).all(1))[0]:
            out[i] = names[si]
    return out
for m, pk in zip(sys.argv[1::2], sys.argv[2::2]):
    t = open(f"{H}/maps/{m}/maps/{m}.map").read()
    ents = re.findall(r"\{\n(\"[^{}]*)\}", t)
    O = []
    for e in ents:
        kv = dict(re.findall(r'"([^"]*)" "([^"]*)"', e))
        if kv.get("classname") == "light" and "origin" in kv:
            O.append(list(map(float, kv["origin"].split())))
    O = np.array(O)
    r = in_brush(f"{H}/hdpkg/smokinguns/{pk}_src.dpkdir/maps/{m}.bsp", O)
    bad = [(tuple(o.astype(int)), n) for o, n in zip(O, r) if n]
    print(m, len(O), "lights;", len(bad), "in solid brushes:", bad)
