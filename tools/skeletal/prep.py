"""Weld an MD3 part's seam vertices and write the input for fitbones."""
import sys, struct, numpy as np
sys.path.insert(0, __file__.rsplit('/', 1)[0]); import md3

def weld(xyz):
    """Map each MD3 vertex to a welded vertex: same position in every frame."""
    key = np.round(xyz * 64).astype(np.int32).transpose(1, 0, 2).reshape(xyz.shape[1], -1)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return first, inv.ravel()

def prepare(md3path, out, rest):
    m = md3.read(md3path); s = m['surfaces'][0]
    first, inv = weld(s['xyz'])
    v = s['xyz'][:, first]
    t = inv[s['tri']]
    with open(out, 'wb') as f:
        f.write(struct.pack('<3i', len(first), v.shape[0], len(t)))
        f.write(v[rest].astype('<f4').tobytes()); f.write(v.astype('<f4').tobytes()); f.write(t.astype('<i4').tobytes())
    print(md3path, 'verts', s['xyz'].shape[1], '-> welded', len(first), 'frames', v.shape[0])
    return m, first, inv

if __name__ == '__main__':
    prepare(sys.argv[1], sys.argv[2], int(sys.argv[3]))
