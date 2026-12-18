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
    trim          {"shader", "scale", "plank": texel column of a clean plank in the texture's image}
    window, door  regular expressions of the shaders of windows and doors
    wall, not_wall   shaders of building walls (corner boards go on their outer corners)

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
from terrain import write_obj  # noqa: E402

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
        pts = [c] + [c + 0.9 * (v - c) for v in poly]
        if all(occ.inside(p + 0.3 * n, exclude=solid) for p in pts):
            continue  # covered by other brushes
        out.append(i)
    return out


def bevel_width(solid):
    v = solid.verts()
    ext = np.sort(v.max(0) - v.min(0))
    if len(solid.faces) == 6 and ext[1] <= 16 and ext[2] >= 40:
        return 0.22 * ext[0]  # posts and beams: hewn
    return float(np.clip(0.1 * ext[0] + 0.5, 0.5, 1.6))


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
    for e in bm.edges:
        if len(e.link_faces) != 2 or e.calc_length() < min_edge:
            continue
        i, j = (f.material_index for f in e.link_faces)
        if i not in seen_set or j not in seen_set:
            continue
        a, b = (np.array(v.co) for v in e.verts)
        n = solid.faces[i][0] + solid.faces[j][0]
        n /= np.linalg.norm(n)
        if occ.inside((a + b) / 2 + 0.5 * n, exclude=solid):
            continue  # another brush touches this edge
        edges.append(e)
    w = min(width, 0.45 * min_edge)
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
    return (float(shift_s), float(np.random.uniform(0, 300)), rot, scale, scale)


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
                if z1 - z0 > 1 and max(wa, wb) >= 32:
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


def main():
    cfg = json.load(open(sys.argv[1]))
    np.random.seed(11)
    out = Path(cfg["out"])
    out.mkdir(parents=True, exist_ok=True)
    shaders = Shaders(cfg["paks"])
    text = Path(cfg["map"]).read_text()
    fields = np.load(cfg["fields"]) if cfg.get("fields") else None
    skip = set(cfg.get("skip_shaders", []))
    brushes = mapfile.world_brushes(text)

    def opaque(b):
        return not any(s for s in set(b.shaders) if not s.startswith(TOOL) and not shaders.suitable(s)) \
            and not all(s.startswith(("common/clip", "common/botclip", "common/hint", "common/skip",
                                      "common/clusterportal", "common/trigger")) for s in b.shaders)

    def convertible(b):
        seen = [s for s in b.shaders if not s.startswith(TOOL)]
        return seen and not (set(seen) & skip) and all(shaders.suitable(s) for s in seen) \
            and not any(s.startswith(HIDDEN) for s in seen)  # another generator's (palisade walls)

    occ = Occluders([b for b in brushes if opaque(b) and not (set(b.shaders) & skip)] +
                    [b for b in brushes if set(b.shaders) & skip and opaque(b)])
    todo = [b for b in brushes if convertible(b)]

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
    for group, solids in (("brush", todo), ("trim", trims)):
        for s in solids:
            seen = seen_faces(s, occ, fields)
            if not seen:
                continue
            parts, ne = build_solid_mesh(None, s, seen, occ, cfg["bevel_min_edge"], bevel_width(s))
            report["bevelled_edges"] += ne
            for poly, k, fn, _ in parts:
                sh = s.faces[k][2]
                by_shader.setdefault(sh, []).append((poly, s.faces[k][0], s.tex[k], fn))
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
            by_shader.setdefault(s.faces[k][2], []).append((poly, s.faces[k][0], s.tex[k], fn))
    report["trims"] = len(trims)
    report["corner_boards"] = len(corners)

    models, tris = [], 0
    for idx, (sh, polys) in enumerate(sorted(by_shader.items())):
        V, F, UV, N = [], [], [], []
        w, h = shaders.size(sh)
        for poly, plane_n, tex, fn in polys:
            vec = mapfile.texture_vecs(plane_n, tex)
            base = len(V)
            for p in poly:
                V.append(p)
                st = vec[:, :3] @ p + vec[:, 3]
                UV.append((st[0] / w, st[1] / h))
                N.append(fn)
            for k in range(1, len(poly) - 1):
                F.append((base, base + k, base + k + 1))
        name = f"bld_{idx:02d}.obj"
        tris += write_obj(out / name, np.array(V), np.array(F), "m", np.array(UV), np.array(N))
        models.append({"model": name, "shader": sh})
    report["tris"] = tris
    converted = [b.span for b in todo]
    (out / "buildings.json").write_text(json.dumps({"report": report, "models": models,
                                                    "brushes": converted}, indent=1))
    print(json.dumps(report))


if __name__ == "__main__":
    main()
