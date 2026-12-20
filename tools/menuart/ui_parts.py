"""The menus' panels and buttons, rendered in Blender (Cycles) in the style of the main menu's table:
the popup boards, the button plate and its lit rim, the back and go cartridges.

    systemd-run --user --scope -p MemoryMax=16G -p MemorySwapMax=0 -q nice \\
      ~/tools/stunts_remaster/env/bin/python tools/menuart/ui_parts.py OUTDIR [--preview] [PART...]

Writes into OUTDIR (ui/wq3_assets of a package), each part rendered in a process of its own:
  menu_pop.png, menu_pop2.png, menu_pop3.png
                boards of the popups: old planks of the table, stained dark, in a moulded frame with brass
                corner brackets. One for each shape of popup rect (wide; medium; nearly square), at the
                aspect those rects have on a 16:9 screen, so the frame keeps its width when stretched
  button.png    a dark walnut plate with a brass inlay line, for the many buttons of the menus
  button_selected.png
                drawn over a button while the mouse is on it: the inlay lit up and a warm glow along it,
                transparent in the middle so the button's text shows through
  menu_go.png, menu_back.png, menu_go_h.png, menu_back_h.png
                a .45 Colt round, nose right (go) or left (back), and brighter with a warm glow (_h)
  menu_top.png, menu_tex.png, menu_end.png
                the in-game menu's column: its top with the rail, one row (a plank, repeated for each button,
                with a hole of the button's shape: the menu draws it over the button), its bottom
  cursor.png, scrollbar*.png, slider.png, slider_thumb.png
                the cursor (a gunsight), the list's scrollbar (a groove in dark wood, brass arrow buttons and
                thumb), the slider (a steel rod, the thumb a revolver cylinder's face)
  menu_width.png, menu_height.png
                the tiled frame of the in-game submenus: the rail along the top and bottom, the moulding down
                the sides; straight-grained, so they repeat without a seam

The scenes are in metres, 1 mm for a pixel of a 1920 x 1080 screen; they render at twice that.
Needs the table's textures of wood.py (props.TEX).
"""
import math
import os
import sys
import subprocess
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import props  # noqa: E402
from props import MM  # noqa: E402

SCALE = 2                      # pixels per mm
# popup boards: size in mm (pixels on a 1920 x 1080 screen): the middle of the popups' rects of each shape
BOARDS = {'menu_pop': (720, 205), 'menu_pop2': (560, 330), 'menu_pop3': (990, 750)}
BUTTON = (300, 60)
CART = (428, 128)
# the in-game menus: a column of rows (ui/ingame.menu: menu_top 128 x 28, menu_tex 128 x 24 for each row,
# menu_end 128 x 24) and the tiled frame of the in-game submenus (UI_DrawIngameRect: menu_width 128 x 32
# along the top and bottom, menu_height 16 x 28 down the sides)
COLUMN = (384, 63 + 3 * 54 + 54)
ROWS = {'menu_top': (0, 63), 'menu_tex': (117, 171), 'menu_end': (225, 279)}
TILES = {'menu_width': (384, 72), 'menu_height': (48, 63)}
# small parts: their size on a 1920 x 1080 screen in mm (the menus' units stretch 3 x 2.25 there); each is
# rendered at that aspect, so a round thing stays round on a 16:9 screen
SMALL = {
    'cursor': (72, 54),                         # 24 x 24 (ui_main.cpp, the cursor's hot spot in the middle)
    'scrollbar_arrow_up_a': (48, 36), 'scrollbar_arrow_dwn_a': (48, 36),   # SCROLLBAR_SIZE 16
    'scrollbar_arrow_left': (48, 36), 'scrollbar_arrow_right': (48, 36),
    'scrollbar_thumb': (48, 36),
    'scrollbar': (48, 144),                     # 16 wide, stretched down the list
    'scrollbar_horz': (144, 36),
    'slider': (288, 27),                        # SLIDER_WIDTH x SLIDER_HEIGHT 96 x 12
    'slider_thumb': (42, 31.5),                 # 14 x 14
}
PARTS = (list(BOARDS) + ['button', 'button_inlay', 'button_hot', 'menu_go', 'menu_back', 'menu_go_h', 'menu_back_h',
         'menu_column'] + list(TILES) + list(SMALL))


