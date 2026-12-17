"""Muzzle flashes: procedural hot-gas emission volumes, seen down the barrel.

  python muzzle.py render [name...]     render to work/muzzle/raw/<name>.tif

flash.md3 is a star-shaped disc across the barrel axis with UV (0.5, 0.5) on
the axis and the UV square's inscribed circle on its rim, so each texture is
a front view of the flash: the camera looks down the bore at a thin slab of
turbulent gas. Each 1.1 shape is kept: pistol a small spiky star, rifle a
round rayed burst, shotgun two bursts side by side (horizontal, as in 1.1),
gatling an X of four jets with a horizontal streak.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
from common import Expr

bpy = C.bpy_init()
D = C.WORK + '/muzzle'


def burst(n, x, y, z, cx=0.0, cz=0.0, core=0.1, glow=0.3, rays=0.5, nrays=0.0,
          ray_rot=0.0, ray_sharp=4.0, streak=24.0, seed=0.0, depth=0.12, turb=0.85,
          pet_gain=1.2):
    """Density of one muzzle burst centred at (cx, cz) in the XZ plane."""
    xx, zz = x - cx, z - cz
    r = (xx * xx + zz * zz).sqrt() + 1e-4
    cs, sn = xx / r, zz / r
    # Fibrous radial streaks: noise on the direction circle and along r.
    st = C.noise(n, cs * streak * 0.25, sn * streak * 0.25, r * 2.5 + y * 4.0,
                 w=seed, scale=1.0, detail=4.0, rough=0.6)
    st = (st - 0.3).clamp() * 2.0
    # Clumpy turbulent gas, scaled with the burst size.
    k = 2.2 / glow
    puff = C.noise(n, xx * k, y * k * 0.25, zz * k, w=seed + 3.3, scale=1.0,
                   detail=6.0, rough=0.62, distortion=0.9)
    puff = (puff * 2.6 - 0.95).clamp()
    wob = C.noise(n, cs * 1.5, sn * 1.5, r * 1.5, w=seed + 7.1, scale=1.0, detail=2.0)
    d = (y / depth) * (y / depth)
    slab = (-d).exp()
    dens = (-(r / core) * (r / core)).exp() * 1.3
    body = (-((r / glow) ** 1.6)).exp()
    dens = dens + body * (puff * turb + (1 - turb)) * 0.9
    if nrays:
        th = zz.atan2(xx) + (wob - 0.5) * 1.2
        pet = ((th - ray_rot) * nrays).cos().max(0.0) ** ray_sharp
        reach = (-((r / rays) ** 1.4)).exp()
        dens = dens + pet * reach * (puff * 0.75 + 0.25) * (st * 0.5 + 0.6) * pet_gain
    dens = dens + body * st * puff * 0.5
    return dens * slab


def gatling(n, x, y, z):
    d = burst(n, x, y, z, core=0.08, glow=0.17, rays=0.34, nrays=4, ray_rot=math.pi / 4,
              ray_sharp=5.0, streak=30.0, seed=4.0, pet_gain=1.5)
    # Thin horizontal streak through the centre, like the 1.1 flash.
    line = (-(z / 0.025) * (z / 0.025)).exp() * (-(x.abs() / 0.24)).exp()
    line = line * (-(y / 0.06) * (y / 0.06)).exp()
    return d + line * 1.0


SHAPES = {
    'f_pistol': lambda n, x, y, z: burst(
        n, x, y, z, core=0.065, glow=0.16, rays=0.2, nrays=8, ray_rot=0.2,
        ray_sharp=3.0, streak=36.0, seed=1.0, depth=0.08),
    'f_rifle': lambda n, x, y, z: burst(
        n, x, y, z, core=0.11, glow=0.27, rays=0.3, nrays=9, ray_rot=0.1,
        ray_sharp=2.0, streak=40.0, seed=2.0, depth=0.16, pet_gain=0.8),
    'f_shotgun': lambda n, x, y, z: (
        burst(n, x, y, z, cx=-0.17, core=0.085, glow=0.2, rays=0.26, nrays=7, ray_rot=0.3,
              ray_sharp=2.5, streak=36.0, seed=3.0, depth=0.13, pet_gain=0.9)
        + burst(n, x, y, z, cx=0.17, core=0.085, glow=0.2, rays=0.26, nrays=7, ray_rot=0.0,
                ray_sharp=2.5, streak=36.0, seed=3.6, depth=0.13, pet_gain=0.9)) * 0.8,
    'f_gatling': gatling,
}
GAIN = {'f_pistol': 1.0, 'f_rifle': 0.8, 'f_shotgun': 0.85, 'f_gatling': 0.95}


def render(names):
    os.makedirs(D + '/raw', exist_ok=True)
    for name in names:
        sc = C.empty_scene(bpy)
        C.setup_cycles(bpy, sc, 512, 512, samples=48)
        sc.cycles.volume_step_rate = 0.2
        sc.view_settings.view_transform = 'Standard'
        C.ortho_camera(bpy, sc, (0, -10, 0), (math.radians(90), 0, 0), 2.0)
        bpy.ops.mesh.primitive_cube_add(size=2)
        box = bpy.context.object
        box.scale = (1, 0.4, 1)
        bpy.ops.object.transform_apply(scale=True)
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        n = C.Nodes(nt)
        x, y, z = C.coords(n)
        dens = SHAPES[name](n, x, y, z)
        # The md3 disc shows only the inscribed circle: fade out before it.
        rr = (x * x + z * z).sqrt()
        wr = ((0.9 - rr) / 0.4).clamp()
        dens = (dens * (wr * wr * (3.0 - wr * 2.0)) - 0.02).max(0.0)
        col = n.ramp((dens * 0.625).s, [
            (0.0, (0.85, 0.16, 0.0)),
            (0.125, (1.0, 0.36, 0.03)),
            (0.31, (1.0, 0.55, 0.1)),
            (0.56, (1.0, 0.8, 0.4)),
            (1.0, (1.0, 0.95, 0.85)),
        ])
        em = n.new('ShaderNodeEmission')
        n.link(col, em.inputs['Color'])
        n.link((dens ** 1.15 * (GAIN[name] * 15.0)).s, em.inputs['Strength'])
        out = n.new('ShaderNodeOutputMaterial')
        n.link(em.outputs[0], out.inputs['Volume'])
        box.data.materials.append(mat)
        sc.render.filepath = f'{D}/raw/{name}.tif'
        bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    render(sys.argv[2:] or list(SHAPES))
    C.finish()
