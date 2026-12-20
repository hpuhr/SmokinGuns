"""The main menu's pictures from the renders of menu_scene.py.

    menu_compose.py RENDERDIR OUTDIR

Writes into OUTDIR (ui/bg of a package):
  main.png      the whole table, darkened towards the edges (the menu's background, and the connect screen's)
  items.png     the same picture where the props are, transparent elsewhere: the menu draws it over the glow
  <button>_h.png  a soft warm glow round one group of props, shown under items.png while the mouse is over
                the group's button (create_h, join_h, settings_h, demos_h, exit_h)
and prints each group's box in the menu's 640 x 480 coordinates, for the button rects of ui/main.menu.

Daemon loads a .png in place of the .tga that a menu names.
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

GLOW = {'create': 'create_h', 'join': 'join_h', 'settings': 'settings_h', 'demos': 'demos_h', 'quit': 'exit_h'}
GLOW_SIZE = (1920, 1080)
GLOW_COLOUR = (255, 240, 205)


def vignette(w, h):
    """1 in the middle, darker towards the corners and more at the top, under the logo"""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    x, y = (xx / w - 0.5) * 2, (yy / h - 0.55) * 2
    r = np.sqrt((x * 0.85) ** 2 + (y * 1.0) ** 2)
    v = 1 - 0.38 * np.clip(r - 0.45, 0, 1) ** 1.4
    top = 1 - 0.18 * np.clip(1 - yy / (0.3 * h), 0, 1) ** 2
    return (v * top)[..., None]


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    full = np.asarray(Image.open(src / 'full.png').convert('RGB'), np.float32) / 255
    h, w = full.shape[:2]
    # the vignette in linear light, so it darkens like less light would
    lin = full ** 2.2 * vignette(w, h)
    rgb = (np.clip(lin, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(rgb).save(out / 'main.png', optimize=True)
    a = np.asarray(Image.open(src / 'items.png').getchannel('A'))
    Image.fromarray(np.dstack([rgb, a])).save(out / 'items.png', optimize=True)
    for g, name in GLOW.items():
        m = Image.open(src / f'mask_{g}.png').getchannel('A')
        bb = m.point(lambda v: 255 if v > 64 else 0).getbbox()
        print(f'{g:9s} rect {bb[0] * 640 / w:.0f} {bb[1] * 480 / h:.0f} {(bb[2] - bb[0]) * 640 / w:.0f} {(bb[3] - bb[1]) * 480 / h:.0f}')
        m = m.resize(GLOW_SIZE, Image.BILINEAR)
        m = m.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(22))
        al = np.clip(np.asarray(m, np.float32) / 255 * 1.7, 0, 1) ** 0.8
        glow = np.zeros((GLOW_SIZE[1], GLOW_SIZE[0], 4), np.uint8)
        glow[..., :3] = GLOW_COLOUR
        glow[..., 3] = (al * 240).astype(np.uint8)
        Image.fromarray(glow).save(out / f'{name}.png', optimize=True)


if __name__ == '__main__':
    main()