def setup(samples, w, h):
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
    sc.render.resolution_x, sc.render.resolution_y = w, h
    return sc


def ortho_camera(sc, w_m, h_m):
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam); sc.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = max(w_m, h_m)
    cam.location = (0, 0, 2)
    return cam


def lights(sc, key=1.0, warm=1.0, key_size=2.4, world=0.10, sun=False):
    """sun: parallel light, the same everywhere, for parts that repeat"""
    def area(name, loc, size, energy, colour):
        if sun:
            L = bpy.data.lights.new(name, 'SUN'); L.energy = energy / 22; L.angle = math.radians(8)
        else:
            L = bpy.data.lights.new(name, 'AREA'); L.size = size; L.energy = energy
        L.color = colour
        o = bpy.data.objects.new(name, L); o.location = loc
        o.rotation_euler = (-Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        sc.collection.objects.link(o)
    # the table's lamp: warm, from the top left; a cool fill from the right
    area('key', (-0.9, 1.1, 1.6), key_size, 150 * key, (1.0, 0.82 * warm + (1 - warm), 0.62 * warm + (1 - warm)))
    area('fill', (1.4, -0.6, 1.2), 1.5, 40, (0.80, 0.86, 1.0))
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (world, world * 0.82, world * 0.65, 1)


def table_wood(name, stain, u0, v0, rot=False, uscale=1.0):
    """the table's planks (wood.py), stained: colour times `stain`; mapped from object x, y in metres onto
    the 1.6 x 1.2 m texture round its middle, shifted by (u0, v0); `rot` runs the grain along y"""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N, L = nt.nodes, nt.links
    b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord')
    mp = N.new('ShaderNodeMapping')
    mp.inputs['Location'].default_value = (0.5 + u0, 0.5 + v0, 0)     # u0, v0: offsets from the texture's middle
    mp.inputs['Scale'].default_value = (uscale / 1.6, uscale / 1.2, 1)
    if rot:
        mp.inputs['Rotation'].default_value = (0, 0, math.pi / 2)
    L.new(tc.outputs['Object'], mp.inputs['Vector'])
    def img(file, colour):
        t = N.new('ShaderNodeTexImage')
        t.image = bpy.data.images.load(os.path.join(props.TEX, file), check_existing=True)
        if not colour:
            t.image.colorspace_settings.name = 'Non-Color'
        t.interpolation = 'Cubic'
        L.new(mp.outputs['Vector'], t.inputs['Vector'])
        return t
    d, r, h = img('table_d.png', True), img('table_r.png', False), img('table_h.png', False)
    mul = N.new('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'
    mul.inputs['Factor'].default_value = 1.0
    mul.inputs['B'].default_value = (*stain, 1)
    L.new(d.outputs['Color'], mul.inputs['A']); L.new(mul.outputs['Result'], b.inputs['Base Color'])
    L.new(r.outputs['Color'], b.inputs['Roughness'])
    bump = N.new('ShaderNodeBump'); bump.inputs['Distance'].default_value = 0.0015
    L.new(h.outputs['Color'], bump.inputs['Height']); L.new(bump.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Coat Weight'].default_value = 0.06          # old varnish, worn dull
    b.inputs['Coat Roughness'].default_value = 0.5
    return m


def brass():
    return props.metal('brass', (0.80, 0.58, 0.30), 0.30, tarnish=(0.50, 0.34, 0.16), tarnish_scale=60, rough_var=0.08)


def box(name, x0, y0, x1, y1, z0, z1, mat, bevel=0.0, col=None):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.to_mesh(me); bm.free()
    me.transform(Matrix.Diagonal(((x1 - x0), (y1 - y0), (z1 - z0), 1)))
    me.transform(Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)))
    o = bpy.data.objects.new(name, me)
    (col or bpy.context.scene.collection).objects.link(o)
    me.materials.append(mat)
    if bevel:
        mod = o.modifiers.new('bevel', 'BEVEL'); mod.width = bevel; mod.segments = 4
        mod.limit_method = 'ANGLE'
    me.shade_smooth()
    return o


def frame_piece(name, length, width, height, mat):
    """a moulding along x, centred, its outer edge at y = 0 and inner edge at y = width, mitred at 45
    degrees at both ends, with a rounded top"""
    prof = []                                               # (y, z) across the piece, outer to inner
    for i in range(13):
        t = i / 12
        y = t * width
        z = height * (0.55 + 0.45 * math.sin(math.pi * min(1, t * 1.25)) ** 0.6) if t < 0.95 else height * 0.45
        prof.append((y, z))
    prof = [(0.0, 0.0)] + prof + [(width, 0.0)]
    bm = bmesh.new()
    rows = []
    for end in (-1, 1):
        row = []
        for y, z in prof:
            x = end * (length / 2 - y)                       # the mitre: shorter on the inside
            row.append(bm.verts.new((x, y, z)))
        rows.append(row)
    a, b = rows
    for i in range(len(prof) - 1):
        bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    bm.faces.new(list(reversed(a))); bm.faces.new(b)
    bm.faces.new((a[-1], a[0], b[0], b[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(40))
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def screw(x, y, z, r, mat, turn):
    me = bpy.data.meshes.new('screw')
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=12, radius=r)
    bm.to_mesh(me); bm.free()
    me.transform(Matrix.Diagonal((1, 1, 0.35, 1)))
    o = bpy.data.objects.new('screw', me); bpy.context.scene.collection.objects.link(o)
    me.materials.append(mat); me.shade_smooth()
    o.location = (x, y, z)
    # the slot
    dark = props.plain('slot', (0.03, 0.02, 0.01), 0.6)
    s = box('slot', -r * 0.95, -r * 0.13, r * 0.95, r * 0.13, z + r * 0.22, z + r * 0.40, dark)
    s.data.transform(Matrix.Rotation(turn, 4, 'Z'))
    s.location = (x, y, 0)
    return o


def bracket(cx, cy, sx, sy, arm, wid, z, mat, seed):
    """an L-shaped brass corner plate; (sx, sy) point into the board from the corner"""
    t = 1.2 * MM
    for (ax, ay) in ((1, 0), (0, 1)):
        x0, x1 = sorted((cx, cx + sx * (arm if ax else wid)))
        y0, y1 = sorted((cy, cy + sy * (arm if ay else wid)))
        box('bracket', x0, y0, x1, y1, z, z + t, mat, bevel=0.5 * MM)
    rng = np.random.default_rng(seed)
    for (px, py) in ((cx + sx * wid / 2, cy + sy * wid / 2), (cx + sx * (arm - wid * 0.55), cy + sy * wid / 2),
                     (cx + sx * wid / 2, cy + sy * (arm - wid * 0.55))):
        screw(px, py, z + t, wid * 0.26, mat, rng.uniform(0, math.pi))


def board(sc, w_mm, h_mm, seed):
    """a popup board: planks inside a mitred frame, brass on the corners"""
    W, H = w_mm * MM, h_mm * MM
    F = 28 * MM                                             # frame width
    rng = np.random.default_rng(seed)
    planks = table_wood('planks', (0.40, 0.33, 0.28), rng.uniform(-0.15, 0.15), rng.uniform(-0.1, 0.1))
    box('planks', -W / 2 + F / 2, -H / 2 + F / 2, W / 2 - F / 2, H / 2 - F / 2, -4 * MM, 0, planks)
    fr = table_wood('frame', (0.20, 0.14, 0.11), 0.03, 0.21)
    frr = table_wood('frame_v', (0.20, 0.14, 0.11), -0.12, 0.08, rot=True)
    for side, (length, rot, pos) in {
            'bottom': (W, 0, (0, -H / 2)), 'top': (W, math.pi, (0, H / 2)),
            'left': (H, -math.pi / 2, (-W / 2, 0)), 'right': (H, math.pi / 2, (W / 2, 0))}.items():
        o = frame_piece('frame_' + side, length, F, 12 * MM, fr if side in ('bottom', 'top') else frr)
        o.rotation_euler.z = rot
        o.location = (*pos, 0)
    br = brass()
    arm, wid = min(70 * MM, H * 0.30), 15 * MM
    for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (1, -1), (-1, -1))):
        bracket(-sx * W / 2 + sx * 3 * MM, -sy * H / 2 + sy * 3 * MM, sx, sy, arm, wid, 12.2 * MM, br, seed + i)
    ortho_camera(sc, W, H)
    lights(sc)


