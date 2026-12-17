"""Turn raw renders (work/<fx>/raw/*.tif) into game textures in out/wqfx/.

  python post.py fireball|smoke|flame|sparks|muzzle|firedrop|sheets

Additive textures: RGB PNG on pure black (values under ~1.5/255 forced to
0) with a soft fade at the frame border. Smoke: straight (not premultiplied)
RGBA WebP, lossless, with the colour bled into transparent texels so
mipmaps do not get dark fringes. Uses the bpy venv's numpy/scipy/tifffile.
"""
import glob
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

W = C.WORK
O = C.OUT + '/wqfx'
SHEETS = C.ROOT + '/sheets'


def down(a, f):
    """Box-downsample by integer factor f."""
    if f == 1:
        return a
    h, w = a.shape[:2]
    return a.reshape(h // f, f, w // f, f, -1).mean(axis=(1, 3))


def to_lin(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def to_srgb(a):
    a = np.clip(a, 0, None)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)


def additive(rgb, factor=1, margin=0.04, bloom=None):
    """Downsample in linear light, optional bloom, border fade, crush black."""
    lin = down(to_lin(rgb), factor)
    if bloom:
        sigma, amount = bloom
        glow = np.stack([ndimage.gaussian_filter(lin[..., c], sigma) for c in range(3)], -1)
        lin = lin + glow * amount
    h, w = lin.shape[:2]
    lin = lin * C.border_fade(h, w, margin)[..., None]
    return C.crush_black(np.clip(to_srgb(lin), 0, 1))


def save_rgb(rgb, path):
    C.save_png(rgb, path, 'RGB')


def raw(fx, f):
    return C.read_tif(f'{W}/{fx}/raw/f{f:03d}.tif')


# Fireball: sim frame for each of the 32 output frames. Output 0 is sim
# frame 1 with the detonation flash added; the burst is fast at first, so
# the sim is sampled sparsely there and frame by frame while it burns down.
FIREBALL_FLASH = {0: 60.0, 1: 12.0}     # output frame -> flash strength


def fireball_map():
    # The lobes hold the ball at full size while they emit (sim 4..11), so
    # that stretch is stepped through two sim frames at a time.
    return [1, 3, 5, 7, 9, 11] + list(range(12, 38))


def grade(rgb, sat=1.5, exposure=1.2):
    """AgX leaves the fire beige: restore saturation and a little exposure."""
    lin = to_lin(rgb)
    lum = (lin * np.array([0.2126, 0.7152, 0.0722])).sum(-1, keepdims=True)
    return np.clip(to_srgb(np.clip(lum + (lin - lum) * sat, 0, None) * exposure), 0, 1)


def fireball():
    os.makedirs(O, exist_ok=True)
    for i, f in enumerate(fireball_map()):
        tag = 'flash' if i in FIREBALL_FLASH else 'raw'
        a = C.read_tif(f'{W}/fireball/{tag}/f{f:03d}.tif')
        save_rgb(additive(grade(a[..., :3]), 1, margin=0.03), f'{O}/dynexp_hd_{i:02d}.png')


def smoke():
    for i, p in enumerate(smoke_map()):
        a = raw('smoke', p)
        rgb, al = a[..., :3], a[..., 3]
        h, w = al.shape
        fade = C.border_fade(h, w, 0.03)
        # Blender writes associated alpha in TIFF: unpremultiply.
        straight = rgb / np.maximum(al, 1e-4)[..., None]
        al = al * fade
        straight = np.clip(straight, 0, 1)
        # Bleed colour into (near) transparent texels.
        wgt = ndimage.gaussian_filter(al, 12) + 1e-6
        bled = np.stack([ndimage.gaussian_filter(straight[..., c] * al, 12) / wgt
                         for c in range(3)], -1)
        mix = np.clip(al / 0.05, 0, 1)[..., None]
        out = straight * mix + bled * (1 - mix)
        al = np.where(al < 1.0 / 255, 0, al)
        arr = np.dstack([out, al])
        img = Image.fromarray(np.clip(np.round(arr * 255), 0, 255).astype(np.uint8), 'RGBA')
        img.save(f'{O}/smokeexp_hd_{i:02d}.webp', lossless=True, quality=100, method=6,
                 exact=True)


def smoke_map():
    """32 output frames over sim frames 3..57 (the sim runs at 0.45 speed)."""
    return [3 + int(round(i * 54 / 31)) for i in range(32)]


def smoke_fade(i):
    """Render-side thinning: full density, then down to 25% at the end."""
    t = min(max((i - 10) / 21, 0.0), 1.0)
    return 1.0 - 0.75 * t * t * (3 - 2 * t)


def flame():
    for f in range(32):
        a = raw('flame', f)
        save_rgb(additive(a[..., :3], 2, margin=0.03), f'{O}/matchfire_hd_{f:02d}.png')


def sparks():
    for f in range(16):
        a = raw('sparks', f)
        save_rgb(additive(a[..., :3], 2, margin=0.06, bloom=(2.5, 0.9)),
                 f'{O}/sparks_hd_{f:02d}.png')


def muzzle():
    os.makedirs(O + '/flash', exist_ok=True)
    for name in ('f_pistol', 'f_rifle', 'f_shotgun', 'f_gatling'):
        a = C.read_tif(f'{W}/muzzle/raw/{name}.tif')
        save_rgb(additive(a[..., :3], 2, margin=0.02), f'{O}/flash/{name}.png')


def firedrop():
    a = C.read_tif(f'{W}/firedrop/raw/f012.tif')
    save_rgb(additive(a[..., :3], 2, margin=0.04), f'{O}/fire_drop.png')


def sheets():
    os.makedirs(SHEETS, exist_ok=True)
    S = C.SRC11
    sh = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sheet.py')

    def run(name, tile, cols, old, new):
        os.system(' '.join(['python3', sh, f'{SHEETS}/{name}.png', str(tile), str(cols)]
                           + old + ['--'] + new))
    run('dynexp', 160, 8, sorted(glob.glob(S + '/dynexp0*.jpg')),
        sorted(glob.glob(O + '/dynexp_hd_*.png')))
    run('smokeexp', 160, 8, sorted(glob.glob(S + '/smokeexp0*.jpg')),
        sorted(glob.glob(O + '/smokeexp_hd_*.webp')))
    run('matchfire', 128, 16, sorted(glob.glob(S + '/dynfire0*.jpg')),
        sorted(glob.glob(O + '/matchfire_hd_*.png')))
    run('sparks', 160, 8, sorted(glob.glob(S + '/sparks0*.jpg')),
        sorted(glob.glob(O + '/sparks_hd_*.png')))
    names = ('f_pistol', 'f_rifle', 'f_shotgun', 'f_gatling')
    run('muzzle_firedrop', 256, 5, [f'{S}/flash/{n}.jpg' for n in names] + [S + '/fire_drop.jpg'],
        [f'{O}/flash/{n}.png' for n in names] + [O + '/fire_drop.png'])


def frames(name, n, ext):
    return ' '.join(f'wqfx/{name}_{i:02d}.{ext}' for i in range(n))


def shader():
    text = f"""// HD effect flipbooks rendered in Blender 5.0.1 (Mantaflow / Cycles CPU).
// Sources: tools/hdfx/ in the game repository. See REPORT.md.

// Dynamite fireball: 32 frames over 1.0 s (CG_MakeExplosion keeps it for
// 1000 ms and sets shaderTime to its start, so frame 0 is the flash).
// Additive on black, soft where it cuts into geometry.
wqfx/dynexp_hd
{{
	cull none
	entityMergable
	{{
		animMap 32 {frames('dynexp_hd', 32, 'png')}
		blendFunc GL_SRC_ALPHA GL_ONE
		rgbGen identity
		depthFade 35
	}}
}}

// Explosion smoke: 32 frames over 3.0 s, straight (non-premultiplied)
// alpha. Fade it with the entity alpha (shaderRGBA[3], 255 = as rendered).
// The ground line of the half dome sits 33% up from the bottom edge.
wqfx/smokeexp_hd
{{
	cull none
	{{
		animMap 10.6667 {frames('smokeexp_hd', 32, 'webp')}
		blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
		rgbGen identity
		alphaGen entity
		depthFade 40
	}}
}}

// Fuse / match flame: seamless 32-frame loop at 24 fps (1.33 s).
// 256x512 texture with the wick near the bottom edge; draw it on a 1:2
// quad (a square RT_SPRITE squashes it to half height).
wqfx/matchfire_hd
{{
	cull none
	{{
		animMap 24 {frames('matchfire_hd', 32, 'png')}
		blendFunc GL_ONE GL_ONE
		rgbGen identity
	}}
}}

// Fuse sparks: seamless 16-frame loop at 20 fps (0.8 s), additive.
wqfx/sparks_hd
{{
	cull none
	{{
		animMap 20 {frames('sparks_hd', 16, 'png')}
		blendFunc GL_ONE GL_ONE
		rgbGen identity
	}}
}}
"""
    os.makedirs(C.OUT + '/scripts', exist_ok=True)
    with open(C.OUT + '/scripts/wqfx_hd.shader', 'w') as f:
        f.write(text)


if __name__ == '__main__':
    for job in sys.argv[1:]:
        globals()[job]()
