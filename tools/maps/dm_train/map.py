"""dm_train ("Santa fe Express by L3th4l"): the steps tools/maps/build.py runs for this map, and the recipe
br_train shares (br_train/map.py loads this file and changes only what differs).

A train running through a canyon: a locomotive with its tender, passenger coaches, a bank car, flat and box
cars, on a track that never ends. The train stands still; the cracked earth, the ballast and the rails scroll
under it (tcMod scroll), and the canyon's walls, its boulders, a tunnel and a station pass by as func_trains.
All that moves stays as 1.1 has it: the scrolling ground and track, the func_trains with their brushes and
keys, the doors, the turning wheels (func_rotating, tcMod rotate) and the breakable windows.
The train's opaque brushwork becomes bevelled models with weathered roofs; the bands the crates' and the box
cars' textures paint (iron-bound rails, posts) stand out as boards. The coaches' furnishings were
func_static entities (a far-clip key, which only spared old hardware the drawing); their brushes join the
world, so they become models with the rest of the train. Brushes a model replaces stay as unseen collision.
The ground stays flat and scrolls as before, now blended with sand and patches (all stages at 1.1's speed);
the canyon's walls get rock faces that ride on their func_trains.
The author stays credited in the map's message.
"""
import json, os, re, shutil, subprocess, sys

import numpy as np

from pathlib import Path

NAME = "dm_train"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
sys.path.insert(0, str(TOOLS))

BPY = os.environ.get("BPY_PYTHON", str(Path.home() / "tools/stunts_remaster/env/bin/python"))
SG11 = Path(os.environ.get("SG11", "/usr/games/smokinguns"))
PAKS = [str(SG11 / "smokinguns/sg_pak0.pk3")]
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "Santa fe Express by L3th4l -  Original concept by Lt. frag"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
# the counts edit() expects (br_train/map.py has its own)
COUNTS = {"statics": 6, "static_blocks": (835, 845), "brushes": (1300, 1500)}

# the roofs (up faces of the coaches and the bank car): rusty1 on top, rustybarrel1 on the curved edges
ROOFS = ["sg_metal/metal_rusty1", "sg_metal/metal_rustybarrel1"]
WEATHERED = {k: "sg_metal/sgmaps_train_" + k.split("_")[-1] for k in ROOFS}

BUILDINGS = {
    "bevel_min_edge": 8, "fast_occlusion": True, "position_seed": True,
    "skip_shaders": [],
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117},
    "window": r"^$", "door": r"^$",
    "wall": r"^$", "not_wall": r"^$",
    # the bands the textures paint, raised: the iron-bound rails of the banded crates, the box cars' posts and
    # top rail (measured on the textures, in tile units)
    "bands": {"sg_wood1/wood_cratec": {"t": [[0.197, 0.305], [0.697, 0.805]], "depth": 0.04},
              "sg_wood1/wood_cratelong": {"t": [[0.178, 0.245], [0.772, 0.842]], "depth": 0.04},
              "sg_wood3/wood_train1a": {"s": [[0.004, 0.044], [0.52, 0.56]], "t": [[0.004, 0.042]], "depth": 0.02,
                                        "min_face": 24}},
    "weather": {"shaders": WEATHERED, "min_up": 0.5,
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3},
}


def weathered_shader(name, image):
    """the roof, darkened by the vertex alpha of the weathered patches (Daemon ignores alphaGen vertex next to
    rgbGen const, so no tinted copy)"""
    return f"""
textures/{name}
{{
	qer_editorimage textures/{image}.jpg
	{{
		diffuseMap textures/{image}
	}}
	{{
		map $whiteimage
		blendFunc GL_ZERO GL_ONE_MINUS_SRC_ALPHA
		alphaGen vertex
	}}
}}
"""


GAME_SHADERS = "// tools/maps/dm_train/map.py: shaders of the rebuilt dm_train and br_train\n" + \
    "".join(weathered_shader(WEATHERED[k], k) for k in ROOFS)

