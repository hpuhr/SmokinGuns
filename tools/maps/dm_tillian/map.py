"""dm_tillian ("Tillian - by Lixus"): the steps tools/maps/build.py runs for this map (1.1 has no br_ variant:
neither sg_pak0.pk3 nor included_fanpak0.pk3 has a br_tillian).

A small wooden town on a plain of cracked earth under an orange afternoon sun from the south, fenced in on three
sides: a barn with a round roof, two-storey houses of planks and plaster, a saloon with a tiled roof, a paved yard
with a well between them, a few big trees, a wagon road running east into a canyon of red rock. The ground is large
sloped brush facets of 1.1's cracked earth (sg_sand/sand_ground1_phong), the road the same earth with wheel ruts
(sand_ground1b), a grassy hill in the south (grass_drygrass2_phong) and the yard's grey paving
(sg_dirt/dirt_erosion3); their tops become models on the old faces with the normals averaged over the facets
(ground.py); the earth gets 1.1's sandier earth of the same set in broad patches, the grass and the paving their
own image shifted against the repeats, the road keeps its one image. The canyon's rock in the east and three
boulders in the town are about 25 flat brushes of sg_stone/stone_rock5_phong; they become meshes pushed out by
layered noise with 1.1's second image of the rock (stone_rock5b) in broad patches and a gentle foot into the earth,
cut exactly at the sky (cliffs.py; the boulders, which players walk round, pushed out little).
The opaque brushwork of the houses, fences and wagons becomes bevelled models with corner boards on wooden
walls, raised crate frames and weathered roofs; the wagons' flat wheels become modelled ones. The trees' trunks
and leaves, the plants, the doors and windows (func_door_rotating, func_breakable) and all other entities keep
their brushes and keys; the patches cast no shadow, as in 1.1's compile; the windows light the rooms and porches by
unseen area-light brushes in their panes, the oil lamps by point lights, and a compile-only copy of the sky shader
gives the shade 1.1's light.
Brushes a model replaces stay as unseen collision.
The original author stays credited in the map's message.

Helpers come from the maps of the same kind (loaded by path, not copied): dm_canyon (rock, foot and ground
helpers) and with it br_farm and br_cobber, dm_mine (cut at the sky), dm_dry (window lights) and with it br_elpaso,
br_santacruz (patches without shadow).
"""
import importlib.util, json, re, shutil

from pathlib import Path

import numpy as np

NAME = "dm_tillian"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "Tillian - by Lixus"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
COUNTS = {"rock": 22, "boulders": 3, "sand": 83, "tracks": 9, "grass": 16, "yard": 9, "discs": 13, "wheels": 13,
          "patches": 174, "windows": 32, "chimneys": 23}


