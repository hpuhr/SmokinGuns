"""Smooth terrain for a map whose ground is a height field of triangular prism brushes (GenSurf style).

Run with Blender's Python (bpy, numpy, scipy):

    python terrain.py SETTINGS.json

SETTINGS.json (written by tools/maps/<map>/map.py):
    map          decompiled .map
    out          folder for terrain.obj or .ply (seen), terrain_clip.obj (collision) and terrain.json (report)
    shader       top shader of the prisms, e.g. sg_sand/sand_desert2
    texsize      [w, h] of its image in texels (1 texel = 1 unit at scale 1)
    step         grid of the height field (units)
    sigma        smoothing radius (units)
    limit        largest change where players walk, limit_out in clipped (unreachable) parts
    noise        [[wavelength, amplitude on flat ground, amplitude on slopes], ...]
    noise_out    factor on the noise in clipped parts
    blend        optional: write terrain.ply with a vertex alpha, the weight of a second ground texture
                 for a blending shader: {"noise": [[wavelength, weight], ...], "slope": weight at a
                 30% slope, "outside": weight in the clipped parts, "bias", "softness",
                 "max_edge", "tol": longer edges are split where the weight along them is not linear
                 within tol, so it has vertices to vary on}; with "volumes" ({shader: weight}) 1.1's
                 alphaMod volume brushes paint the weight on the old ground's corners as in 1.1
                 ("volume_default" outside them, softened over "volume_soft" units) and the noise frays
                 its edges ("volume_weight", see blend_field); with "bsp" ("PAK.pk3:maps/x.bsp" or a
                 file) the weight is instead the vertex alpha 1.1's compile gave the shader's surfaces
                 there ("bsp_invert": 1 - alpha, for alphaGen oneminusvertex)
    tris, clip_tris   triangle budgets of the visual and the collision mesh
    brushes      optional "any": the terrain is every brush with an upward face of the shader and only
                 tool shaders besides (is_ground), not only prisms; the highest top counts where they overlap
    trim         optional: the mesh ends at the terrain brushes' footprint, diving trim units below it
                 (for terrain that does not fill its bounding box: ground between hills, hills around a town);
                 holes in the footprint (a shaft, a cellar under a house) are cut out exactly
    axial        optional: each triangle takes Quake's brush projection along the axis nearest its normal
                 (texsize units per repeat), as 1.1's brushes had, instead of one projection along z that
                 stretches the texture on steep slopes (hand-made hills); see axial()

Where a brush that is not terrain stands on the ground (buildings, fences, walls, the sky box) the
ground keeps its height, blending into the new shape over lock_blend units, so nothing floats or sinks.
"""
import json, sys
from pathlib import Path
import numpy as np
from scipy import ndimage
from scipy.spatial import ConvexHull

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mapfile  # noqa: E402

TOOL = ("common/clip", "common/botclip", "common/hint", "common/skip", "common/clusterportal",
        "common/nodraw", "common/slick", "common/ladder", "common/trigger")


def is_prism(b, shader):
    return len(b.faces) == 5 and any(s == shader and n[2] > 0.05 for n, _, s in b.faces)


def is_ground(b, shader, any_brush=False):
    """a terrain brush: a GenSurf prism; with any_brush any brush with an upward face of the shader whose
    other faces have the shader or a tool shader (caulk): quads and hand-made pieces of the same ground"""
    if not any_brush:
        return is_prism(b, shader)
    return any(s == shader and n[2] > 0.05 for n, _, s in b.faces) and \
        all(s == shader or s.startswith("common/") for s in b.shaders)


def ground_tops(b, shader):
    """the upward faces of the shader as triangles (fans)"""
    tris = []
    for i, (n, _, s) in enumerate(b.faces):
        if s == shader and n[2] > 0.05:
            p = mapfile.face_polygon(b, i)
            tris += [[p[0], p[k], p[k + 1]] for k in range(1, len(p) - 1)]
    return tris


