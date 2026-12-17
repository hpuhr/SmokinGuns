"""Fire drop: a burning blob of spirit, one frame of a small Mantaflow fire.

  python firedrop.py sim
  python firedrop.py render F [F2 ...]    render sim frames to work/firedrop/

A lumpy ball emits fuel continuously; the flames lick upward from it. The
chosen frame becomes wqfx/fire_drop (upright, like 1.1's).
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
import fireball

bpy = C.bpy_init()
D = C.WORK + '/firedrop'
BLEND = D + '/firedrop.blend'
FRAMES = 40


def sim():
    sc = C.empty_scene(bpy)
    sc.frame_start, sc.frame_end = 1, FRAMES
    bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 0.4))
    dom = bpy.context.object
    dom.name = 'domain'
    dom.scale = (1.0, 1.0, 1.4)
    bpy.ops.object.transform_apply(scale=True)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=0.2, location=(0, 0, -0.3))
    em = bpy.context.object
    em.name = 'emitter'
    tex = bpy.data.textures.new('lumps', 'CLOUDS')
    tex.noise_scale = 0.1
    disp = em.modifiers.new('disp', 'DISPLACE')
    disp.texture = tex
    disp.strength = 0.08
    m = em.modifiers.new('fluid', 'FLUID')
    m.fluid_type = 'FLOW'
    fs = m.flow_settings
    fs.flow_type = 'FIRE'
    fs.flow_behavior = 'INFLOW'
    fs.surface_distance = 0.06
    fs.fuel_amount = 1.3
    fs.temperature = 2.0
    fs.subframes = 1
    d = dom.modifiers.new('fluid', 'FLUID')
    d.fluid_type = 'DOMAIN'
    ds = d.domain_settings
    ds.domain_type = 'GAS'
    ds.resolution_max = 110
    ds.time_scale = 0.8
    ds.use_adaptive_timesteps = True
    ds.beta = 2.0
    ds.vorticity = 0.25
    ds.burning_rate = 0.85
    ds.flame_vorticity = 0.8
    ds.flame_smoke = 0.3
    ds.use_noise = True
    ds.noise_scale = 2
    ds.noise_strength = 1.4
    ds.cache_directory = D + '/cache'
    ds.cache_type = 'ALL'
    ds.cache_frame_start = 1
    ds.cache_frame_end = FRAMES
    os.makedirs(D, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
    with bpy.context.temp_override(object=dom, active_object=dom, selected_objects=[dom]):
        bpy.ops.fluid.bake_all()
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)


def render(frames, emit=50.0):
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    sc = bpy.context.scene
    C.setup_cycles(bpy, sc, 512, 512, samples=64)
    sc.view_settings.look = 'AgX - Punchy'
    dom = bpy.data.objects['domain']
    dom.data.materials.clear()
    dom.data.materials.append(fireball.fire_material('fire', emit, 4.0))
    bpy.data.objects['emitter'].hide_render = True
    C.ortho_camera(bpy, sc, (0, -20, -0.22), (math.radians(90), 0, 0), 0.74)
    os.makedirs(D + '/raw', exist_ok=True)
    for f in frames:
        C.render_frame(bpy, sc, f, f'{D}/raw/f{f:03d}.tif')


if __name__ == '__main__':
    if sys.argv[1] == 'sim':
        sim()
    else:
        render([int(v) for v in sys.argv[2:]])
    C.finish()