def load(name):
    """another map's recipe, for its helpers"""
    spec = importlib.util.spec_from_file_location(f"map_{name}_helpers", TOOLS / f"{name}/map.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


CN = load("dm_canyon")
MI = load("dm_mine")  # clip_ply
DR = load("dm_dry")  # window_lights
EP = DR.EP  # br_elpaso: glass without light, box_brush, end_of_world
F, C = CN.F, CN.C
SC = load("br_santacruz")
SC.COUNTS = dict(SC.COUNTS, patches=COUNTS["patches"])  # (its unshadowed_patches() asserts the count)
PAKS = CN.PAKS

ROCK = "sg_stone/stone_rock5_phong"
SAND = "sg_sand/sand_ground1_phong"
TRACKS = "sg_sand/sand_ground1b"
GRASS = "sg_grass/grass_drygrass2_phong"
YARD = "sg_dirt/dirt_erosion3"
TRUNK = "sg_wood1/wood_tree1"
# the sky: cliffs.py takes sky brushes for solids and wrapped the canyon's rock into the lid and the east wall, and
# where 1.1's vis clusters end its fillet was cut away in voxel steps (teeth against the sky along the tops of the
# rock). So the sky is no solid for cliffs.py and the mesh is cut exactly at the sky's planes (dm_mine's recipe):
# the rock runs into the sky as in 1.1
SKY = "sg_sky/silvercitysky"
GROUND_SHADERS = [SAND, TRACKS, GRASS, YARD]
# the boulders in the town: rock brushes west of this
BOULDERS_X = 1400

# the canyon in the east: dm_canyon's settings for the same rock (1.1's scale 0.5 of its 512 image) pushed out
# further near the ground (with amp 30 and near 32/64/180 its faces, a few hundred units wide, stood nearly as flat
# as 1.1's), with a sloped foot into the earth. The boulders stand where players walk and take cover: pushed out
# little, so the rock one sees stays near the brushes that stop bullets
CLIFFS = {
    "rock": {"model": "textures/sg_stone/sgmaps_tillian_rock",
             "voxel": 6, "iso": 2.5, "keep": 9,
             "displace": {"noise": [[260, 160, 1.0], [400, 22, 0.9], [70, 40, 0.45], [22, 9, 0.2]],
                          "amp": 44, "low": 6, "near": [4, 24, 48, 140]},
             "tex": {"size": [512, 512], "tex": [0, 0, 0, 0.5, 0.5]},
             "blend": {"noise": [[700, 1.0], [260, 0.6], [90, 0.25]], "bias": 0.4, "softness": 0.35},
             "tris": 50000,
             "foot": {"shaders": [SAND, TRACKS], "radius": 40, "sink": 7}},
    "boulders": {"model": "textures/sg_stone/sgmaps_tillian_boulders",
                 "voxel": 4, "iso": 1.5, "keep": 6,
                 "displace": {"noise": [[120, 90, 1.0], [200, 14, 0.7], [40, 24, 0.45], [12, 6, 0.2]],
                              "amp": 8, "low": 3, "near": [2, 12, 24, 64]},
                 "tex": {"size": [512, 512], "tex": [0, 0, 0, 0.5, 0.5]},
                 "blend": {"noise": [[400, 1.0], [150, 0.6], [50, 0.25]], "bias": 0.4, "softness": 0.35},
                 "tris": 12000,
                 "foot": {"shaders": [SAND, TRACKS], "radius": 24, "sink": 5, "lock": 1}},
}
ROCK_IMAGES = ("sg_stone/stone_rock5", "sg_stone/stone_rock5b")

# the ground: {name: (1.1 shader, model shader, image, second image or None, shift of the second or None, blend)}.
# The earth with 1.1's sandier earth of its set (sand_ground1d) in broad patches; the grass and the paving with
# their own image again, shifted against the repeats. The road keeps its one image: the HD sand_ground1b paints the
# ruts far fainter than 1.1's, and its cracks are not sand_ground1's, so a blend into the plain earth washed the
# ruts out and crossed two crack patterns
NO_BLEND = {"noise": [[500, 1.0]], "bias": 9, "softness": 0.3}  # (ground.py needs one: a weight of ~0)
GROUND = {
    "sand": (SAND, "textures/sg_sand/sgmaps_tillian_sand", "sg_sand/sand_ground1", "sg_sand/sand_ground1d",
             "0.37 0.61", {"noise": [[700, 1.0], [260, 0.6], [90, 0.3]], "bias": 0.9, "softness": 0.3}),
    "tracks": (TRACKS, "textures/sg_sand/sgmaps_tillian_tracks", "sg_sand/sand_ground1b", None, None, NO_BLEND),
    "grass": (GRASS, "textures/sg_grass/sgmaps_tillian_grass", "sg_grass/grass_drygrass2",
              "sg_grass/grass_drygrass2", "0.43 0.29",
              {"noise": [[700, 1.0], [260, 0.6], [90, 0.3]], "bias": 0.4, "softness": 0.3}),
    "yard": (YARD, "textures/sg_dirt/sgmaps_tillian_yard", "sg_dirt/dirt_erosion3", "sg_dirt/dirt_erosion3",
             "0.37 0.61", {"noise": [[400, 1.0], [150, 0.6], [60, 0.3]], "bias": 0.4, "softness": 0.3}),
}
GROUND_CELL, GROUND_SMOOTH, GROUND_RADIUS = 48, 50, 96

# roofs (up faces high up, ranked by area): (1.1 shader, weathered copy, normal map or None); no normal maps:
# Daemon draws 1.1's own surfaces of the same textures (the walls beside the roofs) without one
ROOFS = [("sg_stone/stone_roof2f", "sg_stone/sgmaps_tillian_roof2f", None),
         ("sg_wood1/Wood_Gibwood", "sg_wood1/sgmaps_tillian_gibwood", None),
         ("sg_wood2/wood_wood28", "sg_wood2/sgmaps_tillian_wood28", None),
         ("sg_wood2/wood_planks3", "sg_wood2/sgmaps_tillian_planks3", None)]

# joekari's painted wheel (12 spokes) as in dm_fort; layout measured on wood_wheel1_trans
WHEEL = "joekari_wood/sgmaps_tillian_wheel1"
WHEELS = dict(F.WHEELS, face_shader=WHEEL, edge_shader=WHEEL + "_edge")

BUILDINGS = {
    "bevel_min_edge": 16, "fast_occlusion": True, "position_seed": True,
    # the ground and the rock stay brushes (their faces unseen, models in front), and so do the trees' trunks
    "skip_shaders": [ROCK, *GROUND_SHADERS, TRUNK],
    "not_occluders": ["common/weapclip", "common/nodraw", "common/ladder", "common/donotenter"],
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank (dm_fort's)
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117, "min_corner_face": 6},
    "window": r"window", "door": r"door",
    "wall": r"^sg_wood",
    "not_wall": r"crate|door|window|roof|furniture|coach|cartwheel|ladder|fence|filling|shelf|books|food|tree|"
                r"gib|woodpile",
    "weather": {"shaders": {a: b for a, b, _ in ROOFS}, "min_up": 0.3,
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3},
    # crate1, 1b and 1c paint a frame and a brace (dm_fort's measurements)
    "crates": {"shaders": ["sg_wood1/wood_crate1", "sg_wood1/wood_crate1b", "sg_wood1/wood_crate1c"],
               "layout": {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]],
                          "brace_width": 0.085, "depth": 0.04},
               "tiles_11": True},
}


