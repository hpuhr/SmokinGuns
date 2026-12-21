"""dm_mine ("The Golddiggers' Town - by DeadKennedy"): the steps tools/maps/build.py runs for this map (1.1 has
no br_ variant).

A gold diggers' town of plank houses in a red rock canyon in the late sun, a narrow-gauge railway along the east
wall down to a camp in the south, and under the western rock a mine of lamp-lit tunnels on three levels. The
canyon's walls and the mine's tunnels are about 290 flat slabs of 1.1's sg_stone/stone_rock4d; they become one
mesh pushed out by layered noise (cliffs.py), little in the tunnels, where a player's eye can be near the wall,
with a gentle foot into the town's earth; the rock brushes stay the unseen collision and cast the rock's
shadow. The ground is large flat brushes of 1.1's cracked earth (sg_dirt/dirt_brown3); their tops become one
model on the old faces with the earth of the same set (dirt_brown2) blended in broad patches against the tiling
(ground.py); where that earth tops thin rock slabs (the town's floor over the mine) the slabs count as ground for
the rock's foot and their rock faces (the tunnels' ceilings) stay 1.1's. The opaque brushwork of the houses becomes bevelled models with trim boards around doors and windows
and on wooden corners, raised crate frames and weathered roofs. The lamps (sg_glass/glass_lamp, in the world
and as func_flare brushes) get a light entity each, calibrated per lamp against 1.1's lightmaps. The water
troughs, the plants, the mine's wheel, the windows and doors (func_breakable, func_door) and all other entities
keep their brushes and keys; the patches cast no shadow, as in 1.1's compile. 1.1's light (compiled with a gamma,
it seems) comes back through _minLight and a compile-only copy of the sky shader. Brushes a model replaces stay as unseen collision. The original author stays
credited in the map's message.
"""
import importlib.util, json, re, shutil

import numpy as np
from pathlib import Path

NAME = "dm_mine"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
SG11 = Path("/usr/games/smokinguns")
PAKS = [str(SG11 / "smokinguns/sg_pak0.pk3"), str(SG11 / "smokinguns/included_fanpak0.pk3")]
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "The Golddiggers' Town - by DeadKennedy"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
COUNTS = {"rock": 285, "ground": 63, "lamps": 37, "patches": 103, "windows": 8}


def recipe(name):
    """another map's recipe, for its helpers (loaded by path, as br_mexico loads br_elpaso's)"""
    spec = importlib.util.spec_from_file_location(f"map_{name}_helpers", TOOLS / f"{name}/map.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


C = recipe("br_cobber")    # blender, hide, hide_faces, replace_brushes, box_hull, ground_shader, roof_shader
F = recipe("br_farm")      # cull_outside (botclip volumes count as inside), unfoot
E = recipe("br_elpaso")    # lamps

# the canyon's walls and the mine: one mesh around the rock brushes (and the ground and houses they meet), pushed
# out by broad bulges, strata and grain; near the ground and the houses, where players walk, at most low units off
# the brushes, which stay the collision, and where a player's eye can be near the rock (the tunnels) at most
# reach's max. 1.1's own image again in broad patches, shifted against its repeats. 1.1 textured the rock at scale
# 0.5 (about half the seen faces) and 0.25: one scale for the mesh, the larger
ROCK = "sg_stone/stone_rock4d"
CLIFFS = "textures/sg_stone/sgmaps_mine_rock4d"
GROUND_SHADER = "sg_dirt/dirt_brown3"
CLIFFS_CFG = {
    "name": "cliffs", "shaders": [ROCK], "voxel": 6, "iso": 2.5, "keep": 9,
    "displace": {"noise": [[220, 150, 1.0], [360, 20, 0.8], [60, 36, 0.45], [20, 9, 0.2]],
                 "amp": 26, "low": 5, "near": [4, 32, 64, 160],
                 "reach": {"eye": 15, "floor": [30, 72], "max": 6, "fade": 48}},
    "tex": {"size": [234, 355], "tex": [0, 0, 0, 0.5, 0.5]},
    "blend": {"noise": [[600, 1.0], [220, 0.6], [80, 0.25]], "bias": 0.2, "softness": 0.35},
    "tris": 120000,
    # the brushes' fields with their box bevels: thin wedge brushes no longer grow into plates (a56da7a)
    "bevel": True,
    # the rock under the sky lid (common/skip in cliffs_map) less pushed: a bulge 40 units under the lid hung
    # out over the sunlit wall and threw a dark blot on it ("ov5", 883 739 472), where 1.1's wall is flat
    "fade": {"shaders": ["common/skip"], "near": [24, 96]},
    # a gently sloped foot into the earth, not the rock face standing on it in teeth (br_durango's 40 / 7)
    "foot": {"shaders": [GROUND_SHADER], "radius": 40, "sink": 7},
}

# the ground: 1.1's cracked earth with the earth of the same set in broad patches (the cracks repeat every 256
# units at 1.1's scale 0.5)
GROUND = "sg_dirt/sgmaps_mine_ground"
GROUND_SECOND = "sg_dirt/dirt_brown2"
GROUND_CFG = {"name": "ground", "shaders": [GROUND_SHADER], "cell": 48, "smooth": 40,
              "blend": {"noise": [[700, 1.0], [260, 0.6], [90, 0.3]], "bias": 0.7, "softness": 0.3}}

# sloped roofs (ranked by area): (1.1 shader, weathered copy, normal map or None)
ROOFS = [("sg_wood2/wood_wood13b", "sg_wood2/sgmaps_mine_wood13b", None),
         ("sg_wood1/wood_roof1", "sg_wood1/sgmaps_mine_roof1", None),
         ("sg_wood1/wood_roof1g", "sg_wood1/sgmaps_mine_roof1g", None)]

BUILDINGS = {
    "bevel_min_edge": 16, "fast_occlusion": True, "position_seed": True,
    # the ground and the rock stay brushes (their tops and rock faces unseen, models in front)
    "skip_shaders": [GROUND_SHADER, ROCK],
    "not_occluders": ["common/weapclip", "common/nodraw", "common/ladder", "common/donotenter"],
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank (dm_fort's)
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117, "min_corner_face": 6},
    "window": r"window", "door": r"door",
    "wall": r"^sg_wood",
    "not_wall": r"crate|door|window|roof|furniture|coach|cartwheel|ladder|fence|filling|shelf|books|food|tree|"
                r"gib|genstore|sheriff|saloon|keepout",
    "weather": {"shaders": {a: b for a, b, _ in ROOFS}, "min_up": 0.3,
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3},
    # crate1 paints a frame and a brace (dm_fort's measurements), crate3 a frame (dm_newtown's); wood_crate and
    # wood_crate2 are plain planks here (the houses' walls); cratec paints two bands (br_durango's)
    "crates": {"shaders": ["sg_wood1/wood_crate1", "sg_wood1/wood_crate3"], "tiles_11": True,
               "layout": {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]],
                          "brace_width": 0.085, "depth": 0.04},
               "layouts": {"sg_wood1/wood_crate3": {"post": 0.164, "rail": 0.16, "depth": 0.04}}},
    "bands": {"sg_wood1/wood_cratec": {"t": [[0.197, 0.305], [0.697, 0.805]], "depth": 0.04}},
}

