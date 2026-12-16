import struct, numpy as np
def read_in(p):
    b = open(p, 'rb').read(); nV, nF, nT = struct.unpack_from('<3i', b)
    o = 12; u = np.frombuffer(b, '<f4', nV*3, o).reshape(nV, 3); o += nV*12
    v = np.frombuffer(b, '<f4', nF*nV*3, o).reshape(nF, nV, 3); o += nF*nV*12
    t = np.frombuffer(b, '<i4', nT*3, o).reshape(nT, 3)
    return u, v, t
def read_out(p):
    b = open(p, 'rb').read(); nB, nV, nF = struct.unpack_from('<3i', b)
    w = np.frombuffer(b, '<f4', nB*nV, 12).reshape(nB, nV)
    m = np.frombuffer(b, '<f4', nF*nB*12, 12 + nB*nV*4).reshape(nF, nB, 3, 4)
    return w, m
def skin(u, w, m):
    uh = np.concatenate([u, np.ones((len(u), 1), np.float32)], 1)
    per_bone = np.einsum('kbrc,vc->kbvr', m, uh)        # frame, bone, vertex, xyz
    return np.einsum('bv,kbvr->kvr', w, per_bone)
