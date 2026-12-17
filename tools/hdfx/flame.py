"""Fuse / match flame: procedural emission volume, a seamless 32-frame loop.

  python flame.py render A B      render loop frames A..B (0..31) to work/flame/raw

Every time-dependent input is periodic in the loop length L: the sway and
flicker are sums of sines with whole periods in L, and the rising turbulence
is two scrolled noise layers cross-faded flow-map style, each restarting at
zero weight, so frame L equals frame 0.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

bpy = C.bpy_init()
D = C.WORK + '/flame'
L = 32           # loop length in frames
FLOW = 16        # turbulence cycle (divides L)
Z0, H, RMAX = -0.84, 1.5, 0.155


def build():
    sc = C.empty_scene(bpy)
    C.setup_cycles(bpy, sc, 512, 1024, samples=64, view='Standard')
    sc.cycles.volume_step_rate = 0.25
    C.ortho_camera(bpy, sc, (0, -10, 0), (math.radians(90), 0, 0), 2.0)
    bpy.ops.mesh.primitive_cube_add(size=2)
    box = bpy.context.object
    box.scale = (0.5, 0.5, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    mat = bpy.data.materials.new('flame')
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    n = C.Nodes(nt)
    x, y, z = C.coords(n)
    P = {}
    for k in ('sx', 'sy', 'hs', 'fa', 'fb', 'wa', 'wb', 'ga', 'gb', 'gain'):
        P[k] = C.const(n, 0.0)
    e = {k: v[0] for k, v in P.items()}

    hgt = e['hs'] * H
    h = ((z - Z0) / hgt).clamp(0.0005, 0.9995)
    # Sway: grows with height, nothing at the wick.
    bend = h ** 1.8
    xs = x - e['sx'] * bend
    ys = y - e['sy'] * bend

    # Rising turbulence, two flow layers.
    def layer(off, w):
        cmb = n.new('ShaderNodeCombineXYZ')
        for i, v in enumerate((xs * 7.0, ys * 7.0, (z - off) * 4.5)):
            n.link(v.s, cmb.inputs[i])
        t = n.new('ShaderNodeTexNoise', noise_dimensions='4D')
        n.link(cmb.outputs[0], t.inputs['Vector'])
        n.link(w.s, t.inputs['W'])
        t.inputs['Scale'].default_value = 1.0
        t.inputs['Detail'].default_value = 3.0
        t.inputs['Roughness'].default_value = 0.55
        sep = n.new('ShaderNodeSeparateColor')
        n.link(t.outputs['Color'], sep.inputs[0])
        return [C.Expr(n, sep.outputs[i]) - 0.5 for i in range(3)]

    la = layer(e['fa'], e['ga'])
    lb = layer(e['fb'], e['gb'])
    turb = [a * e['wa'] + b * e['wb'] for a, b in zip(la, lb)]
    amp = 0.012 + 0.16 * h ** 2.2
    xd = xs + turb[0] * amp
    yd = ys + turb[1] * amp
    hd = (h + turb[2] * amp * 0.6).clamp(0.0005, 0.9995)

    # Teardrop radius profile: round base, widest near 30%, long taper.
    a_, b_ = 0.5, 1.25
    hm = a_ / (a_ + b_)
    norm = 1.0 / (hm ** a_ * (1 - hm) ** b_)
    r = (hd ** a_) * ((1 - hd) ** b_) * (RMAX * norm)
    d = (xd * xd + yd * yd).sqrt()
    t = ((r - d) / (r * 0.75 + 0.002)).clamp()
    dens = t * t * (3.0 - t * 2.0)

    bt = (hd / 0.34).clamp()
    base = bt * bt * (3.0 - bt * 2.0)           # dim, not blue, at the wick
    tt = ((hd - 0.4) / 0.6).clamp()
    tip = 1.0 - tt * tt * (3.0 - tt * 2.0) * 0.9
    heat = dens * base * (tip * 0.6 + 0.4)
    col = n.ramp(heat.s, [
        (0.0, (0.5, 0.06, 0.0)),
        (0.15, (1.0, 0.2, 0.01)),
        (0.4, (1.0, 0.42, 0.05)),
        (0.7, (1.0, 0.62, 0.16)),
        (1.0, (1.0, 0.8, 0.4)),
    ])
    strength = dens * base * (tip * 0.75 + 0.25) * e['gain'] * 6.0
    em = n.new('ShaderNodeEmission')
    n.link(col, em.inputs['Color'])
    n.link(strength.s, em.inputs['Strength'])
    out = n.new('ShaderNodeOutputMaterial')
    n.link(em.outputs[0], out.inputs['Volume'])
    box.data.materials.append(mat)
    return sc, {k: v[1] for k, v in P.items()}


def params(f):
    """Inputs for loop frame f; periodic in L."""
    w = 2 * math.pi * f / L
    sx = 0.045 * math.sin(w + 0.4) + 0.022 * math.sin(3 * w + 1.9) + 0.01 * math.sin(5 * w + 0.7)
    sy = 0.035 * math.sin(2 * w + 2.2) + 0.015 * math.sin(4 * w + 0.3)
    hs = 1.0 + 0.045 * math.sin(2 * w + 1.0) + 0.03 * math.sin(5 * w + 2.5) + 0.02 * math.sin(7 * w)
    gain = 1.0 + 0.05 * math.sin(3 * w + 0.5) + 0.04 * math.sin(6 * w + 1.3)
    # Flow layers: phase in [0,1) per FLOW frames, b half a cycle behind.
    pa = (f % FLOW) / FLOW
    pb = ((f + FLOW / 2) % FLOW) / FLOW
    ca = (f // FLOW) % (L // FLOW)
    cb = ((f + FLOW // 2) // FLOW) % (L // FLOW)
    rise = 0.9          # distance the pattern rises per cycle
    wa = 1 - abs(2 * pa - 1)
    return dict(sx=sx, sy=sy, hs=hs, gain=gain,
                fa=rise * pa, fb=rise * pb, wa=wa, wb=1 - wa,
                ga=3.1 * ca + 0.37, gb=3.1 * cb + 1.71)


def render(a, b):
    sc, nodes = build()
    os.makedirs(D + '/raw', exist_ok=True)
    for f in range(a, b + 1):
        for k, v in params(f).items():
            nodes[k].outputs[0].default_value = v
        sc.render.filepath = f'{D}/raw/f{f:03d}.tif'
        bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    render(int(sys.argv[2]), int(sys.argv[3]))
    C.finish()