def straight_wood(name, along, colour, scale=1.0):
    """a straight-grained, quarter-sawn wood whose look changes only across the grain (`along` is the grain's
    axis, 'X' or 'Y'), so a piece of it tiles along the grain without a seam"""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N, L = nt.nodes, nt.links
    b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord')
    mp = N.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (0, scale, 0) if along == 'X' else (scale, 0, 0)
    L.new(tc.outputs['Object'], mp.inputs['Vector'])
    w = N.new('ShaderNodeTexWave'); w.wave_type = 'BANDS'; w.bands_direction = 'Y' if along == 'X' else 'X'
    w.inputs['Scale'].default_value = 60; w.inputs['Distortion'].default_value = 8
    w.inputs['Detail'].default_value = 6; w.inputs['Detail Scale'].default_value = 1.5
    L.new(mp.outputs['Vector'], w.inputs['Vector'])
    fine = N.new('ShaderNodeTexNoise'); fine.inputs['Scale'].default_value = 900; fine.inputs['Detail'].default_value = 4
    L.new(mp.outputs['Vector'], fine.inputs['Vector'])
    mix = N.new('ShaderNodeMix'); mix.data_type = 'FLOAT'; mix.inputs['Factor'].default_value = 0.35
    L.new(w.outputs['Fac'], mix.inputs['A']); L.new(fine.outputs['Fac'], mix.inputs['B'])
    c = props._ramp(nt, mix.outputs['Result'], (*colour, 1), tuple(v * 1.8 for v in colour) + (1,), 0.25, 0.85)
    L.new(c.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.5
    b.inputs['Coat Weight'].default_value = 0.08
    bump = N.new('ShaderNodeBump'); bump.inputs['Distance'].default_value = 0.0004; bump.inputs['Strength'].default_value = 0.4
    L.new(mix.outputs['Result'], bump.inputs['Height']); L.new(bump.outputs['Normal'], b.inputs['Normal'])
    return m


def rail(name, length, width, height, mat, along='X'):
    """a straight moulding (no mitre) along x, centred, from y = 0 (outer edge) to y = width"""
    o = frame_piece(name, length, width, height, mat)
    for v in o.data.vertices:                              # undo the mitre: square ends
        v.co.x = math.copysign(length / 2, v.co.x)
    return o


DARK = (0.20, 0.14, 0.11)          # the frames' stain, as table_wood colour factors
RAIL = (0.030, 0.016, 0.009)       # the straight-grained mouldings' colour


def column(sc):
    """the in-game menu's column: a moulded rail across the top with brass brackets, one plank for each row
    between straight side mouldings, a rail across the bottom; sliced into menu_top, menu_tex, menu_end"""
    W, H = COLUMN[0] * MM, COLUMN[1] * MM
    side = 20 * MM
    top_rail = 26 * MM
    # the rows' planks: all one piece of wood, so menu_tex repeats one plank
    plank = table_wood('plank', (0.40, 0.33, 0.28), 0.02, -0.03)
    y = H / 2
    rows = [63 * MM] + [54 * MM] * 4
    for i, h in enumerate(rows):
        o = box('plank%d' % i, -W / 2 + side / 2, y - h + 0.6 * MM, W / 2 - side / 2, y - 0.6 * MM, -4 * MM, 0, plank,
                bevel=1.2 * MM)
        y -= h
    vert = straight_wood('side', 'Y', RAIL)
    for sx in (-1, 1):
        o = rail('side', H, side, 10 * MM, vert)
        o.rotation_euler.z = sx * math.pi / 2
        o.location = (sx * W / 2, 0, 0)
    hor = straight_wood('rail', 'X', RAIL)
    for sy, rot in ((1, math.pi), (-1, 0)):
        o = rail('rail', W, top_rail, 13 * MM, hor)
        o.rotation_euler.z = rot
        o.location = (0, sy * H / 2, 0)
    br = brass()
    for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (1, -1), (-1, -1))):
        bracket(-sx * W / 2 + sx * 2.5 * MM, -sy * H / 2 + sy * 2.5 * MM, sx, sy, 50 * MM, 13 * MM, 13.2 * MM, br, 40 + i)
    ortho_camera(sc, W, H)
    lights(sc, sun=True)


