"""Wheels with depth: 1.1's cart wheels are flat alpha-tested discs (two units thick, non-solid). Each
becomes a modelled wheel with rim, spokes, hub and nut: the fronts carry a painted wheel texture projected
straight on (alpha-tested to its outline), the tread and the sides its edge strip.

    python3 tools/maps/wheels.py SETTINGS.json

Settings: map (decompiled .map), out (folder), brush_shader (the discs' shader), face_shader and
edge_shader (the models' shaders), layout (the painted wheel in units of its outer radius R: rim, hub,
nut, spoke width and the spokes' angles in the image, measured clockwise from the image's x axis; the
texture's centre and outer radius in texture units), width (the rim's thickness along the axle, per R,
where no brush rim gives it), segments (around the rim), position_seed (optional: each wheel's turn comes
from its position, not from one running sequence, so a wheel two maps share comes out the same).
A disc that sits in a ring of brushes (1.1's wagons: 16 boxes) takes the ring's radius, width and centre,
and the ring is listed as `rims` for the map to hide (it stays solid).
Writes wheels_face.obj, wheels_edge.obj and wheels.json {report, models, brushes (the discs), rims}."""

import json, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mapfile  # noqa: E402
from terrain import write_obj  # noqa: E402


class Mesh:
    def __init__(self):
        self.v, self.f, self.uv, self.n = [], [], [], []

    def poly(self, pts, uvs, normals, facing):
        """a convex polygon; turned so that it faces `facing`"""
        pts = [np.asarray(p, float) for p in pts]
        if np.cross(pts[1] - pts[0], pts[2] - pts[0]) @ facing < 0:
            pts, uvs, normals = pts[::-1], uvs[::-1], normals[::-1]
        base = len(self.v)
        self.v += pts
        self.uv += list(uvs)
        self.n += [np.asarray(n, float) for n in normals]
        self.f += [(base, base + k, base + k + 1) for k in range(1, len(pts) - 1)]

    def write(self, path, material):
        return write_obj(path, np.array(self.v), np.array(self.f), material, np.array(self.uv), np.array(self.n))


def wheel(face, edge, c, a, e1, e2, R, L, w, segs):
    """one wheel at centre c, axle a, in-plane axes e1, e2 (the texture's x and up), radius R, rim width w"""
    P = lambda x, y, z: c + x * e1 + y * e2 + z * a
    k = L["tex_radius"] / R

    def tuv(x, y):  # the painted wheel, projected along the axle
        return (L["tex_centre"][0] + x * k, L["tex_centre"][1] - y * k)

    def flat_ring(r0, r1, z, facing):  # an annulus in a plane across the axle
        for i in range(segs):
            p0, p1 = 2 * np.pi * i / segs, 2 * np.pi * (i + 1) / segs
            xy = [(r0 * np.cos(p0), r0 * np.sin(p0)), (r1 * np.cos(p0), r1 * np.sin(p0)),
                  (r1 * np.cos(p1), r1 * np.sin(p1)), (r0 * np.cos(p1), r0 * np.sin(p1))]
            face.poly([P(x, y, z) for x, y in xy], [tuv(x, y) for x, y in xy], [facing] * 4, facing)

    def tube(r, z0, z1, outward, n_seg):  # a cylinder's side with the edge strip, smooth
        circ, h = 2 * np.pi * r, z1 - z0
        reps = max(1, round(circ / (16 * h)))  # the strip is 16 times as long as wide
        for i in range(n_seg):
            p0, p1 = 2 * np.pi * i / n_seg, 2 * np.pi * (i + 1) / n_seg
            d0, d1 = np.cos(p0) * e1 + np.sin(p0) * e2, np.cos(p1) * e1 + np.sin(p1) * e2
            s = 1 if outward else -1
            u0, u1 = reps * i / n_seg, reps * (i + 1) / n_seg
            pts = [c + r * d0 + z0 * a, c + r * d1 + z0 * a, c + r * d1 + z1 * a, c + r * d0 + z1 * a]
            mid = (d0 + d1) / np.linalg.norm(d0 + d1)
            edge.poly(pts, [(u0, 1), (u1, 1), (u1, 0), (u0, 0)], [s * d0, s * d1, s * d1, s * d0], s * mid)

    def disc(r, z, facing, n_seg):
        xy = [(r * np.cos(2 * np.pi * i / n_seg), r * np.sin(2 * np.pi * i / n_seg)) for i in range(n_seg)]
        face.poly([P(x, y, z) for x, y in xy], [tuv(x, y) for x, y in xy], [facing] * n_seg, facing)

    # rim
    ri = L["rim"] * R
    flat_ring(ri, R, w / 2, a)
    flat_ring(ri, R, -w / 2, -a)
    tube(R, -w / 2, w / 2, True, segs)
    tube(ri, -w / 2, w / 2, False, segs)
    # spokes: boxes from inside the hub into the rim
    sw, sd = L["spoke_width"] * R / 2, 0.3 * w
    r0, r1 = 0.6 * L["hub"] * R, (L["rim"] + 0.02) * R
    for deg in L["spokes"]:
        t = -np.radians(deg)  # clockwise in the image (y down) is counter-clockwise here (y up)
        d, q = np.array([np.cos(t), np.sin(t)]), np.array([-np.sin(t), np.cos(t)])
        corners = [r0 * d - sw * q, r1 * d - sw * q, r1 * d + sw * q, r0 * d + sw * q]
        for z, facing in ((sd, a), (-sd, -a)):
            face.poly([P(x, y, z) for x, y in corners], [tuv(x, y) for x, y in corners], [facing] * 4, facing)
        length = r1 - r0
        for side in (-1, 1):
            m = side * (q[0] * e1 + q[1] * e2)
            a0, a1 = r0 * d + side * sw * q, r1 * d + side * sw * q
            pts = [P(*a0, -sd), P(*a1, -sd), P(*a1, sd), P(*a0, sd)]
            u1 = length / (16 * 2 * sd)
            edge.poly(pts, [(0, 1), (u1, 1), (u1, 0), (0, 0)], [m] * 4, m)
    # hub and nut
    rh, hl = L["hub"] * R, 0.75 * w
    disc(rh, hl, a, 24)
    disc(rh, -hl, -a, 24)
    tube(rh, -hl, hl, True, 24)
    rn, nl = L["nut"] * R, hl + 0.4 * w
    disc(rn, nl, a, 8)
    disc(rn, -nl, -a, 8)
    tube(rn, hl, nl, True, 8)
    tube(rn, -nl, -hl, True, 8)


