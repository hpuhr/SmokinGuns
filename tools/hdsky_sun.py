#!/usr/bin/env python3
"""Suns and moons for the HD skies: drawn into the six faces where the maps' light comes from.

The image generator left several HD skies without the sun or moon that their maps are lit by (q3map_sunExt of the
sky shader, or of a map's compile-only override). This draws it in, in linear light, per direction (so the cube's
face edges stay seamless): a disc (limb-darkened; the moon with maria), a glare around it and the glow of the sky
and the haze, the clouds near it lit more than the clear sky (forward scattering), and the disc dimmed where a cloud
covers it. tools/hdsky_horizon.py fix calls draw() after its remap, so a rebuild of the skies followed by
`hdsky_horizon.py fix --install` brings the suns back; this file alone only makes test pictures:

    tools/hdsky_sun.py test SKY... --out DIR     the installed faces with the sun drawn: 1:1 crops, band
"""
import sys
from pathlib import Path
import numpy as np

# sky -> the sun or moon. dir: (azimuth, elevation) in degrees, Q3 yaw (0 = +x, counter-clockwise) as
# q3map_sunExt gives it; r: the disc's radius (degrees); disc: its colour (linear, may exceed 1: blown out);
# glare: [(e-folding angle in degrees, strength, colour)], added in linear light; cloud_lit: how much more the
# clouds near it get of the glare than the clear sky; cover: how much a cloud over the disc dims it (0..1)
SUNS = {
    # dm_dry: clear deep-blue desert sky, high afternoon sun (sunExt 1 .7 .1, 255 35)
    "drydesertsky": {"dir": (255, 35), "r": 0.4, "disc": (30, 28, 25), "limb": 0.3,
                     "glare": [(0.6, 4.0, (1, .97, .9)), (2.0, 0.6, (1, .96, .88)), (6, 0.09, (.85, .9, 1)),
                               (20, 0.025, (.7, .82, 1))],
                     "cloud_lit": 3.0, "shield": 0.85, "cover": 0.95, "thick": 0.6, "sat_clear": 0.45, "sat_cloud": 0.12},
    # dm_station: clear sky with cirrus, the sun low in the west, late afternoon (sunExt 1 1 1, 282 16): warm, so
    # that it does not read as a moon in the map's dim light
    "bleak-outlook512": {"dir": (282, 16), "r": 0.45, "disc": (3.0, 1.9, 0.85), "limb": 0.3,
                         "glare": [(0.6, 0.9, (1, .75, .45)), (2.5, 0.6, (1, .68, .38)), (8, 0.18, (1, .72, .45)),
                                   (25, 0.05, (1, .85, .7))],
                         "cloud_lit": 2.0, "shield": 0.85, "cover": 0.95, "thick": 0.6, "sat_clear": 0.38, "sat_cloud": 0.15},
    # br_durango, dm_fort, dm_lago, dm_tillian (br_comanchecanyon is lit from overhead): deep-blue sky over red
    # rock (sunExt 1 .52 .15, 271 32): the sun 2 degrees higher, peeking out over the top of the cumulus that the
    # drawing has at 32 (under it, its glare is too weak to read as the sun)
    "redrocksky": {"dir": (271, 34.2), "r": 0.4, "disc": (30, 28, 24), "limb": 0.3,
                   "glare": [(0.6, 4.0, (1, .96, .88)), (2.0, 0.6, (1, .95, .85)), (6, 0.09, (.9, .9, .95)),
                             (20, 0.025, (.75, .82, 1))],
                   "cloud_lit": 3.0, "shield": 0.85, "cover": 0.95, "thick": 0.6, "sat_clear": 0.22, "sat_cloud": 0.04},
    # br_elpaso, br_hangemhigh, dm_hangemhigh, dm_mine (dm_train, br_train: from higher, the same azimuth): blue
    # sky with cumulus and veils of cirrus over the mountains (sunExt .95 .52 .15, 331 31)
    "rock": {"dir": (331, 31), "r": 0.4, "disc": (30, 28, 24), "limb": 0.3,
             "glare": [(0.6, 4.0, (1, .96, .88)), (2.5, 0.8, (1, .95, .85)), (8, 0.12, (.9, .9, .95)),
                       (20, 0.025, (.75, .82, 1))],
             "cloud_lit": 3.0, "shield": 0.85, "cover": 0.95, "thick": 0.6, "sat_clear": 0.24, "sat_cloud": 0.08},
    # dm_nonamecity: a storm passing at sunset, pink-lit cumulus beside a dark cloud (sunExt .87 .72 .22, 339 36):
    # the sun behind the dark cloud's edge, its light breaking out around it
    "wald": {"dir": (339, 36), "r": 0.45, "disc": (12, 8, 4), "limb": 0.4,
             "glare": [(0.6, 3.0, (1, .85, .6)), (2.5, 0.7, (1, .75, .5)), (8, 0.12, (1, .7, .5)),
                       (25, 0.03, (1, .75, .65))],
             "cloud_lit": 2.0, "shield": 0.9, "cover": 1.0, "thick": 0.8, "lum_clear": 140, "lum_cloud": 80},
    # dm_coyotebluff: dusk over a lake, a purple sky with rain veils (sunExt .5 .37 .19, 260 17): a low orange sun
    # dimmed by the haze, not blown out
    "dasky1": {"dir": (260, 17), "r": 0.6, "soft": 0.06, "disc": (1.5, 0.78, 0.3), "limb": 0.35,
               "glare": [(0.8, 0.5, (1, .45, .18)), (3, 0.4, (1, .45, .22)), (10, 0.11, (1, .45, .3)),
                         (30, 0.035, (.9, .45, .42))]},
    # br_farm, br_cobber: a dusty orange sunset haze over the desert (sunExt .7 .3 0, 270 22): the sun a soft
    # disc in the dust, the drawing's glow below it the bright haze under the sun
    "sundown": {"dir": (270, 22), "r": 0.65, "soft": 0.06, "disc": (2.2, 1.2, 0.5), "limb": 0.3,
                "glare": [(0.8, 0.8, (1, .6, .3)), (3, 0.4, (1, .55, .28)), (10, 0.1, (1, .55, .3)),
                          (30, 0.03, (1, .55, .35))]},
    # br_coyotebluff, br_ghosttown, dm_ghosttown: a clear night over dry hills (sunExt .5 .37 .3, 266.5 15; br_
    # coyotebluff .5 .42 .52): a full moon low in the west, a little warm so near the horizon, its halo lighting
    # the clouds around it
    "danight": {"dir": (266.5, 15), "r": 0.75, "moon": True, "seed": 3, "disc": (0.95, 0.88, 0.72), "limb": 0.15,
                "glare": [(0.5, 0.2, (.95, .92, .85)), (3, 0.05, (.75, .78, .9)), (10, 0.012, (.5, .55, .7))],
                "round": 1.0, "cloud_lit": 1.5, "lum_clear": 25, "lum_cloud": 70,
                "hush": [(36, 31.5, 4.0, 0.8, 90)]},
}