def tile(sc, which):
    """a straight moulding that tiles: along x for menu_width, along y for menu_height; rendered longer than
    the tile and cut, the grain does not change along it"""
    w, h = TILES[which]
    W, H = w * MM, h * MM
    if which == 'menu_width':
        o = rail('rail', W * 3, H, 14 * MM, straight_wood('rail', 'X', RAIL))
        o.location.y = -H / 2
    else:
        o = rail('side', H * 3, W, 12 * MM, straight_wood('side', 'Y', RAIL))
        o.rotation_euler.z = -math.pi / 2
        o.location.x = -W / 2
    ortho_camera(sc, W, H)
    lights(sc, sun=True)


def torus(name, R, r, mat, seg=96, ring=16):
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=False, radius=1, segments=seg)
    bm.free()
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    verts = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        row = []
        for j in range(ring):
            b = 2 * math.pi * j / ring
            rr = R + r * math.cos(b)
            row.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), r * math.sin(b))))
        verts.append(row)
    for i in range(seg):
        for j in range(ring):
            bm.faces.new((verts[i][j], verts[(i + 1) % seg][j], verts[(i + 1) % seg][(j + 1) % ring], verts[i][(j + 1) % ring]))
    bm.to_mesh(me); bm.free()
    me.shade_smooth()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def disc(name, r, h, mat, bevel):
    return slab(name, [(r * math.cos(2 * math.pi * i / 96), r * math.sin(2 * math.pi * i / 96)) for i in range(96)],
                0, h, mat, bevel)


