"""Rocks and plants scattered on a terrain made by terrain.py, with 1.1's textures and shaders.

Run with Blender's Python (numpy, scipy), after terrain.py:

    python scatter.py SETTINGS.json

SETTINGS.json (written by tools/maps/<map>/map.py):
    fields       terrain_fields.npz of terrain.py (grid, lock = near other brushes, clipped = unreachable)
    ground       the seen terrain model (terrain.ply or .obj): things stand on it, not on the height field
    out          folder for scatter_*.obj and scatter.json (the models with their shaders)
    keep_off     units from any other brush (buildings, walls, logs): nothing stands nearer
    rocks        {"shaders": [...], "count", "size": [min, max] (units across), "repeat": units per texture
                 repeat}: only where players cannot go, so they need no collision
    plants       [{"shader", "inside", "outside" (counts where players walk and where they cannot),
                 "size": [w, h], "planes", "inside_scale"}, ...]: crossed quads, non-solid; where players
                 walk they are fewer and smaller (inside_scale), so they hide no one

The plants' shaders must be alpha-tested, two-sided, non-solid and lightmapped (with q3map_forceSunlight,
or plants facing away from the sun come out black).
"""
import json, sys
from pathlib import Path
import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terrain import write_obj, rasterize, read_obj, fbm_field  # noqa: E402


def read_ply(path):
    """vertices (Quake coordinates) and faces of a PLY written by terrain.write_ply"""
    text = Path(path).read_text()
    head, body = text.split("end_header\n", 1)
    nv = int(head.split("element vertex ")[1].split()[0])
    lines = body.split("\n")
    a = np.array([[float(x) for x in l.split()[:3]] for l in lines[:nv]])
    v = np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1)
    f = np.array([[int(x) for x in l.split()[1:4]] for l in lines[nv:] if l.strip()])
    return v, f


def rock_mesh(c, size, rng, repeat):
    """an irregular rock: an icosphere cut by random planes, flattened, sunk a quarter into the ground. Each
    triangle gets its own vertices, flat normal and the texture projected along its main axis (like
    brushes)."""
    t = (1 + 5 ** 0.5) / 2
    v = np.array([[-1, t, 0], [1, t, 0], [-1, -t, 0], [1, -t, 0], [0, -1, t], [0, 1, t], [0, -1, -t],
                  [0, 1, -t], [t, 0, -1], [t, 0, 1], [-t, 0, -1], [-t, 0, 1]], float)
    f = np.array([[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4],
                  [11, 10, 2], [10, 7, 6], [7, 1, 8], [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8],
                  [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]])
    for _ in range(1):  # subdivide once: 80 triangles
        mid = {}
        nf = []
        vl = list(v)
        for a, b, cc in f:
            m = []
            for p, q in ((a, b), (b, cc), (cc, a)):
                k = (min(p, q), max(p, q))
                if k not in mid:
                    mid[k] = len(vl)
                    vl.append((vl[p] + vl[q]) / 2)
                m.append(mid[k])
            nf += [[a, m[0], m[2]], [b, m[1], m[0]], [cc, m[2], m[1]], [m[0], m[1], m[2]]]
        v, f = np.array(vl), np.array(nf)
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    # sandstone breaks along planes: cut the sphere by a few random planes (flattening what lies beyond),
    # then roughen; flat shading shows the facets
    for _ in range(7):
        d = rng.normal(size=3)
        d /= np.linalg.norm(d)
        cut = rng.uniform(0.55, 0.85)
        over = v @ d - cut
        v -= np.clip(over, 0, None)[:, None] * d
    v *= (1 + rng.uniform(-0.06, 0.06, len(v)))[:, None]
    v *= np.array([1, rng.uniform(0.6, 1.0), rng.uniform(0.6, 0.9)]) * size / 2
    a = rng.uniform(0, 2 * np.pi)
    rot = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
    v = v @ rot.T
    v[:, 2] -= v[:, 2].min() + np.ptp(v[:, 2]) / 4  # a quarter of it in the ground
    v += c
    n = np.zeros_like(v)
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    if (np.einsum("ij,ij->i", fn, v[f].mean(1) - c) < 0).mean() > 0.5:
        f = f[:, ::-1]
        fn = -fn
    for k in range(3):
        np.add.at(n, f[:, k], fn)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    V, F, UV, N = [], [], [], []
    for tri, nn in zip(f, fn):
        ax = int(np.argmax(np.abs(nn)))
        u, w = [k for k in range(3) if k != ax]
        for i in tri:
            V.append(v[i]); N.append(nn / np.linalg.norm(nn))  # flat: the facets show
            UV.append([v[i][u] / repeat, -v[i][w] / repeat])
        F.append([len(V) - 3, len(V) - 2, len(V) - 1])
    return np.array(V), np.array(F), np.array(UV), np.array(N)


