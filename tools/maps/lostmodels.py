"""The 1.1 map's models that decompiling loses: q3map baked each misc_model (trees, bushes, wagons, piles
of crates) into the BSP as plain triangles without brushes, and q3map2 -convert writes only brushes and
patches. Every surface of the 1.1 BSP's world that lies on no brush face of the decompiled map is written
back out as a model, one per shader, with 1.1's vertices, texture coordinates and normals.

    python3 tools/maps/lostmodels.py SETTINGS.json

SETTINGS.json (written by tools/maps/<map>/map.py):
    bsp       1.1's BSP
    map       its decompiled .map
    out       folder: lost_<n>.obj per shader, lostmodels.json {report, models}
    drop      shaders left out (q3map_backShader copies, when the front gets a two-sided shader)
    remap     {shader: shader the model gets} (vertex-lit shaders come out black on a misc_model)
    discs     {shader: {"tex_centre": [s, t], "tex_radius": r}}: flat alpha-tested wheels (one quad each)
              that become disc brushes in lost_discs.map, for wheels.py, instead of models; the disc
              takes the painted wheel's size (its centre and radius in texture units)
    lights    shaders of lost surfaces that mark a light (a camp fire's flames): their centres (within 16
              units merged) go to lostmodels.json "lights" (1.1's BSP keeps no light entities)
    full_names  optional: shaders outside textures/ (models/misc/horse_brown) keep their whole name in
              drop, remap and the models, instead of losing as many characters as "textures/" has
Each model says whether it was a triangle soup ("soup": 1.1 lit it by vertex) or planar (lightmapped).
Zero-length vertex normals (1.1's bed, pitchfork and candle soups in ghosttown, wqfx/flapper in hangemhigh) get
the mean of the face normals round the vertex: q3map2's model loader (assimp) reports "FindInvalidDataProcess
fails on mesh normals: Found zero-length vector" on them; the report's "zero_normals" counts them.
No bpy needed. A surface counts as lost when none of its triangles lies in the plane of a brush face with
its shader (within 0.5 units) with its centre inside that brush's bounds; surfaces partly on brushes
(T-junction fixes of brush faces) stay.
"""
import json, struct, sys
from collections import defaultdict
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mapfile  # noqa: E402
from terrain import write_obj  # noqa: E402