def ground_shader(new, base, second, shift):
    """1.1's ground with a second image (if any) blended in by the vertex alpha, shifted against the repeats"""
    return f"""
{new}
{{
	qer_editorimage textures/{base}.jpg
	surfaceparm dust
	{{
		diffuseMap textures/{base}
	}}
""" + ("" if not second else f"""	{{
		diffuseMap textures/{second}
""" + (f"\t\ttcMod transform 1 0 0 1 {shift}\n" if shift else "") + """		blendFunc blend
		alphaGen vertex
	}
""") + "}\n"


GAME_SHADERS = (f"// tools/maps/{NAME}/map.py: shaders of the rebuilt {NAME}\n" +
                "".join(CN.rock_shader(c["model"][len("textures/"):], F.image(ROCK_IMAGES[0]),
                                       F.image(ROCK_IMAGES[1]), None) for c in CLIFFS.values()) +
                "".join(ground_shader(new, F.image(base), second and F.image(second), shift)
                        for _, new, base, second, shift, _ in GROUND.values()) +
                "".join(C.roof_shader(new, F.image(old), norm) for old, new, norm in ROOFS))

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

# the windows (glass_glass, q3map_surfacelight 600: 7 panes in the world, 25 in 24 func_breakables): 1.1's compile
# lit the rooms and porches from them; today's q3map2 lights nothing from brush entities' faces, and from the
# world's panes a hot halo on the wall round each (backsplash). So glass_glass compiles without its light
# (compile-only, br_elpaso's copy) and every pane gets an unseen world brush of WINDOW_SHADER in its middle plane
# (dm_dry's window_lights()): an area light without backsplash, WINDOW_LIGHT by the light check's facings (with the
# sky below and the lamps: N 0.94, E 1.11, W 1.04 of 1.1's light; down 0.28, its ceilings and the roofs' undersides
# in the attics, Wood_Gibwood and wood_planks1c, ~/tmp/sgmaps/tillian/lt/downshader.py)
GLASS_COMPILE = EP.GLASS_COMPILE
WINDOW_SHADER = "sg_glass/sgmaps_tillian_windowlight"
WINDOW_LIGHT = 1200
WINDOW_GAME_SHADER = f"""
textures/{WINDOW_SHADER}
{{
	qer_editorimage textures/sg_glass/glass_glasstex.tga
	surfaceparm nolightmap
	surfaceparm trans
	surfaceparm nonsolid
	surfaceparm nomarks
	surfaceparm noimpact
	q3map_surfacelight {WINDOW_LIGHT}
	q3map_lightRGB 1 1 0.72
	q3map_backsplash 0 0
	{{
		map $whiteimage
		blendFunc GL_ZERO GL_ONE
	}}
}}
"""
GAME_SHADERS += WINDOW_GAME_SHADER
DR.WINDOW_SHADER = WINDOW_SHADER  # (its window_lights() reads it)