def rasterize(tris, X, Y, top=False):
    """heights of the triangles (n, 3, 3) on the grid X, Y; NaN outside (top: the highest where they
    overlap, else the last)"""
    H = np.full(X.shape, np.nan)
    x0, y0, step = X[0, 0], Y[0, 0], X[0, 1] - X[0, 0]
    sy = Y[1, 0] - Y[0, 0]
    for t in tris:
        lo = np.floor((t[:, :2].min(0) - [x0, y0]) / [step, sy]).astype(int)
        hi = np.ceil((t[:, :2].max(0) - [x0, y0]) / [step, sy]).astype(int) + 1
        lo = np.maximum(lo, 0)
        hi = np.minimum(hi, [X.shape[1], X.shape[0]])
        if (hi <= lo).any():
            continue
        px, py = X[lo[1]:hi[1], lo[0]:hi[0]], Y[lo[1]:hi[1], lo[0]:hi[0]]
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = t
        det = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(det) < 1e-9:
            continue
        l1 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / det
        l2 = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / det
        l3 = 1 - l1 - l2
        inside = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
        sub = H[lo[1]:hi[1], lo[0]:hi[0]]
        z = (l1 * az + l2 * bz + l3 * cz)[inside]
        sub[inside] = np.fmax(sub[inside], z) if top else z
    return H


def footprint(b, X, Y):
    v = b.verts()
    if len(v) < 3:
        return None, v
    xy = v[:, :2]
    try:
        hull = ConvexHull(xy)
    except Exception:
        return None, v
    m = np.ones(X.shape, bool)
    for a, c, off in hull.equations:  # a x + c y + off <= 0 inside
        m &= a * X + c * Y + off <= 1e-6
    return m, v


def sink_grounded(brushes, fields, depth=16, tol=3):
    """{span: brush text} of the brushes that stood on the old ground (their lowest corners within tol of
    its height), with every downward face lowered by depth: the new ground is smoothed and decimated and
    can dip below a crate's corner, leaving a slit of light under it. The extra brush lies under the
    ground, where the terrain's collision is solid anyway. Slightly tilted bottoms are lowered too."""
    X, Y, C = fields["X"], fields["Y"], fields["C"]
    step = X[0, 1] - X[0, 0]
    out = {}
    for b in brushes:
        # flat and slightly tilted bottoms only: lowering a slanted face (a wheel's rim) also pushes it
        # outwards, out of the ground
        down = {k for k, (n, _, _) in enumerate(b.faces) if n[2] < -0.95}
        v = b.verts()
        if not down or not len(v):
            continue
        bot = v[v[:, 2] < v[:, 2].min() + 4]
        i = np.clip(np.round((bot[:, 0] - X[0, 0]) / step), 0, X.shape[1] - 1).astype(int)
        j = np.clip(np.round((bot[:, 1] - Y[0, 0]) / step), 0, X.shape[0] - 1).astype(int)
        # written so that NaN (no ground known there) counts as off the ground
        if not np.median(np.abs(C[j, i] - bot[:, 2])) <= tol:
            continue
        k = 0

        def lower(m):
            nonlocal k
            k += 1
            if k - 1 not in down:
                return m.group(0)
            g = [float(x) for x in m.groups()[:9]]
            pts = " ".join(f"( {g[3*q]:g} {g[3*q+1]:g} {g[3*q+2] - depth:g} )" for q in range(3))
            return pts + m.group(0)[m.group(0).index(")", m.group(0).rindex("(")) + 1:]
        out[b.span] = mapfile.FACE.sub(lower, b.text)
    return out


def soft_limit(x, lim, k=0.6):
    """x where |x| < k * lim, easing smoothly towards (never past) lim beyond: a hard clip would bend the
    ground sharply along the contour where the change reaches the limit"""
    a, knee = np.abs(x), k * lim
    eased = knee + (1 - k) * lim * np.tanh((a - knee) / ((1 - k) * lim))
    return np.sign(x) * np.where(a < knee, a, eased)


def fbm_field(shape, step, wavelength, seed):
    """band-limited noise of unit standard deviation and the given wavelength"""
    rng = np.random.default_rng(seed)
    n = ndimage.gaussian_filter(rng.standard_normal(shape), wavelength / step / 4, mode="wrap")
    return n / (n.std() + 1e-12)


