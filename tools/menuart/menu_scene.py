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
    cam.data.lens = 40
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
    """the props where 1.1 had them (picture positions fx, fy from the top left), inside the picture and
    clear of the menu's text along the bottom"""
    groups = {k: collection('g_' + k) for k in ('create', 'join', 'settings', 'demos', 'quit')}

    # create: the Peacemaker, muzzle to the left, the cartridges below its barrel
    g = groups['create']
    pm = gun('peacemaker', g)
    put(pm, cam, 0.335, 0.375, 192)
    spots = [(0.215, 0.495, 20), (0.255, 0.520, 75), (0.300, 0.500, 150), (0.345, 0.530, -30), (0.240, 0.570, 110),
             (0.395, 0.505, 200)]
    for i, (fx, fy, a) in enumerate(spots):
        put(props.cartridge(g, f'round{i}'), cam, fx, fy, a)
    put(props.cartridge(g, 'spent0', spent=True), cam, 0.305, 0.585, 35)

    # join: the Schofield flat, the Remington crossing over it, muzzles up, the grips above the text
    g = groups['join']
    sf = gun('schofield', g, mirror=True)
    put(sf, cam, 0.655, 0.585, 52)
    rm = gun('remington58', g)
    put(rm, cam, 0.735, 0.575, 126)
    rest_on(rm, sf, -0.12, 126)

    # settings: the oil can, a spare cylinder, the rod and its brush, top right
    g = groups['settings']
    put(props.oil_can(g), cam, 0.905, 0.215, 20)
    put(props.spare_cylinder(g), cam, 0.800, 0.250, 70)
    put(props.cleaning_rod(g), cam, 0.755, 0.415, 18)
    put(props.bore_brush(g), cam, 0.905, 0.445, 200)

    # demos: two cabinet photographs, bottom left, left of the text
    g = groups['demos']
    put(props.photo(g, 'photo2.png', 'photo_under'), cam, 0.205, 0.810, 12)
    put(props.photo(g, 'photo.png', 'photo_top'), cam, 0.300, 0.785, -6, z=1.6 * MM)

    # quit: the dead man's hand fanned out, the fifth card face down, the rest of the deck
    g = groups['quit']
    hand = [('card_AS', 0.075, 0.545, 32), ('card_AC', 0.100, 0.538, 20), ('card_8S', 0.125, 0.535, 8),
            ('card_8C', 0.150, 0.537, -4)]
    for i, (face, fx, fy, a) in enumerate(hand):
        put(props.card(g, face, f'hand{i}'), cam, fx, fy, a, z=i * 0.45 * MM)
    put(props.card(g, None, 'hole'), cam, 0.190, 0.600, -28)
    for i in range(14):                                     # the deck, a little untidy
        o = props.card(g, None, f'deck{i}')
        put(o, cam, 0.082 + 0.0004 * math.sin(i * 1.7), 0.655 + 0.0005 * math.cos(i * 2.3), 72 + 2.5 * math.sin(i * 0.9),
            z=i * 0.34 * MM)
    check_frame(cam, groups)
    return groups


# the menu's text and small logo along the bottom, in picture fractions (ui/main.menu: modtext, copyright,
# sg_sm_logo)
TEXT_BOXES = [(270 / 640, 435 / 480, 1.0, 1.0), (0.0, 427 / 480, 53 / 640, 1.0)]


def check_frame(cam, groups, margin=0.01):
    """print each group's box in the picture, and a warning when it leaves the picture or reaches under the
    menu's text"""
    from bpy_extras.object_utils import world_to_camera_view
    sc = bpy.context.scene
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    for name, g in groups.items():
        pts = []
        for o in g.all_objects:
            if o.type != 'MESH':
                continue
            e = o.evaluated_get(dg)
            M = e.matrix_world
            vs = e.data.vertices
            step = max(1, len(vs) // 3000)
            pts += [world_to_camera_view(sc, cam, M @ vs[i].co) for i in range(0, len(vs), step)]
        P = np.array([(p.x, 1 - p.y) for p in pts])
        x0, y0 = P.min(0); x1, y1 = P.max(0)
        msg = []
        if x0 < margin or y0 < margin or x1 > 1 - margin or y1 > 1 - margin:
            msg.append('LEAVES THE PICTURE')
        for bx0, by0, bx1, by1 in TEXT_BOXES:
            inside = (P[:, 0] > bx0) & (P[:, 0] < bx1) & (P[:, 1] > by0) & (P[:, 1] < by1)
            if inside.any():
                msg.append('UNDER THE TEXT')
        print(f'frame {name:9s} x {x0:.3f}-{x1:.3f} y {y0:.3f}-{y1:.3f} {" ".join(msg)}')


# the submenus' backgrounds: close views of the table, each round its group's props.
# (group, yaw in degrees round the group, distance as a multiple of the group's size, picture offset of the
# group from the centre, as fractions of the picture: the menus' panels cover the middle)
VIEWS = {
    'singleplayer': ('create', -12, 1.05, (0.10, 0.06)),
    'multiplayer': ('join', 10, 1.30, (-0.06, 0.04)),
    'settings': ('settings', 18, 1.45, (0.08, 0.02)),
    'demos': ('demos', -8, 1.05, (0.10, 0.04)),
}


def view_camera(cam, group, yaw, dist, offset):
    """move the camera close to a group of props: the same pitch as the main view, turned by yaw round the
    group's centre, the group off the picture's centre by offset; a shallow depth of field"""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in group.all_objects:
        if o.type != 'MESH':
            continue
        e = o.evaluated_get(dg)
        vs = e.data.vertices
        step = max(1, len(vs) // 2000)
        pts += [e.matrix_world @ vs[i].co for i in range(0, len(vs), step)]
    P = np.array([p[:] for p in pts])
    lo, hi = P.min(0), P.max(0)
    centre = Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, 0))
    size = max(hi[0] - lo[0], hi[1] - lo[1])
    fwd = cam.matrix_world.to_3x3() @ Vector((0, 0, -1))
    R = Matrix.Rotation(math.radians(yaw), 3, 'Z')
    fwd = R @ fwd
    cam.rotation_euler = (R @ cam.matrix_world.to_3x3()).to_euler()
    d = size * dist * cam.data.lens / cam.data.sensor_width * 1.0
    cam.location = centre - fwd * d
    bpy.context.view_layer.update()
    # shift the lens so the group sits off the centre
    cam.data.shift_x = -offset[0]
    cam.data.shift_y = offset[1] * H / W
    cam.data.dof.focus_distance = d
    cam.data.dof.aperture_fstop = 2.8
    bpy.context.view_layer.update()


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
        views = [v for v in a if v.startswith('view_')]
        for p in views or (['full'] if ONLY_FULL else PASSES):
            subprocess.run([sys.executable, os.path.abspath(__file__)] + a + ['--pass', p], check=True)
        return
    which = a[a.index('--pass') + 1]
    a = [v for v in a if not v.startswith('view_')]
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
    if which.startswith('view_'):
        g, yaw, dist, off = VIEWS[which[5:]]
        view_camera(cam, groups[g], yaw, dist, off)
        render(sc, path)
        return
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