# the oil lamps (glass chimneys of sg_sfx/White patches, 14 in the world, 2 in func_flares): 1.1's lightmaps have a
# warm pool round each that no surface in the BSP gives (lost light entities; q3map2 keeps none in the BSP), so
# each gets a point light in its chimney (the patches cast no shadow), of LAMP_COLOUR (1.1's lightmap colour round
# the lamps). Strength per lamp so that the surfaces seen from the chimney (rays in 200 directions within 160
# units, ~/tmp/sgmaps/tillian/lt/lampprobe.py, dm_dry's method) get as much above the floor as in 1.1's lightmaps:
# 0.84-1.17 of it after five builds (the light grows slower than the strength, unevenly from lamp to lamp). The
# flare's lamp at (-418 662 230) lit nothing in 1.1 (14 above the floor there, 12 without a lamp): strength 0, no
# light. {chimney's centre: strength}
LAMP_COLOUR = "1 0.92 0.6"
LAMP_DROP = 6  # under the centre: in the glass's bulb, below the shade, which 1.1's light lit from below
# the chimneys glow: the light inside left the glass as dark as the room, where 1.1's was near white (both with its
# lightmap); a copy of sg_sfx/White adds a warm glow to it
CHIMNEY = "sg_sfx/sgmaps_tillian_chimney"
CHIMNEY_GAME_SHADER = f"""
textures/{CHIMNEY}
{{
	qer_editorimage textures/sg_sfx/white.jpg
	{{
		diffuseMap textures/{F.image("sg_sfx/white")}
	}}
	{{
		map textures/{F.image("sg_sfx/white")}
		blendFunc add
		rgbGen const ( 0.75 0.72 0.5 )
	}}
}}
"""
GAME_SHADERS += CHIMNEY_GAME_SHADER
LAMPS = {(336, 708, 136): 21, (-220, 912, 136): 19, (-220, 744, 136): 21, (-1120, -204, 96): 11,
         (-800, -216, 96): 12, (-1172, 132, 41): 9, (-900, 208, 41): 8, (832, -392, 173): 31,
         (804, -16, 169): 28, (836, 112, 169): 27, (476, -48, 256): 17, (548, -320, 120): 19,
         (764, -80, 112): 23, (404, -72, 112): 24, (-418, 662, 230): 0, (262, -346, 22): 73}
