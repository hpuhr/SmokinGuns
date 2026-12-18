"""Round, pointed logs for a palisade made of flat wall brushes with a strip of alpha-tested spikes on top.

Run with Blender's Python (numpy, scipy):

    python palisade.py SETTINGS.json

SETTINGS.json (written by tools/maps/<map>/map.py):
    map          decompiled .map
    fields       terrain_fields.npz of terrain.py (ground height at each log), or null
    out          folder for palisade.obj (the logs), palisade_tip.obj (their points) and palisade.json
    wall         shader of the wall brushes, e.g. sg_wood2/wood_wood19
    bark, cut    {"shader", "repeat": units per texture repeat} of the logs and of their axe-cut points
    spikes       shader of the spike strips on the walls (not rails)

Where a rail on the walls' tops runs over a gate, a horizontal log stands in for it (the rails are hidden).
    diameter, sides, top, tip       log size, round, height of the wall top, cone height (units)

The logs stand on the centre line of each wall brush, from below the ground to the old top, ending in a
cone. The bark runs around each log at its true size, from a random place in the texture; its wrap seam
lies along the wall, where the neighbours cover it. The wall brushes stay as the collision.
"""
import json, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mapfile  # noqa: E402
from terrain import write_obj  # noqa: E402


def is_wall(b, wall):
    """a palisade wall brush: the wall texture, long, standing on the ground, at least 100 units tall"""
    if wall not in b.shaders:
        return False
    v = b.verts()
    size = v.max(0) - v.min(0)
    return size[:2].max() >= 100 and size[2] >= 100 and v[:, 2].min() <= -40


def on_walls(brushes, wall):
    """brushes lying on top of the wall brushes, on their line and within their thickness: rails and caps
    that the logs and their points cover (a rail may run on over a gate between two walls)"""
    boxes = []
    for b in brushes:
        if is_wall(b, wall):
            v = b.verts()
            boxes.append((v.min(0), v.max(0)))
    out = []
    for b in brushes:
        if is_wall(b, wall) or all(s.startswith("common/") for s in b.shaders):
            continue
        v = b.verts()
        if len(v) == 0:
            continue
        lo, hi = v.min(0), v.max(0)
        for wlo, whi in boxes:
            thin = int(np.argmin(whi[:2] - wlo[:2]))  # the axis across the wall
            along = 1 - thin
            if lo[thin] >= wlo[thin] - 1 and hi[thin] <= whi[thin] + 1 and \
                    lo[along] < whi[along] and hi[along] > wlo[along] and \
                    lo[2] >= whi[2] - 1 and hi[2] <= whi[2] + 24:
                out.append(b)
                break
    return out


def segments(text, wall):
    """centre lines of the long thin wall brushes: (a, b, half thickness, z0, z1)"""
    out = []
    for b in mapfile.world_brushes(text):
        if not is_wall(b, wall):
            continue
        v = b.verts()
        lo, hi = v.min(0), v.max(0)
        size = hi - lo
        if size[0] >= size[1]:
            y = (lo[1] + hi[1]) / 2
            out.append((np.array([lo[0], y]), np.array([hi[0], y]), size[1] / 2, lo[2], hi[2], b))
        else:
            x = (lo[0] + hi[0]) / 2
            out.append((np.array([x, lo[1]]), np.array([x, hi[1]]), size[0] / 2, lo[2], hi[2], b))
    return out


def ground(fields, p):
    if fields is None:
        return None
    X, Y, H = fields["X"], fields["Y"], fields["H"]
    i = int(np.clip(np.round((p[0] - X[0, 0]) / (X[0, 1] - X[0, 0])), 0, X.shape[1] - 1))
    j = int(np.clip(np.round((p[1] - Y[0, 0]) / (Y[1, 0] - Y[0, 0])), 0, X.shape[0] - 1))
    return float(H[j, i])


