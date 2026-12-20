"""The "Smokin' Guns" logo of the main menu, rendered in Blender (Cycles): ivory lettering with a dark
outline on a gentle arch, an HD Peacemaker at each end with smoke rising from its muzzle, a soft shadow,
on a transparent background.

    systemd-run --user --scope -p MemoryMax=16G -p MemorySwapMax=0 -q nice \\
      ~/tools/stunts_remaster/env/bin/python tools/menuart/logo_scene.py OUT.png FONT.ttf [--preview] [--badge]

FONT is Sancreek (SIL Open Font License, https://github.com/googlefonts/sancreek). The picture has the aspect
of the logo's rect in ui/main.menu (350 x 138 of 640 x 480) on a 16:9 screen. --badge renders the small logo
of the bottom left corner instead (sg_logo2): SG over two crossed Peacemakers.
"""
import math
import os
import sys
import numpy as np
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import guns  # noqa: E402
import props  # noqa: E402

ASPECT = (350 / 640 * 16) / (138 / 480 * 9)          # 3.38
W = 3150
H = round(W / ASPECT)
# --badge: the small logo in the bottom left corner of the main menu (sg_sm_logo, 48 x 48 of 640 x 480):
# SG over two crossed Peacemakers
BADGE = False
BADGE_ASPECT = 16 / 12
BADGE_W = 640
BADGE_SCALE = 2.75                                      # the camera's width, in letter heights


def setup(samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    p = bpy.context.preferences.addons['cycles'].preferences
    p.compute_device_type = 'OPTIX'
    p.get_devices()
    for d in p.devices:
        d.use = d.type == 'OPTIX'
    sc.cycles.device = 'GPU'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Punchy'
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    return sc


def text_mesh(body, font, size, extrude, bevel, offset, name):
    """a text as a mesh object (so deform modifiers apply), centred on x"""
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body
    cu.font = bpy.data.fonts.load(font, check_existing=True)
    cu.size = size
    cu.align_x = 'CENTER'
    cu.extrude = extrude
    cu.bevel_depth = bevel
    cu.bevel_resolution = 4
    cu.offset = offset
    o = bpy.data.objects.new(name + '_text', cu)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o)
    m = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(m)
    return m


def arch(o, radius):
    """bend the text round a circle of `radius` below it, so the letters lean along a gentle arch"""
    for v in o.data.vertices:
        t = v.co.x / radius
        r = radius + v.co.y
        v.co.x, v.co.y = r * math.sin(t), r * math.cos(t) - radius


def ivory():
    m, b = props._mat('logo_ivory')
    nt = m.node_tree
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n = props._noise(nt, 6, 8, tc.outputs['Object'])
    c = props._ramp(nt, n.outputs['Fac'], (0.80, 0.74, 0.60, 1), (0.62, 0.53, 0.38, 1), 0.45, 0.8)
    nt.links.new(c.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.42
    b.inputs['Coat Weight'].default_value = 0.2
    return m


def smoke_material(seed):
    """thin grey smoke: noisy density that fades to nothing at the puff's edge (object space radius 1)"""
    m = bpy.data.materials.new('smoke%d' % seed); m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes['Principled BSDF'])
    vol = nt.nodes.new('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value = (0.75, 0.72, 0.68, 1)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 1.6
    nz.inputs['Detail'].default_value = 10; nz.inputs['Distortion'].default_value = 1.2
    nz.noise_dimensions = '4D'
    nz.inputs['W'].default_value = seed
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    r = props._ramp(nt, nz.outputs['Fac'], (0, 0, 0, 1), (1, 1, 1, 1), 0.45, 0.72)
    g = nt.nodes.new('ShaderNodeTexGradient'); g.gradient_type = 'SPHERICAL'
    nt.links.new(tc.outputs['Object'], g.inputs['Vector'])
    fall = nt.nodes.new('ShaderNodeMath'); fall.operation = 'POWER'; fall.inputs[1].default_value = 1.5
    nt.links.new(g.outputs['Fac'], fall.inputs[0])
    m1 = nt.nodes.new('ShaderNodeMath'); m1.operation = 'MULTIPLY'
    nt.links.new(r.outputs['Color'], m1.inputs[0]); nt.links.new(fall.outputs['Value'], m1.inputs[1])
    m2 = nt.nodes.new('ShaderNodeMath'); m2.operation = 'MULTIPLY'; m2.inputs[1].default_value = 14.0
    nt.links.new(m1.outputs['Value'], m2.inputs[0]); nt.links.new(m2.outputs['Value'], vol.inputs['Density'])
    nt.links.new(vol.outputs['Volume'], nt.nodes['Material Output'].inputs['Volume'])
    return m


def smoke(start, direction, length, seed, col):
    """a wisp of gun smoke: soft volume puffs along a wavering line, widening as it rises. Seen by the
    camera only, so it darkens nothing on the shadow catcher."""
    m = smoke_material(seed)
    d = Vector(direction).normalized()
    side = Vector((-d.y, d.x, 0))
    n = 9
    parent = bpy.data.objects.new('smoke%d' % seed, None)
    col.objects.link(parent)
    for i in range(n):
        t = i / (n - 1)
        p = Vector(start) + d * length * t + side * (0.20 * length * math.sin(t * 5.0 + seed) * t)
        rad = 0.035 + 0.10 * t ** 1.1
        me = bpy.data.meshes.new('puff')
        import bmesh
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0); bm.to_mesh(me); bm.free()
        me.materials.append(m)
        o = bpy.data.objects.new('puff%d_%d' % (seed, i), me)
        o.location = p; o.scale = (rad, rad, rad)
        o.rotation_euler = (seed + i, 2 * i, 0.7 * i)
        for k in ('visible_diffuse', 'visible_glossy', 'visible_transmission', 'visible_volume_scatter',
                  'visible_shadow'):
            setattr(o, k, False)
        o.parent = parent
        col.objects.link(o)
    return parent