def build(cfg):
    text = Path(cfg["map"]).read_text()
    shader = cfg["shader"]
    brushes = mapfile.world_brushes(text)
    any_brush = cfg.get("brushes") == "any"
    prisms = [b for b in brushes if is_ground(b, shader, any_brush)]
    others = [b for b in brushes if not is_ground(b, shader, any_brush)]
    # entity brushes (func_breakable ...) stand on the ground too
    ent_text = text[text.find("// entity 1"):] if "// entity 1" in text else ""
    others += [mapfile.Brush(m.group(0), None) for m in mapfile.BRUSH.finditer(ent_text)]

    tris = []
    for b in prisms:
        if any_brush:
            tris += ground_tops(b, shader)
            continue
        i = next(i for i, (n, _, s) in enumerate(b.faces) if s == shader and n[2] > 0.05)
        fv = b.face_verts(i)
        assert len(fv) == 3, f"prism top with {len(fv)} corners"
        tris.append(fv)
    tris = np.array(tris)
    lo, hi = tris[:, :, :2].reshape(-1, 2).min(0), tris[:, :, :2].reshape(-1, 2).max(0)
    step = cfg["step"]
    # the grid ends exactly on the terrain's edges, so the mesh meets the walls around the map
    xs = np.linspace(lo[0], hi[0], int(np.ceil((hi[0] - lo[0]) / step)) + 1)
    ys = np.linspace(lo[1], hi[1], int(np.ceil((hi[1] - lo[1]) / step)) + 1)
    X, Y = np.meshgrid(xs, ys)
    C = rasterize(tris, X, Y, top=any_brush)
    inside = ~np.isnan(C)  # the terrain brushes' footprint
    if np.isnan(C).any():
        idx = ndimage.distance_transform_edt(np.isnan(C), return_distances=False, return_indices=True)
        C = C[tuple(idx)]

    # where other brushes rest on the ground, and the clipped (unreachable) parts
    lock = np.zeros(X.shape, bool)
    clipped = np.zeros(X.shape, bool)
    volumes = set((cfg.get("blend") or {}).get("volumes", ()))  # alphaMod volumes stand on nothing
    for b in others:
        sh = set(b.shaders)
        is_clip = sh == {"common/clip"}
        if not is_clip and all(s.startswith(TOOL) for s in sh) or sh & volumes:
            continue
        m, v = footprint(b, X, Y)
        if m is None or not m.any():
            continue
        if is_clip:
            # a clip brush covering the ground up high: players can't stand there
            clipped |= m & (v[:, 2].max() > C + 64)
            continue
        lock |= m & (v[:, 2].min() <= C + 16) & (v[:, 2].max() >= C - 16)
    dist = ndimage.distance_transform_edt(~lock) * step
    blend = cfg.get("lock_blend", 96)
    w = np.clip((dist - 8) / blend, 0, 1)
    w = w * w * (3 - 2 * w)

    # smooth shape: the facets' creases go, the big forms stay
    S = ndimage.gaussian_filter(C, cfg["sigma"] / step, mode="nearest")
    gy, gx = np.gradient(C, step)
    slope = np.clip(np.hypot(gx, gy) / 0.5, 0, 1)  # 0 flat .. 1 at 1:2 and steeper
    # 0 where players walk, rising to 1 over 160 units into the clipped parts
    gentle = np.clip(ndimage.distance_transform_edt(clipped) * step / 160, 0, 1)
    gentle = gentle * gentle * (3 - 2 * gentle)
    N = np.zeros(X.shape)
    for k, (wl, a_flat, a_slope) in enumerate(cfg["noise"]):
        amp = a_flat + (a_slope - a_flat) * slope
        amp *= 1 + (cfg["noise_out"] - 1) * gentle
        N += amp * fbm_field(X.shape, step, wl, 1000 + k)
    lim = cfg["limit"] + (cfg["limit_out"] - cfg["limit"]) * gentle
    H = C + w * soft_limit(S - C + N, lim)
    if cfg.get("trim"):
        # beyond the terrain brushes (under hills, other ground) the mesh dives by trim units and is cut
        # away (keep_near), so it meets what stands next to it from below; holes in it are cut (cut_holes)
        holes = ndimage.binary_fill_holes(inside) & ~inside
        H = np.where(ndimage.binary_dilation(inside) | holes, H, C - cfg["trim"])

    walk = ~clipped & (w > 0) & (inside if cfg.get("trim") else True)
    report = {
        "prisms": len(prisms), "grid": list(X.shape),
        "change_walkable_max": float(np.abs(H - C)[walk].max()) if walk.any() else 0,
        "change_walkable_p95": float(np.percentile(np.abs(H - C)[walk], 95)) if walk.any() else 0,
        "change_clipped_max": float(np.abs(H - C)[clipped].max()) if clipped.any() else 0,
        "locked_share": float(lock.mean()), "clipped_share": float(clipped.mean()),
    }
    build.inside, build.tris = inside, tris
    return X, Y, H, C, lock, clipped, report