def lin(a):
    return (np.clip(a, 0, 255) / 255) ** 2.2


def srgb(l):
    return np.clip(l, 0, 1) ** (1 / 2.2) * 255


def unit(az, el):
    a, e = np.radians(az), np.radians(el)
    return np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])


def cloudiness(rgb, spec):
    """0 (clear sky) .. 1 (cloud) from the colour: clouds are paler (less saturated) and brighter than the sky
    around them; spec["sat_clear"], spec["sat_cloud"] the saturations of the two; or, for storm clouds, darker:
    spec["lum_clear"], spec["lum_cloud"] (mean of R, G, B, 0..255)"""
    if "lum_clear" in spec:  # storm clouds: darker than the sky
        a, b = spec["lum_clear"], spec["lum_cloud"]
        return np.clip((a - rgb.mean(-1)) / (a - b), 0, 1)
    mx = rgb.max(-1); mn = rgb.min(-1)
    sat = (mx - mn) / np.maximum(mx, 1e-3)
    a, b = spec.get("sat_clear", 0.45), spec.get("sat_cloud", 0.12)
    return np.clip((a - sat) / (a - b), 0, 1)


def moon_albedo(u, v, seed=3):
    """the moon's surface (0..1, ~0.75 mean) at disc coordinates u, v (-1..1): maria as soft dark blots, a few
    crater rays, fine grain; the same pattern for a given seed"""
    from scipy.ndimage import gaussian_filter, map_coordinates
    rng = np.random.default_rng(seed); n = 256
    big = gaussian_filter(rng.standard_normal((n, n)), 18, mode="wrap")
    mid = gaussian_filter(rng.standard_normal((n, n)), 6, mode="wrap")
    fine = gaussian_filter(rng.standard_normal((n, n)), 1.2, mode="wrap")
    big /= big.std(); mid /= mid.std(); fine /= fine.std()
    maria = smooth01((big + 0.3 * mid - 0.1) / 1.6)
    tex = 0.9 - 0.26 * maria + 0.035 * fine + 0.03 * mid
    yy, xx = np.mgrid[-1:1:n * 1j, -1:1:n * 1j]
    # the maria more on one side (as the moon's near side has them), a bright young crater with faint rays below
    tex -= 0.06 * smooth01(1 - np.hypot(xx + 0.3, yy + 0.25) / 0.8) * maria
    rr = np.hypot(xx - 0.12, yy - 0.58); ang = np.arctan2(yy - 0.58, xx - 0.12)
    tex += 0.12 * np.exp(-(rr / 0.035) ** 2) + 0.03 * np.exp(-rr / 0.35) * (0.5 + 0.5 * np.cos(9 * ang)) ** 4
    col = (u + 1) / 2 * (n - 1); row = (v + 1) / 2 * (n - 1)
    return map_coordinates(tex, [row, col], order=1, mode="nearest")