# 1.1's light came from rocksky2's sun (from yaw -30, 70 up, slightly blue), but weaker: relit with the shipped
# intensity 90, the sunlit facings (up, south, east) came out 1.4 times 1.1's. A compile-only copy of the sky
# shader (WORK/base/smokinguns/scripts, never shipped) with 1.1's strength
SKY = "sg_sky/rocksky2"
SKY_SUN = 60
# the floor of the light: 1.1's lightmaps never fall below 3 (its worldspawn's "ambient" "3"); the relight's went
# down to 1-2 in nooks (0.5% of the luxels; ~/tmp/sgmaps/floor/floorstat.py). A _minlight of 1.1's floor (both maps)
MINLIGHT = 3
# compile-only (loaded before the pk3's shaders, never packaged): the coaches' lamps (sg_sfx/train_ywhite, 10000)
# lit the walls near them at 0.74-0.81 of 1.1's light (128-unit cells; ~/tmp/sgmaps/floor/halo.py). 15000: those
# cells 0.94-0.98, a few up to 1.3, facings 0.89-1.01 (both maps); the floors under them stay 0.56-0.75 (open)
LIGHT_COMPILE = """textures/sg_sfx/train_ywhite
{
	qer_editorimage textures/sg_sfx/train_ywhite.tga
	q3map_lightimage textures/sg_sfx/train_ywhite.tga
	light 1
	surfaceparm nomarks
	surfaceparm nolightmap
      //q3map_backSplash -1 0
      //q3map_lightsubdivide 128
	q3map_surfacelight 15000

	{
		map textures/sg_sfx/train_ywhite.tga
		blendFunc GL_ONE GL_ONE
	}
}
"""
SKY_COMPILE = f"""textures/{SKY}
{{
	skyparms env/rock 256 -
	q3map_sunExt 1.00 0.949 0.977 {SKY_SUN} -30 70 3 16
	q3map_lightmapFilterRadius 0 8
	q3map_skyLight 100 3
	surfaceparm sky
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm nodlight
	qer_editorimage env/rock_ft.tga
	{{
		map env/train/skies/dragonclouds.tga
		blendFunc GL_ONE GL_ONE
		tcMod scale 3 3
		tcMod scroll 0.01 0.02
	}}
}}
"""

# the track: one quad of alpha-tested rails and sleepers 1 unit over the ballast, both scrolling. 1.1's
# wood_rails has no surfaceparm trans, so today's q3map2 lets the quad cast a solid shadow: the ballast under it
# came out black between the sleepers, where 1.1's lightmap shows it lit. A compile-only copy with trans (no
# alphashadow: a sleeper's shadow would stand still while the sleepers scroll) casts none
RAILS_COMPILE = """textures/sg_wood1/wood_rails
{
	surfaceparm nomarks
	surfaceparm noimpact
	surfaceparm trans
	cull none
	nopicmip
	surfaceparm nolightmap
	{
		map textures/sg_wood1/wood_rails.tga
		blendFunc GL_ONE GL_ZERO
		alphaFunc GE128
		depthWrite
		tcMod scroll 0 -6
	}
}
"""

# the ground: 1.1's scrolling cracked earth (sand_scroll, one quad) becomes models on its top, flat as before
# (bumps would stand still while the texture slides). The texture scrolls along x, so what varies across the
# track (y) can live in the vertex alpha, and what varies along it must scroll with the texture: three stages,
# all at 1.1's speed (4.65 tiles of 128 units a second, about the 600 units a second of the passing func_trains).
# The cracked earth at 1.1's scale; sand005's broad patches at 1024 units, a constant 0.3, which breaks the
# cracks' tiling; drifted sand (sand_elpaso) by vertex alpha: against the ballast's foot, towards the canyon's
# walls and in streaks along the track. A cart track's two ruts (dirt_brown2) on the north side.
# The models' UV unit is the largest tile (1024 units): Daemon shifts each surface's texture coordinates by
# whole units, which tcMod scale by a whole number keeps whole (a scale below 1 showed seams between surfaces).
# Daemon applies a tcMod scroll listed after tcMod scale in the unscaled coordinates, so all stages scroll alike.
GROUND_SHADER = "sg_dirt/sand_scroll"
GROUND_SAND = "textures/sg_dirt/sgmaps_train_ground"
GROUND_RUTS = "textures/sg_dirt/sgmaps_train_ruts"
GROUND_UNIT = 1024
GROUND_SCROLL = 4.65 * 128 / GROUND_UNIT
BALLAST_FOOT = (316, 516)  # y of the ballast's foot on the ground, south and north
WALL_FEET = (-150, -480, 1000, 1330)  # sand drifts from 0 to full between these y (south, north)
RUTS = {"zone": (110, 230), "at": (140, 200), "width": 9, "weight": 0.75}  # units north of the ballast's foot


