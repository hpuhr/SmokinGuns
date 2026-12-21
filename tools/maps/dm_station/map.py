"""dm_station ("Station made by !NuB!Donut & !NuB!muffin"): the steps tools/maps/build.py runs for this map. A fan
map: 1.1 ships it in included_fanpak0.pk3 (build.py finds it there), with no br_ variant.

A railway station "somewhere in Mexico" in an L-shaped yard closed by tall plank fences and red rock under a low
sun from the south: three tracks with a locomotive, passenger cars, flat cars and box cars in the north arm, a
paved yard in front of the station's houses (a hotel with a saloon hall, a weapons shop of stone, log and plank
houses), and in the south arm a goods yard with more tracks, a coal heap and a water tower. The ground of the
tracks is two flat brushes of 1.1's sand (sg_sand/sand_elpaso); their tops become a model on the old faces with
the same image again, shifted against the repeats, in broad patches (ground.py). The yard's paving
(joekari_stone/stone_alamofloor3) becomes bevelled models with faint weathered patches against its tiling. The
rock (sg_stone/stone_rock5_phong, its wall stone_rock5b) above and behind the fences becomes one mesh pushed out by
layered noise with 1.1's second image of the rock in broad patches, cut exactly at the sky (cliffs.py). The log
walls (joekari_wood/wood_alamo6) get round logs where the image paints them (logs.py). All other opaque
brushwork, the trains included, becomes bevelled models (buildings.py): corner boards on wooden walls, trim
round doors, raised crate frames and braces, iron bands on long crates, weathered roofs. The trains' and wagons'
flat wheels become modelled ones. 1.1's models that decompiling loses come back from its BSP: a rifle in the
world (lostmodels.py) and the guns, bottles, pigs, the barkeeper and the wanted posters that 1.1's compile
attached to func_statics (static_models(); they stay attached, so they keep their farclip).
The light: 1.1's floor of light (_ambient 8 gave exactly 8) as _minLight; a compile-only sky shader with more
sun and sky light and compile-only lamp shaders, stronger and in 1.1's warm white, bring today's q3map2 to 1.1's
light; the candles and wall lamps get point lights (as area lights the candles lit nothing and the wall lamps lit
through their thin walls); the lamps and windows that are brush
entities (chandeliers of the hotel, a lamp on a door, the windows) light again by unseen area-light brushes in
their place (q3map2 lights nothing from brush entities' faces). Brushes a model replaces stay as unseen
collision. The original authors stay credited in the map's message.

Helpers come from the maps of the same kind (loaded by path, not copied): dm_canyon (rock, foot and ground
helpers) and with it br_farm and br_cobber, dm_mine (cut at the sky), br_mexico (cull_unseen, trims),
dm_steamboat (models of brush entities), dm_dry (window lights) and with it br_elpaso.
"""
import importlib.util, json, re, shutil

from pathlib import Path

import numpy as np

NAME = "dm_station"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "Station made by !NuB!Donut & !NuB!muffin"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
COUNTS = {"rock": 40, "rock_wall": 1, "sand": 2, "paving": 12, "sky": 5, "discs": 128, "point_lamps": 93,
          "statics": 7, "static_tris": 0, "lost_tris": 0, "entity_lights": 0}