def read_bsp(path):
    d = Path(path).read_bytes()
    L = [struct.unpack_from("<ii", d, 8 + 8 * i) for i in range(17)]
    sh = [d[L[1][0] + i * 72:L[1][0] + i * 72 + 64].split(b"\0")[0].decode() for i in range(L[1][1] // 72)]
    dv = np.frombuffer(d, np.dtype([("xyz", "<f4", 3), ("st", "<f4", 2), ("lm", "<f4", 2), ("n", "<f4", 3),
                                    ("rgba", "u1", 4)]), L[10][1] // 44, L[10][0])
    idx = np.frombuffer(d, "<i4", L[11][1] // 4, L[11][0])
    first, count = struct.unpack_from("<6f4i", d, L[7][0])[6:8]  # the world model's surfaces
    surfs = []
    for k in range(first, first + count):
        s = struct.unpack_from("<12i", d, L[13][0] + k * 104)
        if s[2] in (1, 3):  # planar, triangle soup
            surfs.append((sh[s[0]], s[3], s[4], idx[s[5]:s[5] + s[6]].reshape(-1, 3), s[2] == 3))
    return dv, surfs


def mend_normals(path):
    """an OBJ's zero-length vertex normals replaced by the mean of the normals of the faces round the vertex (up
    where none); returns how many (the file is rewritten only when there are some)"""
    lines = path.read_text().splitlines()
    v = np.array([l.split()[1:4] for l in lines if l.startswith("v ")], float)
    vn_at = [i for i, l in enumerate(lines) if l.startswith("vn ")]
    vn = np.array([lines[i].split()[1:4] for i in vn_at], float).reshape(-1, 3)
    bad = np.linalg.norm(vn, axis=1) < 1e-6
    if not bad.any():
        return 0
    acc = np.zeros_like(vn)
    for l in lines:
        if l.startswith("f "):
            idx = [c.split("/") for c in l.split()[1:]]
            p = v[[int(c[0]) - 1 for c in idx]]
            n = np.cross(p[1] - p[0], p[2] - p[0])
            for c in idx:
                if len(c) > 2 and c[2]:
                    acc[int(c[2]) - 1] += n
    for k in np.nonzero(bad)[0]:
        n = acc[k] / max(np.linalg.norm(acc[k]), 1e-9) if np.linalg.norm(acc[k]) > 1e-9 else np.array([0, 0, 1.0])
        lines[vn_at[k]] = "vn %.6f %.6f %.6f" % tuple(n)
    path.write_text("\n".join(lines) + "\n")
    return int(bad.sum())


def disc_brush(c, axis, e1, R, shader, thick=2.0):
    """brush text of a square disc: half-size R across the axle, thick along it"""
    e2 = np.cross(axis, e1)
    lines = []
    for n, h in ((axis, thick / 2), (-axis, thick / 2), (e1, R), (-e1, R), (e2, R), (-e2, R)):
        q = c + n * h
        u = np.cross(n, [0, 0, 1]) if abs(n[2]) < 0.9 else np.cross(n, [1, 0, 0])
        u /= np.linalg.norm(u)
        v = np.cross(n, u)
        p = [q, q + 64 * u, q + 64 * v]
        if np.cross(p[2] - p[0], p[1] - p[0]) @ n < 0:  # Quake 3 winding: the normal points out
            p = [p[0], p[2], p[1]]
        pts = " ".join("( " + " ".join(f"{x:.4f}" for x in pt) + " )" for pt in p)
        lines.append(f"{pts} {shader} 0 0 0 0.5 0.5 0 0 0")
    return "\t{\n" + "\n".join(lines) + "\n\t}\n"


def main():
    cfg = json.load(open(sys.argv[1]))
    out = Path(cfg["out"])
    out.mkdir(parents=True, exist_ok=True)
    dv, surfs = read_bsp(cfg["bsp"])
    planes = defaultdict(list)
    for m in mapfile.BRUSH.finditer(Path(cfg["map"]).read_text()):
        b = mapfile.Brush(m.group(0), None)
        v = b.verts()
        if len(v):
            for n, d, s in b.faces:
                planes["textures/" + s].append((n, d, v.min(0) - 1, v.max(0) + 1))
    drop = {"textures/" + s for s in cfg.get("drop", [])}
    full = cfg.get("full_names", False)
    if full:
        drop |= set(cfg.get("drop", []))
    remap = cfg.get("remap", {})
    discs = cfg.get("discs", {})
    by_shader = defaultdict(list)
    disc_text, report = [], {"surfaces": 0, "dropped": 0, "discs": 0}
    lights = []
    for shader, fv, nv, tri, soup in surfs:
        P = dv["xyz"][fv + tri].astype(float)

        def on_brush(t):
            c = t.mean(0)
            return any(np.all(np.abs(t @ n - d) < 0.5) and np.all(c >= lo) and np.all(c <= hi)
                       for n, d, lo, hi in planes[shader])
        if any(on_brush(t) for t in P):
            continue
        name = shader if full and not shader.startswith("textures/") else shader[len("textures/"):]
        report["surfaces"] += 1
        if name in cfg.get("lights", ()):
            p = dv["xyz"][fv:fv + nv].astype(float).mean(0)
            if all(np.linalg.norm(p - q) > 16 for q in lights):
                lights.append(p)
        if shader in drop:
            report["dropped"] += len(tri)
            continue
        if name in discs:
            # a quad: the painted wheel's centre and radius through the quad's texture mapping
            v = dv[fv:fv + nv]
            xyz, st = v["xyz"].astype(float), v["st"].astype(float)
            A = np.linalg.lstsq(np.c_[st, np.ones(len(st))], xyz, rcond=None)[0]  # world = [s t 1] @ A
            tc, r = discs[name]["tex_centre"], discs[name]["tex_radius"]
            c = np.array([*tc, 1.0]) @ A
            R = r * 0.5 * (np.linalg.norm(A[0]) + np.linalg.norm(A[1]))
            axis = np.cross(A[0], A[1])
            axis /= np.linalg.norm(axis)
            e1 = A[0] / np.linalg.norm(A[0])
            disc_text.append(disc_brush(c, axis, e1, R, name))
            report["discs"] += 1
            continue
        by_shader[(remap.get(name, name), soup)].append((fv, tri))
    models, tris = [], {}
    for k, ((name, soup), parts) in enumerate(sorted(by_shader.items())):
        V, UV, N, F = [], [], [], []
        for fv, tri in parts:
            used = np.unique(tri)
            local = {int(u): len(V) + i for i, u in enumerate(used)}
            V += list(dv["xyz"][fv + used].astype(float))
            UV += list(dv["st"][fv + used].astype(float))
            N += list(dv["n"][fv + used].astype(float))
            # BSP triangles are clockwise seen from the front; write_obj wants counter-clockwise
            F += [(local[int(a)], local[int(c)], local[int(b)]) for a, b, c in tri]
        model = f"lost_{k:02d}.obj"
        tris[name] = tris.get(name, 0) + write_obj(out / model, np.array(V), np.array(F), "m", np.array(UV),
                                                    np.array(N))
        zero = mend_normals(out / model)
        if zero:
            report["zero_normals"] = report.get("zero_normals", 0) + zero
        models.append({"model": model, "shader": name, "soup": bool(soup)})
    report["tris"] = tris
    report["tris_total"] = sum(tris.values())
    # the discs for wheels.py, in a map of their own
    (out / "lost_discs.map").write_text("// entity 0\n{\n\"classname\" \"worldspawn\"\n" + "".join(
        f"\t// brush {i}\n{t}" for i, t in enumerate(disc_text)) + "}\n")
    lights = [[round(float(x), 1) for x in p] for p in lights]
    (out / "lostmodels.json").write_text(json.dumps({"report": report, "models": models, "lights": lights},
                                                    indent=1))
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