def log_mesh(c, along, r, z0, z1, tip, sides, uoff, voff, lean, bark_rep, cut_rep):
    """one log: (vertices, faces, uv, normals) of its trunk and of its point; along = unit direction of the
    wall. Texture coordinates in repeats: around by arc length, up by height (the point: along its slope)."""
    side = np.array([-along[1], along[0]])
    edge = 2 * r * np.sin(np.pi / sides)
    # the last column repeats the first, for the texture's wrap; it starts along the wall (hidden)
    ring = [(np.cos(th) * along + np.sin(th) * side, k * edge)
            for k, th in enumerate(2 * np.pi * np.arange(sides + 1) / sides)]
    top = np.array([c[0] + lean[0], c[1] + lean[1]])
    V, F, UV, N = [], [], [], []
    for d, arc in ring:
        for z, cc in ((z0, c), (z1, top)):
            V.append([cc[0] + r * d[0], cc[1] + r * d[1], z])
            UV.append([(uoff + arc) / bark_rep, -(z + voff) / bark_rep])
            N.append([d[0], d[1], 0])
    for k in range(sides):
        a, b, cc, dd = 2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2
        F += [[a, dd, cc], [a, cc, b]]
    trunk = (np.array(V), np.array(F), np.array(UV), np.array(N))
    # the point: one apex vertex per side, for its texture coordinate
    V, F, UV, N = [], [], [], []
    apex = np.array([top[0], top[1], z1 + tip])
    slant = np.hypot(r, tip)
    slope = np.array([0, 0, r / tip])
    for d, arc in ring:
        n = np.array([d[0], d[1], 0]) + slope
        V.append([top[0] + r * d[0], top[1] + r * d[1], z1])
        UV.append([(uoff + arc) / cut_rep, -voff / cut_rep])
        N.append(n / np.linalg.norm(n))
    for k in range(sides):
        V.append(apex.tolist())
        UV.append([(uoff + (k + 0.5) * edge) / cut_rep, -(voff + slant) / cut_rep])
        d = (ring[k][0] + ring[k + 1][0]) / 2
        n = np.array([d[0], d[1], 0]) + slope
        N.append(n / np.linalg.norm(n))
    for k in range(sides):
        F.append([k, k + 1, sides + 1 + k])
    return trunk, (np.array(V), np.array(F), np.array(UV), np.array(N))


def beam_mesh(p0, p1, r, sides, uoff, rep):
    """a horizontal log from p0 to p1 (3D): (vertices, faces, uv, normals); bark grain along it. Its ends
    lie inside the upright logs, so it has no caps."""
    ax = (p1 - p0) / np.linalg.norm(p1 - p0)
    s1 = np.cross(ax, [0, 0, 1.0]); s1 /= np.linalg.norm(s1)
    s2 = np.cross(s1, ax)
    edge = 2 * r * np.sin(np.pi / sides)
    V, F, UV, N = [], [], [], []
    for k in range(sides + 1):
        th = 2 * np.pi * k / sides
        d = np.cos(th) * s2 + np.sin(th) * s1  # starts at the top
        for t, p in ((0, p0), (1, p1)):
            V.append(p + r * d)
            UV.append([(uoff + k * edge) / rep, -(uoff + t * np.linalg.norm(p1 - p0)) / rep])
            N.append(d)
    for k in range(sides):
        a, b, c, e = 2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2
        F += [[a, b, c], [a, c, e]]
    V, F = np.array(V), np.array(F)
    # faces counter-clockwise seen from outside
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    out = np.einsum("ij,ij->i", fn, V[F].mean(1) - (p0 + p1) / 2) < 0
    F[out] = F[out][:, ::-1]
    return V, F, np.array(UV), np.array(N)


def lintels(brushes, wall, spikes):
    """the stretches of the rails on the walls' tops that run over a gap between two walls (gates):
    [(p0, p1, radius)] of a horizontal log, reaching 6 units into the upright logs on each side"""
    walls = [(b.verts().min(0), b.verts().max(0)) for b in brushes if is_wall(b, wall)]
    out = []
    for b in on_walls(brushes, wall):
        if spikes in b.shaders:
            continue
        v = b.verts()
        lo, hi = v.min(0), v.max(0)
        along = int(np.argmax(hi[:2] - lo[:2]))
        thin = 1 - along
        line = [(wlo[along], whi[along]) for wlo, whi in walls
                if wlo[thin] <= hi[thin] + 1 and whi[thin] >= lo[thin] - 1]
        x = lo[along]
        for a, z in sorted(line) + [(hi[along], hi[along])]:
            if a > x + 12 and x < hi[along]:  # a gate, not a rail end past the last log
                c = np.zeros(3)
                c[thin], c[2] = (lo[thin] + hi[thin]) / 2, (lo[2] + hi[2]) / 2
                p0, p1 = c.copy(), c.copy()
                p0[along], p1[along] = x - 6, min(a, hi[along]) + 6
                out.append((p0, p1, (hi[thin] - lo[thin]) / 2 + 1))
            x = max(x, z)
    return out


