"""Render a weapon's HUD icon the way 1.1's are made: the gun's right side, muzzle to the right, on a
transparent 256x64 RGBA image, the gun at full width (or at full height when it is short).

    python icon.py E_MODEL.md3 OUT.tga [--search DIR ...] [--tilt DEG] [--width PX] [--light K]

E_MODEL is the third-person model (the gun alone). The gun lies along its longest extent; --tilt turns
it further (positive raises the muzzle). --width caps the gun's width in pixels, for short guns such as
1.1's Peacemaker icon (171 px). --light scales the lights. --contrast and --saturation grade the
result, for guns whose physically based colours render flat next to 1.1's painted icons. Textures are found by shader name as in preview.py (--search, the
package first). Run with Blender's Python (bpy).
"""
import argparse, math, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nw_common import md3, gun_axes, rot  # noqa: E402
import bpy  # noqa: E402
import mathutils  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('model'); ap.add_argument('out')
ap.add_argument('--search', nargs='+', default=[])
ap.add_argument('--tilt', type=float, default=0.0)
ap.add_argument('--width', type=int, default=252)
ap.add_argument('--light', type=float, default=1.0)
ap.add_argument('--contrast', type=float, default=1.0)
ap.add_argument('--saturation', type=float, default=1.0)
args = ap.parse_args()

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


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
                    return p
    return None


m = md3.read(args.model)
allP = np.concatenate([s['xyz'][0] for s in m['surfaces']]).astype(float)
a, up, n = gun_axes(np.concatenate([s["xyz"][0] for s in m["surfaces"] if s["name"] != "Stock"]).astype(float))  # the gun, not its stock
R = rot(n, math.radians(args.tilt))
a, up = R @ a, R @ up
for s in m['surfaces']:
    me = bpy.data.meshes.new(s['name'])
    me.from_pydata(s['xyz'][0].astype(float).tolist(), [], s['tris'][:, [0, 2, 1]].tolist())
    uv = me.uv_layers.new()
    for poly in me.polygons:
        poly.use_smooth = True
        for li in poly.loop_indices:
            v = me.loops[li].vertex_index; uv.data[li].uv = (s['st'][v, 0], 1 - s['st'][v, 1])
    me.normals_split_custom_set_from_vertices(s['normal'][0].astype(float).tolist())
    shader = s['shaders'][0]
    mat = bpy.data.materials.new(shader); b = mat.node_tree.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = 0.45
    p = find_image(shader)
    if p is None:
        sys.exit(f'no image for {shader}')
    t = mat.node_tree.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(str(p))
    mat.node_tree.links.new(t.outputs[0], b.inputs['Base Color'])
    me.materials.append(mat)
    sc.collection.objects.link(bpy.data.objects.new(s['name'], me))

# camera on the gun's right (+n), looking back along -n: image right = a, image up = up
lo, hi = (allP @ np.c_[a, up]).min(0), (allP @ np.c_[a, up]).max(0)
c = allP.mean(0) + a * ((lo[0] + hi[0]) / 2 - allP.mean(0) @ a) + up * ((lo[1] + hi[1]) / 2 - allP.mean(0) @ up)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = 'ORTHO'
W, H = 2048, 512
# the whole gun in the frame: its length, and its height (a hanging stock) at the frame's 4:1
cam.data.ortho_scale = max(hi[0] - lo[0], (hi[1] - lo[1]) * W / H) * 1.15
cam.matrix_world = mathutils.Matrix([[*a, 0], [*up, 0], [*n, 0], [0, 0, 0, 1]]).transposed() @ mathutils.Matrix.Identity(4)
cam.location = mathutils.Vector(c + n * 200)
cam.data.clip_end = 1000
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.render.film_transparent = True
sc.render.engine = 'BLENDER_EEVEE'
sc.view_settings.view_transform = 'Standard'
sc.world = bpy.data.worlds.new('w')
sc.world.node_tree.nodes['Background'].inputs[0].default_value = (0.5, 0.5, 0.5, 1)
sc.world.node_tree.nodes['Background'].inputs[1].default_value = 0.45 * args.light
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sc.collection.objects.link(sun)
sun.data.energy = 3.5 * args.light
d = -(0.75 * n + 0.6 * up - 0.25 * a)                  # light from the camera's side, above, behind
sun.rotation_euler = mathutils.Vector(d).to_track_quat('-Z', 'Y').to_euler()

tmp = Path(args.out).resolve().with_suffix('.big.png')
sc.render.filepath = str(tmp)
bpy.ops.render.render(write_still=True)

from PIL import Image  # noqa: E402
im = Image.open(tmp).convert('RGBA'); tmp.unlink()
im = im.crop(im.getbbox())
if args.contrast != 1 or args.saturation != 1:
    from PIL import ImageEnhance  # noqa: E402
    rgb = ImageEnhance.Color(ImageEnhance.Contrast(im.convert('RGB')).enhance(args.contrast)).enhance(args.saturation)
    rgb.putalpha(im.getchannel('A')); im = rgb
k = min(args.width / im.width, 60 / im.height)
# shrink with premultiplied alpha, so the edges carry no dark fringe
arr = np.asarray(im, float) / 255
pm = Image.fromarray((np.dstack([arr[..., :3] * arr[..., 3:], arr[..., 3]]) * 255 + 0.5).astype(np.uint8), 'RGBA')
small = np.asarray(pm.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS), float) / 255
al = small[..., 3:]
rgb = np.where(al > 0, small[..., :3] / np.maximum(al, 1e-6), 0)
small = Image.fromarray((np.clip(np.dstack([rgb, al]), 0, 1) * 255 + 0.5).astype(np.uint8), 'RGBA')
icon = Image.new('RGBA', (256, 64), (0, 0, 0, 0))
icon.paste(small, (4, (64 - small.height) // 2))
icon.save(args.out)
print('wrote', args.out, small.size)