def frame(spec):
    """the sun's direction and a right, up pair across it"""
    s = unit(*spec["dir"])
    right = np.cross(s, [0, 0, 1.0]); right /= np.linalg.norm(right)
    return s, right, np.cross(right, s)


def thickness(faces, spec, sample, ppd=8.0):
    """a function d -> how deep in a cloud the directions d are (0 clear sky, ~0.5 at a cloud's edge, 1 deep in
    it): the cloudiness blurred by spec["thick"] degrees, on a gnomonic map around the sun at ppd pixels per
    degree (one picture across the cube's edges: no seams)"""
    from scipy.ndimage import gaussian_filter, map_coordinates
    s, right, upv = frame(spec)
    half = min(spec.get("reach", 60.0), 65.0); t = np.tan(np.radians(half))
    n = int(2 * t * np.degrees(1) * ppd)
    x = (np.arange(n) + 0.5) / n * 2 - 1
    X, Y = np.meshgrid(x * t, -x * t)
    d = s[None, None] + X[..., None] * right[None, None] + Y[..., None] * upv[None, None]
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    c = cloudiness(sample(faces, d.reshape(-1, 3)), spec).reshape(n, n)
    T = gaussian_filter(c, spec.get("thick", 0.6) * ppd, mode="nearest")

    def at(dd):
        z = dd @ s; z = np.where(z > 1e-3, z, 1e-3)
        col = ((dd @ right) / z / t + 1) / 2 * n - 0.5; row = (1 - (dd @ upv) / z / t) / 2 * n - 0.5
        return map_coordinates(T, [row, col], order=1, mode="nearest")
    return at


def shade(d, rgb, spec, px, thick=None, rng=None):
    """the colours rgb (N, 3, 0..255) of the sky at unit directions d (N, 3) with the sun or moon of spec drawn;
    px: degrees per pixel (the disc's antialiasing); thick: thickness() of these faces"""
    s, right, upv = frame(spec); r = spec["r"]
    th = np.degrees(np.arccos(np.clip(d @ s, -1, 1)))
    reach = spec.get("reach", 60.0)
    L = lin(rgb)
    c = cloudiness(rgb, spec)
    T = thick(d) if thick is not None else c
    core = np.zeros_like(L); add = np.zeros_like(L)
    for sig, a, col in spec["glare"]:  # the glare near the sun is the eye's (the lens'): round, not the clouds'
        (core if sig < spec.get("round", 3.0) else add)[:] += a * np.exp(-th / sig)[:, None] * np.array(col, np.float32)[None]
    # clouds: their thin edges and veils light up (forward scattering), their thick bodies hold the glare back
    shield = 1 - spec.get("shield", 0.0) * T
    add = add * ((1 + spec.get("cloud_lit", 0.0) * c * (1 - T)) * shield)[:, None] + core * shield[:, None]
    add *= smooth01((reach - th) / (0.3 * reach))[:, None]  # out by the reach, no edge
    L = L + add
    # the disc: limb darkened, antialiased edge
    edge = np.clip((r - th) / max(px, spec.get("soft", 0.0)) + 0.5, 0, 1)  # soft: a hazy sun's blurred rim
    rho = np.clip(th / r, 0, 1)
    limb = 1 - spec.get("limb", 0.5) * (1 - np.sqrt(1 - rho ** 2))
    if spec.get("moon"):
        u = (d @ right) / np.radians(r); v = -(d @ upv) / np.radians(r)
        m = edge > 0
        alb = np.ones_like(th); alb[m] = moon_albedo(u[m], v[m], spec.get("seed", 3))
        limb = limb * alb
    op = edge * (1 - spec.get("cover", 0.0) * T)  # a cloud in front hides the disc
    L = L * (1 - op)[:, None] + (op * limb)[:, None] * np.array(spec["disc"], np.float32)[None]
    new = srgb(L)
    changed = np.abs(new - rgb).max(-1) > 0.05
    rng = rng or np.random.default_rng(1)
    new[changed] += rng.uniform(-0.5, 0.5, (int(changed.sum()), 3))  # against banding of the smooth glare
    return new, changed


