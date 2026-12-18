"""Render built first-person models from the player's eye, frame by frame, into one contact sheet.

    python preview.py OUT.png FRAMES RIGHT.md3 [LEFT.md3] [--search DIR ...] [--cols N] [--size WxH]
                      [--view eye|side|outside] [--ortho WIDTH] [--center FORWARD,UP]

FRAMES: comma list of frames and ranges with an optional step, e.g. 0-36:4,43,47,130. With LEFT the
pair is drawn as the game draws akimbo: the left model mirrored and 2 units further back. The eye is
at the origin looking along +x with a 90 degree view across 16:9, as in the game. Textures are found
by shader name in the --search directories (the package first, then 1.1's unzipped files).
Run with Blender's Python (bpy).
"""
import argparse, math, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nw_common import md3  # noqa: E402
import bpy  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('out'); ap.add_argument('frames'); ap.add_argument('right'); ap.add_argument('left', nargs='?')
ap.add_argument('--search', nargs='+', default=[])
ap.add_argument('--cols', type=int, default=4)
ap.add_argument('--size', default='800x450')
ap.add_argument('--view', default='eye')
ap.add_argument('--ortho', type=float, default=110, help='side view: width of the picture in units')
ap.add_argument('--center', default='20,-10', help='side view: the picture centre, forward,up')
args = ap.parse_args()
W, H = (int(x) for x in args.size.split('x'))
frames = []
for part in args.frames.split(','):
    step = 1
    if ':' in part:
        part, st = part.split(':'); step = int(st)
    if '-' in part:
        a, b = part.split('-'); frames += list(range(int(a), int(b) + 1, step))
    else:
        frames.append(int(part))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
images = {}


def find_image(shader):
    key = shader.replace('\\', '/').lower()
    for ext in ('.tga', '.png', '.jpg'):
        if key.endswith(ext):
            key = key[:-len(ext)]
    for d in args.search:
        for suffix in ('', '_d'):
            for ext in ('.tga', '.png', '.jpg'):
                p = Path(d) / (key + suffix + ext)
                if p.exists():
                    return str(p)
    return None


def material(shader):
    if shader in images:
        return images[shader]
    mat = bpy.data.materials.new(shader)
    nt = mat.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = 0.5
    p = find_image(shader)
    if p:
        n = nt.nodes.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(p)
        nt.links.new(n.outputs[0], b.inputs['Base Color'])
    else:
        print('no image for', shader)
        b.inputs['Base Color'].default_value = (1, 0, 1, 1)
    images[shader] = mat
    return mat


objs = []                                   # (object, surface, mirror, shift)


def load(path, mirror, shift):
    m = md3.read(path)
    for s in m['surfaces']:
        tris = s['tris'] if mirror else s['tris'][:, [0, 2, 1]]
        me = bpy.data.meshes.new(s['name']); me.from_pydata(s['xyz'][0].tolist(), [], tris.tolist())
        uv = me.uv_layers.new()
        for poly in me.polygons:
            poly.use_smooth = True
            for li in poly.loop_indices:
                v = me.loops[li].vertex_index; uv.data[li].uv = (s['st'][v, 0], 1 - s['st'][v, 1])
        me.materials.append(material(s['shaders'][0]))
        o = bpy.data.objects.new(s['name'], me); sc.collection.objects.link(o)
        objs.append((o, s, mirror, shift))


load(args.right, False, 0.0)
if args.left:
    load(args.left, True, -2.0)


def pose(f):
    for o, s, mirror, shift in objs:
        P = s['xyz'][f].astype(float).copy(); N = s['normal'][f].astype(float).copy()
        P[:, 0] += shift
        if mirror:
            P[:, 1] *= -1; N[:, 1] *= -1
        o.data.vertices.foreach_set('co', P.reshape(-1))
        o.data.update()
        o.data.normals_split_custom_set_from_vertices(N.tolist())


cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.sensor_fit = 'HORIZONTAL'; cam.data.angle = math.radians(90); cam.data.clip_start = 0.5
cam.rotation_euler = (math.pi / 2, 0, -math.pi / 2)
if args.view == 'outside':
    import mathutils
    cam.location = (-45, -40, 30)
    cam.rotation_euler = (mathutils.Vector((15, 0, -10)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam.data.angle = math.radians(55)
elif args.view == 'side':
    cx, cz = (float(v) for v in args.center.split(','))
    cam.data.type = 'ORTHO'; cam.data.ortho_scale = args.ortho
    cam.location = (cx, -80, cz); cam.rotation_euler = (math.pi / 2, 0, 0)
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.world = bpy.data.worlds.new('w')
wn = sc.world.node_tree
tc = wn.nodes.new('ShaderNodeTexCoord'); sep = wn.nodes.new('ShaderNodeSeparateXYZ')
ramp = wn.nodes.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].position = 0.42; ramp.color_ramp.elements[0].color = (0.05, 0.035, 0.025, 1)
ramp.color_ramp.elements[1].position = 0.55; ramp.color_ramp.elements[1].color = (0.55, 0.68, 0.85, 1)
mr = wn.nodes.new('ShaderNodeMapRange')
wn.links.new(tc.outputs['Generated'], sep.inputs[0]); wn.links.new(sep.outputs['Z'], mr.inputs[0])
mr.inputs['From Min'].default_value = -1; mr.inputs['From Max'].default_value = 1
wn.links.new(mr.outputs[0], ramp.inputs[0]); wn.links.new(ramp.outputs[0], wn.nodes['Background'].inputs[0])
wn.nodes['Background'].inputs[1].default_value = 1.2
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sc.collection.objects.link(sun)
sun.data.energy = 3.5; sun.rotation_euler = (0, -0.7, 0)
sc.render.engine = 'BLENDER_EEVEE'

from PIL import Image, ImageDraw  # noqa: E402
tiles = []
tmp = Path(args.out).with_suffix('.frame.png')
for f in frames:
    pose(f)
    sc.render.filepath = str(tmp)
    bpy.ops.render.render(write_still=True)
    im = Image.open(tmp).convert('RGB')
    ImageDraw.Draw(im).text((8, 6), f'frame {f}', fill=(255, 255, 0))
    tiles.append(im)
tmp.unlink()
cols = min(args.cols, len(tiles)); rows = (len(tiles) + cols - 1) // cols
sheet = Image.new('RGB', (cols * W, rows * H))
for i, im in enumerate(tiles):
    sheet.paste(im, ((i % cols) * W, (i // cols) * H))
sheet.save(args.out)
print('wrote', args.out, len(tiles), 'frames')