# the lamps (sg_glass/glass_lamp brushes in the world and func_flare brushes, 37 places): q3map2 lights nothing from
# brush entities' faces, so all go without q3map_surfacelight while compiling (read only by q3map2, never shipped)
# and each gets point lights beside its glass sides (lamp_lights; the mine's boxes sit on the ceilings, and 1.1's
# pool on the ceiling around them needs the light at the box: a light under the box left the ceiling dark), the
# lamp's strength split among them. Strength per lamp so that the surfaces seen from under the lamp (rays in 200
# directions, ~/tmp/sgmaps/mine/lampprobe.py and cal.py, dm_dry's method) get as much above the build without lamps
# as 1.1's lightmaps have there; an average of the lightmap within 96 units (counting the hidden brush faces behind
# the models) had called 9 lamps dark and the mine's ceilings came out without their pools. Linear lights (br_elpaso's)
# reached across the tunnels and lit the whole mine twice as bright as 1.1 (br_cobber's mine lamps are point lights)
LAMP_COLOUR = "1 0.85 0.55"
LAMP_DROP = 12
LAMP_SIDE = 2
LAMPS = {(-962, 554, -232): 42, (-954, -142, -232): 130, (-954, 250, -232): 90, (-858, 778, -24): 44,
         (-834, 442, -104): 45, (-746, -390, -240): 110, (-698, 106, -112): 33, (-658, 778, -24): 59,
         (-634, -726, 104): 110, (-560, 2250, 136): 33, (-560, 2378, 312): 41, (-560, 2434, 136): 38,
         (-458, -254, -104): 94, (-450, 794, -232): 40, (-442, 58, -104): 138, (-442, 354, -172): 84,
         (-358, 2608, 312): 95, (-248, 2390, 312): 161, (-242, -774, 120): 94, (-176, 2326, 208): 192,
         (-176, 2566, 312): 197, (-146, 42, -104): 88, (-8, 2280, 134): 36, (54, 690, -232): 62,
         (56, 2544, 110): 92, (70, -774, 120): 103, (134, 42, -104): 89, (168, 1496, 118): 45,
         (224, 984, -236): 66, (224, 1208, 140): 59, (270, 474, -152): 84, (326, -774, 120): 100,
         (350, 250, -104): 82, (448, 2488, 110): 92, (632, 1088, -20): 47, (728, 1368, 118): 30,
         (1008, 1568, 118): 234}
# the oil lamps: five flames (sg_sfx/lwhite patches, q3map_surfacelight 10000 in 1.1's sg.shader) in metal_gold
# lamps with a sg_sfx/White chimney, on tables and shelves. Relit, their pools stay dark (why today's q3map2 takes
# little or no light from them is not known): the surfaces 1.1 lit over 40 within 64 units came out at 0.53 to
# 0.85 of 1.1's, the table under the lamp at 320 1390 (the "jail floor" reported at 320 1344 0) 21 against 92. A
# point light in each flame, its strength bringing those surfaces to 1.05 of 1.1 (a build without and one with 40:
# ~/tmp/sgmaps/mine/clr/oilcal.py); lwhite's colour
OIL_LAMPS = {(320, 1390, 80): 22, (-370, 2368, 168): 27, (-110, 2432, 70): 15, (1318, 1432, 120): 20,
             (-472, 2374, 254): 9}
OIL_COLOUR = "1 1 0.91"
GLASS_COMPILE = """textures/sg_glass/glass_lamp
{
	qer_editorimage textures/sg_glass/glass_lamp.tga
	{
		map $lightmap
		rgbGen identity
	}
	{
		map textures/sg_glass/glass_lamp.tga
		blendFunc GL_DST_COLOR GL_ZERO
		rgbGen identity
	}
	{
		map textures/sg_glass/glass_lamp.blend.tga
		blendfunc GL_ONE GL_ONE
	}
}
"""
# the fireplace's flames (sfx/flame1, two crossed brushes at 522..554 2374..2406 32..86 in the house north-east of
# the mine): 1.1 drew them and they blocked players (a brush took flame1's contents), but they lit nothing (1.1's
# compiler gave their faces a lightmap, so it never read sfx.shader's q3map_surfacelight 7500: the fireplace and
# the room are at 1.1's floor, 21). Relit, the brushes took the contents of a common/nodraw side (players walked
# through the fire) and the full 7500 lit the fireplace so bright (logs 110, the floor before it 60-110) that the
# additive flames were lost in it. The nodraw sides become unseen flame1 (solid, as in 1.1), and a compile-only
# copy of flame1 emits FLAME_LIGHT: a glow in the fireplace that the flames still show against (300: the
# fireplace 33 within 32 units, 26 at 32-64, the flames showing; 500 and up hid them; dm_backwater's fireplace at
# 250 still washed its flames out)
FLAME = "sfx/flame1"
FLAME_LIGHT = 100


def flame_compile():
    """1.1's flame1 (sfx.shader) with FLAME_LIGHT, read only by q3map2"""
    import zipfile
    text = zipfile.ZipFile(PAKS[0]).read("scripts/sfx.shader").decode("latin1").replace("\r", "")
    m = re.search(r"(?m)^textures/sfx/flame1[ \t]*\n\{.*?\n\}", text, re.S)
    body, n = re.subn(r"q3map_surfacelight\s+7500", f"q3map_surfacelight {FLAME_LIGHT:g}", m.group(0))
    assert n == 1
    return body + "\n"


# the windows: 17 func_breakable brushes of glass with a q3map_surfacelight in 1.1's sg.shader, which today's
# q3map2 ignores (it lights nothing from a brush entity's faces). Measured around each glass (~/tmp/sgmaps/mine/
# s2/winprobe.py: 1.1's lightmaps within 96 units, the glass itself not counted), a build without them already has
# 1.1's light around glass_glass and glass_nolight2 and a little less around glass_factory (summed over its 8
# brushes 68 under 1.1, where its full 300 added 467 and lit the walls around the windows white). So the
# glass_factory brushes alone get a world copy with a compile-only shader emitting WINDOW_SCALE of it; in the
# game the copy's shader draws nothing (window_lights)
WINDOW_GLASS = {"sg_glass/glass_factory": (300, "glass_factory")}
WINDOW_SCALE = 0.15
WINDOW_LIGHT = "sgmaps_mine_light/"
# ... but the jail's window (488..576 1626..1630 56..120, the only window of the dark room north of the cell)
# lit the room in 1.1 (the bars' north side 55-73, the ceiling by the window 26-37, the floor 30-43) and the copy at
# WINDOW_SCALE left it at the floor, 21 (~/tmp/sgmaps/lights_audit/lmgrid.py). Its inner face (looking south into
# the room) gets a shader of its own, emitting JAIL_WINDOW_LIGHT without a backsplash (q3map2's default, a point
# light 23 units out, lit the lintel and the ceiling by the window to 73-99). Relights (~/tmp/sgmaps/lights_audit/
# mine): 300 gave the bars 30-37; 1000 37-74, as 1.1, with the floor at 1.0-1.3 of 1.1 and the ceiling over the
# room's middle 50-100 (1.1 21-39: the floor's bounce, which 1.1 had not); 1600 the bars 52-106. A point or linear
# light in the room matched the bars only with the ceiling and floor at 2-3 times 1.1's
JAIL_WINDOW = ((488, 1626, 56), (576, 1630, 120), (0, -1, 0), "glass_factory_jail")
JAIL_WINDOW_LIGHT = 1000


def window_shaders(compile):
    """the window light copies' shaders: for the compile (emitting, drawn so that q3map2 keeps the faces) or for
    the game (drawing nothing)"""
    out = ""
    copies = [(old.split("/")[1], light * WINDOW_SCALE, image) for old, (light, image) in WINDOW_GLASS.items()]
    copies.append((JAIL_WINDOW[3], JAIL_WINDOW_LIGHT, "glass_factory"))
    for short, light, image in copies:
        name = "textures/" + WINDOW_LIGHT + short
        if compile:
            back = "\tq3map_backsplash 0 0\n" if short == JAIL_WINDOW[3] else ""
            out += (f"{name}\n{{\n\tqer_editorimage textures/sg_glass/{image}.tga\n"
                    f"\tq3map_lightImage textures/sg_glass/{image}.tga\n"
                    f"\tq3map_surfacelight {light:g}\n{back}\tsurfaceparm nolightmap\n"
                    "\tsurfaceparm trans\n\tsurfaceparm nonsolid\n\tsurfaceparm nomarks\n"
                    f"\t{{\n\t\tmap textures/sg_glass/{image}.tga\n\t\tblendFunc GL_ONE GL_ONE\n\t}}\n}}\n")
        else:
            out += (f"{name}\n{{\n\tsurfaceparm nodraw\n\tsurfaceparm nolightmap\n\tsurfaceparm trans\n"
                    "\tsurfaceparm nonsolid\n\tsurfaceparm nomarks\n}\n")
    return out


def window_lights(text):
    """world copies of the window glass brushes (func_breakable) with the window light shaders"""
    import mapfile
    out = []
    for e in re.split(r"(?=// entity \d+\n)", text)[1:]:
        if '"func_breakable"' not in e[:300]:
            continue
        for m in mapfile.BRUSH.finditer(e):
            b = mapfile.Brush(m.group(0), (0, 0))
            glass = [s for s in set(b.shaders) if s in WINDOW_GLASS]
            if not glass:
                continue
            v = b.verts()
            jail = np.allclose(v.min(0), JAIL_WINDOW[0]) and np.allclose(v.max(0), JAIL_WINDOW[1])
            names = iter([WINDOW_LIGHT + (JAIL_WINDOW[3] if jail and np.allclose(n, JAIL_WINDOW[2]) else
                                          glass[0].split("/")[1]) for n, _, _ in b.faces])
            out.append(mapfile.FACE.sub(lambda f: f.group(0)[:f.start(10) - f.start()] + next(names) +
                                        f.group(0)[f.end(10) - f.start():], m.group(0)))
    return out