# fill lights: nothing may be darker than 1.1 at the same spot (players must stay visible). After the relight the
# houses' ceilings, upper floors and the rooms away from the lamps were at 0.3-0.7 of 1.1's lightmaps (light check
# above the floor: down x0.30; render tiles of the ceilings 0.13-0.96 of 1.1). 1.1 lit them with light that its
# lamps and windows do not explain here (cause unknown). Point lights fitted per house to 1.1's lightmaps by
# ~/tmp/sgmaps/bright/fill.py (non-negative least squares over points on 1.1's lit surfaces against an
# inverse-square point light, overshoot on points already as bright as 1.1 weighted x3; the lift per unit
# calibrated by one relight), in the colour of the shortfall per house. {colour: {origin: strength}}
FILLS = {
    "1.00 0.97 0.98": {  # north house
        (-376, 866, 224): 26, (200, 802, 224): 21.2, (8, 930, 224): 25.7, (-184, 802, 224): 25.3,
        (392, 930, 96): 24.9, (72, 994, 96): 23.9, (264, 802, 224): 17.5, (-184, 994, 224): 20.1,
        (-184, 930, 224): 14.8, (8, 674, 224): 11.6, (-248, 866, 96): 14.8, (-248, 994, 224): 12.4,
        (392, 930, 224): 13.5, (-376, 802, 224): 12.1, (-312, 674, 224): 8.8, (136, 994, 96): 7.7,
        (392, 994, 96): 8, (-248, 866, 224): 9.3, (-56, 930, 224): 6.5, (8, 994, 224): 5},
    "0.91 0.92 1.00": {  # saloon and east houses
        (468, 156, 228): 64, (212, -356, 164): 32.5, (532, -420, 228): 34.9, (212, -356, 228): 33.6,
        (468, 220, 164): 16, (404, 220, 36): 11.8, (468, -36, 228): 16.6, (404, 156, 36): 16.7,
        (276, -292, 100): 15.1, (660, 156, 36): 23.9, (404, 156, 100): 12.6, (148, -36, 36): 17.1,
        (148, -36, 228): 19.9, (916, 156, 36): 16.7, (276, -356, 100): 12.5, (788, -36, 100): 10.1,
        (532, -356, 100): 11.1, (852, 156, 36): 14.3, (852, 156, 164): 14.3, (724, -100, 100): 10.2},
    "1.00 0.88 0.97": {  # barn
        (-1168, 140, 56): 13.8, (-784, -244, 56): 11, (-1296, 204, 248): 11.1, (-1104, -180, 56): 9.6,
        (-1040, 12, 56): 8.6, (-1040, 204, 376): 6.7, (-848, 204, 56): 9.6, (-1296, 268, 248): 8.9,
        (-784, 268, 248): 9.7, (-1040, 204, 504): 5.7, (-1360, 204, 248): 5.6, (-1040, 12, 120): 5.1,
        (-720, 268, 312): 8.5, (-976, 204, 440): 10.7, (-1232, 140, 56): 4.2, (-1168, 76, 56): 5.8,
        (-912, 140, 56): 3.8, (-1104, 76, 56): 3.5, (-720, 268, 248): 2.8, (-1104, 204, 440): 3},
}

# compile-only (loaded before the pk3's shaders, never packaged): 1.1's sky shader with the sun SUN instead of 90
# and the sky's light SKY instead of 100, the sky light's colour from the sky's top image. With 1.1's values
# today's q3map2 lit the faces in the shade (N, E, W) at 0.55 of 1.1's light above the floor, and warmer
# (~/tmp/sgmaps/tillian/lt/skytry.sh)
SUN, SKY_LIGHT = 82, 125
SKY_COMPILE = f"""textures/{SKY}
{{
	qer_editorimage env/redrocksky_ft.tga
	q3map_lightImage env/redrocksky_up.jpg
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm sky
	q3map_sunExt 1 .52 .15 {SUN} 271 32 1 16
	q3map_lightmapFilterRadius 0 8
	q3map_skylight {SKY_LIGHT} 5
	skyparms env/redrocksky - -
}}
"""

# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {**{c["model"]: "textures/" + ROCK for c in CLIFFS.values()},
               **{g[1]: "textures/" + g[0] for g in GROUND.values()},
               **{"textures/" + b: "textures/" + a for a, b, _ in ROOFS},
               "textures/" + WINDOW_SHADER: "textures/sg_glass/glass_glass",
               "textures/" + CHIMNEY: "textures/sg_sfx/White",
               "textures/" + WHEEL: "textures/" + WHEELS["brush_shader"],
               "textures/" + WHEEL + "_edge": "textures/" + WHEELS["brush_shader"]}


def seen(b):
    return {s for s in b.shaders if not s.startswith("common/")}


def rocks(world):
    """the canyon's rock brushes and the boulders'"""
    rock = [b for b in world if ROCK in b.shaders]
    return ([b for b in rock if b.verts()[:, 0].min() >= BOULDERS_X],
            [b for b in rock if b.verts()[:, 0].min() < BOULDERS_X])


def sky_planes(world):
    """the sky's faces towards the map (the lid and the walls) as planes [(normal, dist)], the map inside them"""
    import mapfile
    return [(-np.asarray(n), -d) for b in world if SKY in b.shaders for i, (n, d, sh) in enumerate(b.faces)
            if sh == SKY and np.ptp(mapfile.face_polygon(b, i), axis=0).max() > 1000]


def rock_input(text, name):
    """the decompiled map for one cliffs.py run: the other group's rock faces caulked (another solid), the sky's
    brushes no solid (common/skip)"""
    import mapfile
    world = mapfile.world_brushes(text)
    rock, boulders = rocks(world)
    other = boulders if name == "rock" else rock
    swap = {b.span: b.text.replace(f" {ROCK} ", " common/caulk ") for b in other}
    swap.update({b.span: b.text.replace(f" {SKY} ", " common/skip ").replace(" common/caulk ", " common/skip ")
                 for b in world if SKY in b.shaders})
    return C.replace_brushes(text, [], swap)


