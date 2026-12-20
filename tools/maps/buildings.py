"""Buildings with depth: a map's opaque brushwork as Blender models with bevelled edges, plus trim boards
around windows and doors and on building corners.

Run with Blender's Python (bpy, numpy, scipy, PIL):

    python buildings.py SETTINGS.json

SETTINGS.json (written by tools/maps/<map>/map.py):
    map           decompiled .map
    paks          pk3 files with the shader scripts and images (for texture sizes and shader kinds)
    fields        terrain_fields.npz (ground height; faces facing down at the ground are dropped), or null
    skip_shaders  shaders whose brushes stay brushes (besides the ones found unsuitable)
    out           folder: bld_<n>.obj per shader, buildings.json (brushes, models, report)
    bevel_min_edge   shortest edge that gets a bevel (units); the budget knob
    trim          {"shader", "scale", "plank": texel column of a clean plank in the texture's image,
                  optional "min_corner_face": no corner board where one of the two faces is narrower (units;
                  thin boards, whose two corner boards would overlap on the narrow end)}
    window, door  regular expressions of the shaders of windows and doors
    wall, not_wall   shaders of building walls (corner boards go on their outer corners)
    fast_occlusion   optional: test all sample points of a face at once (the same result, many times
                  faster on big maps)
    not_occluders    optional: tool shaders (prefixes) of brushes that hide nothing, besides clip, hint and
                  the like: lightgrid, weapclip, slick
    position_seed    optional: the trim boards' random texture offsets come from their positions, not from
                  one running sequence, so a part two maps share (dm_ and br_) comes out the same in both
    skip_boxes    optional: [[x0, y0, z0], [x1, y1, z1]] boxes; brushes wholly inside one stay brushes (parts
                  whose shader is a wall elsewhere but that are no building: br_elpaso's leaning fence boards)
    bands         optional: {shader: {"s": [[u0, u1], ...], "t": [[v0, v1], ...], "depth", "min_face"}}:
                  the bands a texture paints across each tile (a banded crate's rails, a box car's posts), in
                  tile units of s or t, raised as boards where 1.1 drew them (no refit, unlike crates)

What becomes a model: world brushes whose seen faces all have plain opaque shaders (no alpha, blending,
light emission, sky, deformation). They stay in the map as unseen collision (tools/maps/<map>/map.py gives
their faces textures/sgmaps_hidden/<shader>). Each face keeps 1.1's texture projection.
A face is dropped when it is caulked, covered by another brush, or faces down onto the ground. An edge
between two seen faces gets a bevel unless another brush touches it; thin timbers (posts, beams) get a
wide bevel, so they look hewn.
"""
import io, json, re, sys, zipfile
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mapfile  # noqa: E402
from terrain import write_obj, write_ply  # noqa: E402

TOOL = ("common/",)
HIDDEN = "sgmaps_hidden/"  # brushes another generator replaced: solid and unseen (tools/maps/sgbsp.py)
UNSUITABLE = re.compile(r"surfaceparm\s+(trans|nonsolid|nodraw|sky|fog|water|lava|slime)|alphaFunc|"
                        r"blendFunc\s+(blend|add|gl_src_alpha|gl_one\s+gl_one)|q3map_surfacelight|"
                        r"q3map_sun|deformVertexes|tcMod|tcGen\s+environment|animMap|cull\s+(none|disable|twosided)|"
                        r"\bsort\b|q3map_lightimage", re.I)


class Shaders:
    """shader scripts and image sizes of the paks"""

    def __init__(self, paks):
        self.zips = [zipfile.ZipFile(p) for p in paks]
        self.names = [{n.lower(): n for n in z.namelist()} for z in self.zips]
        self.blocks = {}
        for z, names in zip(self.zips, self.names):
            for n in names.values():
                if n.lower().startswith("scripts/") and n.lower().endswith(".shader"):
                    text = re.sub(r"//[^\n]*", "", z.read(n).decode("latin-1"))
                    for m in re.finditer(r"([^\s{}]+)\s*\{((?:[^{}]|\{[^{}]*\})*)\}", text):
                        self.blocks.setdefault(m.group(1).lower(), m.group(2))
        self._size = {}

    def block(self, shader):
        return self.blocks.get(("textures/" + shader).lower())

    def suitable(self, shader):
        b = self.block(shader)
        return b is None or not UNSUITABLE.search(b)

    def find(self, path):
        base = re.sub(r"\.(tga|jpg|png)$", "", path, flags=re.I).lower()
        for z, names in zip(self.zips, self.names):
            for ext in (".tga", ".jpg", ".png"):
                n = names.get(base + ext)
                if n:
                    return z, n
        return None, None

    def size(self, shader):
        """the image size q3map2 divides texture coordinates by"""
        if shader in self._size:
            return self._size[shader]
        b = self.block(shader) or ""
        cands = re.findall(r"qer_editorimage\s+(\S+)", b, re.I) + ["textures/" + shader]
        cands += [m for m in re.findall(r"\bmap\s+(\S+)", b, re.I) if not m.startswith("$")]
        size = None
        for c in cands:
            z, n = self.find(c)
            if z:
                from PIL import Image
                size = Image.open(io.BytesIO(z.read(n))).size
                break
        self._size[shader] = size or (64, 64)
        return self._size[shader]


class Solid:
    """a convex solid given by planes; faces (normal, dist, shader), tex per face"""

    def __init__(self, faces, tex, source=None):
        self.faces, self.tex, self.source = faces, tex, source
        self._verts = None

    verts = mapfile.Brush.verts
    face_verts = mapfile.Brush.face_verts

    @property
    def shaders(self):
        return [s for _, _, s in self.faces]