def ground_stage(image, tile, blend="", alpha=""):
    out = f"\t{{\n\t\tdiffuseMap textures/{image}\n"
    out += f"\t\tblendFunc {blend}\n\t\talphaGen {alpha}\n" if blend else ""
    out += f"\t\ttcMod scale {GROUND_UNIT // tile} {GROUND_UNIT // tile}\n" if tile != GROUND_UNIT else ""
    return out + f"\t\ttcMod scroll {-GROUND_SCROLL:g} 0\n\t}}\n"


def ground_shader(name, second, tile):
    """1.1's cracked earth, sand005's patches and a second texture by vertex alpha"""
    return f"""
{name}
{{
	qer_editorimage textures/sg_dirt/dirt_mud_cracks.tga
	surfaceparm dust
	surfaceparm noimpact
	surfaceparm nomarks
""" + ground_stage("sg_dirt/dirt_mud_cracks", 128) + \
        ground_stage("sg_sand/sand_sand005", 1024, "blend", "const 0.3") + \
        ground_stage(second, tile, "blend", "vertex") + "}\n"


def smoothstep(a, b, x):
    s = np.clip((x - a) / (b - a), 0, 1)
    return s * s * (3 - 2 * s)


def streaks(y):
    """0..1 noise across the track, as wind lays sand along a canyon"""
    waves = ((310, 1.0, 0.7), (127, 0.6, 2.1), (53, 0.3, 4.4))  # wavelength, weight, phase
    n = sum(w * np.sin(2 * np.pi * y / lam + ph) for lam, w, ph in waves)
    return np.clip(0.5 + 0.45 * n, 0, 1)


def ground_weights(y):
    """(sand, ruts) blend weights across the track; d: distance out from the ballast's foot"""
    south, north = BALLAST_FOOT
    d = np.where(y <= south, south - y, y - north)
    z0, z1 = RUTS["zone"]
    zone = (y > north) & (d >= z0) & (d <= z1)
    out = 1 - np.where(y > north, smoothstep(z0 - 20, z0, d) * (1 - smoothstep(z1, z1 + 20, d)), 0)
    s0, s1, n0, n1 = WALL_FEET
    walls = 0.8 * np.maximum(smoothstep(s0, s1, y), smoothstep(n0, n1, y))
    sand = np.maximum.reduce([0.85 * np.exp(-(d / 80) ** 2), walls, 0.35 * streaks(y)]) * out
    ruts = RUTS["weight"] * sum(np.exp(-((d - c) / RUTS["width"]) ** 2) for c in RUTS["at"])
    return sand, np.where(zone, ruts, 0.0), zone


def ground_models(text, out):
    """the ground's top as models (PLY with the blend weight as vertex alpha), cells of 512 units along x and
    rows across it as fine as the weights change, the ballast's strip left out (the ballast covers it)"""
    import mapfile
    from terrain import write_ply
    g = [b for b in mapfile.world_brushes(text) if GROUND_SHADER in b.shaders]
    assert len(g) == 1, len(g)
    b = g[0]
    top = next(i for i, (n, _, sh) in enumerate(b.faces) if sh == GROUND_SHADER and n[2] > 0.99)
    poly = mapfile.face_polygon(b, top)
    (x0, y0), (x1, y1), z = poly[:, :2].min(0), poly[:, :2].max(0), float(poly[0, 2])
    vecs = mapfile.texture_vecs(b.faces[top][0], b.tex[top])
    south, north = BALLAST_FOOT
    rows = np.unique(np.r_[np.arange(y0, y1, 16), np.arange(south - 200, south, 8), south,
                           north, np.arange(north, north + 300, 6), y1])
    rows = rows[(rows >= y0) & (rows <= y1) & ~((rows > south) & (rows < north))]
    xs = np.r_[np.arange(x0, x1, 512), x1]
    z0, z1 = RUTS["zone"]
    models = []
    for name, shader, pick in (("ground_sand.ply", GROUND_SAND, False), ("ground_ruts.ply", GROUND_RUTS, True)):
        V, F, A = [], [], []
        for ya, yb in zip(rows[:-1], rows[1:]):
            if ya >= south and yb <= north:
                continue
            mid = (ya + yb) / 2
            if (mid > north and z0 <= mid - north <= z1) != pick:
                continue
            w = ground_weights(np.array([ya, yb]))[1 if pick else 0]
            for xa, xb in zip(xs[:-1], xs[1:]):
                k = len(V)
                V += [(xa, ya, z), (xb, ya, z), (xb, yb, z), (xa, yb, z)]
                A += [w[0], w[0], w[1], w[1]]
                F += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
        V = np.array(V)
        # 1.1's texture placement (256 texels of dirt_mud_cracks a tile of 128 units), in units of 1024
        st = (V @ vecs[:, :3].T + vecs[:, 3]) / 256 * 128 / GROUND_UNIT
        write_ply(out / name, V, np.array(F), st, np.array(A), np.tile([0.0, 0.0, 1.0], (len(V), 1)))
        models.append({"model": name, "shader": shader, "tris": len(F)})
    return models