def keep_near(v, f, inside, X, Y):
    """the triangles with a vertex on or next to the terrain brushes' footprint (trim)"""
    near = sample(ndimage.binary_dilation(inside).astype(float), X, Y, v) > 0.5
    return f[near[f].any(1)]


def hole_test(tris, X, Y, inside):
    """(is_hole, segments) for the holes in the footprint (trim): is_hole(p) is true for points (n, 2+) on
    none of the ground's tops (tris) inside a hole; segments [(p, q)] are the tops' edges along the holes"""
    region = ndimage.binary_dilation(ndimage.binary_fill_holes(inside) & ~inside, iterations=2)
    t = tris[:, :, :2]
    t = t[np.abs(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])) > 1e-3]

    def is_hole(p):
        p = np.asarray(p)[:, :2]
        out = sample(region.astype(float), X, Y, p) > 0.5
        idx = np.flatnonzero(out)
        for i in range(0, len(idx), 1024):
            k = idx[i:i + 1024]
            q = p[k][:, None]
            d = [(b[None, :, 0] - a[None, :, 0]) * (q[..., 1] - a[None, :, 1]) -
                 (b[None, :, 1] - a[None, :, 1]) * (q[..., 0] - a[None, :, 0])
                 for a, b in ((t[:, 0], t[:, 1]), (t[:, 1], t[:, 2]), (t[:, 2], t[:, 0]))]
            on = (((d[0] >= -1e-6) & (d[1] >= -1e-6) & (d[2] >= -1e-6)) |
                  ((d[0] <= 1e-6) & (d[1] <= 1e-6) & (d[2] <= 1e-6))).any(1)
            out[k[on]] = False
        return out

    a, b = t.reshape(-1, 2), np.roll(t, -1, 1).reshape(-1, 2)
    near = sample(region.astype(float), X, Y, (a + b) / 2) > 0
    a, b = a[near], b[near]
    d = b - a
    n = np.stack([-d[:, 1], d[:, 0]], 1) / (np.linalg.norm(d, axis=1, keepdims=True) + 1e-9)
    s = np.linspace(0.05, 0.95, 10)[None, :, None]
    mid = (a[:, None] + s * d[:, None]).reshape(-1, 2)
    off = np.repeat(n, 10, 0) * 0.5
    edge = (is_hole(mid + off) != is_hole(mid - off)).reshape(-1, 10).any(1)
    return is_hole, list(zip(a[edge], b[edge]))


def overlaps(face, lo, hi):
    xs, ys = [u.co.x for u in face.verts], [u.co.y for u in face.verts]
    return max(xs) >= lo[0] and min(xs) <= hi[0] and max(ys) >= lo[1] and min(ys) <= hi[1]


