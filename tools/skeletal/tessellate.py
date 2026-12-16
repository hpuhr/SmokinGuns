"""Split each triangle of a skinned mesh into level x level triangles on a curved PN triangle.

PN triangles (Vlachos et al. 2001) bulge each triangle out along the normals of its corners, so a
coarse mesh gets round silhouettes, while the corners stay where they were. The texture coordinates
are interpolated linearly, so the textures map as before, and the skin weights are interpolated and
cut to the 4 largest.

A point on an edge depends only on the two ends of the edge, and those come from the welded
vertices, so the two triangles at a texture seam get the same points and the mesh has no cracks.
Where the normals at one place disagree, such as on both sides of a thin brim or at a hard edge,
the surface stays flat at that vertex. The shading normals come from the corners of each triangle,
so hard edges stay hard.
"""
import numpy as np


def _control_points(p, n):
    """Cubic Bezier control points of PN triangles, for arrays of corners p and normals n
    (triangles, 3 corners, 3). A zero normal keeps the surface flat at that corner."""
    def side(i, j):
        w = ((p[:, j] - p[:, i]) * n[:, i]).sum(1, keepdims=True)
        return (2 * p[:, i] + p[:, j] - w * n[:, i]) / 3
    b = {(0, 1): side(0, 1), (1, 0): side(1, 0), (1, 2): side(1, 2),
         (2, 1): side(2, 1), (2, 0): side(2, 0), (0, 2): side(0, 2)}
    e = sum(b.values()) / 6
    v = p.sum(1) / 3
    b['center'] = e + (e - v) / 2
    return b


def _point(p, b, bary):
    """The PN triangle point at barycentric coordinates bary (3,) of corners 0, 1, 2."""
    a0, a1, a2 = bary
    return (p[:, 0] * a0 ** 3 + p[:, 1] * a1 ** 3 + p[:, 2] * a2 ** 3
            + 3 * (b[0, 1] * a0 * a0 * a1 + b[1, 0] * a0 * a1 * a1
                   + b[1, 2] * a1 * a1 * a2 + b[2, 1] * a1 * a2 * a2
                   + b[2, 0] * a2 * a2 * a0 + b[0, 2] * a2 * a0 * a0)
            + 6 * b['center'] * a0 * a1 * a2)


def _normal(p, n, bary):
    """The quadratic PN normal at bary."""
    def mid(i, j):
        d = p[:, j] - p[:, i]
        v = 2 * (d * (n[:, i] + n[:, j])).sum(1, keepdims=True) / np.maximum((d * d).sum(1, keepdims=True), 1e-12)
        m = n[:, i] + n[:, j] - v * d
        return m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-12)
    a0, a1, a2 = bary
    r = (n[:, 0] * a0 * a0 + n[:, 1] * a1 * a1 + n[:, 2] * a2 * a2
         + mid(0, 1) * a0 * a1 + mid(1, 2) * a1 * a2 + mid(2, 0) * a2 * a0)
    return r / np.maximum(np.linalg.norm(r, axis=1, keepdims=True), 1e-12)


def _top4(weights):
    """Dense weights (vertices, joints) to 4 joint indices and weights that add up to 255."""
    order = np.argsort(-weights, axis=1)[:, :4]
    top = np.take_along_axis(weights, order, 1)
    top /= top.sum(1, keepdims=True)
    q = np.floor(top * 255 + 0.5).astype(int)
    q[:, 0] += 255 - q.sum(1)
    order[q == 0] = 0
    return order, q


