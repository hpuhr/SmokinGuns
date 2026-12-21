"""lampprobe.py [lamp] [RMAX]: (dm_dry's, for dm_steamboat) what each light lights, 1.1 vs the build, measured alike in both: rays from
the light's position (lamps: br_elpaso's lamps(), 12 units out from the wall) in 200 directions, lightmap at the
first hit within RMAX (default 160) units, mean luminance above the floor 13."""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_REPO = _os.path.dirname(_os.path.dirname(_os.path.dirname(_HERE)))
import sys, struct, re, importlib.util
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, _REPO + "/tools/maps")
from lightcheck import lump
M = "dm_steamboat"
W = Path(_REPO + "/build/maps/") / M
KIND = sys.argv[1] if len(sys.argv) > 1 else "lamp"
RMAX = float(sys.argv[2]) if len(sys.argv) > 2 else 160
spec = importlib.util.spec_from_file_location("ep", _REPO + "/tools/maps/br_elpaso/map.py")
EP = importlib.util.module_from_spec(spec); spec.loader.exec_module(EP)
text = (W / f"{M}_decompiled.map").read_text()
L = EP.lamps(text)  # {centre: position}
import mapfile
if KIND == "lampion":  # the swinging lanterns' boxes (func_pendulum, sg_other/lampion*), probed from their centres
    L = {}
    for e in re.split(r"(?=// entity \d+\n)", text)[1:]:
        if '"func_pendulum"' not in e: continue
        for m in mapfile.BRUSH.finditer(e):
            b = mapfile.Brush(m.group(0), None)
            if any(x.startswith("sg_other/lampion") for x in b.shaders):
                v = b.verts(); c = tuple(np.round((v.min(0) + v.max(0)) / 2, 1)); L[c] = c

def tris(b, lm_of):
    s = lump(b, 1); sh = [s[i*72:i*72+64].split(b"\0")[0].decode() for i in range(len(s)//72)]
    dv = np.frombuffer(lump(b, 10), np.float32).reshape(-1, 11); I = np.frombuffer(lump(b, 11), np.int32); sb = lump(b, 13)
    P, UV, LM = [], [], []
    for k in range(len(sb)//104):
        si, _, typ, fv, nv, fi, ni, lmn = struct.unpack_from("<8i", sb, k*104)
        if typ not in (1, 3) or not ni or re.search("sky|hidden|windowlight|glass_lamp|weapclip|clip|nodraw", sh[si]): continue
        tri = I[fi:fi+ni].reshape(-1, 3) + fv
        P.append(dv[tri][:, :, :3]); UV.append(dv[tri][:, :, 5:7]); LM.append(np.full(len(tri), lmn))
    return np.concatenate(P), np.concatenate(UV), np.concatenate(LM)

def probe(T, lm_of, o, dirs):
    P, UV, LM = T
    lo, hi = o - RMAX, o + RMAX
    m = ((P.max(1) >= lo) & (P.min(1) <= hi)).all(1)
    P, UV, LM = P[m], UV[m], LM[m]
    e1 = P[:, 1]-P[:, 0]; e2 = P[:, 2]-P[:, 0]; tv = o-P[:, 0]
    out = []
    for d in dirs:
        pv = np.cross(d, e2); det = (e1*pv).sum(1); ok = np.abs(det) > 1e-9
        inv = np.where(ok, 1/np.where(ok, det, 1), 0)
        u = (tv*pv).sum(1)*inv; q = np.cross(tv, e1); v = (d*q).sum(1)*inv; t = (e2*q).sum(1)*inv
        h = ok & (u >= 0) & (v >= 0) & (u+v <= 1) & (t > 0.5) & (t < RMAX)
        if not h.any(): continue
        j = np.nonzero(h)[0][np.argmin(t[h])]
        lm = lm_of(LM[j])
        if lm is None: continue
        c = UV[j, 0]*(1-u[j]-v[j]) + UV[j, 1]*u[j] + UV[j, 2]*v[j]; hh, ww = lm.shape[:2]
        out.append(lm[int(np.clip(c[1]*hh, 0, hh-1)), int(np.clip(c[0]*ww, 0, ww-1))].mean())
    return np.mean(np.maximum(np.array(out) - 13, 0)) if out else 0

g = np.random.default_rng(1).normal(size=(200, 3)); dirs = g / np.linalg.norm(g, axis=1)[:, None]
old = (W/f"orig/{M}.bsp").read_bytes(); olm = np.frombuffer(lump(old, 14), np.uint8).reshape(-1, 128, 128, 3).astype(float)
ol = lambda k: olm[k] if 0 <= k < len(olm) else None
files = sorted((W/f"maps/{M}").glob("lm_*.tga")); cache = {}
def nl(k):
    if k < 0 or k % 2 or k >= len(files): return None
    if k not in cache: cache[k] = np.asarray(Image.open(files[k]).convert("RGB")).astype(float)
    return cache[k]
To, Tn = tris(old, ol), tris((W/f"maps/{M}.bsp").read_bytes(), nl)
for c, p in L.items():
    a, b = probe(To, ol, np.array(p), dirs), probe(Tn, nl, np.array(p), dirs)
    print(tuple(int(round(x)) for x in c), "1.1 %.1f new %.1f x%.2f" % (a, b, b / max(a, 0.5)))
