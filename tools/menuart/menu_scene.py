"""The main menu's table, rendered in Blender (Cycles): the HD revolvers, cartridges, cards, the cleaning kit
and photographs on old planks, lit by a warm lamp. Run with the bpy python, memory-capped:

    systemd-run --user --scope -p MemoryMax=16G -p MemorySwapMax=0 -q nice \\
      ~/tools/stunts_remaster/env/bin/python tools/menuart/menu_scene.py OUTDIR [--preview] [--only-full] [--samples N]

Writes OUTDIR/full.png (16-bit, the whole picture), OUTDIR/items.png (alpha: where the props are, the
table cut out) and OUTDIR/mask_<group>.png (alpha of each menu button's group of props, for the glow when
the mouse is over it). menu_compose.py makes the menu's pictures from them.

The groups follow the buttons of ui/main.menu: create (Peacemaker and cartridges), join (Schofield and
Remington crossed), settings (cleaning kit), demos (photographs), quit (cards).
"""
import math
import os
import sys
import numpy as np
import bpy
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import guns  # noqa: E402
import props  # noqa: E402
from props import MM  # noqa: E402

TEX = props.TEX
W, H = 3840, 2160
ONLY_FULL = False
GUN_LENGTH = {'peacemaker': 0.330, 'schofield': 0.318, 'remington58': 0.337}   # real overall lengths, m
GUN_FRAME = {'peacemaker': 0, 'schofield': 19, 'remington58': 189}


def args():
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    out = a[0]
    preview = '--preview' in a
    global ONLY_FULL
    ONLY_FULL = '--only-full' in a
    samples = int(a[a.index('--samples') + 1]) if '--samples' in a else (64 if preview else 768)
    return out, preview, samples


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
    sc.cycles.max_bounces = 8
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Punchy'
    sc.render.resolution_x, sc.render.resolution_y = W, H
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_depth = '16'
    return sc


