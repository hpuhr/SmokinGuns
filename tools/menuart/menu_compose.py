"""The main menu's pictures from the renders of menu_scene.py.

    menu_compose.py RENDERDIR OUTDIR [--menu MAIN_MENU]

Writes into OUTDIR (ui/bg of a package):
  main.png      the whole table, darkened towards the edges (the menu's background, and the connect screen's)
  items.png     the same picture where the props are, transparent elsewhere: the menu draws it over the glow
  <button>_h.png  a soft warm glow round one group of props, shown under items.png while the mouse is over
                the group's button (create_h, join_h, settings_h, demos_h, exit_h)
  <view>.png   the submenus' backgrounds (singleplayer, multiplayer, settings, demos), from the close views
                view_<view>.png when they were rendered: darker, so the menus' panels and text stand out
and works out each group's button rects in the menu's 640 x 480 coordinates: boxes round six horizontal
bands of the group, which follow a diagonal group more closely than one box. --menu writes them
into the group's *_button items of ui/main.menu (one item per rect).

Daemon loads a .png in place of the .tga that a menu names.
"""
import re
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

BUTTON = {'create': 'createserver_button', 'join': 'joinserver_button', 'settings': 'settings_button',
          'demos': 'demos_button', 'quit': 'quit_button'}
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


BACKGROUND_LIGHT = 0.42        # the submenus' backgrounds: this much of the light, in linear terms


def backgrounds(src, out):
    for f in sorted(src.glob('view_*.png')):
        img = np.asarray(Image.open(f).convert('RGB'), np.float32) / 255
        h, w = img.shape[:2]
        v = vignette(w, h) ** 1.6
        lin = img ** 2.2 * BACKGROUND_LIGHT * v
        rgb = (np.clip(lin, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)
        name = f.stem[5:]
        Image.fromarray(rgb).save(out / f'{name}.png', optimize=True)
        print('background', name)


def rects(mask, w, h, bands=6, threshold=64):
    """boxes round `bands` horizontal bands of a mask, in 640 x 480 units"""
    a = np.asarray(mask) > threshold
    ys = np.nonzero(a.any(1))[0]
    cuts = np.linspace(ys[0], ys[-1] + 1, bands + 1).astype(int)
    out = []
    for off, end in zip(cuts, cuts[1:]):
        part = a[off:end]
        yy = np.nonzero(part.any(1))[0]; xx = np.nonzero(part.any(0))[0]
        if len(yy):
            x0, x1, y0, y1 = xx[0], xx[-1] + 1, yy[0] + off, yy[-1] + 1 + off
            out.append(tuple(round(v) for v in (x0 * 640 / w, y0 * 480 / h, (x1 - x0) * 640 / w, (y1 - y0) * 480 / h)))
    return out


def write_menu(path, group_rects):
    """replace the *_button items of each group by one item per rect, copies of the first"""
    text = open(path, encoding='latin-1').read()
    blocks = re.split(r'(?=itemDef \{)', text)
    for g, rs in group_rects.items():
        name = BUTTON[g]
        idx = [i for i, b in enumerate(blocks) if re.search(r'\bname\s+' + name + r'\b', b)]
        first = blocks[idx[0]]
        new = ''.join(re.sub(r'rect\s+[-\d]+\s+[-\d]+\s+[-\d]+\s+[-\d]+', 'rect %d %d %d %d' % r, first, count=1) for r in rs)
        blocks[idx[0]] = new
        for i in idx[1:]:
            blocks[i] = ''
    open(path, 'w', encoding='latin-1').write(''.join(blocks))


def overlaps(group_rects):
    items = [(g, r) for g, rs in group_rects.items() for r in rs]
    for i, (g1, a) in enumerate(items):
        for g2, b in items[i + 1:]:
            if g1 != g2:
                ox = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
                oy = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
                if ox > 0 and oy > 0:
                    print(f'overlap {g1} {a} and {g2} {b}: {ox} x {oy}')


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
    group_rects = {}
    for g, name in GLOW.items():
        m = Image.open(src / f'mask_{g}.png').getchannel('A')
        group_rects[g] = rects(m, w, h)
        print(f'{g:9s} rects {group_rects[g]}')
        m = m.resize(GLOW_SIZE, Image.BILINEAR)
        m = m.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(22))
        al = np.clip(np.asarray(m, np.float32) / 255 * 1.7, 0, 1) ** 0.8
        glow = np.zeros((GLOW_SIZE[1], GLOW_SIZE[0], 4), np.uint8)
        glow[..., :3] = GLOW_COLOUR
        glow[..., 3] = (al * 240).astype(np.uint8)
        Image.fromarray(glow).save(out / f'{name}.png', optimize=True)
    overlaps(group_rects)
    backgrounds(src, out)
    if '--menu' in sys.argv:
        write_menu(sys.argv[sys.argv.index('--menu') + 1], group_rects)


if __name__ == '__main__':
    main()