def box_solid(origin, axes, lo, hi, shader, tex):
    """a box in the frame origin + axes (3 orthonormal rows), local extents lo..hi"""
    faces = []
    for k in range(3):
        a = axes[k]
        faces.append((a, float(a @ origin + hi[k]), shader))
        faces.append((-a, float(-(a @ origin + lo[k])), shader))
    return Solid(faces, [tex] * 6)


class Occluders:
    """the solid brushes, for 'is this point inside something'"""

    def __init__(self, solids):
        self.planes = []
        lo, hi = [], []
        for s in solids:
            v = s.verts()
            if not len(v):
                continue
            self.planes.append((np.array([f[0] for f in s.faces]), np.array([f[1] for f in s.faces]), s))
            lo.append(v.min(0)); hi.append(v.max(0))
        self.lo, self.hi = np.array(lo), np.array(hi)

    def inside(self, p, exclude=None, eps=0.05):
        cand = np.where(((self.lo - eps) <= p).all(1) & (p <= (self.hi + eps)).all(1))[0]
        for i in cand:
            n, d, s = self.planes[i]
            if s is exclude:
                continue
            if (n @ p - d < -eps).all():
                return True
        return False

    def inside_all(self, P, exclude=None, eps=0.05):
        """whether every point of P (m, 3) is inside something: inside() for all of them at once"""
        P = np.asarray(P)
        if not self.inside(P[0], exclude, eps):
            return False
        lo, hi = P.min(0), P.max(0)
        hit = np.zeros(len(P), bool)
        for i in np.where(((self.lo - eps) <= hi).all(1) & (lo <= (self.hi + eps)).all(1))[0]:
            n, d, s = self.planes[i]
            if s is exclude:
                continue
            box = ((self.lo[i] - eps) <= P).all(1) & (P <= (self.hi[i] + eps)).all(1) & ~hit
            if box.any():
                hit[box] = (P[box] @ n.T - d < -eps).all(1)
                if hit.all():
                    return True
        return False


def ground_at(fields, p):
    if fields is None:
        return -1e9
    X, Y, H = fields["X"], fields["Y"], fields["H"]
    i = int(np.clip(np.round((p[0] - X[0, 0]) / (X[0, 1] - X[0, 0])), 0, X.shape[1] - 1))
    j = int(np.clip(np.round((p[1] - Y[0, 0]) / (Y[1, 0] - Y[0, 0])), 0, X.shape[0] - 1))
    return float(H[j, i])


def seen_faces(solid, occ, fields):
    """indexes of the faces that can be seen"""
    out = []
    for i, (n, d, sh) in enumerate(solid.faces):
        if sh.startswith(TOOL):
            continue
        poly = mapfile.face_polygon(solid, i)
        if len(poly) < 3:
            continue
        c = poly.mean(0)
        if n[2] < -0.7 and poly[:, 2].max() <= ground_at(fields, c) + 2:
            continue  # on the ground
        pts = face_samples(poly, c)
        if occ.inside_all(np.array(pts) + 0.3 * n, exclude=solid) if FAST["on"] else \
                all(occ.inside(p + 0.3 * n, exclude=solid) for p in pts):
            COVERED["faces"] += 1
            continue  # covered by other brushes, all of it
        out.append(i)
    return out


COVERED = {"faces": 0}
FAST = {"on": False}  # fast_occlusion: the same test, all points of a face at once
SEED = {"position": False}  # position_seed


def position_random(p, lo, hi):
    """a random number seeded by a position (to a tenth of a unit)"""
    k = np.round(np.asarray(p, float) * 10).astype(np.int64) % 2 ** 20
    return np.random.default_rng([int(x) for x in k]).uniform(lo, hi)


def face_samples(poly, c, spacing=4.0, inset=0.25):
    """points all over a convex face polygon, every spacing units and up to inset from its edges (a face
    covered but for a strip along one edge must not be dropped)"""
    pts = [c]
    for k in range(1, len(poly) - 1):
        a, b, d = poly[0], poly[k], poly[k + 1]
        m = max(1, int(np.ceil(max(np.linalg.norm(b - a), np.linalg.norm(d - a), np.linalg.norm(d - b)) / spacing)))
        for u in range(m + 1):
            for w in range(m + 1 - u):
                p = a + (b - a) * u / m + (d - a) * w / m
                r = np.linalg.norm(p - c)
                pts.append(p + (c - p) * min(1.0, inset / r) if r > 1e-6 else p)
    return pts


def bevel_width(solid):
    v = solid.verts()
    ext = np.sort(v.max(0) - v.min(0))
    if len(solid.faces) == 6 and ext[1] <= 16 and ext[2] >= 40:
        return 0.22 * ext[0]  # posts and beams: hewn
    return float(np.clip(0.1 * ext[0] + 0.5, 0.5, 1.6))


SKIPPED = {"touched": 0, "seam": 0}  # edges left sharp, for the report


