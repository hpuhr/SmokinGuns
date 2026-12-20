"""The HD revolvers of the sghdweap package as Blender objects, lying on their side on the table.

gun(name, frame) builds one revolver from its first-person MD3 at an animation frame, without the arms,
in the gun's own axes: the bore along +x (muzzle forward), the gun's left side facing +z (up), the lowest
point at z = 0. The materials come from the HD texture sets (diffuse, normal, specular with gloss in alpha).
"""
import os
import sys
import numpy as np
import bpy
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'hdweapons'))
import md3  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
WEAP = os.path.join(REPO, 'build/hdpkg/smokinguns/sghdweap_src.dpkdir/models/weapons2')
# model, the gun's axes G at a reference frame (model -> gun axes: x forward, y left, z up; from the G of
# the weapon's build .parts.npz, tools/hdweapons/analyze.py), that reference frame
GUNS = {
    'peacemaker': ('peacemaker/v_peacemaker.md3', [[0.994321, -0.026299, 0.103123], [0.066374, 0.910686, -0.407732],
                                                   [-0.08319, 0.412261, 0.90726]], 130),
    'schofield': ('schofield/v_schofield.md3', [[0.99358, -0.11288, 0.007482], [0.113128, 0.991406, -0.065694],
                                                [-2e-06, 0.066119, 0.997812]], 144),
    'remington58': ('remington58/v_remington58.md3', [[0.990431, -0.124204, -0.060161], [0.121266, 0.991347, -0.05025],
                                                      [0.065882, 0.042474, 0.996923]], 189),
}


def _img(path, colour):
    im = bpy.data.images.load(path, check_existing=True)
    if not colour:
        im.colorspace_settings.name = 'Non-Color'
    return im


def hd_material(shader):
    """Principled material from shader_d/_n/_s.png: metal where the specular map is bright, roughness from
    the gloss in its alpha"""
    name = shader.split('/')[-1]
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    base = os.path.join(WEAP, '..', '..', shader)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    b = N['Principled BSDF']
    d = N.new('ShaderNodeTexImage'); d.image = _img(base + '_d.png', True)
    L.new(d.outputs['Color'], b.inputs['Base Color'])
    n = N.new('ShaderNodeTexImage'); n.image = _img(base + '_n.png', False)
    nm = N.new('ShaderNodeNormalMap')
    L.new(n.outputs['Color'], nm.inputs['Color']); L.new(nm.outputs['Normal'], b.inputs['Normal'])
    s = N.new('ShaderNodeTexImage'); s.image = _img(base + '_s.png', False)
    sep = N.new('ShaderNodeSeparateColor'); L.new(s.outputs['Color'], sep.inputs['Color'])
    # metallic: specular brightness 0.12 -> 0, 0.35 -> 1
    mx = N.new('ShaderNodeMapRange')
    mx.inputs['From Min'].default_value, mx.inputs['From Max'].default_value = 0.10, 0.35
    L.new(sep.outputs['Green'], mx.inputs['Value']); L.new(mx.outputs['Result'], b.inputs['Metallic'])
    # roughness: 1 - gloss, kept between 0.18 and 0.75
    rg = N.new('ShaderNodeMapRange')
    rg.inputs['To Min'].default_value, rg.inputs['To Max'].default_value = 0.75, 0.18
    L.new(s.outputs['Alpha'], rg.inputs['Value']); L.new(rg.outputs['Result'], b.inputs['Roughness'])
    return m


def _kabsch(A, B):
    """rotation R and offset t with A @ R + t ~= B (rows are points)"""
    ca, cb = A.mean(0), B.mean(0)
    U, _, Vt = np.linalg.svd((A - ca).T @ (B - cb))
    D = np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))])
    R = U @ D @ Vt
    return R, cb - ca @ R


def gun(name, frame, collection, mirror=False):
    path, G, ref = GUNS[name]
    G = np.array(G)
    model = md3.read(os.path.join(WEAP, path))
    surfs = [s for s in model['surfaces'] if s['name'] not in ('Right_Arm', 'Left_Arm')]
    # the gun's rigid motion from the reference frame to this one, fitted on the largest surface
    # (frame and barrel), ignoring the vertices that move on their own (hammer, cylinder)
    big = max(surfs, key=lambda s: len(s['xyz'][0]))
    A, B = big['xyz'][frame].astype(float), big['xyz'][ref].astype(float)
    keep = np.ones(len(A), bool)
    for _ in range(4):
        R, t = _kabsch(A[keep], B[keep])
        err = np.linalg.norm(A @ R + t - B, axis=1)
        keep = err < max(np.percentile(err, 70) * 2, 1e-3)
    # gun axes -> lying on its right side: x stays, the gun's left (+y) points up (+z), up (+z) points -y
    lie = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
    if mirror:                                         # on its left side, its right side up
        lie = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)
    M = R @ G @ lie
    off = t @ G @ lie
    objs = []
    for s in surfs:
        X = s['xyz'][frame].astype(float) @ M + off
        Nn = s['normal'][frame].astype(float) @ M
        tris = s['tris'][:, ::-1]
        me = bpy.data.meshes.new(f'{name}_{s["name"]}')
        me.from_pydata(X.tolist(), [], tris.tolist())
        uv = me.uv_layers.new()
        st = s['st'][tris].reshape(-1, 2)
        uv.data.foreach_set('uv', np.c_[st[:, 0], 1 - st[:, 1]].ravel())
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        me.normals_split_custom_set_from_vertices(Nn.tolist())
        sh = s['shaders'][0].replace('\\', '/')
        if sh.startswith('models/weapons2/') and sh.endswith('_hd'):
            me.materials.append(hd_material(sh))
        else:                                          # the cartridges in the cylinder
            me.materials.append(brass_material())
        o = bpy.data.objects.new(me.name, me)
        collection.objects.link(o)
        objs.append(o)
    # one parent at the gun's lowest point, centred on its footprint
    lo = np.min([np.min(np.array([v.co[:] for v in o.data.vertices]), 0) for o in objs], 0)
    hi = np.max([np.max(np.array([v.co[:] for v in o.data.vertices]), 0) for o in objs], 0)
    root = bpy.data.objects.new(name, None)
    collection.objects.link(root)
    c = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
    for o in objs:
        o.data.transform(Matrix.Translation((-c).tolist()))
        o.parent = root
    root['size'] = (hi - lo).tolist()
    return root


def brass_material():
    if 'brass' in bpy.data.materials:
        return bpy.data.materials['brass']
    m = bpy.data.materials.new('brass')
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.80, 0.55, 0.25, 1)
    b.inputs['Metallic'].default_value = 1.0
    b.inputs['Roughness'].default_value = 0.3
    return m
