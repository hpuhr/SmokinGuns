"""Explosion smoke: Mantaflow smoke from a ground burst, lit, RGBA.

  python smoke.py sim            bake the gas sim into work/smoke/
  python smoke.py render A B     render sim frames A..B to work/smoke/raw/

The domain floor is the ground. A hot half-dome of smoke is pushed out of
the ground by a swelling emitter plus dust thrown out by particles; heat
lifts it into a billowing column that spreads and thins (log dissolve).
Rendered with a sun and soft sky light over a transparent film.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

bpy = C.bpy_init()
D = C.WORK + '/smoke'
BLEND = D + '/smoke.blend'
RES = 144
FRAMES = 60
HX, HZ = 3.4, 2.9        # domain half width, half height


def sim():
    sc = C.empty_scene(bpy)
    sc.frame_start, sc.frame_end = 1, FRAMES
    sc.render.fps = 24
    bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, HZ))
    dom = bpy.context.object
    dom.name = 'domain'
    dom.scale = (HX, HX, HZ)
    bpy.ops.object.transform_apply(scale=True)

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1.0, location=(0, 0, 0))
    em = bpy.context.object
    em.name = 'emitter'
    tex = bpy.data.textures.new('lumps', 'CLOUDS')
    tex.noise_scale = 0.3
    disp = em.modifiers.new('disp', 'DISPLACE')
    disp.texture = tex
    disp.strength = 0.4
    for f, s in ((1, 0.25), (3, 0.6), (5, 0.85), (6, 0.9), (7, 0.0)):
        em.scale = (s, s, s * 0.8)
        em.keyframe_insert('scale', frame=f)
    m = em.modifiers.new('fluid', 'FLUID')
    m.fluid_type = 'FLOW'
    fs = m.flow_settings
    fs.flow_type = 'SMOKE'
    fs.flow_behavior = 'INFLOW'
    fs.flow_source = 'MESH'
    fs.surface_distance = 0.2
    fs.density = 2.0
    fs.temperature = 2.0
    fs.smoke_color = (0.45, 0.4, 0.34)
    fs.use_initial_velocity = True
    fs.velocity_normal = 3.0
    fs.velocity_random = 1.5
    fs.velocity_coord = (0.0, 0.0, 4.0)
    fs.subframes = 2

    # Dust thrown out low and wide: particles leave smoky trails.
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.3, location=(0, 0, 0.15))
    deb = bpy.context.object
    deb.name = 'dust'
    deb.modifiers.new('ps', 'PARTICLE_SYSTEM')
    ps = deb.particle_systems[0]
    pst = ps.settings
    pst.count = 500
    pst.frame_start = 1
    pst.frame_end = 3
    pst.lifetime = 12
    pst.lifetime_random = 0.6
    pst.emit_from = 'VOLUME'
    pst.normal_factor = 0.0
    pst.factor_random = 6.0
    pst.damping = 0.18
    pst.effector_weights.gravity = 0.3
    ps.seed = 3
    pm = deb.modifiers.new('fluid', 'FLUID')
    pm.fluid_type = 'FLOW'
    pf = pm.flow_settings
    pf.flow_type = 'SMOKE'
    pf.flow_behavior = 'INFLOW'
    pf.flow_source = 'PARTICLES'
    pf.particle_system = ps
    pf.use_particle_size = False
    pf.particle_size = 0.3
    pf.density = 1.5
    pf.temperature = 0.6
    pf.use_initial_velocity = True
    pf.velocity_factor = 0.4
    pf.subframes = 5

    bpy.ops.object.effector_add(type='TURBULENCE', location=(0, 0, 1))
    tf = bpy.context.object
    tf.field.strength = 5.0
    tf.field.size = 0.6

    d = dom.modifiers.new('fluid', 'FLUID')
    d.fluid_type = 'DOMAIN'
    ds = d.domain_settings
    ds.domain_type = 'GAS'
    ds.resolution_max = RES
    ds.use_adaptive_domain = False
    ds.time_scale = 0.45
    ds.cfl_condition = 3.0
    ds.use_adaptive_timesteps = True
    ds.timesteps_max = 8
    ds.alpha = 0.15
    ds.beta = 3.0
    ds.vorticity = 0.45
    ds.use_dissolve_smoke = True
    ds.dissolve_speed = 45
    ds.use_dissolve_smoke_log = True
    ds.use_noise = True
    ds.noise_scale = 2
    ds.noise_strength = 1.6
    ds.noise_pos_scale = 2.0
    ds.use_collision_border_top = False
    ds.cache_directory = D + '/cache'
    ds.cache_type = 'ALL'
    ds.cache_data_format = 'OPENVDB'
    ds.cache_frame_start = 1
    ds.cache_frame_end = FRAMES
    os.makedirs(D, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
    with bpy.context.temp_override(object=dom, active_object=dom, selected_objects=[dom]):
        bpy.ops.fluid.bake_all()
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)


def smoke_material(dens_k=6.0):
    mat = bpy.data.materials.new('smoke')
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    n = C.Nodes(nt)
    out = n.new('ShaderNodeOutputMaterial')
    pv = n.new('ShaderNodeVolumePrincipled')
    pv.inputs['Color'].default_value = (0.3, 0.27, 0.225, 1)
    pv.inputs['Absorption Color'].default_value = (0.32, 0.28, 0.23, 1)
    pv.inputs['Anisotropy'].default_value = 0.25
    pv.inputs['Density Attribute'].default_value = ''
    dens = C.Expr(n, n.attr('density'))
    n.link(((dens - 0.01).max(0.0) * dens_k).s, pv.inputs['Density'])
    n.link(pv.outputs[0], out.inputs['Volume'])
    return mat


def render(a, b, scale=6.6, samples=48, res=512, tag='raw', dens=12.0, fade=1.0):
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    sc = bpy.context.scene
    C.setup_cycles(bpy, sc, res, res, samples=samples, denoise=True, transparent=True)
    sc.cycles.volume_bounces = 2
    sc.world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.55, 0.6, 0.7, 1)
    sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.9
    sun = bpy.data.lights.new('sun', 'SUN')
    sun.energy = 3.2
    sun.angle = math.radians(3)
    sun.color = (1.0, 0.95, 0.88)
    so = bpy.data.objects.new('sun', sun)
    sc.collection.objects.link(so)
    so.rotation_euler = (math.radians(50), 0, math.radians(-35))
    dom = bpy.data.objects['domain']
    dom.data.materials.clear()
    dom.data.materials.append(smoke_material(dens * fade))
    for o in ('emitter', 'dust'):
        bpy.data.objects[o].hide_render = True
    bpy.data.objects['dust'].show_instancer_for_render = False
    # Slightly above ground, looking a little down; ground at ~33% height.
    tilt = math.radians(8)
    zc = scale * 0.17
    C.ortho_camera(bpy, sc, (0, -30 * math.cos(tilt), zc + 30 * math.sin(tilt)),
                   (math.radians(90) - tilt, 0, 0), scale)
    os.makedirs(f'{D}/{tag}', exist_ok=True)
    for f in range(a, b + 1):
        C.render_frame(bpy, sc, f, f'{D}/{tag}/f{f:03d}.tif')


if __name__ == '__main__':
    if sys.argv[1] == 'sim':
        sim()
    else:
        kw = {}
        for s in sys.argv[4:]:
            k, v = s.split('=')
            kw[k] = v if k == 'tag' else float(v) if '.' in v else int(v)
        render(int(sys.argv[2]), int(sys.argv[3]), **kw)
    C.finish()
