"""Brush surfaces with a blended second texture, for maps whose ground and rock are brushwork rather than
GenSurf prisms (dm_newtown: streets of large flat and sloped brush tops with one blend shader, walls of
faceted rock brushes).

Run with Blender's Python (numpy, scipy, PIL):

    python ground.py SETTINGS.json

SETTINGS.json (written by tools/maps/<map>/map.py):
    map          decompiled .map
    paks         pk3 files (shader kinds and image sizes, for what hides a face)
    out          folder for <name>.ply and <name>.json
    name         the model's name (default "ground")
    shaders      the shaders whose faces become the model: the upward faces of world brushes with them, or
                 with "all_faces" every seen face
    repeat       [x, y] units per texture repeat (1.1's q3map_tcGen ivector: s = x / rx, t = y / ry); without
                 it each face keeps its brush texture projection
    cell         the faces are cut into cells of this size, so the vertex alpha has vertices to vary on
    smooth       normals are averaged across creases up to this angle (degrees)
    smooth_radius  optional: average instead the normals of all faces within this many units (weighted by
                 area and nearness, up to the smooth angle), so that the light turns gradually across a wall
                 of large facets, as 1.1's q3map_shadeAngle did across whole brush faces; without it only
                 the corners where facets meet are averaged and the cells between keep their facet's light
    blend        weight of the second texture (the vertex alpha): {"noise": [[wavelength, weight], ...],
                 "bias", "softness", "volumes": shader of 1.1's alphaMod volumes (their inside gets the second
                 texture fully, as in 1.1), "volume_blur": units, "volume_weight"}; the noise is a function of
                 x, y (ground) or with "all_faces" of x, y, z (walls). Optional, for ground: "bsp" (1.1's BSP,
                 a file or "PAK.pk3:maps/x.bsp"), "bsp_shader" (the ground's shader name in that BSP),
                 "bsp_weight", "bsp_invert", "bsp_soft": adds bsp_weight times the second texture's weight as
                 1.1 drew it, from the vertex alpha of those surfaces (1 - alpha with bsp_invert, for
                 alphaGen oneminusvertex), softened over bsp_soft units (default 16)

The model lies exactly on the old brush faces, so nothing that stands on them floats or sinks; the brushes
stay as unseen collision. Faces covered by other brushes are dropped, coplanar overlaps cut.
"""
import json, sys
from pathlib import Path
import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mapfile  # noqa: E402
from terrain import write_ply, fbm_field, sample  # noqa: E402
from buildings import Shaders, Occluders, seen_faces, cut_coplanar, grid_cells, value_noise, TOOL  # noqa: E402


def smooth_normals(V, N, angle):
    """per vertex: the mean of the face normals at the same point within angle of its own"""
    key = [tuple(k) for k in np.round(V, 2)]
    groups = {}
    for i, k in enumerate(key):
        groups.setdefault(k, []).append(i)
    cos = np.cos(np.radians(angle))
    out = N.copy()
    for ids in groups.values():
        if len(ids) < 2:
            continue
        n = N[ids]
        m = (n @ n.T >= cos).astype(float) @ n
        out[ids] = m / np.linalg.norm(m, axis=1, keepdims=True)
    return out


def smooth_normals_radius(V, F, N, angle, radius):
    """per vertex: the mean of the normals of the triangles within radius whose normal is within angle of the
    vertex's own, weighted by area and falling off linearly with distance"""
    from scipy.spatial import cKDTree
    A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    cross = np.cross(B - A, C - A)
    area = 0.5 * np.linalg.norm(cross, axis=1)
    fn = N[F[:, 0]]  # the faces' own normal (each piece's vertices carry it)
    centre = (A + B + C) / 3
    cos = np.cos(np.radians(angle))
    out = N.copy()
    near = cKDTree(centre).query_ball_point(V, radius)
    for i, ids in enumerate(near):
        if not ids:
            continue
        ids = np.array(ids)
        w = area[ids] * (1 - np.linalg.norm(centre[ids] - V[i], axis=1) / radius)
        w = w * (fn[ids] @ N[i] >= cos)
        m = w @ fn[ids]
        if np.linalg.norm(m) > 1e-9:
            out[i] = m / np.linalg.norm(m)
    return out


def weight_2d(V, brushes, blend):
    """the second texture's weight on a grid over the ground: broad noise patches plus 1.1's own patches"""
    step = 16.0
    lo, hi = V[:, :2].min(0) - 64, V[:, :2].max(0) + 64
    X, Y = np.meshgrid(np.arange(lo[0], hi[0] + step, step), np.arange(lo[1], hi[1] + step, step))
    x = sum(w * fbm_field(X.shape, step, wl, 300 + k) for k, (wl, w) in enumerate(blend["noise"]))
    if blend.get("volumes"):
        inside = np.zeros(X.shape, bool)
        for b in brushes:
            if blend["volumes"] not in b.shaders:
                continue
            v = b.verts()
            inside |= (X >= v[:, 0].min()) & (X <= v[:, 0].max()) & (Y >= v[:, 1].min()) & (Y <= v[:, 1].max())
        vol = ndimage.gaussian_filter(inside.astype(float), blend["volume_blur"] / step)
        x += blend["volume_weight"] * vol
    if blend.get("bsp"):
        x += blend.get("bsp_weight", 1.0) * bsp_weight(blend, X, Y)
    return sample(x, X, Y, V)


