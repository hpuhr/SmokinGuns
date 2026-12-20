"""Props for the main menu's table, built in Blender (bpy) in metres: .45 Colt cartridges, playing cards, a
tin gun-oil can, a cleaning rod with a brass bore brush, a rag and cabinet photographs.

Every function returns the object it made, standing or lying on z = 0 at the origin, linked to `col`.
TEX is the folder of printed.py's pictures.
"""
import math
import os
import numpy as np
import bpy
import bmesh
from mathutils import Matrix, Vector

TEX = os.environ.get('MENUART_TEX', '/home/sk/tmp/mainmenu/tex')   # printed.py and wood.py write here


# --- materials ---

def _mat(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name], None
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree.nodes['Principled BSDF']


def _noise(nt, scale, detail=6, coord=None):
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    if coord is not None:
        nt.links.new(coord, n.inputs['Vector'])
    return n


def _ramp(nt, src, a, b, pa=0.35, pb=0.65):
    r = nt.nodes.new('ShaderNodeValToRGB')
    r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = pa, pb
    r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = a, b
    nt.links.new(src, r.inputs['Fac'])
    return r


def metal(name, colour, rough, tarnish=None, tarnish_scale=180.0, rough_var=0.12):
    """a metal with a mottled tarnish (darker colour) and varying roughness; scales are per metre"""
    m, b = _mat(name)
    if b is None:
        return m
    nt = m.node_tree
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n = _noise(nt, tarnish_scale, 8, tc.outputs['Object'])
    b.inputs['Metallic'].default_value = 1.0
    if tarnish:
        c = _ramp(nt, n.outputs['Fac'], (*colour, 1), (*tarnish, 1), 0.45, 0.7)
        nt.links.new(c.outputs['Color'], b.inputs['Base Color'])
    else:
        b.inputs['Base Color'].default_value = (*colour, 1)
    r = _ramp(nt, n.outputs['Fac'], (rough - rough_var,) * 3 + (1,), (rough + rough_var,) * 3 + (1,), 0.3, 0.7)
    nt.links.new(r.outputs['Color'], b.inputs['Roughness'])
    # fine scratches and pits
    n2 = _noise(nt, tarnish_scale * 12, 4, tc.outputs['Object'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.08
    bump.inputs['Distance'].default_value = 0.0002
    nt.links.new(n2.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    return m


def plain(name, colour, rough, metallic=0.0, sheen=0.0):
    m, b = _mat(name)
    if b is None:
        return m
    b.inputs['Base Color'].default_value = (*colour, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metallic
    if sheen:
        b.inputs['Sheen Weight'].default_value = sheen
    return m


def textured(name, image, rough=0.55, coat=0.0, alpha=False):
    m, b = _mat(name)
    if b is None:
        return m
    nt = m.node_tree
    t = nt.nodes.new('ShaderNodeTexImage')
    t.image = bpy.data.images.load(os.path.join(TEX, image), check_existing=True)
    t.interpolation = 'Cubic'
    nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough
    if coat:
        b.inputs['Coat Weight'].default_value = coat
        b.inputs['Coat Roughness'].default_value = 0.35
    return m


def wood_mat(name, colour=(0.10, 0.045, 0.02), rough=0.38):
    """turned walnut: grain from a stretched noise along the object's x"""
    m, b = _mat(name)
    if b is None:
        return m
    nt = m.node_tree
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (40, 900, 900)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    w = nt.nodes.new('ShaderNodeTexWave'); w.wave_type = 'BANDS'; w.inputs['Scale'].default_value = 0.6
    w.inputs['Distortion'].default_value = 6; w.inputs['Detail'].default_value = 4
    nt.links.new(mp.outputs['Vector'], w.inputs['Vector'])
    c = _ramp(nt, w.outputs['Fac'], (*colour, 1), tuple(v * 1.9 for v in colour) + (1,), 0.2, 0.8)
    nt.links.new(c.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough
    b.inputs['Coat Weight'].default_value = 0.3
    return m


# --- mesh helpers ---

def _obj(name, me, col, mats=()):
    for m in mats:
        me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)
    return o


def lathe(name, profile, col, mat, seg=96, sharp=30, cap_bottom=True, cap_top=True):
    """a solid of revolution about z from a profile [(r, z), ...] going up; caps where r > 0 at the ends"""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        ring = []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap_bottom and profile[0][0] > 0:
        bm.faces.new(list(reversed(rings[0])))
    if cap_top and profile[-1][0] > 0:
        bm.faces.new(rings[-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bm.to_mesh(me); bm.free()
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(sharp))
    return _obj(name, me, col, [mat])


def parent(name, objs, col):
    root = bpy.data.objects.new(name, None)
    col.objects.link(root)
    for o in objs:
        o.parent = root
    return root


# --- .45 Colt ---

MM = 0.001


def _arc(r0, z0, rr, a0, a1, n=8):
    """points of an arc in the (r, z) plane"""
    return [(r0 + rr * math.cos(a), z0 + rr * math.sin(a)) for a in np.linspace(a0, a1, n)]


def cartridge(col, name='cartridge', spent=False):
    """a .45 Colt round lying on its side along +x, base at x = 0. Rim 12.9 mm, case 12.0 mm x 32.6 mm,
    lead bullet 11.5 mm, round nose with a flat point, 40.6 mm long. A spent case has a dented primer and
    an open mouth."""
    brass = metal('brass_case', (0.80, 0.55, 0.26), 0.26, tarnish=(0.60, 0.40, 0.19), tarnish_scale=70, rough_var=0.06)
    lead = metal('lead', (0.26, 0.26, 0.28), 0.5, tarnish=(0.36, 0.36, 0.36), tarnish_scale=400)
    primer = metal('primer', (0.80, 0.50, 0.38), 0.3, tarnish=(0.5, 0.3, 0.2))
    R, rc, L = 6.45 * MM, 6.0 * MM, 32.6 * MM
    prof = [(2.9 * MM, 0.0)]                                  # the head round the primer pocket
    prof += [(R - 0.3 * MM, 0.0), (R, 0.3 * MM), (R, 1.2 * MM), (R - 0.3 * MM, 1.5 * MM),
             (rc - 0.4 * MM, 1.7 * MM), (rc - 0.4 * MM, 2.3 * MM), (rc, 3.0 * MM),
             (rc - 0.03 * MM, L - 0.4 * MM), (rc - 0.1 * MM, L)]
    objs = []
    if spent:
        t = 0.35 * MM
        prof += [(rc - 0.1 * MM - t, L), (rc - 0.03 * MM - t, 6 * MM), (2.0 * MM, 5.5 * MM)]
        case = lathe(name + '_case', prof, col, brass, seg=128, cap_top=False)
    else:
        case = lathe(name + '_case', prof, col, brass, seg=128, cap_top=False)
        rb = 5.75 * MM
        bl = [(rc - 0.12 * MM, L - 0.2 * MM), (rb, L - 0.2 * MM), (rb, L + 1.5 * MM)]
        # ogive from the case mouth to a flat point of 2.6 mm radius at 40.6 mm
        for s in np.linspace(0, 1, 16)[1:]:
            a = s * math.pi / 2 * 0.86
            bl.append((rb - (rb - 2.6 * MM) * (1 - math.cos(a)) / (1 - math.cos(math.pi / 2 * 0.86)),
                       L + 1.5 * MM + (40.6 * MM - L - 1.5 * MM) * math.sin(a) / math.sin(math.pi / 2 * 0.86)))
        bl.append((0.0, 40.6 * MM))
        bul = lathe(name + '_bullet', bl, col, lead, seg=128, sharp=50, cap_bottom=False)
        objs.append(bul)
    dent = -0.25 * MM if spent else 0.0
    pr = lathe(name + '_primer', [(0, -0.08 * MM + dent), (1.3 * MM, -0.06 * MM + dent * 0.6), (2.6 * MM, -0.03 * MM),
                                  (2.85 * MM, 0.02 * MM), (2.85 * MM, 0.5 * MM)], col, primer, seg=64, cap_top=False)
    objs += [case, pr]
    # lying along +x, resting on the rim (the rim is the widest part)
    for o in objs:
        o.data.transform(Matrix.Rotation(math.pi / 2, 4, 'Y'))
        o.data.transform(Matrix.Translation((0, 0, R)))
    return parent(name, objs, col)


# --- playing cards ---

CW, CH, CT = 63.5 * MM, 88.9 * MM, 0.32 * MM


def card(col, face, name='card', bow=0.0):
    """a card lying face up, centred on the origin, long side along y; `face` is a picture in TEX, or None
    for a card lying face down. bow lifts the long edges a little (metres)."""
    nx, ny, rad = 48, 66, 3.5 * MM
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new()
    vs = {}
    for j in range(ny + 1):
        for i in range(nx + 1):
            u, v = i / nx, j / ny
            x, y = (u - 0.5) * CW, (v - 0.5) * CH
            # round the corners: map the corner squares onto quarter discs
            cx, cy = CW / 2 - rad, CH / 2 - rad
            dx, dy = abs(x) - cx, abs(y) - cy
            if dx > 0 and dy > 0:
                linf, l2 = max(dx, dy), math.hypot(dx, dy)
                s = linf / l2
                x = math.copysign(cx + dx * s, x); y = math.copysign(cy + dy * s, y)
            z = bow * (2 * x / CW) ** 2
            vs[i, j] = (bm.verts.new((x, y, z)), (x / CW + 0.5, y / CH + 0.5))
    for j in range(ny):
        for i in range(nx):
            q = [vs[i, j], vs[i + 1, j], vs[i + 1, j + 1], vs[i, j + 1]]
            f = bm.faces.new([a for a, _ in q])
            for loop, (_, uv) in zip(f.loops, q):
                loop[uvl].uv = uv
    bm.to_mesh(me); bm.free()
    me.shade_smooth()
    front = textured('card_' + (face or 'back'), (face or 'card_back') + '.png', rough=0.45, coat=0.15)
    back = textured('card_back', 'card_back.png', rough=0.45, coat=0.15)
    edge = plain('card_edge', (0.70, 0.64, 0.52), 0.7)
    o = _obj(name, me, col, [front, back, edge])
    s = o.modifiers.new('solid', 'SOLIDIFY')
    s.thickness, s.offset = CT, -1
    s.material_offset, s.material_offset_rim = 1, 2
    s.use_even_offset = True
    me.transform(Matrix.Translation((0, 0, CT)))         # the back on z = 0
    return o


# --- the oil can ---

def oil_can(col):
    """a tin oiler standing on the table: a squat can with seams, a domed top and a long spout, with the
    paper label of printed.py round its body (its face towards -y)"""
    tin = metal('tin', (0.62, 0.60, 0.56), 0.32, tarnish=(0.30, 0.24, 0.17), tarnish_scale=90, rough_var=0.18)
    R, Hb = 34 * MM, 46 * MM
    prof = [(R - 1 * MM, 0), (R + 0.6 * MM, 0.4 * MM), (R + 0.6 * MM, 3.0 * MM), (R, 3.4 * MM),
            (R, Hb - 3.4 * MM), (R + 0.6 * MM, Hb - 3.0 * MM), (R + 0.6 * MM, Hb - 0.4 * MM), (R - 0.5 * MM, Hb)]
    # the dome
    for s in np.linspace(0, 1, 14)[1:]:
        a = s * math.pi / 2
        prof.append((R - 0.5 * MM - (R - 10 * MM) * (1 - math.cos(a)) ** 0.9, Hb + 14 * MM * math.sin(a)))
    prof += [(9 * MM, Hb + 14.5 * MM), (9 * MM, Hb + 19 * MM), (6 * MM, Hb + 20 * MM), (4.5 * MM, Hb + 22 * MM)]
    # the spout
    zs = Hb + 22 * MM
    for s in np.linspace(0, 1, 12)[1:]:
        prof.append((4.5 * MM - 2.8 * MM * s, zs + 68 * MM * s))
    prof += [(1.2 * MM, zs + 69 * MM), (0.6 * MM, zs + 69 * MM)]
    body = lathe('oilcan', prof, col, tin, seg=160, sharp=40)
    # the label: a band a little outside the body
    lab = textured('oil_label', 'oil_label.png', rough=0.6)
    me = bpy.data.meshes.new('oil_label')
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new()
    seg, z0, z1, rl = 160, 7 * MM, Hb - 7 * MM, R + 0.25 * MM
    ring0, ring1 = [], []
    for i in range(seg + 1):
        a = 2 * math.pi * i / seg - math.pi / 2 - math.pi / 2       # u = 0.25 faces -y
        ring0.append(bm.verts.new((rl * math.cos(a), rl * math.sin(a), z0)))
        ring1.append(bm.verts.new((rl * math.cos(a), rl * math.sin(a), z1)))
    for i in range(seg):
        f = bm.faces.new((ring0[i], ring0[i + 1], ring1[i + 1], ring1[i]))
        for loop, uv in zip(f.loops, ((i / seg, 0), ((i + 1) / seg, 0), ((i + 1) / seg, 1), (i / seg, 1))):
            loop[uvl].uv = uv
    bm.to_mesh(me); bm.free(); me.shade_smooth()
    label = _obj('oil_label', me, col, [lab])
    return parent('oil_can', [body, label], col)


# --- the cleaning rod and the bore brush ---

def cleaning_rod(col):
    """a steel rod of 300 mm with a turned walnut handle, lying along +x (handle at x = 0)"""
    steel = metal('rod_steel', (0.42, 0.42, 0.43), 0.30, tarnish=(0.20, 0.17, 0.14), tarnish_scale=60)
    walnut = wood_mat('rod_walnut')
    brass = metal('brass', (0.78, 0.56, 0.28), 0.3, tarnish=(0.4, 0.3, 0.16))
    h = [(0, 0), (6 * MM, 0.3 * MM), (9 * MM, 3 * MM), (11 * MM, 10 * MM), (11.5 * MM, 18 * MM), (10 * MM, 30 * MM),
         (7 * MM, 42 * MM), (6.2 * MM, 52 * MM), (6.5 * MM, 56 * MM), (6.5 * MM, 60 * MM), (0, 60 * MM)]
    handle = lathe('rod_handle', h, col, walnut, seg=96, sharp=60)
    ferrule = lathe('rod_ferrule', [(0, 60 * MM), (6.0 * MM, 60 * MM), (6.0 * MM, 68 * MM), (3.5 * MM, 70 * MM), (0, 70 * MM)],
                    col, brass, seg=96)
    rod = lathe('rod', [(0, 68 * MM), (2.6 * MM, 68 * MM), (2.6 * MM, 352 * MM), (3.6 * MM, 353 * MM), (3.6 * MM, 362 * MM),
                        (2.2 * MM, 364 * MM), (0, 364 * MM)], col, steel, seg=64)
    objs = [handle, ferrule, rod]
    for o in objs:
        o.data.transform(Matrix.Rotation(math.pi / 2, 4, 'Y'))
        o.data.transform(Matrix.Translation((0, 0, 11.5 * MM)))
    # the handle is thicker than the rod: tilt the rod down so its tip rests on the table
    root = parent('cleaning_rod', objs, col)
    root.rotation_euler.y = math.atan2(11.5 * MM - 3.6 * MM, 360 * MM)
    return root


def bore_brush(col, seed=3):
    """a .45 brass bore brush lying along +x: a threaded base, a twisted wire core and phosphor-bronze
    bristles round it"""
    brass = metal('brass', (0.78, 0.56, 0.28), 0.3, tarnish=(0.4, 0.3, 0.16))
    bristle = metal('bristle', (0.85, 0.58, 0.30), 0.35, tarnish=(0.5, 0.33, 0.15), tarnish_scale=900)
    base = lathe('brush_base', [(0, 0), (2.6 * MM, 0), (2.6 * MM, 9 * MM), (2.0 * MM, 10 * MM), (1.0 * MM, 11 * MM), (0, 11 * MM)],
                 col, brass, seg=48)
    core = lathe('brush_core', [(0, 10 * MM), (0.9 * MM, 10 * MM), (0.9 * MM, 60 * MM), (0, 60.5 * MM)], col, bristle, seg=24)
    rng = np.random.default_rng(seed)
    me = bpy.data.meshes.new('brush_bristles')
    bm = bmesh.new()
    n, rr = 900, 0.11 * MM
    for k in range(n):
        z = rng.uniform(13 * MM, 58 * MM)
        a = z / (2.2 * MM) * 2 * math.pi / 2 + rng.normal(0, 0.15) + (math.pi if k % 2 else 0)
        L = 6.4 * MM * (1 - 0.6 * max(0, (z - 54 * MM) / (4 * MM))) + rng.normal(0, 0.25 * MM)
        d = Vector((math.cos(a), math.sin(a), rng.normal(0, 0.05))).normalized()
        p0 = Vector((0, 0, z))
        p1 = p0 + d * L
        side = d.cross(Vector((0, 0, 1))).normalized()
        up = side.cross(d)
        vs = []
        for p in (p0, p1):
            for i in range(3):
                t = 2 * math.pi * i / 3
                vs.append(bm.verts.new(p + (side * math.cos(t) + up * math.sin(t)) * rr))
        for i in range(3):
            j = (i + 1) % 3
            bm.faces.new((vs[i], vs[j], vs[3 + j], vs[3 + i]))
    bm.to_mesh(me); bm.free()
    me.shade_smooth()
    br = _obj('brush_bristles', me, col, [bristle])
    objs = [base, core, br]
    for o in objs:
        o.data.transform(Matrix.Rotation(math.pi / 2, 4, 'Y'))
        o.data.transform(Matrix.Translation((0, 0, 6.4 * MM)))
    return parent('bore_brush', objs, col)


# --- the rag ---

def rag(col, size=(0.16, 0.13), seed=7):
    """a flannel cleaning rag lying crumpled: a subdivided sheet with folds from a few random waves, the
    lowest point on z = 0"""
    m, b = _mat('flannel')
    if b is not None:
        nt = m.node_tree
        tc = nt.nodes.new('ShaderNodeTexCoord')
        mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1, 1, 1)
        nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
        n = _noise(nt, 120, 6, mp.outputs['Vector'])
        c = _ramp(nt, n.outputs['Fac'], (0.30, 0.26, 0.20, 1), (0.13, 0.10, 0.07, 1), 0.4, 0.75)
        nt.links.new(c.outputs['Color'], b.inputs['Base Color'])
        b.inputs['Roughness'].default_value = 0.9
        b.inputs['Sheen Weight'].default_value = 0.6
        n2 = _noise(nt, 3000, 2, tc.outputs['Object'])
        bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.25
        bump.inputs['Distance'].default_value = 0.0004
        nt.links.new(n2.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    rng = np.random.default_rng(seed)
    nx, ny = 120, 100
    w, h = size
    me = bpy.data.meshes.new('rag')
    bm = bmesh.new()
    vs = {}
    waves = [(rng.uniform(0, 2 * math.pi), rng.uniform(25, 70), rng.uniform(0, 2 * math.pi), rng.uniform(0.004, 0.011))
             for _ in range(9)]
    for j in range(ny + 1):
        for i in range(nx + 1):
            x, y = (i / nx - 0.5) * w, (j / ny - 0.5) * h
            # the edges are frayed and not straight
            x += 0.002 * math.sin(y * 90 + seed); y += 0.002 * math.sin(x * 80 + seed)
            z = 0.0
            for ang, k, ph, amp in waves:
                z += amp * max(0.0, math.sin((x * math.cos(ang) + y * math.sin(ang)) * k + ph)) ** 2
            r = math.hypot(x / w, y / h) * 2
            z *= max(0.0, 1 - r * r * 0.6)          # the folds flatten towards the edges
            vs[i, j] = bm.verts.new((x, y, z))
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((vs[i, j], vs[i + 1, j], vs[i + 1, j + 1], vs[i, j + 1]))
    bm.to_mesh(me); bm.free()
    me.shade_smooth()
    o = _obj('rag', me, col, [m])
    s = o.modifiers.new('solid', 'SOLIDIFY'); s.thickness = 1.2 * MM; s.offset = 1
    return o


# --- cabinet photographs ---

def photo(col, image, name='photo', size=(165 * MM, 108 * MM), t=1.4 * MM):
    """a mounted photograph lying face up, centred on the origin; its edges are gilt"""
    face = textured(name + '_face', image, rough=0.5, coat=0.25)
    gilt = metal('gilt', (0.75, 0.58, 0.30), 0.35, tarnish=(0.45, 0.33, 0.18))
    under = plain('mount_back', (0.55, 0.48, 0.38), 0.8)
    w, h = size
    me = bpy.data.meshes.new(name)
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new()
    r = 2.0 * MM
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(7):
            a = math.radians(a0 + 90 * k / 6)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    top = [bm.verts.new((x, y, t)) for x, y in pts]
    bot = [bm.verts.new((x, y, 0)) for x, y in pts]
    ft = bm.faces.new(top); ft.material_index = 0
    for loop in ft.loops:
        loop[uvl].uv = (loop.vert.co.x / w + 0.5, loop.vert.co.y / h + 0.5)
    fb = bm.faces.new(list(reversed(bot))); fb.material_index = 2
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        f = bm.faces.new((bot[i], bot[j], top[j], top[i])); f.material_index = 1
    bm.to_mesh(me); bm.free()
    o = _obj(name, me, col, [face, gilt, under])
    bv = o.modifiers.new('bevel', 'BEVEL'); bv.width = 0.35 * MM; bv.segments = 3; bv.limit_method = 'ANGLE'
    return o
