"""Printed paper for the main menu's table: playing cards, a card back, the gun-oil label and the mount of a
cabinet photograph. Plain Python with Pillow and numpy; every picture is drawn here, from shapes and fonts.

    printed.py OUTDIR [PHOTO...]

Each PHOTO is a view of a map (tools/render_views.py); it becomes a sepia print on a mount (photo.png,
photo2.png, ...).
"""
import math
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

SERIF = '/usr/share/fonts/truetype/msttcorefonts/Times_New_Roman.ttf'
SERIF_B = '/usr/share/fonts/truetype/msttcorefonts/Times_New_Roman_Bold.ttf'
GARA = '/usr/share/fonts/truetype/ebgaramond/EBGaramond12-Regular.ttf'
GARA_B = '/usr/share/fonts/truetype/ebgaramond/EBGaramond12-Bold.ttf'
for f in (SERIF_B, GARA, GARA_B):
    if not Path(f).exists():
        raise SystemExit(f'missing font {f}')

SS = 3                                   # supersampling of the vector drawing
CARD_W, CARD_H = 1000, 1400              # 63.5 x 88.9 mm, about 400 dpi
PAPER = (236, 226, 200)                  # aged card stock
INK_BLACK = (24, 22, 20)
INK_RED = (168, 28, 30)


def rng(seed):
    return np.random.default_rng(seed)


# --- suit shapes: polygons in a unit box (x right, y down), centre (0, 0), about 1 high ---

def heart(n=200):
    t = np.linspace(0, 2 * math.pi, n)
    x = 16 * np.sin(t) ** 3
    y = -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))
    x, y = x / 33, (y + 2.5) / 30
    return [np.c_[x, y]]


def spade(n=200):
    (h,) = heart(n)
    body = np.c_[h[:, 0] * 1.0, -h[:, 1] * 1.0 - 0.1]
    stem = np.array([[0, 0.05], [0.07, 0.38], [0.22, 0.5], [-0.22, 0.5], [-0.07, 0.38]])
    return [body, stem]


def club(n=120):
    t = np.linspace(0, 2 * math.pi, n)
    r = 0.215
    lobes = [np.c_[cx + r * np.cos(t), cy + r * np.sin(t)] for cx, cy in ((0, -0.27), (-0.25, 0.08), (0.25, 0.08))]
    centre = np.array([[0, -0.2], [0.2, 0.1], [-0.2, 0.1]])
    stem = np.array([[0, 0.05], [0.07, 0.36], [0.22, 0.5], [-0.22, 0.5], [-0.07, 0.36]])
    return lobes + [centre, stem]


def diamond():
    t = np.linspace(0, 1, 30)
    pts = []
    for (ax, ay), (bx, by) in (((0, -0.5), (0.36, 0)), ((0.36, 0), (0, 0.5)), ((0, 0.5), (-0.36, 0)), ((-0.36, 0), (0, -0.5))):
        mx, my = (ax + bx) / 2 * 0.86, (ay + by) / 2 * 0.86          # slightly concave sides
        pts.append(np.c_[(1 - t) ** 2 * ax + 2 * t * (1 - t) * mx + t ** 2 * bx,
                         (1 - t) ** 2 * ay + 2 * t * (1 - t) * my + t ** 2 * by])
    return [np.concatenate(pts)]


SUITS = {'S': (spade, INK_BLACK), 'C': (club, INK_BLACK), 'H': (heart, INK_RED), 'D': (diamond, INK_RED)}


def draw_shape(d, polys, cx, cy, size, fill, flip=False):
    for p in polys:
        q = p.copy()
        if flip:
            q = -q
        d.polygon([(cx + x * size, cy + y * size) for x, y in q], fill=fill)