# 1.1's light looks compiled with a gamma of about 1.2 (as br_comanchecanyon's .bat says it was there): its
# lightmaps' floor is 21 where the worldspawn's _minLight 13 gives 13 today ((13 / 255) ** (1 / 1.2) * 255 = 21),
# and relit as it is (without lamps) the sunlit floor came out at 0.64 of 1.1's, the shade at 0.3. The floor
# through _minLight, the sun and the sky light scaled in a compile-only copy of the sky shader (read only by
# q3map2, loaded before the pk3's sg.shader, never shipped)
MINLIGHT = 21
SKY_SCALE = 1.3
# ... and the sky light alone SKY_SHADE times that: the town's shade (1.1's 30..60) came out at 0.84 of 1.1's (up
# faces 0.79, the streets east of the bank at 0.72..0.81; ~/tmp/sgmaps/mine/clr/areacheck.py --seen, accells.py)
SKY_SHADE = 1.6
SKY_COMPILE = f"""textures/sg_sky/rocksky
{{
	qer_editorimage env/rock_ft.tga
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm sky
	q3map_sunExt .95 .52 .15 {100 * SKY_SCALE:g} 331 31 1 16
	q3map_lightmapFilterRadius 0 8
	q3map_skylight {150 * SKY_SCALE * SKY_SHADE:g} 5
	skyparms env/rock 128 -
}}
"""


def rock_shader():
    return f"""
{CLIFFS}
{{
	qer_editorimage textures/{ROCK}.jpg
	surfaceparm dust
	q3map_shadeAngle 80
	{{
		diffuseMap textures/{ROCK}
	}}
	{{
		diffuseMap textures/{ROCK}
		tcMod transform 1 0 0 1 0.43 0.29
		blendFunc blend
		alphaGen vertex
	}}
}}
"""


GAME_SHADERS = (f"// tools/maps/{NAME}/map.py: shaders of the rebuilt {NAME}\n" + rock_shader() +
                C.ground_shader(GROUND, GROUND_SHADER, GROUND_SECOND) +
                "".join(C.roof_shader(new, old, norm) for old, new, norm in ROOFS) + window_shaders(False))

# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {CLIFFS: "textures/" + ROCK, "textures/" + GROUND: "textures/" + GROUND_SHADER,
               **{"textures/" + b: "textures/" + a for a, b, _ in ROOFS}}


# the sky: a lid (one brush) 520 units up over the whole map and two walls, which 1.1's rock brushes reach.
# cliffs.py takes sky brushes for solids and wrapped them: 1.2 million u2 of rock facing down at 515..521, a
# ceiling of rock under the sky, and its edge left teeth against the sky where it was cut away. The rock is made
# without the sky (cliffs_map) and cut exactly at the sky's planes (clip_ply): the walls run into the sky as in
# 1.1 (the sky hides nothing behind it)
SKY = "sg_sky/rocksky"
# ground slabs: rock brushes up to SLAB units thick with a seen top of the earth (the town's and the yards'
# floors over the mine, 8 units thick, with rock faces under them): cliffs.py wrapped them whole and laid rock
# over the streets. They are ground for the rock's foot, and their rock faces (the tunnels' ceilings under them)
# stay 1.1's brush faces
SLAB = 16
# taller rock brushes with a top of the earth (mesas, the plateau): the rock facing up over such a top (up to
# TOP_CLEAR units over it) goes and the earth's model shows (br_comanchecanyon's clear_rock)
TOP_CLEAR = 14
# ... but where rock rises over such a top (the boulder on the plateau's south ledge, walls), that rock's fillet
# onto the top was cut with it and the rock stood a few units over the earth with light under it: rock facing up
# within RISE units of a rock brush rising over the top sinks SINK units under the top instead
RISE, SINK = 16, 3


def dirt_topped(text):
    """(ground slabs, taller rock brushes) with a face of the earth looking up"""
    import mapfile
    slabs, tall = [], []
    for b in mapfile.world_brushes(text):
        if ROCK in b.shaders and any(sh == GROUND_SHADER and n[2] > 0.05 for n, _, sh in b.faces):
            v = b.verts()
            (slabs if v[:, 2].max() - v[:, 2].min() <= SLAB else tall).append(b)
    return slabs, tall


def cliffs_map(text, work):
    """the decompiled map for cliffs.py: the sky's brushes not solid (common/skip), the ground slabs' rock faces
    the earth (ground for the foot, not rock)"""
    import mapfile
    slabs, _ = dirt_topped(text)
    swap = {b.span: b.text.replace(f" {ROCK} ", f" {GROUND_SHADER} ") for b in slabs}
    for b in mapfile.world_brushes(text):
        if SKY in b.shaders:
            swap[b.span] = b.text.replace(f" {SKY} ", " common/skip ").replace(" common/caulk ", " common/skip ")
    path = work / f"{NAME}_cliffs.map"
    path.write_text(C.replace_brushes(text, [], swap))
    print("ground slabs:", len(slabs), "sky brushes not solid:", len(swap) - len(slabs))
    return path


def read_ply(ply):
    head, body = ply.read_text().split("end_header\n", 1)
    nv = int(head.split("element vertex ")[1].split()[0])
    lines = [l for l in body.split("\n") if l.strip()]
    V = np.array([[float(x) for x in l.split()] for l in lines[:nv]])
    F = np.array([[int(x) for x in l.split()[1:4]] for l in lines[nv:]])
    return head, V, F


def write_ply(ply, head, V, F):
    head = re.sub(r"element vertex \d+", f"element vertex {len(V)}", head)
    head = re.sub(r"element face \d+", f"element face {len(F)}", head)
    rows = [" ".join(f"{x:.4f}" for x in v[:8]) + " " + " ".join(str(int(round(x))) for x in v[8:]) for v in V]
    ply.write_text(head + "end_header\n" + "\n".join(rows + [f"3 {a} {b} {c}" for a, b, c in F]) + "\n")


def clip_ply(ply, planes):
    """cuts the model (PLY: x y z nx ny nz s t r g b a, y up) to the inside of the planes [(normal, dist)] in Quake
    coordinates (inside: normal . p <= dist): triangles across a plane are split, every property interpolated"""
    head, V, F = read_ply(ply)
    V = list(V)
    out = F
    cut = 0
    for n, d in planes:
        n = np.array([n[0], n[2], -n[1]], float)  # to the file's y up
        side = lambda i: V[i][:3] @ n - d
        new = []
        for tri in out:
            s = [side(i) for i in tri]
            if max(s) <= 0:
                new.append(tri)
                continue
            cut += 1
            if min(s) > 0:
                continue
            poly = []
            for k in range(3):
                i, j = tri[k], tri[(k + 1) % 3]
                if s[k] <= 0:
                    poly.append(i)
                if (s[k] <= 0) != (s[(k + 1) % 3] <= 0):
                    f = s[k] / (s[k] - s[(k + 1) % 3])
                    v = V[i] + f * (V[j] - V[i])
                    v[3:6] /= max(np.linalg.norm(v[3:6]), 1e-9)
                    V.append(v)
                    poly.append(len(V) - 1)
            new += [[poly[0], poly[k], poly[k + 1]] for k in range(1, len(poly) - 1)]
        out = np.array(new)
    write_ply(ply, head, np.array(V), out)
    return cut


