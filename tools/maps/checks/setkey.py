"""setkey.py KEY VALUE: a worldspawn key changed in dm_steamboat's vis bsp (entity lump) and .map, so that
`build.py --from light` relights as a build from edit would (geometry unchanged)"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_REPO = _os.path.dirname(_os.path.dirname(_os.path.dirname(_HERE)))
import re, struct, sys
from pathlib import Path
W = Path(_REPO + "/build/maps/dm_steamboat")
k, v = sys.argv[1:3]
b = W / "dm_steamboat_vis.bsp"
d = bytearray(b.read_bytes())
o, n = struct.unpack_from("<ii", d, 8)
ent = d[o:o + n].rstrip(b"\0").decode()
head, rest = ent.split("}", 1)
head = re.sub(rf'\n"{k}" "[^"]*"', "", head) + f'"{k}" "{v}"\n'
new = (head + "}" + rest).encode() + b"\0"
new += b"\0" * (-len(new) % 4)
# the lumps behind the entity lump move by the size change
L = [list(struct.unpack_from("<ii", d, 8 + 8 * i)) for i in range(17)]
nxt = min([x for x, _ in L if x > o], default=len(d))
delta = o + len(new) - nxt
body = bytes(d[nxt:])
out = bytearray(d[:o]) + new + body
struct.pack_into("<ii", out, 8, o, len(new))
for i in range(1, 17):
    if L[i][0] > o:
        struct.pack_into("<ii", out, 8 + 8 * i, L[i][0] + delta, L[i][1])
b.write_bytes(out)
m = W / "maps/dm_steamboat.map"
t = m.read_text()
i = t.index("}")
ws = re.sub(rf'\t"{k}" "[^"]*"\n', "", t[:i])
m.write_text(ws + f'\t"{k}" "{v}"\n' + t[i:])
print("set", k, v)