# the canyon's walls: 18 func_trains (9 a side) of flat rock slabs (kell_brock512, a plain brown) in columns of
# 544 units, which run along the canyon at 600 units a second and jump back from its end to its start. Each gets
# a rock face as a model, which q3map2 attaches to the func_train (misc_model "target" = its new "targetname",
# sgmaps_<its target>), so it moves with it; the brushes stay as they are (collision, and drawn behind the model).
# The face is a height field over (x, z) of the slabs' front from the ground to their top, so 1.1's steps between
# the columns become slopes, 1.5 to 1.5 + amp units in front of the slabs (towards the track), pushed by noise:
# broad bulges and the layers of sandstone. The noise is taken where the wall stands at the start, periodic over
# the loop, so neighbouring trains match wherever they meet. kell_brock512 at 1.1's placement and stone_rock5
# (banded canyon rock) by vertex alpha. q3map2 lights a func_train where the .map has it; the models take the
# world's shadows as 1.1's slabs do (_rs 0 would spare them the train's, but then no sun or sky reaches them).
CLIFF = "textures/sg_stone/sgmaps_train_cliff"
CLIFF_UNIT = 512  # UV unit: rock5's tile; kell_brock512 has 1.1's 256 (scale 2, a whole number as for the ground)
WALLS = {"step": 20, "amp": 26, "min": 1.5, "seed": 11,
         "push": [[900, 90, 0.8], [300, 300, 0.7], [140, 50, 0.4], [50, 50, 0.25]],
         "blend": [[700, 260, 1.0], [220, 90, 0.5]], "bias": 0.45, "contrast": 0.4}
CLIFF_SHADER = f"""
{CLIFF}
{{
	qer_editorimage textures/sg_stone/stone_kell_brock512.jpg
	q3map_nonplanar
	q3map_shadeAngle 120
	surfaceparm noimpact
	surfaceparm nomarks
	{{
		diffuseMap textures/sg_stone/stone_kell_brock512
		tcMod scale 2 2
	}}
	{{
		diffuseMap textures/sg_stone/stone_rock5
		blendFunc blend
		alphaGen vertex
	}}
}}
"""


def periodic_noise(octaves, period, seed):
    """f(x, z): a sum of plane waves, periodic in x over period (wavelengths [along x, up, weight]), each octave
    of zero mean and unit deviation, the sum too"""
    rng = np.random.default_rng(seed)
    waves = []
    for lx, lz, w in octaves:
        for _ in range(8):
            kx = 2 * np.pi * max(1, round(period / lx * rng.uniform(0.7, 1.3))) / period * rng.choice([-1, 1])
            kz = 2 * np.pi / lz * rng.uniform(0.7, 1.3) * rng.choice([-1, 1])
            waves.append((kx, kz, rng.uniform(0, 2 * np.pi), w / 2))  # 8 waves of amplitude a: deviation 2a
    norm = np.sqrt(sum(w * w for *_, w in waves) / 2)
    return lambda x, z: sum(w * np.sin(kx * x + kz * z + ph) for kx, kz, ph, w in waves) / norm


