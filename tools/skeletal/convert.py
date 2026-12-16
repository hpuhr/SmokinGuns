"""Turn an MD3 body part and its skeleton (rig.py) into a skeletal IQM with the same frames."""
import sys
import numpy as np
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import md3, iqm, prep, rig, tessellate


def tangents(pos, uv, nrm, tri):
    """Per-vertex tangents (xyz and handedness) from texture coordinates."""
    t = np.zeros_like(pos, np.float64)
    b = np.zeros_like(pos, np.float64)
    p0, p1, p2 = pos[tri[:, 0]], pos[tri[:, 1]], pos[tri[:, 2]]
    w0, w1, w2 = uv[tri[:, 0]], uv[tri[:, 1]], uv[tri[:, 2]]
    e1, e2 = p1 - p0, p2 - p0
    d1, d2 = w1 - w0, w2 - w0
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    r = np.where(np.abs(det) > 1e-12, 1.0 / np.where(det == 0, 1, det), 0.0)[:, None]
    sdir = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) * r
    tdir = (e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) * r
    for c in range(3):
        np.add.at(t, tri[:, c], sdir)
        np.add.at(b, tri[:, c], tdir)
    t -= nrm * (nrm * t).sum(1, keepdims=True)
    n = np.linalg.norm(t, axis=1, keepdims=True)
    fallback = np.cross(nrm, np.where(np.abs(nrm[:, 2:3]) < 0.9, [0, 0, 1], [1, 0, 0]))
    t = np.where(n > 1e-9, t / np.where(n == 0, 1, n), fallback / np.linalg.norm(fallback, axis=1, keepdims=True))
    w = np.where((np.cross(nrm, t) * b).sum(1) < 0, -1.0, 1.0)
    return np.concatenate([t, w[:, None]], 1)


def hit_joints(r):
    """Joints for the hit cylinders of 1.1: each hangs on its segment, at the start of the cylinder, with
    its x axis along the cylinder."""
    out = []
    for s, (q0, q1) in r.hit.items():
        x = (q1 - q0) / np.linalg.norm(q1 - q0)
        y = np.cross([0, 0, 1] if abs(x[2]) < 0.9 else [1, 0, 0], x)
        y /= np.linalg.norm(y)
        out.append((rig.HIT_PREFIX[r.part] + s, r.names.index(s), rig.mat(np.stack([x, y, np.cross(x, y)], -1), q0)))
    return out


def convert(md3path, r, rest, out, material, level=1):
    """Write the body part of md3path with the skeleton r (rig.build) as an IQM with the same frames.
    material is the texture of the mesh where no skin gives one, such as models/x/x_lower.tga.
    level > 1 splits each triangle into level x level on a curved surface (tessellate.py)."""
    model = md3.read(md3path)
    surf = model['surfaces'][0]
    first, inv = prep.weld(surf['xyz'])
    nf = model['nframes']
    assert r.pose.shape[0] == nf

    hits = hit_joints(r)
    names = r.names + [h[0] for h in hits]
    parent = r.parent + [h[1] for h in hits]
    bind = np.concatenate([np.array(r.bind), [r.bind[p] @ m for _, p, m in hits]])
    local = np.concatenate([r.local(), np.tile(np.array([m for _, _, m in hits]), (nf, 1, 1, 1))], 1)
    bind_local = bind.copy()
    for j, p in enumerate(parent):
        if p >= 0:
            bind_local[j] = np.linalg.inv(bind[p]) @ bind[j]
    joints = [(n, p, tuple(b[:3, 3]), tuple(iqm.quat_from_matrix(b[:3, :3])))
              for n, p, b in zip(names, parent, bind_local)]
    poses = np.zeros((nf, len(names), 8))
    poses[..., 0:3] = local[..., :3, 3]
    poses[..., 3:7] = iqm.continuous(iqm.quat_from_matrix(local[..., :3, :3]))
    poses[..., 7] = 1

    # Vertices: every MD3 vertex, with the weights of its welded vertex.
    w = r.weights.T                                          # joints, welded vertices
    order = np.argsort(-w, axis=0)[:4]
    top = np.take_along_axis(w, order, 0)
    top = top / top.sum(0, keepdims=True)
    q = np.floor(top * 255 + 0.5).astype(int)
    q[0] += 255 - q.sum(0)
    idx = order.T[inv]
    wts = q.T[inv]
    idx[wts == 0] = 0
    pos = surf['xyz'][rest][first][inv].astype(np.float64)
    nrm = surf['normal'][rest].astype(np.float64)
    pos, nrm, st, idx, wts, tri = tessellate.tessellate(pos, nrm, surf['st'].astype(np.float64), idx, wts,
                                                        surf['tri'], inv, level)
    tan = tangents(pos, st, nrm, tri)

    xyz = surf['xyz']
    bounds = np.concatenate([xyz.min(1), xyz.max(1)], 1)
    size = iqm.write(out,
                     meshes=[(surf['name'], material, 0, len(pos), 0, len(tri))],
                     positions=pos, texcoords=st, normals=nrm, tangents=tan,
                     blendindexes=idx, blendweights=wts, triangles=tri,
                     joints=joints, poses=poses,
                     anims=[('all', 0, nf, 20.0, 0)], bounds=bounds)
    print(out, size, 'bytes,', len(names), 'joints,', nf, 'frames,', len(pos), 'vertices,', len(tri), 'triangles')


def convert_static(md3path, out, material, level=1):
    """An MD3 of one frame, such as a head, as an IQM whose vertices all hang on the root joint, with
    one frame of animation, so that the game loads it as the other parts."""
    model = md3.read(md3path)
    assert model['nframes'] == 1 and not model['tagnames'], md3path
    surf = model['surfaces'][0]
    _, inv = prep.weld(surf['xyz'])
    n = surf['xyz'].shape[1]
    idx = np.zeros((n, 4), int)
    wts = np.zeros((n, 4), int)
    wts[:, 0] = 255
    pos, nrm, st, idx, wts, tri = tessellate.tessellate(
        surf['xyz'][0].astype(np.float64), surf['normal'][0].astype(np.float64),
        surf['st'].astype(np.float64), idx, wts, surf['tri'], inv, level)
    tan = tangents(pos, st, nrm, tri)
    poses = np.zeros((1, 1, 8))
    poses[:, :, 6] = 1
    poses[:, :, 7] = 1
    xyz = surf['xyz']
    size = iqm.write(out,
                     meshes=[(surf['name'], material, 0, len(pos), 0, len(tri))],
                     positions=pos, texcoords=st, normals=nrm, tangents=tan,
                     blendindexes=idx, blendweights=wts, triangles=tri,
                     joints=[('root', -1, (0, 0, 0), (0, 0, 0, 1))], poses=poses,
                     anims=[('all', 0, 1, 20.0, 0)],
                     bounds=np.concatenate([xyz.min(1), xyz.max(1)], 1))
    print(out, size, 'bytes,', len(pos), 'vertices,', len(tri), 'triangles')


