"""Contact sheets: sheet.py OUT.png TILE COLS file... [-- file...]

Each '--' starts a new block (e.g. 1.1 frames, then HD frames). RGBA images
are shown over a mid-grey checker so alpha is visible.
"""
import sys

import numpy as np
from PIL import Image, ImageDraw


def load(path, tile):
    im = Image.open(path)
    if im.mode in ('I;16', 'I;16B', 'I'):
        im = im.point(lambda v: v / 256).convert('L')
    if im.mode == 'RGBA':
        w, h = im.size
        yy, xx = np.mgrid[0:h, 0:w]
        chk = np.where(((yy // 16) + (xx // 16)) % 2, 96, 72).astype(np.uint8)
        bg = Image.fromarray(np.dstack([chk] * 3))
        bg.paste(im, (0, 0), im)
        im = bg
    im = im.convert('RGB')
    w, h = im.size
    s = tile / max(w, h)
    return im.resize((max(1, round(w * s)), max(1, round(h * s))), Image.LANCZOS)


def main():
    out, tile, cols = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    blocks, cur = [], []
    for a in sys.argv[4:]:
        if a == '--':
            blocks.append(cur)
            cur = []
        else:
            cur.append(a)
    blocks.append(cur)
    pad = 4
    rows = sum((len(b) + cols - 1) // cols for b in blocks)
    W = cols * (tile + pad) + pad
    H = rows * (tile + pad + 12) + pad + 8 * len(blocks)
    sheet = Image.new('RGB', (W, H), (40, 40, 40))
    dr = ImageDraw.Draw(sheet)
    y = pad
    for b in blocks:
        for i, p in enumerate(b):
            if i and i % cols == 0:
                y += tile + pad + 12
            x = pad + (i % cols) * (tile + pad)
            im = load(p, tile)
            sheet.paste(im, (x + (tile - im.size[0]) // 2, y + (tile - im.size[1]) // 2))
            dr.text((x + 2, y + tile + 1), p.rsplit('/', 1)[-1][:22], fill=(170, 170, 170))
        y += tile + pad + 12 + 8
    sheet.save(out)


if __name__ == '__main__':
    main()
