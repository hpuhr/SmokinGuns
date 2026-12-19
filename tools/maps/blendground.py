"""Smooth ground for a map whose ground is hand-made brushwork with several blending shaders: brushes of
any shape whose upward faces carry 1.1's terrain blend shaders (two textures mixed by a vertex alpha that
q3map2 takes from q3map_alphaMod volume brushes), on several levels in places.

Run with Blender's Python (bpy, numpy, scipy):

    python blendground.py SETTINGS.json

SETTINGS.json (written by tools/maps/<map>/map.py):
    map          decompiled .map
    out          folder: ground_<n>.ply per shader (seen), ground_all.ply (all of it, for scatter.py),
                 ground_clip.obj (collision), terrain_fields.npz and blendground.json (report, models, brushes)
    shaders      {shader: texture repeat in units} of the ground's upward faces (q3map_tcGen ivector)
    alpha        {shader of an alphaMod volume: alpha it sets}
    ignore       regular expression of shaders of brushes that hold no ground in place (volumes, water)
    step, sigma, limit, limit_out, lock_blend, noise, noise_out   as terrain.py
    edge_step    the original faces' edges get a vertex at least every edge_step units
    tris, clip_tris   decimation targets on the height field, which choose the inner vertices
    clip_edge_step    edge_step of the collision mesh
    keep_under_ground (optional, default false) keep the brush of every ground face that another ground face
                 lies over (more than 16 units higher, overlapping by 4 square units or more) anywhere, not
                 only of faces more than a quarter under: the mesh is one triangulation in x, y, so where two
                 levels overlap only the upper is drawn, and a replaced lower face loses the part under it
                 (holes in the floor beside ledges)

How it works. Only the topmost ground faces are replaced: a face that lies under another ground face
(ground over a cave or an overhang) keeps its brush, and so does every face of that brush. The tops are
rasterised into a height field C, smoothed and given noise as terrain.py does (locked to the old height
where other brushes stand on the ground and along the edges of the replaced ground), which gives a
displacement D. The mesh is a constrained Delaunay triangulation of the replaced faces (their edges are
constraints, so each triangle has one shader and the outline is exactly 1.1's), with inner vertices where
the decimated height field has them. A vertex's height is its old face's exact height plus D: where D is 0
(at the edges and beside other brushes) the ground is exactly 1.1's, so it meets rocks and walls without
slits. The vertex alpha is 1.1's: q3map2 gave each old face's corners the alpha of the alphaMod volume
around them (the volumes are small boxes around chosen corners), linear across the face. Replaced brushes
whose other faces are all caulk are listed in `remove`; ones with other seen faces in `hide_tops` (their
top faces become unseen; the brush stays).
"""
import json, re, sys
from pathlib import Path
import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mapfile  # noqa: E402
from terrain import (TOOL, rasterize, footprint, soft_limit, fbm_field, grid_mesh, decimate, normals,  # noqa: E402
                     write_ply, write_obj, drop_degenerate, sample)


def max_raster(tris, X, Y):
    """the highest of the triangles (n, 3, 3) on the grid; NaN outside"""
    H = np.full(X.shape, np.nan)
    for t in tris:
        H = np.fmax(H, rasterize(t[None], X, Y))
    return H


def distinct(poly, tol=0.1):
    """the polygon without corners that repeat their predecessor (brush corners found more than once)"""
    out = []
    for p in poly:
        if not out or np.linalg.norm(p - out[-1]) > tol:
            out.append(p)
    while len(out) > 1 and np.linalg.norm(out[0] - out[-1]) <= tol:
        out.pop()
    return np.array(out)


def convex_overlap(p, q):
    """area and centre of the overlap of two convex polygons in x, y (Sutherland-Hodgman); the corners go
    through a convex hull first (a thin brush's face repeats corners, whose near-zero edges point anywhere)"""
    from scipy.spatial import ConvexHull, QhullError

    try:
        p, q = (r[:, :2][ConvexHull(r[:, :2]).vertices] for r in (p, q))  # counter-clockwise
    except (QhullError, ValueError):
        return 0.0, None
    out = list(p)
    for a, b in zip(q, np.roll(q, -1, 0)):
        if not out:
            break
        e, src, out = b - a, out, []
        side = [e[0] * (x[1] - a[1]) - e[1] * (x[0] - a[0]) for x in src]
        for k in range(len(src)):
            c, d, sc, sd = src[k], src[(k + 1) % len(src)], side[k], side[(k + 1) % len(src)]
            if sc >= 0:
                out.append(c)
            if (sc >= 0) != (sd >= 0):
                out.append(c + (d - c) * sc / (sc - sd))
    if len(out) < 3:
        return 0.0, None
    r = np.array(out)
    return abs(0.5 * (r[:, 0] * np.roll(r[:, 1], -1) - np.roll(r[:, 0], -1) * r[:, 1]).sum()), r.mean(0)


