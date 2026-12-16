"""Write Inter-Quake Model (IQM version 2) files from numpy arrays."""
import struct
import numpy as np

POSITION, TEXCOORD, NORMAL, TANGENT, BLENDINDEXES, BLENDWEIGHTS, COLOR = range(7)
UBYTE, FLOAT = 1, 7
LOOP = 1


class Text:
    def __init__(self):
        self.data = b'\0'
        self.ofs = {'': 0}

    def __call__(self, s):
        if s not in self.ofs:
            self.ofs[s] = len(self.data)
            self.data += s.encode('latin-1') + b'\0'
        return self.ofs[s]


def quat_from_matrix(r):
    """Rotation matrices (..., 3, 3) to quaternions (..., 4) as x, y, z, w."""
    r = np.asarray(r, np.float64)
    q = np.empty(r.shape[:-2] + (4,))
    t = r[..., 0, 0] + r[..., 1, 1] + r[..., 2, 2]
    for idx in np.ndindex(r.shape[:-2]):
        m = r[idx]
        tr = t[idx]
        if tr > 0:
            s = np.sqrt(tr + 1.0) * 2
            q[idx] = [(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, 0.25 * s]
        elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
            s = np.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]) * 2
            q[idx] = [0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s, (m[2, 1] - m[1, 2]) / s]
        elif m[1, 1] > m[2, 2]:
            s = np.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]) * 2
            q[idx] = [(m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s, (m[0, 2] - m[2, 0]) / s]
        else:
            s = np.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]) * 2
            q[idx] = [(m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s, (m[1, 0] - m[0, 1]) / s]
    return q / np.linalg.norm(q, axis=-1, keepdims=True)


def continuous(q):
    """Flip quaternion signs along the frame axis (0) so neighbours stay close."""
    q = q.copy()
    for k in range(1, len(q)):
        flip = (q[k] * q[k - 1]).sum(-1) < 0
        q[k][flip] *= -1
    return q


def write(path, meshes, positions, texcoords, normals, tangents, blendindexes, blendweights,
          triangles, joints, poses, anims, bounds):
    """Write an IQM file.

    meshes:     list of (name, material, first_vertex, num_vertexes, first_triangle, num_triangles)
    joints:     list of (name, parent, translate[3], rotate xyzw[4]); scale is 1
    poses:      (frames, joints, 7 or 8) translate, rotate xyzw and an optional uniform scale,
                relative to the parent joint
    anims:      list of (name, first_frame, num_frames, framerate, flags)
    bounds:     (frames, 6) mins and maxs of each frame
    """
    text = Text()
    nv = len(positions)
    nf, nj = poses.shape[:2]

    arrays = [
        (POSITION, FLOAT, 3, np.asarray(positions, '<f4')),
        (TEXCOORD, FLOAT, 2, np.asarray(texcoords, '<f4')),
        (NORMAL, FLOAT, 3, np.asarray(normals, '<f4')),
        (TANGENT, FLOAT, 4, np.asarray(tangents, '<f4')),
        (BLENDINDEXES, UBYTE, 4, np.asarray(blendindexes, 'u1')),
        (BLENDWEIGHTS, UBYTE, 4, np.asarray(blendweights, 'u1')),
        (COLOR, UBYTE, 4, np.full((nv, 4), 255, 'u1')),
    ]

    # Pose channels: translate 3, rotate 4, scale 3.
    scale3 = np.repeat(poses[:, :, 7:8], 3, 2) if poses.shape[2] > 7 else np.ones((nf, nj, 3))
    chan = np.concatenate([poses[:, :, :7], scale3], axis=2)
    lo = chan.min(0)
    hi = chan.max(0)
    span = hi - lo
    animated = span > 1e-7
    scale = np.where(animated, span / 65535.0, 0.0)
    pose_blob = b''
    for j in range(nj):
        mask = sum(1 << c for c in range(10) if animated[j, c])
        pose_blob += struct.pack('<iI10f10f', joints[j][1], mask, *lo[j], *scale[j])
    frame_vals = []
    for k in range(nf):
        for j in range(nj):
            for c in range(10):
                if animated[j, c]:
                    frame_vals.append((chan[k, j, c] - lo[j, c]) / scale[j, c])
    frame_data = np.clip(np.round(np.array(frame_vals)), 0, 65535).astype('<u2')
    nchan = int(animated.sum())

    mesh_blob = b''.join(struct.pack('<6I', text(n), text(m), fv, nvx, ft, nt) for n, m, fv, nvx, ft, nt in meshes)
    joint_blob = b''.join(struct.pack('<Ii3f4f3f', text(n), p, *t, *r, 1, 1, 1) for n, p, t, r in joints)
    anim_blob = b''.join(struct.pack('<3IfI', text(n), f0, fn, fps, fl) for n, f0, fn, fps, fl in anims)
    bounds = np.asarray(bounds, np.float64)
    bound_blob = b''
    for b in bounds:
        xy = max(np.hypot(b[0], b[1]), np.hypot(b[3], b[4]), np.hypot(b[0], b[4]), np.hypot(b[3], b[1]))
        r = max(np.linalg.norm(b[0:3]), np.linalg.norm(b[3:6]))
        bound_blob += struct.pack('<8f', *b, xy, r)

    hdr_size = 16 + 27 * 4
    body = bytearray()

    def put(blob):
        while (hdr_size + len(body)) % 4:
            body.append(0)
        ofs = hdr_size + len(body)
        body.extend(blob)
        return ofs

    ofs_meshes = put(mesh_blob)
    va_ofs = []
    for _, _, _, a in arrays:
        va_ofs.append(put(a.tobytes()))
    va_blob = b''.join(struct.pack('<5I', t, 0, f, s, o) for (t, f, s, _), o in zip(arrays, va_ofs))
    ofs_va = put(va_blob)
    ofs_tri = put(np.asarray(triangles, '<u4').tobytes())
    ofs_joints = put(joint_blob)
    ofs_poses = put(pose_blob)
    ofs_anims = put(anim_blob)
    ofs_frames = put(frame_data.tobytes())
    ofs_bounds = put(bound_blob)
    ofs_text = put(text.data)  # last, once every name is in the table
    size = hdr_size + len(body)

    hdr = struct.pack('<16s27I', b'INTERQUAKEMODEL\0', 2, size, 0,
                      len(text.data), ofs_text,
                      len(meshes), ofs_meshes,
                      len(arrays), nv, ofs_va,
                      len(triangles), ofs_tri, 0,
                      nj, ofs_joints,
                      nj, ofs_poses,
                      len(anims), ofs_anims,
                      nf, nchan, ofs_frames, ofs_bounds,
                      0, 0, 0, 0)
    with open(path, 'wb') as f:
        f.write(hdr + bytes(body))
    return size