def triangle(name, size, z0, z1, mat, turn):
    pts = [(size * math.cos(math.radians(90 + 120 * i)), size * math.sin(math.radians(90 + 120 * i))) for i in range(3)]
    o = slab(name, pts, z0, z1, mat, 0.4 * MM)
    o.rotation_euler.z = turn
    return o


def small(sc, which):
    """the small parts, in mm of a 1080p screen, round things round there"""
    w, h = SMALL[which]
    W, H = w * MM, h * MM
    br = brass()
    steel = props.metal('ui_steel', (0.55, 0.56, 0.58), 0.18, tarnish=(0.40, 0.39, 0.37), tarnish_scale=300, rough_var=0.04)
    dark = props.plain('ui_dark', (0.025, 0.018, 0.012), 0.45)
    arrows = {'scrollbar_arrow_up_a': 0, 'scrollbar_arrow_dwn_a': math.pi,
              'scrollbar_arrow_left': math.pi / 2, 'scrollbar_arrow_right': -math.pi / 2}
    key = dict(key_size=0.8, world=0.25)
    if which == 'cursor':
        # a gunsight: a brass ring with steel cross wires, the hot spot where they cross
        R = 19 * MM
        torus('ring', R, 2.4 * MM, br)
        for a in (0, math.pi / 2):
            o = box('wire', -R, -0.55 * MM, R, 0.55 * MM, -0.6 * MM, 0.5 * MM, steel)
            o.rotation_euler.z = a
        for a in range(4):                                  # the posts that hold the wires, inside the ring
            o = box('post', R - 4.5 * MM, -1.3 * MM, R - 1.0 * MM, 1.3 * MM, -1.0 * MM, 1.0 * MM, br, bevel=0.4 * MM)
            o.rotation_euler.z = a * math.pi / 2
    elif which in arrows:
        disc('button', 15.5 * MM, 4 * MM, br, 1.6 * MM)
        triangle('arrow', 7.5 * MM, 3.0 * MM, 4.6 * MM, dark, arrows[which])
    elif which == 'scrollbar_thumb':
        o = slab('thumb', rounded_rect(30 * MM, 30 * MM, 6 * MM), 0, 4 * MM, br, 1.4 * MM)
        for k in (-1, 0, 1):                                # grip lines
            box('grip', -9 * MM, k * 6 * MM - 0.8 * MM, 9 * MM, k * 6 * MM + 0.8 * MM, 3.2 * MM, 4.4 * MM, dark, bevel=0.3 * MM)
    elif which in ('scrollbar', 'scrollbar_horz'):
        # a groove in dark wood: two straight-grained rails along it and a dark floor
        along = 'Y' if which == 'scrollbar' else 'X'
        L = (H if along == 'Y' else W) * 3
        t = (W if along == 'Y' else H)
        wood = straight_wood('track', 'Y', RAIL)            # object space: the pieces are turned below
        floor = box('floor', -t / 2, -L / 2, t / 2, L / 2, -3 * MM, -2 * MM, props.plain('ui_floor', (0.02, 0.014, 0.009), 0.9))
        for sgn in (-1, 1):
            o = box('rail', sgn * t / 2 - sgn * 7 * MM, -L / 2, sgn * t / 2, L / 2, -3 * MM, 3 * MM, wood, bevel=1.5 * MM)
        if along == 'X':
            for o in [o for o in bpy.context.scene.objects if o.type == 'MESH']:
                o.rotation_euler.z = math.pi / 2
        key['sun'] = True
    elif which == 'slider':
        # a polished steel rod with a brass ferrule at each end
        L = W - 6 * MM
        o = disc('rod', 3.6 * MM, L - 16 * MM, steel, 0.6 * MM)
        o.rotation_euler.y = math.pi / 2
        o.location.x = -(L - 16 * MM) / 2
        for sgn in (-1, 1):
            f = disc('ferrule', 5.5 * MM, 9 * MM, br, 1.2 * MM)
            f.rotation_euler.y = math.pi / 2
            f.location.x = sgn * (L / 2) - (9 * MM if sgn > 0 else 0)
    elif which == 'slider_thumb':
        # the face of a revolver's cylinder, real size, the frame fitted round it
        c = props.spare_cylinder(sc.collection)
        c.data.transform(Matrix.Translation((0, 0, -0.83 * 0.0254)))
        c.data.transform(Matrix.Rotation(-math.pi / 2, 4, 'Y'))
        k = 42 * MM / (H * 0.94)
        W, H = W * k, H * k
    ortho_camera(sc, W, H)
    lights(sc, **key)


