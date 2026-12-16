"""Read and write Quake 3 MD3 models as numpy arrays."""
import struct
import numpy as np

def _s(b): return b.split(b'\0', 1)[0].decode('latin-1')

def read(path):
    b = open(path, 'rb').read()
    ident, ver, name, flags, nf, ntags, nsurf, nskins, ofs_frames, ofs_tags, ofs_surf, ofs_end = struct.unpack_from('<4si64siiiiiiiii', b, 0)
    assert ident == b'IDP3' and ver == 15, path
    tags = {}
    tagnames = []
    for f in range(nf):
        for t in range(ntags):
            o = ofs_tags + (f * ntags + t) * 112
            tn = _s(b[o:o+64])
            vals = np.frombuffer(b, '<f4', 12, o + 64)
            if f == 0: tagnames.append(tn); tags[tn] = np.zeros((nf, 4, 3), np.float32)
            tags[tn][f, 0] = vals[0:3]; tags[tn][f, 1:4] = vals[3:12].reshape(3, 3)
    surfs = []
    o = ofs_surf
    for s in range(nsurf):
        ident, sname, sflags, snf, nshd, nv, ntri, ofs_tri, ofs_shd, ofs_st, ofs_xyz, ofs_end_s = struct.unpack_from('<4s64siiiiiiiiii', b, o)
        tri = np.frombuffer(b, '<i4', ntri * 3, o + ofs_tri).reshape(ntri, 3).copy()
        shaders = [_s(b[o+ofs_shd+i*68:o+ofs_shd+i*68+64]) for i in range(nshd)]
        st = np.frombuffer(b, '<f4', nv * 2, o + ofs_st).reshape(nv, 2).copy()
        raw = np.frombuffer(b, '<i2', snf * nv * 4, o + ofs_xyz).reshape(snf, nv, 4)
        xyz = raw[:, :, :3].astype(np.float32) / 64.0
        enc = raw[:, :, 3].view(np.uint16)
        lat = (enc >> 8 & 0xff) * (2 * np.pi / 255); lng = (enc & 0xff) * (2 * np.pi / 255)
        nrm = np.stack([np.cos(lat) * np.sin(lng), np.sin(lat) * np.sin(lng), np.cos(lng)], -1).astype(np.float32)
        surfs.append(dict(name=_s(sname), shaders=shaders, tri=tri, st=st, xyz=xyz, normal=nrm))
        o += ofs_end_s
    return dict(name=_s(name), nframes=nf, tagnames=tagnames, tags=tags, surfaces=surfs)