def build_solid_mesh(bm_mod, solid, seen, occ, min_edge, width):
    """bevelled mesh of one solid: list of (verts (n,3), faces, face index of each face)"""
    import bmesh
    bm = bmesh.new()
    vmap = {}
    face_of = []
    for i in range(len(solid.faces)):
        poly = mapfile.face_polygon(solid, i)
        if len(poly) < 3:
            continue
        vs = []
        for p in poly:
            k = tuple(np.round(p, 3))
            if k not in vmap:
                vmap[k] = bm.verts.new(p)
            vs.append(vmap[k])
        try:
            f = bm.faces.new(vs)
        except ValueError:
            continue
        f.material_index = i
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    seen_set = set(seen)
    edges = []
    w = min(width, 0.45 * min_edge)
    for e in bm.edges:
        if len(e.link_faces) != 2 or e.calc_length() < min_edge:
            continue
        i, j = (f.material_index for f in e.link_faces)
        if i not in seen_set or j not in seen_set:
            continue
        a, b = (np.array(v.co) for v in e.verts)
        ni, nj = solid.faces[i][0], solid.faces[j][0]
        n = (ni + nj) / np.linalg.norm(ni + nj)
        length = np.linalg.norm(b - a)
        along = (b - a) / length
        # another brush touches the edge anywhere along it: the bevel would open a sliver beside it
        # ... or stands on either face beside it (a chimney on its flared base): the bevel would cut a
        # groove under it. Probes: on each face, most of a bevel's width in from the edge, just above it.
        beside = []
        for nf, no in ((ni, nj), (nj, ni)):
            m = -(no - (no @ nf) * nf)
            if np.linalg.norm(m) > 1e-6:
                beside.append(0.8 * w * m / np.linalg.norm(m) + 0.3 * nf)
        ts = np.linspace(0, length, max(3, int(length / 4) + 1))
        if any(occ.inside(a + t * along + off, exclude=solid) for t in ts for off in [0.5 * n] + beside):
            SKIPPED["touched"] += 1
            continue
        # the edge runs on into a neighbour (a wall, roof or beam built of several brushes in a row): each
        # piece would cut its corner at the seam, leaving a notch. The neighbour skips its edge too.
        if any(occ.inside(p - 0.5 * ni - 0.5 * nj, exclude=solid) for p in (a - along, b + along)):
            SKIPPED["seam"] += 1
            continue
        edges.append(e)
    if edges and w > 0.15:
        bmesh.ops.bevel(bm, geom=edges + list({v for e in edges for v in e.verts}), offset=w,
                        offset_type="OFFSET", segments=1, profile=0.5, affect="EDGES", clamp_overlap=True)
    bm.normal_update()
    normals = np.array([f[0] for f in solid.faces])
    seen_idx = np.array(sorted(seen_set))
    out = []
    for f in bm.faces:
        fn = np.array(f.normal)
        if np.max(normals @ fn) > 0.999:
            k = int(np.argmax(normals @ fn))  # an original face
            if k not in seen_set:
                continue
        else:
            # a bevel face: the texture of the seen face nearest in direction. bmesh gives bevel faces the
            # material of any face at the corner, often an end face whose projection runs along the
            # bevel, which smears one texel column over it.
            k = int(seen_idx[np.argmax(normals[seen_idx] @ fn)])
        poly = np.array([v.co[:] for v in f.verts])
        area = 0.5 * np.linalg.norm(sum(np.cross(poly[q] - poly[0], poly[q + 1] - poly[0])
                                        for q in range(1, len(poly) - 1)))
        if area < 0.05 or np.linalg.norm(fn) < 0.5:
            continue
        out.append((poly, k, fn, len(edges)))
    bm.free()
    return out, len(edges)