def rounded_rect(w, h, r, n=8):
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180),
                       (w / 2 - r, -h / 2 + r, 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def slab(name, outline, z0, z1, mat, bevel):
    bm = bmesh.new()
    bot = [bm.verts.new((x, y, z0)) for x, y in outline]
    top = [bm.verts.new((x, y, z1)) for x, y in outline]
    bm.faces.new(list(reversed(bot))); bm.faces.new(top)
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot[i], bot[j], top[j], top[i]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if bevel:
        mod = o.modifiers.new('bevel', 'BEVEL'); mod.width = bevel; mod.segments = 5
        mod.limit_method = 'ANGLE'
    me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(30))
    return o


def ring(name, w, h, r, line, z0, z1, mat):
    """a flat rounded-rectangle line `line` wide, outer size w x h"""
    outer = rounded_rect(w, h, r)
    inner = rounded_rect(w - 2 * line, h - 2 * line, max(r - line, 0.2 * MM))
    bm = bmesh.new()
    n = len(outer)
    lv = [[bm.verts.new((x, y, z)) for x, y in pts] for z in (z0, z1) for pts in (outer, inner)]
    ob, ib, ot, it = lv
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((ot[i], ot[j], it[j], it[i]))
        bm.faces.new((ob[j], ob[i], ib[i], ib[j]))
        bm.faces.new((ob[i], ob[j], ot[j], ot[i]))
        bm.faces.new((ib[j], ib[i], it[i], it[j]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(30))
    return o


def glow_brass():
    m = bpy.data.materials.new('brass_hot'); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (1.0, 0.75, 0.35, 1)
    b.inputs['Metallic'].default_value = 1.0
    b.inputs['Roughness'].default_value = 0.25
    b.inputs['Emission Color'].default_value = (1.0, 0.62, 0.22, 1)
    b.inputs['Emission Strength'].default_value = 2.5
    return m


def button(sc, which):
    W, H = BUTTON[0] * MM, BUTTON[1] * MM
    plate = table_wood('plate', (0.34, 0.24, 0.17), -0.12, -0.02)   # a spot of one plank, no joint or seam
    p = slab('plate', rounded_rect(W - 2 * MM, H - 2 * MM, 7 * MM), -6 * MM, 0, plate, 2.2 * MM)
    inlay = ring('inlay', W - 14 * MM, H - 14 * MM, 4 * MM, 2.8 * MM, -0.4 * MM, 0.35 * MM,
                 glow_brass() if which == 'button_hot' else brass())
    if which == 'button_inlay':
        p.visible_camera = False
    ortho_camera(sc, W, H)
    lights(sc)


def cartridge(sc, which):
    """the round at its real size; the camera's view fitted round it"""
    W, H = CART[0] * MM, CART[1] * MM
    c = props.cartridge(sc.collection, 'round')
    # the lead even, its roughness too: blotches of shine read as stains at this size
    nt = bpy.data.materials['lead'].node_tree
    ramps = [n for n in nt.nodes if n.type == 'VALTORGB']
    for n in ramps[1:]:
        for e in n.color_ramp.elements:
            e.color = (0.42, 0.42, 0.42, 1)
    s = min(W * 0.90 / (40.6 * MM), H * 0.70 / (12.9 * MM))   # picture mm for a real mm; room for the glow
    half = 40.6 * MM / 2                                 # its axis is at y = 0 already
    c.location = (-half, 0, 0)
    if which.startswith('menu_back'):
        c.rotation_euler.z = math.pi
        c.location.x = half
    cam = ortho_camera(sc, W / s, H / s)
    cam.location.z = 0.5
    hot = which.endswith('_h')
    lights(sc, key=1.9 if hot else 1.0, key_size=0.8, world=0.35)


def render_part(which, outdir, preview):
    if which in BOARDS:
        w, h = BOARDS[which]
    elif which == 'menu_column':
        w, h = COLUMN
    elif which in TILES:
        w, h = TILES[which]
    elif which in SMALL:
        w, h = SMALL[which]
    elif which.startswith('button'):
        w, h = BUTTON
    else:
        w, h = CART
    k = (SCALE if which not in SMALL else 4) / (4 if preview else 1)
    samples = 32 if preview else (256 if which != 'button_inlay' else 16)
    sc = setup(samples, round(w * k), round(h * k))
    if which in BOARDS:
        board(sc, w, h, seed=list(BOARDS).index(which) * 7 + 3)
    elif which == 'menu_column':
        column(sc)
    elif which in TILES:
        tile(sc, which)
    elif which in SMALL:
        small(sc, which)
    elif which.startswith('button'):
        button(sc, which)
        if which == 'button_inlay':
            sc.cycles.use_denoising = False
    else:
        cartridge(sc, which)
    sc.render.filepath = os.path.join(outdir, 'passes', which + '.png')
    bpy.ops.render.render(write_still=True)


def compose(outdir):
    """the button's hover overlay, and the cartridges' glow; copies the rest"""
    from PIL import Image, ImageFilter
    P = os.path.join(outdir, 'passes')
    def load(n):
        return Image.open(os.path.join(P, n + '.png')).convert('RGBA')
    for n in list(BOARDS) + ['button', 'menu_go', 'menu_back'] + list(TILES) + [n for n in SMALL if n != 'cursor']:
        if os.path.exists(os.path.join(P, n + '.png')):
            load(n).save(os.path.join(outdir, n + '.png'), optimize=True)
    if all(os.path.exists(os.path.join(P, n + '.png')) for n in ('button_hot', 'button_inlay')):
        hot, mask = load('button_hot'), load('button_inlay').getchannel('A')
        r = max(3, mask.width // 160)
        glow = mask.filter(ImageFilter.MaxFilter(2 * r + 1)).filter(ImageFilter.GaussianBlur(r * 2.5))
        a = np.maximum(np.asarray(mask, np.float32), np.asarray(glow, np.float32) * 0.55)
        rgb = np.asarray(hot, np.float32)[..., :3]
        warm = np.array([255, 200, 120], np.float32)
        m = (np.asarray(mask, np.float32) / 255)[..., None]
        gold = np.array([255, 196, 104], np.float32)
        rgb = (rgb * 0.45 + gold * 0.55) * m + warm * (1 - m)   # the line lit gold (the view transform pales it), the glow warm
        out = np.dstack([rgb, a]).clip(0, 255).astype(np.uint8)
        Image.fromarray(out).save(os.path.join(outdir, 'button_selected.png'), optimize=True)
    f = os.path.join(P, 'cursor.png')
    if os.path.exists(f):                                   # a dark edge, to see it on light wood as well
        im = Image.open(f).convert('RGBA')
        r = max(3, im.height // 60) | 1
        edge = im.getchannel('A').filter(ImageFilter.MaxFilter(r)).filter(ImageFilter.GaussianBlur(r / 3))
        under = Image.new('RGBA', im.size, (30, 18, 10, 0))
        under.putalpha(edge.point(lambda v: v * 0.8))
        under.alpha_composite(im)
        under.save(os.path.join(outdir, 'cursor.png'), optimize=True)
    f = os.path.join(P, 'menu_column.png')
    if os.path.exists(f):
        col = Image.open(f).convert('RGBA')
        k = col.height / COLUMN[1]
        for n, (y0, y1) in ROWS.items():
            row = col.crop((0, round(y0 * k), col.width, round(y1 * k)))
            if n == 'menu_tex':
                # ingame.menu draws each row after its button (16..112 of 128 across, the row's height): a hole
                # of the button's shape keeps the button in sight
                bt = os.path.join(outdir, 'button.png')
                x0, x1 = round(row.width * 16 / 128), round(row.width * 112 / 128)
                shape = Image.open(bt).getchannel('A').resize((x1 - x0, row.height), Image.LANCZOS)
                a = np.asarray(row.getchannel('A'), np.float32)
                a[:, x0:x1] *= 1 - np.asarray(shape, np.float32) / 255
                row.putalpha(Image.fromarray(a.astype(np.uint8)))
            row.save(os.path.join(outdir, n + '.png'), optimize=True)
    for n in ('menu_go', 'menu_back'):
        f = os.path.join(P, n + '_h.png')
        if not os.path.exists(f):
            continue
        im = Image.open(f).convert('RGBA')
        a = im.getchannel('A')
        r = max(3, im.width // 90)
        halo = a.filter(ImageFilter.MaxFilter(2 * r + 1)).filter(ImageFilter.GaussianBlur(r * 1.6))
        under = Image.new('RGBA', im.size, (255, 205, 130, 0))
        under.putalpha(halo.point(lambda v: v * 0.7))
        under.alpha_composite(im)
        under.save(os.path.join(outdir, n + '_h.png'), optimize=True)


def main():
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    outdir = a[0]
    preview = '--preview' in a
    if '--pass' in a:
        render_part(a[a.index('--pass') + 1], outdir, preview)
        return
    os.makedirs(os.path.join(outdir, 'passes'), exist_ok=True)
    parts = [p for p in a[1:] if p in PARTS] or PARTS
    for p in parts:
        subprocess.run([sys.executable, os.path.abspath(__file__), outdir] + (['--preview'] if preview else [])
                       + ['--pass', p], check=True)
    compose(outdir)


if __name__ == '__main__':
    main()