def under_ground(faces):
    """ids of the brushes with a ground face (brush, face index, polygon) that another ground face lies over
    (more than 16 units higher at the overlap's centre, overlapping by 4 square units or more)"""
    lo = np.array([p[:, :2].min(0) for _, _, p in faces])
    hi = np.array([p[:, :2].max(0) for _, _, p in faces])
    out = set()
    for k, (b, i, p) in enumerate(faces):
        if id(b) in out:
            continue
        n, d, _ = b.faces[i]
        near = np.where((lo[:, 0] < hi[k, 0]) & (hi[:, 0] > lo[k, 0]) & (lo[:, 1] < hi[k, 1]) &
                        (hi[:, 1] > lo[k, 1]))[0]
        for j in near:
            bj, ij, pj = faces[j]
            if bj is b:
                continue
            a, c = convex_overlap(p, pj)
            if a < 4:
                continue
            nj, dj, _ = bj.faces[ij]
            if (dj - np.dot(nj[:2], c)) / nj[2] > (d - np.dot(n[:2], c)) / n[2] + 16:
                out.add(id(b))
                break
    return out


def subdivided(poly, edge_step):
    """the polygon's corners with points every edge_step units along its edges"""
    out = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        n = max(1, int(np.ceil(np.linalg.norm(b[:2] - a[:2]) / edge_step)))
        out += [a + (b - a) * k / n for k in range(n)]
    return out


def triangulate(polys, inner, edge_step):
    """constrained Delaunay triangulation (x, y) of the polygons' union with the inner points; triangles
    with the index of the polygon they lie in"""
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    verts, faces = [], []
    for p in polys:
        q = subdivided(p, edge_step)
        idx = list(range(len(verts), len(verts) + len(q)))
        verts += [Vector((float(x[0]), float(x[1]))) for x in q]
        area = sum(q[i][0] * q[i - 1][1] - q[i - 1][0] * q[i][1] for i in range(len(q)))
        faces.append(idx if area < 0 else idx[::-1])  # counter-clockwise
    verts += [Vector((float(x), float(y))) for x, y in inner]
    v, _, f, _, _, _ = delaunay_2d_cdt(verts, [], faces, 1, 0.01, False)
    v = np.array([x[:] for x in v])
    tri = np.array([fc for fc in f if len(fc) == 3])
    # the polygons each triangle lies in, by its centre (Blender's own face ids came out wrong when the
    # edges were split coarsely)
    cell = 128.0
    index = {}
    for k, p in enumerate(polys):
        lo, hi = np.floor(p[:, :2].min(0) / cell).astype(int), np.floor(p[:, :2].max(0) / cell).astype(int)
        for i in range(lo[0], hi[0] + 1):
            for j in range(lo[1], hi[1] + 1):
                index.setdefault((i, j), []).append(k)
    own = []
    for t in tri:
        c = v[t].mean(0)
        o = []
        for k in index.get(tuple(np.floor(c / cell).astype(int)), []):
            q = polys[k][:, :2]
            e = np.roll(q, -1, 0) - q
            side = e[:, 0] * (c[1] - q[:, 1]) - e[:, 1] * (c[0] - q[:, 0])
            if (side >= -0.01).all() or (side <= 0.01).all():
                o.append(k)
        own.append(o)
    keep = [i for i, o in enumerate(own) if o]
    return v, tri[keep], [own[i] for i in keep]


