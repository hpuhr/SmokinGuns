"""Shared helpers for the new weapons (Van Cleef Special, Spencer carbine): rigid fits, rotations,
MD3 tags and MD3 writing. The MD3 reading and the surface encoding come from tools/hdweapons."""
import math, struct, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'hdweapons'))
import md3      # noqa: E402  (read)
import subdiv   # noqa: E402  (read_raw, surface_bytes, frame_bounds, split)


def kabsch(A, B):
    """rigid motion taking points A onto B: B ~ A @ R.T + t"""
    ca, cb = A.mean(0), B.mean(0)
    U, S, Vt = np.linalg.svd((A - ca).T @ (B - cb))
    D = np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))])
    R = Vt.T @ D @ U.T
    return R, cb - ca @ R.T


def robust_kabsch(A, B, rounds=6):
    """kabsch on the points that move together: the largest rigid body (parts that turn on their own,
    such as a hammer or a cylinder, drop out)"""
    keep = np.ones(len(A), bool)
    for _ in range(rounds):
        R, t = kabsch(A[keep], B[keep])
        err = np.linalg.norm(A @ R.T + t - B, axis=1)
        new = err < max(0.05, 3 * np.median(err[keep]))
        if new.sum() < 6 or (new == keep).all():
            break
        keep = new
    return R, t


def similarity(A, B):
    """scale, rotation and shift taking A onto B: B ~ s * A @ R.T + t (Umeyama)"""
    ca, cb = A.mean(0), B.mean(0)
    A0, B0 = A - ca, B - cb
    U, S, Vt = np.linalg.svd(A0.T @ B0)
    D = np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))])
    R = Vt.T @ D @ U.T
    s = (S * np.diag(D)).sum() / (A0 ** 2).sum()
    return s, R, cb - s * ca @ R.T


def rot(axis, ang):
    """rotation matrix about a unit axis (right hand)"""
    k = np.asarray(axis, float) / np.linalg.norm(axis)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * K @ K


def axis_angle(R):
    ang = math.acos(np.clip((np.trace(R) - 1) / 2, -1, 1))
    if ang < 1e-9:
        return np.array([1.0, 0, 0]), 0.0
    ax = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) / (2 * math.sin(ang))
    return ax, ang


def partial(R, t, share, pivot):
    """`share` of the rigid motion (R, t): that part of its turn about `pivot`, and that part of the
    pivot's shift"""
    ax, ang = axis_angle(R)
    Rs = rot(ax, share * ang) if ang else np.eye(3)
    p2 = pivot + share * (R @ pivot + t - pivot)
    return Rs, p2 - Rs @ pivot


def gun_axes(P):
    """a along the barrel (the longest extent, pointing to +x), up (+z side), n = a x up"""
    _, _, vt = np.linalg.svd(P - P.mean(0))
    a = vt[0] * np.sign(vt[0][0])
    n = vt[2]
    up = np.cross(n, a); up *= np.sign(up[2]); n = np.cross(a, up)
    return a, up, n


def read_tags(path):
    """tags[frame] = list of (name, origin (3,), axis (3,3) rows)"""
    d = open(path, 'rb').read()
    nframes, ntags, nsurf = struct.unpack_from('<iii', d, 76)
    ofs_tags = struct.unpack_from('<i', d, 96)[0]
    out = []
    for f in range(nframes):
        row = []
        for t in range(ntags):
            o = ofs_tags + 112 * (f * ntags + t)
            name = d[o:o + 64].split(b'\0')[0].decode()
            org = np.array(struct.unpack_from('<3f', d, o + 64))
            ax = np.array(struct.unpack_from('<9f', d, o + 76)).reshape(3, 3)
            row.append((name, org, ax))
        out.append(row)
    return out


def frames_raw(path):
    d = open(path, 'rb').read()
    nframes = struct.unpack_from('<i', d, 76)[0]
    ofs_frames = struct.unpack_from('<i', d, 92)[0]
    return d[ofs_frames:ofs_frames + 56 * nframes]