def base_edit(text, work):
    """the decompiled map with the rock's faces and the ground's tops unseen, the wagons' wheel discs gone
    (wheels.py's models replace them), a box of caulk around it and the author's credit"""
    import mapfile
    world = mapfile.world_brushes(text)
    rock, boulders = rocks(world)
    assert (len(rock), len(boulders)) == (COUNTS["rock"], COUNTS["boulders"]), (len(rock), len(boulders))
    for name, (sh, *_) in GROUND.items():
        n = sum(any(s == sh and nn[2] > 0.05 for nn, _, s in b.faces) for b in world)
        assert n == COUNTS[name], (name, n)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    discs = [b for b in world if WHEELS["brush_shader"] in b.shaders]
    assert len(discs) == COUNTS["discs"], len(discs)
    rims = {tuple(s) for s in json.loads((out / "wheels.json").read_text())["rims"]}
    hidden = {}
    for b in world:
        if b.span in rims:
            hidden[b.span] = C.hide(b.text, seen(b))
            continue
        faces = {i for i, (n, _, sh) in enumerate(b.faces) if sh == ROCK or (n[2] > 0.05 and sh in GROUND_SHADERS)}
        if faces:
            hidden[b.span] = C.hide_faces(b, faces)
    for b, faces in F.axle_ends(world, discs).items():
        hidden[b.span] = F.caulk_faces(b, faces)
    text = C.replace_brushes(text, [b.span for b in discs], hidden)
    # the houses' brushes become unseen and trans (detail): a box of caulk around everything keeps the map
    # closed, flush with the outermost brushes (the sky box's walls)
    v = np.vstack([b.verts() for b in world if len(b.verts())])
    at = text.rindex("}", 0, text.index("// entity 1"))
    text = text[:at] + C.box_hull(v.min(0), v.max(0), 16) + text[at:]
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    return text.replace(old, f'"message" "{MESSAGE}"', 1)


def lamp_chimneys(text):
    """centres of the sg_sfx/White patches' control points (rounded), in the world and in entities"""
    pat = re.compile(r"patchDef2\s*\{\s*sg_sfx/White\s*\([^)]*\)\s*\((.*?)\n\s*\)\s*\}", re.S)
    out = []
    for m in pat.finditer(text):
        v = np.array([[float(x) for x in q.split()[:3]] for q in re.findall(r"\(([-\d. ]+)\)", m.group(1))])
        out.append(np.round((v.min(0) + v.max(0)) / 2))
    return out


def window_lights(text):
    """dm_dry's window_lights() for the func_breakable panes, and the same for the world's panes"""
    import mapfile
    out = DR.window_lights(text)
    for b in mapfile.world_brushes(text):
        if "sg_glass/glass_glass" in b.shaders:
            lo, hi = b.verts().min(0), b.verts().max(0)
            c, k = (lo + hi) / 2, np.argmin(hi - lo)
            lo, hi = lo + 1, hi - 1
            lo[k], hi[k] = c[k] - 0.5, c[k] + 0.5
            out.append(EP.box_brush(lo, hi, WINDOW_SHADER, 94000 + len(out)))
    return out