def build(cfg):
    text = Path(cfg["map"]).read_text()
    brushes = mapfile.world_brushes(text)
    shaders = cfg["shaders"]
    ignore = re.compile(cfg["ignore"])
    step = cfg["step"]

    def tops(b):
        return [i for i, (n, _, s) in enumerate(b.faces) if s in shaders and n[2] > 0.05]

    ground = [b for b in brushes if tops(b)]
    faces = [(b, i, distinct(mapfile.face_polygon(b, i))) for b in ground for i in tops(b)]
    faces = [f for f in faces if len(f[2]) >= 3]
    tris = np.array([np.array([p[0], p[k], p[k + 1]]) for _, _, p in faces for k in range(1, len(p) - 1)])
    lo, hi = tris[:, :, :2].reshape(-1, 2).min(0) - step, tris[:, :, :2].reshape(-1, 2).max(0) + step
    xs = np.arange(lo[0], hi[0] + step, step)
    ys = np.arange(lo[1], hi[1] + step, step)
    X, Y = np.meshgrid(xs, ys)
    Ctop = max_raster(tris, X, Y)

    # topmost faces: three quarters of their grid points (or their centre) at the top of the ground
    lower = set()
    for b, i, p in faces:
        h = max_raster(np.array([[p[0], p[k], p[k + 1]] for k in range(1, len(p) - 1)]), X, Y)
        m = ~np.isnan(h)
        if m.sum() >= 4:
            under = (h[m] < Ctop[m] - 4).mean()
        else:
            c = p.mean(0)
            j, k = int(round((c[1] - Y[0, 0]) / step)), int(round((c[0] - X[0, 0]) / step))
            under = float(c[2] < Ctop[j, k] - 4)
        if under > 0.25:
            lower.add(id(b))
    if cfg.get("keep_under_ground"):
        lower |= under_ground(faces)
    kept = [b for b in ground if id(b) in lower]
    replaced = [b for b in ground if id(b) not in lower]
    remove, hide_tops = [], []
    for b in replaced:
        t = set(tops(b))
        other = {s for k, (_, _, s) in enumerate(b.faces) if k not in t and not s.startswith("common/")}
        (hide_tops if other else remove).append(b)
    polys = [p for b, i, p in faces if id(b) not in lower]
    pshader = [b.faces[i][2] for b, i, p in faces if id(b) not in lower]
    planes = np.array([[*b.faces[i][0], b.faces[i][1]] for b, i, p in faces if id(b) not in lower])
    C = max_raster(np.array([np.array([p[0], p[k], p[k + 1]]) for p in polys for k in range(1, len(p) - 1)]),
                   X, Y)
    region = ~np.isnan(C)
    Cf = C.copy()
    idx = ndimage.distance_transform_edt(~region, return_distances=False, return_indices=True)
    Cf = Cf[tuple(idx)]

    # locked: other brushes standing on the ground, and the replaced ground's edges
    lock = ~region
    clipped = np.zeros(X.shape, bool)
    buried = np.zeros(X.shape, bool)  # under a brush that reaches into the ground (a wall), not one on it
    rset = {id(b) for b in replaced}
    for b in brushes:
        if id(b) in rset:
            continue
        sh = set(b.shaders)
        is_clip = sh == {"common/clip"}
        seen = [s for s in sh if not s.startswith(TOOL)]
        if not is_clip and (not seen or all(ignore.search(s) for s in seen)):
            continue
        m, v = footprint(b, X, Y)
        if m is None or not m.any():
            continue
        if is_clip:
            clipped |= m & (v[:, 2].max() > Cf + 64)
            continue
        lock |= m & (v[:, 2].min() <= Cf + 16) & (v[:, 2].max() >= Cf - 16)
        buried |= m & (v[:, 2].min() < Cf - 4) & (v[:, 2].max() > Cf + 4)
    dist = ndimage.distance_transform_edt(~lock) * step
    w = np.clip((dist - 8) / cfg["lock_blend"], 0, 1)
    w = w * w * (3 - 2 * w)

    S = ndimage.gaussian_filter(Cf, cfg["sigma"] / step, mode="nearest")
    gy, gx = np.gradient(Cf, step)
    slope = np.clip(np.hypot(gx, gy) / 0.5, 0, 1)
    gentle = np.clip(ndimage.distance_transform_edt(clipped) * step / 160, 0, 1)
    gentle = gentle * gentle * (3 - 2 * gentle)
    N = np.zeros(X.shape)
    for k, (wl, a_flat, a_slope) in enumerate(cfg["noise"]):
        amp = (a_flat + (a_slope - a_flat) * slope) * (1 + (cfg["noise_out"] - 1) * gentle)
        N += amp * fbm_field(X.shape, step, wl, 1000 + k)
    lim = cfg["limit"] + (cfg["limit_out"] - cfg["limit"]) * gentle
    D = w * soft_limit(S - Cf + N, lim)
    H = Cf + D
    walk = region & ~clipped & (w > 0)
    report = {
        "ground_brushes": len(ground), "replaced": len(replaced), "kept_lower": len(kept),
        "removed": len(remove), "tops_hidden": len(hide_tops), "faces": len(polys), "grid": list(X.shape),
        "change_walkable_max": float(np.abs(D)[walk].max()) if walk.any() else 0,
        "change_walkable_p95": float(np.percentile(np.abs(D)[walk], 95)) if walk.any() else 0,
        "change_clipped_max": float(np.abs(D)[clipped & region].max()) if (clipped & region).any() else 0,
        "locked_share": float((lock & region).sum() / region.sum()),
    }
    return dict(X=X, Y=Y, C=C, Cf=Cf, H=H, D=D, region=region, lock=lock, clipped=clipped, buried=buried,
                polys=polys, pshader=pshader, planes=planes, remove=remove, hide_tops=hide_tops, report=report)