def frames_from_scratch(nframes, name='frame'):
    out = bytearray()
    for f in range(nframes):
        out += struct.pack('<3f3f3ff16s', 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, f'{name}{f}'.encode()[:15])
    return bytes(out)


def smooth_normals(P, tris, weld=1e-3):
    """per-frame vertex normals, smooth across vertices at the same place (texture seams);
    P (F, V, 3); triangles wound clockwise (Quake)"""
    key = {}
    vid = np.array([key.setdefault(tuple(np.round(p / weld).astype(int)), len(key)) for p in P[0]])
    fn = subdiv.face_normals(P, tris)                     # (F, T, 3), area weighted
    acc = np.zeros((P.shape[0], len(key), 3))
    for c in range(3):
        np.add.at(acc, (slice(None), vid[tris[:, c]]), fn)
    nrm = acc[:, vid]
    return nrm / np.maximum(np.linalg.norm(nrm, axis=-1, keepdims=True), 1e-9)


def write_md3(path, name, nframes, frames, tags, surfaces):
    """frames: 56-byte frame records (bounds are recomputed); tags[frame] = [(name, origin, axis)];
    surfaces: dicts with name, shaders, tris, st, xyz (F,V,3), normal (F,V,3); cut to MD3 limits"""
    parts = []
    for s in surfaces:
        parts += subdiv.split(s)
    frames = subdiv.frame_bounds(frames, parts, nframes)
    ntags = len(tags[0]) if tags else 0
    tag_bytes = b''.join(struct.pack('<64s3f9f', tn.encode()[:63], *org, *ax.reshape(9))
                         for row in tags for tn, org, ax in row)
    blobs = b''.join(subdiv.surface_bytes(p, nframes) for p in parts)
    ofs_frames = 108
    ofs_tags = ofs_frames + len(frames)
    ofs_surf = ofs_tags + len(tag_bytes)
    ofs_end = ofs_surf + len(blobs)
    head = struct.pack('<4si64si', b'IDP3', 15, name.encode()[:63], 0)
    head += struct.pack('<iiii', nframes, ntags, len(parts), 0)
    head += struct.pack('<4i', ofs_frames, ofs_tags, ofs_surf, ofs_end)
    assert len(head) == 108
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(head + frames + tag_bytes + blobs)
    return parts


def mesh_corners(obj, matrix=None):
    """a Blender mesh object as MD3-ready corner data: one vertex per distinct (position, normal, uv),
    so hard edges and UV seams split. Returns positions (V,3), normals (V,3), uv (V,2) or None,
    triangles (T,3) wound clockwise (Quake) and the material index per triangle."""
    import bpy  # noqa: F401  (only inside Blender's Python)
    me = obj.data
    me.calc_loop_triangles()
    M = np.array(matrix if matrix is not None else obj.matrix_world)
    N3 = np.linalg.inv(M[:3, :3]).T
    co = np.array([v.co for v in me.vertices])
    co = co @ M[:3, :3].T + M[:3, 3]
    cn = np.array([c.vector for c in me.corner_normals]) @ N3.T
    cn /= np.linalg.norm(cn, axis=1, keepdims=True)
    uvl = me.uv_layers.active
    uv = np.array([d.uv for d in uvl.data]) if uvl else None
    key, P, N, U, tris, mats = {}, [], [], [], [], []
    for lt in me.loop_triangles:
        tri = []
        for li in lt.loops:
            vi = me.loops[li].vertex_index
            k = (vi, tuple(np.round(cn[li], 3)), tuple(np.round(uv[li], 5)) if uv is not None else None)
            if k not in key:
                key[k] = len(P); P.append(co[vi]); N.append(cn[li])
                U.append(uv[li] if uv is not None else (0, 0))
            tri.append(key[k])
        tris.append([tri[0], tri[2], tri[1]])             # Blender is counter-clockwise
        mats.append(lt.material_index)
    U = np.array(U, float)
    return np.array(P), np.array(N), (U if uv is not None else None), np.array(tris, np.int32), np.array(mats)