def paper(w, h, seed, base=PAPER, stain=0.06):
    """card stock: base colour, a fine fibre noise and faint stains"""
    r = rng(seed)
    a = np.ones((h, w, 3)) * np.array(base, float)
    fine = r.normal(0, 1, (h // 2 + 1, w // 2 + 1))
    fine = np.asarray(Image.fromarray(((fine * 20) + 128).clip(0, 255).astype(np.uint8)).resize((w, h), Image.BILINEAR), float) - 128
    a += fine[..., None] * 0.18
    blot = np.asarray(Image.fromarray((r.random((8, 6)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), float) / 255
    a *= (1 - stain * blot)[..., None] * np.array([1.0, 0.985, 0.95])
    return a


def finish(img_ss, base, w, h, seed, wear=0.12):
    """ink drawn at SS times the size onto the paper base; the ink soaks in a little and wears off a bit"""
    ink = img_ss.resize((w, h), Image.LANCZOS)
    a = np.asarray(ink.convert('RGBA'), float)
    alpha = a[..., 3:4] / 255
    r = rng(seed + 7)
    worn = np.asarray(Image.fromarray((r.random((h // 3, w // 3)) * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR), float)[..., None] / 255
    alpha = alpha * (1 - wear * worn)
    out = base * (1 - alpha) + a[..., :3] * alpha
    return Image.fromarray(out.clip(0, 255).astype(np.uint8))


def rounded_mask(w, h, radius):
    m = Image.new('L', (w * SS, h * SS), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), radius * SS, fill=255)
    return m.resize((w, h), Image.LANCZOS)


# --- the cards ---

PIP_LAYOUT = {   # pip centres in a 0..1 box of the card's middle field, (x, y, upside down)
    8: [(0, 0, 0), (1, 0, 0), (0.5, 0.25, 0), (0, 0.5, 0), (1, 0.5, 0), (0.5, 0.75, 1), (0, 1, 1), (1, 1, 1)],
}


def card_face(rank, suit, seed):
    shape, colour = SUITS[suit]
    W, H = CARD_W * SS, CARD_H * SS
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    polys = shape()
    # the corner indices, as on the "squeezers" of the 1870s
    f = ImageFont.truetype(GARA_B, int(150 * SS))
    for flip in (False, True):
        layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        dl = ImageDraw.Draw(layer)
        x0, y0 = 46 * SS, 34 * SS
        dl.text((x0 + 40 * SS, y0), rank, font=f, fill=colour, anchor='ma')
        draw_shape(dl, polys, x0 + 40 * SS, y0 + 215 * SS, 70 * SS, colour)
        if flip:
            layer = layer.rotate(180)
        img.alpha_composite(layer)
    if rank == 'A':
        if suit == 'S':                                  # the ornate ace of spades
            c = (W / 2, H / 2)
            for rr, wd in ((300, 10), (282, 4)):
                d.ellipse((c[0] - rr * SS, c[1] - rr * SS * 1.25, c[0] + rr * SS, c[1] + rr * SS * 1.25),
                          outline=colour, width=wd * SS)
            # a laurel of small leaves round the spade
            for i in range(40):
                a = 2 * math.pi * i / 40
                px, py = c[0] + 255 * SS * math.cos(a), c[1] + 318 * SS * math.sin(a)
                lw, lh = 16 * SS, 34 * SS
                leaf = Image.new('RGBA', (lw * 2, lh * 2), (0, 0, 0, 0))
                ImageDraw.Draw(leaf).ellipse((lw // 2, 0, lw * 3 // 2, lh * 2), fill=colour)
                leaf = leaf.rotate(-math.degrees(a), expand=True)
                img.alpha_composite(leaf, (int(px - leaf.width / 2), int(py - leaf.height / 2)))
            draw_shape(d, polys, c[0], c[1] + 10 * SS, 400 * SS, colour)
            # a white line inside the big spade
            inner = Image.new('L', (W, H), 0)
            draw_shape(ImageDraw.Draw(inner), polys, c[0], c[1] + 10 * SS, 400 * SS, 255)
            inner2 = Image.new('L', (W, H), 0)
            draw_shape(ImageDraw.Draw(inner2), polys, c[0], c[1] + 10 * SS, 352 * SS, 255)
            ring = np.asarray(inner2, float) - np.asarray(inner2.filter(ImageFilter.MinFilter(9)), float)
            line = Image.fromarray(ring.clip(0, 255).astype(np.uint8))
            img.paste((*PAPER, 255), mask=line)
            fs = ImageFont.truetype(GARA, int(34 * SS))
            d.text((W / 2, c[1] + 452 * SS), 'FRONTIER  ·  No. 3', font=fs, fill=colour, anchor='mm')
        else:
            draw_shape(d, polys, W / 2, H / 2, 230 * SS, colour)
    else:
        n = int(rank)
        fx0, fx1, fy0, fy1 = 300 * SS, 700 * SS, 230 * SS, 1170 * SS
        for x, y, fl in PIP_LAYOUT[n]:
            draw_shape(d, polys, fx0 + x * (fx1 - fx0), fy0 + y * (fy1 - fy0), 175 * SS, colour, flip=bool(fl))
    base = paper(CARD_W, CARD_H, seed)
    return finish(img, base, CARD_W, CARD_H, seed)


def card_back(seed):
    """a back of the period: a fine lattice of small rosettes in one ink, a plain margin"""
    W, H = CARD_W * SS, CARD_H * SS
    ink = (40, 58, 98)
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = 70 * SS
    d.rounded_rectangle((m, m, W - m, H - m), 36 * SS, fill=ink)
    step = 56 * SS
    for j in range(int((H - 2 * m) / (step * 0.866)) + 2):
        for i in range(int((W - 2 * m) / step) + 2):
            cx = m + i * step + (step / 2 if j % 2 else 0)
            cy = m + j * step * 0.866
            if not (m + 12 * SS < cx < W - m - 12 * SS and m + 12 * SS < cy < H - m - 12 * SS):
                continue
            for k in range(6):
                a = k * math.pi / 3
                px, py = cx + 13 * SS * math.cos(a), cy + 13 * SS * math.sin(a)
                d.ellipse((px - 7 * SS, py - 7 * SS, px + 7 * SS, py + 7 * SS), fill=(*PAPER, 255))
            d.ellipse((cx - 5 * SS, cy - 5 * SS, cx + 5 * SS, cy + 5 * SS), fill=(*PAPER, 255))
    d.rounded_rectangle((m - 14 * SS, m - 14 * SS, W - m + 14 * SS, H - m + 14 * SS), 46 * SS,
                        outline=ink, width=5 * SS)
    base = paper(CARD_W, CARD_H, seed)
    return finish(img, base, CARD_W, CARD_H, seed, wear=0.2)


def card_edge():
    return Image.new('RGB', (64, 64), (222, 210, 182))


# --- the label of the oil can: paper wrapped round the can, 2048 x 512 ---

def oil_label(seed=11):
    W, H = 2048 * 2, 560 * 2
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    red, black = (150, 36, 28), (30, 26, 22)
    d.rectangle((0, 0, W, 40), fill=black); d.rectangle((0, H - 40, W, H), fill=black)
    d.rectangle((0, 60, W, 72), fill=red); d.rectangle((0, H - 72, W, H - 60), fill=red)
    # one face of the label, centred at x = W/4 (the side the camera sees); the back has small print
    cx = W // 4
    d.text((cx, 190), 'FINEST', font=ImageFont.truetype(GARA_B, 120), fill=black, anchor='mm')
    d.text((cx, 410), 'GUN OIL', font=ImageFont.truetype(SERIF_B, 290), fill=red, anchor='mm')
    d.text((cx, 600), 'FOR RIFLES, PISTOLS & SHOT GUNS', font=ImageFont.truetype(GARA_B, 86), fill=black, anchor='mm')
    d.text((cx, 740), 'Prevents Rust  ·  Will not Gum', font=ImageFont.truetype(GARA, 78), fill=black, anchor='mm')
    d.text((cx, 880), 'PRICE 25 CENTS', font=ImageFont.truetype(GARA_B, 70), fill=black, anchor='mm')
    for side in (-1, 1):                                   # a border of the face
        x = cx + side * 820
        d.rectangle((x - 6, 110, x + 6, H - 110), fill=red)
    small = ImageFont.truetype(GARA, 56)
    lines = ['DIRECTIONS.', 'Clean the bore after firing,', 'then apply a few drops with', 'a soft rag. Wipe off the',
             'surplus and keep in a', 'dry place.']
    for i, t in enumerate(lines):
        d.text((3 * W // 4, 200 + i * 105), t, font=small, fill=black, anchor='mm')
    base = paper(W // 2, H // 2, seed, base=(226, 212, 172), stain=0.18)
    out = finish(img, base, W // 2, H // 2, seed, wear=0.25)
    return out


# --- the cabinet photograph: a sepia print on a dark mount with a gilt edge, 165 x 108 mm landscape ---

def sepia(photo, w, h, seed):
    im = ImageOps.fit(Image.open(photo).convert('RGB'), (w, h), Image.LANCZOS)
    g = np.asarray(im.convert('L'), float) / 255
    g = np.clip((g - 0.04) / 0.9, 0, 1) ** 0.9
    # the soft focus and the falloff of an old lens
    g = np.asarray(Image.fromarray((g * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)), float) / 255
    yy, xx = np.mgrid[0:h, 0:w]
    v = ((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2
    g = g * (1 - 0.35 * np.clip(v - 0.3, 0, 1))
    r = rng(seed)
    g = g + r.normal(0, 0.025, g.shape)
    dark, light = np.array([46, 28, 16]), np.array([238, 220, 186])
    a = dark + (light - dark) * np.clip(g, 0, 1)[..., None]
    return a


def cabinet(photo, seed=5):
    W, H = 2200, 1440                                  # 165 x 108 mm
    mount = np.ones((H, W, 3)) * np.array([58, 34, 30], float)
    r = rng(seed)
    mount += r.normal(0, 3, (H, W, 1))
    img = Image.fromarray(mount.clip(0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    gold = (196, 160, 92)
    d.rectangle((14, 14, W - 15, H - 15), outline=gold, width=10)
    px0, py0, px1, py1 = 120, 100, W - 120, H - 230
    pic = sepia(photo, px1 - px0, py1 - py0, seed) if photo else np.full((py1 - py0, px1 - px0, 3), 150.0)
    img.paste(Image.fromarray(pic.clip(0, 255).astype(np.uint8)), (px0, py0))
    d.rectangle((px0 - 8, py0 - 8, px1 + 8, py1 + 8), outline=gold, width=4)
    d.text((W / 2, H - 150), 'J. W. HARTLEY', font=ImageFont.truetype(GARA_B, 64), fill=gold, anchor='mm')
    d.text((W / 2, H - 80), 'Photographic Artist  ·  Silver Gulch', font=ImageFont.truetype(GARA, 46), fill=gold, anchor='mm')
    return img


def main():
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    photos = sys.argv[2:]
    for i, (rank, suit) in enumerate((('A', 'S'), ('A', 'C'), ('8', 'S'), ('8', 'C'))):
        card_face(rank, suit, 100 + i).save(out / f'card_{rank}{suit}.png')
    card_back(200).save(out / 'card_back.png')
    card_edge().save(out / 'card_edge.png')
    oil_label().save(out / 'oil_label.png')
    for i, ph in enumerate(photos or [None]):
        cabinet(ph, seed=5 + i).save(out / ('photo.png' if i == 0 else f'photo{i + 1}.png'))


if __name__ == '__main__':
    main()
