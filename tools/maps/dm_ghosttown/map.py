"""dm_ghosttown ("Ghost Town made by !NuB!Donut & !NuB!muffin"): the steps tools/maps/build.py runs for this map.
A fan map: 1.1 ships it in included_fanpak0.pk3 (build.py finds it there), with br_ghosttown (br_ghosttown/map.py
loads this recipe).

A deserted farming town by night under a low moon from the south: wooden houses and barns of joekari's planks with
shingle roofs, a stone hall with a tiled roof, a white stone church in a fenced graveyard with a crypt under it, a
cornfield, a railway along the south edge. The ground is large flat brushes of 1.1's long grass
(sg_grass/grass_mc3) with low hills of the same round the town; their tops become one model on the old faces with
the dry grass of the same set (grass_mc1) blended in broad patches and the normals averaged over the facets
(ground.py). The opaque brushwork of the houses, the church, the fences and the crypt becomes bevelled models with
corner boards on wooden walls, raised crate frames and weathered roofs (buildings.py). 1.1's models that
decompiling loses (the graves, crosses and skeletons, the furniture, the farm animals, tools, candles) come back
from its BSP (lostmodels.py). The cornfield, the doors and windows (func_door_rotating, func_breakable) and all
other entities keep their brushes and keys; the patches cast no shadow, as in 1.1's compile. Brushes a model
replaces stay as unseen collision. The light is fitted to 1.1's lightmaps: the moon, a blue light from overhead for
the sky's colour and the floor of the light as compile-only settings, the lamps and flames as point lights
calibrated one by one, the cornfield lit through as in 1.1. The original authors stay credited in the map's
message.

Helpers come from the maps of the same kind (loaded by path, not copied): dm_canyon and with it br_farm and
br_cobber (blender, hide, cull_outside), br_elpaso (end_of_world), br_santacruz (patches without shadow).
"""
import importlib.util, json, re, shutil

from pathlib import Path

import numpy as np

NAME = "dm_ghosttown"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "Ghost Town made by !NuB!Donut & !NuB!muffin"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
COUNTS = {"grass": 50, "model_clips": 416, "patches": 34}
LIGHT_FLOOR = 9.9  # 1.1's lightmap floor (build.py's light check; 1.1's _minLight 10)