def load(name):
    """another map's recipe, for its helpers"""
    spec = importlib.util.spec_from_file_location(f"map_{name}_helpers", TOOLS / f"{name}/map.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


CN = load("dm_canyon")  # rock_shader, inside_cut, unskirt, SEE_THROUGH
MI = load("dm_mine")    # clip_ply
MX = load("br_mexico")  # cull_unseen, trims_on_faces
EP = MX.EP              # br_elpaso: box_brush, end_of_world
F, C = CN.F, CN.C       # br_farm (image, axle_ends, caulk_faces, WHEELS), br_cobber (blender, hide, ...)
PAKS = CN.PAKS

ROCK = "sg_stone/stone_rock5_phong"
ROCK_WALL = "sg_stone/stone_rock5b"
SAND = "sg_sand/sand_elpaso"
PAVING = "joekari_stone/stone_alamofloor3"
LOGS_SHADER = "joekari_wood/wood_alamo6"
SKY = "sg_sky/bleak-outlook512"

# the rock: dm_canyon's and dm_tillian's settings for the same rock at 1.1's scale (0.5 of its 512 image), 1.1's
# other image of the rock (stone_rock5b) in broad patches, a gentle foot into the sand and the paving where the
# rock comes down to them. The sky is no solid for cliffs.py (its brushes become common/skip in the input) and
# the mesh is cut at the sky's planes (dm_mine's), so the rock runs into the sky as in 1.1
CLIFF_MODEL = "textures/sg_stone/sgmaps_station_rock"
CLIFFS = {"voxel": 6, "iso": 2.5, "keep": 9,
          "displace": {"noise": [[260, 160, 1.0], [400, 22, 0.9], [70, 40, 0.45], [22, 9, 0.2]],
                       "amp": 36, "low": 6, "near": [4, 24, 48, 140]},
          "tex": {"size": [512, 512], "tex": [0, 0, 0, 0.5, 0.5]},
          "blend": {"noise": [[700, 1.0], [260, 0.6], [90, 0.25]], "bias": 0.4, "softness": 0.35},
          "tris": 50000,
          "foot": {"shaders": [SAND, PAVING], "radius": 40, "sink": 7},
          # the brushes' box planes in the distance fields: without them the push's distance to the thin
          # non-axial brushes in front of the south rock jumped at their boxes' edges (a flat ledge along a line,
          # unlit under it, rock_sw); no push near the sky (common/skip in the rock input): pushed 30 units out the
          # rock filled the gaps under the sky lid that 1.1 shows above the south-west wall
          "bevel": True, "fade": {"shaders": ["common/skip"], "near": [0, 48]}}
ROCK_IMAGES = ("sg_stone/stone_rock5", "sg_stone/stone_rock5b")

# the sand of the tracks with its own image again, shifted against the repeats, in broad patches
SAND_MODEL = "textures/sg_sand/sgmaps_station_sand"
SAND_BLEND = {"noise": [[700, 1.0], [260, 0.6], [90, 0.3]], "bias": 0.5, "softness": 0.3}
SHIFT = "0.37 0.61"

# the log palisades (wood_alamo6 turned upright, the tall fences round the yards): round logs where the image
# paints them (logs.py `upright`); rows measured on wood_alamo6 (seams at 0.059, 0.234, 0.414, 0.59, 0.773 and
# 0.945 of its height; the sixth log lies half at the image's bottom, half at its top)
LOGS = {"shader": LOGS_SHADER,
        "rows": [[0.059, 0.234], [0.234, 0.414], [0.414, 0.59], [0.59, 0.773], [0.773, 0.945], [0.945, 1.059]],
        "depth": 0.16, "seam": 0.3, "segments": 5, "upright": True}

# weathered copies, darkened by the vertex alpha: (1.1 shader, copy, settings). No normal maps (Daemon draws
# 1.1's own surfaces of the same textures beside them without one)
ROOF = {"min_up": 0.3}
FLOOR = {"min_up": 0.7, "cell": 48, "noise": [[360, 1.0], [140, 0.6], [50, 0.3]], "cover": 0.45, "strength": 0.22}
def weathered_name(old):
    """sg_wood3/wood_roof003 -> sg_wood3/sgmaps_station_roof003, trainmap/wood_4 -> trainmap/sgmaps_station_wood4
    (the copy of a weathered shader)"""
    d, n = old.split("/")
    rest = n.split("_", 1)[1]
    return f"{d}/sgmaps_station_" + (n.replace("_", "") if rest.isdigit() else rest)


WEATHERED = [(old, weathered_name(old), cfg)
             for old, cfg in (("sg_wood3/wood_roof003", ROOF), ("sg_wood3/wood_roof002", ROOF),
                              ("sg_wood1/wood_roof1g", ROOF), ("sg_metal/metal_trainroof", ROOF),
                              ("trainmap/wood_4", ROOF), (PAVING, FLOOR))]

# joekari's painted wheel (12 spokes) as in dm_fort; layout measured on wood_wheel1_trans
WHEEL = "joekari_wood/sgmaps_station_wheel1"
# (the trains' 128 wheels are small, 4.5 to 14 units: 24 segments round instead of 40)
WHEELS = dict(F.WHEELS, face_shader=WHEEL, edge_shader=WHEEL + "_edge", segments=24)

# the world's lamp shaders (q3map_surfacelight)
WORLD_LAMPS = ["sg_sfx/lightyellow_darker", "sg_sfx/lightyellow_bright", "sg_glass/glass_lamp",
               "sg_glass/glass_clear"]
WOOD_WALL = r"^joekari_wood/wood_(alamo1b|alamo8|planks2|js_wall|lats1)$|^trainmap/wood_4$|^sg_wood1/wood_gibwood$"
BUILDINGS = {
    "bevel_min_edge": 16, "fast_occlusion": True, "position_seed": True,
    # the sand and the rock stay brushes (their faces unseen, models in front); the lamps (171 brushes of lamp
    # faces and caulk) too: q3map2 makes no light of a model's faces, as models they lit nothing
    "skip_shaders": [SAND, ROCK, ROCK_WALL, *WORLD_LAMPS],
    "not_occluders": ["common/weapclip", "common/nodraw", "common/ladder", "common/donotenter",
                      "joekari_q3map/hintskip"],
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank (dm_fort's)
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117, "min_corner_face": 6},
    # the windows are glass in func_breakables in openings of the walls: no window shader to frame
    "window": r"^$", "door": r"^trainmap/door$|^sg_wood2/wood_door1$|alamodoor",
    "wall": WOOD_WALL,
    "not_wall": r"crate|door|window|roof|furniture|ladder|fence|filling|shelf|food|sign",
    "weather": {"cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3,
                "shaders": {old: dict(cfg, shader=new) for old, new, cfg in WEATHERED}},
    # joekari's crates paint a frame 0.058 of the tile wide, crate1b a brace from the top left to the bottom right
    # (dm_alamo_2's); crate1c a frame and a brace (dm_fort's); trainmap's crates (wood2, wood2b, wood2c) a frame of
    # 0.125 posts and 0.13 rails, wood2 a brace 0.128 wide from the top left to the bottom right, its upper edge on
# the frame's inner diagonal (measured here)
    "crates": {"shaders": ["joekari_wood/wood_crate1a", "joekari_wood/wood_crate1b", "sg_wood1/wood_crate1c",
                           "trainmap/wood2", "trainmap/wood2b", "trainmap/wood2c"],
               "layout": {"post": 0.058, "rail": 0.058, "brace": [[0.06, 0.06], [0.94, 0.94]],
                          "brace_width": 0.12, "depth": 0.04},
               "layouts": {"joekari_wood/wood_crate1a": {"post": 0.058, "rail": 0.058, "brace": None,
                                                          "depth": 0.04},
                           "sg_wood1/wood_crate1c": {"post": 0.112, "rail": 0.112,
                                                     "brace": [[0.182, 0.89], [0.893, 0.12]],
                                                     "brace_width": 0.085, "depth": 0.04},
                           "trainmap/wood2": {"post": 0.125, "rail": 0.13,
                                              "brace": [[0.125, 0.217], [0.782, 0.872]],
                                              "brace_width": 0.128, "depth": 0.04},
                           "trainmap/wood2b": {"post": 0.125, "rail": 0.13, "brace": None, "depth": 0.04},
                           "trainmap/wood2c": {"post": 0.125, "rail": 0.13, "brace": None, "depth": 0.04}},
               "tiles_11": True},
    # the iron bands of the long crates (dm_train's measurement)
    "bands": {"sg_wood1/wood_cratelong": {"t": [[0.178, 0.245], [0.772, 0.842]], "depth": 0.04}},
}

# 1.1's baked model in the world (a rifle); the rest of 1.1's models hang on func_statics (static_models())
LOST = {"drop": [], "remap": {}, "full_names": True}

# the light. 1.1 has a floor of exactly 8 in its lightmaps (its _ambient 8); today's q3map2 makes _ambient an
# ambient light that -dirty darkens (floor ~3): _minLight instead
MINLIGHT = 8
# compile-only (loaded before the pk3's shaders, never packaged): 1.1's sky shader with the sun SUN instead of 45
# and the sky's light SKY_LIGHT instead of 100. With 1.1's values the relit faces lay at 0.26 (up) and 0.1 to 0.22
# (N, S, E, W) of 1.1's light above the floor (lightcheck); sun 70 sky 180 gave up 0.83, the walls 0.42 to 0.59;
# sun 60 sky 200 up 0.94, the walls 0.5 to 0.61; with the lamps below up 1.04, the walls 0.7 to 0.88
# (~/tmp/sgmaps/station/lt/relight.py)
SUN, SKY_LIGHT = 60, 200
# and a fill sun FILL from the south-east (315, 40 up): without it the east faces lay at 0.73 and the south at
# 0.86 of 1.1's light, darker than 1.1. Relights (~/tmp/sgmaps/rockinv/st_*): 5 and 9 at 315/25 moved E to
# 0.79/0.84; 25 at 330/40 gave E 1.21 S 1.00 up 1.35, 45 E 1.61; 18 at 315/40 aims at E and S about 1.0
FILL = 18
SKY_COMPILE = f"""textures/{SKY}
{{
	qer_editorimage env/bleak-outlook512_ft.tga
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm nodlight
	surfaceparm sky
	q3map_sunExt 1 1 1 {SUN} 282 16 2 8
	q3map_sunExt 1 1 1 {FILL} 315 40 2 8
	q3map_lightmapFilterRadius 0 8
	q3map_skylight {SKY_LIGHT} 3
	skyparms env/bleak-outlook512 128 -
}}
"""
# the lamps. 1.1 lit warm white where today's q3map2 lights yellow from the lamps' light image (the lightmap's
# colour by lightyellow_bright 1 .92 .82 in 1.1, 1 .76 .48 relit; by glass_lamp 1 .98 .94 against 1 .9 .66,
# lampprobe.py). The glass lamps keep their area lights in compile-only copies of their shaders with 1.1's colour
# ({shader: (q3map_surfacelight, q3map_lightRGB or None for the light image, 1.1's surfaceparms, editor / light
# image)}): at 4 times 1.1's 1500 (by the lamps, lampprobe.py's lightmap above the floor within 160 units, 1.02 of
# 1.1). The windows' glass none (1.1: 600 and 50): its panes, brush entities' too, lit out of every face, a rim on
# the walls round the windows outside (the hotel's front by a window 63, without 29, 1.1 22); unseen copies of
# their inner faces light the rooms (ENTITY_LIGHTS)
LAMP_RGB, GLASS_LAMP_RGB = "1 0.92 0.82", "1 0.98 0.94"
WINDOWS = ("sg_glass/glass_clear", "sg_glass/clear_glass_darker", "sg_glass/glass_nolight2")
LAMP_IMAGE = "textures/sg_sfx/lightyellow.tga"
LAMP_SHADERS = {"sg_sfx/lightyellow_darker": (0, LAMP_RGB, "nomarks nolightmap", LAMP_IMAGE),
                "sg_sfx/lightyellow_bright": (0, LAMP_RGB, "nomarks nolightmap", LAMP_IMAGE),
                "sg_glass/glass_lamp": (6000, GLASS_LAMP_RGB, "", "textures/sg_glass/glass_lamp.tga"),
                **{s: (0, None, "nolightmap trans", "textures/sg_glass/glass_glasstex.tga") for s in WINDOWS}}


def light_colour(rgb, image):
    return f"\tq3map_lightRGB {rgb}\n" if rgb else f"\tq3map_lightImage {image}\n"


LAMPS_COMPILE = "".join(f"textures/{s}\n{{\n\tqer_editorimage {img}\n" + light_colour(rgb, img) +
                        "".join(f"\tsurfaceparm {f}\n" for f in parms.split()) +
                        (f"\tq3map_surfacelight {value:g}\n" if value else "") + "}\n"
                        for s, (value, rgb, parms, img) in LAMP_SHADERS.items())
# the lightyellow lamps (candles on chandeliers and candelabra, lamps on walls) become point lights ({shader:
# [(most units² of light faces of a group, light, fade or None)]}; fade: falling off linearly (q3map2's spawnflags
# 1), by fade per unit): as area lights the candles lit nothing today, at x6 of 1.1's strength too (1.1: 40 to 47
# above the floor by them), and the wall lamps, x3 for 1.1's light by them, lit pools through their 4 units thin
# walls on the other side (lightmap 155 there, 1.1 28; with the points 30). The points' light from lampprobe.py by
# the lamps: candles 28 gave 1.79 times 1.1's light, 16 1.16; the larger lightyellow_darker groups 60 5.9, 10 2.1;
# the wall lamps 80 1.8, 44 1.03 (colour 1 .87 .75 against 1.1's 1 .92 .82). Falling off with the square, the
# lightyellow_darker points that matched 1.1 by the lamps left the hotel's rooms at 0.3 to 0.4 of 1.1 (walls,
# ceilings, carpets; boxlight.py): linear, the larger groups 40 fade 0.12 and the candles 20 0.1 lit its ground
# floor's walls 16 (1.1 27), 55 0.1 and 25 0.08 52, its upper floor 20 and 34 (1.1 24); 47 0.11 and 22 0.09 29 and
# 26, its stairs 22 (1.1 15), so 43
POINT_LAMPS = {"sg_sfx/lightyellow_darker": [(150, 22, 0.09), (1e9, 43, 0.11)],
               "sg_sfx/lightyellow_bright": [(1e9, 44, None)]}
# lights of brush entities and windows: 1.1's compile lit from their faces (the hotel's chandeliers warm pools on
# its ceiling, the windows the rooms behind them). Each such face gets an unseen copy in the world ({1.1 shader:
# (q3map_surfacelight, light image, backsplash or None for q3map2's default, q3map_lightRGB or None)}); the
# windows' at twice 1.1's, which the panes and the copies gave inside before. The hotel's chandeliers at 1.1's
# 500 lit 0.11 to 0.24 of 1.1's light by them, at 5000 0.68 to 0.8 (with the point lamps); the lamp on a door
# (func_door_rotating) at 1.1's 3500 1.43, at 1700 0.71. No backsplash: q3map2's default (a point light 23 units
# out of the back) lit a pool on the hotel's front outside (lightmap 164, 1.1 20) by a chandelier 28 units inside
ENTITY_LIGHTS = {"sg_sfx/lightyellow_darker": (6500, "textures/sg_sfx/lightyellow.tga", 0, LAMP_RGB),
                 "sg_sfx/lightyellow_bright": (2400, "textures/sg_sfx/lightyellow.tga", 0, LAMP_RGB),
                 "sg_glass/glass_clear": (1200, "textures/sg_glass/glass_glasstex.tga", 0, None),
                 "sg_glass/clear_glass_darker": (100, "textures/sg_glass/glass_glasstex.tga", 0, None),
                 "sg_glass/glass_nolight2": (100, "textures/sg_glass/glass_glasstex.tga", 0, None)}
# fill lights in rooms that today's light leaves at the _minLight floor (8.0 on every face) where 1.1 lit them 15 to
# 40: the three freight wagons (slatted walls), the passenger car, the gun room, the rooms upstairs and east of it
# and the one over the middle building. Their openings are 1.1's (rays from inside hit the same faces, a few the
# sky), and no source of 1.1 lies in them: a relight without -dirty, bounce 0, left them at 8.0 too, so 1.1's
# light there came through its coarse luxels and bounces that today's compile (-fast) does not give. Lights from
# fill.py (~/tmp/sgmaps/lights_fix2/st/fill4, NNLS against 1.1's lightmap in each room, overshoot weighted x3), their
# strength from a relight's measured lift. A few strong ones (up to 52) left pools on floors and walls (1.4-1.5 of
# 1.1) and the wagons' compartments at 0.6: up to ten weaker ones a room, 16-36 units off the walls (the middle
# wagon's at 0.8 of the fit: its north and up faces lay at 1.42), but in the east room and the one over the middle
# building, where the weaker ones left faces at 0.6 (~/tmp/sgmaps/lights_fix2/st/fill)
# ({room: (colour, [(x, y, z, light)])}; the colour 1.1's in the room)
ROOM_FILLS = {
    "wagon_west": ("0.91 0.94 1", [(838, -1595, 94, 8), (934, -1595, 94, 8), (886, -1659, 94, 10.6),
                     (870, -1659, 94, 6.1), (950, -1595, 94, 5.4), (774, -1659, 94, 10.8), (822, -1595, 94, 6),
                     (998, -1643, 94, 14.4), (742, -1595, 94, 7.2), (742, -1659, 78, 4.8)]),
    "wagon_mid": ("0.86 0.91 1", [(1819, -1659, 94, 14.6), (1771, -1595, 94, 10.6), (1931, -1659, 94, 14.6),
                    (1691, -1595, 94, 12.4), (1691, -1659, 94, 9.2), (1707, -1659, 78, 6.3),
                    (1867, -1595, 94, 3.9), (1883, -1595, 94, 8.6), (1979, -1595, 94, 8.3),
                    (1931, -1627, 46, 2.3)]),
    "wagon_east": ("0.9 0.93 1", [(2283, -1659, 94, 12.7), (2155, -1595, 94, 13.4), (2395, -1627, 46, 3.4),
                     (2347, -1579, 94, 17.6), (2235, -1595, 94, 8.5), (2411, -1643, 46, 3.7),
                     (2427, -1595, 94, 8.9), (2379, -1643, 46, 2.9), (2155, -1643, 94, 11.5),
                     (2267, -1659, 94, 2.2)]),
    "car": ("0.88 0.92 1", [(558, -3512, 46, 8.5), (542, -3336, 94, 11), (542, -3544, 94, 5.5),
              (542, -3256, 94, 6.3), (542, -3400, 94, 6.8), (558, -3480, 46, 2.5)]),
    "gun_room": ("0.99 0.99 1", [(2954, -2640, 114, 28.9), (2858, -2752, 98, 11.5), (2746, -2592, 98, 21.8),
                   (2922, -2800, 98, 14.6), (2954, -2544, 98, 26.4), (2858, -2816, 98, 4.7),
                   (2954, -2752, 98, 2.3), (2922, -2688, 82, 8.4), (2746, -2544, 98, 7.2), (2858, -2832, 98, 2.1)]),
    "upstairs": ("0.97 0.98 1", [(3258, -2444, 324, 19.8), (3210, -2492, 340, 8.6), (3194, -2476, 308, 3.8),
                   (3226, -2492, 308, 2), (3194, -2492, 308, 4.1), (3210, -2476, 308, 3.9)]),
    "east_room": ("0.87 0.93 1", [(3541, -2848, 107, 17.2), (3541, -2824, 131, 11.3), (3517, -2800, 107, 11.6)]),
    "mid_upper": ("0.86 0.94 1", [(1599, -2532, 213, 39), (1647, -2532, 213, 35.7)])}


def light_shader(old):
    return "sg_glass/sgmaps_station_" + old.split("/")[1] + "_light"


def light_game_shader(old):
    value, image, backsplash, rgb = ENTITY_LIGHTS[old]
    return f"""
textures/{light_shader(old)}
{{
	qer_editorimage {image}
""" + light_colour(rgb, image) + f"""\
	surfaceparm nolightmap
	surfaceparm trans
	surfaceparm nonsolid
	surfaceparm nomarks
	surfaceparm noimpact
	q3map_surfacelight {value}
""" + (f"\tq3map_backsplash {backsplash} 0\n" if backsplash is not None else "") + """	{
		map $whiteimage
		blendFunc GL_ZERO GL_ONE
	}
}
"""


CASE = "sg_glass/sgmaps_station_lightcase"  # the other faces of a light's copy: unseen, no light
CASE_SHADER = f"""
textures/{CASE}
{{
	qer_editorimage textures/sg_glass/glass_glasstex.tga
	surfaceparm nolightmap
	surfaceparm trans
	surfaceparm nonsolid
	surfaceparm nomarks
	surfaceparm noimpact
	{{
		map $whiteimage
		blendFunc GL_ZERO GL_ONE
	}}
}}
"""

GAME_SHADERS = (f"// tools/maps/{NAME}/map.py: shaders of the rebuilt {NAME}\n" +
                CN.rock_shader(CLIFF_MODEL[len("textures/"):], F.image(ROCK_IMAGES[0]), F.image(ROCK_IMAGES[1]),
                               None) +
                CN.ground_shader(SAND_MODEL, F.image(SAND), F.image(SAND)) +
                "".join(C.roof_shader(new, F.image(old), None) for old, new, _ in WEATHERED) +
                "".join(light_game_shader(s) for s in ENTITY_LIGHTS) + CASE_SHADER)
GAME_SHADERS += f"""
textures/{WHEEL}
{{
	qer_editorimage textures/joekari_wood/wood_wheel1_trans.tga
	surfaceparm trans
	surfaceparm alphashadow
	surfaceparm nonsolid
	cull none
	{{
		diffuseMap textures/joekari_wood/wood_wheel1_trans
		alphaFunc GE128
	}}
}}

textures/{WHEEL}_edge
{{
	qer_editorimage textures/joekari_wood/wood_wheel1_edge.jpg
	surfaceparm nonsolid
	cull none
	{{
		diffuseMap textures/joekari_wood/wood_wheel1_edge
	}}
}}
"""

# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {CLIFF_MODEL: "textures/" + ROCK, SAND_MODEL: "textures/" + SAND,
               **{"textures/" + new: "textures/" + old for old, new, _ in WEATHERED},
               **{"textures/" + light_shader(s): "textures/" + s for s in ENTITY_LIGHTS},
               "textures/" + CASE: "textures/sg_glass/glass_clear",
               "textures/" + WHEEL: "textures/" + WHEELS["brush_shader"],
               "textures/" + WHEEL + "_edge": "textures/" + WHEELS["brush_shader"]}