def smooth01(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def hush(faces, face_dirs, spots):
    """a second light the drawing has, which would compete with the drawn sun or moon, toned down: per spot
    (az, el, radius, k, knee) the part of each colour above knee (sRGB 0..255) scaled in linear light by
    1 - k*w, w a gaussian of the angle from (az, el) with sigma radius degrees"""
    if not spots:
        return faces
    out = []
    for i, f in enumerate(faces):
        d = face_dirs(i, f.shape[0]).reshape(-1, 3).astype(np.float64)
        w = np.zeros(len(d))
        for az, el, r, k, knee in spots:
            a = np.degrees(np.arccos(np.clip(d @ unit(az, el), -1, 1)))
            w = np.maximum(w, k * np.exp(-0.5 * (a / r) ** 2) * (a < 4 * r))
        if not (w > 1e-3).any():
            out.append(f); continue
        idx = np.nonzero(w > 1e-3)[0]
        v = lin(f.reshape(-1, 3)[idx]); t = lin(np.float64(spots[0][4]))
        v = np.where(v > t, t + (v - t) * (1 - w[idx, None]), v)
        g = f.reshape(-1, 3).copy(); g[idx] = srgb(v)
        out.append(g.reshape(f.shape))
    return out


def draw(name, faces, face_dirs, sample, spec=None):
    """faces (GL order, float 0..255) with the sun or moon of SUNS[name] drawn; faces it does not touch come back
    unchanged (the same object). face_dirs(i, n): unit directions of face i's pixels; sample(faces, d): colours"""
    spec = spec or SUNS.get(name)
    if spec is None:
        return faces, None
    faces = hush(faces, face_dirs, spec.get("hush", ()))
    s = frame(spec)[0]; reach = spec.get("reach", 60.0)
    thick = thickness(faces, spec, sample)
    out = []; info = {}; rng = np.random.default_rng(1)
    for i, f in enumerate(faces):
        n = f.shape[0]
        d = face_dirs(i, n).astype(np.float32)
        near = (d @ s.astype(np.float32)) > np.cos(np.radians(reach))
        if not near.any():
            out.append(f); continue
        idx = np.nonzero(near.ravel())[0]
        new, changed = shade(d.reshape(-1, 3)[idx].astype(np.float64), f.reshape(-1, 3)[idx], spec, 90.0 / n,
                             thick, rng)
        g = f.reshape(-1, 3).copy(); g[idx] = new
        out.append(g.reshape(f.shape)); info[i] = int(changed.sum())
    return out, info


def view(faces, spec, az, el, n=900, ppd=None, sample=None, view_dirs=None, thick=None):
    """a pinhole view (n x n) at the faces' own resolution (ppd: pixels per degree at its middle) looking at az, el,
    before and after the sun is drawn"""
    ppd = ppd or faces[0].shape[0] / 90
    fov = 2 * np.degrees(np.arctan(n / 2 / ppd / np.degrees(1)))
    d = view_dirs(az, el, n, fov).reshape(-1, 3)
    rgb = sample(faces, d)
    new, _ = shade(d, rgb, spec, 1 / ppd, thick)
    return rgb.reshape(n, n, 3), new.reshape(n, n, 3)


def main():
    import argparse
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import hdsky_horizon as h
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("test"); p.add_argument("names", nargs="+"); p.add_argument("--out", required=True)
    p.add_argument("--src", help="faces to start from: a .npy of the six GL faces (default: the installed ones)")
    a = ap.parse_args()
    for name in a.names:
        out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
        faces = (list(np.load(a.src).astype(np.float32)) if a.src else h.load_files(h.hd_paths(name)))
        spec = SUNS[name]; az, el = spec["dir"]
        th = thickness(faces, spec, h.sample)
        b, n1 = view(faces, spec, az, el, 900, sample=h.sample, view_dirs=h.view_dirs, thick=th)
        h.save(np.concatenate([b, np.full((900, 8, 3), 255.0), n1], 1), out / f"{name}_1to1.png")
        b, n4 = view(faces, spec, az, max(el - 15, 10), 960, ppd=960 / 90, sample=h.sample, view_dirs=h.view_dirs,
                     thick=th)
        h.save(np.concatenate([b, np.full((960, 8, 3), 255.0), n4], 1), out / f"{name}_game.png")
        print(out / f"{name}_1to1.png")


if __name__ == "__main__":
    main()
