"""Model meshes of a 1.1 map back as models: q3map2 -convert -format map keeps brushes and patches but not
the triangles of the misc_models 1.1 baked into the BSP (dm_alamo_2: 90,500 triangles of barrels, wagons,
horses, trees, bottles). Their collision survives: the autoclip brushes q3map2 made from them are brushes.

Run with Blender's Python (numpy; bpy isn't needed):

    python soups.py SETTINGS.json

SETTINGS.json (written by tools/maps/<map>/map.py):
    bsp       1.1's BSP
    map       the decompiled .map: with it, planar surfaces that lie on no brush face count as models too
              (1.1 lightmapped some misc_models, which made their faces planar surfaces)
    out       folder: soup_<n>.obj per entity, shader and lighting, soups.json (models, report)
    skip      shaders to leave out (another generator replaces them)
    lights    shaders of surfaces that mark a light, such as flames: their centres (in the world, entity
              origins added; within 4 units merged) go to soups.json "lights" with their entity's
              targetname, for the map to put lights at (1.1's BSP keeps no light entities)

Each triangle-soup surface of the BSP goes to an OBJ file per (entity, shader) with the BSP's positions,
texture coordinates and normals, so it looks as it did. Soups of a brush entity (func_breakable barrels,
func_static furniture) were misc_models with a "target" naming the entity, which q3map2 attaches to it,
offset by the entity's origin; soups.json gives each model's entity index and target, and the map's
edit() adds the misc_models back the same way. 1.1 lit them by vertex (no spawnflags 4), so the
misc_models get no spawnflags and q3map2 lights them by vertex again; a planar model surface 1.1
lightmapped comes back with "lightmapped": true (spawnflags 4).
"""
import json, re, struct, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terrain import write_obj  # noqa: E402

MST_PLANAR, MST_TRIANGLE_SOUP = 1, 3


def brush_faces(map_text):
    """per entity index: {(shader, rounded normal): [(normal, dist, lo, hi)]} of its brushes' faces"""
    import mapfile
    out = []
    parts = re.split(r"// entity \d+\n", map_text)[1:]
    for body in parts:
        faces = {}
        for m in mapfile.BRUSH.finditer(body):
            b = mapfile.Brush(m.group(0), None)
            v = b.verts()
            if not len(v):
                continue
            for n, d, s in b.faces:
                faces.setdefault((s.lower(), tuple(np.round(n, 1))), []).append((n, d, v.min(0) - 1, v.max(0) + 1))
        out.append(faces)
    return out


def on_brush(faces, shader, n, p):
    """does point p (on a surface with normal n and the BSP shader name) lie on a brush face with its shader?
    q3map2's own shaders of 1.1's compile (alamo_2/<hash>) stand for any"""
    name, rn = re.sub(r"^textures/", "", shader.lower()), tuple(np.round(n, 1))
    keys = [k for k in faces if k[1] == rn] if re.match(r"[^/]+/[0-9a-f]{32}$", name) else [(name, rn)]
    for k in keys:
        for fn, d, lo, hi in faces.get(k, ()):
            if fn @ n > 0.99 and abs(fn @ p - d) < 0.5 and (lo <= p).all() and (p <= hi).all():
                return True
    return False