def entity_blocks(text):
    """[(start, end, keys, body)] of every entity"""
    out = []
    for m in re.finditer(r"// entity \d+\n\{\n(.*?)\n\}\n", text, re.S):
        keys = dict(re.findall(r'^\t?"([^"]+)" "([^"]*)"$', m.group(1), re.M))
        out.append((m.start(), m.end(), keys, m.group(1)))
    return out


def rock_trains(text):
    """{target: (origin, path start, brushes)} of the canyon's func_trains"""
    import mapfile
    ents = entity_blocks(text)
    corners = {k["targetname"]: np.array(k["origin"].split(), float) for *_, k, _ in ents
               if k.get("classname") == "path_corner"}
    out = {}
    for *_, k, body in ents:
        if k.get("classname") != "func_train" or not re.fullmatch(r"rock\d+(_1)?", k.get("target", "")):
            continue
        org = re.search(r"\t// brush -1\n\t\{\n(.*?)\n\t\}\n", body, re.S)
        assert org and "common/origin" in org.group(1), k
        o = mapfile.Brush(org.group(0), None).verts().mean(0)
        out[k["target"]] = (o, corners[k["target"]], [mapfile.Brush(m.group(0), None)
                                                     for m in mapfile.BRUSH.finditer(body + "\n")])
    return out, corners


def image_size(name):
    import zipfile, io
    from PIL import Image
    with zipfile.ZipFile(PAKS[0]) as z:
        return Image.open(io.BytesIO(z.read(name))).size




def front(brushes, side, x, z):
    """the track side face of a union of convex brushes, seen along y (side +1: a south wall, facing +y): its y
    at the points (x, z) and the shader there (nan, "" where no brush is)"""
    best = np.full(len(x), -np.inf * side)
    shader = np.full(len(x), "", dtype=object)
    for b in brushes:
        ok = np.ones(len(x), bool)
        lo, hi = np.full(len(x), -np.inf), np.full(len(x), np.inf)
        face = np.full(len(x), -1)
        for i, (n, d, _) in enumerate(b.faces):
            r = d - n[0] * x - n[2] * z
            if abs(n[1]) < 1e-6:
                ok &= r >= 0
                continue
            y = r / n[1]
            if n[1] > 0:
                if side > 0:
                    face = np.where(y < hi, i, face)
                hi = np.minimum(hi, y)
            else:
                if side < 0:
                    face = np.where(y > lo, i, face)
                lo = np.maximum(lo, y)
        y = hi if side > 0 else lo
        better = ok & (lo < hi) & (side * (y - best) > 0)
        best = np.where(better, y, best)
        shader = np.where(better, np.array(b.shaders + [""], dtype=object)[face], shader)
    return np.where(np.isfinite(best), best, np.nan), shader