def load(name):
    """another map's recipe, for its helpers"""
    spec = importlib.util.spec_from_file_location(f"map_{name}_helpers", TOOLS / f"{name}/map.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


CN = load("dm_canyon")
# br_farm (image, cull_outside), br_cobber (blender, hide, hide_faces, replace_brushes, box_hull)
F, C = CN.F, CN.C
EP = load("br_elpaso")  # end_of_world
SC = load("br_santacruz")
PAKS = CN.PAKS

GRASS = "sg_grass/grass_mc3"
SKY = "sg_sky/danight"
UNDER = "joekari_stone/stone_alamofloor4"

# the ground: 1.1's long grass with the dry grass of its set (grass_mc1) in broad patches, against the tiling
GROUND = "textures/sg_grass/sgmaps_ghosttown_grass"
GROUND_SECOND = "sg_grass/grass_mc1"
GROUND_CFG = {"name": "grass", "shaders": [GRASS], "cell": 48, "smooth": 50, "smooth_radius": 96,
              "blend": {"noise": [[700, 1.0], [260, 0.6], [90, 0.3]], "bias": 0.9, "softness": 0.3}}

# roofs (up faces high up, ranked by area): (1.1 shader, weathered copy, normal map or None); no normal maps:
# Daemon draws 1.1's own surfaces of the same textures beside them without one
ROOFS = [("sg_wood3/wood_roof2", "sg_wood3/sgmaps_ghosttown_roof2", None),
         ("sg_wood3/wood_roof002", "sg_wood3/sgmaps_ghosttown_roof002", None),
         ("sg_wood3/wood_roof003", "sg_wood3/sgmaps_ghosttown_roof003", None)]

WOOD_WALL = r"^joekari_wood/wood_(alamo1a|alamo1b|planks2)$|^trainmap/wood_4$"
BUILDINGS = {
    "bevel_min_edge": 16, "fast_occlusion": True, "position_seed": True,
    # the ground stays brushes (its tops unseen, a model on them)
    "skip_shaders": [GRASS],
    "not_occluders": ["common/weapclip", "common/nodraw", "common/ladder", "common/donotenter",
                      "joekari_q3map/hintskip"],
    # corner and door boards of the town's own dark planks (joekari's wood_alamo1b, the barns' walls: a plank every
    # ~51 of its 512 texels, column 125 in the middle of one); dm_fort's pale wood_wood28c stood out on every dark
    # barn's corner like a fresh post. The painted windows (donut/window_1) have 1.1's frame brushes round them:
    # no boards
    "trim": {"shader": "joekari_wood/wood_alamo1b", "scale": 0.25, "plank": 125, "min_corner_face": 6},
    "window": r"^$", "door": r"^donut/door$|^trainmap/door2?$|alamodoor",
    "wall": WOOD_WALL,
    "not_wall": r"crate|door|window|roof|furniture|ladder|fence|filling|shelf|food|sign",
    "weather": {"shaders": {a: b for a, b, _ in ROOFS}, "min_up": 0.3,
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3},
    # joekari's crates paint a frame 0.058 of the tile wide, crate1b a brace from the top left to the bottom right
    # (dm_alamo_2's); trainmap's and donut's wood2 (the same image) a frame of 0.125 posts and 0.13 rails and a
    # brace 0.1 wide (dm_station's)
    "crates": {"shaders": ["joekari_wood/wood_crate1a", "joekari_wood/wood_crate1b", "trainmap/wood2",
                           "donut/wood2"],
               "layout": {"post": 0.058, "rail": 0.058, "brace": [[0.06, 0.06], [0.94, 0.94]],
                          "brace_width": 0.12, "depth": 0.04},
               "layouts": {"joekari_wood/wood_crate1a": {"post": 0.058, "rail": 0.058, "brace": None,
                                                          "depth": 0.04},
                           "trainmap/wood2": {"post": 0.125, "rail": 0.13, "brace": [[0.17, 0.15], [0.83, 0.85]],
                                              "brace_width": 0.1, "depth": 0.04},
                           "donut/wood2": {"post": 0.125, "rail": 0.13, "brace": [[0.17, 0.15], [0.83, 0.85]],
                                           "brace_width": 0.1, "depth": 0.04}},
               "tiles_11": True},
}

# 1.1's baked models (graves, crosses, skeletons, furniture, animals, tools, candles): shaders outside textures/
# keep their whole names
LOST = {"drop": [], "remap": {}, "full_names": True}


# the second image tinted to the first's mean colour: grass_mc1 is bluer than grass_mc3 (mean 92 75 61 against
# 74 69 40) and went lilac under the blue moonlight, while 1.1's ground (grass_mc3 only) is a grey brown
SECOND_TINT = "0.81 0.92 0.65"


def ground_shader(new, base, second):
    """1.1's grass with a second image of its set blended in by the vertex alpha, tinted to the first's colour"""
    return f"""
{new}
{{
	qer_editorimage textures/{base}.jpg
	surfaceparm dust
	q3map_shadeAngle 70
	{{
		diffuseMap textures/{base}
	}}
	{{
		diffuseMap textures/{second}
		tcMod transform 1 0 0 1 0.37 0.61
		blendFunc blend
		rgbGen const ( {SECOND_TINT} )
		alphaGen vertex
	}}
}}
"""


GAME_SHADERS = ("// tools/maps/dm_ghosttown/map.py: shaders of the rebuilt dm_ghosttown and br_ghosttown\n" +
                ground_shader(GROUND, F.image(GRASS), F.image(GROUND_SECOND)) +
                "".join(C.roof_shader(new, F.image(old), norm) for old, new, norm in ROOFS))

# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {GROUND: "textures/" + GRASS, **{"textures/" + b: "textures/" + a for a, b, _ in ROOFS}}

# the moon and the night sky: a compile-only copy of 1.1's sky shader (loaded before the pk3's shaders, never
# packaged). 1.1's lightmaps are blue where only the sky lights (the shaded walls ~0.25 0.27 1 above the floor, as
# the sky's top image), its ground and roofs blue (0.42 0.38 1) and its moonlit walls white (1 0.76 0.84); relit
# with 1.1's shader (moon .5 .37 .3 at 100, sky light 100) the shade came out grey (0.67 0.64 1), the ground and
# roofs grey and the moonlit walls warm (1 0.78 0.79). Today's q3map2 gives the sky light one colour whatever the
# shader says (q3map_lightImage, q3map_lightRGB and the editor image changed nothing, ~/tmp/sgmaps/ghosttown/lt/
# F1..F4), so the blue comes from a second sun from overhead spread over 85 degrees (FILL, the top image's colour)
# and the sky light is lowered. The moon's colour and strength, FILL and SKY_LIGHT fitted to 1.1's lightmaps per
# shader and facing (the ground, the roofs and the main walls; fast relights with one light at a time,
# ~/tmp/sgmaps/ghosttown/lt/fitsky.py). Nothing may be darker than 1.1 at the same spot (players must stay
# visible), where 1.1 is dark at most ~1.15 of it: with moon 69 and FILL 61 the walls came out N 0.94, S 0.88 of 1.1
# at the same spots (~/tmp/sgmaps/bright/scan.py, the ground and the cornfield left out; the light check above the
# floor: N 0.84, W 0.91), so the moon is 82, FILL 52 and a third, low sun from the north (NORTH_FILL, the sky's
# colour) lights the north faces: walls up 1.04, N 1.02, E 1.00, S 0.98, W 1.00
MOON_COLOUR, MOON, FILL, SKY_LIGHT, NORTH_FILL = "1 .75 .84", 82, 52, 33, 12
SKY_COMPILE = f"""textures/{SKY}
{{
	qer_editorimage env/danight/danight_ft.tga
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm sky
	q3map_sunExt {MOON_COLOUR} {MOON} 266.5 15 1 16
	q3map_sunExt .24 .27 1 {FILL} 0 90 85 64
	q3map_sunExt .24 .27 1 {NORTH_FILL} 90 25 40 32
	q3map_lightmapFilterRadius 0 8
	q3map_skylight {SKY_LIGHT} 5
	skyparms env/danight/danight 128 -
}}
"""
# 1.1's floor of the light is its _ambient 9 (9.9 on the faces no light reaches); under today's -dirty the ambient
# fades in the corners (6.6), so the floor is set as _minLight
MINLIGHT = 10


# the lamps and flames: 1.1's light brushes in the world, small boxes of sg_sfx/lightyellow_bright
# (q3map_surfacelight 3500) in metal cages (the stone hall, the cellars, the church), sg_sfx/sgfire (700) on the
# church's candles and the crypt's torches. Today's q3map2 lights from them unevenly (the full relight against
# 1.1's lightmaps, lampprobe.py: the hall's lamps x1.2..2.7, the church's x0.3, its candles, flames of 4 units,
# x0.13..0.4, the torches x0.7..0.9). So they compile without their light (compile-only copies of the shaders,
# LIGHT_COMPILE) and each gets point lights LIGHT_SIDE units out from its sides at its middle's height, in 1.1's
# map and outside every light box (a side against a wall has none; dm_mine's lamp_lights), the source's strength
# split among them; strengths per source so that the surfaces seen from it get as much above the build without them
# as in 1.1's lightmaps (rays in 200 directions, ~/tmp/sgmaps/ghosttown/lt/lampcal.py, dm_mine's method), in two
# passes: the first, linear from every source at 100, left the flames and the small lamps x1.4..2.1 (the luxels by
# a light at 100 clip at 255), the second scaled each by its measured excess (lampcheck.py). Colours from the
# shaders' light images
LIGHT_BRUSHES = {"sg_sfx/lightyellow_bright": "1 0.8 0.54", "sg_sfx/sgfire": "1 0.65 0.27"}
LIGHT_SIDE = 2
LIGHTS = {(-413, 535, 210): 30.6, (-293, 514, 225): 45.1, (-238, 626, 73): 30.1, (46, 626, 73): 29.3,
          (60, 404, 92): 46.1, (116, 448, 210): 37.2, (116, 473, 210): 34.7, (116, 613, 210): 38,
          (137, 473, 73): 26.1, (840, 1020, 43): 32.3, (1012, 1085, 50): 6.4, (1033, -884, -123): 23,
          (1080, 645, 50): 3.2, (1080, 773, 50): 4.5, (1080, 901, 50): 3.9, (1117, 1085, 50): 5,
          (1129, 575, 50): 3.4, (1225, 575, 50): 3.3, (1229, 1085, 50): 4.2, (1274, 645, 50): 3.3,
          (1274, 773, 50): 4.7, (1274, 1015, 50): 4.3, (1308, 287, 55): 13.3, (1308, 413, 55): 12,
          (1669, 306, -84): 11.5, (1669, 401, -84): 11.7, (1868, 232, -84): 15.9, (1868, 475, -84): 17.1,
          (2005, 142, -88): 21.6, (2049, 448, -84): 15.3, (2050, 259, -84): 14.6}
# the crypt's four torches stand 2 units deep in the wall: their wall side's light (fitted with the others above,
# inside the wall) lit nothing and is left out (light_points), the other three at 3/4 of their fitted strength,
# the light as before: the wall round the flame 0.75-0.84 of 1.1 within 16 units, 1.2-1.4 at 32-64 units
# (~/tmp/sgmaps/lights_audit/ring.py). A light 2 units in front of the wall instead, with the sides weaker, lit the
# flame's surroundings less (0.45-0.6 within 16 units): point lights fall off slower than 1.1's flames
# 1.1's church and its tower are lit inside by a grey light over all of them (the church's lightmaps: 16.6 on the
# mean, 7.7 above the floor in the view down the nave, where its candles give 1; the tower's 12..17 above the floor
# up to its belfry) from no source in its map or shaders (cause unknown): white point lights {origin: strength}
# along the nave's middle and up the tower's, the nave's from three relights (~/tmp/sgmaps/ghosttown/lt/C16, C25:
# the excess in the view scales with them), the tower's from the nave's light per distance
CHURCH_FILL = {**{(1177, y, 150): 12 for y in (650, 735, 820, 905, 990)}, (875, 985, 110): 7, (875, 985, 230): 7}
# with those the tower's foot and the church's north wall (under the rose window, where 1.1's luxels reach 22-40)
# stayed at 0.7-0.9 of 1.1 at the same spots: more point lights fitted to 1.1's lightmaps
# (~/tmp/sgmaps/bright/fill.py), the tower's in its shortfall's colour, the north wall's white as 1.1's luxels
# there; {origin: strength}. At the fit (x1) the tower box came out 0.77-1.06 of 1.1 per facing, the north wall's
# 0.86-1.07; at x1.6 and x1.3 0.84-1.14 and 0.88-1.20, but the renders by the rose window and up the tower's wall
# 1.3-1.5 of 1.1 (where 1.1 is dark: at most ~1.15), so x1.2 and x1
TOWER_FILL = {(860, 970, 36): 4.4, (884, 970, 36): 3.2, (884, 946, 180): 1.9, (836, 970, 180): 2.3,
              (836, 994, 204): 1, (884, 994, 180): 1.9, (932, 994, 36): 1}
TOWER_COLOUR = "0.84 0.81 1"
NORTH_WALL_FILL = {(1048, 1008, 112): 11.4, (1048, 1040, 112): 7.7, (1112, 1040, 112): 5.1, (1080, 1040, 112): 3.3,
                   (1080, 1040, 144): 2.6, (1240, 1040, 112): 1.6, (1176, 1072, 80): 0.7}
# by the windows (glass_glass and window_1 panes): white point lights {origin: strength}. Most window_1 panes are
# painted on solid houses (caulk blocks with plank walls, no room behind them), and 1.1's walls round them show no
# light from them (the south row at y -1544: 71-75, the panes as the planks; ~/tmp/sgmaps/lights_fix2/facade.py).
# Lights fitted 16 units in from those panes sat inside the solid and lit nothing; the walls outside are lit instead
# where they were darker than 1.1 (~/tmp/sgmaps/bright/fill.py; the north wall at y -34 0.86, at the fit 0.93, so
# x2; the east one at x -454 0.76). The three at y -1042 light the yard by the shed at y -1026 (0.93-1.07 of 1.1 by
# its panes). (The porch by the pane at (292 -1744 78) none: a light there left its floor 1.3-1.7 of 1.1)
PANE_FILL = {(-591, -1042, 128): 3.1, (-591, -1042, 66): 1.8, (-695, -1042, 66): 2.2,
             (1048, -4, 90): 1.2, (1208, -4, 90): 1.4, (1336, -4, 90): 1.4, (-434, -1564, 22): 0.8,
             (-434, -1348, 46): 1.1}
# br_ghosttown's vault door (func_breakable bars of metal_mat2 at x 97..104, y 642..699, z 156..226): 1.1 lit its
# front 29-38 where the walls round it are 9-13, the relight at the floor (10). A spotlight on it from the room
# (origin, target, the cone's radius there, strength): front 34-37, the shelves behind 26-32 (1.1: 19-28)
SAFE_SPOT = ((40, 670, 190), (97, 670, 190), 45, 15)
LIGHT_COMPILE = """textures/sg_sfx/lightyellow_bright
{
	qer_editorimage textures/sg_sfx/lightyellow.tga
	surfaceparm nomarks
	surfaceparm nolightmap
	{
		map textures/sg_sfx/lightyellow.tga
	}
}
textures/sg_sfx/sgfire
{
	qer_editorimage textures/sg_sfx/flame1.tga
	surfaceparm trans
	surfaceparm nomarks
	surfaceparm nolightmap
	cull none
	{
		map textures/sg_sfx/flame1.tga
		blendFunc GL_ONE GL_ONE
	}
}
"""

# the cornfield (donut/mais: alpha-tested brushes, trans and alphashadow, two-sided): today's q3map2 lets the rows
# shade each other under the low moon (its moonlit side 13 against 1.1's 44, the whole facing x0.55), 1.1 lit every
# row; a compile-only copy without alphashadow lets the light through as 1.1 did
CORN_COMPILE = """textures/donut/mais
{
	qer_editorimage textures/donut/mais.tga
	surfaceparm trans
	surfaceparm nonsolid
	cull none
	{
		map textures/donut/mais.tga
		blendFunc GL_ONE GL_ZERO
		alphaFunc GE128
		depthWrite
	}
	{
		map $lightmap
		blendFunc GL_DST_COLOR GL_ZERO
	}
}
"""

def light_sources(text):
    """{(shader, centre rounded): (min, max)}: the world's light brushes, touching ones of a shader merged (a
    candle's flame is two crossed slabs)"""
    import mapfile
    boxes = []
    for b in mapfile.world_brushes(text):
        for sh in LIGHT_BRUSHES:
            if sh in b.shaders:
                v = b.verts()
                boxes.append([sh, v.min(0), v.max(0)])
    merged = True
    while merged:
        merged = False
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                (s, a, z), (t, b, y) = boxes[i], boxes[j]
                if s == t and (a <= y + 1).all() and (b <= z + 1).all():
                    boxes[i] = [s, np.minimum(a, b), np.maximum(z, y)]
                    del boxes[j]
                    merged = True
                    break
            if merged:
                break
    return {(s, tuple(int(round(q)) for q in (a + z) / 2)): (a, z) for s, a, z in boxes}


def solid_brushes(bsp):
    """the planes (n, 4) of each solid world brush of a bsp, but the light brushes'"""
    d = Path(bsp).read_bytes()
    L = np.frombuffer(d, np.int32, 34, 8).reshape(17, 2)
    get = lambda i, dt, w: np.frombuffer(d, dt, L[i, 1] // 4, L[i, 0]).reshape(-1, w)  # noqa: E731
    shaders = get(1, np.int32, 18)
    names = [shaders[i, :16].tobytes().split(b"\0")[0].decode() for i in range(len(shaders))]
    planes, sides = get(2, np.float32, 4), get(9, np.int32, 2)
    first, count = get(7, np.int32, 10)[0, 8:10]
    return [planes[sides[f:f + n, 0]] for f, n, s in get(8, np.int32, 3)[first:first + count]
            if shaders[s, 17] & 1 and names[s][len("textures/"):] not in LIGHT_BRUSHES]


def light_points(text, bsp):
    """{source: its lights}: LIGHT_SIDE units out from each of the source's four sides at its middle's height,
    those in 1.1's map (a vis cluster), outside every light box and outside 1.1's solid world brushes (the crypt's
    torches stand 2 units deep in the wall)"""
    from cliffs import clusters
    src = light_sources(text)
    solids = solid_brushes(bsp)
    inside = lambda p: any((s[:, :3] @ p - s[:, 3] < -0.1).all() for s in solids)  # noqa: E731
    out = {}
    for k, (lo, hi) in src.items():
        c, h = (lo + hi) / 2, (hi - lo) / 2 + LIGHT_SIDE
        cands = [c + o for o in ([h[0], 0, 0], [-h[0], 0, 0], [0, h[1], 0], [0, -h[1], 0])]
        ok = [p for p, n in zip(cands, clusters(bsp, np.array(cands))) if n >= 0 and not inside(p) and
              not any((p >= a - 1).all() and (p <= z + 1).all() for a, z in src.values())]
        assert ok, k
        out[k] = [np.round(p, 1) for p in ok]
    return out


def light_entities(text, bsp, strengths):
    """the point lights of all sources: strengths {centre: strength of the source}"""
    ents = []
    for (sh, c), points in sorted(light_points(text, bsp).items()):
        for x, y, z in points:
            ents.append({"classname": "light", "origin": f"{x:g} {y:g} {z:g}",
                         "light": f"{strengths[c] / len(points):.4g}", "_color": LIGHT_BRUSHES[sh]})
    return ents


def seen(b):
    return {s for s in b.shaders if not s.startswith("common/") and s != "joekari_q3map/hintskip"}


def base_edit(text, work):
    """the decompiled map with the grass's tops unseen, the clip brushes of 1.1's solid models unseen (q3map2 made
    them from the models with their shaders, and 1.1's BSP draws none of their faces: the models show,
    lostmodels.py brings them back), a box of caulk around it and the authors' credit"""
    import mapfile
    world = mapfile.world_brushes(text)
    grass = [b for b in world if any(sh == GRASS and n[2] > 0.05 for n, _, sh in b.faces)]
    assert len(grass) == COUNTS["grass"], len(grass)
    clips = [b for b in world if seen(b) and all(s.startswith("models/") for s in seen(b))]
    assert len(clips) == COUNTS["model_clips"], len(clips)
    hidden = {b.span: C.hide(b.text, seen(b)) for b in clips}
    for b in grass:
        tops = {i for i, (n, _, sh) in enumerate(b.faces) if sh == GRASS and n[2] > 0.05}
        hidden[b.span] = C.hide_faces(b, tops)
    # dm_ghosttown's floor under the whole map (z -242..-226, br_ghosttown's is caulk) has stone_alamofloor4 on
    # top: 20 million square units under the ground that nobody sees (1.1's lightmaps there stay at the floor of
    # the light), 300,000 luxels and the slowest part of vis and light. Caulk, as in br_ghosttown
    under = [b for b in world if len(b.verts()) and np.ptp(b.verts()[:, 0]) > 4000 and
             any(sh == UNDER and n[2] > 0.9 for n, _, sh in b.faces)]
    assert len(under) <= 1, len(under)
    for b in under:
        hidden[b.span] = b.text.replace(f" {UNDER} ", " common/caulk ")
    text = C.replace_brushes(text, [], hidden)
    # the houses' brushes become unseen and trans (detail): a box of caulk around everything keeps the map
    # closed, flush with the outermost brushes (the sky box's walls; one broken brush of the anvil's clip, which
    # reaches far out, left out)
    v = np.vstack([b.verts() for b in world if len(b.verts()) and np.ptp(b.verts(), 0).max() < 10000])
    at = EP.end_of_world(text)
    text = text[:at] + C.box_hull(v.min(0), v.max(0), 16) + text[at:]
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    return text.replace(old, f'"message" "{MESSAGE}"', 1)


def mend_normals(path):
    """an OBJ's zero-length vertex normals (1.1's bed, pitchfork and candle soups have some: q3map2's model loader
    stops with an error on them) replaced by the mean of the normals of the faces round the vertex; returns how
    many"""
    lines = path.read_text().splitlines()
    v = np.array([l.split()[1:4] for l in lines if l.startswith("v ")], float)
    vn_at = [i for i, l in enumerate(lines) if l.startswith("vn ")]
    vn = np.array([lines[i].split()[1:4] for i in vn_at], float)
    bad = np.linalg.norm(vn, axis=1) < 1e-6
    if not bad.any():
        return 0
    acc = np.zeros_like(vn)
    for l in lines:
        if l.startswith("f "):
            idx = [c.split("/") for c in l.split()[1:]]
            p = v[[int(c[0]) - 1 for c in idx]]
            n = np.cross(p[1] - p[0], p[2] - p[0])
            for c in idx:
                if len(c) > 2 and c[2]:
                    acc[int(c[2]) - 1] += n
    for k in np.nonzero(bad)[0]:
        n = acc[k] / max(np.linalg.norm(acc[k]), 1e-9) if np.linalg.norm(acc[k]) > 1e-9 else np.array([0, 0, 1.0])
        lines[vn_at[k]] = "vn %.6f %.6f %.6f" % tuple(n)
    path.write_text("\n".join(lines) + "\n")
    return int(bad.sum())


def models(work):
    import mapfile
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    out.mkdir(parents=True, exist_ok=True)
    src = work / f"{NAME}_decompiled.map"
    bsp = work / f"orig/{NAME}.bsp"
    blender = C.blender
    world = mapfile.world_brushes(src.read_text())
    blender(work, "lostmodels", dict(LOST, bsp=str(bsp), map=str(src), out=str(out)))
    print("lost models: %d zero normals mended" % sum(mend_normals(p) for p in sorted(out.glob("lost_*.obj"))))
    blender(work, "ground", dict(GROUND_CFG, map=str(src), out=str(out), paks=PAKS), "grass")
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(src.read_text(), work))
    blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=PAKS, fields=None))
    bld = json.loads((out / "buildings.json").read_text())
    clips = [b for b in world if set(b.shaders) == {"common/botclip"}]
    gone = [F.cull_outside(out / m["model"], bsp, clips) for m in bld["models"]]
    print("buildings: dropped %d of %d triangles outside the map" % tuple(map(sum, zip(*gone))))


