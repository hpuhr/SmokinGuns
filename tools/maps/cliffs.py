"""Rock cliffs with shape, for maps whose rock walls are large flat brush slabs (br_cobber's canyon): the rock
brushes become one smooth mesh, pushed out by layered noise like weathered sandstone.

Run with Blender's Python (numpy, scipy, scikit-image, bpy for the decimation):

    python cliffs.py SETTINGS.json

SETTINGS.json (written by tools/maps/<map>/map.py):
    map          decompiled .map
    paks         pk3 files (shader kinds, for which brushes are solid)
    bsp          1.1's BSP: triangles in front of which it has no vis cluster (outside the map, behind the sky)
                 are left out, as q3map2 left out those brush faces
    out          folder for <name>.ply and <name>.json
    name         the model's name (default "cliffs")
    shaders      the rock: world brushes with a face of one of these shaders
    voxel        grid step (units) of the surface: the union of the rock and the solid brushes around it,
                 iso units outside them (marching cubes), so it lies in front of the old brush planes
    iso          see voxel (a little more than a third of voxel keeps chamfered edges in front of the planes)
    keep         triangles within this distance of the rock's brushes are kept: the rock and the start of the
                 fillet into the ground and walls it meets; the fillet's part on the other solid is sunk one
                 unit into it, so the rock meets it without a slit or a shared plane
    displace     {"noise": [[wavelength across, wavelength up, weight], ...], "amp": full push (units),
                 "low": push near other solids, "near": [d0, d1, d2, d3]}: the surface goes out along its
                 normal by amp times a noise of 0..1 (each octave and the sum brought to zero mean and unit
                 deviation, then 0.5 + 0.3 x, cut to 0..1); never in: the brushes stay the collision and the seal.
                 The push is 0 within d0 of another solid (ground, houses, sky), grows to low at d1 and to
                 amp from d2 to d3, so that where players walk the rock stays near the brushes; faces looking
                 up or down get at most low (ledges, ceilings).
                 Optional "reach": {"eye", "floor": [lo, hi], "max", "fade"}: where a player's eye can be
                 eye units in front of the rock (a vis cluster there, no brush, a floor lo..hi below), the
                 push is at most max, fading back to the full push over fade units (rock-top ledges)
    tex          {"size": [w, h] of 1.1's image, "tex": [shift s, shift t, rotation, scale s, scale t]}:
                 Quake's brush projection per triangle along the axis nearest its normal, with 1.1's texture
                 settings of the rock (a vertex is split where triangles of different axes meet)
    blend        {"noise": [[wavelength, weight], ...], "bias", "softness"}: vertex alpha for a second stage,
                 1 / (1 + exp(-(x - bias) / softness)) of the noise x (zero mean, unit deviation)
    tris         the decimation's target

The rock brushes stay as solid, unseen collision (tools/maps/<map>/map.py gives their rock faces an unseen
shader that still seals the map and casts shadows); the model lies 1 to amp + iso units in front of them.
"""
import json, struct, sys
from pathlib import Path
import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mapfile  # noqa: E402
from terrain import write_ply, normals, decimate  # noqa: E402
from buildings import Shaders, TOOL, value_noise  # noqa: E402

UNSEEN_TOOLS = ("common/clip", "common/botclip", "common/weapclip", "common/hint", "common/skip",
                "common/trigger", "common/nodraw", "common/donotenter", "common/clusterportal")