def clear_rock(text, ply):
    """cuts the rock model at the sky's planes and drops its triangles facing up over the tops of the earth of
    the taller rock brushes, but sinks those near rock rising over the top under it"""
    from matplotlib.path import Path as Outline
    import mapfile
    world = mapfile.world_brushes(text)
    # (the map side of each sky face: outside its brush; the lid and the walls, not the north wall's end, 8
    # units wide)
    sky = [(-n, -d) for b in world if SKY in b.shaders for i, (n, d, sh) in enumerate(b.faces)
           if sh == SKY and np.ptp(mapfile.face_polygon(b, i), axis=0).max() > 1000]
    assert len(sky) == 3, sky
    print("rock triangles cut at the sky:", clip_ply(ply, sky))
    slabs, tall = dirt_topped(text)
    others = {b.span for b in slabs + tall}
    risers = [b for b in world if ROCK in b.shaders and b.span not in others and len(b.verts())]
    head, V, F = read_ply(ply)
    P = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)  # y up back to Quake's z up
    c = P[F].mean(1)
    nrm = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    up = nrm[:, 2] / np.maximum(np.linalg.norm(nrm, axis=1), 1e-9)
    top = np.zeros(len(F), bool)
    sink = np.zeros(len(F), bool)
    for b in tall:
        for i, (n, d, sh) in enumerate(b.faces):
            if sh != GROUND_SHADER or n[2] < 0.05:
                continue
            poly = np.array(mapfile.face_polygon(b, i))
            if len(poly) < 3:
                continue
            n = np.array(n)
            h = c @ n - d
            on = Outline(poly[:, :2]).contains_points(c[:, :2]) & (h > -2) & (h < TOP_CLEAR) & (up > 0.3)
            # rock brushes rising over this top, on it or beside it
            lo, hi = poly.min(0) - RISE, poly.max(0) + RISE
            near = np.zeros(len(F), bool)
            for r in risers:
                v = r.verts()
                if not ((v.min(0)[:2] < hi[:2]).all() and (v.max(0)[:2] > lo[:2]).all()) or \
                        (v @ n - d).max() < TOP_CLEAR:
                    continue
                k = np.nonzero(on)[0]
                N, D = np.array([f[0] for f in r.faces]), np.array([f[1] for f in r.faces])
                near[k[(c[k] @ N.T - D).max(1) <= RISE]] = True
            sink |= on & near
            top |= on & ~near
            # the sunk triangles' corners within TOP_CLEAR over the top go SINK under it
            # (and every copy of such a corner: the model's charts split its vertices, a copy left behind opened
            # a slit along the seam)
            ids = np.unique(F[on & near])
            ids = ids[P[ids] @ n - d < TOP_CLEAR]
            if len(ids):
                cand = np.nonzero(((P >= P[ids].min(0) - 0.01) & (P <= P[ids].max(0) + 0.01)).all(1))[0]
                where = {tuple(q) for q in np.round(P[ids], 3)}
                ids = cand[[tuple(q) in where for q in np.round(P[cand], 3)]]
            P[ids, 2] -= (P[ids] @ n - d + SINK) / n[2]
    V = V.copy()
    V[:, 0], V[:, 2], V[:, 1] = P[:, 0], -P[:, 1], P[:, 2]
    write_ply(ply, head, V, F[~top])
    print(f"rock triangles over the earth's tops of {len(tall)} rock brushes: {top.sum()} dropped, {sink.sum()} "
          f"sunk by rock standing on the tops")


SHARD = 22  # the foot runs into the earth about 20 units out of the rock face


def trim_shards(text, ply):
    """drops the rock model's triangles in the open over the earth (out of every brush of the earth, within SHARD
    of one) and more than SHARD units out of the rock: the fillets cliffs.py grows around other solids within the
    foot's radius of the rock stood up as rock shards around the mine's rails and sleepers and the frames' feet"""
    import mapfile
    world = mapfile.world_brushes(text)
    slabs = {b.span for b in dirt_topped(text)[0]}
    rock = [b for b in world if ROCK in b.shaders and b.span not in slabs and len(b.verts())]
    ground = [b for b in world if GROUND_SHADER in b.shaders and len(b.verts())]

    def out_of(p, brushes):
        best = np.full(len(p), np.inf)
        for b in brushes:
            v = b.verts()
            k = np.nonzero(((p >= v.min(0) - 3 * SHARD) & (p <= v.max(0) + 3 * SHARD)).all(1))[0]
            if len(k):
                N, D = np.array([f[0] for f in b.faces]), np.array([f[1] for f in b.faces])
                best[k] = np.minimum(best[k], (p[k] @ N.T - D).max(1))
        return best
    head, V, F = read_ply(ply)
    P = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)
    c = P[F].mean(1)
    g = out_of(c, ground)
    shard = (g > 0) & (g < SHARD) & (out_of(c, rock) > SHARD)
    write_ply(ply, head, V, F[~shard])
    print("rock shards over the earth dropped:", shard.sum())
    return int(shard.sum())


# where players are, the rock goes back to 1.1's walls: cliffs.py's surface lies iso units off the brushes and is
# pushed out further (reach's max in the tunnels, low near the ground) and its foot runs some 20 units over
# the floor, so the tunnels were narrower than 1.1's (the model 5 units in front of 1.1's walls at body height, 8
# at the feet, rock over 80% of the floor 10..20 units from a wall: ~/tmp/sgmaps/mine/clr/clear.py), while the
# collision stays 1.1's brushes. A vertex over a floor (any solid's top under the point 16 units out of the wall)
# at most CLEAR["band"][0] units high lies at most CLEAR["wall"] units out of the rock brushes, at its feet a small
# fillet: CLEAR["foot"][0] at the floor, down to the wall's at CLEAR["foot"][1] up; fading out over the band's
# second half to at most CLEAR["high"] units out (None: the rock over the players' heads keeps its shape); within
# CLEAR["tight"][1] of a wooden frame or ladder rail CLEAR["tight"][0] (1 unit into the brushes: the rails lie
# on 1.1's walls), fading to the rest by [2]; optional "gap" (reach, frac): in a slit narrower than reach at most
# frac of it; optional "drop" (reach, nz): a vertex facing up (normal z over nz) at most its limit over the rock
# top straight under it within reach (the stairs down from the bank street were a ramp 10..40 units over 1.1's
# steps). Edges whose middle stays CLEAR["edge"] over the limit are split. The surface is re-projected (axial UVs)
CLEAR = {"edge": 3.0, "wall": 2.0, "foot": (6.0, 8.0), "band": (160.0, 288.0), "high": None,
         "sample": 16.0, "tight": (-1.0, 8.0, 20.0), "drop": (48.0, 0.5)}


def solid_brushes(text, paks=PAKS, skip=("sky",)):
    """the world brushes players stand on or are stopped by and that are seen (opaque shaders, caulk), as
    cliffs.py takes them, without the sky"""
    import mapfile
    from buildings import Shaders, TOOL
    from cliffs import UNSEEN_TOOLS
    shaders = Shaders(paks)
    out = []
    for b in mapfile.world_brushes(text):
        if any(s in x for x in b.shaders for s in skip) or not len(b.verts()):
            continue
        seen = [s for s in b.shaders if not s.startswith(TOOL)]
        if (not seen and not all(s.startswith(UNSEEN_TOOLS) for s in b.shaders)) or \
                (seen and all(shaders.suitable(s) for s in seen)):
            out.append(b)
    return out


def split_edges(F, cut, values):
    """triangles F with the edges flagged in cut ((n, 3): edges a-b, b-c, c-a) halved, the triangles split to
    match; values: per-point arrays (n, ...) given the midpoints (the ends' mean)"""
    E = np.sort(np.stack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], 1), 2)
    # an edge cut in one triangle is cut in its neighbour too
    key = E[..., 0] * (len(values[0]) + 1) + E[..., 1]
    cut = np.isin(key, key[cut])
    edges, inv = np.unique(E[cut], axis=0, return_inverse=True)
    n = len(values[0])
    mid = np.full(cut.shape, -1)
    mid[cut] = n + inv.ravel()
    values = [np.concatenate([v, (v[edges[:, 0]] + v[edges[:, 1]]) / 2]) for v in values]
    out = [F[~cut.any(1)]]
    for i in np.nonzero(cut.any(1))[0]:
        a, b, c = F[i]
        m_ab, m_bc, m_ca = mid[i]
        k = (m_ab >= 0) + (m_bc >= 0) + (m_ca >= 0)
        if k == 3:
            out.append(np.array([[a, m_ab, m_ca], [m_ab, b, m_bc], [m_ca, m_bc, c], [m_ab, m_bc, m_ca]]))
            continue
        while m_ab < 0:  # the first cut edge as a-b
            a, b, c, m_ab, m_bc, m_ca = b, c, a, m_bc, m_ca, m_ab
        if k == 1:
            out.append(np.array([[a, m_ab, c], [m_ab, b, c]]))
        elif m_bc >= 0:
            out.append(np.array([[a, m_ab, c], [m_ab, b, m_bc], [m_ab, m_bc, c]]))
        else:
            out.append(np.array([[a, m_ab, m_ca], [m_ab, b, c], [m_ab, c, m_ca]]))
    return np.vstack(out), values