def seen(b):
    return {s for s in b.shaders if not s.startswith("common/") and s != "joekari_q3map/hintskip"}


def sky_planes(world):
    """the sky's faces towards the map (the lid and the west and north walls) as planes [(normal, dist)], the map
    inside them"""
    import mapfile
    planes = {(tuple(-np.asarray(n) + 0.0), -d) for b in world if SKY in b.shaders
              for i, (n, d, sh) in enumerate(b.faces)
              if sh == SKY and np.ptp(mapfile.face_polygon(b, i), axis=0).max() > 500}
    return [(np.array(n), d) for n, d in sorted(planes)]


def wall_rooms(world, depth=48):
    """the rooms behind the walls that stand back to back with a rock brush (the back walls of the hotel and the
    shops on the south cliff's 13 units thin slab, of the houses at the south end) as convex regions [[(normal,
    dist)]], inside: normal . p <= dist: the face both share swept from 1 unit inside the wall (at most 16 thick)
    depth units on. The rock, displaced off the slab, came through the 5 units thin walls (lumps 30 units into
    the hotel by its stairs)"""
    import mapfile
    rock = [b for b in world if {ROCK, ROCK_WALL} & set(b.shaders)]
    walls = [b for b in world if not {ROCK, ROCK_WALL} & set(b.shaders) and seen(b) - {SKY}]

    def sides(p, n):  # the planes through a face polygon's edges, the polygon inside
        out = []
        for a, b in zip(p, np.roll(p, -1, 0)):
            s = np.cross(b - a, n)
            s /= np.linalg.norm(s)
            out.append((s, s @ a) if s @ p.mean(0) <= s @ a else (-s, -(s @ a)))
        return out
    regions = []
    for r in rock:
        for i, (n, d, _) in enumerate(r.faces):
            if abs(n[2]) > 0.1:
                continue
            pr = mapfile.face_polygon(r, i)
            for w in walls:
                for j, (m, e, _) in enumerate(w.faces):
                    if n @ m > -0.999 or abs(d + e) > 0.5 or np.ptp(w.verts() @ n) > 16:  # (a wall, no ground)
                        continue
                    pw = mapfile.face_polygon(w, j)
                    lo, hi = np.maximum(pr.min(0), pw.min(0)), np.minimum(pr.max(0), pw.max(0))
                    if (hi - lo < -0.1).any() or sorted(hi - lo)[1] < 16:
                        continue
                    regions.append(sides(pr, n) + sides(pw, n) + [(-n, -(d + 1)), (n, d + depth)])
    return regions


