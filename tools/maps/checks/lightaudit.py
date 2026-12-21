"""lightaudit.py MAP [--new BSP --lm DIR] [--cell C] [--top N]: 1.1 light sources missing in the build.

1. Emitters: every 1.1 surface (world and brush entities) whose shader has a q3map_surfacelight in the paks' scripts,
   grouped by shader and place (64 units); per group the lit luxels within R (96) units (emitters, glass and window
   copies left out), 1.1 against the build, and whether the build still has a surface of that shader there.
2. Lightmap: 1.1's lit points matched with the build's nearest point of like facing (within 24 units), binned in
   CELL (64) cubes; cells where 1.1 is at least 12 over its floor and the build under 0.75 of 1.1, clustered
   (26-neighbours), largest deficit first, with the brightest 1.1 point of the cluster and the emitters near it.
Raw lightmap values (RGB mean); 1.1 = work/orig/MAP.bsp, build = the package's bsp and lightmaps."""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_REPO = _os.path.dirname(_os.path.dirname(_os.path.dirname(_HERE)))
import argparse, re, struct, sys, zipfile
import numpy as np
from pathlib import Path
from scipy.spatial import cKDTree
sys.path.insert(0, _HERE)
from floorstat import samples, REPO, lump, floor_of

ap = argparse.ArgumentParser()
ap.add_argument("map"); ap.add_argument("--new"); ap.add_argument("--lm"); ap.add_argument("--pkg")
ap.add_argument("--cell", type=float, default=64); ap.add_argument("--top", type=int, default=12)
ap.add_argument("--r", type=float, default=96)
a = ap.parse_args()
m = a.map
short = m.split("_", 1)[1].replace("_", "")
pk = Path(a.pkg) if a.pkg else REPO / f"build/hdpkg/smokinguns/sgmap{short}_src.dpkdir"
nb, nl = (Path(a.new), Path(a.lm)) if a.new else (pk / f"maps/{m}.bsp", pk / f"maps/{m}")
ob = REPO / f"build/maps/{m}/orig/{m}.bsp"
if not ob.exists():
    ob = next((REPO / "build/maps").glob(f"*/orig/{m}.bsp"))

light = {}
for p in ["/usr/games/smokinguns/smokinguns/sg_pak0.pk3", "/usr/games/smokinguns/smokinguns/included_fanpak0.pk3"]:
    z = zipfile.ZipFile(p)
    for n in z.namelist():
        if n.endswith(".shader"):
            t = z.read(n).decode("latin1").replace("\r", "")
            t = re.sub(r"//[^\n]*", "", t)
            for mm in re.finditer(r"(?m)^\s*(textures/[^\s{]+)\s*\{", t):
                body = t[mm.end():mm.end() + 4000]
                depth, i = 1, 0
                while depth and i < len(body):
                    depth += {"{": 1, "}": -1}.get(body[i], 0); i += 1
                s = re.search(r"q3map_surfacelight\s+([\d.]+)", body[:i], re.I)
                if s and mm.group(1).lower() not in light:
                    light[mm.group(1).lower()] = float(s.group(1))