def clearance(ply, rock, solids, tex, cfg=None, report=print, tight=()):
    """moves the rock model's vertices (PLY, y up) back toward the rock brushes rock (mapfile brushes) where they
    stand over a floor of the solids within cfg["band"]; writes the PLY anew (welded, renormalised, axial UVs with
    tex = cliffs.py's {"size", "tex"}). tight: boxes (min, max) of wooden frames and rails against the rock, within
    cfg["tight"][1] units of which the rock lies at most cfg["tight"][0] out (fading to the rest at [2]): a rail a
    few units off a slanted wall stays in front of it. Returns how many vertices moved"""
    import cliffs
    from scipy import ndimage
    from scipy.spatial import cKDTree
    from terrain import normals, write_ply as write_terrain_ply
    cfg = cfg or CLEAR
    head, V, F = read_ply(ply)
    P = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)
    key = np.round(P, 2)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    W, alpha, F = P[first].copy(), V[first, 11] / 255, inv[F]
    planes = [cliffs.planes_of(b, True) for b in rock]
    box = np.array([np.r_[b.verts().min(0), b.verts().max(0)] for b in rock])

    def out_of_rock(p, reach=64):
        best, nrm = np.full(len(p), np.inf), np.zeros((len(p), 3))
        for i, (N, D) in enumerate(planes):
            k = np.nonzero(((p >= box[i, :3] - reach) & (p <= box[i, 3:] + reach)).all(1))[0]
            if not len(k):
                continue
            s = p[k] @ N.T - D
            j = s.argmax(1)
            m = s[np.arange(len(k)), j]
            better = m < best[k]
            best[k[better]], nrm[k[better]] = m[better], N[j[better]]
        return best, nrm

    # the solids as a distance field (8 units, exact on the brushes with the box bevels): floors by sphere tracing
    step, margin = 8.0, 48.0
    allv = np.vstack([b.verts() for b in solids if len(b.verts())])
    origin = np.floor((allv.min(0) - margin) / step) * step
    shape = tuple((np.ceil((allv.max(0) + margin - origin) / step) + 1).astype(int))
    S = np.full(shape, margin, np.float32)
    cliffs.brush_field(S, origin, step, solids, margin, True)
    field = lambda q: ndimage.map_coordinates(S, ((q - origin) / step).T, order=1, mode="nearest")  # noqa: E731
    d, n = out_of_rock(W)
    far = ~np.isfinite(d)
    d[far], n[far] = 0, [0, 0, 1]
    e = W - n * d[:, None] + n * cfg["sample"]
    z = e.copy()
    z[:, 2] += 24
    free = field(z) > 0.5
    floor = np.full(len(W), np.nan)
    live = free & ~far
    for _ in range(80):
        f = field(z)
        hit = live & (f <= 0.5)
        floor[hit] = z[hit, 2] - f[hit]
        live &= ~hit & (e[:, 2] + 24 - z[:, 2] < 360)
        if not live.any():
            break
        z[live, 2] -= np.maximum(f[live], 1.0)
    h = W[:, 2] - floor
    known = ~np.isnan(h)
    if known.any() and (~known).any():
        dist, j = cKDTree(W[known]).query(W[~known], distance_upper_bound=48)
        ok = np.isfinite(dist)
        h[np.nonzero(~known)[0][ok]] = h[np.nonzero(known)[0][j[ok]]]
    before = W.copy()
    lo, hi = cfg["band"]
    w = np.where(np.isnan(h), 0, 1 - cliffs.smoothstep(lo, hi, np.nan_to_num(h, nan=1e9)))
    w[far] = 0
    f0, f1 = cfg["foot"]
    c = cfg["wall"] + (f0 - cfg["wall"]) * np.clip((f1 - np.nan_to_num(h)) / f1, 0, 1)
    if cfg.get("high") is not None:
        # over the band (or over no floor at all) at most "high" out: the limit grows from the wall's to it
        c = c * w + cfg["high"] * (1 - w)
        w = np.where(far, 0, 1.0)
    if cfg.get("gap"):
        # narrow slits between two walls (the sky seen through them): out from the nearest wall, where another
        # rock brush lies within reach, the rock stands at most frac of the gap between the two out
        reach, frac = cfg["gap"]
        d0, Vn = out_of_rock(W)  # out from the nearest wall, across the slit
        hit = np.full(len(W), np.inf)
        for i, (Nb, Db) in enumerate(planes):
            k = np.nonzero(((W >= box[i, :3] - reach) & (W <= box[i, 3:] + reach)).all(1) & ~far)[0]
            if not len(k):
                continue
            num, den = Db[None] - W[k] @ Nb.T, Vn[k] @ Nb.T
            with np.errstate(divide="ignore", invalid="ignore"):
                t = num / den
            enter = np.where(den < -1e-6, t, -np.inf).max(1)
            leave = np.where(den > 1e-6, t, np.inf).min(1)
            ok = ((np.abs(den) > 1e-6) | (num >= 0)).all(1) & (enter <= leave) & (enter > 0.5) & (enter < reach)
            hit[k[ok]] = np.minimum(hit[k[ok]], enter[ok])
        g = np.isfinite(hit) & (d0 > -0.5)
        c[g] = np.minimum(c[g], frac * (hit[g] + np.maximum(d0[g], 0)))
        w[g] = 1.0
        report(f"clearance: {int(g.sum())} rock vertices in slits narrower than {reach} units")
    held = np.zeros(len(W), bool)  # at the frames: these go back in full, folds or not
    for lo_, hi_ in tight:
        t0, t1, t2 = cfg["tight"]
        dist = np.linalg.norm(np.maximum(np.maximum(lo_ - W, W - hi_), 0), axis=1)
        near = dist < t2
        held |= dist < t1
        c[near] = np.minimum(c[near], t0 + (c[near] - t0) * cliffs.smoothstep(t1, t2, dist[near]))
        w[near & ~far] = np.maximum(w[near & ~far], 1 - cliffs.smoothstep(t1, t2, dist[near & ~far]))

    splanes = [cliffs.planes_of(b, True) for b in solids if len(b.verts())]
    sbox = np.array([np.r_[b.verts().min(0), b.verts().max(0)] for b in solids if len(b.verts())])

    def top_below(p, reach, planes, box):
        # the highest brush top straight under each point within reach (nan: none)
        top = np.full(len(p), np.nan)
        for i, (Nb, Db) in enumerate(planes):
            k = np.nonzero(((p[:, :2] >= box[i, :2]) & (p[:, :2] <= box[i, 3:5])).all(1) &
                           (p[:, 2] >= box[i, 5]) & (p[:, 2] - reach <= box[i, 5]))[0]
            if not len(k):
                continue
            num, den = Db[None] - p[k] @ Nb.T, -Nb[:, 2][None].repeat(len(k), 0)
            with np.errstate(divide="ignore", invalid="ignore"):
                t = num / den
            enter = np.where(den < -1e-6, t, -np.inf).max(1)
            leave = np.where(den > 1e-6, t, np.inf).min(1)
            ok = ((np.abs(den) > 1e-6) | (num >= 0)).all(1) & (enter <= leave) & (enter >= 0) & (enter < reach)
            z = p[k[ok], 2] - enter[ok]
            top[k[ok]] = np.fmax(top[k[ok]], z)
        return top

    def nearest_top(p, reach=64):
        # the top of the rock brush nearest to each point (out_of_rock's)
        best, top = np.full(len(p), np.inf), np.full(len(p), np.inf)
        for i, (N, D) in enumerate(planes):
            k = np.nonzero(((p >= box[i, :3] - reach) & (p <= box[i, 3:] + reach)).all(1))[0]
            if len(k):
                m = (p[k] @ N.T - D).max(1)
                better = m < best[k]
                best[k[better]], top[k[better]] = m[better], box[i, 5]
        return top

    def rock_below(p, reach):
        # the rock top under each point where it is the first solid under it (not rock under a dirt floor) and
        # the brush nearest to the point ends at most a step (24) over it (a step's riser, not a wall's foot)
        top, first = top_below(p, reach, planes, box), top_below(p, reach, splanes, sbox)
        return np.where((top >= first - 0.5) & (p[:, 2] >= nearest_top(p) - 24), top, np.nan)

    def move(P0):
        P1 = P0.copy()
        if cfg.get("drop"):
            # over steps the nearest brush is the riser beside: moved toward it, the rock stayed a ramp over the
            # lower step and its vertices bunched at the riser. First a vertex facing up comes down to the rock
            # top under it (within reach) plus its limit
            reach, nz = cfg["drop"]
            up = normals(P0, F)[:, 2] > nz
            top = rock_below(P1, reach)
            go = up & (w > 0) & np.isfinite(top) & (P1[:, 2] > top + c)
            P1[go, 2] -= w[go] * (P1[go, 2] - top[go] - c[go])
        for _ in range(3):
            d, n = out_of_rock(P1)
            go = (w > 0) & np.isfinite(d) & (d > c)
            P1[go] -= n[go] * (w[go] * (d[go] - c[go]))[:, None]
        return P1

    # where the corners alone can't follow 1.1's walls (cliffs.py's decimation leaves flat stretches in
    # triangles up to 90 units long: one stood across a ladder's rail in a wall's corner), the edges whose middle
    # stays more than cfg["edge"] over its limit (at the frames 1) are halved, from the model as it was, and
    # all moves anew
    n0 = len(F)
    for _ in range(6):
        W = move(before)
        E = np.sort(np.stack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], 1), 2)
        a_, b_ = E[..., 0], E[..., 1]
        mid = ((W[a_] + W[b_]) / 2).reshape(-1, 3)
        dm, _ = out_of_rock(mid)
        over = dm.reshape(a_.shape) - (c[a_] + c[b_]) / 2
        if cfg.get("drop"):
            up = normals(before, F)[:, 2] > cfg["drop"][1]
            dz = (mid[:, 2] - rock_below(mid, cfg["drop"][0])).reshape(a_.shape) - (c[a_] + c[b_]) / 2
            over = np.where(up[a_] & up[b_] & np.isfinite(dz), np.fmax(over, dz), over)
        tol = np.where(held[a_] | held[b_], 1.0, cfg["edge"])
        cut = (np.maximum(w[a_], w[b_]) > 0.5) & (over > tol) & \
            (np.linalg.norm(before[a_] - before[b_], axis=2) > 4)
        if not cut.any():
            break
        F, (before, alpha, c, w, held) = split_edges(F, cut, [before, alpha, c, w, held.astype(float)])
        held = held > 0
    W = move(before)
    fn0 = np.cross(before[F[:, 1]] - before[F[:, 0]], before[F[:, 2]] - before[F[:, 0]])
    report(f"clearance: {len(F) - n0} triangles more where edges stood over 1.1's walls")
    # a bulge pulled back onto two planes folds where they meet (triangles turned over, holes in the rock when
    # dropped): the vertices of a turned triangle go part of the way back, until none turns (not at the frames)
    for _ in range(16):
        fn = np.cross(W[F[:, 1]] - W[F[:, 0]], W[F[:, 2]] - W[F[:, 0]])
        flipped = np.einsum("ij,ij->i", fn, fn0) < 0
        if not flipped.any():
            break
        k = np.unique(F[flipped])
        k = k[~held[k]]
        if not len(k):
            break
        W[k] = before[k] + 0.6 * (W[k] - before[k])
    moved = np.linalg.norm(W - before, axis=1) > 0.05
    fn = np.cross(W[F[:, 1]] - W[F[:, 0]], W[F[:, 2]] - W[F[:, 0]])
    area = np.linalg.norm(fn, axis=1) / 2
    flipped = np.einsum("ij,ij->i", fn, fn0) < 0
    # with "gap", a web across a narrow slit (cliffs.py's surface closed over it): its corners lie on two
    # opposite walls and it faces neither; it goes, the slit opens as in 1.1
    _, nv = out_of_rock(W)
    facing = np.minimum.reduce([np.einsum("ij,ij->i", nv[F[:, i]], nv[F[:, j]])
                                for i, j in ((0, 1), (1, 2), (2, 0))])
    un = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-9)
    across = np.abs(np.einsum("ij,ikj->ik", un, nv[F])).max(1) < 0.5
    web = (facing < -0.5) & across & (w[F].max(1) > 0.5) & bool(cfg.get("gap"))  # (acute inside corners alike)
    bad = (area < 0.02) | flipped | web
    report(f"clearance: {int(web.sum())} triangles across slits dropped, {int(flipped.sum())} turned ones")
    F = F[~bad]
    used = np.unique(F)
    remap = np.full(len(W), -1)
    remap[used] = np.arange(len(used))
    W, alpha, F = W[used], alpha[used], remap[F]
    N = normals(W, F)
    akey = {tuple(q): a for q, a in zip(np.round(W, 3), alpha)}
    v, f, uv, nn = cliffs.axial_uv(W, F, N, tex["size"], tex["tex"])
    a = np.array([akey[tuple(q)] for q in np.round(v, 3)])
    write_terrain_ply(ply, v, f, uv, a, nn)
    report(f"clearance: {int(moved.sum())} of {len(moved)} rock vertices moved back toward 1.1's walls (mean "
           f"{np.linalg.norm(W - before[used], axis=1).mean():.2f}), {int(bad.sum())} triangles squashed or "
           f"turned dropped, {len(f)} left")
    return int(moved.sum())