def edit(text, work):
    import mapfile
    text = base_edit(text, work)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    bld = json.loads((out / "buildings.json").read_text())
    spans = {tuple(s) for s in bld["brushes"]}
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    hidden = {s: C.hide(brushes[s].text, seen(brushes[s])) for s in spans}
    text = C.replace_brushes(text, [], hidden)
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it); the grass's stay
    # opaque: its brushes seal the map and shade it as in 1.1, the model lies on them
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    opaque = {HIDDEN + GRASS}
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / "sgmaps_ghosttown.shader").write_text(GAME_SHADERS)
    (scripts / f"aa_{NAME}_sky.shader").write_text(SKY_COMPILE)
    (scripts / f"aa_{NAME}_compile.shader").write_text(LIGHT_COMPILE + CORN_COMPILE)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n" + ("" if s in opaque else "\tsurfaceparm trans\n") + "}\n"
        for s in used))
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    ents = [dict(lit, model=f"{path}/grass.ply", _remap=f"*;{GROUND}", _receiveshadows="1")]
    for m in bld["models"]:
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}"))
    # (lostmodels.py's full_names: models/... keep their names); 1.1 lit its triangle soups by vertex, its planar
    # model surfaces with lightmaps
    for m in json.loads((out / "lostmodels.json").read_text())["models"]:
        sh = m["shader"] if m["shader"].startswith("models/") else "textures/" + m["shader"]
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;{sh}",
                         spawnflags="0" if m["soup"] else "4"))
    src = (work / f"{NAME}_decompiled.map").read_text()
    sources = {c for _, c in light_sources(src)}
    assert sources <= set(LIGHTS), sorted(sources - set(LIGHTS))
    ents += light_entities(src, work / f"orig/{NAME}.bsp", LIGHTS)
    ents += [{"classname": "light", "origin": "%g %g %g" % p, "light": f"{v:g}", "_color": col}
             for fill, col in ((CHURCH_FILL, "1 1 1"), (TOWER_FILL, TOWER_COLOUR), (NORTH_WALL_FILL, "1 1 1"),
                              (PANE_FILL, "1 1 1"))
             for p, v in fill.items()]
    if NAME == "br_ghosttown":
        (o, at, radius, v) = SAFE_SPOT
        ents += [{"classname": "light", "origin": "%g %g %g" % o, "light": f"{v:g}", "_color": "1 1 1",
                  "target": "safe_spot", "radius": f"{radius:g}"},
                 {"classname": "info_null", "origin": "%g %g %g" % at, "targetname": "safe_spot"}]
    assert '"_minLight"' not in text[:3000]
    text = text.replace('"classname" "worldspawn"', f'"classname" "worldspawn"\n"_minLight" "{MINLIGHT}"', 1)
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    # 1.1 was lit without -patchshadows (br_santacruz's)
    SC.COUNTS = dict(SC.COUNTS, patches=COUNTS["patches"])
    return SC.unshadowed_patches(text)


def package(work, out):
    """the game shaders go into the package with the map (the same file for dm_ and br_ghosttown)"""
    (out / "scripts").mkdir(exist_ok=True)
    (out / "scripts" / "sgmaps_ghosttown.shader").write_text(GAME_SHADERS)