def region_cut(ply, regions):
    """the parts of the model (PLY, y up) inside the convex regions [[(normal, dist)]] (Quake coordinates) cut
    away: triangles across a region's planes split, every property interpolated (dm_mine's clip_ply). Returns how
    many triangles changed"""
    head, V, F = MI.read_ply(ply)
    V = list(V)
    regs = [[(np.array([n[0], n[2], -n[1]], float), d) for n, d in r] for r in regions]

    def split(poly, n, d):  # (the part inside, the part outside)
        s = [V[i][:3] @ n - d for i in poly]
        ins, outs = [], []
        for k, i in enumerate(poly):
            k1 = (k + 1) % len(poly)
            (ins if s[k] <= 0 else outs).append(i)
            if (s[k] <= 0) != (s[k1] <= 0):
                v = V[i] + s[k] / (s[k] - s[k1]) * (V[poly[k1]] - V[i])
                v[3:6] /= max(np.linalg.norm(v[3:6]), 1e-9)
                V.append(v)
                ins.append(len(V) - 1)
                outs.append(len(V) - 1)
        return ins, outs
    new, changed = [], 0
    for tri in F:
        pieces = [list(tri)]
        for r in regs:
            nxt = []
            for p in pieces:
                if any(min(V[i][:3] @ n - d for i in p) > 0 for n, d in r):
                    nxt.append(p)
                    continue
                for n, d in r:
                    p, outs = split(p, n, d)
                    if len(outs) >= 3:
                        nxt.append(outs)
                    if len(p) < 3:
                        break
            pieces = nxt
        if pieces != [list(tri)]:
            changed += 1
        new += [[p[0], p[k], p[k + 1]] for p in pieces for k in range(1, len(p) - 1)]
    MI.write_ply(ply, head, np.array(V), np.array(new).reshape(-1, 3))
    return changed


