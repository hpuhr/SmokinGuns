"""du_highnoon ("High Noon - by DeadKennedy"): the steps tools/maps/build.py runs for this map (a duel map: 1.1 has
no dm_ or br_ variant, neither sg_pak0.pk3 nor included_fanpak0.pk3).

Eight duel arenas side by side, each in its own box of 1.1's desert sky (sb-desert512) under a high afternoon sun
from the west: "Once Upon a Time Station" (a plank town on a railway line), "Deja Vu" (a wooden main street),
"Cuatro Niveles" (adobe houses on four levels in a canyon of orange rock), "Southern Villa" (a hacienda with a
chapel, a well and trees), "Desert Runes" (stone ruins), "Corrida de Toro" (a bull ring of two storeys of arcades),
"Villa Courtyard" (an arcaded courtyard with a fountain and palms) and "Churchyard" (a chapel among cacti and
graves). The ground is large flat brushes of six of 1.1's sands, earths and cobbles; their tops become models on
the old faces with a second image (the same one shifted against its repeats, or a worn image of its set) blended
in broad patches (ground.py). Cuatro Niveles' canyon walls are 24 big rock brushes (sg_stone/stone_rock5b); they
become one mesh pushed out by layered noise (cliffs.py, br_durango's settings for the same rock and sand) with
1.1's other image of the rock (stone_rock5) in broad patches, sloping into the sand in a gentle foot and cut at
the sky. All other opaque brushwork becomes bevelled models (buildings.py): trim boards round the windows and
doors and on the corners of the two wooden towns, raised crate frames and bands, weathered roofs and floors of
tiles and boards, faint stains on the plaster walls (the vertex alpha of buildings.py's `weather` cells); the
plaster patches (arches) take the stains of the walls around them (br_santacruz's patch_weather). The cart
wheels become modelled ones. The arches, palms, cacti and barrels (patches), the plants and trees, the fountain's
and the well's water, the doors (func_door_rotating), the lamps (func_flare) and all other entities keep their
brushes and keys; the patches cast no shadow, as in 1.1's compile. A compile-only sky shader gives the light 1.1's
balance of sun and sky. Brushes a model replaces stay as unseen collision. The original author stays credited in
the map's message.

Helpers come from the maps of the same kind (loaded by path, not copied): br_cobber (blender, hide, shaders,
hull), br_farm (image names, wheel ends), br_santacruz (patch weathering, unshadowed patches), br_mexico
(cull_unseen), dm_mine (clip_ply).
"""
import importlib.util, json, re, shutil

from pathlib import Path

import numpy as np

NAME = "du_highnoon"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "High Noon - by DeadKennedy"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
COUNTS = {"rock": 24, "ground": 159, "discs": 8, "wheels": 8, "patches": 741, "weathered_patches": 56,
          "desert_faces": 33}


