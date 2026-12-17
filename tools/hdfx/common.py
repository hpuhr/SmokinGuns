"""Shared helpers for the HD effect renders (Blender 5.0.1 bpy, Cycles CPU)."""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get('HDFX_ROOT', os.path.expanduser('~/tmp/hdfx'))  # work and output folder
WORK = ROOT + '/work'
OUT = ROOT + '/out'
SRC11 = ROOT + '/src11/wqfx'

if HERE not in sys.path:
    sys.path.insert(0, HERE)


def bpy_init():
    """Import bpy with the Mantaflow fix applied; return bpy."""
    import bpy
    import manta_fix
    manta_fix.apply()
    return bpy


def finish():
    """Exit without running Mantaflow's teardown, which aborts in this build."""
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)


def empty_scene(bpy):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def setup_cycles(bpy, sc, w, h, samples=64, denoise=False, transparent=False,
                 view='AgX', look='None', exposure=0.0):
    sc.render.engine = 'CYCLES'
    cy = sc.cycles
    cy.device = 'CPU'
    cy.samples = samples
    cy.use_adaptive_sampling = False
    cy.use_denoising = denoise
    if denoise:
        cy.denoiser = 'OPENIMAGEDENOISE'
    cy.max_bounces = 4
    cy.volume_bounces = 1
    cy.transparent_max_bounces = 16
    cy.volume_step_rate = 0.5
    cy.volume_max_steps = 2048
    sc.render.threads_mode = 'FIXED'
    sc.render.threads = 30
    sc.render.resolution_x = w
    sc.render.resolution_y = h
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = transparent
    sc.render.filter_size = 1.2
    sc.render.use_compositing = False
    sc.render.use_sequencer = False
    vs = sc.view_settings
    vs.view_transform = view
    vs.look = look
    vs.exposure = exposure
    vs.gamma = 1.0
    sc.display_settings.display_device = 'sRGB'
    sc.sequencer_colorspace_settings.name = 'sRGB'
    world = bpy.data.worlds.new('w')
    world.use_nodes = True
    bg = world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value = (0, 0, 0, 1)
    bg.inputs['Strength'].default_value = 0.0
    sc.world = world
    im = sc.render.image_settings
    # 16-bit TIFF keeps the view transform and enough depth for post work.
    im.file_format = 'TIFF'
    im.color_depth = '16'
    im.tiff_codec = 'DEFLATE'
    im.color_mode = 'RGBA'


def ortho_camera(bpy, sc, loc, rot, scale, shift=(0.0, 0.0)):
    cam_data = bpy.data.cameras.new('cam')
    cam_data.type = 'ORTHO'
    cam_data.ortho_scale = scale
    cam_data.shift_x, cam_data.shift_y = shift
    cam_data.clip_start = 0.01
    cam_data.clip_end = 200
    cam = bpy.data.objects.new('cam', cam_data)
    sc.collection.objects.link(cam)
    cam.location = loc
    cam.rotation_euler = rot
    sc.camera = cam
    return cam