def rock_input(text):
    """the decompiled map for cliffs.py: the sky's brushes no solid (common/skip)"""
    import mapfile
    swap = {b.span: b.text.replace(f" {SKY} ", " common/skip ").replace(" common/caulk ", " common/skip ")
            for b in mapfile.world_brushes(text) if SKY in b.shaders}
    return C.replace_brushes(text, [], swap)


def static_models(bsp, out):
    """1.1's models on the func_statics: misc_models that 1.1's compile attached to them (misc_model "target" =
    the func_static's targetname; their own brushes are origin and nodraw only, or a fire), so decompiling lost
    them. Their surfaces of models/ shaders from 1.1's BSP model of each, in its coordinates, one OBJ per entity
    and shader (dm_steamboat's rotating_models() for func_statics): [{model, shader, target, origin, tris}]. The
    misc_model stands at the func_static's origin: q3map2 moves the model by it and back (it subtracts the origin
    of the entity a misc_model targets); at 0 0 0, outside the map, it counted as a leak"""
    import struct
    from bspmodels import VERT, read_bsp
    from terrain import write_obj
    d = read_bsp(str(bsp))
    L = [struct.unpack_from("<ii", d, 8 + 8 * i) for i in range(17)]
    shaders = [d[L[1][0] + i * 72:L[1][0] + i * 72 + 64].split(b"\0")[0].decode() for i in range(L[1][1] // 72)]
    V = np.frombuffer(d[L[10][0]:L[10][0] + L[10][1]], VERT)
    I = np.frombuffer(d[L[11][0]:L[11][0] + L[11][1]], "<i4")
    ents = [dict(re.findall(r'"([^"]*)" "([^"]*)"', e)) for e in
            re.findall(r"\{[^{}]*\}", d[L[0][0]:L[0][0] + L[0][1]].decode("latin-1"))]
    models = []
    for e in ents:
        if e.get("classname") != "func_static" or "targetname" not in e:
            continue
        o = np.array(e["origin"].split(), float)
        first, num = struct.unpack_from("<6f4i", d, L[7][0] + 40 * int(e["model"][1:]))[6:8]
        by = {}
        for k in range(first, first + num):
            s = struct.unpack_from("<12i", d, L[13][0] + k * 104)
            if s[2] not in (1, 3) or not s[6] or not shaders[s[0]].startswith("models/"):
                continue
            by.setdefault(shaders[s[0]], []).append((V[s[3]:s[3] + s[4]], I[s[5]:s[5] + s[6]].reshape(-1, 3)))
        for sh, parts in sorted(by.items()):
            P, T, ST, N = [], [], [], []
            for v, t in parts:
                t = t + sum(len(x) for x in P)
                P.append(v["p"].astype(float))
                ST.append(v["st"].astype(float))
                N.append(v["n"].astype(float))
                T.append(t)
            P, ST, N, T = np.vstack(P), np.vstack(ST), np.vstack(N), np.vstack(T)
            # write_obj wants faces counter-clockwise seen from the front: the side the normals face
            g = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
            back = np.einsum("ij,ij->i", g, N[T].sum(1)) < 0
            T[back] = T[back][:, ::-1]
            name = f"static_{e['targetname']}_{len(models):02d}.obj"
            write_obj(out / name, P, T, sh.replace("/", "_"), ST, N)
            models.append({"model": name, "shader": sh, "target": e["targetname"], "origin": e["origin"],
                           "tris": len(T)})
    return models


def entity_lights(text):
    """unseen world copies of the brushes of brush entities that carry a light shader (ENTITY_LIGHTS), and of the
    world's windows: the light faces take the light's copy shader, the others CASE. A window's pane lights only
    indoors (its faces whose outside has open sky above take CASE, and so do its edges): 1.1 lit no pools on the
    walls round its windows outside (lampprobe.py: the sky's blue there), the copies lit both sides"""
    import mapfile
    solid = [b for b in mapfile.world_brushes(text) if not all(NOT_BLOCKING.match(s) for s in b.shaders) and
             not {SKY} & set(b.shaders)]
    boxes = np.array([np.r_[b.verts().min(0), b.verts().max(0)] for b in solid])

    def blocked(o, r, top):
        """a solid world brush on the ray o + s r (s >= 0) below the height top"""
        s1 = (top - o[2]) / r[2]
        lo, hi = np.minimum(o, o + s1 * r), np.maximum(o, o + s1 * r)
        near = np.flatnonzero((boxes[:, :3] <= hi).all(1) & (boxes[:, 3:] >= lo).all(1))
        for k in near:
            a, z = 0.0, s1
            for n, d, _ in solid[k].faces:  # n.(o + s r) <= d
                c, w = d - n @ o, n @ r
                if abs(w) < 1e-9:
                    if c < 0:
                        break
                elif w > 0:
                    z = min(z, c / w)
                else:
                    a = max(a, c / w)
            else:
                if a < z:
                    return True
        return False

    def open_sky(q, out):
        """open sky over q: straight up or leaning away from the wall (out) by 30 to 60 degrees (past eaves)"""
        return any(not blocked(q, np.array([out[0] * np.sin(a), out[1] * np.sin(a), np.cos(a)]), 440)
                   for a in np.radians([0, 30, 45, 60]))
    out = []
    for k, e in enumerate(re.split(r"(?=// entity \d+\n)", text)[1:]):
        for m in mapfile.BRUSH.finditer(e):
            b = mapfile.Brush(m.group(0), None)
            if not set(b.shaders) & set(ENTITY_LIGHTS) or k == 0 and not set(b.shaders) & set(WINDOWS):
                continue
            faces = iter(range(len(b.faces)))
            polys = [mapfile.face_polygon(b, i) for i in range(len(b.faces))]
            areas = [np.linalg.norm(sum(np.cross(p, r) for p, r in zip(q, np.roll(q, -1, 0)))) for q in polys]

            def sub(f):
                i, sh = next(faces), f.group(10)
                lit = sh in ENTITY_LIGHTS
                if lit and sh in WINDOWS:  # a window: not out of its outdoor side nor its edges
                    n = b.faces[i][0]
                    lit = areas[i] > 0.5 * max(areas) and not open_sky(polys[i].mean(0) + 16 * n, n)
                return f.group(0).replace(f" {sh} ", f" {light_shader(sh) if lit else CASE} ", 1)
            out.append(mapfile.FACE.sub(sub, b.text))
    return out


# brushes that let light through or are no brushes for the light (the lamps' points may lie in them)
NOT_BLOCKING = re.compile(r"^(common/(hint|skip|botclip|weapclip|clip|playerclip|nodraw|trigger|donotenter|"
                          r"ladder)|joekari_q3map/hintskip)$")


def lamp_lights(text, bsp):
    """[(origin, (light, fade), shader, lamp centre)] of a point light by each lamp of POINT_LAMPS: the world's
    brushes of each shader grouped (boxes within 2 units); the point 3 units out of the group's box: on the side
    away from a wall the box stands against, else +-x, +-y at its middle's height, under it, over it; the first in
    1.1's map (a vis cluster) and in no world brush that blocks light"""
    import mapfile
    from cliffs import clusters
    world = mapfile.world_brushes(text)
    solid = [b for b in world if not set(b.shaders) & set(LAMP_SHADERS) and
             not all(NOT_BLOCKING.match(s) for s in b.shaders)]
    boxes = np.array([np.r_[b.verts().min(0), b.verts().max(0)] for b in solid])

    def inside(q):
        for k in np.flatnonzero((boxes[:, :3] - 1 <= q).all(1) & (boxes[:, 3:] + 1 >= q).all(1)):
            if all(n @ q - d < 1 for n, d, _ in solid[k].faces):
                return True
        return False
    out = []
    for shader, values in POINT_LAMPS.items():
        lamps = []
        for b in world:
            if shader in b.shaders:
                area = 0.0
                for i, s in enumerate(b.shaders):
                    if s == shader:
                        q = mapfile.face_polygon(b, i)
                        area += 0.5 * np.linalg.norm(sum(np.cross(q[k], q[(k + 1) % len(q)])
                                                         for k in range(len(q))))
                v = b.verts()
                lamps.append((v.min(0), v.max(0), area))
        parent = list(range(len(lamps)))

        def root(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i
        for i in range(len(lamps)):
            for j in range(i):
                if (lamps[i][0] <= lamps[j][1] + 2).all() and (lamps[j][0] <= lamps[i][1] + 2).all():
                    parent[root(i)] = root(j)
        groups = {}
        for i in range(len(lamps)):
            groups.setdefault(root(i), []).append(lamps[i])
        for g in groups.values():
            area = sum(x[2] for x in g)
            light = next((v, fade) for most, v, fade in values if area < most)
            lo, hi = np.min([x[0] for x in g], 0), np.max([x[1] for x in g], 0)
            c, h = (lo + hi) / 2, (hi - lo) / 2 + 3
            dirs = [np.array(o, float) for o in ([1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, -1],
                                                 [0, 0, 1])]
            cands = [c + o * h for o in dirs]
            free = [k >= 0 and not inside(q) for q, k in zip(cands, clusters(bsp, np.array(cands)))]
            away = [i for i in range(4) if free[i] and not free[i ^ 1]]  # (i ^ 1: the opposite side)
            pick = away[0] if away else next(i for i in range(6) if free[i])
            out.append((np.round(cands[pick]), light, shader, c))
    return out


def base_edit(text, work):
    """the decompiled map with the rock's faces and the sand's tops unseen, the log walls' faces unseen (logs.py's
    models show them), the wheel discs gone (wheels.py's models replace them), a box of caulk around it and the
    authors' credit"""
    import mapfile
    world = mapfile.world_brushes(text)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    for key, sh in (("rock", ROCK), ("rock_wall", ROCK_WALL), ("paving", PAVING), ("sky", SKY)):
        n = sum(sh in b.shaders for b in world)
        assert n == COUNTS[key], (key, n)
    sand = [b for b in world if any(s == SAND and n[2] > 0.05 for n, _, s in b.faces)]
    assert len(sand) == COUNTS["sand"], len(sand)
    discs = [b for b in world if WHEELS["brush_shader"] in b.shaders]
    assert len(discs) == COUNTS["discs"], len(discs)
    rims = {tuple(s) for s in json.loads((out / "wheels.json").read_text())["rims"]}
    logs = {}
    for span, i in json.loads((out / "logs.json").read_text())["faces"]:
        logs.setdefault(tuple(span), set()).add(i)
    hidden = {}
    for b in world:
        if b.span in rims:
            hidden[b.span] = C.hide(b.text, seen(b))
            continue
        faces = {i for i, (n, _, sh) in enumerate(b.faces)
                 if sh in (ROCK, ROCK_WALL) or (n[2] > 0.05 and sh == SAND)} | logs.get(b.span, set())
        if faces:
            hidden[b.span] = C.hide_faces(b, faces)
    for b, faces in F.axle_ends(world, discs).items():
        hidden[b.span] = F.caulk_faces(mapfile.Brush(hidden.get(b.span, b.text), b.span), faces)
    text = C.replace_brushes(text, [b.span for b in discs], hidden)
    # the houses' brushes become unseen and trans (detail): a box of caulk around everything keeps the map
    # closed, flush with the outermost brushes (the sky's and the rock's walls). The map lies north-east of the
    # origin, where the misc_models stand (origin 0 0 0): outside the map they would be a leak, so the box
    # reaches over the origin too (the space between is closed and unseen)
    v = np.vstack([b.verts() for b in world if len(b.verts())] + [np.array([[-64, -64, 0], [64, 64, 64]])])
    at = EP.end_of_world(text)
    text = text[:at] + C.box_hull(v.min(0), v.max(0), 16) + text[at:]
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    return text.replace(old, f'"message" "{MESSAGE}"', 1)


def models(work):
    import mapfile
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    out.mkdir(parents=True, exist_ok=True)
    src = work / f"{NAME}_decompiled.map"
    bsp = work / f"orig/{NAME}.bsp"
    blender = C.blender
    blender(work, "wheels", dict(WHEELS, map=str(src), out=str(out)))
    blender(work, "logs", dict(LOGS, map=str(src), out=str(out), paks=PAKS))
    blender(work, "lostmodels", dict(LOST, bsp=str(bsp), map=str(src), out=str(out)))
    statics = static_models(bsp, out)
    (out / "statics.json").write_text(json.dumps(statics, indent=1))
    print("static models:", len(statics), sum(m["tris"] for m in statics))
    world = mapfile.world_brushes(src.read_text())
    planes = sky_planes(world)
    assert len(planes) == 3, planes  # (the lid, the west and the north wall)
    rin = work / f"{NAME}_rock.map"
    rin.write_text(rock_input(src.read_text()))
    blender(work, "cliffs", dict(CLIFFS, name="cliffs", shaders=[ROCK, ROCK_WALL], map=str(rin), out=str(out),
                                 paks=PAKS, bsp=str(bsp)))
    ply = out / "cliffs.ply"
    hiding = [b for b in world if not {ROCK, ROCK_WALL} & set(b.shaders) and seen(b) and
              not any(re.search(CN.SEE_THROUGH, x, re.I) for x in seen(b))]
    print("rock triangles cut at the sky:", MI.clip_ply(ply, planes))
    print("rock triangles cut out of the rooms behind thin walls:", region_cut(ply, wall_rooms(world)))
    print("rock triangles inside other solids dropped:", CN.inside_cut(ply, hiding))
    blender(work, "ground", {"name": "sand", "shaders": [SAND], "cell": 48, "smooth": 40, "blend": SAND_BLEND,
                             "map": str(src), "out": str(out), "paks": PAKS}, "sand")
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(src.read_text(), work))
    blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=PAKS, fields=None))
    bld = json.loads((out / "buildings.json").read_text())
    print("trim triangles on other faces dropped:", MX.trims_on_faces(out, bld))
    culled = {m["model"]: MX.cull_unseen(out / m["model"], bsp) for m in bld["models"]}
    # (a model left empty would stop q3map2: edit() leaves those out)
    (out / "culled.json").write_text(json.dumps(culled, indent=1))
    print("culled (unseen in 1.1):", sum(d for d, _ in culled.values()), "of", sum(t for _, t in culled.values()))


