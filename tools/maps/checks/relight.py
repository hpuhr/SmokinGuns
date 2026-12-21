"""relight.py AMBIENT [extra worldspawn keys k=v ...]: full light of the vis bsp with the worldspawn's keys
changed (entity lump patched), then the light check; in ~/tmp/sgmaps/durango/lt/<tag>/"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_REPO = _os.path.dirname(_os.path.dirname(_os.path.dirname(_HERE)))
import re, shutil, struct, subprocess, sys
from pathlib import Path
sys.path.insert(0, _REPO + "/tools/maps")
import lightcheck
W = Path(_REPO + "/build/maps/br_durango")
keys = dict(a.split("=", 1) for a in sys.argv[1:])
tag = "_".join(f"{k}{v}".replace(" ", "-") for k, v in keys.items()) or "base"
out = Path(_REPO + "/build/relight") / tag
shutil.rmtree(out, ignore_errors=True)
(out / "maps").mkdir(parents=True)
d = bytearray((W / "br_durango_vis.bsp").read_bytes())
o, n = struct.unpack_from("<ii", d, 8)
ent = d[o:o + n].rstrip(b"\0").decode()
head, rest = ent.split("}", 1)
for k, v in keys.items():
    head = re.sub(rf'\n"{k}" "[^"]*"', "", head)
    head += f'"{k}" "{v}"\n'
new = (head + "}" + rest).encode() + b"\0"
at = len(d)
d += new
struct.pack_into("<ii", d, 8, at, len(new))
bsp = out / "maps/br_durango.bsp"
bsp.write_bytes(bytes(d))
shutil.copy(W / "maps/br_durango.srf", out / "maps/br_durango.srf")
m = (W / "maps/br_durango.map").read_text()
h, r = m.split("\n\t// brush 0\n", 1)
for k, v in keys.items():
    h = re.sub(rf'\n\t"{k}" "[^"]*"', "", h)
    h = h.replace('\t"classname" "worldspawn"', f'\t"classname" "worldspawn"\n\t"{k}" "{v}"', 1)
(out / "maps/br_durango.map").write_text(h + "\n\t// brush 0\n" + r)
Q = _os.environ.get("Q3MAP2", _os.path.expanduser("~/tools/netradiant/x/squashfs-root/usr/bin/q3map2"))
FS = ["-game", "quake3", "-fs_basepath", "/usr/games/smokinguns", "-fs_basepath",
      _REPO + "/tools/maps/compile", "-fs_basepath", str(W / "base"), "-fs_game", "smokinguns",
      "-fs_homepath", _REPO + "/build/maps/.nohome"]
L = ["-light", "-fast", "-dirty", "-dirtscale", "0.8", "-patchshadows", "-samples", "3", "-samplesize", "8", "-bounce",
     "8", "-bouncegrid", "-deluxe", "-lightmapsize", "1024", "-external", "-filter"]
with open(out / "light.log", "w") as log:
    subprocess.run([Q, *FS, *L, str(out / "maps/br_durango.map")], stdout=log, stderr=subprocess.STDOUT, check=True)
lightcheck.check(bsp, out / "maps/br_durango", (W / "orig/br_durango.bsp").read_bytes())
