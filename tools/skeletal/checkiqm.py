"""Decode an IQM the way Daemon's loader does and compare it with the MD3 it came from.

usage: checkiqm.py file.iqm part.md3 [first:frames ...]
Prints vertex error per frame (skinned IQM against MD3) and tag error (as RE_LerpTagET reads it), but
for the frames of new animations (first:frames), which differ from the MD3 on purpose.
"""
import struct, sys
import numpy as np
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import md3, prep


def qmat(q):
    x, y, z, w = np.moveaxis(q, -1, 0)
    return np.stack([
        np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1),
        np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
        np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)], -2)


def read(path):
    b = open(path, 'rb').read()
    h = struct.unpack_from('<16s27I', b)
    assert h[0] == b'INTERQUAKEMODEL\0' and h[1] == 2
    (ver, size, flags, ntext, otext, nmesh, omesh, nva, nv, ova, ntri, otri, oadj, nj, oj, np_, op,
     na, oa, nf, nchan, ofr, ob, *_) = h[1:]
    text = b[otext:otext + ntext]
    name = lambda o: text[o:text.index(b'\0', o)].decode()
    arrays = {}
    for i in range(nva):
        t, fl, fmt, sz, o = struct.unpack_from('<5I', b, ova + 20 * i)
        dt = {1: 'u1', 7: '<f4'}[fmt]
        arrays[t] = np.frombuffer(b, dt, nv * sz, o).reshape(nv, sz)
    tri = np.frombuffer(b, '<u4', ntri * 3, otri).reshape(ntri, 3)
    joints = [struct.unpack_from('<Ii3f4f3f', b, oj + 48 * i) for i in range(nj)]
    jn = [name(j[0]) for j in joints]
    parent = [j[1] for j in joints]
    poses = [struct.unpack_from('<iI10f10f', b, op + 88 * i) for i in range(np_)]
    data = np.frombuffer(b, '<u2', nf * nchan, ofr)
    out = np.zeros((nf, np_, 10))
    k = 0
    for f in range(nf):
        for j, p in enumerate(poses):
            for c in range(10):
                out[f, j, c] = p[2 + c]
                if p[1] & (1 << c):
                    out[f, j, c] += data[k] * p[12 + c]
                    k += 1
    return dict(arrays=arrays, tri=tri, joints=joints, names=jn, parent=parent, poses=out, nframes=nf)


def absolute(local, parent):
    """Local (translate, rotate) per joint to absolute 4x4 per joint."""
    n = len(parent)
    m = np.zeros(local.shape[:-2] + (n, 4, 4))
    for j in range(n):
        r = qmat(local[..., j, 3:7] / np.linalg.norm(local[..., j, 3:7], axis=-1, keepdims=True))
        mj = np.zeros(local.shape[:-2] + (4, 4))
        mj[..., :3, :3] = r * local[..., j, 7, None, None]
        mj[..., :3, 3] = local[..., j, 0:3]
        mj[..., 3, 3] = 1
        m[..., j, :, :] = mj if parent[j] < 0 else m[..., parent[j], :, :] @ mj
    return m


def main(iqmpath, md3path, new=()):
    """new: (first, frames) of the animations that differ from the MD3 on purpose (retarget.py)."""
    q = read(iqmpath)
    ref = md3.read(md3path)
    surf = ref['surfaces'][0]
    bind_local = np.array([list(j[2:5]) + list(j[5:9]) + [j[9]] for j in q['joints']])
    bind = absolute(bind_local, q['parent'])
    pose = absolute(q['poses'], q['parent'])                         # frames, joints, 4, 4
    skin = pose @ np.linalg.inv(bind)
    pos = np.concatenate([q['arrays'][0], np.ones((len(q['arrays'][0]), 1))], 1)
    idx = q['arrays'][4].astype(int)
    wt = q['arrays'][5] / 255.0
    got = np.zeros((q['nframes'], len(pos), 3))
    for c in range(4):
        mats = skin[:, idx[:, c]]                                    # frames, verts, 4, 4
        got += wt[None, :, c, None] * np.einsum('fvij,vj->fvi', mats, pos)[..., :3]
    n = surf['xyz'].shape[1]                                         # the MD3 vertices come first
    same = np.ones(q['nframes'], bool)
    for first, count in new:
        same[first:first + count] = False
    err = np.linalg.norm(got[same, :n] - surf['xyz'][same], axis=2)
    print('vertices: rmse %.3f  p99 %.3f  max %.3f (units; player is about 56 tall)'
          % (np.sqrt((err ** 2).mean()), np.percentile(err, 99), err.max()))
    # Vertices at one place in the bind pose, such as the two sides of a texture seam, must stay
    # together in every frame, or the mesh cracks. Layers of cloth that only touch in the rest pose
    # are separate vertices in the MD3, and may part.
    _, group = np.unique(np.round(q['arrays'][0] * 1024).astype(np.int64), axis=0, return_inverse=True)
    group = group.ravel()
    first = np.zeros(group.max() + 1, int)
    first[group[::-1]] = np.arange(len(group))[::-1]
    _, weld = prep.weld(surf['xyz'])
    layers = np.zeros(group.max() + 1, bool)
    seen = np.full(group.max() + 1, -1)
    for v in range(n):
        if seen[group[v]] >= 0 and seen[group[v]] != weld[v]:
            layers[group[v]] = True
        seen[group[v]] = weld[v]
    apart = np.linalg.norm(got - got[:, first[group]], axis=2).max(0)
    crack = apart[~layers[group]].max()
    print('%d vertices, %d triangles; largest crack %.4f units' % (len(pos), len(q['tri']), crack))
    if crack > 0.01:
        sys.exit('%s cracks open in the animation' % iqmpath)
    for t in ref['tagnames']:
        j = q['names'].index(t)
        r = pose[:, j, :3, :3]
        tag_axes = np.stack([r[..., :, 2], r[..., :, 0], r[..., :, 1]], 1)  # RE_LerpTagET order
        want = ref['tags'][t].astype(np.float64)
        want[:, 1:4] /= np.linalg.norm(want[:, 1:4], axis=2, keepdims=True)  # as engines read tags
        print('%-12s origin max err %.4f  axis max err %.4f' % (
            t, np.abs(pose[same, j, :3, 3] - want[same, 0]).max(), np.abs(tag_axes[same] - want[same, 1:4]).max()))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], [tuple(map(int, a.split(':'))) for a in sys.argv[3:]])
