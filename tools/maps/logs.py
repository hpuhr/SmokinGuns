"""Log walls with depth: flat brush walls painted with horizontal logs (1.1's sg_wood3/wood_logs) get a relief
of round logs exactly where the paint has them, so the painted bark and the dark seams lie on the bulges and
in the grooves.

Run with Blender's Python (numpy, scipy, PIL), or any Python with numpy:

    python logs.py SETTINGS.json

SETTINGS.json (written by tools/maps/<map>/map.py):
    map       decompiled .map (the brushes as they stand; the ground may already be gone)
    paks      pk3 files (shader kinds and image sizes)
    out       folder for logs.obj and logs.json (report, models, the faces it replaced)
    shader    the log wall shader
    rows      the painted logs, [[t0, t1], ...] in parts of the image's height from its top, seam to seam
    depth     how far a log stands out of the wall, per unit of its height (0.5 would be a half round)
    seam      how far the grooves stand out (units), so no part of the relief lies in the wall's plane
    segments  points across each log
    upright   optional: also faces whose logs stand upright (the image turned by 90 degrees: a palisade
              painted with logs, joekari's wood_alamo6 on dm_station); they are cut into upright slices the
              same way (default off)

Each vertical face of the shader whose texture runs level (logs lying horizontally) and that can be seen is
cut into level slices (the slices follow the face's outline, so gables and openings keep their shape), each
pushed out along the face normal by the log profile at its height; the edges are closed down to the wall,
which shows the log ends at corners, doors and windows. The texture is the face's own projection taken
before the push, so the paint stays on its log. Coplanar overlaps of two brushes' faces are cut first.
logs.json lists the faces replaced ([brush span, face index]): the map hides them, the brush stays as
collision. The relief is visual only (players and bullets pass its few units).
"""
import json, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mapfile  # noqa: E402
from terrain import write_obj  # noqa: E402
from buildings import Shaders, Occluders, seen_faces, cut_coplanar, clip_half_3d, TOOL  # noqa: E402


def profile(u, rows, height, depth, seam):
    """offset out of the wall at tile coordinate u (0..1 from the image's top); a row may run on over the
    image's bottom edge (t1 > 1: a log the image paints half at the bottom, half at the top)"""
    u = u % 1.0
    for t0, t1 in rows:
        for v in (u, u + 1.0):
            if t0 - 1e-6 <= v <= t1 + 1e-6:
                x = np.clip((v - t0) / (t1 - t0), 0, 1)
                return seam + depth * (t1 - t0) * height * np.sqrt(max(0.0, 1 - (2 * x - 1) ** 2))
    return seam


def levels(t_lo, t_hi, rows, segments):
    """tile coordinates of the slice boundaries between t_lo and t_hi: the seams and segments across each
    log"""
    out = [t_lo, t_hi]
    for k in range(int(np.floor(t_lo)) - 1, int(np.ceil(t_hi)) + 1):
        for t0, t1 in rows:
            for x in np.linspace(0, 1, segments + 1):
                t = k + t0 + (t1 - t0) * x
                if t_lo < t < t_hi:
                    out.append(t)
    out = np.unique(np.round(out, 6))
    return out