LADDER = "sg_wood1/wood_ladder1b"
NICHE = (8, 24)  # full within 8 units of a ladder's outline, fading out over 24 more


def ladder_niches(text, ply):
    """the rock model laid back flat onto the rock's brush face behind each upright ladder (its rungs, an alpha
    texture, on a brush 4 units in front of the rock): the model's surface lies iso units out from the union of the
    rock and the solids around it, ladders included, and is pushed out further, so it swallowed the rungs. The
    vertices in front of the face within NICHE[0] of the ladder's outline go back to half a unit in front of
    it (normals to the face's), fading to unchanged over NICHE[1]"""
    import mapfile
    world = mapfile.world_brushes(text)
    rock = [b.verts() for b in world if ROCK in b.shaders and len(b.verts())]
    head, V, F = read_ply(ply)
    P = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)
    Nq = np.stack([V[:, 3], -V[:, 5], V[:, 4]], 1)
    moved = 0
    for b in world:
        v = b.verts()
        if LADDER not in b.shaders or not len(v):
            continue
        lo, hi = v.min(0), v.max(0)
        size = hi - lo
        if size[2] < 64 or size[:2].min() > 8:
            continue  # not upright (the track's sleepers use the same texture)
        a = int(np.argmin(size[:2]))
        o = [k for k in range(3) if k != a]

        def rock_at(x):
            return any(r[:, a].min() - 0.5 <= x <= r[:, a].max() + 0.5 and
                       all(r[:, k].min() < hi[k] and r[:, k].max() > lo[k] for k in o) for r in rock)
        sides = [s for s, x in ((1, hi[a] + 0.5), (-1, lo[a] - 0.5)) if rock_at(x)]
        if not sides:
            continue
        s = sides[0]
        face = hi[a] if s > 0 else lo[a]
        out = np.maximum(np.maximum(lo[o] - P[:, o], P[:, o] - hi[o]), 0).max(1)  # outside the outline
        w = 1 - np.clip((out - NICHE[0]) / NICHE[1], 0, 1)
        front = (face - P[:, a]) * s  # how far in front of the face (positive: in the open)
        sel = (w > 0) & (front > 0.5) & (front < 48)
        target = face - s * 0.5
        P[sel, a] += w[sel] * (target - P[sel, a])
        n = np.zeros(3)
        n[a] = -s
        Nq[sel] = Nq[sel] * (1 - w[sel, None]) + n * w[sel, None]
        Nq[sel] /= np.maximum(np.linalg.norm(Nq[sel], axis=1, keepdims=True), 1e-9)
        moved += int(sel.sum())
        print("ladder", lo.round(), hi.round(), "face", "xy"[a], face, "vertices laid back", int(sel.sum()))
    V = V.copy()
    V[:, 0], V[:, 2], V[:, 1] = P[:, 0], -P[:, 1], P[:, 2]
    V[:, 3], V[:, 5], V[:, 4] = Nq[:, 0], -Nq[:, 1], Nq[:, 2]
    write_ply(ply, head, V, F)
    return moved


FRAME = "sg_wood1/wood_crate"
FRAME_FADE = (3, 12)  # full within 3 units of a frame's box, fading out at 12
FRAME_OUT = 12  # vertices further out of the rock are the fillet on other solids (kept within the foot's radius)


