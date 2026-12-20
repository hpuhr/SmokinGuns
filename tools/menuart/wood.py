"""The tabletop of the main menu: old flat-sawn planks running left to right, drawn in numpy.

    wood.py OUTDIR [--width PX]

Writes table_d.png (colour), table_r.png (roughness) and table_h.png (16-bit height: grooves, grain, dents)
for a top of SIZE_X x SIZE_Y metres.
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image

SIZE_X, SIZE_Y = 1.6, 1.2                  # metres
PLANK = (0.150, 0.205)                      # plank widths, metres


def noise(shape, cells, rng, octaves=4, stretch=(1, 1)):
    """smooth value noise in -1..1: random grids of `cells` (along y, x), resized up, summed over octaves.
    stretch makes the noise longer along an axis (y, x)."""
    h, w = shape
    out = np.zeros(shape, np.float32)
    amp, tot = 1.0, 0.0
    cy, cx = cells
    for _ in range(octaves):
        gy, gx = max(2, int(cy / stretch[0])), max(2, int(cx / stretch[1]))
        g = rng.random((gy, gx)).astype(np.float32)
        im = Image.fromarray(g, mode='F').resize((w, h), Image.BICUBIC)
        out += amp * (np.asarray(im) * 2 - 1)
        tot += amp
        amp *= 0.5; cy *= 2; cx *= 2
    return out / tot


def main():
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    W = int(sys.argv[sys.argv.index('--width') + 1]) if '--width' in sys.argv else 8192
    H = int(W * SIZE_Y / SIZE_X)
    px = W / SIZE_X                                         # pixels per metre
    rng = np.random.default_rng(1874)
    y = (np.arange(H, dtype=np.float32) / px)[:, None]      # metres, down the picture
    x = (np.arange(W, dtype=np.float32) / px)[None, :]

    # plank edges
    edges = [0.0]
    while edges[-1] < SIZE_Y + 0.3:
        edges.append(edges[-1] + rng.uniform(*PLANK))
    edges = np.array(edges) - 0.07
    idx = np.searchsorted(edges, y[:, 0], side='right') - 1
    y0, y1 = edges[idx][:, None], edges[idx + 1][:, None]
    v = (y - y0) / (y1 - y0)                               # 0..1 across the plank
    n_pl = len(edges)
    pr = rng.random((n_pl, 6)).astype(np.float32)          # per plank: hue, ring centre, depth, ...

    # a butt joint in some planks
    joint = np.full((n_pl,), -1.0, np.float32)
    for i in range(n_pl):
        if pr[i, 4] < 0.45:
            joint[i] = rng.uniform(0.25, SIZE_X - 0.25)
    jx = joint[idx][:, None]
    seg = np.where((jx > 0) & (x > jx), 1, 0).astype(np.float32)   # 0/1: which board of a joined plank
    segseed = pr[idx, 5][:, None] + seg * 0.37

    # knots: the rings bulge round them
    knots = []
    kwarp = np.zeros((H, W), np.float32)
    for _ in range(7):
        kx, ky = rng.uniform(0, SIZE_X), rng.uniform(0, SIZE_Y)
        sx, sy = rng.uniform(0.025, 0.06), rng.uniform(0.008, 0.016)
        r0 = rng.uniform(0.004, 0.008)
        knots.append((kx, ky, r0 * 1.5, r0))
        x0, x1 = int(max(0, (kx - 4 * sx) * px)), int(min(W, (kx + 4 * sx) * px))
        yy0, yy1 = int(max(0, (ky - 4 * sy) * px)), int(min(H, (ky + 4 * sy) * px))
        gy, gx = np.mgrid[yy0:yy1, x0:x1].astype(np.float32) / px
        kwarp[yy0:yy1, x0:x1] += np.sign(gy - ky) * sy * 0.9 * np.exp(-((gx - kx) / sx) ** 2 - ((gy - ky) / (sy * 2)) ** 2)

    # flat-sawn grain: growth rings of a log cut off-centre give long arches ("cathedrals")
    warp = noise((H, W), (6, 3), rng, 4) * 0.010 + noise((H, W), (30, 5), rng, 3) * 0.003 + kwarp
    centre = y0 + (0.15 + 0.7 * pr[idx, 1][:, None]) * (y1 - y0) + 0.03 * np.sin(x * (1.5 + 3 * segseed) + segseed * 9)
    depth = 0.004 + 0.025 * pr[idx, 2][:, None]
    ax = (x - (0.2 + 1.2 * segseed)) * (0.05 + 0.08 * segseed)
    r = np.sqrt((y - centre + warp) ** 2 + (depth + ax ** 2) ** 2)
    # uneven rings: the spacing changes from year to year
    r = r + 0.0009 * np.sin(r * 2100 + segseed * 5) + 0.0006 * np.sin(r * 5300 + segseed * 11)
    ring = 1.0 / (0.0030 + 0.0016 * segseed)                 # rings per metre
    t = (r * ring) % 1.0
    lw = 0.22 + 0.12 * noise((H, W), (8, 20), rng, 2)        # latewood share of a ring
    late = np.clip((t - (1 - lw)) / 0.06, 0, 1) * np.clip((1.0 - t) / 0.04, 0, 1)
    late = late.astype(np.float32)
    del r, t, warp, lw

    # fibres and pores: fine streaks along x
    fib = noise((H, W), (H / 2.5, 14), rng, 1) * 0.5 + noise((H, W), (H / 1.2, 40), rng, 1) * 0.5
    pores = np.clip(noise((H, W), (H / 1.5, 90), rng, 1) * 3 - 1.6, 0, 1)
    # weathering: soft blotches, darker dirt near the grooves and in the latewood, lighter wear in the
    # middle of the planks where hands and glasses go
    blot = noise((H, W), (5, 7), rng, 5)
    stain = np.clip(noise((H, W), (4, 5), rng, 4) * 2.2 - 0.6, 0, 1)
    grv = np.minimum(v, 1 - v) * (y1 - y0)                # metres from the plank edge
    groove = np.clip(1 - grv / 0.0035, 0, 1) ** 1.5       # 0..1 inside the round-over
    gap = (grv < 0.0012).astype(np.float32)                # the open gap between planks
    jd = np.abs(x - jx)
    jgap = ((jx > 0) & (jd < 0.0012)).astype(np.float32)
    jround = np.where(jx > 0, np.clip(1 - jd / 0.003, 0, 1), 0) ** 1.5
    wear = np.clip(1 - np.abs(v - 0.5) * 2.2, 0, 1) * np.clip(noise((H, W), (3, 4), rng, 3) + 0.3, 0, 1)

    # colour (linear): dark old pine, each plank a little different
    hue = (pr[idx, 0][:, None] - 0.5)
    lum = 1.0 + 0.45 * hue + 0.22 * blot + 0.12 * (segseed - 0.5) + 0.06 * fib + 0.25 * wear
    lum = lum * (1 - 0.42 * late) * (1 - 0.12 * pores) * (1 - 0.35 * stain)
    base = np.array([0.150, 0.080, 0.038], np.float32)
    c = np.empty((H, W, 3), np.float32)
    for k in range(3):
        c[..., k] = base[k] * lum
    c[..., 0] *= 1 + 0.15 * hue
    c[..., 2] *= 1 - 0.2 * hue + 0.25 * stain           # old water stains turn grey
    # knots: a dark core with a ring
    for kx, ky, sx, sy in knots:
        x0, x1 = int(max(0, (kx - 3 * sx) * px)), int(min(W, (kx + 3 * sx) * px))
        yy0, yy1 = int(max(0, (ky - 3 * sy) * px)), int(min(H, (ky + 3 * sy) * px))
        gy, gx = np.mgrid[yy0:yy1, x0:x1].astype(np.float32) / px
        dd = np.sqrt(((gx - kx) / sx) ** 2 + ((gy - ky) / sy) ** 2)
        k = np.clip((1.0 - dd) * 5, 0, 1) * 0.55 + 0.35 * np.exp(-((dd - 1.08) / 0.07) ** 2)
        c[yy0:yy1, x0:x1] *= (1 - np.clip(k, 0, 0.8))[..., None]
    dirt = np.clip(groove + jround, 0, 1)
    c *= (1 - 0.5 * dirt)[..., None]
    c *= (1 - 0.88 * np.maximum(gap, jgap))[..., None]

    # dents and scratches
    h = np.zeros((H, W), np.float32)
    for _ in range(900):                                   # dents
        cx, cy = rng.integers(0, W), rng.integers(0, H)
        rr = rng.uniform(1.5, 7) * px / 1000
        x0, x1, yy0, yy1 = int(max(0, cx - 3 * rr)), int(min(W, cx + 3 * rr + 1)), int(max(0, cy - 3 * rr)), int(min(H, cy + 3 * rr + 1))
        gy, gx = np.mgrid[yy0:yy1, x0:x1]
        h[yy0:yy1, x0:x1] -= rng.uniform(0.2, 1) * np.exp(-((gx - cx) ** 2 + (gy - cy) ** 2) / (2 * rr * rr))
    for _ in range(260):                                   # scratches, mostly along the grain
        L = rng.uniform(0.01, 0.12) * px
        a = rng.normal(0, 0.5)
        cx, cy = rng.uniform(0, W), rng.uniform(0, H)
        n = int(L)
        xs = (cx + np.arange(n) * np.cos(a)).astype(int); ys = (cy + np.arange(n) * np.sin(a)).astype(int)
        ok = (xs >= 0) & (xs < W) & (ys >= 0) & (ys < H)
        d = rng.uniform(0.3, 0.9)
        h[ys[ok], xs[ok]] -= d
        c[ys[ok], xs[ok]] *= 1.08                          # fresh wood shows lighter in a scratch
    # rings of glasses
    for _ in range(4):
        cx, cy = rng.uniform(0.1, SIZE_X - 0.1) * px, rng.uniform(0.1, SIZE_Y - 0.1) * px
        R = rng.uniform(0.032, 0.040) * px
        x0, x1, yy0, yy1 = int(max(0, cx - R * 1.2)), int(min(W, cx + R * 1.2)), int(max(0, cy - R * 1.2)), int(min(H, cy + R * 1.2))
        gy, gx = np.mgrid[yy0:yy1, x0:x1]
        dd = np.sqrt((gx - cx) ** 2 + (gy - cy) ** 2)
        ang = np.arctan2(gy - cy, gx - cx)
        strength = 0.5 + 0.5 * np.sin(ang * rng.integers(1, 3) + rng.uniform(0, 6))
        mark = np.exp(-((dd - R) / (0.0015 * px)) ** 2) * strength * rng.uniform(0.25, 0.5)
        c[yy0:yy1, x0:x1] *= (1 - mark)[..., None]

    h += -3.0 * groove - 6.0 * np.maximum(gap, jgap) - 2.0 * jround + 0.25 * fib - 0.2 * pores - 0.6 * late + 0.6 * blot
    rough = np.clip(0.6 + 0.12 * blot + 0.1 * late - 0.08 * fib + 0.2 * dirt - 0.2 * wear + 0.1 * stain, 0.3, 0.95)

    Image.fromarray((np.clip(c, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)).save(out / 'table_d.png')
    Image.fromarray((rough * 255).astype(np.uint8)).save(out / 'table_r.png')
    hn = (h - h.min()) / (h.max() - h.min())
    Image.fromarray((hn * 65535).astype(np.uint16)).save(out / 'table_h.png')
    print('table', W, H, 'planks', n_pl)


if __name__ == '__main__':
    main()
