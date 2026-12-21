"""winprobe.py MAP SUBSTR... [--new BSP --lm DIR]: light around the world surfaces (model 0) of 1.1's BSP whose shader
contains SUBSTR (the emitting glass): lit luxels within R units of each such surface's centre (both BSPs, the glass
itself left out), mean above the floor (1.1's floorstat floor), 1.1 against the build. Per shader and overall."""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_REPO = _os.path.dirname(_os.path.dirname(_os.path.dirname(_HERE)))
import argparse, struct, sys
import numpy as np
sys.path.insert(0, _HERE)
from floorstat import samples, REPO, lump
from pathlib import Path
from scipy.spatial import cKDTree
ap = argparse.ArgumentParser(); ap.add_argument("map"); ap.add_argument("subs", nargs="+")
ap.add_argument("--new"); ap.add_argument("--lm"); ap.add_argument("--r", type=float, default=160)
ap.add_argument("--floor", type=float, default=None); a = ap.parse_args()
m = a.map; short = (m.split("_", 1)[1]).replace("_", "")
pk = REPO / f"build/hdpkg/smokinguns/sgmap{short}_src.dpkdir/maps"
nb, nl = (Path(a.new), Path(a.lm)) if a.new else (pk / f"{m}.bsp", pk / m)
ob = REPO / f"build/maps/{m}/orig/{m}.bsp"
b = ob.read_bytes()
sh = [lump(b, 1)[i*72:i*72+64].split(b"\0")[0].decode() for i in range(len(lump(b, 1)) // 72)]
V = np.frombuffer(lump(b, 10), np.float32).reshape(-1, 11); S = lump(b, 13)
fs, ns = struct.unpack_from("<6f2i", lump(b, 7), 0)[6:8]  # model 0: first surface, count
cent = {}
for s in range(fs, fs + ns):
    si, _, typ, fv, nv = struct.unpack_from("<5i", S, s * 104)
    nm = sh[si]
    if any(x in nm for x in a.subs):
        cent.setdefault(nm, []).append(V[fv:fv + nv, :3].mean(0))
O, osh = samples(ob); N, nsh = samples(nb, nl)
fl = a.floor if a.floor is not None else 0
ot, nt = cKDTree(O["p"]), cKDTree(N["p"])
glass_o = np.isin(O["s"], [i for i, x in enumerate(osh) if any(y in x for y in a.subs)])
glass_n = np.isin(N["s"], [i for i, x in enumerate(nsh) if any(y in x for y in a.subs) or "glass" in x])
for nm, cs in cent.items():
    io = sorted(set(sum(ot.query_ball_point(cs, a.r), [])) - set(np.nonzero(glass_o)[0]))
    inn = sorted(set(sum(nt.query_ball_point(cs, a.r), [])) - set(np.nonzero(glass_n)[0]))
    mo = np.average(O["c"][io].mean(1), weights=O["w"][io]); mn = np.average(N["c"][inn].mean(1), weights=N["w"][inn])
    print(f"{m} {nm:42s} {len(cs):3d} world surfaces  around: 1.1 {mo:5.1f}  build {mn:5.1f}  "
          f"above floor {fl:g}: x{(mn - fl) / max(mo - fl, .1):.2f}")