def edit(text, work):
    import mapfile
    lights = entity_lights(text)
    points = lamp_lights(text, work / f"orig/{NAME}.bsp")
    assert len(points) == COUNTS["point_lamps"], len(points)
    text = base_edit(text, work)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    bld = json.loads((out / "buildings.json").read_text())
    wheels = json.loads((out / "wheels.json").read_text())
    spans = {tuple(s) for s in bld["brushes"]}
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    hidden = {s: C.hide(brushes[s].text, seen(brushes[s])) for s in spans}
    text = C.replace_brushes(text, [], hidden)
    print("entity lights copied into the world:", len(lights))
    at = EP.end_of_world(text)
    text = text[:at] + "".join(lights) + text[at:]
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it); the rock's and
    # the sand's stay opaque: their brushes seal the map and shade it as in 1.1, the models lie on or a few units
    # in front of them
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    opaque = {HIDDEN + s for s in (ROCK, ROCK_WALL, SAND)}
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / f"sgmaps_{NAME}.shader").write_text(GAME_SHADERS)
    (scripts / f"aa_{NAME}_sky.shader").write_text(SKY_COMPILE)
    (scripts / f"aa_{NAME}_lamps.shader").write_text(LAMPS_COMPILE)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n" + ("" if s in opaque else "\tsurfaceparm trans\n") + "}\n"
        for s in used))
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    # the rock casts its shadow itself: the hidden rock brushes cast none under today's q3map2 (dm_canyon's)
    ents = [dict(lit, model=f"{path}/cliffs.ply", _remap=f"*;{CLIFF_MODEL}", _receiveshadows="1"),
            dict(lit, model=f"{path}/sand.ply", _remap=f"*;{SAND_MODEL}", _receiveshadows="1")]
    culled = json.loads((out / "culled.json").read_text())
    shown = [m for m in bld["models"] if culled[m["model"]][0] < culled[m["model"]][1]]
    for m in shown + wheels["models"] + json.loads((out / "logs.json").read_text())["models"]:
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}"))
    for m in json.loads((out / "lostmodels.json").read_text())["models"]:  # (full_names: models/... keep theirs)
        sh = m["shader"] if m["shader"].startswith("models/") else "textures/" + m["shader"]
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;{sh}"))
    # the func_statics' models ride on them again (misc_model "target" = its targetname); 1.1 lit them by vertex,
    # entities cast no shadow
    for m in json.loads((out / "statics.json").read_text()):
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;{m['shader']}", target=m["target"],
                         origin=m["origin"], _castshadows="0"))
    ents += [{"classname": "light", "origin": "%d %d %d" % tuple(o), "light": f"{v:g}", "_color": LAMP_RGB,
              **({"spawnflags": "1", "fade": f"{fade:g}"} if fade else {})} for o, (v, fade), _, _ in points]
    ents += [{"classname": "light", "origin": f"{x} {y} {z}", "light": f"{v:g}", "_color": c}
             for c, fills in ROOM_FILLS.values() for x, y, z, v in fills]
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    old = '"_ambient" "8"'
    assert old in text
    return text.replace(old, f'"_minLight" "{MINLIGHT}"', 1)


def package(work, out):
    """the game shaders go into the package with the map"""
    (out / "scripts").mkdir(exist_ok=True)
    shutil.copy(work / f"base/smokinguns/scripts/sgmaps_{NAME}.shader", out / "scripts")