def edge_distance(polys, X, Y):
    """distance (units) of each grid point from the nearest edge of the polygons"""
    step = X[0, 1] - X[0, 0]
    m = np.zeros(X.shape, bool)
    for p in polys:
        for a, b in zip(p, np.roll(p, -1, 0)):
            n = max(2, int(np.linalg.norm(b[:2] - a[:2]) / (step / 4)))
            q = a[:2] + np.outer(np.linspace(0, 1, n), b[:2] - a[:2])
            i = np.clip(np.round((q[:, 0] - X[0, 0]) / step).astype(int), 0, X.shape[1] - 1)
            j = np.clip(np.round((q[:, 1] - Y[0, 0]) / step).astype(int), 0, X.shape[0] - 1)
            m[j, i] = True
    return ndimage.distance_transform_edt(~m) * step


def mesh(g, target, edge_step, near):
    """the ground mesh: (v (n, 3), f, face index of each triangle, old height of each vertex, the face each
    vertex was made for)"""
    X, Y, H, region = g["X"], g["Y"], g["H"], g["region"]
    v, f = grid_mesh(X, Y, H)
    keep = region.reshape(-1)
    f = f[keep[f].all(1)]
    used = np.unique(f)
    remap = np.full(len(v), -1)
    remap[used] = np.arange(len(used))
    v, f = decimate(v[used], remap[f], target, "ground")
    # inner vertices: those of the decimated height field, not too near an old edge (slivers)
    i = np.clip(np.round((v[:, 0] - X[0, 0]) / (X[0, 1] - X[0, 0])).astype(int), 0, X.shape[1] - 1)
    j = np.clip(np.round((v[:, 1] - Y[0, 0]) / (Y[1, 0] - Y[0, 0])).astype(int), 0, X.shape[0] - 1)
    inner = v[(near[j, i] > 0.6 * edge_step) & region[j, i], :2]
    v2, tri, origs = triangulate(g["polys"], inner, edge_step)
    # each triangle lies in one old face (the highest where faces overlap); its corners take that face's
    # exact height, so steps between faces stay steps, and a vertex is shared where the heights agree
    P = g["planes"]
    height = lambda k, xy: (P[k, 3] - P[k, 0] * xy[..., 0] - P[k, 1] * xy[..., 1]) / P[k, 2]
    own, corners = [], []
    for t, o in zip(tri, origs):
        c = v2[t].mean(0)
        k = max(o, key=lambda q: height(q, c))
        own.append(k)
        corners.append(height(k, v2[t]))
    key, z0, idx = {}, [], []
    for t, zs, k in zip(tri, corners, own):
        row = []
        for q, z in zip(t, zs):
            kk = (int(q), round(float(z), 2))
            if kk not in key:
                key[kk] = len(z0)
                z0.append((int(q), float(z), k))
            row.append(key[kk])
        idx.append(row)
    src = np.array([q for q, _, _ in z0])
    vface = np.array([k for _, _, k in z0])
    z0 = np.array([z for _, z, _ in z0])
    tri = np.array(idx)
    V = np.c_[v2[src], z0 + sample(g["D"], X, Y, v2[src])]
    # counter-clockwise seen from above
    up = np.cross(V[tri[:, 1]] - V[tri[:, 0]], V[tri[:, 2]] - V[tri[:, 0]])[:, 2] > 0
    tri[~up] = tri[~up][:, ::-1]
    return V, tri, np.array(own), z0, vface