OUTLINE = (40, 24, 14)        # the dark brown edge round the letters, as 1.1's


def build_badge(sc):
    col = sc.collection
    face = text_mesh('SG', FONT, 1.3, 0.07, 0.011, 0.0, 'logo_face')
    face.data.materials.append(ivory())
    vs = np.array([v.co[:] for v in face.data.vertices])
    lo, hi = vs.min(0), vs.max(0)
    face.location = (-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, 0)
    things = [face]
    top = -0.02                                         # the guns lie under the letters, one under the other
    for side in (-1, 1):
        # an X: muzzles up and out, grips down, crossing at the middle of their length
        g = guns.gun('peacemaker', 0, col, mirror=side > 0)
        s = 1.90 / g['size'][0]
        g.scale = (s, s, s)
        ang = math.radians(52)
        g.rotation_euler.z = math.pi - ang if side < 0 else ang
        bpy.context.view_layer.update()
        pts = np.array([(c.matrix_world @ v.co)[:] for c in g.children for v in c.data.vertices])
        lo, hi = pts.min(0), pts.max(0)
        g.location = (-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2 - 0.05, top - hi[2])
        top = top - (hi[2] - lo[2]) - 0.01
        things.append(g)
    bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, top - 0.04))     # under both guns
    catcher = bpy.context.object
    catcher.is_shadow_catcher = True
    lights_and_world(sc, col)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    col.objects.link(cam); sc.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = BADGE_SCALE
    cam.location = (0, -0.04, 10)
    return face, things, catcher


def lights_and_world(sc, col):
    # light: a key from the top left, a fill, a dim warm world
    def area(name, loc, size, energy, colour, shadow=True):
        L = bpy.data.lights.new(name, 'AREA'); L.energy = energy; L.size = size; L.color = colour
        L.use_shadow = shadow
        o = bpy.data.objects.new(name, L); o.location = loc
        o.rotation_euler = (-Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        col.objects.link(o)
    area('key', (-2.0, 2.5, 4.0), 0.8, 900, (1.0, 0.9, 0.78))
    area('fill', (3.5, -2.0, 3.0), 3.0, 260, (0.8, 0.85, 1.0), shadow=False)   # one shadow only
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.25, 0.2, 0.16, 1)
    w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.5