def wall_models(text, out):
    """a rock face model per canyon func_train (see WALLS); returns [{model, shader, tris, target}]: a height
    field over (x, z) of the slabs' front, from the ground to the slabs' top, so the steps between 1.1's
    columns become slopes"""
    from terrain import write_ply
    import mapfile
    trains, corners = rock_trains(text)
    assert len(trains) == 18, sorted(trains)
    x_start = corners["rock1"][0]
    period = corners["rock10"][0] - x_start
    push = periodic_noise(WALLS["push"], period, WALLS["seed"])
    blend = periodic_noise(WALLS["blend"], period, WALLS["seed"] + 1)
    size = np.array(image_size("textures/sg_stone/stone_kell_brock512.jpg"), float)
    step = WALLS["step"]
    models = []
    for target, (o, start, brushes) in sorted(trains.items()):
        rock = [b for b in brushes if "sg_stone/kell_brock512" in b.shaders]
        side = 1.0 if not target.endswith("_1") else -1.0
        fx = np.concatenate([mapfile.face_polygon(b, i)[:, 0] for b in rock for i, f in enumerate(b.faces)
                             if f[2] == "sg_stone/kell_brock512" and side * f[0][1] > 0.5])
        xs = np.linspace(fx.min(), fx.max(), int(np.ceil((fx.max() - fx.min()) / step)) + 1)
        # the slabs' top over each x: the highest z up to which the front is rock from the ground up
        zf = np.arange(8.05, 600, 2.0)
        X, Z = np.meshgrid(xs, zf, indexing="ij")
        y, hit = front(rock, side, X.ravel(), Z.ravel())
        solid = (~np.isnan(y) & (hit == "sg_stone/kell_brock512")).reshape(X.shape)
        top = np.array([zf[np.argmin(r)] - 2 if not r.all() else zf[-1] for r in solid])
        assert solid[:, 0].all() and (top > 100).all(), (target, top.min())
        rows = int(np.ceil((top.max() - 8) / step)) + 1
        Z = 8 + (top[:, None] - 8) * np.linspace(0, 1, rows)[None]
        X = np.repeat(xs[:, None], rows, 1)
        y, _ = front(rock, side, X.ravel(), np.clip(Z.ravel(), 8.05, None))
        assert not np.isnan(y).any(), target
        V = np.c_[X.ravel(), y, Z.ravel()]
        b, i = next((b, i) for b in rock for i, f in enumerate(b.faces)
                    if f[2] == "sg_stone/kell_brock512" and side * f[0][1] > 0.5)
        vecs = mapfile.texture_vecs(b.faces[i][0], b.tex[i])
        uv = (V @ vecs[:, :3].T + vecs[:, 3]) / size / 2  # in rock5's tiles, twice kell_brock512's
        xp = np.mod(V[:, 0] - o[0] + start[0] - x_start, period)  # where along the loop it is at the start
        V[:, 1] += side * (WALLS["min"] + WALLS["amp"] * np.clip(0.5 + 0.3 * push(xp, V[:, 2]), 0, 1))
        alpha = np.clip(WALLS["bias"] + WALLS["contrast"] * blend(xp, V[:, 2]), 0, 1)
        k = np.arange(len(xs) - 1)[:, None] * rows + np.arange(rows - 1)[None]
        k = k.ravel()
        quads = np.c_[k, k + rows, k + rows + 1, k + 1]  # counterclockwise seen from -y
        if side > 0:  # write_ply takes counterclockwise faces seen from outside
            quads = quads[:, ::-1]
        F = np.r_[quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]]
        name = f"cliff_{target}.ply"
        write_ply(out / name, V, F, uv, alpha)
        models.append({"model": name, "shader": CLIFF, "tris": len(F), "target": f"sgmaps_{target}"})
    return models


# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {"textures/" + v: "textures/" + k for k, v in WEATHERED.items()}
TEX_ALIASES.update({GROUND_SAND: "textures/" + GROUND_SHADER, GROUND_RUTS: "textures/" + GROUND_SHADER,
                    CLIFF: "textures/sg_stone/kell_brock512"})
GAME_SHADERS += ground_shader(GROUND_SAND, "sg_sand/sand_elpaso", 512) + \
    ground_shader(GROUND_RUTS, "sg_dirt/dirt_brown2", 256) + CLIFF_SHADER


def blender(work, script, cfg, name=None):
    """run a generator; name: of its settings, log and report when one generator runs twice"""
    name = name or script
    settings = work / f"{name}_settings.json"
    settings.write_text(json.dumps(cfg, indent=1))
    cmd = ["systemd-run", "--user", "--scope", "-q", "-p", "MemoryMax=12G", "-p", "MemorySwapMax=0",
           "nice", BPY, str(TOOLS / f"{script}.py"), str(settings)]
    print("+", " ".join(cmd), flush=True)
    with open(work / f"{name}.log", "w") as log:
        subprocess.run(cmd, check=True, stdout=log, stderr=subprocess.STDOUT)
    print((Path(cfg["out"]) / f"{name}.json").read_text()[:2000])


def hide(brush_text, shaders):
    for s in shaders:
        brush_text = brush_text.replace(f" {s} ", f" {HIDDEN}{s} ")
    return brush_text


def replace_brushes(text, remove, replace):
    """remove: spans; replace: {span: new text}"""
    out, last = [], 0
    for a, z in sorted(list(remove) + list(replace)):
        out.append(text[last:a])
        if (a, z) in replace:
            out.append(replace[(a, z)])
        last = z
    out.append(text[last:])
    return "".join(out)


ENTITY = re.compile(r"// entity \d+\n\{\n(.*?)\n\}\n", re.S)
BLOCK = re.compile(r"\t// (brush|patch) (-?\d+)\n\t\{\n.*?\n\t\}\n", re.S)


