"""Fuse sparks: a 16-frame seamless loop of hot streaking sparks.

  python sparks.py render A B     render loop frames A..B (0..15) to work/sparks/raw

Each spark has a birth phase in the loop and a life shorter than the loop; at
frame f its age is (f - birth) mod L, so frame L equals frame 0. A spark is
a camera-facing ribbon from its position one shutter-time ago to now, with
an emission that cools from white-yellow to orange along its life. Sparks
fly out of the fuse tip at the frame centre, slow by drag and fall under
gravity.
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

bpy = C.bpy_init()
D = C.WORK + '/sparks'
L = 16
FPS = 20.0
N = 150
G = 2.2          # gravity, frame-heights per s^2
DRAG = 2.0       # 1/s
SHUTTER = 0.8    # streak length in frames


def sparks():
    rng = np.random.default_rng(11)
    birth = rng.uniform(0, L, N)
    life = rng.uniform(3.0, 8.0, N)
    # Directions: all round, biased up and out like a fizzing fuse.
    ang = rng.uniform(0, 2 * math.pi, N)
    up = rng.normal(0.25, 0.55, N)
    dirs = np.stack([np.cos(ang), np.sin(ang) * 0.6, up], 1)
    dirs /= np.linalg.norm(dirs, axis=1)[:, None]
    speed = np.minimum(rng.lognormal(math.log(2.8), 0.3, N), 4.6)
    heat = rng.uniform(0.7, 1.0, N)
    return birth, life, dirs * speed[:, None], heat


def pos(v, t):
    """Position at time t (s) with linear drag and gravity."""
    k = (1 - np.exp(-DRAG * t)) / DRAG
    p = v * k[:, None] if np.ndim(t) else v * k
    g = G / DRAG * (t - k)
    p = p.copy()
    p[..., 2] -= g
    return p


def build_mesh(f, data):
    birth, life, vel, heat = data
    age = (f - birth) % L
    alive = age < life
    verts, faces, cols = [], [], []
    for i in np.nonzero(alive)[0]:
        a = age[i]
        t1 = a / FPS
        t0 = max(0.0, a - SHUTTER) / FPS
        steps = 6
        ts = np.linspace(t0, t1, steps)
        pts = np.array([pos(vel[i], t) for t in ts])
        # Cooling: bright at birth, dull orange at death; a final fade.
        u = a / life[i]
        bright = heat[i] * (1 - u) ** 1.3 * (1 - math.exp(-a * 3.0) * 0.0)
        width = 0.0028 + 0.0022 * (1 - u)
        base = len(verts)
        for j, p in enumerate(pts):
            s = j / (steps - 1)                  # 0 tail .. 1 head
            dx, dz = (pts[min(j + 1, steps - 1)] - pts[max(j - 1, 0)])[[0, 2]]
            ln = math.hypot(dx, dz) or 1.0
            nx, nz = -dz / ln, dx / ln
            w = width * (0.5 + 0.5 * s)
            for side in (-1, 1):
                verts.append((p[0] + nx * w * side, -0.05 * s, p[2] + nz * w * side))
                cols.append((min(1.0, u + (1 - s) * 0.4), bright * (0.15 + 0.85 * s ** 1.5), 0.0, 1.0))
        for j in range(steps - 1):
            q = base + 2 * j
            faces.append((q, q + 1, q + 3, q + 2))
    me = bpy.data.meshes.new(f'sparks{f}')
    me.from_pydata(verts, [], faces)
    attr = me.color_attributes.new('spark', 'FLOAT_COLOR', 'POINT')
    for k, c in enumerate(cols):
        attr.data[k].color = c
    return me


def build():
    sc = C.empty_scene(bpy)
    C.setup_cycles(bpy, sc, 512, 512, samples=64, view='Standard')
    C.ortho_camera(bpy, sc, (0, -10, 0), (math.radians(90), 0, 0), 2.0)
    mat = bpy.data.materials.new('spark')
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    n = C.Nodes(nt)
    ca = n.new('ShaderNodeVertexColor', layer_name='spark')
    sep = n.new('ShaderNodeSeparateColor')
    n.link(ca.outputs['Color'], sep.inputs[0])
    u, b = C.Expr(n, sep.outputs[0]), C.Expr(n, sep.outputs[1])
    col = n.ramp(u.s, [(0.0, (1.0, 0.95, 0.75)), (0.3, (1.0, 0.78, 0.3)),
                       (0.7, (1.0, 0.45, 0.06)), (1.0, (0.9, 0.18, 0.0))])
    em = n.new('ShaderNodeEmission')
    n.link(col, em.inputs['Color'])
    n.link((b * 3.0).s, em.inputs['Strength'])
    out = n.new('ShaderNodeOutputMaterial')
    n.link(em.outputs[0], out.inputs['Surface'])
    # The fizzing fuse tip: a small glowing ball, emission set per frame.
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.016, location=(0, 0.1, 0))
    core = bpy.context.object
    cm = bpy.data.materials.new('core')
    cm.use_nodes = True
    cn = cm.node_tree
    cn.nodes.clear()
    em2 = cn.nodes.new('ShaderNodeEmission')
    em2.inputs['Color'].default_value = (1.0, 0.85, 0.55, 1)
    o2 = cn.nodes.new('ShaderNodeOutputMaterial')
    cn.links.new(em2.outputs[0], o2.inputs['Surface'])
    core.data.materials.append(cm)
    return sc, mat, em2


def render(a, b):
    sc, mat, core_em = build()
    data = sparks()
    os.makedirs(D + '/raw', exist_ok=True)
    obj = None
    for f in range(a, b + 1):
        me = build_mesh(f, data)
        me.materials.append(mat)
        if obj:
            bpy.data.objects.remove(obj)
        obj = bpy.data.objects.new('sparks', me)
        sc.collection.objects.link(obj)
        w = 2 * math.pi * f / L
        core_em.inputs['Strength'].default_value = 2.0 * (
            1 + 0.25 * math.sin(3 * w) + 0.15 * math.sin(5 * w + 1) + 0.1 * math.sin(7 * w + 2))
        sc.render.filepath = f'{D}/raw/f{f:03d}.tif'
        bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    render(int(sys.argv[2]), int(sys.argv[3]))
    C.finish()
