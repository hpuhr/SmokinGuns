"""Flat pictures of the menus, drawn with Pillow in the style of the rendered table.

    ui_flat.py OUTDIR PHOTO [BGDIR]

Writes into OUTDIR (ui/wq3_assets of a package):
  photo.png     the demo menu's picture: a cabinet photograph of PHOTO (a map view from tools/render_views.py),
                turned a little, with a soft shadow, on a transparent background of the aspect of its rect
                in ui/demo.menu (230 x 180 of 640 x 480) on a 16:9 screen
and into BGDIR (ui/bg), when given:
  photo.png     the loading screen's mount for the map's levelshot (cg_info.cpp: the mount at 80 75 480 x 360,
                the levelshot at 100 90 440 x 330): cream card stock with a gilt line round the picture's window
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import printed  # noqa: E402


def lit(card, seed):
    """the light of the table's lamp: brighter top right, a little darker bottom left"""
    a = np.asarray(card.convert('RGB'), np.float32)
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    g = 0.86 + 0.20 * (xx / w) * 0.6 + 0.20 * (1 - yy / h) * 0.4
    return Image.fromarray(np.clip(a * g[..., None], 0, 255).astype(np.uint8))


def demo_photo(photo, out, turn=-2.5):
    W = 1840
    H = round(W / ((230 / 640 * 16) / (180 / 480 * 9)))
    card = lit(printed.cabinet(photo, seed=9), 9).convert('RGBA')
    s = min(W * 0.90 / card.width, H * 0.86 / card.height)
    card = card.resize((round(card.width * s), round(card.height * s)), Image.LANCZOS)
    card = card.rotate(turn, Image.BICUBIC, expand=True)
    canvas = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    x, y = (W - card.width) // 2, (H - card.height) // 2
    shadow = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    sa = Image.new('L', (W, H), 0)
    sa.paste(card.getchannel('A').point(lambda v: v * 0.6), (x + 14, y + 22))
    shadow.putalpha(sa.filter(ImageFilter.GaussianBlur(16)))
    canvas.alpha_composite(shadow)
    canvas.alpha_composite(card, (x, y))
    canvas.save(out / 'photo.png', optimize=True)


def loading_mount(out):
    W, H = 1920, 1080                                      # 480 x 360 on a 16:9 screen
    base = printed.paper(W, H, 21, stain=0.10)
    img = Image.fromarray(base.clip(0, 255).astype(np.uint8))
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = W * 20 / 480, H * 15 / 360, W * 460 / 480, H * 345 / 360   # the levelshot's window
    gold = (176, 138, 70)
    d.rectangle((x0 - 14, y0 - 12, x1 + 14, y1 + 12), outline=gold, width=4)
    d.rectangle((x0 - 24, y0 - 20, x1 + 24, y1 + 20), outline=gold, width=2)
    # a little darker towards the edges, as handled card is
    a = np.asarray(img, np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    e = np.minimum(np.minimum(xx, W - 1 - xx) / 60, np.minimum(yy, H - 1 - yy) / 60).clip(0, 1)
    a *= (0.80 + 0.20 * e)[..., None]
    img = Image.fromarray(a.clip(0, 255).astype(np.uint8)).convert('RGBA')
    img.putalpha(printed.rounded_mask(W, H, 18))
    img.save(out / 'photo.png', optimize=True)


def main():
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    demo_photo(sys.argv[2], out)
    if len(sys.argv) > 3:
        bg = Path(sys.argv[3]); bg.mkdir(parents=True, exist_ok=True)
        loading_mount(bg)


if __name__ == '__main__':
    main()