def cut_holes(v, f, test):
    """the mesh, split along the holes' edges (hole_test) and without the parts inside them"""
    import bmesh
    is_hole, segs = test
    bm = bmesh.new()
    bv = [bm.verts.new(p) for p in v]
    for tri in f:
        try:
            bm.faces.new([bv[i] for i in tri])
        except ValueError:  # a duplicate face
            pass
    for p, q in segs:
        lo, hi = np.minimum(p, q) - 0.5, np.maximum(p, q) + 0.5
        faces = [fc for fc in bm.faces if overlaps(fc, lo, hi)]
        if not faces:
            continue
        geom = list({x for fc in faces for x in (*fc.verts, *fc.edges)}) + faces
        nrm = (float(q[1] - p[1]), float(p[0] - q[0]), 0)
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-4, plane_co=(*map(float, p), 0), plane_no=nrm)
    # cuts close to a corner leave slivers that q3map2 can neither light nor clip
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=0.5)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    cen = np.array([fc.calc_center_median()[:] for fc in bm.faces])
    gone = is_hole(cen)
    bmesh.ops.delete(bm, geom=[fc for fc, g in zip(bm.faces[:], gone) if g], context="FACES")
    bm.verts.index_update()
    v = np.array([u.co[:] for u in bm.verts])
    f = np.array([[u.index for u in fc.verts] for fc in bm.faces])
    bm.free()
    return v, f


def volume_field(text, X, Y, cfg, tris):
    """the second texture's weight painted by 1.1's alphaMod volumes, as 1.1 drew it: each corner of the
    old ground's triangles (tris) takes the weight of the volume brush around it (the shaders in
    cfg["volumes"], {shader: weight}; the later brush winning as in q3map2; cfg["volume_default"] in
    none), and the weight runs linearly across the triangles; softened over volume_soft units"""
    default = float(cfg.get("volume_default", 0))
    vols = []
    for b in mapfile.world_brushes(text):
        w = next((cfg["volumes"][s] for s in b.shaders if s in cfg["volumes"]), None)
        if w is not None:
            vols.append((np.array([n for n, _, _ in b.faces]), np.array([d for _, d, _ in b.faces]), w))
    pts = tris.reshape(-1, 3)
    wt = np.full(len(pts), default)
    for n, d, w in vols:
        wt[(pts @ n.T <= d + 0.1).all(1)] = w
    B = rasterize(np.concatenate([tris[:, :, :2], wt.reshape(-1, 3, 1)], 2), X, Y)
    B = np.where(np.isnan(B), default, B)
    return ndimage.gaussian_filter(B, cfg.get("volume_soft", 16) / (X[0, 1] - X[0, 0]), mode="nearest")


def bsp_field(shader, X, Y, cfg):
    """the second texture's weight as 1.1 drew it: the vertex alpha of the shader's upward surfaces in
    1.1's BSP (cfg["bsp"]), across their triangles; cfg["volume_default"] where it has none; softened
    over volume_soft units"""
    from bspmodels import read_bsp, surfaces
    tris = []
    for s, V, I in surfaces(read_bsp(cfg["bsp"])):
        if s != "textures/" + shader or not len(I):
            continue
        p = V["p"][I].astype(float)
        a = V["c"][:, 3][I] / 255.0
        a = 1 - a if cfg.get("bsp_invert") else a
        up = V["n"][I][:, :, 2].mean(1) > 0.3
        tris.append(np.concatenate([p[up][:, :, :2], a[up][..., None]], 2))
    default = float(cfg.get("volume_default", 0))
    B = rasterize(np.concatenate(tris), X, Y)
    B = np.where(np.isnan(B), default, B)
    return ndimage.gaussian_filter(B, cfg.get("volume_soft", 16) / (X[0, 1] - X[0, 0]), mode="nearest")


def grid_mesh(X, Y, H):
    ny, nx = H.shape
    verts = np.stack([X, Y, H], -1).reshape(-1, 3)
    i = np.arange(ny * nx).reshape(ny, nx)
    a, b, c, d = i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]
    # alternate the diagonal for an even look
    flip = ((np.arange(ny - 1)[:, None] + np.arange(nx - 1)[None]) % 2).astype(bool)
    t1 = np.where(flip[..., None], np.stack([a, b, c], -1), np.stack([a, b, d], -1))
    t2 = np.where(flip[..., None], np.stack([a, c, d], -1), np.stack([b, c, d], -1))
    return verts, np.concatenate([t1.reshape(-1, 3), t2.reshape(-1, 3)])