def models(work):
    import mapfile
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_decompiled.map"
    bsp = work / f"orig/{NAME}.bsp"
    blender = C.blender
    blender(work, "wheels", dict(WHEELS, map=str(src), out=str(out)))
    world = mapfile.world_brushes(src.read_text())
    planes = sky_planes(world)
    assert len(planes) == 5, planes  # (the lid and four walls)
    hiding = [b for b in world if ROCK not in b.shaders and seen(b) and
              not any(re.search(CN.SEE_THROUGH, x, re.I) for x in seen(b))]
    tops = [(b.verts().min(0), b.verts().max(0)) for b in world
            if any(sh in GROUND_SHADERS and n[2] > 0.05 for n, _, sh in b.faces)]
    standing = [b for b in hiding if not set(GROUND_SHADERS) & set(b.shaders) and
                any(abs(b.verts()[:, 2].min() - hi[2]) < 1.5 and (b.verts().min(0)[:2] < hi[:2]).all() and
                    (b.verts().max(0)[:2] > lo[:2]).all() for lo, hi in tops)]
    for name, c in CLIFFS.items():
        rin = work / f"{NAME}_{name}.map"
        rin.write_text(rock_input(src.read_text(), name))
        cfg = {k: v for k, v in c.items() if k != "model"}
        blender(work, "cliffs", dict(cfg, name=name, shaders=[ROCK], map=str(rin), out=str(out), paks=PAKS,
                                     bsp=str(bsp)), name)
        ply = out / f"{name}.ply"
        print(name, "triangles cut at the sky:", MI.clip_ply(ply, planes))
        print(name, "triangles inside other solids dropped:", CN.inside_cut(ply, hiding))
        print(name, "foot vertices sunk under standing solids:", CN.unskirt(ply, standing))
    for name, (sh, _, _, _, _, blend) in GROUND.items():
        blender(work, "ground", {"name": name, "shaders": [sh], "cell": GROUND_CELL, "smooth": GROUND_SMOOTH,
                                 "smooth_radius": GROUND_RADIUS, "blend": blend, "map": str(src), "out": str(out),
                                 "paks": PAKS}, name)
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
    wheels = json.loads((out / "wheels.json").read_text())
    assert wheels["report"]["wheels"] == COUNTS["wheels"], wheels["report"]
    spans = {tuple(s) for s in bld["brushes"]}
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    hidden = {s: C.hide(brushes[s].text, seen(brushes[s])) for s in spans}
    text = C.replace_brushes(text, [], hidden)
    panes = window_lights(text)
    assert len(panes) == COUNTS["windows"], len(panes)
    at = EP.end_of_world(text)
    text = text[:at] + "".join(panes) + text[at:]
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it); the rock's and the
    # ground's stay opaque: their brushes seal the map and shade it as in 1.1, the models lie on or a few units in
    # front of them
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    opaque = {HIDDEN + s for s in (ROCK, *GROUND_SHADERS)}
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / f"sgmaps_{NAME}.shader").write_text(GAME_SHADERS)
    (scripts / f"aa_{NAME}_glass.shader").write_text(GLASS_COMPILE)
    (scripts / f"aa_{NAME}_sky.shader").write_text(SKY_COMPILE)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n" + ("" if s in opaque else "\tsurfaceparm trans\n") + "}\n"
        for s in used))
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    # the rock casts its shadow itself: the hidden rock brushes cast none under today's q3map2 (dm_canyon's)
    ents = [dict(lit, model=f"{path}/{name}.ply", _remap=f"*;{c['model']}", _receiveshadows="1")
            for name, c in CLIFFS.items()]
    ents += [dict(lit, model=f"{path}/{name}.ply", _remap=f"*;{g[1]}", _receiveshadows="1")
             for name, g in GROUND.items()]
    for m in bld["models"] + wheels["models"]:
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}"))
    chimneys = lamp_chimneys(text)
    for c in LAMPS:
        assert min(np.abs(k - c).max() for k in chimneys) <= 5, c
    assert all(min(np.abs(k - c).max() for c in LAMPS) <= 5 for k in chimneys)
    ents += [{"classname": "light", "origin": "%d %d %d" % (c[0], c[1], c[2] - LAMP_DROP), "light": str(w),
              "_color": LAMP_COLOUR} for c, w in LAMPS.items() if w]
    ents += [{"classname": "light", "origin": "%d %d %d" % c, "light": f"{w:g}", "_color": col}
             for col, lights in FILLS.items() for c, w in lights.items()]
    text, n = re.subn(r"(patchDef2\s*\{\s*)sg_sfx/White\n", rf"\g<1>{CHIMNEY}\n", text)
    assert n == COUNTS["chimneys"], n
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    # 1.1 was lit without -patchshadows: its cacti and arches cast no shadow (br_santacruz's)
    return SC.unshadowed_patches(text)


def package(work, out):
    """the game shaders go into the package with the map"""
    (out / "scripts").mkdir(exist_ok=True)
    shutil.copy(work / f"base/smokinguns/scripts/sgmaps_{NAME}.shader", out / "scripts")
