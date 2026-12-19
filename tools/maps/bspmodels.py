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
    drop_on   optional: model files (globs in `out`, .obj or .ply as tools/maps writes them) made from the
              brush faces, such as ground.py's or buildings.py's; a model triangle lying on them (same
              plane, same facing, most of it covered) is left out, since both would be drawn and flicker.
              For brush surfaces the decompile placed too far off (sloped rock faces of dm_newtown miss
              their decompiled face by up to 27 units in the plane) and so taken for models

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


def model_tris(path):
    """the triangles (k, 3, 3) of a model file as write_obj / write_ply write them, in Quake units, and their
    normals from the vertex normals"""
    V, N, F = [], [], []
    lines = Path(path).read_text().splitlines()
    if path.suffix == ".ply":
        nv = next(int(l.split()[2]) for l in lines if l.startswith("element vertex"))
        start = lines.index("end_header") + 1
        for l in lines[start:start + nv]:
            x = l.split()
            V.append([float(v) for v in x[:3]]); N.append([float(v) for v in x[3:6]])
        F = [[int(v) for v in l.split()[1:4]] for l in lines[start + nv:] if l.strip()]
    else:
        for l in lines:
            if l.startswith("v "):
                V.append([float(v) for v in l.split()[1:4]])
            elif l.startswith("vn "):
                N.append([float(v) for v in l.split()[1:4]])
            elif l.startswith("f "):
                f = [q.split("/") for q in l.split()[1:]]
                F += [[int(f[0][0]) - 1, int(f[k][0]) - 1, int(f[k + 1][0]) - 1] for k in range(1, len(f) - 1)]
    if not F:
        return np.zeros((0, 3, 3)), np.zeros((0, 3))
    to_quake = lambda a: np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1)
    V, F = to_quake(np.array(V)), np.array(F)
    T = V[F]
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    if len(N) == len(V):
        vn = to_quake(np.array(N))[F].sum(1)
        n = np.where((np.einsum("ij,ij->i", n, vn) < 0)[:, None], -n, n)
    return T, n


class Covers:
    """the triangles of drop_on's models, by plane, for 'is this triangle drawn there already' tests"""

    def __init__(self, paths):
        T, n = zip(*[model_tris(p) for p in paths]) if paths else ((np.zeros((0, 3, 3)),), (np.zeros((0, 3)),))
        T, n = np.concatenate(T), np.concatenate(n)
        a = np.linalg.norm(n, axis=1)
        ok = a > 1e-6
        self.T, self.n = T[ok], n[ok] / a[ok, None]
        self.d = np.einsum("ij,ij->i", self.n, self.T[:, 0])
        self.lo, self.hi = self.T.min(1), self.T.max(1)

    def share(self, t, n):
        """the share of probe points of triangle t (normal n, its front) that lie on a covering triangle in
        the same plane, facing the same way"""
        c = t.mean(0)
        P = np.vstack([c, 0.5 * (c + t), 0.25 * c + 0.375 * (t + np.roll(t, -1, 0))])
        m = (self.n @ n > 0.999) & (np.abs(self.n @ c - self.d) < 2)
        m &= ((self.lo <= t.max(0) + 0.5) & (self.hi >= t.min(0) - 0.5)).all(1)
        T, N, D = self.T[m], self.n[m], self.d[m]
        if not len(T):
            return 0.0
        # in the plane of the covering triangle where the probe point is (planes a decompile apart may tilt
        # by a hundredth of a degree)
        inside = np.abs(P @ N.T - D).T < 0.2
        for e in range(3):
            A, B = T[:, e], T[:, (e + 1) % 3]
            inside &= np.einsum("kmj,kj->km", np.cross((B - A)[:, None], P[None] - A[:, None]), N) > -0.05
        return float(inside.any(0).mean())


def drop_covered(covers, shader, V, T, dropped):
    """T without the triangles that lie on drop_on's models; notes each dropped one in dropped"""
    p = V["p"].astype(float)
    keep = []
    for t in T:
        g = np.cross(p[t[1]] - p[t[0]], p[t[2]] - p[t[0]])
        a = np.linalg.norm(g)
        if a < 1e-6:
            keep.append(True)
            continue
        n = g / a if g @ V["n"][t].sum(0) >= 0 else -g / a
        covered = covers.share(p[t], n) >= 0.75
        keep.append(not covered)
        if covered:
            dropped.append([shader, np.round(p[t].mean(0)).astype(int).tolist(), round(float(a / 2))])
    return T[np.array(keep, bool)]


def main():
    cfg = json.load(open(sys.argv[1]))
    out = Path(cfg["out"])
    out.mkdir(parents=True, exist_ok=True)
    faces = Faces(Path(cfg["map"]).read_text())
    skip, remap, share = set(cfg.get("skip", ())), cfg.get("remap", {}), cfg.get("share", 0.9)
    parts = defaultdict(list)  # shader: [(verts, tris)]
    report = {"surfaces": 0, "model_surfaces": 0, "skipped_tris": 0, "unclear": []}
    covers = None
    if cfg.get("drop_on"):
        covers = Covers(sorted({p for g in cfg["drop_on"] for p in out.glob(g)}))
        report["dropped_on_models"] = []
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
        if covers is not None:
            T = drop_covered(covers, shader, V, T, report["dropped_on_models"])
            if not len(T):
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
    print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in report.items() if k != "models"}))


if __name__ == "__main__":
    main()
