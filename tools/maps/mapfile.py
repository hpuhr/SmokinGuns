"""Read and edit the brush text of a Quake 3 .map as q3map2 -convert writes it."""
import itertools, re
import numpy as np

FACE = re.compile(r"\( ([-\d.e]+) ([-\d.e]+) ([-\d.e]+) \) \( ([-\d.e]+) ([-\d.e]+) ([-\d.e]+) \) "
                  r"\( ([-\d.e]+) ([-\d.e]+) ([-\d.e]+) \) (\S+) ([-\d.e]+) ([-\d.e]+) ([-\d.e]+) ([-\d.e]+) ([-\d.e]+)")
BRUSH = re.compile(r"\t// brush \d+\n\t\{\n(.*?)\n\t\}\n", re.S)


class Brush:
    def __init__(self, text, span):
        self.text, self.span = text, span
        self.faces = []  # (normal, dist, shader)
        self.tex = []  # (shift s, shift t, rotation, scale s, scale t) of each face
        for m in FACE.finditer(text):
            p = np.array([float(v) for v in m.groups()[:9]]).reshape(3, 3)
            n = np.cross(p[2] - p[0], p[1] - p[0])  # Quake 3 winding: normal points out of the brush
            n /= np.linalg.norm(n)
            self.faces.append((n, float(n @ p[0]), m.group(10)))
            self.tex.append(tuple(float(v) for v in m.groups()[10:15]))
        self._verts = None

    @property
    def shaders(self):
        return [s for _, _, s in self.faces]

    def verts(self):
        """corner points of the brush, from the intersections of its planes"""
        if self._verts is None:
            pts = []
            for a, b, c in itertools.combinations(self.faces, 3):
                A = np.array([a[0], b[0], c[0]])
                if abs(np.linalg.det(A)) < 1e-6:
                    continue
                x = np.linalg.solve(A, [a[1], b[1], c[1]])
                if all(f[0] @ x <= f[1] + 0.01 for f in self.faces):
                    pts.append(x)
            v = np.unique(np.round(np.array(pts), 3), axis=0) if pts else np.zeros((0, 3))
            self._verts = v
        return self._verts

    def face_verts(self, i):
        n, d, _ = self.faces[i]
        v = self.verts()
        return v[np.abs(v @ n - d) < 0.01]


def world_brushes(text):
    """brushes of the worldspawn entity (entity 0) with their text spans"""
    start = text.index("// entity 0")
    end = text.find("// entity 1", start)
    end = len(text) if end < 0 else end
    return [Brush(m.group(0), (m.start(), m.end())) for m in BRUSH.finditer(text, start, end)]


def remove_spans(text, spans):
    out, last = [], 0
    for a, b in sorted(spans):
        out.append(text[last:a])
        last = b
    out.append(text[last:])
    return "".join(out)


def face_polygon(brush, i):
    """corners of face i, counter-clockwise seen from outside"""
    n = brush.faces[i][0]
    v = brush.face_verts(i)
    if len(v) < 3:
        return v
    c = v.mean(0)
    a = v[0] - c
    a /= np.linalg.norm(a)
    b = np.cross(n, a)
    ang = np.arctan2((v - c) @ b, (v - c) @ a)
    return v[np.argsort(ang)]


# Quake 3's texture projection of brush faces (q3map2 TextureAxisFromPlane / QuakeTextureVecs)
BASEAXIS = np.array([
    [0, 0, 1], [1, 0, 0], [0, -1, 0], [0, 0, -1], [1, 0, 0], [0, -1, 0],
    [1, 0, 0], [0, 1, 0], [0, 0, -1], [-1, 0, 0], [0, 1, 0], [0, 0, -1],
    [0, 1, 0], [1, 0, 0], [0, 0, -1], [0, -1, 0], [1, 0, 0], [0, 0, -1]], float)


def texture_vecs(normal, tex):
    """(2, 4) matrix: s, t in texels = vecs[:, :3] @ xyz + vecs[:, 3]"""
    shift_s, shift_t, rot, scale_s, scale_t = tex
    best, axis = 0.0, 0
    for i in range(6):
        d = normal @ BASEAXIS[i * 3]
        if d > best + 0.0001:
            best, axis = d, i
    vecs = [BASEAXIS[axis * 3 + 1].copy(), BASEAXIS[axis * 3 + 2].copy()]
    scale = [scale_s or 1.0, scale_t or 1.0]
    if rot == 0:
        sinv, cosv = 0.0, 1.0
    elif rot == 90:
        sinv, cosv = 1.0, 0.0
    elif rot == 180:
        sinv, cosv = 0.0, -1.0
    elif rot == 270:
        sinv, cosv = -1.0, 0.0
    else:
        sinv, cosv = np.sin(np.radians(rot)), np.cos(np.radians(rot))
    sv = 0 if vecs[0][0] else (1 if vecs[0][1] else 2)
    tv = 0 if vecs[1][0] else (1 if vecs[1][1] else 2)
    for i in range(2):
        ns = cosv * vecs[i][sv] - sinv * vecs[i][tv]
        nt = sinv * vecs[i][sv] + cosv * vecs[i][tv]
        vecs[i][sv], vecs[i][tv] = ns, nt
    out = np.zeros((2, 4))
    for i in range(2):
        out[i, :3] = vecs[i] / scale[i]
    out[:, 3] = [shift_s, shift_t]
    return out