def main():
    cfg = json.load(open(sys.argv[1]))
    rng = np.random.default_rng(7)
    out = Path(cfg["out"])
    out.mkdir(parents=True, exist_ok=True)
    text = Path(cfg["map"]).read_text()
    face, edge = Mesh(), Mesh()
    spans, rims, radii = [], [], []
    brushes = mapfile.world_brushes(text)
    for b in brushes:
        ks = [k for k, (_, _, s) in enumerate(b.faces) if s == cfg["brush_shader"]]
        if not ks:
            continue
        polys = {k: mapfile.face_polygon(b, k) for k in ks}
        area = lambda p: 0.5 * np.linalg.norm(sum(np.cross(p[i] - p[0], p[i + 1] - p[0])
                                                  for i in range(1, len(p) - 1)))
        k = max(polys, key=lambda k: area(polys[k]))
        poly, a = polys[k], b.faces[k][0]
        e1 = poly[1] - poly[0]
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(a, e1)
        R = 0.25 * (np.ptp(poly @ e1) + np.ptp(poly @ e2))
        c = b.verts().mean(0)
        w = cfg["width"] * R
        # most discs sit in a rim of brushes (a 16-sided ring): the wheel takes its size and place
        rim = []
        for o in brushes:
            v = o.verts()
            if o is b or not len(v) or set(o.shaders) <= {"common/caulk"}:
                continue
            d = v - c
            ax = d @ a
            rad = np.linalg.norm(d - np.outer(ax, a), axis=1)
            if np.abs(ax).max() < 8 and rad.min() > 0.5 * R and rad.max() < 1.6 * R:
                rim.append(o)
        if rim:
            v = np.concatenate([o.verts() for o in rim])
            ax = (v - c) @ a
            R = 0.985 * np.linalg.norm((v - c) - np.outer(ax, a), axis=1).max()
            w = np.ptp(ax)
            c = c + a * (ax.max() + ax.min()) / 2
            rims += [o.span for o in rim]
        if cfg.get("position_seed"):
            k = np.round(np.asarray(c, float) * 10).astype(np.int64) % 2 ** 20
            spin = np.random.default_rng([int(x) for x in k]).uniform(0, 2 * np.pi)
        else:
            spin = rng.uniform(0, 2 * np.pi)
        e1, e2 = np.cos(spin) * e1 + np.sin(spin) * e2, -np.sin(spin) * e1 + np.cos(spin) * e2
        wheel(face, edge, c, a, e1, e2, R, cfg["layout"], w, cfg["segments"])
        spans.append(b.span)
        radii.append(round(float(R), 1))
    tris = face.write(out / "wheels_face.obj", "m") + edge.write(out / "wheels_edge.obj", "m")
    report = {"wheels": len(spans), "rim_brushes": len(rims), "radii": sorted(set(radii)), "tris": tris}
    models = [{"model": "wheels_face.obj", "shader": cfg["face_shader"]},
              {"model": "wheels_edge.obj", "shader": cfg["edge_shader"]}]
    (out / "wheels.json").write_text(json.dumps({"report": report, "models": models, "brushes": spans,
                                                 "rims": rims}, indent=1))
    print(json.dumps(report))


if __name__ == "__main__":
    main()