def merge_statics(text):
    """the func_static entities' brushes and patches moved into the world, without their origin brushes (the
    decompile's "brush -1"); their far-clip key goes with them"""
    statics = [m for m in ENTITY.finditer(text) if '"classname" "func_static"' in m.group(1)]
    assert len(statics) == COUNTS["statics"], len(statics)
    blocks = [b.group(0) for m in statics for b in BLOCK.finditer(m.group(1) + "\n")
              if not (b.group(1) == "brush" and b.group(2).startswith("-"))]
    lo, hi = COUNTS["static_blocks"]
    assert lo <= len(blocks) <= hi, len(blocks)
    for m in reversed(statics):
        text = text[:m.start()] + text[m.end():]
    at = text.rindex("}", 0, text.index("// entity 1\n"))
    return text[:at] + "".join(blocks) + text[at:]


def models(work):
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_merged.map"
    src.write_text(merge_statics((work / f"{NAME}_decompiled.map").read_text()))
    blender(work, "buildings", dict(BUILDINGS, map=str(src), out=str(out), paks=PAKS, fields=None))
    ground = ground_models(src.read_text(), out)
    walls = wall_models(src.read_text(), out)
    (out / "ground.json").write_text(json.dumps({"ground": ground, "walls": walls}, indent=1))
    print("ground:", ground, "walls:", len(walls), sum(m["tris"] for m in walls), "tris")


def edit(text, work):
    import mapfile
    text = merge_statics(text)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    bld = json.loads((out / "buildings.json").read_text())
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    spans = {tuple(s) for s in bld["brushes"]}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    lo, hi = COUNTS["brushes"]
    assert lo <= len(spans) <= hi, len(spans)
    hidden = {s: hide(brushes[s].text, {x for x in brushes[s].shaders if not x.startswith("common/")})
              for s in spans}
    ground, walls = json.loads((out / "ground.json").read_text()).values()
    g = [s for s, b in brushes.items() if GROUND_SHADER in b.shaders]
    assert len(g) == 1 and g[0] not in hidden, g
    hidden[g[0]] = hide(brushes[g[0]].text, [GROUND_SHADER])  # the ground models show it
    text = replace_brushes(text, [], hidden)
    # compile-only shaders of the hidden brushes: solid and unseen
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / "sgmaps_train.shader").write_text(GAME_SHADERS)
    (scripts / f"aa_{NAME}_sky.shader").write_text(SKY_COMPILE)
    (scripts / f"aa_{NAME}_rails.shader").write_text(RAILS_COMPILE)
    (scripts / f"aa_{NAME}_light.shader").write_text(LIGHT_COMPILE)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n}}\n" for s in used))
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    for m in bld["models"] + ground:
        e = dict(lit, model=f"{path}/{m['model']}", _remap=f"*;{m['shader']}" if m["shader"].startswith(
            "textures/") else f"*;textures/{m['shader']}")
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    # the rock faces ride on the canyon's func_trains: a targetname for each (game code: a train's own
    # targetname is not looked up as a path, sgmaps_ names collide with none), no shadows cast or received
    for m in walls:
        rock = m["target"].removeprefix("sgmaps_")
        old = f'"target" "{rock}"\n'
        at = [e for e in re.finditer(r"// entity \d+\n\{\n(.*?)\n\}\n", text, re.S)
              if '"classname" "func_train"' in e.group(1) and old in e.group(1) + "\n"]
        assert len(at) == 1, (rock, len(at))
        i = at[0].start(1) + (at[0].group(1) + "\n").index(old) + len(old)
        text = text[:i] + f'"targetname" "{m["target"]}"\n' + text[i:]
        e = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "model": f"{path}/{m['model']}",
             "_remap": f"*;{m['shader']}", "target": m["target"]}
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    text = text.replace(old, f'"message" "{MESSAGE}"', 1)
    assert "minlight" not in text.split("// brush 0", 1)[0].lower()
    return text.replace('"classname" "worldspawn"', f'"classname" "worldspawn"\n\t"_minlight" "{MINLIGHT}"', 1)


def package(work, out):
    """the game shaders go into the package with the map (the same file for dm_train and br_train)"""
    (out / "scripts").mkdir(exist_ok=True)
    shutil.copy(work / "base/smokinguns/scripts/sgmaps_train.shader", out / "scripts")