def collection(name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


# --- table, light, camera ---

def table(col):
    m = bpy.data.materials.new('table'); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    def img(name, colour):
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = bpy.data.images.load(os.path.join(TEX, name))
        if not colour:
            t.image.colorspace_settings.name = 'Non-Color'
        t.interpolation = 'Cubic'
        return t
    d, r, h = img('table_d.png', True), img('table_r.png', False), img('table_h.png', False)
    nt.links.new(d.outputs['Color'], b.inputs['Base Color'])
    nt.links.new(r.outputs['Color'], b.inputs['Roughness'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Distance'].default_value = 0.0015
    bump.inputs['Strength'].default_value = 1.0
    nt.links.new(h.outputs['Color'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Coat Weight'].default_value = 0.04          # an old waxed top
    b.inputs['Coat Roughness'].default_value = 0.5
    sx, sy = 1.6, 1.2
    me = bpy.data.meshes.new('table')
    me.from_pydata([(-sx / 2, -sy / 2, 0), (sx / 2, -sy / 2, 0), (sx / 2, sy / 2, 0), (-sx / 2, sy / 2, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    uv.data.foreach_set('uv', [0, 0, 1, 0, 1, 1, 0, 1])
    me.materials.append(m)
    o = bpy.data.objects.new('table', me)
    col.objects.link(o)
    return o


def lights(sc):
    # the room round the table, for the metal to reflect: a dark ceiling, dim walls with some structure,
    # the floor, and a window to the left
    w = bpy.data.worlds.new('room'); sc.world = w; w.use_nodes = True
    nt = w.node_tree; N, L = nt.nodes, nt.links
    bg = N['Background']
    tc = N.new('ShaderNodeTexCoord')
    sep = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Generated'], sep.inputs['Vector'])
    ramp = N.new('ShaderNodeValToRGB')            # by height of the direction: floor, walls, ceiling
    el = ramp.color_ramp.elements
    el[0].position, el[0].color = 0.30, (0.020, 0.014, 0.010, 1)
    el[1].position, el[1].color = 0.95, (0.010, 0.008, 0.007, 1)
    for pos, col in ((0.47, (0.030, 0.020, 0.014, 1)), (0.55, (0.090, 0.065, 0.045, 1)), (0.72, (0.050, 0.036, 0.026, 1))):
        e = el.new(pos); e.color = col
    zmap = N.new('ShaderNodeMapRange')            # z -1..1 -> 0..1
    zmap.inputs['From Min'].default_value = -1.0
    L.new(sep.outputs['Z'], zmap.inputs['Value']); L.new(zmap.outputs['Result'], ramp.inputs['Fac'])
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 2.5; nz.inputs['Detail'].default_value = 3
    L.new(tc.outputs['Generated'], nz.inputs['Vector'])
    mul = N.new('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'
    mul.inputs['Factor'].default_value = 0.8
    L.new(ramp.outputs['Color'], mul.inputs['A'])
    nzr = N.new('ShaderNodeMapRange'); nzr.inputs['From Min'].default_value = 0.3; nzr.inputs['From Max'].default_value = 0.7
    nzr.inputs['To Min'].default_value = 0.4; nzr.inputs['To Max'].default_value = 1.8
    L.new(nz.outputs['Fac'], nzr.inputs['Value'])
    L.new(nzr.outputs['Result'], mul.inputs['B'])
    L.new(mul.outputs['Result'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 1.0

    def area(name, loc, target, size, energy, colour, shape='DISK', spread=180):
        L = bpy.data.lights.new(name, 'AREA'); L.energy = energy; L.color = colour
        L.shape = shape; L.size = size; L.spread = math.radians(spread)
        o = bpy.data.objects.new(name, L); o.location = loc
        d = Vector(target) - Vector(loc)
        o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        sc.collection.objects.link(o)
        return o
    # the lamp: warm, above and behind the table to the right, so the metal shows its highlights
    area('lamp', (0.40, 0.55, 1.10), (0.04, -0.10, 0), 0.45, 9, (1.0, 0.82, 0.62), spread=50)
    # a window far to the left: a soft cool fill
    area('window', (-1.6, -0.2, 1.1), (0, 0.05, 0), 1.2, 10, (0.78, 0.86, 1.0), 'RECTANGLE')
    # a faint warm bounce from the room behind the camera
    area('bounce', (0.0, -1.3, 0.7), (0, 0.1, 0), 1.6, 10, (1.0, 0.85, 0.7), 'RECTANGLE')


def camera(sc):
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam); sc.camera = cam
    cam.data.lens = 36
    cam.data.sensor_fit = 'HORIZONTAL'; cam.data.sensor_width = 36
    cam.location = (0.0, -0.58, 0.80)
    target = Vector((0.0, 0.04, 0.0))
    cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = 8.0
    bpy.context.view_layer.update()
    cam.data.dof.focus_distance = (table_point(cam, 0.5, 0.62) - cam.location).length
    bpy.context.view_layer.update()
    return cam


def table_point(cam, fx, fy):
    """the point on the table (z = 0) seen at a picture position: fx from the left, fy from the top, 0..1"""
    c = cam.data
    aspect = W / H
    half_w = c.sensor_width / 2 / c.lens
    d_cam = Vector(((fx - 0.5) * 2 * half_w, (0.5 - fy) * 2 * half_w / aspect, -1))
    d = cam.matrix_world.to_3x3() @ d_cam
    o = cam.matrix_world.translation
    t = -o.z / d.z
    return Vector((o.x + d.x * t, o.y + d.y * t, 0))


def put(obj, cam, fx, fy, turn_deg, z=0.0):
    p = table_point(cam, fx, fy)
    obj.location = (p.x, p.y, z)
    obj.rotation_euler.z = math.radians(turn_deg)


# --- the groups of props ---

def gun(name, col, mirror=False):
    root = guns.gun(name, GUN_FRAME[name], col, mirror=mirror)
    s = GUN_LENGTH[name] / root['size'][0]
    root.scale = (s, s, s)
    return root


def objects_of(root):
    return [root] + [c for c in root.children_recursive]


def bvh(root):
    """a BVH tree of all meshes under root, in world space"""
    bpy.context.view_layer.update()
    verts, polys = [], []
    for o in objects_of(root):
        if o.type != 'MESH':
            continue
        M = o.matrix_world
        base = len(verts)
        verts += [M @ v.co for v in o.data.vertices]
        polys += [[base + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(verts, polys)


def rest_on(upper, lower, pivot_local_x, axis_turn_deg):
    """lift `upper` (a gun lying flat) by turning it about a horizontal axis through the point
    `pivot_local_x` of its length (its butt end stays on the table) until it no longer cuts `lower`"""
    bpy.context.view_layer.update()
    base = upper.matrix_world.copy()
    lo = bvh(lower)
    for step in range(0, 120):
        ang = math.radians(0.25 * step)
        upper.matrix_world = base
        bpy.context.view_layer.update()
        d = Vector((math.cos(math.radians(axis_turn_deg)), math.sin(math.radians(axis_turn_deg)), 0))
        piv = base.translation + d * pivot_local_x
        R = Matrix.Translation(piv) @ Matrix.Rotation(ang, 4, Vector((-d.y, d.x, 0))) @ Matrix.Translation(-piv)
        upper.matrix_world = R @ base
        if not bvh(upper).overlap(lo):
            print('rest_on: lifted by', round(math.degrees(ang), 2), 'degrees')
            return
    print('rest_on: no free position found')


def build(cam):
    groups = {k: collection('g_' + k) for k in ('create', 'join', 'settings', 'demos', 'quit')}

    # create: the Peacemaker, muzzle to the left, and loose cartridges below it
    g = groups['create']
    pm = gun('peacemaker', g)
    put(pm, cam, 0.37, 0.42, 188)
    rng = np.random.default_rng(45)
    spots = [(0.285, 0.535, 20), (0.330, 0.560, 75), (0.375, 0.545, 150), (0.420, 0.575, -30), (0.300, 0.600, 110),
             (0.455, 0.540, 200)]
    for i, (fx, fy, a) in enumerate(spots):
        c = props.cartridge(g, f'round{i}')
        put(c, cam, fx, fy, a)
    c = props.cartridge(g, 'spent0', spent=True)
    put(c, cam, 0.47, 0.61, 35)

    # join: the Schofield flat, the Remington crossing over it, muzzles up
    g = groups['join']
    sf = gun('schofield', g, mirror=True)
    put(sf, cam, 0.70, 0.71, 52)
    rm = gun('remington58', g)
    put(rm, cam, 0.765, 0.70, 128)
    rem_dir = 128
    rest_on(rm, sf, -0.12, rem_dir)

    # settings: the oil can, the rod, the brush and a rag, top right
    g = groups['settings']
    can = props.oil_can(g)
    put(can, cam, 0.915, 0.20, 20)
    rg = props.rag(g)
    put(rg, cam, 0.86, 0.33, 15)
    rod = props.cleaning_rod(g)
    put(rod, cam, 0.70, 0.30, -14)
    rod.location.z = 0.006                                 # it lies on the rag
    br = props.bore_brush(g)
    put(br, cam, 0.80, 0.395, 160)

    # demos: two cabinet photographs, partly off the bottom of the picture
    g = groups['demos']
    p1 = props.photo(g, 'photo2.png', 'photo_under')
    put(p1, cam, 0.20, 0.90, 14)
    p2 = props.photo(g, 'photo.png', 'photo_top')
    put(p2, cam, 0.32, 0.88, -7, z=1.6 * MM)

    # quit: the dead man's hand fanned out, the fifth card face down, the rest of the deck
    g = groups['quit']
    hand = [('card_AS', 0.065, 0.585, 38), ('card_AC', 0.095, 0.575, 24), ('card_8S', 0.125, 0.570, 10),
            ('card_8C', 0.155, 0.572, -4)]
    for i, (face, fx, fy, a) in enumerate(hand):
        o = props.card(g, face, f'hand{i}')
        put(o, cam, fx, fy, a, z=i * 0.45 * MM)
    o = props.card(g, None, 'hole')
    put(o, cam, 0.205, 0.64, -32)
    for i in range(14):                                     # the deck, a little untidy
        o = props.card(g, None, f'deck{i}')
        put(o, cam, 0.045 + 0.0004 * math.sin(i * 1.7), 0.70 + 0.0005 * math.cos(i * 2.3), 70 + 2.5 * math.sin(i * 0.9),
            z=i * 0.34 * MM)
    return groups


def render(sc, path, samples=None, transparent=False, denoise=True):
    if samples:
        sc.cycles.samples = samples
    sc.render.film_transparent = transparent
    sc.cycles.use_denoising = denoise
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


PASSES = ['full', 'items', 'mask_create', 'mask_join', 'mask_settings', 'mask_demos', 'mask_quit']


def main():
    """each pass renders in a process of its own: Blender crashed when holdouts changed between renders"""
    out, preview, samples = args()
    os.makedirs(out, exist_ok=True)
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    if '--pass' not in a:
        import subprocess
        for p in (['full'] if ONLY_FULL else PASSES):
            subprocess.run([sys.executable, os.path.abspath(__file__)] + a + ['--pass', p], check=True)
        return
    which = a[a.index('--pass') + 1]
    sc = setup(samples)
    global W, H
    if preview:
        W, H = W // 4, H // 4
        sc.render.resolution_x, sc.render.resolution_y = W, H
    cam = camera(sc)
    tab = table(collection('table'))
    lights(sc)
    groups = build(cam)
    path = os.path.join(out, which + '.png')
    if which == 'full':
        render(sc, path)
        return
    # the props alone: the table as a holdout leaves only their coverage in alpha; for a group's mask the
    # camera does not see the other groups (holdouts on them crash Cycles 5.0)
    tab.is_holdout = True
    if which.startswith('mask_'):
        for name, g in groups.items():
            for o in g.all_objects:
                o.visible_camera = name == which[5:]
    sc.render.image_settings.color_mode = 'RGBA'
    render(sc, path, samples=48 if which == 'items' else 16, transparent=True, denoise=False)


if __name__ == '__main__':
    main()