def main():
    cfg = json.load(open(sys.argv[1]))
    out = Path(cfg["out"])
    out.mkdir(parents=True, exist_ok=True)
    g = build(cfg)
    report = g["report"]
    X, Y = g["X"], g["Y"]
    H = np.where(g["region"], g["H"], np.nan)
    # C, the old ground, only where brushes can stand on it: what stands inside a wall that reaches into the
    # ground (a door or window frame in a house wall) is not on the ground, and terrain.sink_grounded must not
    # lower it: lowering the bottom of a mitred frame piece pushes its slanted ends out into a wedge
    C = np.where(g["buried"], np.nan, g["C"])
    np.savez_compressed(out / "terrain_fields.npz", X=X, Y=Y, H=H, C=C, lock=g["lock"],
                        clipped=g["clipped"])
    near = edge_distance(g["polys"], X, Y)

    # alphaMod volumes: the alpha of the last one around a point, else 1 (q3map2's default)
    text = Path(cfg["map"]).read_text()
    vols = []
    for b in mapfile.world_brushes(text):
        a = [s for s in b.shaders if s in cfg["alpha"]]
        if a:
            vols.append((np.array([f[0] for f in b.faces]), np.array([f[1] for f in b.faces]), cfg["alpha"][a[0]]))

    def alpha(p):
        val = 1.0
        for n, d, s in vols:
            if (n @ p - d <= 0.01).all():
                val = s
        return val

    V, F, own, z0, vface = mesh(g, cfg["tris"], cfg["edge_step"], near)
    nrm = normals(V, F)
    # 1.1's vertex alpha: the volumes' at the old faces' corners (the volumes are small boxes around chosen
    # corners), linear across each triangle of the face's fan, as q3map2 gave it to the brush faces
    corner_alpha = [np.array([alpha(c) for c in p]) for p in g["polys"]]

    def alpha_in(k, xy):
        p, a = g["polys"][k], corner_alpha[k]
        best = None
        for i in range(1, len(p) - 1):
            (ax, ay), (bx, by), (cx, cy) = p[0, :2], p[i, :2], p[i + 1, :2]
            det = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(det) < 1e-9:
                continue
            l1 = ((by - cy) * (xy[0] - cx) + (cx - bx) * (xy[1] - cy)) / det
            l2 = ((cy - ay) * (xy[0] - cx) + (ax - cx) * (xy[1] - cy)) / det
            lam = np.array([l1, l2, 1 - l1 - l2])
            if best is None or lam.min() > best[0]:
                best = (lam.min(), lam @ a[[0, i, i + 1]])
        return float(np.clip(best[1], 0, 1))
    A = np.array([alpha_in(k, p) for k, p in zip(vface, V)])
    shader_of = np.array(g["pshader"])[own]
    models, report["tris"] = [], {}
    for k, sh in enumerate(sorted(set(shader_of))):
        sel = F[shader_of == sh]
        used = np.unique(sel)
        remap = np.full(len(V), -1)
        remap[used] = np.arange(len(used))
        v, n, a = V[used], nrm[used], A[used]
        rep = cfg["shaders"][sh]
        uv = np.stack([v[:, 0] / rep, v[:, 1] / rep], 1)  # q3map_tcGen ivector ( rep 0 0 ) ( 0 rep 0 )
        name = f"ground_{k}.ply"
        report["tris"][sh] = write_ply(out / name, v, remap[sel], uv, a, n)
        models.append({"model": name, "shader": sh})
    write_ply(out / "ground_all.ply", V, F, V[:, :2] / 128, A, nrm)
    report["tris_total"] = sum(report["tris"].values())
    report["mesh_change_max"] = float(np.abs(V[:, 2] - z0).max())

    Vc, Fc, _, _, _ = mesh(g, cfg["clip_tris"], cfg["clip_edge_step"], near)
    # q3map2 can't autoclip slivers (less than half a unit high): leave them out, the neighbours' brushes
    # close the gap
    e = [np.linalg.norm(Vc[Fc[:, (i + 1) % 3]] - Vc[Fc[:, i]], axis=1) for i in range(3)]
    area2 = np.linalg.norm(np.cross(Vc[Fc[:, 1]] - Vc[Fc[:, 0]], Vc[Fc[:, 2]] - Vc[Fc[:, 0]]), axis=1)
    Fc = Fc[area2 / np.max(e, axis=0) >= 0.5]
    Vc, Fc = drop_degenerate(Vc, Fc)
    report["clip_tris"] = write_obj(out / "ground_clip.obj", Vc, Fc, "clip")
    # how far the collision lies from the seen surface
    Hc, Hv = np.full(X.shape, np.nan), np.full(X.shape, np.nan)
    for t in Vc[Fc]:
        Hc = np.fmax(Hc, rasterize(t[None], X, Y))
    for t in V[F]:
        Hv = np.fmax(Hv, rasterize(t[None], X, Y))
    ok = ~np.isnan(Hc) & ~np.isnan(Hv) & ~g["clipped"]
    d = np.abs(Hc - Hv)[ok]
    report["clip_vs_seen_walkable_max"] = float(d.max())
    report["clip_vs_seen_walkable_p99"] = float(np.percentile(d, 99))
    (out / "blendground.json").write_text(json.dumps({
        "report": report, "models": models,
        "remove": [list(b.span) for b in g["remove"]], "hide_tops": [list(b.span) for b in g["hide_tops"]],
    }, indent=1))
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