def bsp_weight(blend, X, Y):
    """the second texture's weight as 1.1 drew it: the vertex alpha of blend["bsp_shader"]'s upward surfaces
    in 1.1's BSP, across their triangles (0 where it has none), softened over bsp_soft units"""
    from bspmodels import read_bsp, surfaces
    from terrain import rasterize
    tris = []
    for s, V, I in surfaces(read_bsp(blend["bsp"])):
        if s != blend["bsp_shader"] or not len(I):
            continue
        a = V["c"][:, 3][I] / 255.0
        a = 1 - a if blend.get("bsp_invert") else a
        up = V["n"][I][:, :, 2].mean(1) > 0.3
        tris.append(np.concatenate([V["p"][I][up][:, :, :2].astype(float), a[up][..., None]], 2))
    B = rasterize(np.concatenate(tris), X, Y)
    B = np.where(np.isnan(B), 0.0, B)
    return ndimage.gaussian_filter(B, blend.get("bsp_soft", 16) / (X[0, 1] - X[0, 0]), mode="nearest")


def main():
    cfg = json.load(open(sys.argv[1]))
    out = Path(cfg["out"])
    out.mkdir(parents=True, exist_ok=True)
    name = cfg.get("name", "ground")
    shaders = Shaders(cfg["paks"])
    text = Path(cfg["map"]).read_text()
    brushes = mapfile.world_brushes(text)
    mine = set(cfg["shaders"])
    blend = cfg["blend"]

    # what can cover a face: solid brushes with a seen shader (a blend shader is "unsuitable" for
    # buildings.py, but solid)
    def solid(b):
        seen = [s for s in b.shaders if not s.startswith(TOOL)]
        return seen and all(s in mine or shaders.suitable(s) for s in seen)
    occ = Occluders([b for b in brushes if solid(b)])

    by_shader = {}
    faces = 0
    for b in brushes:
        if not set(b.shaders) & mine:
            continue
        for i in seen_faces(b, occ, None):
            n, _, sh = b.faces[i]
            if sh not in mine or (n[2] < 0.05 and not cfg.get("all_faces")):
                continue
            by_shader.setdefault(sh, []).append((mapfile.face_polygon(b, i), n, b.tex[i], n, id(b)))
            faces += 1
    by_shader, cut = cut_coplanar(by_shader)

    V, F, N, UV = [], [], [], []
    for sh, polys in by_shader.items():
        w, h = shaders.size(sh)
        for poly, n, tex, _, _ in polys:
            vec = mapfile.texture_vecs(n, tex)
            for piece in grid_cells(poly, n, cfg["cell"]):
                base = len(V)
                V += list(piece)
                N += [n] * len(piece)
                if cfg.get("repeat"):
                    UV += [(p[0] / cfg["repeat"][0], p[1] / cfg["repeat"][1]) for p in piece]
                else:
                    UV += [((vec[0, :3] @ p + vec[0, 3]) / w, (vec[1, :3] @ p + vec[1, 3]) / h) for p in piece]
                F += [(base, base + k, base + k + 1) for k in range(1, len(piece) - 1)]
    V, F, N, UV = np.array(V), np.array(F), np.array(N), np.array(UV)
    if cfg.get("smooth_radius"):
        N = smooth_normals_radius(V, F, N, cfg.get("smooth", 40), cfg["smooth_radius"])
    else:
        N = smooth_normals(V, N, cfg.get("smooth", 40))

    if cfg.get("all_faces"):
        x = sum(w * value_noise(V, wl, 50 + k) for k, (wl, w) in enumerate(blend["noise"]))
    else:
        x = weight_2d(V, brushes, blend)
    alpha = 1 / (1 + np.exp(-(x - blend["bias"]) / blend["softness"]))

    tris = write_ply(out / f"{name}.ply", V, F, UV, alpha, N)
    area = sum(0.5 * np.linalg.norm(np.cross(V[b] - V[a], V[c] - V[a])) for a, b, c in F)
    report = {"faces": faces, "coplanar_cut": cut, "tris": tris, "area": round(float(area)),
              "blend_mean": round(float(alpha.mean()), 3)}
    (out / f"{name}.json").write_text(json.dumps({"report": report, "models": [{"model": f"{name}.ply"}]}, indent=1))
    print(json.dumps(report))


if __name__ == "__main__":
    main()
