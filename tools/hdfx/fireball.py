"""Dynamite fireball: Mantaflow fire+smoke burst, rendered additive on black.

  python fireball.py sim            bake the gas sim into work/fireball/
  python fireball.py render A B     render sim frames A..B to work/fireball/raw/
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

bpy = C.bpy_init()
D = C.WORK + '/fireball' + os.environ.get('FB_TAG', '')
BLEND = D + '/fireball.blend'
RES = int(os.environ.get('FB_RES', 150))
HALF = 2.6
FRAMES = 48


def sim():
    sc = C.empty_scene(bpy)
    sc.frame_start, sc.frame_end = 1, FRAMES
    sc.render.fps = 24
    bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 0))
    dom = bpy.context.object
    dom.name = 'domain'
    dom.scale = (HALF, HALF, HALF)
    bpy.ops.object.transform_apply(scale=True)

    # Core charge: a lumpy sphere that swells over the first frames and
    # pushes the gas outward (the solver is incompressible, so a burst has to
    # be driven by a growing inflow region rather than a one-off kick).
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1.0, location=(0, 0, 0))
    em = bpy.context.object
    em.name = 'emitter'
    tex = bpy.data.textures.new('lumps', 'CLOUDS')
    tex.noise_scale = 0.35
    disp = em.modifiers.new('disp', 'DISPLACE')
    disp.texture = tex
    disp.strength = 0.35
    disp.mid_level = 0.5
    for f, s in ((1, 0.14), (2, 0.3), (3, 0.42), (4, 0.0)):
        em.scale = (s, s, s)
        em.keyframe_insert('scale', frame=f)
    m = em.modifiers.new('fluid', 'FLUID')
    m.fluid_type = 'FLOW'
    fs = m.flow_settings
    fs.flow_type = 'BOTH'
    fs.flow_behavior = 'INFLOW'
    fs.flow_source = 'MESH'
    fs.surface_distance = 0.15
    fs.volume_density = 1.0
    fs.fuel_amount = 3.0
    fs.temperature = 3.0
    fs.density = 1.0
    fs.use_initial_velocity = True
    fs.velocity_normal = 6.0
    fs.velocity_random = 2.0
    fs.subframes = 2

    # Burning lobes: small fuel spheres thrown out of the charge on eased
    # paths (fast, then stopping), each a moving mesh inflow. They give the
    # ball its lumpy, cauliflower outline. (Particle flows only emit a few
    # voxels wide, which reads as spikes at full resolution.)
    import random
    rnd = random.Random(5)
    nlobes = 36
    golden = math.pi * (3 - math.sqrt(5))
    for i in range(nlobes):
        zc = 1 - 2 * (i + 0.5) / nlobes
        rad = math.sqrt(1 - zc * zc)
        th = golden * i + rnd.uniform(-0.3, 0.3)
        d = (rad * math.cos(th), rad * math.sin(th), zc)
        reach = rnd.uniform(0.6, 1.25)
        size = rnd.uniform(0.16, 0.3)
        T = rnd.randint(6, 9)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=size, location=(0, 0, 0))
        lobe = bpy.context.object
        lobe.name = f'lobe{i:02d}'
        for f in range(1, T + 1):
            u = (f - 1) / (T - 1)
            k = reach * (1 - (1 - u) ** 2.5)
            lobe.location = tuple(c * k for c in d)
            lobe.keyframe_insert('location', frame=f)
        lobe.scale = (1, 1, 1)
        lobe.keyframe_insert('scale', frame=T)
        lobe.scale = (0, 0, 0)
        lobe.keyframe_insert('scale', frame=T + 1)
        lm = lobe.modifiers.new('fluid', 'FLUID')
        lm.fluid_type = 'FLOW'
        lf = lm.flow_settings
        lf.flow_type = 'BOTH'
        lf.flow_behavior = 'INFLOW'
        lf.flow_source = 'MESH'
        lf.surface_distance = 0.12
        lf.fuel_amount = 2.0
        lf.temperature = 2.5
        lf.density = 1.0
        lf.use_initial_velocity = True
        lf.velocity_factor = 0.5
        lf.subframes = 4

    # Turbulence field to curl the burst into billows.
    bpy.ops.object.effector_add(type='TURBULENCE', location=(0, 0, 0))
    tf = bpy.context.object
    tf.field.strength = 1.5
    tf.field.size = 1.0
    tf.field.flow = 0.0

    d = dom.modifiers.new('fluid', 'FLUID')
    d.fluid_type = 'DOMAIN'
    ds = d.domain_settings
    ds.domain_type = 'GAS'
    ds.resolution_max = RES
    ds.use_adaptive_domain = False
    ds.time_scale = 0.8
    ds.cfl_condition = 3.0
    ds.use_adaptive_timesteps = True
    ds.timesteps_max = 10
    ds.alpha = -0.1
    ds.beta = 0.45        # little lift: the sprite is randomly rotated
    ds.vorticity = 0.35
    ds.burning_rate = 0.32
    ds.flame_smoke = 1.5
    ds.flame_vorticity = 0.8
    ds.flame_ignition = 1.25
    ds.flame_max_temp = 3.5
    ds.flame_smoke_color = (0.1, 0.085, 0.075)
    ds.use_dissolve_smoke = True
    ds.dissolve_speed = 40
    ds.use_dissolve_smoke_log = True
    ds.use_noise = RES >= 100
    ds.noise_scale = 2
    ds.noise_strength = 1.0
    ds.noise_pos_scale = 1.5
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


def fire_material(name, emit=60.0, soot=9.0, pw=1.6):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    n = C.Nodes(nt)
    out = n.new('ShaderNodeOutputMaterial')
    flame = n.attr('flame')
    dens = n.attr('density')
    # Hot core white-yellow, then orange, then a dull red rim.
    col = n.ramp(flame, [
        (0.0, (0, 0, 0)),
        (0.03, (0.25, 0.015, 0.0)),
        (0.15, (1.0, 0.16, 0.01)),
        (0.4, (1.0, 0.42, 0.06)),
        (0.75, (1.0, 0.75, 0.3)),
        (1.0, (1.0, 0.95, 0.75)),
    ])
    strength = n.math('MULTIPLY', n.math('POWER', flame, pw), emit)
    em = n.new('ShaderNodeEmission')
    n.link(col, em.inputs['Color'])
    n.link(strength, em.inputs['Strength'])
    ab = n.new('ShaderNodeVolumeAbsorption')
    ab.inputs['Color'].default_value = (0.04, 0.035, 0.03, 1)
    n.link(n.math('MULTIPLY', dens, soot), ab.inputs['Density'])
    add = n.new('ShaderNodeAddShader')
    n.link(em.outputs[0], add.inputs[0])
    n.link(ab.outputs[0], add.inputs[1])
    n.link(add.outputs[0], out.inputs['Volume'])
    return mat


def flash_ball(sc, strength):
    """Frame 0: the detonation flash, a hot glowing ball of gas."""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.8)
    ball = bpy.context.object
    mat = bpy.data.materials.new('flash')
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    n = C.Nodes(nt)
    x, y, z = C.coords(n)
    r = (x * x + y * y + z * z).sqrt()
    wob = C.noise(n, x * 2.5, y * 2.5, z * 2.5, w=1.3, scale=1.0, detail=4.0, rough=0.6)
    rr = r * (wob * 0.6 + 0.7)
    core = (-(rr / 0.28) * (rr / 0.28)).exp()
    halo = (-(rr / 0.55) * (rr / 0.55)).exp() * 0.15
    col = n.ramp((core * 1.0).s, [(0.0, (1.0, 0.45, 0.08)), (0.5, (1.0, 0.8, 0.45)),
                                  (1.0, (1.0, 0.97, 0.88))])
    em = n.new('ShaderNodeEmission')
    n.link(col, em.inputs['Color'])
    n.link(((core + halo) * strength).s, em.inputs['Strength'])
    out = n.new('ShaderNodeOutputMaterial')
    n.link(em.outputs[0], out.inputs['Volume'])
    ball.data.materials.append(mat)


def render(a, b, scale=4.6, samples=24, res=512, tag='raw', emit=60.0, soot=9.0, pw=1.6,
           flash=0.0, nonoise=0, cz=0.0):
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    sc = bpy.context.scene
    C.setup_cycles(bpy, sc, res, res, samples=samples)
    sc.view_settings.look = 'AgX - Punchy'
    dom = bpy.data.objects['domain']
    dom.data.materials.clear()
    dom.data.materials.append(fire_material('fire', emit, soot, pw))
    if nonoise:
        dom.modifiers['fluid'].domain_settings.use_noise = False
    for o in bpy.data.objects:
        if o.name == 'emitter' or o.name.startswith('lobe'):
            o.hide_render = True
    C.ortho_camera(bpy, sc, (0, -20, cz), (math.radians(90), 0, 0), scale)
    if flash:
        flash_ball(sc, flash)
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