def clusters(bsp, P):
    """1.1's vis cluster of each point (-1: solid or outside the map)"""
    d = Path(bsp).read_bytes()
    L = [struct.unpack_from("<ii", d, 8 + 8 * i) for i in range(17)]
    planes = np.frombuffer(d, np.float32, L[2][1] // 4, L[2][0]).reshape(-1, 4)
    nodes = np.frombuffer(d, np.int32, L[3][1] // 4, L[3][0]).reshape(-1, 9)
    leafs = np.frombuffer(d, np.int32, L[4][1] // 4, L[4][0]).reshape(-1, 12)
    at = np.zeros(len(P), int)
    while (on := at >= 0).any():
        n = nodes[at[on]]
        pl = planes[n[:, 0]]
        front = np.einsum("ij,ij->i", pl[:, :3], P[on]) - pl[:, 3] >= 0
        at[on] = np.where(front, n[:, 1], n[:, 2])
    return leafs[-at - 1, 0]


def planes_of(b):
    return np.array([f[0] for f in b.faces]), np.array([f[1] for f in b.faces])


def brush_field(grid, origin, step, brushes, margin):
    """min over the brushes of max over their planes of the plane distance (negative inside): the union's
    zero set exactly; off it a lower bound of the distance. Evaluated within margin of each brush."""
    shape = np.array(grid.shape)
    for b in brushes:
        v = b.verts()
        if not len(v):
            continue
        lo = np.maximum(np.floor((v.min(0) - margin - origin) / step).astype(int), 0)
        hi = np.minimum(np.ceil((v.max(0) + margin - origin) / step).astype(int) + 1, shape)
        if (hi <= lo).any():
            continue
        n, d = planes_of(b)
        axes = [origin[k] + step * np.arange(lo[k], hi[k]) for k in range(3)]
        D = np.full(tuple(hi - lo), -np.inf, np.float32)
        for nk, dk in zip(n, d):
            D = np.maximum(D, (nk[0] * axes[0][:, None, None] + nk[1] * axes[1][None, :, None] +
                               nk[2] * axes[2][None, None, :] - dk).astype(np.float32))
        sl = tuple(slice(lo[k], hi[k]) for k in range(3))
        grid[sl] = np.minimum(grid[sl], D)


def point_field(P, brushes, margin, far):
    """the same at points P: distance (lower bound) to the nearest brush, at most far"""
    out = np.full(len(P), far)
    for b in brushes:
        v = b.verts()
        if not len(v):
            continue
        sel = np.where((P >= v.min(0) - margin).all(1) & (P <= v.max(0) + margin).all(1))[0]
        if not len(sel):
            continue
        n, d = planes_of(b)
        out[sel] = np.minimum(out[sel], (P[sel] @ n.T - d).max(1))
    return out


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def standard(x):
    """zero mean, unit deviation (value_noise over a map's few lattice cells is far from either)"""
    return (x - x.mean()) / (x.std() + 1e-12)


def axial_uv(v, f, n, size, tex):
    """Quake's brush projection per triangle along the axis nearest its normal (mapfile.texture_vecs with
    the rock's texture settings); vertices are split where the axis changes. Returns (v, f, uv, n)."""
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-9)
    # q3map2's choice: the base axis with the largest dot product, earlier ones first on ties
    dots = fn @ mapfile.BASEAXIS[0::3].T
    best = np.zeros(len(f), int)
    bv = dots[:, 0].copy()
    for i in range(1, 6):
        better = dots[:, i] > bv + 0.0001
        best[better], bv[better] = i, dots[better, i]
    group = best // 2  # +-z, +-x, +-y project alike
    vecs = [mapfile.texture_vecs(mapfile.BASEAXIS[g * 6], tex) for g in range(3)]
    key = f * 3 + group[:, None]
    uniq, inv = np.unique(key.reshape(-1), return_inverse=True)
    src, g = uniq // 3, uniq % 3
    p = v[src]
    uv = np.zeros((len(src), 2))
    for k in range(3):
        m = g == k
        st = p[m] @ vecs[k][:, :3].T + vecs[k][:, 3]
        uv[m] = st / np.array(size, float)
    return p, inv.reshape(-1, 3), uv, n[src]


def reach_cap(V, N, amp, rc, bsp, solids, report):
    """amp capped at rc["max"] where a player's eye can be: the point rc["eye"] units out along the normal is
    in a vis cluster, in no brush, and has a brush rc["floor"] = [lo, hi] units below it; the cap fades out
    over rc["fade"] units from those vertices"""
    from scipy.spatial import cKDTree
    E = V + N * rc["eye"]
    ok = (clusters(bsp, E) >= 0) & (point_field(E, solids, 16, 16) > 0)
    floor = np.zeros(len(V), bool)
    for dz in np.arange(rc["floor"][0], rc["floor"][1] + 1, 6):
        floor |= point_field(E - [0, 0, dz], solids, 8, 8) <= 0
    at = ok & floor & (amp > rc["max"])
    report["reach_capped"] = int(at.sum())
    if not at.any():
        return amp
    dist, _ = cKDTree(V[at]).query(V)
    return np.minimum(amp, rc["max"] + (amp - rc["max"]) * smoothstep(0, rc["fade"], dist))


def main():
    cfg = json.load(open(sys.argv[1]))
    out = Path(cfg["out"])
    out.mkdir(parents=True, exist_ok=True)
    name = cfg.get("name", "cliffs")
    shaders = Shaders(cfg["paks"])
    brushes = mapfile.world_brushes(Path(cfg["map"]).read_text())
    mine = set(cfg["shaders"])
    rock = [b for b in brushes if set(b.shaders) & mine]

    def solid(b):
        seen = [s for s in b.shaders if not s.startswith(TOOL)]
        if not seen:
            return not all(s.startswith(UNSEEN_TOOLS) for s in b.shaders)  # caulk
        return all(shaders.suitable(s) or "surfaceparm sky" in (shaders.block(s) or "").lower() for s in seen)
    others = [b for b in brushes if not set(b.shaders) & mine and solid(b)]
    step, iso, keep = cfg["voxel"], cfg["iso"], cfg["keep"]

    # the union of the rock and the solids around it on a grid
    v = np.vstack([b.verts() for b in rock if len(b.verts())])
    margin = keep + 3 * step
    origin = np.floor((v.min(0) - margin) / step) * step
    shape = tuple((np.ceil((v.max(0) + margin - origin) / step) + 1).astype(int))
    print("grid", shape, flush=True)
    R = np.full(shape, margin, np.float32)
    brush_field(R, origin, step, rock, margin)
    O = np.full(shape, margin, np.float32)
    lo, hi = v.min(0) - margin, v.max(0) + margin
    near = [b for b in others
            if len(b.verts()) and (b.verts().max(0) >= lo).all() and (b.verts().min(0) <= hi).all()]
    brush_field(O, origin, step, near, margin)
    A = np.minimum(R, O)

    from skimage import measure
    mask = R < keep + 2 * step
    V, F, _, _ = measure.marching_cubes(A, level=iso, spacing=(step,) * 3, mask=mask,
                                        gradient_direction="ascent", allow_degenerate=False)
    V = V + origin
    F = F.astype(np.int64)
    idx = lambda P: ((P - origin) / step).T  # noqa: E731
    dr = ndimage.map_coordinates(R, idx(V), order=1, mode="nearest")
    do = ndimage.map_coordinates(O, idx(V), order=1, mode="nearest")
    # faces turned outwards (the field grows outwards)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    c = V[F].mean(1)
    g = np.stack([ndimage.map_coordinates(A, idx(c + e), order=1, mode="nearest") -
                  ndimage.map_coordinates(A, idx(c - e), order=1, mode="nearest") for e in np.eye(3) * step], 1)
    if (np.einsum("ij,ij->i", fn, g) < 0).mean() > 0.5:
        F = F[:, ::-1]
    report = {"mc_tris": len(F)}
    F = F[(dr[F] <= keep).all(1)]
    report["near_rock"] = len(F)
    # outside the map: no vis cluster in front of the triangle (behind the sky, outside the rock walls)
    N = normals(V, F)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-9)
    if cfg.get("bsp"):
        P = np.concatenate([V[F].mean(1) + 4 * fn] + [V[F[:, k]] + 4 * N[F[:, k]] for k in range(3)])
        inside = (clusters(cfg["bsp"], P).reshape(4, -1) >= 0).any(0)
        F = F[inside]
        report["outside_dropped"] = int((~inside).sum())

    # push out by noise; the fillet's part on other solids sinks into them
    used = np.unique(F)
    N = normals(V, F)
    dc = cfg["displace"]
    d_other = point_field(V[used], others, dc["near"][3] + 8, dc["near"][3] + 8)
    noise = sum(w * standard(value_noise(V[used] / np.array([wl_across, wl_across, wl_up]), 1.0, 70 + k))
                for k, (wl_across, wl_up, w) in enumerate(dc["noise"]))
    noise = np.clip(0.5 + 0.3 * standard(noise), 0, 1)
    d0, d1, d2, d3 = dc["near"]
    amp = dc["low"] * smoothstep(d0, d1, d_other) + (dc["amp"] - dc["low"]) * smoothstep(d2, d3, d_other)
    flat = smoothstep(0.5, 0.8, np.abs(N[used, 2]))
    amp = np.minimum(amp, dc["low"] * smoothstep(d0, d1, d_other) * flat + amp * (1 - flat))
    rock_side = dr[used] <= do[used]
    if dc.get("reach") and cfg.get("bsp"):
        amp = reach_cap(V[used], N[used], amp, dc["reach"], cfg["bsp"], rock + others, report)
    V[used] += (N[used] * (amp * noise * rock_side)[:, None])
    # the other side: one unit into the solid it lies on, along that solid's gradient
    o = used[~rock_side]
    go = np.stack([ndimage.map_coordinates(O, idx(V[o] + e), order=1, mode="nearest") -
                   ndimage.map_coordinates(O, idx(V[o] - e), order=1, mode="nearest") for e in np.eye(3) * 2], 1)
    go /= np.maximum(np.linalg.norm(go, axis=1, keepdims=True), 1e-9)
    V[o] -= go * (do[o] + 1)[:, None]
    report["displace_mean"] = round(float((amp * noise)[rock_side].mean()), 2)
    report["displace_max"] = round(float((amp * noise).max()), 2)

    keep_v = np.zeros(len(V), bool)
    keep_v[F] = True
    remap = np.cumsum(keep_v) - 1
    V, F = V[keep_v], remap[F]
    report["before_decimation"] = len(F)
    V, F = decimate(V, F, cfg["tris"], name)
    N = normals(V, F)
    V, F, UV, N = axial_uv(V, F, N, cfg["tex"]["size"], cfg["tex"]["tex"])
    bl = cfg["blend"]
    x = standard(sum(w * standard(value_noise(V, wl, 50 + k)) for k, (wl, w) in enumerate(bl["noise"])))
    alpha = 1 / (1 + np.exp(-(x - bl["bias"]) / bl["softness"]))
    report["tris"] = write_ply(out / f"{name}.ply", V, F, UV, alpha, N)
    report["blend_mean"] = round(float(alpha.mean()), 3)
    area = 0.5 * np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
    report["area"] = round(float(area.sum()))
    (out / f"{name}.json").write_text(json.dumps({"report": report, "models": [{"model": f"{name}.ply"}]},
                                                 indent=1))
    print(json.dumps(report))


if __name__ == "__main__":
    main()