def clip_half(poly, a, b):
    """the part of a convex 2D polygon left of the line a -> b"""
    out = []
    side = lambda p: (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    for k in range(len(poly)):
        p, q = poly[k], poly[(k + 1) % len(poly)]
        sp, sq = side(p), side(q)
        if sp >= 0:
            out.append(p)
        if (sp >= 0) != (sq >= 0):
            t = sp / (sp - sq)
            out.append(p + t * (q - p))
    return out


def area2(poly):
    return 0.5 * abs(sum(poly[k][0] * poly[k - 1][1] - poly[k - 1][0] * poly[k][1] for k in range(len(poly))))


def cut_coplanar(by_shader):
    """Where faces of two solids lie in one plane and face the same way, both would be drawn and flicker
    (z-fighting); q3map2 keeps one of them for brushes. Here the face of the solid that came first stays
    whole and the other loses the overlapping part (convex pieces, same texture projection).
    Returns the new by_shader and the area cut away."""
    entries = [(sh, e) for sh, es in by_shader.items() for e in es]
    # planes: same normal, then distances chained within 0.05 (rounding alone splits a plane at .5)
    by_normal = {}
    for idx, (sh, (poly, _, _, fn, sid)) in enumerate(entries):
        n = fn / np.linalg.norm(fn)
        by_normal.setdefault(tuple(np.round(n, 2)), []).append((float(n @ poly[0]), idx))
    groups = []
    for faces in by_normal.values():
        faces.sort()
        groups.append([faces[0][1]])
        for (d0, _), (d1, idx) in zip(faces, faces[1:]):
            if d1 - d0 > 0.05:
                groups.append([])
            groups[-1].append(idx)
    groups = [sorted(g) for g in groups]  # the earlier face wins, as before
    pieces = {idx: [entries[idx][1][0]] for idx in range(len(entries))}
    cut = 0.0
    for members in groups:
        if len({entries[i][1][4] for i in members}) < 2:
            continue
        for x, i in enumerate(members):
            poly_i, _, _, fn_i, sid_i = entries[i][1]
            n = fn_i / np.linalg.norm(fn_i)
            u = max((poly_i[(k + 1) % len(poly_i)] - poly_i[k] for k in range(len(poly_i))), key=np.linalg.norm)
            u = u - (u @ n) * n
            u /= np.linalg.norm(u)
            v = np.cross(n, u)
            o = poly_i[0]
            to2 = lambda P: [np.array([(q - o) @ u, (q - o) @ v]) for q in P]
            for j in members[:x]:  # the earlier faces win
                poly_j, _, _, fn_j, sid_j = entries[j][1]
                if sid_j == sid_i or np.dot(fn_j / np.linalg.norm(fn_j), n) < 0.999 \
                        or abs(n @ (poly_j[0] - o)) > 0.05:
                    continue
                B = to2(poly_j)
                B = [q for k, q in enumerate(B) if np.linalg.norm(q - B[k - 1]) > 1e-3]  # a zero-length edge clips nothing
                if len(B) < 3 or area2(B) < 1e-6:
                    continue
                if sum(B[k - 1][0] * B[k][1] - B[k][0] * B[k - 1][1] for k in range(len(B))) > 0:
                    B = B[::-1]  # clockwise; left of each edge is then outside B
                new = []
                for P in pieces[i]:
                    rest = to2(P)
                    a0 = area2(rest)
                    if a0 < 1e-6:
                        continue
                    out, inside = [], rest
                    for k in range(len(B)):
                        a, b = B[k], B[(k + 1) % len(B)]
                        part = clip_half(inside, a, b)  # outside this edge of B
                        if len(part) >= 3 and area2(part) > 1e-3:
                            out.append(part)
                        inside = clip_half(inside, b, a)
                        if len(inside) < 3:
                            break
                    if len(inside) >= 3 and area2(inside) > 1e-3:
                        cut += area2(inside)
                    else:
                        out = [rest]  # no overlap
                    new += [np.array([o + q[0] * u + q[1] * v for q in part]) for part in out]
                pieces[i] = new
    result = {}
    for idx, (sh, (poly, plane_n, tex, fn, sid)) in enumerate(entries):
        for P in pieces[idx]:
            if len(P) >= 3:
                result.setdefault(sh, []).append((P, plane_n, tex, fn, sid))
    return result, round(cut)


def frame_axes(n):
    """face frame: u along the face (horizontal), v up, n out"""
    up = np.array([0.0, 0.0, 1.0])
    u = np.cross(up, n)
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    return u, v


def board_tex(n, across, centre, trim):
    """texture of a board facing n whose short side runs along across: the texture's s axis across the
    board, centred on the clean plank column trim["plank"] (texels); grain along the board"""
    scale = trim["scale"]
    for rot in (0.0, 90.0):
        vecs = mapfile.texture_vecs(n, (0, 0, rot, scale, scale))
        sa = vecs[0, :3] / np.linalg.norm(vecs[0, :3])
        if abs(sa @ across) > 0.9:
            break
    shift_s = trim["plank"] - vecs[0, :3] @ centre
    shift_t = position_random(centre, 0, 300) if SEED["position"] else np.random.uniform(0, 300)
    return (float(shift_s), float(shift_t), rot, scale, scale)


def opening_trims(solid, i, trim, kind):
    """boards around a window or door face i: sides, header, (window) sill"""
    n = solid.faces[i][0]
    if abs(n[2]) > 0.1:
        return []
    poly = mapfile.face_polygon(solid, i)
    u, v = frame_axes(n)
    c = poly.mean(0)
    pu, pv = (poly - c) @ u, (poly - c) @ v
    u0, u1, v0, v1 = pu.min(), pu.max(), pv.min(), pv.max()
    if u1 - u0 < 12 or v1 - v0 < 16:
        return []
    shader = trim["shader"]
    axes = np.array([u, v, n])
    tw, d = 3.0, 1.6  # board width, how far it stands out
    pieces = [((u0 - tw, v0, -4), (u0, v1, d)), ((u1, v0, -4), (u1 + tw, v1, d)),
              ((u0 - tw - 2, v1, -4), (u1 + tw + 2, v1 + 4, d + 0.6))]
    if kind == "window":
        pieces.append(((u0 - tw - 2, v0 - 3, -4), (u1 + tw + 2, v0, d + 2.4)))
    out = []
    for lo, hi in pieces:
        lo, hi = np.array(lo, float), np.array(hi, float)
        across = u if (hi[1] - lo[1]) > (hi[0] - lo[0]) else v
        centre = c + axes.T @ ((lo + hi) / 2)
        out.append(box_solid(c, axes, lo, hi, shader, board_tex(n, across, centre, trim)))
    return out


def corner_trims(faces, trim, occ):
    """corner boards where seen vertical wall faces meet at a convex corner; walls stacked from several
    brushes count as one: the height ranges of the face pairs along one corner line are joined"""
    ends = {}  # rounded (x, y) -> [(z0, z1, normal, face centre)]
    for poly, n in faces:
        if abs(n[2]) > 0.05 or np.ptp(poly[:, 2]) < 4:
            continue
        u, _ = frame_axes(n)
        pu = poly @ u
        if np.ptp(pu) < 4:
            continue  # (a wall's 8-unit end face is half of many outer corners)
        c = poly.mean(0)
        for end in (pu.argmin(), pu.argmax()):
            p = poly[end]
            key = (int(round(p[0])), int(round(p[1])))
            ends.setdefault(key, []).append((p[0], p[1], poly[:, 2].min(), poly[:, 2].max(), n, c, np.ptp(pu)))
    lines = {}  # (x, y, corner orientation) -> [(z0, z1)]
    for key, es in ends.items():
        for a in range(len(es)):
            for b in range(len(es)):
                xa, ya, za0, za1, na, ca, wa = es[a]
                xb, yb, zb0, zb1, nb, cb, wb = es[b]
                if abs(na @ nb) > 0.1 or np.cross(na, nb)[2] <= 0:
                    continue  # each corner once: b is 90 degrees counter-clockwise of a
                if na @ (cb - ca) > -1 or nb @ (ca - cb) > -1:
                    continue  # not convex
                z0, z1 = max(za0, zb0), min(za1, zb1)
                if z1 - z0 > 1 and max(wa, wb) >= 32 and min(wa, wb) >= trim.get("min_corner_face", 0):
                    k = (key, tuple(np.round(na, 2)), tuple(np.round(nb, 2)))
                    lines.setdefault(k, [(xa, ya, na, nb)]).append((z0, z1))
    out = []
    up = np.array([0.0, 0.0, 1.0])
    for k, (head, *zs) in lines.items():
        xa, ya, na, nb = head
        zs.sort()
        merged = [list(zs[0])]
        for z0, z1 in zs[1:]:
            if z0 <= merged[-1][1] + 1:
                merged[-1][1] = max(merged[-1][1], z1)
            else:
                merged.append([z0, z1])
        for z0, z1 in merged:
            if z1 - z0 < 48:
                continue
            P = np.array([xa, ya, 0.0])
            for t_, n_, ext in ((-nb, na, 1.2), (-na, nb, 0.0)):
                if not occ.inside(P + 2.5 * t_ - 0.5 * n_ + up * (z0 + z1) / 2):
                    continue  # a board only where the wall is behind it
                axes = np.array([t_, n_, up])
                lo, hi = np.array([-ext, -2.0, z0]), np.array([5.0, 1.2, z1])
                centre = P + axes.T @ ((lo + hi) / 2)
                out.append(box_solid(P, axes, lo, hi, trim["shader"], board_tex(n_, t_, centre, trim)))
    return out


def old_bottom(solid, fields, depth=16, tol=3):
    """the bottom height a brush had before terrain.sink_grounded lowered it by depth"""
    v = solid.verts()
    z = v[:, 2].min()
    if fields is None:
        return z
    bot = v[v[:, 2] < z + 1]
    c = np.median([ground_at({"X": fields["X"], "Y": fields["Y"], "H": fields["C"]}, p) for p in bot])
    return z + depth if abs(c - (z + depth)) <= tol else z


def tex_frame(n, tex):
    """(3, 3) matrix M and offset o with M @ p - o = (s, t, plane distance) on a face with normal n"""
    vecs = mapfile.texture_vecs(n, tex)
    return np.array([vecs[0, :3], vecs[1, :3], n]), np.array([-vecs[0, 3], -vecs[1, 3], 0.0])


def fit_crate(solid, i, size, zcut, tiles_11=False):
    """1.1 drew crate faces with the texture cut off at any edge (1.33 or 1.5 tiles). Refit face i so it
    shows whole tiles, as many as keep a tile near square, with 1.1's rotation and flips; with tiles_11 as
    many along each side as 1.1 drew there (rounded as 1.33 -> 1, 1.6 -> 2): one brush for a stack of crates
    two high and two wide (br_comanchecanyon) stays four crates, not one crate twice the size.
    Returns (tile counts, the face polygon above zcut) or None for a face that isn't axial."""
    n = solid.faces[i][0]
    if np.max(np.abs(n)) < 0.99:
        return None
    poly = mapfile.face_polygon(solid, i)
    if len(poly) < 3:
        return None
    if abs(n[2]) < 0.5:  # a side: the part above the old ground
        poly = np.array(clip_half_3d(poly, np.array([0.0, 0.0, 1.0]), zcut))
        if len(poly) < 3:
            return None
    _, _, rot, ss, st = solid.tex[i]
    vecs = mapfile.texture_vecs(n, (0, 0, rot, np.sign(ss) or 1.0, np.sign(st) or 1.0))
    raw = poly @ vecs[:, :3].T  # texels at scale 1, i.e. units
    L = np.ptp(raw, 0)
    if min(L) < 4:
        return None
    counts = [max(1, int(np.floor(L[0] / L[1] + 0.4))), max(1, int(np.floor(L[1] / L[0] + 0.4)))]
    if tiles_11:
        counts = [max(1, int(np.floor(L[k] / (abs(s) * size[k]) + 0.4))) for k, s in enumerate((ss, st))]
    scale = [(np.sign(ss) or 1.0) * L[0] / (counts[0] * size[0]), (np.sign(st) or 1.0) * L[1] / (counts[1] * size[1])]
    vecs = mapfile.texture_vecs(n, (0, 0, rot, scale[0], scale[1]))
    st0 = (poly @ vecs[:, :3].T).min(0)
    solid.tex[i] = (float(-st0[0]), float(-st0[1]), rot, scale[0], scale[1])
    return counts, poly


def clip_half_3d(poly, m, z):
    """the part of a convex polygon where m . p >= z"""
    out = []
    for k in range(len(poly)):
        p, q = poly[k], poly[(k + 1) % len(poly)]
        sp, sq = m @ p - z, m @ q - z
        if sp >= 0:
            out.append(p)
        if (sp >= 0) != (sq >= 0):
            out.append(p + sp / (sp - sq) * (q - p))
    return out


def prism_solid(poly, n, z0, z1, shader, tex, side_tex):
    """a solid standing on the convex polygon poly (in a plane with normal n) from z0 to z1 along n;
    side_tex(normal) gives (shader, tex) of a side"""
    d = float(n @ poly[0])
    faces, texes = [(n, d + z1, shader), (-n, -(d + z0), shader)], [tex, tex]
    c = poly.mean(0)
    for k in range(len(poly)):
        e = poly[(k + 1) % len(poly)] - poly[k]
        if np.linalg.norm(e) < 1e-3:
            continue
        m = np.cross(e, n)
        m /= np.linalg.norm(m)
        if m @ (poly[k] - c) < 0:
            m = -m
        sh, tx = side_tex(m)
        faces.append((m, float(m @ poly[k]), sh))
        texes.append(tx)
    return Solid(faces, texes)


def crate_boards(solid, i, counts, size, layout, poly=None):
    """the frame and brace of each tile of crate face i as boards standing out of it: the parts the
    texture paints, raised, with the same texture on top. The tiles fill the face's box in texture space;
    where the face (poly, fit_crate's) does not fill it (a crate turned in plan, whose top is a turned
    square; a gable) the boards are cut to the face, and a piece left with under a quarter of its board
    goes (a sliver along the edge)"""
    n, _, shader = solid.faces[i]
    M, o = tex_frame(n, solid.tex[i])
    d = n @ mapfile.face_polygon(solid, i)[0]
    Minv = np.linalg.inv(M)
    edges = []  # (inward normal in the face plane, distance) of each edge of a face that doesn't fill its box
    if poly is not None and len(poly) >= 3:
        st = (poly @ M.T - o)[:, :2]
        area = 0.5 * abs(np.dot(st[:, 0], np.roll(st[:, 1], -1)) - np.dot(st[:, 1], np.roll(st[:, 0], -1)))
        if area < 0.995 * np.prod(np.ptp(st, 0)):
            c = poly.mean(0)
            for a, b in zip(poly, np.roll(poly, -1, 0)):
                m = np.cross(n, b - a)
                if np.linalg.norm(m) < 1e-6:
                    continue
                m /= np.linalg.norm(m)
                m = m if m @ (c - a) > 0 else -m
                edges.append((m, float(m @ a)))
    tile_units = np.array([np.linalg.norm(Minv[:, 0]) * size[0], np.linalg.norm(Minv[:, 1]) * size[1]])
    depth = float(np.clip(layout["depth"] * min(tile_units), 0.8, 2.2))

    def side_tex(m):  # a board's sides carry its top's texture, projected along the face normal (proj)
        return shader, solid.tex[i]

    P, R = layout["post"], layout["rail"]
    rect = lambda u0, v0, u1, v1: [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    parts = [(rect(0, 0, P, 1), 1.0), (rect(1 - P, 0, 1, 1), 1.0),
             (rect(P, 0, 1 - P, R), 1.0), (rect(P, 1 - R, 1 - P, 1), 1.0)]
    if layout.get("brace"):  # (a frame without one: crate3)
        (a0, b0), (a1, b1), B = *layout["brace"], layout["brace_width"]
        # the brace: a band along its line, its ends tucked under the frame (it stands out a little less)
        t = np.array([a1 - a0, b1 - b0]) / np.hypot(a1 - a0, b1 - b0)
        q = np.array([-t[1], t[0]]) * B / 2
        band = [np.array([a0, b0]) - 0.2 * t + q, np.array([a1, b1]) + 0.2 * t + q,
                np.array([a1, b1]) + 0.2 * t - q, np.array([a0, b0]) - 0.2 * t - q]
        # (clip_half keeps the left of a -> b): u > P/2, u < 1 - P/2, v > R/2, v < 1 - R/2
        for a, b in (((P / 2, 1), (P / 2, 0)), ((1 - P / 2, 0), (1 - P / 2, 1)),
                     ((0, R / 2), (1, R / 2)), ((1, 1 - R / 2), (0, 1 - R / 2))):
            if len(band) >= 3:
                band = clip_half(band, np.array(a, float), np.array(b, float))
        parts.append(([tuple(p) for p in band], 0.75))
    out = []
    for ts in range(counts[0]):
        for tt in range(counts[1]):
            for uv, rel in parts:
                if len(uv) < 3:
                    continue
                pts = np.array([Minv @ (np.array([(ts + u) * size[0], (tt + v) * size[1], d]) + o) for u, v in uv])
                if edges:
                    span = lambda q: sum(np.linalg.norm(np.cross(q[k] - q[0], q[k + 1] - q[0]))  # noqa: E731
                                         for k in range(1, len(q) - 1))
                    whole = span(pts)
                    for m, e in edges:
                        if len(pts) >= 3:
                            pts = np.array(clip_half_3d(pts, m, e))
                    if len(pts) < 3 or span(pts) < 0.25 * whole:
                        continue
                board = prism_solid(pts, n, -0.5, depth * rel, shader, solid.tex[i], side_tex)
                board.proj = n
                out.append(board)
    return out


def band_boards(solid, i, size, layout):
    """the bands face i's texture paints across each tile (layout["s"]: bands of s, running along t; "t":
    bands of t) as boards standing out of it, cut to the face where 1.1 drew them; a band the face's edge cuts
    to less than 0.6 of its width is left out, and so is a face narrower than layout["min_face"] units (the
    ends of walls, whose texture runs on from the next face, if at all)"""
    n, _, shader = solid.faces[i]
    poly = mapfile.face_polygon(solid, i)
    if len(poly) < 3:
        return []
    u, v = frame_axes(n) if abs(n[2]) < 0.9 else (np.array([1.0, 0, 0]), np.array([0, 1.0, 0]))
    if min(np.ptp(poly @ u), np.ptp(poly @ v)) < layout.get("min_face", 0):
        return []
    M, o = tex_frame(n, solid.tex[i])
    Minv = np.linalg.inv(M)
    tile_units = np.array([np.linalg.norm(Minv[:, 0]) * size[0], np.linalg.norm(Minv[:, 1]) * size[1]])
    depth = float(np.clip(layout["depth"] * min(tile_units), 0.8, 2.2))

    def side_tex(m):  # as crate_boards: the sides carry the top's texture, projected along the face normal
        return shader, solid.tex[i]

    out = []
    for axis, key in ((0, "s"), (1, "t")):
        m = M[axis]
        tex = (poly @ m - o[axis]) / size[axis]  # tile units
        for k in range(int(np.floor(tex.min())), int(np.ceil(tex.max()))):
            for a, b in layout.get(key, []):
                lo, hi = (k + a) * size[axis] + o[axis], (k + b) * size[axis] + o[axis]
                part = clip_half_3d(poly, m, lo)
                part = clip_half_3d(part, -m, -hi) if len(part) >= 3 else []
                if len(part) < 3:
                    continue
                part = np.array(part)
                if np.ptp(part @ m) < 0.6 * (hi - lo):
                    continue
                board = prism_solid(part, n, -0.5, depth, shader, solid.tex[i], side_tex)
                board.proj = n
                out.append(board)
    return out


def grid_cells(poly, n, cell):
    """a convex face cut along a grid of `cell` units in its plane: a vertex alpha needs vertices"""
    u, v = frame_axes(n) if abs(n[2]) < 0.9 else (np.array([1.0, 0, 0]), np.array([0, 1.0, 0]))
    out = [poly]
    for axis in (u, v):
        x = poly @ axis
        cuts = np.arange(np.floor(x.min() / cell) + 1, np.ceil(x.max() / cell)) * cell
        pieces = []
        for P in out:
            rest = P
            for c in cuts:
                below = clip_half_3d(rest, -axis, -c)
                if len(below) >= 3:
                    pieces.append(np.array(below))
                rest = clip_half_3d(rest, axis, c)
                if len(rest) < 3:
                    break
            if len(rest) >= 3:
                pieces.append(np.array(rest))
        out = pieces
    return out


def value_noise(p, wavelength, seed):
    """smooth noise in -1..1 over 3D points: random values on a lattice, interpolated smoothly"""
    q = p / wavelength
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)

    def lattice(di):
        k = (i + di) * np.array([73856093, 19349663, 83492791])
        h = (k[:, 0] ^ k[:, 1] ^ k[:, 2] ^ seed * 2654435761) & 0xFFFFFFFF
        return (h * 2.3283064365386963e-10) * 2 - 1

    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * \
                    (f[:, 2] if dz else 1 - f[:, 2])
                out = out + w * lattice(np.array([dx, dy, dz]))
    return out


def weathering(V, cfg):
    """vertex alpha of weathered patches: octaves of noise, cut softly so that about `cover` of the vertices
    (the cells are even, so of the area) are touched and a third of that fully: a fixed threshold left
    whole roofs inside one patch or outside all"""
    n = sum(wt * value_noise(V, wl, k + 1) for k, (wl, wt) in enumerate(cfg["noise"]))
    lo, hi = np.quantile(n, [1 - cfg["cover"], 1 - cfg["cover"] / 3])
    return np.clip((n - lo) / (hi - lo), 0, 1) * cfg["strength"]


def main():
    cfg = json.load(open(sys.argv[1]))
    np.random.seed(11)
    FAST["on"] = cfg.get("fast_occlusion", False)
    SEED["position"] = cfg.get("position_seed", False)
    out = Path(cfg["out"])
    out.mkdir(parents=True, exist_ok=True)
    shaders = Shaders(cfg["paks"])
    text = Path(cfg["map"]).read_text()
    fields = np.load(cfg["fields"]) if cfg.get("fields") else None
    skip = set(cfg.get("skip_shaders", []))
    brushes = mapfile.world_brushes(text)

    # tool brushes that hide nothing; a map can name more (not_occluders: dm_alamo_2's lightgrid brush
    # spans the whole map)
    unseen = ("common/clip", "common/botclip", "common/hint", "common/skip", "common/clusterportal",
              "common/trigger") + tuple(cfg.get("not_occluders", ()))

    def opaque(b):
        return not any(s for s in set(b.shaders) if not s.startswith(TOOL) and not shaders.suitable(s)) \
            and not all(s.startswith(unseen) for s in b.shaders)

    boxes = [(np.array(a, float), np.array(z, float)) for a, z in cfg.get("skip_boxes", [])]

    def boxed(b):
        v = b.verts()
        return len(v) and any((v >= a).all() and (v <= z).all() for a, z in boxes)

    def convertible(b):
        seen = [s for s in b.shaders if not s.startswith(TOOL)]
        return seen and not (set(seen) & skip) and all(shaders.suitable(s) for s in seen) \
            and not any(s.startswith(HIDDEN) for s in seen) \
            and not (boxes and boxed(b))  # HIDDEN: another generator's (palisade walls)

    occ_solids = [b for b in brushes if opaque(b) and not (set(b.shaders) & skip)] + \
                 [b for b in brushes if set(b.shaders) & skip and opaque(b)]
    occ = Occluders(occ_solids)
    todo = [b for b in brushes if convertible(b)]

    # crates: whole texture tiles on each face, then the painted frame and brace raised as boards
    # (crates["tiles_11"]: as many tiles along each side as 1.1 drew, see fit_crate)
    crates = cfg.get("crates", {"shaders": []})
    fits = {}
    for b in todo:
        if not set(b.shaders) & set(crates["shaders"]):
            continue
        zc = old_bottom(b, fields)
        fits[id(b)] = {i: fit_crate(b, i, shaders.size(sh), zc, crates.get("tiles_11", False))
                       for i, (n, _, sh) in enumerate(b.faces) if sh in crates["shaders"] and n[2] > -0.5}

    # trims
    trims = []
    win, door = re.compile(cfg["window"], re.I), re.compile(cfg["door"], re.I)
    trim = cfg["trim"]
    walls, not_walls = re.compile(cfg["wall"], re.I), re.compile(cfg["not_wall"], re.I)
    for b in todo:
        for i, (_, _, sh) in enumerate(b.faces):
            kind = "window" if win.search(sh) else "door" if door.search(sh) else None
            if kind:
                trims += opening_trims(b, i, trim, kind)

    import bpy  # noqa: F401  (bmesh needs Blender)
    by_shader = {}
    report = {"brushes": len(todo), "bevelled_edges": 0}
    wall_faces = []
    boards = []
    for group, solids in (("brush", todo), ("trim", trims)):
        for s in solids:
            seen = seen_faces(s, occ, fields)
            if not seen:
                continue
            min_edge = cfg["bevel_min_edge"]
            if id(s) in fits:
                for i in seen:
                    if fits[id(s)].get(i):
                        # a shader's own layout (crates["layouts"]), else the common one
                        layout = crates.get("layouts", {}).get(s.faces[i][2], crates["layout"])
                        counts, poly = fits[id(s)][i]
                        boards += crate_boards(s, i, counts, shaders.size(s.faces[i][2]), layout, poly)
                        min_edge = 1e9  # the boards cover its edges
            for i in (seen if group == "brush" and cfg.get("bands") else []):
                lay = cfg["bands"].get(s.faces[i][2])
                if lay and s.faces[i][0][2] > -0.5:
                    found = band_boards(s, i, shaders.size(s.faces[i][2]), lay)
                    boards += found
                    report["band_boards"] = report.get("band_boards", 0) + len(found)
                    min_edge = 1e9 if found else min_edge  # a band's end would hang over a bevel
            parts, ne = build_solid_mesh(None, s, seen, occ, min_edge, bevel_width(s))
            report["bevelled_edges"] += ne
            for poly, k, fn, _ in parts:
                sh = s.faces[k][2]
                by_shader.setdefault(sh, []).append((poly, s.faces[k][0], s.tex[k], fn, id(s)))
            if group == "brush":
                # corners are found on the faces before bevelling, whose ends meet
                wall_faces += [(mapfile.face_polygon(s, k), s.faces[k][0]) for k in seen
                               if walls.search(s.faces[k][2]) and not not_walls.search(s.faces[k][2])]
    # corner boards, from the seen wall faces of all brushes
    corners = corner_trims(wall_faces, trim, occ)
    for s in corners:
        seen = seen_faces(s, occ, fields)
        parts, _ = build_solid_mesh(None, s, seen, occ, cfg["bevel_min_edge"], bevel_width(s))
        for poly, k, fn, _ in parts:
            by_shader.setdefault(s.faces[k][2], []).append((poly, s.faces[k][0], s.tex[k], fn, id(s)))
    # crate boards: the other boards cover a rail's ends; edges are bevelled as if the boards were apart
    occ_boards = Occluders(occ_solids + boards)
    for s in boards:
        seen = seen_faces(s, occ_boards, fields)
        parts, _ = build_solid_mesh(None, s, seen, occ, cfg["bevel_min_edge"], bevel_width(s))
        for poly, k, fn, _ in parts:
            by_shader.setdefault(s.faces[k][2], []).append((poly, s.proj, s.tex[k], fn, id(s)))
    report["crate_faces"] = sum(1 for f in fits.values() for v in f.values() if v)
    report["crate_boards"] = len(boards)
    report["bevel_skipped"] = dict(SKIPPED)
    report["covered_faces"] = COVERED["faces"]
    report["trims"] = len(trims)
    report["corner_boards"] = len(corners)

    by_shader, report["coplanar_cut"] = cut_coplanar(by_shader)
    models, tris = [], 0
    weather = cfg.get("weather", {"shaders": {}})
    for idx, (sh, polys) in enumerate(sorted(by_shader.items())):
        w, h = shaders.size(sh)
        # a shader's own settings, given as {"shader": ..., "cell": ..., ...} instead of the shader's name
        wcfg = weather["shaders"].get(sh)
        wcfg = dict(weather, **wcfg) if isinstance(wcfg, dict) else dict(weather, shader=wcfg)
        # weathered: the shader's faces that look up at least min_up (roofs, not the walls of the same boards)
        up = wcfg.get("min_up", -2) if sh in weather["shaders"] else 2
        for weathered in (False, True):
            V, F, UV, N = [], [], [], []
            for poly, plane_n, tex, fn, _ in polys:
                if (fn[2] >= up) != weathered:
                    continue
                vec = mapfile.texture_vecs(plane_n, tex)
                for piece in (grid_cells(poly, fn, wcfg["cell"]) if weathered else [poly]):
                    base = len(V)
                    for p in piece:
                        V.append(p)
                        st = vec[:, :3] @ p + vec[:, 3]
                        UV.append((st[0] / w, st[1] / h))
                        N.append(fn)
                    for k in range(1, len(piece) - 1):
                        F.append((base, base + k, base + k + 1))
            if not F:
                continue
            V, F, UV, N = np.array(V), np.array(F), np.array(UV), np.array(N)
            if weathered:  # weathered patches: a vertex alpha for the shader's darkening second stage
                name = f"bld_{idx:02d}.ply"
                tris += write_ply(out / name, V, F, UV, weathering(V, wcfg), N)
                models.append({"model": name, "shader": wcfg["shader"]})
            else:
                name = f"bld_{idx:02d}.obj"
                tris += write_obj(out / name, V, F, "m", UV, N)
                models.append({"model": name, "shader": sh})
    report["tris"] = tris
    converted = [b.span for b in todo]
    (out / "buildings.json").write_text(json.dumps({"report": report, "models": models,
                                                    "brushes": converted}, indent=1))
    print(json.dumps(report))


if __name__ == "__main__":
    main()
