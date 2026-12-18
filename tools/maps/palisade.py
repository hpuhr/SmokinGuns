"""Round, pointed logs for a palisade made of flat wall brushes with a strip of alpha-tested spikes on top.

Run with Blender's Python (numpy, scipy):

    python palisade.py SETTINGS.json

SETTINGS.json (written by tools/maps/<map>/map.py):
    map          decompiled .map
    fields       terrain_fields.npz of terrain.py (ground height at each log), or null
    out          folder for palisade.obj and palisade.json
    wall         shader of the wall brushes, e.g. sg_wood2/wood_wood19
    texsize      [w, h] of its image in texels, texscale: units per texel of the brushes (0.25)
    gaps         texel columns of the dark gaps between the stakes the texture shows
    diameter, sides, top, tip       log size, round, height of the wall top, cone height (units)

The logs stand on the centre line of each wall brush, from below the ground to the old top, ending in a
cone. Each log's front half shows one painted stake, its back half the next, so the texture's dark gaps
fall on the sides where the logs touch. The wall brushes stay as the collision.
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


def log_mesh(c, along, r, z0, z1, tip, sides, u0, u1, u2, vscale, voff, lean):
    """one log: vertices, faces, uv, normals; along = unit direction of the wall"""
    side = np.array([-along[1], along[0]])
    V, F, UV, N = [], [], [], []
    ring = []
    for k in range(sides + 1):  # the last column repeats the first, for the texture seam
        th = 2 * np.pi * k / sides
        d = np.cos(th) * along + np.sin(th) * side
        # the front half (0..pi) shows the stake u0..u1, the back half u1..u2
        u = u0 + (u1 - u0) * th / np.pi if th <= np.pi else u1 + (u2 - u1) * (th - np.pi) / np.pi
        ring.append((d, u))
    top = np.array([c[0] + lean[0], c[1] + lean[1]])
    for d, u in ring:
        for z, cc in ((z0, c), (z1, top)):
            V.append([cc[0] + r * d[0], cc[1] + r * d[1], z])
            UV.append([u, -(z + voff) / vscale])
            N.append([d[0], d[1], 0])
    for k in range(sides):
        a, b, cc, dd = 2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2
        F += [[a, dd, cc], [a, cc, b]]
    # the cone: one apex vertex per side, for its texture coordinate
    base = len(V)
    apex = np.array([top[0], top[1], z1 + tip])
    slope = np.array([0, 0, r / tip])
    for k in range(sides + 1):
        d, u = ring[k]
        n = np.array([d[0], d[1], 0]) + slope
        n /= np.linalg.norm(n)
        V.append([top[0] + r * d[0], top[1] + r * d[1], z1])
        UV.append([u, -(z1 + voff) / vscale])
        N.append(n)
    for k in range(sides):
        V.append(apex.tolist())
        um = (ring[k][1] + ring[k + 1][1]) / 2
        UV.append([um, -(z1 + tip + voff) / vscale])
        d = (ring[k][0] + ring[k + 1][0]) / 2
        n = np.array([d[0], d[1], 0]) + slope
        N.append(n / np.linalg.norm(n))
    for k in range(sides):
        F.append([base + k, base + k + 1, base + sides + 1 + k])
    return np.array(V), np.array(F), np.array(UV), np.array(N)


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
    W, Ht = cfg["texsize"]
    ts = cfg["texscale"]
    gaps = cfg["gaps"]
    vscale = Ht * ts  # units per texture repeat, vertically
    dia, sides = cfg["diameter"], cfg["sides"]

    centres, logs = [], []
    allV, allF, allUV, allN = [], [], [], []
    nv = 0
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
            k = rng.integers(len(gaps))
            g0, g1, g2 = gaps[k], gaps[(k + 1) % len(gaps)], gaps[(k + 2) % len(gaps)]
            g1 += W if g1 < g0 else 0
            g2 += W if g2 < g1 else 0
            # lean in and out of the wall; along it only a little, so neighbours don't part at the top
            lean = np.array([-along[1], along[0]]) * rng.normal(0, 0.7) + along * rng.normal(0, 0.15)
            V, F, UV, N = log_mesh(c, along, r, bottom, top, tip, sides, g0 / W, g1 / W, g2 / W,
                                   vscale, rng.uniform(0, vscale), lean)
            logs.append((c, c + lean, r, along, bottom, top))
            allV.append(V); allF.append(F + nv); allUV.append(UV); allN.append(N)
            nv += len(V)
    V, F, UV, N = (np.concatenate(x) for x in (allV, allF, allUV, allN))
    tris = write_obj(out / "palisade.obj", V, F, "palisade", UV, N)
    report = {"logs": len(centres), "tris": tris, "max_gap": max_gap(logs, sides, dia)}
    (out / "palisade.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report))


if __name__ == "__main__":
    main()