def ladder_rails(world):
    """spans of the brushes beside the upright ladders' rung brushes (the rails, 1.1's wood_wood15): frames too,
    the rock swallowed the rail of mine3's ladder that stands a few units out of the slanted side wall"""
    ladders = []
    for b in world:
        v = b.verts()
        if LADDER in b.shaders and len(v) and np.ptp(v[:, 2]) >= 64 and np.ptp(v[:, :2], 0).min() <= 8:
            ladders.append((v.min(0), v.max(0)))
    rails = set()
    for b in world:
        v = b.verts()
        if not len(v) or ROCK in b.shaders or LADDER in b.shaders or not set(b.shaders) - {"common/nodraw"}:
            continue
        if any((v.min(0) <= hi + 1).all() and (v.max(0) >= lo - 1).all() for lo, hi in ladders) and \
                np.ptp(v[:, 2]) >= 64 and np.ptp(v[:, :2], 0).max() <= 8:
            rails.add(b.span)
    return rails


def frames(text, ply):
    """the rock model laid back onto the rock brushes around the wooden frames set against, into or a few units
    off the rock (the mine's posts and lintels, of 1.1's wood_crate, and the ladders' rails): the model wraps the
    union of the rock and the solids around it and is pushed out, so it hung over the lintel at mine1's tunnel
    mouth and ate the frames' edges. Vertices within FRAME_FADE[0] of such a frame's box that lie more than half a
    unit out of the rock go back to half a unit out (along the normal of the rock face they lie furthest out of),
    fading to unchanged at FRAME_FADE[1]; not those sunk into the frame or more than FRAME_OUT out of the rock (the
    fillet over the frames and other solids). What then still lies on a frame (within 2 units of its brush) and
    more than 2 units out of the rock goes half a unit into the frame. Returns the frames' boxes (min, max)"""
    import mapfile
    world = mapfile.world_brushes(text)
    slabs = {b.span for b in dirt_topped(text)[0]}
    rock = [b for b in world if ROCK in b.shaders and b.span not in slabs and len(b.verts())]
    box = np.array([np.r_[b.verts().min(0), b.verts().max(0)] for b in rock])
    planes = [(np.array([n for n, _, _ in b.faces]), np.array([d for _, d, _ in b.faces])) for b in rock]

    def out_of_rock(p, near):
        """(how far each point lies out of the union of the rock brushes near, the face normal it lies out of)"""
        best, nrm = np.full(len(p), np.inf), np.zeros((len(p), 3))
        for i in near:
            N, D = planes[i]
            s = p @ N.T - D
            j = s.argmax(1)
            m = s[np.arange(len(p)), j]
            k = m < best
            best[k], nrm[k] = m[k], N[j[k]]
        return best, nrm

    head, V, F = read_ply(ply)
    P = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)
    Nq = np.stack([V[:, 3], -V[:, 5], V[:, 4]], 1)
    moved, n_frames, found = np.zeros(len(P), bool), 0, []
    rails = ladder_rails(world)
    for b in world:
        v = b.verts()
        if not len(v) or not (FRAME in b.shaders or b.span in rails):
            continue
        lo, hi = v.min(0), v.max(0)
        reach = FRAME_FADE[1] + 40
        near = np.nonzero((box[:, :3] <= hi + reach).all(1) & (box[:, 3:] >= lo - reach).all(1))[0]
        if not len(near) or out_of_rock(v, near)[0].min() > FRAME_OUT:
            continue  # not against the rock (some posts stand a few units off it: mine5's first frame)
        N, D = np.array([f[0] for f in b.faces]), np.array([f[1] for f in b.faces])
        found.append((lo, hi, N, D, near))
        cand = np.nonzero(((P >= lo - FRAME_FADE[1]) & (P <= hi + FRAME_FADE[1])).all(1))[0]
        dist = (P[cand] @ N.T - D).max(1)  # out of the frame's brush (some lintels are slanted)
        w = np.zeros(len(P))
        w[cand] = 1 - np.clip((dist - FRAME_FADE[0]) / (FRAME_FADE[1] - FRAME_FADE[0]), 0, 1)
        sel = cand[(w[cand] > 0) & (dist > -0.25)]
        sel = sel[out_of_rock(P[sel], near)[0] <= FRAME_OUT]
        q = P[sel].copy()
        n = Nq[sel].copy()
        for _ in range(3):
            s, nrm = out_of_rock(q, near)
            k = s > 0.5
            q[k] -= nrm[k] * (s[k] - 0.5)[:, None]
            n[k] = nrm[k]
        go = np.linalg.norm(q - P[sel], axis=1) > 0.01
        sel, q, n, ws = sel[go], q[go], n[go], w[sel[go], None]
        P[sel] += ws * (q - P[sel])
        Nq[sel] = Nq[sel] * (1 - ws) + n * ws
        Nq[sel] /= np.maximum(np.linalg.norm(Nq[sel], axis=1, keepdims=True), 1e-9)
        moved[sel] = True
        n_frames += len(sel) > 0
    # what still lies on a frame and off the rock is the model's skin over the frame: into the frame with it
    # (taking its triangles out bared the void behind the hidden rock brushes between a lintel's top and the
    # ceiling)
    skin = np.zeros(len(P), bool)
    for lo, hi, N, D, near in found:
        k = np.nonzero(((P >= lo - 2) & (P <= hi + 2)).all(1))[0]
        k = k[((P[k] @ N.T - D).max(1) < 2) & ~moved[k]]
        k = k[out_of_rock(P[k], near)[0] > 2]
        for _ in range(3):
            s = P[k] @ N.T - D
            j = s.argmax(1)
            m = s[np.arange(len(k)), j]
            go = m > -0.5
            P[k[go]] -= N[j[go]] * (m[go] + 0.5)[:, None]
        skin[k] = True
    V = V.copy()
    V[:, 0], V[:, 2], V[:, 1] = P[:, 0], -P[:, 1], P[:, 2]
    V[:, 3], V[:, 5], V[:, 4] = Nq[:, 0], -Nq[:, 1], Nq[:, 2]
    write_ply(ply, head, V, F)
    print(f"frames against the rock: {n_frames}, rock vertices laid back: {moved.sum()}, into the frames: "
          f"{skin.sum()}")
    return [(lo, hi) for lo, hi, _, _, _ in found]


def lamp_boxes(text):
    """{centre of a glass_lamp brush (rounded): (its min, its max)}, in the world and in func_flare entities"""
    import re
    import mapfile
    boxes = {}
    for e in re.split(r"(?=// entity \d+\n)", text)[1:]:
        if not ('"worldspawn"' in e[:200] or '"func_flare"' in e[:200]):
            continue
        for m in mapfile.BRUSH.finditer(e):
            b = mapfile.Brush(m.group(0), (m.start(), m.end()))
            if "sg_glass/glass_lamp" in b.shaders:
                v = b.verts()
                boxes[tuple(int(round(q)) for q in (v.min(0) + v.max(0)) / 2)] = (v.min(0), v.max(0))
    return boxes


def lamp_points(text, bsp):
    """{lamp: one point by it}: LAMP_DROP units under the lamp's box, else as far beside it, the first such point
    in 1.1's map (a vis cluster) and outside every lamp box; where lampprobe.py measures each lamp"""
    from cliffs import clusters
    boxes = lamp_boxes(text)
    out = {}
    for c, (lo, hi) in boxes.items():
        h = (hi - lo) / 2 + LAMP_DROP
        cands = [np.array(c) + o for o in ([0, 0, -h[2]], [h[0], 0, 0], [-h[0], 0, 0], [0, h[1], 0], [0, -h[1], 0])]
        ok = [p for p, k in zip(cands, clusters(bsp, np.array(cands))) if k >= 0 and
              not any((p >= a - 1).all() and (p <= z + 1).all() for a, z in boxes.values())]
        assert ok, c
        out[c] = np.round(ok[0])
    return out


def lamp_lights(text, bsp):
    """{lamp: its lights}: LAMP_SIDE units out from each of the box's four glass sides at its middle's height, those
    in 1.1's map (a vis cluster) and outside every lamp box (a side against a wall has none), as 1.1's glass lit
    out of its sides (q3map_surfacelight): the mine's boxes sit on the ceilings and lit them around the box"""
    from cliffs import clusters
    boxes = lamp_boxes(text)
    out = {}
    for c, (lo, hi) in boxes.items():
        h = (hi - lo) / 2 + LAMP_SIDE
        cands = [np.array(c, float) + o for o in ([h[0], 0, 0], [-h[0], 0, 0], [0, h[1], 0], [0, -h[1], 0])]
        ok = [p for p, k in zip(cands, clusters(bsp, np.array(cands))) if k >= 0 and
              not any((p >= a - 1).all() and (p <= z + 1).all() for a, z in boxes.values())]
        assert ok, c
        out[c] = [np.round(p) for p in ok]
    return out