def decimate(verts, faces, target, name):
    import bpy
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts.tolist(), [], faces.tolist())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    mod = ob.modifiers.new("dec", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = min(1.0, target / len(faces))
    mod.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    m = ev.to_mesh()
    m.calc_loop_triangles()
    v = np.array([vv.co[:] for vv in m.vertices])
    f = np.array([t.vertices[:] for t in m.loop_triangles])
    ev.to_mesh_clear()
    return v, f


def limit_edges(v, f, max_edge, H, X, Y, field, tol):
    """split edges longer than max_edge (and their triangles) where field, interpolated linearly along
    the edge, would miss its value at the middle or quarters by more than tol: large flat triangles
    that the decimation left get vertices for a vertex-alpha blend to vary on, only where it varies.
    New vertices take the height field's height."""
    import bmesh
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in v]
    for a, b, c in f:
        bm.faces.new((vs[a], vs[b], vs[c]))
    for _ in range(12):
        long = [e for e in bm.edges if e.calc_length() > max_edge]
        if long:
            a = np.array([e.verts[0].co[:] for e in long])
            b = np.array([e.verts[1].co[:] for e in long])
            fa, fb = sample(field, X, Y, a), sample(field, X, Y, b)
            miss = np.max([np.abs(sample(field, X, Y, a + t * (b - a)) - (fa + t * (fb - fa)))
                           for t in (0.25, 0.5, 0.75)], axis=0)
            long = [e for e, m in zip(long, miss) if m > tol]
        if not long:
            break
        bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=False)
        bmesh.ops.triangulate(bm, faces=[fc for fc in bm.faces if len(fc.verts) > 3])
    bm.verts.ensure_lookup_table()
    nv = np.array([p.co[:] for p in bm.verts])
    nf = np.array([[p.index for p in fc.verts] for fc in bm.faces])
    bm.free()
    new = np.arange(len(nv)) >= len(v)
    nv[new, 2] = sample(H, X, Y, nv[new])
    return nv, nf


def normals(v, f):
    n = np.zeros_like(v)
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    for k in range(3):
        np.add.at(n, f[:, k], fn)
    length = np.linalg.norm(n, axis=1, keepdims=True)
    n = np.where(length > 1e-9, n / np.maximum(length, 1e-9), [0.0, 0.0, 1.0])  # unused vertices: up
    return n


def axial(v, f, texsize):
    """Quake's brush texture projection per triangle, along the axis nearest its normal, z first on ties as
    q3map2 does (z: s = x, t = -y; x: s = y, t = -z; y: s = x, t = -z), texsize units per repeat. A vertex
    is split where triangles of different axes meet; the split copies keep the unsplit mesh's normal, so
    only the texture has a seam there, as on 1.1's brushes. Returns (v, f, uv, n)."""
    n = normals(v, f)
    fn = np.abs(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]))
    ax = np.argmax(fn[:, [2, 0, 1]], axis=1)  # 0 z, 1 x, 2 y
    key = f * 3 + ax[:, None]
    uniq, inv = np.unique(key.reshape(-1), return_inverse=True)
    src, axis = uniq // 3, uniq % 3
    p = v[src]
    s = np.where(axis == 1, p[:, 1], p[:, 0])
    t = np.where(axis == 0, -p[:, 1], -p[:, 2])
    uv = np.stack([s / texsize[0], t / texsize[1]], 1)
    return p, inv.reshape(-1, 3), uv, n[src]


def drop_degenerate(v, f, min_area=0.01):
    """without triangles of (almost) no area and the vertices no triangle uses (assimp refuses their
    zero normals)"""
    area = 0.5 * np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1)
    f = f[area >= min_area]
    used = np.unique(f)
    remap = np.full(len(v), -1)
    remap[used] = np.arange(len(used))
    return v[used], remap[f]


def face_up(v, f):
    """faces turned counter-clockwise seen from above"""
    down = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])[:, 2] < 0
    f = f.copy()
    f[down] = f[down][:, ::-1]
    return f