class Nodes:
    """Tiny node-tree builder: n.new('ShaderNodeMath', operation='MULTIPLY')."""

    def __init__(self, tree):
        self.t = tree
        self.x = 0

    def new(self, kind, **props):
        node = self.t.nodes.new(kind)
        node.location = (self.x, 0)
        self.x += 200
        for k, v in props.items():
            setattr(node, k, v)
        return node

    def link(self, out, inp):
        self.t.links.new(out, inp)

    def attr(self, name):
        a = self.new('ShaderNodeAttribute', attribute_name=name)
        return a.outputs['Fac']

    def math(self, op, a, b=None, clamp=False):
        m = self.new('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                m.inputs[i].default_value = v
            else:
                self.link(v, m.inputs[i])
        return m.outputs[0]

    def ramp(self, fac, stops, interp='LINEAR'):
        r = self.new('ShaderNodeValToRGB')
        r.color_ramp.interpolation = interp
        els = r.color_ramp.elements
        while len(els) > 1:
            els.remove(els[-1])
        els[0].position, els[0].color = stops[0][0], tuple(stops[0][1]) + (1,)
        for p, c in stops[1:]:
            e = els.new(p)
            e.color = tuple(c) + (1,)
        self.link(fac, r.inputs['Fac'])
        return r.outputs['Color']


def read_tif(path):
    """Read a 16-bit RGBA TIFF render as float 0..1 (display-referred)."""
    import tifffile
    a = tifffile.imread(path)
    return a.astype(np.float32) / (65535.0 if a.dtype == np.uint16 else 255.0)


def render_frame(bpy, sc, frame, path):
    sc.frame_set(frame)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def save_png(arr, path, mode=None):
    from PIL import Image
    os.makedirs(os.path.dirname(path), exist_ok=True)
    a = np.clip(np.round(arr * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(a, mode).save(path, optimize=True)


def border_fade(h, w, margin=0.04, power=1.0):
    """1 inside, smoothly 0 at the frame border (margin = fraction of size)."""
    y = np.minimum(np.arange(h), np.arange(h)[::-1]) / (margin * h)
    x = np.minimum(np.arange(w), np.arange(w)[::-1]) / (margin * w)
    fy = np.clip(y, 0, 1)
    fx = np.clip(x, 0, 1)
    f = np.outer(fy, fx)
    f = f * f * (3 - 2 * f)
    return f ** power


def crush_black(rgb, t=1.5 / 255):
    """Map values <= t to exactly 0 so additive blending leaves no veil."""
    return np.clip((rgb - t) / (1 - t), 0, 1)


class Expr:
    """Float-valued shader node expression: (x * 2 + 1).sin() builds Math nodes."""

    def __init__(self, n, sock):
        self.n, self.s = n, sock

    def _op(self, op, other=None, rev=False):
        a, b = (other, self) if rev else (self, other)
        m = self.n.new('ShaderNodeMath', operation=op)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, Expr):
                self.n.link(v.s, m.inputs[i])
            else:
                m.inputs[i].default_value = float(v)
        return Expr(self.n, m.outputs[0])

    __add__ = lambda s, o: s._op('ADD', o)
    __radd__ = lambda s, o: s._op('ADD', o, True)
    __sub__ = lambda s, o: s._op('SUBTRACT', o)
    __rsub__ = lambda s, o: s._op('SUBTRACT', o, True)
    __mul__ = lambda s, o: s._op('MULTIPLY', o)
    __rmul__ = lambda s, o: s._op('MULTIPLY', o, True)
    __truediv__ = lambda s, o: s._op('DIVIDE', o)
    __rtruediv__ = lambda s, o: s._op('DIVIDE', o, True)
    __pow__ = lambda s, o: s._op('POWER', o)
    __neg__ = lambda s: s._op('MULTIPLY', -1.0)
    sin = lambda s: s._op('SINE')
    cos = lambda s: s._op('COSINE')
    sqrt = lambda s: s._op('SQRT')
    abs = lambda s: s._op('ABSOLUTE')
    exp = lambda s: s._op('EXPONENT')
    min = lambda s, o: s._op('MINIMUM', o)
    max = lambda s, o: s._op('MAXIMUM', o)
    atan2 = lambda s, o: s._op('ARCTAN2', o)   # atan2(self=y, o=x)
    fract = lambda s: s._op('FRACT')

    def clamp(self, lo=0.0, hi=1.0):
        return self.max(lo).min(hi)

    def smooth(self, e0, e1):
        """smoothstep from e0 to e1 (e0 > e1 gives a falling edge)."""
        m = self.n.new('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP', clamp=True)
        self.n.link(self.s, m.inputs['Value'])
        m.inputs['From Min'].default_value = e0
        m.inputs['From Max'].default_value = e1
        return Expr(self.n, m.outputs['Result'])


def coords(n, kind='Object'):
    tc = n.new('ShaderNodeTexCoord')
    sep = n.new('ShaderNodeSeparateXYZ')
    n.link(tc.outputs[kind], sep.inputs[0])
    return [Expr(n, sep.outputs[i]) for i in range(3)]


def const(n, v):
    node = n.new('ShaderNodeValue')
    node.outputs[0].default_value = v
    return Expr(n, node.outputs[0]), node


def noise(n, x, y, z, w=None, scale=1.0, detail=2.0, rough=0.5, distortion=0.0,
          kind='FBM'):
    """Noise Texture Fac (about 0..1, mean 0.5) at vector (x, y, z[, w])."""
    cmb = n.new('ShaderNodeCombineXYZ')
    for i, v in enumerate((x, y, z)):
        if isinstance(v, Expr):
            n.link(v.s, cmb.inputs[i])
        else:
            cmb.inputs[i].default_value = float(v)
    t = n.new('ShaderNodeTexNoise', noise_dimensions='4D' if w is not None else '3D',
              noise_type=kind)
    n.link(cmb.outputs[0], t.inputs['Vector'])
    if w is not None:
        if isinstance(w, Expr):
            n.link(w.s, t.inputs['W'])
        else:
            t.inputs['W'].default_value = float(w)
    t.inputs['Scale'].default_value = scale
    t.inputs['Detail'].default_value = detail
    t.inputs['Roughness'].default_value = rough
    t.inputs['Distortion'].default_value = distortion
    return Expr(n, t.outputs['Fac'])
