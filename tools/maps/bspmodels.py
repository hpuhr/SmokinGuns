"""1.1's baked models back: the misc_models (trees, wagons, crate stacks, mats, items) that 1.1's compile put
into the BSP as plain surfaces. Decompiling keeps only brushes and patches, so they are lost; this finds
them in 1.1's BSP and writes them as models again, one per shader.

Run with Blender's Python (numpy), or any Python with numpy:

    python bspmodels.py SETTINGS.json

SETTINGS.json (written by tools/maps/<map>/map.py):
    bsp       1.1's BSP (a file, or "PAK.pk3:maps/<map>.bsp")
    map       the decompiled .map
    out       folder for bsp_<n>.obj and bspmodels.json (report and models)
    skip      shaders to leave out: back sides that q3map_backShader makes again from the front
    remap     optional {shader: shader the model gets instead}, such as a lightmapped copy of a
              vertex-lit shader (q3map2 gives a misc_model's vertices no light for rgbGen vertex)

A surface of the world model is a model's when more than `share` (default 0.9) of its area lies on no
face of a decompiled world brush with the same shader. Brush surfaces miss by a slight amount at most
(the decompile's rounding), so the two kinds separate cleanly: on dm_dawnfort all but 9 of 12,671
surfaces are above 0.98 or below 0.02.
"""
import json, struct, sys, zipfile
from collections import defaultdict
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mapfile  # noqa: E402
from terrain import write_obj  # noqa: E402

VERT = np.dtype([("p", "<f4", 3), ("st", "<f4", 2), ("lm", "<f4", 2), ("n", "<f4", 3), ("c", "u1", 4)])
PLANAR, TRISOUP = 1, 3


def read_bsp(spec):
    if ".pk3:" in spec:
        pak, name = spec.split(".pk3:")
        with zipfile.ZipFile(pak + ".pk3") as z:
            return z.read(name)
    return Path(spec).read_bytes()


def surfaces(d):
    """(shader, vertices, triangles) of the world model's planar and triangle surfaces"""
    L = [struct.unpack_from("<ii", d, 8 + 8 * i) for i in range(17)]
    shaders = [d[L[1][0] + i * 72:L[1][0] + i * 72 + 64].split(b"\0")[0].decode() for i in range(L[1][1] // 72)]
    V = np.frombuffer(d[L[10][0]:L[10][0] + L[10][1]], VERT)
    I = np.frombuffer(d[L[11][0]:L[11][0] + L[11][1]], "<i4")
    first, num = struct.unpack_from("<6f4i", d, L[7][0])[6:8]
    for k in range(first, first + num):
        s = struct.unpack_from("<12i", d, L[13][0] + k * 104)
        if s[2] not in (PLANAR, TRISOUP):
            continue
        yield shaders[s[0]], V[s[3]:s[3] + s[4]], I[s[5]:s[5] + s[6]].reshape(-1, 3)


class Faces:
    """the faces of the decompiled world brushes, by shader, for 'does this point lie on a face' tests"""

    def __init__(self, text):
        self.by = defaultdict(list)
        for b in mapfile.world_brushes(text):
            for i, (n, d, s) in enumerate(b.faces):
                poly = mapfile.face_polygon(b, i)
                if len(poly) >= 3:
                    self.by["textures/" + s].append((n, d, poly))

    def on(self, shader, c, n):
        for fn, fd, poly in self.by.get(shader, ()):
            if abs(fn @ n) < 0.999 or abs(fn @ c - fd) > 0.2:
                continue
            e = np.roll(poly, -1, 0) - poly
            if (np.cross(e, c - poly) @ fn >= -0.5 * np.linalg.norm(e, axis=1)).all():
                return True
        return False


def main():
    cfg = json.load(open(sys.argv[1]))
    out = Path(cfg["out"])
    out.mkdir(parents=True, exist_ok=True)
    faces = Faces(Path(cfg["map"]).read_text())
    skip, remap, share = set(cfg.get("skip", ())), cfg.get("remap", {}), cfg.get("share", 0.9)
    parts = defaultdict(list)  # shader: [(verts, tris)]
    report = {"surfaces": 0, "model_surfaces": 0, "skipped_tris": 0, "unclear": []}
    for shader, V, T in surfaces(read_bsp(cfg["bsp"])):
        report["surfaces"] += 1
        p = V["p"].astype(float)
        g = np.cross(p[T[:, 1]] - p[T[:, 0]], p[T[:, 2]] - p[T[:, 0]])
        area = np.linalg.norm(g, axis=1)
        off = 0.0
        for t, a, gn in zip(T, area, g):
            if a < 1e-6:
                continue
            c, n = p[t].mean(0), gn / a
            if not faces.on(shader, c, n):
                off += a
        f = off / max(area.sum(), 1e-9)
        if 0.02 < f < 0.98:
            report["unclear"].append([shader, round(f, 2), int(len(T))])
        if f <= share:
            continue
        report["model_surfaces"] += 1
        if shader in skip:
            report["skipped_tris"] += len(T)
            continue
        parts[shader].append((V, T))

    models, tris = [], defaultdict(int)
    for k, (shader, ps) in enumerate(sorted(parts.items())):
        vs, ts, base = [], [], 0
        for V, T in ps:
            p = V["p"].astype(float)
            # write_obj wants faces counter-clockwise seen from the front: the side the normals face
            g = np.cross(p[T[:, 1]] - p[T[:, 0]], p[T[:, 2]] - p[T[:, 0]])
            back = np.einsum("ij,ij->i", g, V["n"][T].sum(1)) < 0
            T = T.copy()
            T[back] = T[back][:, ::-1]
            vs.append(V)
            ts.append(T + base)
            base += len(V)
        V, T = np.concatenate(vs), np.concatenate(ts)
        n = V["n"].astype(float)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        name = f"bsp_{k:02d}.obj"
        new = remap.get(shader, shader)
        write_obj(out / name, V["p"].astype(float), T, new.replace("/", "_"), V["st"].astype(float), n)
        models.append({"model": name, "shader": new, "from": shader, "tris": int(len(T))})
        tris[new] += len(T)
    report["tris"] = int(sum(tris.values()))
    report["models"] = models
    (out / "bspmodels.json").write_text(json.dumps(report, indent=1))
    print(json.dumps({k: (len(v) if k == "unclear" else v) for k, v in report.items() if k != "models"}))


if __name__ == "__main__":
    main()