def emitters(path):
    b = Path(path).read_bytes()
    s = lump(b, 1); sh = [s[i*72:i*72+64].split(b"\0")[0].decode().lower() for i in range(len(s) // 72)]
    dv = np.frombuffer(lump(b, 10), np.float32).reshape(-1, 11); sb = lump(b, 13)
    md = lump(b, 7)
    model_of = {}
    for i in range(len(md) // 40):
        fs, ns = struct.unpack_from("<2i", md, i * 40 + 24)
        for k in range(fs, fs + ns):
            model_of[k] = i
    out = []
    for k in range(len(sb) // 104):
        si, _, typ, fv, nv = struct.unpack_from("<5i", sb, k * 104)
        if sh[si] in light and nv:
            v = dv[fv:fv + nv, :3]
            out.append((sh[si], v.mean(0), v.min(0), v.max(0), model_of.get(k, -1), v))
    return out


def open_space(path, P):
    """True where the point lies in a leaf with a vis cluster (not in solid), by walking the BSP tree"""
    b = Path(path).read_bytes()
    planes = np.frombuffer(lump(b, 2), np.float32).reshape(-1, 4)
    nodes = np.frombuffer(lump(b, 3), np.int32).reshape(-1, 9)
    leaves = np.frombuffer(lump(b, 4), np.int32).reshape(-1, 12)
    n = np.zeros(len(P), np.int64)
    act = np.ones(len(P), bool)
    while act.any():
        i = np.nonzero(act)[0]
        nd = nodes[n[i]]
        pl = planes[nd[:, 0]]
        d = (pl[:, :3] * P[i]).sum(1) - pl[:, 3]
        n[i] = np.where(d >= 0, nd[:, 1], nd[:, 2])
        act[i] = n[i] >= 0
    return leaves[-1 - n, 0] >= 0


def in_brush(path, P, mask=1):
    """True where the point lies inside a brush (detail ones too) whose contents have a bit of mask"""
    b = Path(path).read_bytes()
    planes = np.frombuffer(lump(b, 2), np.float32).reshape(-1, 4)
    br = np.frombuffer(lump(b, 8), np.int32).reshape(-1, 3)
    bs = np.frombuffer(lump(b, 9), np.int32).reshape(-1, 2)
    s = lump(b, 1)
    cont = np.array([struct.unpack_from("<i", s, i * 72 + 68)[0] for i in range(len(s) // 72)])
    out = np.zeros(len(P), bool)
    if not len(P):
        return out
    for fs, ns, si in br:
        if not cont[si] & mask:
            continue
        pl = planes[bs[fs:fs + ns, 0]]
        lo, hi = np.full(3, -1e9), np.full(3, 1e9)
        for n4 in pl:  # axial sides bound the box
            a = np.nonzero(np.abs(n4[:3]) > 0.9999)[0]
            if len(a):
                if n4[a[0]] > 0: hi[a[0]] = min(hi[a[0]], n4[3])
                else: lo[a[0]] = max(lo[a[0]], -n4[3])
        sel = np.nonzero(~out & (P > lo - 0.1).all(1) & (P < hi + 0.1).all(1))[0]
        if not len(sel):
            continue
        d = P[sel] @ pl[:, :3].T - pl[:, 3]
        out[sel[(d < -0.1).all(1)]] = True
    return out


EO, EN = emitters(ob), emitters(nb)
O, osh = samples(ob)
N, nsh = samples(nb, nl)
# seen: 4 units in front of the surface in open space (floorstat's normals point backwards)
O_seen = open_space(ob, O["p"] - 4 * O["n"])
skip_o = np.array([n in light or "glass" in n for n in osh])
skip_n = np.array([n in light or "glass" in n or "_light/" in n or "sgmaps_hidden" in n for n in nsh])
ot, nt = cKDTree(O["p"]), cKDTree(N["p"])
fl, _ = floor_of(O["c"], O["w"]); fl = float(np.mean(fl))
fln, _ = floor_of(N["c"], N["w"]); fln = float(np.mean(fln))
print(f"== {m}: 1.1 floor {fl:.1f}, build floor {fln:.1f}; emitting shaders in 1.1: "
      f"{sorted({e[0] for e in EO})}")

# 1. emitters, grouped by shader and place
groups = []
for e in EO:
    for g in groups:
        if g[0] == e[0] and np.linalg.norm(g[1][-1][1] - e[1]) < 64:
            g[1].append(e); break
    else:
        groups.append((e[0], [e]))
print(f"-- emitters: {len(EO)} surfaces in {len(groups)} groups (shader, centre, entity model, 1.1 / build within "
      f"{a.r:g} u, build surface of that shader within 16 u)")
for sh, es in groups:
    c = np.mean([e[1] for e in es], 0)
    lo = np.min([e[2] for e in es], 0); hi = np.max([e[3] for e in es], 0)
    io = [i for i in ot.query_ball_point(c, a.r + np.linalg.norm(hi - lo) / 2) if not skip_o[O["s"][i]]]
    inn = [i for i in nt.query_ball_point(c, a.r + np.linalg.norm(hi - lo) / 2) if not skip_n[N["s"][i]]]
    mo = O["c"][io].mean() if len(io) > 5 else np.nan
    mn = N["c"][inn].mean() if len(inn) > 5 else np.nan
    # a build surface of that shader with a vertex in the group's box (models merge many emitters in one surface)
    have = any(x[0] == sh and ((x[5] >= lo - 16) & (x[5] <= hi + 16)).all(1).any() for x in EN)
    mods = sorted({e[4] for e in es})
    ex = (mn - fln) / max(mo - fl, 0.1)
    flag = ""
    if mo - fl > 6 and ex < 0.8:
        flag = "  <-- MISSING" if ex < 0.35 else "  <-- darker"
    print(f"  {sh:36s} {len(es):3d} at {c.round().astype(int)} model {mods} light {light[sh]:g}: "
          f"{mo:5.1f} / {mn:5.1f}  x{mn / mo:4.2f} ex {ex:4.2f}  {'kept' if have else 'NO SURFACE'}{flag}")

# 2. lightmap cells
d, j = nt.query(O["p"], k=6, distance_upper_bound=24)
jj = np.where(np.isfinite(d), j, 0)
dots = (N["n"][jj] * O["n"][:, None, :]).sum(2)
good = np.isfinite(d) & (dots > 0.7)
keep = good.any(1) & ~skip_o[O["s"]] & O_seen
# faces pressed against other brushes (detail brushes leave no solid leaf): 1.1 lit some of them (walls' bottoms on
# the ground at 80); a point 4 units in front inside a solid brush of 1.1 is not seen
lit_ = keep & (O["c"].mean(1) >= fl + 10)
# only points in cells the checks below would flag (first pass without the test)
cell_ = np.floor(O["p"] / a.cell).astype(np.int64)
ck = (cell_[:, 0] * 100003 + cell_[:, 1]) * 100003 + cell_[:, 2]
mm = jj[np.arange(len(jj)), np.where(keep, good.argmax(1), 0)]
nmv = N["c"][mm].mean(1); omv = O["c"].mean(1)
u, iv = np.unique(ck[keep], return_inverse=True)
so_ = np.bincount(iv, omv[keep]) / np.bincount(iv); sn_ = np.bincount(iv, nmv[keep]) / np.bincount(iv)
flag_ = u[(so_ >= fl + 10) & ((sn_ - fln) < 0.75 * (so_ - fl))]
lit_ &= np.isin(ck, flag_) | ((-O["n"])[:, 2] < -0.7)
inside = np.zeros(len(keep), bool)
inside[lit_] = in_brush(ob, O["p"][lit_] - 4 * O["n"][lit_])
keep &= ~inside
match = jj[np.arange(len(jj)), np.where(keep, good.argmax(1), 0)]
P = O["p"][keep]; om = O["c"][keep].mean(1); nm = N["c"][match[keep]].mean(1); w = O["w"][keep]
k = np.floor(P / a.cell).astype(int)
keys, inv = np.unique(k, axis=0, return_inverse=True); inv = inv.ravel()
W = np.bincount(inv, w); so = np.bincount(inv, w * om) / W; sn = np.bincount(inv, w * nm) / W
cnt = np.bincount(inv)
bad = (cnt >= 10) & (so >= fl + 12) & (sn < 0.75 * so)
idx = {tuple(keys[i]): i for i in np.nonzero(bad)[0]}
seen, clusters = set(), []
for key in idx:
    if key in seen:
        continue
    stack, cl = [key], []
    seen.add(key)
    while stack:
        q = stack.pop(); cl.append(idx[q])
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    r = (q[0] + dx, q[1] + dy, q[2] + dz)
                    if r in idx and r not in seen:
                        seen.add(r); stack.append(r)
    clusters.append(cl)
def deficit(cl):
    return sum((so[i] - sn[i]) * W[i] for i in cl)
clusters.sort(key=deficit, reverse=True)
print(f"-- dark cells ({a.cell:g} u, 1.1 >= floor+12, build < 0.75 of 1.1): {int(bad.sum())} cells in "
      f"{len(clusters)} clusters; largest deficit first")
allE = np.array([e[1] for e in EO]) if EO else np.zeros((0, 3))
for cl in clusters[:a.top]:
    sel = np.isin(inv, cl)
    pk_ = np.argmax(np.where(sel, om, -1))
    lo = keys[cl].min(0) * a.cell; hi = (keys[cl].max(0) + 1) * a.cell
    mo_, mn_ = np.average(om[sel], weights=w[sel]), np.average(nm[sel], weights=w[sel])
    near = []
    if len(allE):
        dd = np.linalg.norm(allE - P[pk_], axis=1)
        for i in np.argsort(dd)[:3]:
            if dd[i] < 384:
                near.append(f"{EO[i][0].split('/', 1)[1]}@{EO[i][1].round().astype(int).tolist()} {dd[i]:.0f}u")
    ex = (mn_ - fln) / max(mo_ - fl, 0.1)
    print(f"  {'MISSING ' if ex < 0.35 else ''}ex {ex:4.2f} {len(cl):3d} cells {lo.astype(int).tolist()}..{hi.astype(int).tolist()} area {W[cl].sum():7.0f}  "
          f"1.1 {mo_:5.1f} build {mn_:5.1f} x{mn_ / mo_:.2f}  1.1 peak {om[pk_]:.0f} at "
          f"{P[pk_].round().astype(int).tolist()} (build {nm[pk_]:.0f})  emitters: {'; '.join(near) or '-'}")

# 3. lit ceilings: 1.1 had no bounce light, so a down-facing surface lit over its floor was lit by a local source
#    (lamp, window, flame, a light entity); the same cells as above, down-facing points only
down = (-O["n"][keep])[:, 2] < -0.7  # floorstat's normals point backwards
kd = k[down]
keys2, inv2 = np.unique(kd, axis=0, return_inverse=True); inv2 = inv2.ravel()
W2 = np.bincount(inv2, w[down]); so2 = np.bincount(inv2, w[down] * om[down]) / W2
sn2 = np.bincount(inv2, w[down] * nm[down]) / W2; cnt2 = np.bincount(inv2)
lit2 = (cnt2 >= 4) & (so2 >= fl + 10)
ex2 = (sn2 - fln) / np.maximum(so2 - fl, 0.1)
print(f"-- lit ceilings (down-facing, 1.1 >= floor+10): {int(lit2.sum())} cells, "
      f"{int((lit2 & (ex2 < 0.35)).sum())} with the build's excess under 0.35 of 1.1's:")
for i in np.nonzero(lit2 & (ex2 < 0.35))[0][np.argsort(-((so2 - sn2) * W2)[lit2 & (ex2 < 0.35)])][:a.top]:
    c = (keys2[i] + 0.5) * a.cell
    near = []
    if len(allE):
        dd = np.linalg.norm(allE - c, axis=1)
        for q in np.argsort(dd)[:2]:
            if dd[q] < 256:
                near.append(f"{EO[q][0].split('/', 1)[1]}@{EO[q][1].round().astype(int).tolist()} {dd[q]:.0f}u")
    print(f"  cell {(keys2[i] * a.cell).astype(int).tolist()} n {cnt2[i]:4d} 1.1 {so2[i]:5.1f} build {sn2[i]:5.1f} "
          f"ex {ex2[i]:4.2f}  emitters: {'; '.join(near) or '-'}")