def plant_mesh(c, w, h, planes, rng):
    """crossed upright quads, their foot 2 units in the ground (the shaders are two-sided)"""
    V, F, UV, N = [], [], [], []
    a0 = rng.uniform(0, np.pi)
    for k in range(planes):
        a = a0 + np.pi * k / planes
        d = np.array([np.cos(a), np.sin(a), 0]) * w / 2
        nn = np.array([-np.sin(a), np.cos(a), 0])
        lean = np.append(rng.normal(0, 0.06, 2) * h, 0)
        quad = [c - d + [0, 0, -2], c + d + [0, 0, -2], c + d + lean + [0, 0, h], c - d + lean + [0, 0, h]]
        uv = [[0, 1], [1, 1], [1, 0], [0, 0]]
        base = len(V)
        for i in range(4):
            V.append(quad[i]); UV.append(uv[i]); N.append(nn)
        F += [[base, base + 1, base + 2], [base, base + 2, base + 3]]
    return np.array(V), np.array(F), np.array(UV), np.array(N)


def pick(mask, count, rng, X, Y, taken, spacing):
    """count random grid places where mask is true, at least spacing apart from each other and the taken"""
    ys, xs = np.nonzero(mask)
    out = []
    if len(xs) == 0:
        return out
    for i in rng.permutation(len(xs))[:count * 20]:
        p = np.array([X[ys[i], xs[i]], Y[ys[i], xs[i]]]) + rng.uniform(-8, 8, 2)
        if all(np.hypot(*(p - q)) >= spacing for q in taken):
            out.append(p)
            taken.append(p)
        if len(out) == count:
            break
    return out


def main():
    cfg = json.load(open(sys.argv[1]))
    rng = np.random.default_rng(cfg.get("seed", 5))
    out = Path(cfg["out"])
    F = np.load(cfg["fields"])
    X, Y, lock, clipped = F["X"], F["Y"], F["lock"], F["clipped"]
    step = X[0, 1] - X[0, 0]
    gv, gf = read_ply(cfg["ground"]) if cfg["ground"].endswith(".ply") else read_obj(cfg["ground"])
    Hm = rasterize(gv[gf], X, Y)  # the seen ground
    gy, gx = np.gradient(np.nan_to_num(Hm), step)
    slope = np.hypot(gx, gy)
    near = ndimage.distance_transform_edt(~lock) * step < cfg["keep_off"]
    ok = ~near & ~np.isnan(Hm)
    # an edge band of clipped ground next to walkable ground is still seen up close: nothing big there
    deep = clipped & (ndimage.distance_transform_edt(clipped) * step > 96)
    # where things gather: broad patches
    patch = fbm_field(X.shape, step, 700, 31) > -0.2

    def ground(p):
        i = int(np.clip(round((p[0] - X[0, 0]) / step), 0, X.shape[1] - 1))
        j = int(np.clip(round((p[1] - Y[0, 0]) / step), 0, X.shape[0] - 1))
        return float(Hm[j, i])

    models, report, taken = [], {}, []
    rk = cfg["rocks"]
    places = pick(ok & deep & patch & (slope < 0.6), rk["count"], rng, X, Y, taken, rk["size"][1] * 1.5)
    places = [p for p in places if not np.isnan(ground(p))]  # jittered off the edge of a hole in the ground
    by = {s: [] for s in rk["shaders"]}
    for p in places:
        size = rng.uniform(*rk["size"])
        sh = rk["shaders"][rng.integers(len(rk["shaders"]))]
        by[sh].append(rock_mesh(np.array([p[0], p[1], ground(p)]), size, rng, rk["repeat"]))
    report["rocks"] = len(places)
    for k, pl in enumerate(cfg["plants"]):
        inside = pick(ok & ~clipped & (slope < 0.35), pl["inside"], rng, X, Y, taken, 64)
        outside = pick(ok & clipped & patch & (slope < 0.5), pl["outside"], rng, X, Y, taken, 40)
        inside, outside = ([p for p in ps if not np.isnan(ground(p))] for ps in (inside, outside))
        meshes = []
        for p, scale in [(p, pl.get("inside_scale", 0.6)) for p in inside] + [(p, 1.0) for p in outside]:
            s = scale * rng.uniform(0.75, 1.25)
            meshes.append(plant_mesh(np.array([p[0], p[1], ground(p)]), pl["size"][0] * s, pl["size"][1] * s,
                                     pl.get("planes", 2), rng))
        by.setdefault(pl["shader"], []).extend(meshes)
        report[pl["shader"]] = [len(inside), len(outside)]
    tris = 0
    for idx, (sh, meshes) in enumerate(by.items()):
        if not meshes:
            continue
        offs = np.cumsum([0] + [len(m[0]) for m in meshes[:-1]])
        V, UV, N = (np.concatenate([m[i] for m in meshes]) for i in (0, 2, 3))
        Fc = np.concatenate([m[1] + o for m, o in zip(meshes, offs)])
        name = f"scatter_{idx:02d}.obj"
        tris += write_obj(out / name, V, Fc, "scatter", UV, N)
        models.append({"model": name, "shader": sh})
    report["tris"] = tris
    (out / "scatter.json").write_text(json.dumps({"report": report, "models": models}, indent=1))
    print(json.dumps(report))


if __name__ == "__main__":
    main()