def write_obj(path, v, f, material, uv=None, n=None):
    """v, f in Quake units (z up), faces wound counter-clockwise seen from their front; uv per vertex in
    Quake's s, t; n per vertex (default: smooth normals from the faces).

    q3map2 reads OBJ as y up: OBJ (x, y, z) becomes Quake (x, -z, y), a texture's v becomes 1 - t, and
    the face order is reversed, which turns counter-clockwise into Quake 3's front-face winding."""
    n = normals(v, f) if n is None else n
    to_obj = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1)
    ov, on = to_obj(v), to_obj(n)
    Path(path).with_suffix(".mtl").write_text(f"newmtl {material}\nKd 1 1 1\n")
    with open(path, "w") as o:
        o.write(f"# generated by tools/maps\nmtllib {Path(path).with_suffix('.mtl').name}\n")
        o.write(f"o {Path(path).stem}\nusemtl {material}\n")
        o.write("".join(f"v {a:.3f} {b:.3f} {c:.3f}\n" for a, b, c in ov))
        if uv is not None:
            o.write("".join(f"vt {s:.5f} {1 - t:.5f}\n" for s, t in uv))
        o.write("".join(f"vn {a:.4f} {b:.4f} {c:.4f}\n" for a, b, c in on))
        if uv is not None:
            o.write("".join(f"f {a+1}/{a+1}/{a+1} {b+1}/{b+1}/{b+1} {c+1}/{c+1}/{c+1}\n" for a, b, c in f))
        else:
            o.write("".join(f"f {a+1}//{a+1} {b+1}//{b+1} {c+1}//{c+1}\n" for a, b, c in f))
    return len(f)


def write_ply(path, v, f, uv, alpha, n=None):
    """like write_obj, with a vertex alpha (0..1) for blending shaders (alphaGen vertex). q3map2 reads PLY
    through assimp with OBJ's conventions (y up, v -> 1 - t, face order reversed) and keeps the alpha."""
    n = normals(v, f) if n is None else n
    to_y_up = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1)
    ov, on = to_y_up(v), to_y_up(n)
    a8 = np.clip(np.round(np.asarray(alpha) * 255), 0, 255).astype(int)
    with open(path, "w") as o:
        o.write("ply\nformat ascii 1.0\ncomment generated by tools/maps\n"
                f"element vertex {len(v)}\n" + "".join(f"property float {k}\n" for k in
                                                       ("x", "y", "z", "nx", "ny", "nz", "s", "t")) +
                "".join(f"property uchar {k}\n" for k in ("red", "green", "blue", "alpha")) +
                f"element face {len(f)}\nproperty list uchar int vertex_indices\nend_header\n")
        o.write("".join(f"{p[0]:.3f} {p[1]:.3f} {p[2]:.3f} {q[0]:.4f} {q[1]:.4f} {q[2]:.4f} "
                        f"{st[0]:.5f} {1 - st[1]:.5f} 255 255 255 {a}\n" for p, q, st, a in zip(ov, on, uv, a8)))
        o.write("".join(f"3 {a} {b} {c}\n" for a, b, c in f))
    return len(f)


def blend_field(X, Y, H, clipped, cfg, base=None):
    """weight of the second ground texture on the grid (0..1): broad noise patches, more on slopes, more in
    the clipped parts outside; soft edges. base: 1.1's painted weight (volume_field), which the noise
    then only frays at its edges (volume_weight)"""
    step = X[0, 1] - X[0, 0]
    x = sum(a * fbm_field(X.shape, step, wl, 100 + k) for k, (wl, a) in enumerate(cfg["noise"]))
    if base is not None:
        x += cfg.get("volume_weight", 1.5) * (2 * base - 1)
    x += cfg.get("outside", 0) * ndimage.gaussian_filter(clipped.astype(float), 200 / step)
    gy, gx = np.gradient(ndimage.gaussian_filter(H, 1), step)
    x += cfg.get("slope", 0) * np.hypot(gx, gy) / 0.3
    return 1 / (1 + np.exp(-(x - cfg.get("bias", 0)) / cfg.get("softness", 0.25)))