def max_gap(logs, sides, dia):
    """the widest opening between neighbouring logs, at the bottom, middle and top of their overlap
    (negative: they overlap everywhere); each log against its two nearest"""
    C = np.array([lg[0] for lg in logs])
    worst, gaps = (-1e9, None), []
    for i, (c, t, r, along, z0, z1) in enumerate(logs):
        side = np.array([-along[1], along[0]])
        ds = [np.cos(th) * along + np.sin(th) * side for th in 2 * np.pi * np.arange(sides) / sides]
        for j in np.argsort(np.linalg.norm(C - c, axis=1))[1:3]:
            if np.linalg.norm(C[j] - c) > 2 * dia or \
                    (np.linalg.norm(C - (c + C[j]) / 2, axis=1) < 0.4 * np.linalg.norm(C[j] - c)).any():
                continue  # too far, or another log stands between them (wall ends at gates)
            c2, t2, r2, along2, z02, z12 = logs[j]
            side2 = np.array([-along2[1], along2[0]])
            ds2 = [np.cos(th) * along2 + np.sin(th) * side2 for th in 2 * np.pi * np.arange(sides) / sides]
            for z in np.linspace(max(z0, z02), min(z1, z12), 5):
                p1 = c + (t - c) * (z - z0) / (z1 - z0)
                p2 = c2 + (t2 - c2) * (z - z02) / (z12 - z02)
                u = (p2 - p1) / np.linalg.norm(p2 - p1)
                gap = np.linalg.norm(p2 - p1) - r * max(d @ u for d in ds) - r2 * max(-d @ u for d in ds2)
                if gap > 0.05:
                    gaps.append((round(float(gap), 1), [round(float(x)) for x in (*c, z)]))
                if gap > worst[0]:
                    worst = (float(gap), [round(float(x)) for x in (*c, z)])
    return worst, sorted(gaps, reverse=True)[:20]


def main():
    cfg = json.load(open(sys.argv[1]))
    out = Path(cfg["out"])
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    text = Path(cfg["map"]).read_text()
    fields = np.load(cfg["fields"]) if cfg.get("fields") else None
    bark, cut = cfg["bark"]["repeat"], cfg["cut"]["repeat"]
    dia, sides = cfg["diameter"], cfg["sides"]

    centres, logs = [], []
    parts = {"palisade": [], "palisade_tip": []}
    for a, b, half, z0, z1, _ in segments(text, cfg["wall"]):
        along = (b - a) / np.linalg.norm(b - a)
        length = np.linalg.norm(b - a)
        n = max(1, int(round(length / dia)))
        for i in range(n):
            c = a + along * (length * (i + 0.5) / n)
            if any(np.linalg.norm(c - q) < dia * 0.8 for q in centres):
                continue  # corners: the other wall has a log here
            centres.append(c)
            # a little overlap: no light between logs, also where the wall's spacing comes out wider
            r = max(dia / 2 * rng.uniform(1.04, 1.16), 0.58 * length / n)
            g = ground(fields, c)
            bottom = (g if g is not None else z0) - 10
            top = cfg["top"] + rng.uniform(-5, 4)
            tip = cfg["tip"] * rng.uniform(0.75, 1.25)
            # lean in and out of the wall; along it only a little, so neighbours don't part at the top
            lean = np.array([-along[1], along[0]]) * rng.normal(0, 0.7) + along * rng.normal(0, 0.15)
            trunk, point = log_mesh(c, along, r, bottom, top, tip, sides, rng.uniform(0, 4 * bark),
                                    rng.uniform(0, 4 * bark), lean, bark, cut)
            logs.append((c, c + lean, r, along, bottom, top))
            parts["palisade"].append(trunk)
            parts["palisade_tip"].append(point)
    beams = lintels(mapfile.world_brushes(text), cfg["wall"], cfg.get("spikes"))
    for p0, p1, r in beams:
        parts["palisade"].append(beam_mesh(p0, p1, r, sides, rng.uniform(0, 4 * bark), bark))
    tris = 0
    for name, meshes in parts.items():
        offs = np.cumsum([0] + [len(m[0]) for m in meshes[:-1]])
        V, UV, N = (np.concatenate([m[i] for m in meshes]) for i in (0, 2, 3))
        F = np.concatenate([m[1] + o for m, o in zip(meshes, offs)])
        tris += write_obj(out / f"{name}.obj", V, F, name, UV, N)
    report = {"logs": len(centres), "lintels": [[np.round(p0).tolist(), np.round(p1).tolist()] for p0, p1, _ in beams],
              "tris": tris, "max_gap": max_gap(logs, sides, dia),
              "models": [{"model": "palisade.obj", "shader": cfg["bark"]["shader"]},
                         {"model": "palisade_tip.obj", "shader": cfg["cut"]["shader"]}]}
    (out / "palisade.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report))


if __name__ == "__main__":
    main()