def recipe(name):
    """another map's recipe, for its helpers"""
    spec = importlib.util.spec_from_file_location(f"map_{name}_helpers", TOOLS / f"{name}/map.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


F = recipe("br_farm")       # image, axle_ends, caulk_faces, WHEELS
C = F.C                     # br_cobber: blender, hide, hide_faces, replace_brushes, box_hull, roof_shader
SC = recipe("br_santacruz")  # patch_weather, patch_shader, patch_levels, unshadowed_patches
MX = recipe("br_mexico")    # cull_unseen
MI = recipe("dm_mine")      # clip_ply
PAKS = C.PAKS

# the arenas (x0, y0, x1, y1), each in its own sky box
ARENAS = {"station": (1150, -3400, 3750, 300), "dejavu": (1150, 300, 3200, 2650),
          "cuatro": (-830, 680, 1150, 2650), "villa": (-2850, 680, -1000, 2650),
          "runes": (-2850, -820, -1000, 680), "church": (-830, -820, 1150, 680),
          "corrida": (-2850, -2950, -1000, -820), "court": (-830, -2950, 1150, -820)}
WOODEN = ("station", "dejavu")

# Cuatro Niveles' canyon: br_durango's settings for the same rock (1.1's scale 0.5 of its 512 image), the other
# image of the rock in broad patches, a sloped foot into the sand; the rock reaches the sky's lid and walls
ROCK = "sg_stone/stone_rock5b"
CLIFFS = "textures/sg_stone/sgmaps_highnoon_rock"
CLIFFS_CFG = {
    "name": "cliffs", "shaders": [ROCK], "voxel": 6, "iso": 2.5, "keep": 9,
    "displace": {"noise": [[260, 160, 1.0], [400, 22, 0.9], [70, 40, 0.45], [22, 9, 0.2]],
                 "amp": 30, "low": 6, "near": [4, 32, 64, 180]},
    "tex": {"size": [512, 512], "tex": [0, 0, 0, 0.5, 0.5]},
    "blend": {"noise": [[700, 1.0], [260, 0.6], [90, 0.25]], "bias": 0.4, "softness": 0.35},
    "tris": 60000,
    "foot": {"shaders": ["sg_sand/sand_ground1"], "radius": 40, "sink": 7},
}
# the sky box of Cuatro Niveles: the rock is cut at its planes (inside: x0 <= x <= x1 ...)
CUATRO_SKY = ((-832, 664), (1088, 2552), 640)

# the ground: name -> (1.1 shader, game shader, second image, shift of the second or None). The pale sand, the
# pebbles and the cracked earth of the bull ring take their own image again, shifted against the repeats; the
# cracked earth of Cuatro Niveles and the Villa takes its set's sand_ground1d (br_durango's), the cobbles their
# set's worn stone_ground1c (br_mexico's), the bull ring's earth 1.1's smoother sand of its set
SHIFT = "0.37 0.61"
GROUND = {"elpaso": ("sg_sand/sand_elpaso1", "sg_sand/sgmaps_highnoon_elpaso", "sg_sand/sand_elpaso1", SHIFT),
          "ground1": ("sg_sand/sand_ground1", "sg_sand/sgmaps_highnoon_ground1", "sg_sand/sand_ground1d", None),
          "sand4c": ("sg_sand/sand_sand4c", "sg_sand/sgmaps_highnoon_sand4c", "sg_sand/sand_sand4c", SHIFT),
          "desert": ("sg_sand/sand_desert2", "sg_sand/sgmaps_highnoon_desert", "sg_sand/sand_desert1", None),
          "cobbles_a": ("sg_stone/stone_ground1a", "sg_stone/sgmaps_highnoon_cobbles_a", "sg_stone/stone_ground1c",
                        None),
          "cobbles_b": ("sg_stone/stone_ground1b", "sg_stone/sgmaps_highnoon_cobbles_b", "sg_stone/stone_ground1c",
                        None)}
GROUND_BLEND = {"noise": [[700, 1.0], [260, 0.6], [90, 0.3]], "bias": 0.7, "softness": 0.3}
# the worn cobbles in patches only: at bias 0.7 the brown stone_ground1c took 43% of the churchyard's blue-grey
# path, at 1.8 it takes 15% (the courtyard's 26%)
COBBLES_BLEND = dict(GROUND_BLEND, bias=1.8)
GROUND_SHADERS = [g[0] for g in GROUND.values()]
# 1.1 drew the bull ring's earth at scale 0.5 (128 units a repeat); decompiling gave its faces the default 0.25
DESERT = "sg_sand/sand_desert2"

# weathered copies, darkened by the vertex alpha: (1.1 shader, copy, normal map or None, settings). None has a
# normal map (br_santacruz: a copy with one looks unlike 1.1's own surfaces of the texture beside it)
ROOF = {"min_up": 0.3}
# (plaster: faint broad stains, br_santacruz's)
WALL = {"cell": 48, "noise": [[400, 1.0], [160, 0.5]], "cover": 0.45, "strength": 0.15}
WEATHERED = [(old, old.split("/")[0] + "/sgmaps_highnoon_" + old.split("/")[1].split("_", 1)[1], None, cfg)
             for old, cfg in (("sg_stone/stone_roof2g", ROOF), ("sg_stone/stone_roof2e", ROOF),
                              ("sg_wood2/wood_wood21", ROOF), ("sg_wood2/wood_wood17b", ROOF),
                              ("sg_wood2/wood_wood3", ROOF), ("sg_wood2/wood_planks4", ROOF),
                              ("sg_wood2/wood_planks5", ROOF), ("sg_wood2/wood_planks3", ROOF),
                              ("sg_wood2/wood_wood6", ROOF), ("sg_wood2/wood_wood24", ROOF),
                              ("sg_wood1/wood_gibwood", ROOF), ("sg_wood2/wood_wood27", ROOF),
                              ("sg_dirt/dirt_wall3", WALL), ("sg_dirt/dirt_wall5d", WALL),
                              ("sg_dirt/dirt_wall6", WALL), ("sg_dirt/dirt_wall3d", WALL),
                              ("sg_dirt/dirt_wall7", WALL))]

CRATE3 = {"post": 0.164, "rail": 0.16, "depth": 0.04}
BUILDINGS = {
    "bevel_min_edge": 16, "fast_occlusion": True, "position_seed": True,
    # the ground and the rock stay brushes (their tops and rock faces unseen, models in front)
    "skip_shaders": GROUND_SHADERS + [ROCK],
    "not_occluders": ["common/weapclip", "common/nodraw", "common/ladder", "common/donotenter"],
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank (dm_fort's)
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117, "min_corner_face": 6},
    # trim only in the wooden towns (wooden_trim()): the windows and doors set in plaster and stone walls paint
    # their own frames
    "window": r"wood_window12$", "door": r"wood_door14$|wood_door16$|wood_door1$|wood_door4$",
    "wall": r"^sg_wood",
    "not_wall": r"crate|door|window|roof|furniture|coach|cartwheel|ladder|fence|filling|shelf|books|food|tree|"
                r"gib|barrel|station|hotel|genstore|trainad|woodpile",
    "weather": {
        "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3,
        "shaders": {old: dict(cfg, shader=new) for old, new, _, cfg in WEATHERED}},
    # crate3 paints a frame of wider posts and rails (dm_newtown's); wood_crate and wood_crate2 are plain planks
    # (walls, floors); each crate face keeps 1.1's number of tiles (stacks that are one brush)
    "crates": {"shaders": ["sg_wood1/wood_crate3"], "layout": CRATE3, "tiles_11": True},
    # the iron bands crate2b and cratelong paint across each tile (measured on the textures; cratelong dm_train's)
    "bands": {"sg_wood1/wood_crate2b": {"t": [[0.167, 0.28], [0.673, 0.787]], "depth": 0.04},
              "sg_wood1/wood_cratelong": {"t": [[0.178, 0.245], [0.772, 0.842]], "depth": 0.04}},
}

# joekari's painted wheel (12 spokes) as in dm_fort; layout measured on wood_wheel1_trans
WHEEL = "joekari_wood/sgmaps_highnoon_wheel1"
WHEELS = dict(F.WHEELS, face_shader=WHEEL, edge_shader=WHEEL + "_edge")

# the courtyard's four hanging lamps (func_flare boxes of sg_glass/glass_lamp under the arcades): q3map2 lights
# nothing from brush entities' faces, and 1.1's lightmaps show a warm pool round each. A point light each in the
# flares' colour, LAMP_DROP units under the box (dm_mine's lamp_points: at the centre q3map2 takes it for in
# solid), {box centre: strength}, calibrated by rays from the light through both BSPs
# (~/tmp/sgmaps/highnoon/lampcal.py: at 40 the upper pair gave x0.89 of 1.1, the lower x1.42)
LAMP_COLOUR = "1 0.9 0.5"
LAMPS = {(-72, -2432, 108): 46, (328, -2432, 108): 46, (264, -2744, 76): 27, (-8, -2744, 76): 27}
# the cellar under the courtyard's lower arcade (y -2752..-2632): its doorway recess and vaults lit warm in 1.1 (walls
# up to 119-159), 0.37-0.6 of 1.1 in the relight. Point lights in the lamps' colour fitted to 1.1's
# lightmaps (~/tmp/sgmaps/bright/fill.py), x0.8 of the fit after one relight (at the fit's strengths the cellar
# came out x1.2-1.4 of 1.1, at x0.7 x1.0-1.3 with the lamps' hot spots at 0.7-0.9)
CELLAR_FILLS = {(302, -2722, 74): 15.4, (270, -2690, 74): 14.4, (14, -2722, 74): 12.9, (-18, -2722, 74): 9.1,
                (14, -2690, 74): 8, (-18, -2690, 74): 7.2, (-50, -2722, 74): 6.4, (270, -2722, 74): 4,
                (238, -2690, 74): 5.6, (238, -2722, 74): 4.8}

# compile-only (loaded before the pk3's shaders, never packaged): 1.1's sky shader with more sky light and less
# sun, and a floor of the light (_minLight) of 13 for 7. Relit with 1.1's values (sun 45, sky light 100,
# _minLight 7) the sunlit sand matched 1.1 (76 against 80) but the shade came out dark: the ground in the shade
# 14.6 against 1.1's 21.4, the plaster walls 8 against 12.6; 1.1's floor is at ~13 with its _minLight 7 (as
# dm_mine's). Relit (~/tmp/sgmaps/highnoon/relight.py, suncolour.py): sun 34 sky 200 ground 106/22.6 walls 14;
# sun 28 sky 180 ground 94/21.3 walls 13.7, the faces up x1.01 down .57 N .84 S .73 E .84 W .78 of 1.1
# (sky ~0.4 and sun ~0.7 per unit on the sunlit ground, the shade mostly sky). Sun 28, sky 160 left the walls at
# 0.87-0.92 of 1.1 at the same spots and the ground up 1.00 (~/tmp/sgmaps/bright/scan.py: points on 1.1's lit
# surfaces, the relight's luxel at each); sun 31, sky 190: walls 0.98-1.05, the ground up 1.16; sun 29, sky 240:
# walls 1.14-1.24, up 1.38 (the sky lifts the walls and the ground alike, so no pair gives both at 1.0; nothing
# may be darker than 1.1, players must stay visible)
SUN, SKY, MINLIGHT = 31, 190, 13
SKY_COMPILE = f"""textures/sg_sky/sb-desert512
{{
	qer_editorimage env/sb-desert512_ft.tga
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm nodlight
	surfaceparm sky
	q3map_sunExt 1 1 1 {SUN} 200 55 2 8
	q3map_lightmapFilterRadius 0 8
	q3map_skylight {SKY} 6
	skyparms env/sb-desert512 128 -
}}
"""

# br_santacruz's patch_weather(), patch_shader() and unshadowed_patches() read these from their module
SC.WEATHERED = [(old, new, F.image(old), norm, cfg) for old, new, norm, cfg in WEATHERED]
SC.BUILDINGS, SC.COUNTS = BUILDINGS, COUNTS


def rock_shader():
    return f"""
{CLIFFS}
{{
	qer_editorimage textures/{F.image(ROCK)}.jpg
	surfaceparm dust
	q3map_shadeAngle 80
	{{
		diffuseMap textures/{F.image(ROCK)}
	}}
	{{
		diffuseMap textures/{F.image("sg_stone/stone_rock5")}
		blendFunc blend
		alphaGen vertex
	}}
}}
"""


def ground_shader(new, base, second, shift):
    """1.1's ground with a second image blended in by the vertex alpha (shifted against the repeats)"""
    dust = "\tsurfaceparm dust\n" if base.startswith("sg_sand/") else ""
    return f"""
textures/{new}
{{
	qer_editorimage textures/{base}.jpg
{dust}	{{
		diffuseMap textures/{base}
	}}
	{{
		diffuseMap textures/{second}
""" + (f"\t\ttcMod transform 1 0 0 1 {shift}\n" if shift else "") + """		blendFunc blend
		alphaGen vertex
	}
}
"""


GAME_SHADERS = (f"// tools/maps/{NAME}/map.py: shaders of the rebuilt {NAME}\n" + rock_shader() +
                "".join(ground_shader(new, F.image(old), F.image(second), shift)
                        for old, new, second, shift in GROUND.values()) +
                "".join(C.roof_shader(new, F.image(old), norm) for old, new, norm, _ in WEATHERED) +
                "".join(SC.patch_shader(new, image, k) for _, new, image, _, cfg in SC.WEATHERED
                        if "min_up" not in cfg for k in SC.patch_levels(cfg)))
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
TEX_ALIASES = {CLIFFS: "textures/" + ROCK,
               **{"textures/" + new: "textures/" + old for old, new, _, _ in GROUND.values()},
               **{"textures/" + new: "textures/" + old for old, new, _, _ in WEATHERED},
               **{f"textures/{new}_{k:03d}": "textures/" + old
                  for old, new, _, cfg in WEATHERED if "min_up" not in cfg for k in SC.patch_levels(cfg)},
               "textures/" + WHEEL: "textures/" + WHEELS["brush_shader"],
               "textures/" + WHEEL + "_edge": "textures/" + WHEELS["brush_shader"]}


def arena(p):
    for k, (x0, y0, x1, y1) in ARENAS.items():
        if x0 <= p[0] < x1 and y0 <= p[1] < y1:
            return k
    return None


def seen(b):
    return {s for s in b.shaders if not s.startswith("common/")}


def desert_scale(text):
    """the bull ring's earth at 1.1's texture scale 0.5 (decompiling gave its faces the default 0.25)"""
    pat = re.compile(r" (" + re.escape(DESERT) + r") 0\.00000000 0\.00000000 0\.00000000 0\.25000000 0\.25000000 ")
    text, n = pat.subn(r" \1 0.00000000 0.00000000 0.00000000 0.50000000 0.50000000 ", text)
    assert n == COUNTS["desert_faces"], n
    return text


def cliffs_map(text, work):
    """the decompiled map for cliffs.py: the sky's brushes not solid (common/skip): the rock is cut at the sky's
    planes instead (cut_rock), and runs into the sky as in 1.1"""
    import mapfile
    swap = {b.span: re.sub(r" (sg_sky/\S+|common/caulk) ", " common/skip ", b.text)
            for b in mapfile.world_brushes(text) if any(s.startswith("sg_sky/") for s in b.shaders)}
    path = work / f"{NAME}_cliffs.map"
    path.write_text(C.replace_brushes(text, [], swap))
    return path


def cut_rock(ply):
    """cuts the rock model at the planes of Cuatro Niveles' sky box"""
    (x0, y0), (x1, y1), z1 = CUATRO_SKY
    planes = [((-1, 0, 0), -x0), ((1, 0, 0), x1), ((0, -1, 0), -y0), ((0, 1, 0), y1), ((0, 0, 1), z1)]
    print("rock triangles cut at the sky:", MI.clip_ply(ply, planes))


def wooden_trim(out, bld):
    """drops the trim boards' triangles outside the wooden towns: the corner boards go on the outer corners of
    walls of wood (buildings.py's `wall`), which elsewhere are the beams, balconies and sheds of plaster houses"""
    from terrain import read_obj
    dropped = 0
    for m in bld["models"]:
        if m["shader"] != BUILDINGS["trim"]["shader"]:
            continue
        path = out / m["model"]
        v, f = read_obj(path)
        c = v[f].mean(1)
        keep = [arena(p) in WOODEN for p in c]
        k = -1
        lines = []
        for line in path.read_text().splitlines(keepends=True):
            if line.startswith("f "):
                k += 1
                if not keep[k]:
                    continue
            lines.append(line)
        path.write_text("".join(lines))
        dropped += len(keep) - sum(keep)
    return dropped


def base_edit(text, work):
    """the decompiled map with the bull ring's earth at 1.1's scale, the rock's faces and the ground's tops unseen,
    the cart wheels' discs gone (wheels.py's models replace them), a box of caulk around it and the author's
    credit"""
    import mapfile
    text = desert_scale(text)
    world = mapfile.world_brushes(text)
    rock = [b for b in world if ROCK in b.shaders]
    assert len(rock) == COUNTS["rock"], len(rock)
    ground = [b for b in world if any(sh in GROUND_SHADERS and n[2] > 0.05 for n, _, sh in b.faces)]
    assert len(ground) == COUNTS["ground"], len(ground)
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
    # closed, flush with the outermost brushes (the sky boxes' walls)
    v = np.vstack([b.verts() for b in world if len(b.verts())])
    at = text.rindex("}", 0, text.index("// entity 1"))
    text = text[:at] + C.box_hull(v.min(0), v.max(0), 16) + text[at:]
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    return text.replace(old, f'"message" "{MESSAGE}"', 1)


def models(work):
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    out.mkdir(parents=True, exist_ok=True)
    src = work / f"{NAME}_decompiled.map"
    bsp = work / f"orig/{NAME}.bsp"
    text = desert_scale(src.read_text())
    scaled = work / f"{NAME}_scaled.map"
    scaled.write_text(text)
    C.blender(work, "wheels", dict(WHEELS, map=str(scaled), out=str(out)))
    C.blender(work, "cliffs", dict(CLIFFS_CFG, map=str(cliffs_map(text, work)), out=str(out), paks=PAKS,
                                   bsp=str(bsp)))
    cut_rock(out / "cliffs.ply")
    for name, (old, _, _, _) in GROUND.items():
        blend = COBBLES_BLEND if name.startswith("cobbles") else GROUND_BLEND
        C.blender(work, "ground", {"name": name, "shaders": [old], "cell": 48, "smooth": 40, "blend": blend,
                                   "map": str(scaled), "out": str(out), "paks": PAKS}, name)
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(src.read_text(), work))
    C.blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=PAKS, fields=None))
    bld = json.loads((out / "buildings.json").read_text())
    print("trim triangles outside the wooden towns dropped:", wooden_trim(out, bld))
    print("trim triangles on other faces dropped:", MX.trims_on_faces(out, bld))
    culled = {m["model"]: MX.cull_unseen(out / m["model"], bsp) for m in bld["models"]}
    assert all(t > d for d, t in culled.values()), culled  # (an empty model would stop q3map2)
    (out / "culled.json").write_text(json.dumps(culled, indent=1))
    print("culled (unseen in 1.1):", sum(d for d, _ in culled.values()), "of", sum(t for _, t in culled.values()))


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
    text, used = SC.patch_weather(text, out, bld)
    assert sum(used.values()) == COUNTS["weathered_patches"], used
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it); the rock's and
    # the ground's stay opaque: their brushes seal the map and shade it as in 1.1, the models lie on or a few
    # units in front of them
    hid = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    opaque = {HIDDEN + s for s in GROUND_SHADERS + [ROCK]}
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / f"sgmaps_{NAME}.shader").write_text(GAME_SHADERS)
    (scripts / f"aa_{NAME}_sky.shader").write_text(SKY_COMPILE)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n" + ("" if s in opaque else "\tsurfaceparm trans\n") + "}\n"
        for s in hid))
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    ents = [dict(lit, model=f"{path}/cliffs.ply", _remap=f"*;{CLIFFS}", _receiveshadows="1")]
    ents += [dict(lit, model=f"{path}/{name}.ply", _remap=f"*;textures/{new}", _receiveshadows="1")
             for name, (_, new, _, _) in GROUND.items()]
    ents += [dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}")
             for m in bld["models"] + wheels["models"]]
    lamps = MI.lamp_points(text, work / f"orig/{NAME}.bsp")
    assert sorted(lamps) == sorted(LAMPS), sorted(lamps)
    for c, (x, y, z) in sorted(lamps.items()):
        if LAMPS[c]:
            ents.append({"classname": "light", "origin": f"{x:g} {y:g} {z:g}", "light": str(LAMPS[c]),
                         "_color": LAMP_COLOUR})
    ents += [{"classname": "light", "origin": "%g %g %g" % c, "light": f"{v:g}", "_color": LAMP_COLOUR}
             for c, v in CELLAR_FILLS.items()]
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    # 1.1 was lit without -patchshadows: its palms, cacti and arches cast no shadow (br_santacruz's)
    text = SC.unshadowed_patches(text)
    # (here, not in base_edit: buildings.json's brush spans are positions in base_edit's text)
    assert '"_minLight" "7"' in text
    return text.replace('"_minLight" "7"', f'"_minLight" "{MINLIGHT}"', 1)


def package(work, out):
    """the game shaders go into the package with the map"""
    (out / "scripts").mkdir(exist_ok=True)
    shutil.copy(work / f"base/smokinguns/scripts/sgmaps_{NAME}.shader", out / "scripts")