# the stairs down from the bank street end in a passage (x 368..640 between the rock at y 1120 and 1216, under the
# street at z -8) whose walls cliffs.py's surface leaves open from z -30 up (open edges along z -30 in
# cliffs_raw.ply; from the stairs the void showed through): there 1.1's rock faces stay seen, behind the model
ROCK_SEEN = [((360, 1112, -72), (648, 1224, -4))]


def rock_seen(b, i):
    """whether face i of brush b (a rock face) stays seen: its polygon meets a ROCK_SEEN box"""
    n, d, _ = b.faces[i]
    v = b.verts()
    v = v[np.abs(v @ np.asarray(n, float) - d) < 0.1]
    return len(v) > 2 and any((v.min(0) < hi).all() and (v.max(0) > lo).all() for lo, hi in ROCK_SEEN)


def base_edit(text, work):
    """the decompiled map with the rock's and the ground's top faces unseen, a box of caulk around it and the
    author's credit"""
    import mapfile
    world = mapfile.world_brushes(text)
    n = sum(1 for b in world if ROCK in b.shaders)
    assert n == COUNTS["rock"], n
    tops = [b for b in world if any(sh == GROUND_SHADER and n[2] > 0.05 for n, _, sh in b.faces)]
    assert len(tops) == COUNTS["ground"], len(tops)
    slabs = {b.span for b in dirt_topped(text)[0]}
    hidden = {}
    for b in world:
        faces = {i for i, (n, _, sh) in enumerate(b.faces)
                 if (sh == ROCK and b.span not in slabs and not rock_seen(b, i)) or
                 (n[2] > 0.05 and sh == GROUND_SHADER)}
        if faces:
            hidden[b.span] = C.hide_faces(b, faces)
    text = C.replace_brushes(text, [], hidden)
    # the buildings' brushes become unseen and trans (detail): a box of caulk around everything keeps the map
    # closed, flush with the outermost brushes
    v = np.vstack([b.verts() for b in world if len(b.verts())])
    at = text.rindex("}", 0, text.index("// entity 1"))
    text = text[:at] + C.box_hull(v.min(0), v.max(0), 16) + text[at:]
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    return text.replace(old, f'"message" "{MESSAGE}"', 1)


def models(work):
    import mapfile
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_decompiled.map"
    bsp = work / f"orig/{NAME}.bsp"
    blender = C.blender
    text = src.read_text()
    blender(work, "cliffs", dict(CLIFFS_CFG, map=str(cliffs_map(text, work)), out=str(out), paks=PAKS,
                                 bsp=str(bsp)))
    shutil.copy(out / "cliffs.ply", work / "cliffs_raw.ply")  # cliffs.py's own, for trying the steps below
    clear_rock(text, out / "cliffs.ply")
    ladder_niches(text, out / "cliffs.ply")
    boxes = frames(text, out / "cliffs.ply")
    trim_shards(text, out / "cliffs.ply")
    slabs = {b.span for b in dirt_topped(text)[0]}
    rock = [b for b in mapfile.world_brushes(text) if ROCK in b.shaders and b.span not in slabs and len(b.verts())]
    clearance(out / "cliffs.ply", rock, solid_brushes(text), CLIFFS_CFG["tex"], tight=boxes)
    blender(work, "ground", dict(GROUND_CFG, map=str(src), out=str(out), paks=PAKS))
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(src.read_text(), work))
    blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=PAKS, fields=None))
    bld = json.loads((out / "buildings.json").read_text())
    clips = [b for b in mapfile.world_brushes(src.read_text()) if set(b.shaders) == {"common/botclip"}]
    gone = [F.cull_outside(out / m["model"], bsp, clips) for m in bld["models"]]
    print("buildings: dropped %d of %d triangles outside the map" % tuple(map(sum, zip(*gone))))


def unshadowed_patches(text):
    """the worldspawn's patches (cacti, arches, barrels, rails) moved into a func_group that casts no shadow
    (q3map2 merges it into the world): 1.1 was lit without -patchshadows, so they cast none in 1.1; build.py
    lights with it (br_santacruz's unshadowed_patches)"""
    end = text.rindex("}", 0, text.index("// entity 1"))
    pat = re.compile(r"[ \t]*(?://[^\n]*\n[ \t]*)?\{\s*patchDef2\s*\{[^{}]*\}\s*\}\n?")
    found = list(pat.finditer(text, 0, end))
    assert len(found) == COUNTS["patches"], len(found)
    group = "".join(m.group(0) for m in found)
    for m in reversed(found):
        text = text[:m.start()] + text[m.end():]
    return text + '{\n"classname" "func_group"\n"_castshadows" "0"\n' + group + "}\n"


def edit(text, work):
    import mapfile
    lights = lamp_lights(text, work / f"orig/{NAME}.bsp")
    assert len(lights) == COUNTS["lamps"] and set(lights) == set(LAMPS), len(lights)
    text = base_edit(text, work)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    bld = json.loads((out / "buildings.json").read_text())
    spans = {tuple(s) for s in bld["brushes"]}
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    hidden = {s: C.hide(brushes[s].text, {x for x in brushes[s].shaders if not x.startswith("common/")})
              for s in spans}
    text = C.replace_brushes(text, [], hidden)
    flames = [b for b in mapfile.world_brushes(text) if FLAME in b.shaders]
    assert len(flames) == 2, len(flames)
    text = C.replace_brushes(text, [], {b.span: b.text.replace(" common/nodraw ", f" {HIDDEN}{FLAME} ")
                                        for b in flames})
    windows = window_lights(text)
    assert len(windows) == COUNTS["windows"], len(windows)
    at = text.rindex("}", 0, text.index("// entity 1"))
    text = text[:at] + "".join(windows) + text[at:]
    if MINLIGHT:
        old = '"_minLight" "13"'
        assert old in text
        text = text.replace(old, f'"_minLight" "{MINLIGHT}"', 1)
    # compile-only shaders of the hidden brushes: solid, unseen; the rock's and the ground's stay opaque (their
    # brushes seal the map and shade it as in 1.1, the models lie on or a few units in front of them), the rest
    # trans without a shadow (the models cast it)
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    opaque = {HIDDEN + ROCK, HIDDEN + GROUND_SHADER}
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    # q3map2 keeps a shader's first definition in readdir order, not by name: the window copies' game
    # definitions (drawing nothing) stay out of the compile's scripts, so only the emitting ones are there
    (scripts / f"sgmaps_{NAME}.shader").write_text(GAME_SHADERS.replace(window_shaders(False), ""))
    (scripts / f"aa_{NAME}_glass.shader").write_text(GLASS_COMPILE + window_shaders(True) + flame_compile())
    (scripts / f"aa_{NAME}_sky.shader").write_text(SKY_COMPILE)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n" + ("" if s in opaque else "\tsurfaceparm trans\n") + "}\n"
        for s in used))
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    ents = [dict(lit, model=f"{path}/cliffs.ply", _remap=f"*;{CLIFFS}", _receiveshadows="1"),
            dict(lit, model=f"{path}/ground.ply", _remap=f"*;textures/{GROUND}", _receiveshadows="1")]
    for m in bld["models"]:
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}"))
    for c, points in lights.items():
        s = LAMPS[c] / len(points)
        for x, y, z in points if s else []:
            ents.append({"classname": "light", "origin": f"{x:g} {y:g} {z:g}", "light": f"{s:g}",
                         "_color": LAMP_COLOUR})
    for (x, y, z), s in OIL_LAMPS.items():
        ents.append({"classname": "light", "origin": f"{x} {y} {z}", "light": f"{s:g}", "_color": OIL_COLOUR})
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    return unshadowed_patches(text)


def package(work, out):
    """the game shaders go into the package with the map (build.py's package stage mends the patches' deluxe
    luxels)"""
    (out / "scripts").mkdir(exist_ok=True)
    (out / "scripts" / f"sgmaps_{NAME}.shader").write_text(GAME_SHADERS)