def main():
    cfg = json.load(open(sys.argv[1]))
    out = Path(cfg["out"])
    out.mkdir(parents=True, exist_ok=True)
    shaders = Shaders(cfg["paks"])
    text = Path(cfg["map"]).read_text()
    brushes = mapfile.world_brushes(text)
    sh = cfg["shader"]
    rows, depth, seam, segs = cfg["rows"], cfg["depth"], cfg["seam"], cfg.get("segments", 5)
    w, h = shaders.size(sh)

    def solid(b):
        seen = [s for s in b.shaders if not s.startswith(TOOL)]
        return seen and all(shaders.suitable(s) for s in seen)
    occ = Occluders([b for b in brushes if solid(b)])

    faces, skipped = [], 0
    by_shader = {sh: []}
    for b in brushes:
        if sh not in b.shaders:
            continue
        for i in seen_faces(b, occ, None):
            n, _, s = b.faces[i]
            if s != sh:
                continue
            vec = mapfile.texture_vecs(n, b.tex[i])
            ta = vec[1, :3]
            upright = cfg.get("upright") and abs(ta[2]) < 0.05 * np.linalg.norm(ta)
            if abs(n[2]) > 0.1 or (abs(ta[2]) < 0.95 * np.linalg.norm(ta) and not upright):
                skipped += 1  # not a wall, or the logs stand upright
                continue
            by_shader[sh].append((mapfile.face_polygon(b, i), n, b.tex[i], n, id(b)))
            faces.append([list(b.span), i])
    by_shader, cut = cut_coplanar(by_shader)

    V, F, UV, N = [], [], [], []

    def add(pts, st, nrm):
        base = len(V)
        V.extend(pts); UV.extend(st); N.extend(nrm)
        for k in range(1, len(pts) - 1):
            F.append((base, base + k, base + k + 1))

    for poly, n, tex, _, _ in by_shader[sh]:
        vec = mapfile.texture_vecs(n, tex)
        # across the logs: up for lying logs, along the wall for upright ones
        up = np.array([0.0, 0.0, 1.0])
        ta = vec[1, :3]
        if abs(ta[2]) < 0.95 * np.linalg.norm(ta):
            up = ta - (ta @ n) * n
            up /= np.linalg.norm(up)
        tz = vec[1, :3] @ up / h  # tile units per unit of height (across the logs)
        height = 1 / abs(tz)  # units per tile
        tile = lambda p: (vec[1, :3] @ p + vec[1, 3]) / h
        st = lambda p: ((vec[0, :3] @ p + vec[0, 3]) / w, (vec[1, :3] @ p + vec[1, 3]) / h)
        off = lambda p: profile(tile(p), rows, height, depth, seam)

        def normal(p):
            """the relief's normal at p: from the profile's slope over height"""
            e = 0.25
            a, b = off(p + e * up), off(p - e * up)
            g = (a - b) / (2 * e)
            m = n - g * up
            return m / np.linalg.norm(m)

        ts = [tile(p) for p in poly]
        cuts = levels(min(ts), max(ts), rows, segs)
        # level cuts in world z (along `up`): t is linear in it on a vertical face
        z0 = poly[0] @ up - (ts[0] - cuts) / tz
        rest = [np.asarray(p, float) for p in poly]
        slices = []
        for z in sorted(z0)[1:-1]:
            below = clip_half_3d(rest, -up, -z)
            if len(below) >= 3:
                slices.append(below)
            rest = clip_half_3d(rest, up, z)
            if len(rest) < 3:
                break
        if len(rest) >= 3:
            slices.append(rest)
        for P in slices:
            P = [np.asarray(p, float) for p in P]
            add([p + off(p) * n for p in P], [st(p) for p in P], [normal(p) for p in P])
        # the ends: close the relief down to the wall (a little into it) along the face's outline
        ring = [np.asarray(p, float) for p in poly]
        for k in range(len(ring)):
            a, b = ring[k], ring[(k + 1) % len(ring)]
            along = b - a
            out_dir = np.cross(along, n)
            out_dir /= np.linalg.norm(out_dir)
            # the points of the slices on this edge, in order
            pts = [a, b]
            for P in slices:
                for p in P:
                    q = np.asarray(p, float)
                    d = q - a
                    if abs(d @ out_dir) < 1e-3 and -1e-3 <= d @ along <= along @ along + 1e-3:
                        pts.append(q)
            pts.sort(key=lambda q: (q - a) @ along)
            for p, q in zip(pts, pts[1:]):
                if np.linalg.norm(q - p) < 1e-3:
                    continue
                quad = [p - 0.5 * n, q - 0.5 * n, q + off(q) * n, p + off(p) * n]
                # wound counter-clockwise seen from out_dir; the end grain shows the bark's projection
                # turned onto the cut
                add(quad, [st(x - (x - p) @ n * n + ((x - p) @ n) * out_dir) for x in quad], [out_dir] * 4)

    V, F, UV, N = np.array(V), np.array(F), np.array(UV), np.array(N)
    tris = write_obj(out / "logs.obj", V, F, "logs", UV, N) if len(F) else 0
    report = {"faces": len(faces), "skipped": skipped, "coplanar_cut": cut, "tris": tris}
    (out / "logs.json").write_text(json.dumps({"report": report, "faces": faces,
                                               "models": [{"model": "logs.obj", "shader": sh}] if tris else []},
                                              indent=1))
    print(json.dumps(report))


if __name__ == "__main__":
    main()
