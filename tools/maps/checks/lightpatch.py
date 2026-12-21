"""lightpatch.py MAP SCRIPTSDIR SHADER=FACTOR...: q3map2 reads a scripts dir in readdir order and keeps a shader's
first definition, so a compile-only aa_ copy does not reliably beat one in the map's own work scripts. For each
shader defined there, write an edited copy of that file (surfacelight times FACTOR) into SCRIPTSDIR, over the link"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_REPO = _os.path.dirname(_os.path.dirname(_os.path.dirname(_HERE)))
import re, sys
from pathlib import Path
m, dst = sys.argv[1], Path(sys.argv[2])
src = Path(_REPO + f"/build/maps/{m}/base/smokinguns/scripts")
specs = dict(s.split("=") for s in sys.argv[3:])
for f in sorted(src.glob("*.shader")):
    t = f.read_text(errors="replace"); new = t
    for name, fac in specs.items():
        mm = re.search(r"^" + re.escape(name) + r"\s*\{.*?^\}", new, re.M | re.S | re.I)
        if not mm: continue
        blk = mm.group(0)
        sl = re.search(r"(q3map_surfacelight\s+)([\d.]+)", blk, re.I)
        if not sl: continue
        blk2 = blk[:sl.start(2)] + f"{round(float(sl.group(2)) * float(fac))}" + blk[sl.end(2):]
        new = new[:mm.start()] + blk2 + new[mm.end():]
        print(f"{f.name}: {name} {sl.group(2)} -> {round(float(sl.group(2)) * float(fac))}")
    if new != t:
        (dst / f.name).unlink(missing_ok=True); (dst / f.name).write_text(new)