def tessellate(pos, nrm, uv, idx, wts, tri, weld, level):
    """pos, nrm, uv: per vertex. idx, wts: 4 joints and weights out of 255 per vertex. tri: corner
    vertices. weld: the welded vertex of each vertex. Returns the same arrays for the new mesh,
    whose first vertices are the old ones."""
    if level <= 1:
        return pos, nrm, uv, idx, wts, tri
    nv = len(pos)
    nw = weld.max() + 1
    # One position and normal per welded vertex: the normals of a seam are averaged.
    wpos = np.zeros((nw, 3))
    wpos[weld] = pos
    wnrm = np.zeros((nw, 3))
    np.add.at(wnrm, weld, nrm)
    wnrm /= np.maximum(np.linalg.norm(wnrm, axis=1, keepdims=True), 1e-12)
    # flat where the normals of a welded vertex point more than 60 degrees apart
    agree = np.ones(nw)
    np.minimum.at(agree, weld, (nrm * wnrm[weld]).sum(1))
    wnrm[agree < 0.5] = 0
    joints = max(int(idx.max()) + 1, 4)   # _top4 takes 4 columns
    dense = np.zeros((nv, joints))
    np.add.at(dense, (np.repeat(np.arange(nv), 4), idx.ravel()), wts.ravel() / 255.0)

    # The barycentric grid of one triangle: (i, j, k) / level with i + j + k = level.
    grid = [(i, j, level - i - j) for i in range(level, -1, -1) for j in range(level - i, -1, -1)]
    where = {g: n for n, g in enumerate(grid)}

    new_pos, new_nrm, new_uv, new_w = [pos], [nrm], [uv], [dense]
    keys = {}            # (vertex a, vertex b, step from a) or (triangle, grid point) to new vertex
    count = nv
    ids = np.zeros((len(tri), len(grid)), int)

    def add(p, n, t, w):
        nonlocal count
        new_pos.append(p[None]); new_nrm.append(n[None]); new_uv.append(t[None]); new_w.append(w[None])
        count += 1
        return count - 1

    for f, corners in enumerate(tri):
        wc = weld[corners]
        for g, (i, j, k) in enumerate(grid):
            nonzero = [c for c, a in enumerate((i, j, k)) if a]
            if len(nonzero) == 1:
                ids[f, g] = corners[nonzero[0]]
                continue
            if len(nonzero) == 2:
                c0, c1 = nonzero
                steps = (i, j, k)
                # canonical order of the edge by welded vertex, so both sides compute the same point
                if (wc[c0], corners[c0]) > (wc[c1], corners[c1]):
                    c0, c1 = c1, c0
                key = (corners[c0], corners[c1], steps[c1])
                if key in keys:
                    ids[f, g] = keys[key]
                    continue
                a, b = wc[c0], wc[c1]
                p = np.stack([wpos[a], wpos[b], wpos[b]])[None]
                n = np.stack([wnrm[a], wnrm[b], wnrm[b]])[None]
                cp = _control_points(p, n)
                bary = (steps[c0] / level, steps[c1] / level, 0.0)
                pt = _point(p, cp, bary)[0]
                nm = _normal(pos[[corners[c0], corners[c1], corners[c1]]][None],
                             nrm[[corners[c0], corners[c1], corners[c1]]][None], bary)[0]
                t = (uv[corners[c0]] * steps[c0] + uv[corners[c1]] * steps[c1]) / level
                w = (dense[corners[c0]] * steps[c0] + dense[corners[c1]] * steps[c1]) / level
                keys[key] = ids[f, g] = add(pt, nm, t, w)
                continue
            p = wpos[wc][None]
            n = wnrm[wc][None]
            bary = (i / level, j / level, k / level)
            pt = _point(p, _control_points(p, n), bary)[0]
            nm = _normal(pos[corners][None], nrm[corners][None], bary)[0]
            t = (uv[corners] * np.array(bary)[:, None]).sum(0)
            w = (dense[corners] * np.array(bary)[:, None]).sum(0)
            ids[f, g] = add(pt, nm, t, w)

    tris = []
    for i in range(level):            # rows away from corner 0
        for j in range(level - i):
            # the grid points (a, b, c) with a = level - i - ... ; use counts of corners 1 and 2
            def at(c1, c2):
                return where[(level - c1 - c2, c1, c2)]
            p0, p1, p2 = at(i, j), at(i + 1, j), at(i, j + 1)
            tris.append((p0, p1, p2))
            if j < level - i - 1:
                tris.append((p1, at(i + 1, j + 1), p2))
    tris = np.array(tris)
    out_tri = ids[:, tris].reshape(-1, 3)
    pos2 = np.concatenate(new_pos)
    idx2, wts2 = _top4(np.concatenate(new_w))
    return pos2, np.concatenate(new_nrm), np.concatenate(new_uv), idx2, wts2, out_tri
