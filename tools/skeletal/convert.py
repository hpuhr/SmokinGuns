"""Turn an MD3 body part and its Dem Bones fit into a skeletal IQM with the same frames.

usage: convert.py part.md3 fit.in fit.out rest_frame out.iqm material
"""
import sys
import numpy as np
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import md3, iqm, fitio, prep, tessellate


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


def tag_rotation(axes):
    """Bone rotation whose tag, as Daemon's RE_LerpTagET reads it, has these MD3 tag axes.

    RE_LerpTagET sets tag axis 0, 1, 2 to the bone's axis 2, 0, 1."""
    return np.stack([axes[..., 1, :], axes[..., 2, :], axes[..., 0, :]], axis=-1)  # columns


def convert(md3path, fit_in, fit_out, rest, out, material, level=1):
    """material is the texture of the mesh where no skin gives one, such as models/x/x_lower.tga.
    level > 1 splits each triangle into level x level on a curved surface (tessellate.py)."""
    model = md3.read(md3path)
    surf = model['surfaces'][0]
    first, inv = prep.weld(surf['xyz'])
    u, v, _ = fitio.read_in(fit_in)
    w, m = fitio.read_out(fit_out)
    nb, nf = w.shape[0], m.shape[0]
    assert nf == model['nframes']

    # Bone pivots at the weighted centroid of their vertices in the rest pose.
    pivot = (w @ u) / w.sum(1, keepdims=True)

    joints = [('root', -1, (0, 0, 0), (0, 0, 0, 1))]
    joints += [('bone%02d' % j, 0, tuple(pivot[j]), (0, 0, 0, 1)) for j in range(nb)]
    tagnames = model['tagnames']
    joints += [(t, 0, (0, 0, 0), (0, 0, 0, 1)) for t in tagnames]
    nj = len(joints)

    rot = m[..., :3].astype(np.float64)                    # frames, bones, 3, 3
    trans = m[..., 3].astype(np.float64) + np.einsum('fbij,bj->fbi', rot, pivot)
    poses = np.zeros((nf, nj, 8))
    poses[:, :, 6] = 1
    poses[:, :, 7] = 1
    poses[:, 1:1 + nb, 0:3] = trans
    poses[:, 1:1 + nb, 3:7] = iqm.quat_from_matrix(rot)
    for i, t in enumerate(tagnames):
        tag = model['tags'][t]
        poses[:, 1 + nb + i, 0:3] = tag[:, 0]
        # Some tags have scaled axes, but engines normalize tag axes, so the scale was never used.
        axes = tag[:, 1:4].astype(np.float64)
        axes /= np.linalg.norm(axes, axis=2, keepdims=True)
        poses[:, 1 + nb + i, 3:7] = iqm.quat_from_matrix(tag_rotation(axes))
    poses[:, :, 3:7] = iqm.continuous(poses[:, :, 3:7])

    # Vertices: every MD3 vertex, with the weights of its welded vertex.
    wpad = np.concatenate([w, np.zeros((max(0, 4 - nb), w.shape[1]), w.dtype)])
    order = np.argsort(-wpad, axis=0)[:4]                   # 4, welded vertices
    top = np.take_along_axis(wpad, order, 0)
    top = top / top.sum(0, keepdims=True)
    q = np.floor(top * 255 + 0.5).astype(int)
    q[0] += 255 - q.sum(0)
    idx = (order + 1).T[inv]                                # joints, skipping the root
    wts = q.T[inv]
    idx[wts == 0] = 0
    pos = u[inv].astype(np.float64)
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
    print(out, size, 'bytes,', nb, 'bones,', len(tagnames), 'tags,', nf, 'frames,', len(pos), 'vertices,', len(tri), 'triangles')
    return pivot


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


if __name__ == '__main__':
    convert(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5], sys.argv[6])