def read_bsp(path):
    d = Path(path).read_bytes()
    assert d[:4] == b"IBSP", "not a Quake 3 BSP"
    L = [struct.unpack_from("<ii", d, 8 + 8 * i) for i in range(17)]
    shaders = [d[L[1][0] + 72 * i:L[1][0] + 72 * i + 64].split(b"\0")[0].decode() for i in range(L[1][1] // 72)]
    ents = d[L[0][0]:L[0][0] + L[0][1]].rstrip(b"\0").decode(errors="replace")
    ents = [dict(re.findall(r'"([^"]*)" "([^"]*)"', m.group(1))) for m in re.finditer(r"\{([^{}]*)\}", ents)]
    models = [struct.unpack_from("<6f4i", d, L[7][0] + 40 * i) for i in range(L[7][1] // 40)]
    nv = L[10][1] // 44
    raw = np.frombuffer(d, np.uint8, L[10][1], L[10][0]).reshape(nv, 44)
    f = raw[:, :40].copy().view(np.float32).reshape(nv, 10)
    verts = {"xyz": f[:, 0:3].astype(float), "st": f[:, 3:5].astype(float), "n": f[:, 7:10].astype(float)}
    idx = np.frombuffer(d, np.int32, L[11][1] // 4, L[11][0])
    surfs = [struct.unpack_from("<12i", d, L[13][0] + 104 * k) for k in range(L[13][1] // 104)]
    return shaders, ents, models, verts, idx, surfs


def main():
    cfg = json.load(open(sys.argv[1]))
    out = Path(cfg["out"])
    out.mkdir(parents=True, exist_ok=True)
    skip = set(cfg.get("skip", []))
    shaders, ents, models, verts, idx, surfs = read_bsp(cfg["bsp"])
    # BSP model index -> entity index (model 0 is the world, entity 0)
    owner = {0: 0}
    for e_i, e in enumerate(ents):
        if e.get("model", "").startswith("*"):
            owner[int(e["model"][1:])] = e_i
    surf_entity = {}
    for m_i, m in enumerate(models):
        for s in range(m[6], m[6] + m[7]):
            surf_entity[s] = owner[m_i]
    groups = {}  # (entity, shader, lightmapped) -> [triangles as vertex index triples]
    lights = []
    faces = brush_faces(Path(cfg["map"]).read_text()) if cfg.get("map") else None
    planar = 0
    for k, s in enumerate(surfs):
        if shaders[s[0]] in cfg.get("lights", ()):
            o = np.array([float(x) for x in ents[surf_entity[k]].get("origin", "0 0 0").split()])
            p = verts["xyz"][s[3]:s[3] + s[4]].mean(0) + o
            if all(np.linalg.norm(p - q) > 4 for q, _ in lights):
                lights.append((p, ents[surf_entity[k]].get("targetname")))
        if shaders[s[0]] in skip:
            continue
        tri = idx[s[5]:s[5] + s[6]].reshape(-1, 3) + s[3]
        if s[2] == MST_PLANAR and faces is not None:
            # a planar surface of a model: its triangles' centres lie on no brush face of its entity
            o = np.array([float(x) for x in ents[surf_entity[k]].get("origin", "0 0 0").split()])
            P = verts["xyz"][tri]
            n = np.cross(P[:, 2] - P[:, 0], P[:, 1] - P[:, 0])
            n = n[np.argmax(np.linalg.norm(n, axis=1))]
            n /= np.linalg.norm(n)
            if any(on_brush(faces[surf_entity[k]], shaders[s[0]], n, c + o) for c in P.mean(1)):
                continue
            planar += len(tri)
            groups.setdefault((surf_entity[k], shaders[s[0]], s[7] >= 0), []).append(tri)
        elif s[2] == MST_TRIANGLE_SOUP:
            groups.setdefault((surf_entity[k], shaders[s[0]], False), []).append(tri)
    report = {"tris": 0, "planar_tris": planar, "models": 0, "entities": len({e for e, _, _ in groups if e})}
    result = []
    for n, ((e_i, shader, lightmapped), tris) in enumerate(sorted(groups.items())):
        tri = np.concatenate(tris)
        used, inv = np.unique(tri, return_inverse=True)
        F = inv.reshape(-1, 3)[:, [0, 2, 1]]  # BSP triangles are clockwise seen from the front
        name = f"soup_{n:03d}.obj"
        report["tris"] += write_obj(out / name, verts["xyz"][used], F, "m", verts["st"][used], verts["n"][used])
        entry = {"model": name, "shader": shader, "entity": e_i, "tris": len(F), "lightmapped": lightmapped}
        if e_i:
            ent = ents[e_i]
            assert ent.get("targetname"), f"entity {e_i} ({ent.get('classname')}) has models but no targetname"
            entry.update(target=ent["targetname"], origin=ent.get("origin", "0 0 0"))
        result.append(entry)
    report["models"] = len(result)
    report["lights"] = len(lights)
    lights = [{"origin": [round(float(x), 1) for x in p], "entity": e} for p, e in lights]
    (out / "soups.json").write_text(json.dumps({"report": report, "models": result, "lights": lights}, indent=1))
    print(json.dumps(report))


if __name__ == "__main__":
    main()