def build(sc):
    if BADGE:
        return build_badge(sc)
    col = sc.collection
    # the lettering: ivory with a bevel, on a gentle arch
    face = text_mesh('SMOKIN\u2019  GUNS', FONT, 1.0, 0.06, 0.009, 0.0, 'logo_face')
    face.data.materials.append(ivory())
    arch(face, 9.0)
    vs = np.array([v.co[:] for v in face.data.vertices])
    lo, hi = vs.min(0), vs.max(0)
    face.location = (-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, 0)
    half = (hi[0] - lo[0]) / 2
    top = (hi[1] - lo[1]) / 2

    # a Peacemaker at each end, muzzle up and in, behind the letters, and smoke from its muzzle
    gl = 1.6                                            # gun length, letter heights
    things = [face]
    for side in (-1, 1):
        # lying on the side that keeps its top up: the left gun shows its right side, the right gun its left
        g = guns.gun('peacemaker', 0, col, mirror=side < 0)
        s = gl / g['size'][0]
        g.scale = (s, s, s)
        ang = math.radians(24)
        g.rotation_euler.z = ang if side < 0 else math.pi - ang
        g.location = (side * (half - 0.15), 0, -0.12)
        bpy.context.view_layer.update()
        pts = [c.matrix_world @ v.co for c in g.children for v in c.data.vertices]
        ymin = min(p.y for p in pts)
        g.location.y += -0.78 - ymin                     # the grip's foot near the bottom of the picture
        bpy.context.view_layer.update()
        best = None                                      # the muzzle: the gun's foremost point
        for c in g.children:
            for v in c.data.vertices:
                if best is None or v.co.x > best[0]:
                    best = (v.co.x, c.matrix_world @ v.co)
        sm = smoke(best[1] + Vector((0, 0.03, 0.05)), (-side * 0.35, 1.0, 0), 0.27, 3 if side < 0 else 8, col)
        things += [g, sm]

    # a shadow catcher behind everything
    bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, -0.25))
    catcher = bpy.context.object
    catcher.is_shadow_catcher = True

    lights_and_world(sc, col)

    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    col.objects.link(cam); sc.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 2 * half + 1.2
    height = cam.data.ortho_scale / ASPECT
    cam.location = (0, -0.84 + height / 2, 10)
    return face, things, catcher


def compose(dirpath, out, px_per_unit):
    """logo.png: the render over a dark outline round the letters. The shadow alone fades out towards the
    picture's edges, so a gun's shadow does not end in a hard line there."""
    from PIL import Image, ImageFilter
    full = Image.open(os.path.join(dirpath, 'full.png')).convert('RGBA')
    a_full = np.asarray(full.getchannel('A'), np.float32)
    a_obj = np.asarray(Image.open(os.path.join(dirpath, 'objects.png')).getchannel('A'), np.float32)
    h, w = a_full.shape
    def ramp(n, width):
        i = np.arange(n, dtype=np.float32)
        return np.clip(np.minimum(i, n - 1 - i) / width, 0, 1) ** 1.5
    fade = np.outer(ramp(h, 0.10 * h), ramp(w, 0.05 * w))
    a = np.maximum(a_obj, a_full * fade)
    full.putalpha(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)))
    letters = Image.open(os.path.join(dirpath, 'letters.png')).getchannel('A')
    r = max(3, round(0.045 * px_per_unit)) | 1
    edge = letters.filter(ImageFilter.MaxFilter(r)).filter(ImageFilter.GaussianBlur(r / 10))
    under = Image.new('RGBA', full.size, (*OUTLINE, 0))
    under.putalpha(edge)
    under.alpha_composite(full)
    under.save(out, optimize=True)


def main():
    global FONT, BADGE
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    out, FONT = a[0], a[1]
    preview = '--preview' in a
    BADGE = '--badge' in a
    aspect = BADGE_ASPECT if BADGE else ASPECT
    work = out + '.passes'
    os.makedirs(work, exist_ok=True)
    w = (BADGE_W if BADGE else W) // (4 if preview else 1)
    if '--pass' not in a:                               # each pass in a process of its own
        import subprocess
        for p in ('full', 'letters', 'objects'):
            subprocess.run([sys.executable, os.path.abspath(__file__)] + a + ['--pass', p], check=True)
        sc_scale = w / (BADGE_SCALE if BADGE else 2 * 2.55 + 1.2)   # pixels per unit, near enough for the outline
        compose(work, out, sc_scale)
        return
    which = a[a.index('--pass') + 1]
    sc = setup(64 if preview else 512)
    sc.render.resolution_x, sc.render.resolution_y = w, round(w / aspect)
    face, things, catcher = build(sc)
    if which == 'letters':                              # only the letters, for the outline
        for t in things[1:]:
            for o in [t] + list(t.children_recursive):
                o.visible_camera = False
        catcher.hide_render = True
        sc.cycles.samples = 16
        sc.cycles.use_denoising = False
    if which == 'objects':                              # everything but the shadow, for its alpha only
        catcher.hide_render = True
        sc.cycles.samples = 32
    sc.render.filepath = os.path.join(work, which + '.png')
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    main()