def sample(field, X, Y, p):
    """bilinear value of a grid field at points p (n, 2+)"""
    from scipy.ndimage import map_coordinates
    i = (p[:, 0] - X[0, 0]) / (X[0, 1] - X[0, 0])
    j = (p[:, 1] - Y[0, 0]) / (Y[1, 0] - Y[0, 0])
    return map_coordinates(field, [j, i], order=1, mode="nearest")


def read_obj(path):
    """back to Quake coordinates: (v, f)"""
    v, f = [], []
    for line in open(path):
        if line.startswith("v "):
            x, y, z = map(float, line.split()[1:4])
            v.append((x, -z, y))
        elif line.startswith("f "):
            f.append([int(t.split("/")[0]) - 1 for t in line.split()[1:4]])
    return np.array(v), np.array(f)


def main():
    cfg = json.load(open(sys.argv[1]))
    out = Path(cfg["out"])
    out.mkdir(parents=True, exist_ok=True)
    X, Y, H, C, lock, clipped, report = build(cfg)
    np.savez_compressed(out / "terrain_fields.npz", X=X, Y=Y, H=H, C=C, lock=lock, clipped=clipped,
                        inside=build.inside)

    v, f = grid_mesh(X, Y, H)
    v, f = decimate(v, f, cfg["tris"], "terrain")
    if cfg.get("trim"):
        f = keep_near(v, f, build.inside, X, Y)
        holes = hole_test(build.tris, X, Y, build.inside)
        v, f = cut_holes(v, f, holes)
    if cfg.get("blend"):
        base = None
        if cfg["blend"].get("bsp"):
            base = bsp_field(cfg["shader"], X, Y, cfg["blend"])
        elif cfg["blend"].get("volumes"):
            base = volume_field(Path(cfg["map"]).read_text(), X, Y, cfg["blend"], build.tris)
        Wb = blend_field(X, Y, H, clipped, cfg["blend"], base)
        v, f = limit_edges(v, f, cfg["blend"]["max_edge"], H, X, Y, Wb, cfg["blend"].get("tol", 0.1))
    f = face_up(v, f)
    v, f = drop_degenerate(v, f)
    # Quake 3 projects floor textures along z: s = x / width, t = -y / height
    uv = np.stack([v[:, 0] / cfg["texsize"][0], -v[:, 1] / cfg["texsize"][1]], 1)
    sv, sf, sn = v, f, None
    if cfg.get("axial"):
        sv, sf, uv, sn = axial(v, f, cfg["texsize"])
    if cfg.get("blend"):
        # vertex alpha for a blending shader: the second ground texture in patches and on slopes
        a = sample(Wb, X, Y, sv)
        report["tris"] = write_ply(out / "terrain.ply", sv, sf, uv, a, sn)
        report["blend_mean"] = float(a.mean())
    else:
        report["tris"] = write_obj(out / "terrain.obj", sv, sf, "terrain", uv, sn)

    k = max(1, int(round(cfg.get("clip_step", 48) / cfg["step"])))
    cv, cf = grid_mesh(X[::k, ::k], Y[::k, ::k], H[::k, ::k])
    cv, cf = decimate(cv, cf, cfg["clip_tris"], "clip")
    if cfg.get("trim"):
        cf = keep_near(cv, cf, build.inside, X, Y)
        cv, cf = cut_holes(cv, cf, holes)
    cf = face_up(cv, cf)
    cv, cf = drop_degenerate(cv, cf)
    report["clip_tris"] = write_obj(out / "terrain_clip.obj", cv, cf, "clip")

    # how far the collision lies from the seen surface, on the fine grid
    Hc = rasterize(cv[cf], X, Y)
    Hv = rasterize(v[f], X, Y)
    ok = ~np.isnan(Hc) & ~np.isnan(Hv)
    walk = ok & ~clipped & (build.inside if cfg.get("trim") else True)
    d = np.abs(Hc - Hv)
    report["clip_vs_seen_walkable_max"] = float(d[walk].max())
    report["clip_vs_seen_walkable_p99"] = float(np.percentile(d[walk], 99))
    (out / "terrain.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
