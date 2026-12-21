"""clcheck.py MAP GRIDTXT [--new BSP --lm DIR] [--min 10]: for each cluster of >= MIN cells in a grid.py output, the
luxel percentiles 10/30/50/70/90 of 1.1 and the build in the cluster's box (that facing): a level difference shows
in every percentile, a shadow in another place in the share of dark luxels only"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_REPO = _os.path.dirname(_os.path.dirname(_os.path.dirname(_HERE)))
import sys, re, argparse, numpy as np
sys.path.insert(0, _HERE)
from floorstat import samples, REPO
from pathlib import Path
ap = argparse.ArgumentParser(); ap.add_argument("map"); ap.add_argument("grid"); ap.add_argument("--new"); ap.add_argument("--lm")
ap.add_argument("--min", type=int, default=10); a = ap.parse_args()
m = a.map; short = (m.split("_", 1)[1]).replace("_", "")
pk = REPO / f"build/hdpkg/smokinguns/sgmap{short}_src.dpkdir/maps"
nb, nl = (Path(a.new), Path(a.lm)) if a.new else (pk / f"{m}.bsp", pk / m)
O, _ = samples(REPO / f"build/maps/{m}/orig/{m}.bsp"); N, _ = samples(nb, nl)
fac = None
for line in open(a.grid):
    if " up:" in line: fac = "up"; continue
    if " walls:" in line: fac = "walls"; continue
    r = re.match(r"\s+(\d+) cells\s+x (-?\d+)\.\.(-?\d+) y (-?\d+)\.\.(-?\d+) z (-?\d+)\.\.(-?\d+).*x([\d.]+)", line)
    if not r or int(r[1]) < a.min: continue
    b = np.array([float(r[i]) for i in range(2, 8)]).reshape(3, 2)
    out = []
    for D in (O, N):
        s = np.all((D["p"] >= b[:, 0]) & (D["p"] < b[:, 1]), 1)
        s &= (D["n"][:, 2] < -0.7) if fac == "up" else (np.abs(D["n"][:, 2]) < 0.3)
        v = D["c"][s].mean(1)
        out.append(" ".join(f"{np.percentile(v, q):5.1f}" for q in (10, 30, 50, 70, 90)) if len(v) else "-")
    print(f"{fac:5s} {line.strip()[:80]}\n        1.1 {out[0]}   build {out[1]}")
