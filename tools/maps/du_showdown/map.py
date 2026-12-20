"""du_showdown ("Showdown - by Lt.Frag"): the steps tools/maps/build.py runs for this map (a duel map: 1.1 has no
dm_ or br_ variant, neither sg_pak0.pk3 nor included_fanpak0.pk3).

Eight duel arenas side by side, each 2048 units square in its own box of 1.1's desert sky (sb-desert512) under a
high sun from the south-west: "Churchyard" (an adobe chapel with palms in planters), "Empty Street" (a wooden and
stone main street with a hotel and a station), "Mexican Town" (adobe houses on several levels round a square),
"Town Gallows" (a plank town round a gallows), "Canyon" (plateaus of red rock in a canyon), "Ecstasy of Gold" (a
cemetery in terraces round a round arena of cracked earth), "Indian Village" (tepees, a campfire and a coach on
terraced sand) and "Southern Manor" (a two-storey villa with hedges, lawns and a fountain). The ground is large
flat and sloped brushes of 1.1's dry grass, sands, cracked earths and lawn; their tops become models on the old
faces with the same image again, shifted against its repeats, blended in broad patches (ground.py). The canyon's
walls and plateaus are big brushes of sg_stone/Stone_Rock2 with the red cracked earth on the plateaus' tops; they
become one mesh pushed out by layered noise (cliffs.py, dm_canyon's settings and plateau tops) with 1.1's other
image of the rock (stone_rock2b) in broad patches, sloping into the earth in a gentle foot and cut at the sky; the
boulders and the rock pillar, which players walk round, become a second mesh pushed out little. All other opaque
brushwork becomes bevelled models (buildings.py): trim boards round the doors and on the corners of the two wooden
towns, raised crate frames, weathered roofs and floors of boards and shingles, faint stains on the adobe walls and
roofs; the adobe patches (arches) take the stains of the walls around them (br_santacruz's patch_weather). The
coach's flat wheels become modelled ones. The palms, cacti, trees, tepee poles and barrels (patches), the plants,
the glass, the lamps (func_flare) and all other entities keep their brushes and keys; the patches cast no shadow,
as in 1.1's compile. The light is 1.1's sky, sun and _minLight unchanged (the light check per facing x0.84 to x1.27
of 1.1, east and west faces furthest). The manor's glass doors and windows light its rooms and porch by unseen
area-light brushes in their panes. The street's lanterns get no lights: 1.1's lit only their own cages, no pool
under them (~/tmp/sgmaps/showdown/lt/lampprobe.py), and today's compile lights the cages as well. Brushes a model
replaces stay as unseen collision. The original author stays credited in the map's message.

Helpers come from the maps of the same kind (loaded by path, not copied): dm_canyon (rock, plateau tops, foot and
ground helpers) and with it br_farm and br_cobber, dm_mine (cut at the sky), dm_dry (window lights) and with it
br_elpaso and br_mexico, br_santacruz (patch weathering, patches without shadow).
"""
import importlib.util, json, re, shutil

from pathlib import Path

import numpy as np

NAME = "du_showdown"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "Showdown -  by Lt.Frag"
MESSAGE = "Showdown - by Lt.Frag, remastered by hpuhr"
COUNTS = {"rock": 24, "plateaus": 11, "boulders": 14, "discs": 4, "wheels": 4, "patches": 634,
          "weathered_patches": 15, "windows": 24,
          "ground": {"drygrass": 44, "sand4b": 31, "canyon": 18, "sand4a": 44, "erosion4c": 1, "lawn": 6}}


def load(name):
    """another map's recipe, for its helpers"""
    spec = importlib.util.spec_from_file_location(f"map_{name}_helpers", TOOLS / f"{name}/map.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


CN = load("dm_canyon")  # rock_shader, plane_face, brush_text, inside_cut, unskirt, SEE_THROUGH
F, C = CN.F, CN.C      # br_farm (image, axle_ends, caulk_faces, WHEELS), br_cobber (blender, hide, box_hull ...)
MI = load("dm_mine")   # clip_ply
DR = load("dm_dry")    # window_lights
EP, MX = DR.EP, DR.MX  # br_elpaso (GLASS_COMPILE, end_of_world), br_mexico (cull_unseen, trims_on_faces)
SC = load("br_santacruz")  # patch_weather, patch_shader, patch_levels, unshadowed_patches
PAKS = CN.PAKS

# the arenas (x0, y0, x1, y1), each in its own sky box
ARENAS = {"church": (-4096, 1984, -2048, 4096), "street": (-2048, 1984, 0, 4096),
          "mexican": (0, 1984, 2048, 4096), "gallows": (2048, 1984, 4096, 4096),
          "canyon": (-4096, -128, -2048, 1984), "gold": (-2048, -128, 0, 1984),
          "indian": (0, -128, 2048, 1984), "manor": (2048, -128, 4096, 1984)}
WOODEN = ("street", "gallows")

# the canyon: 38 brushes of Stone_Rock2 (1.1's scale 0.5 of its 357 x 448 image). The walls and plateaus (brushes
# BIG units or more across) become one mesh with dm_canyon's settings, sloping into the red earth in a foot; the
# plateaus' tops are the earth (SAND_TOP) on the rock brushes, and their top TOP units count as another solid for
# cliffs.py, so the rock rounds into the earth's edge and never covers it (dm_canyon's plateaus). The boulders and
# the pillar, which players walk round and hide behind, are pushed out little (dm_tillian's boulders)
ROCK = "sg_stone/Stone_Rock2"
SAND_TOP = "sg_sand/Sand_Erosion4a"
SKY = "sg_sky/sb-desert512"
BIG = 300
TOP = 4
PLATEAU_TOP = 224  # (the plateaus' tops; the canyon's floor lies at 8)
ROCK_TEX = {"size": [357, 448], "tex": [0, 0, 0, 0.5, 0.5]}
CLIFFS = {
    "rock": {"model": "textures/sg_stone/sgmaps_showdown_rock",
             "voxel": 6, "iso": 2.5, "keep": 9,
             "displace": {"noise": [[260, 160, 1.0], [400, 22, 0.9], [70, 40, 0.45], [22, 9, 0.2]],
                          "amp": 30, "low": 6, "near": [4, 32, 64, 180]},
             "tex": ROCK_TEX,
             "blend": {"noise": [[700, 1.0], [260, 0.6], [90, 0.25]], "bias": 0.4, "softness": 0.35},
             "tris": 60000,
             # (uv_side: the foot keeps the side projection, so stone_rock2's layers run along it, not across)
             "foot": {"shaders": [SAND_TOP], "radius": 40, "sink": 7, "uv_side": 0.95}},
    "boulders": {"model": "textures/sg_stone/sgmaps_showdown_boulders",
                 "voxel": 4, "iso": 1.5, "keep": 6,
                 "displace": {"noise": [[120, 90, 1.0], [200, 14, 0.7], [40, 24, 0.45], [12, 6, 0.2]],
                              "amp": 8, "low": 3, "near": [2, 12, 24, 64]},
                 "tex": ROCK_TEX,
                 "blend": {"noise": [[400, 1.0], [150, 0.6], [50, 0.25]], "bias": 0.4, "softness": 0.35},
                 "tris": 12000,
                 "foot": {"shaders": [SAND_TOP], "radius": 24, "sink": 5, "lock": 1}},
}
ROCK_IMAGES = ("sg_stone/stone_rock2", "sg_stone/stone_rock2b")
# the canyon's sky box: the rock is cut at its planes (inside: x0 <= x <= x1 ...); its west, south and north
# walls are caulk, which the rock meets as another solid
CANYON_SKY = ((-4088, -120), (-2048, 1976), 440)

# the ground: name -> (1.1 shader, game shader, second image). Each takes its own image again, shifted by SHIFT
# against the repeats: 1.1's sets have no second image of the same colour (the canyon's earth has no HD image at
# all, so a second HD image beside it would show)
SHIFT = "0.37 0.61"
GROUND = {"drygrass": ("sg_grass/Grass_Drygrass1", "sg_grass/sgmaps_showdown_drygrass",
                       "sg_grass/grass_drygrass1"),
          "sand4b": ("sg_sand/Sand_Sand4b", "sg_sand/sgmaps_showdown_sand4b", "sg_sand/sand_sand4b"),
          "canyon": (SAND_TOP, "sg_sand/sgmaps_showdown_canyon", "sg_sand/sand_erosion4a"),
          "sand4a": ("sg_sand/Sand_Sand4a", "sg_sand/sgmaps_showdown_sand4a", "sg_sand/sand_Sand4a"),
          "erosion4c": ("sg_sand/Sand_Erosion4c", "sg_sand/sgmaps_showdown_erosion4c", "sg_sand/sand_erosion4c"),
          "lawn": ("sg_grass/Grass_Grass1", "sg_grass/sgmaps_showdown_lawn", "sg_grass/grass_grass1")}
GROUND_BLEND = {"noise": [[700, 1.0], [260, 0.6], [90, 0.3]], "bias": 0.7, "softness": 0.3}
GROUND_SHADERS = [g[0] for g in GROUND.values()]

# weathered copies, darkened by the vertex alpha: (1.1 shader, copy, settings). None has a normal map
# (br_santacruz: a copy with one looks unlike 1.1's own surfaces of the texture beside it)
ROOF = {"min_up": 0.3}
# (adobe: faint broad stains, br_santacruz's plaster)
WALL = {"cell": 48, "noise": [[400, 1.0], [160, 0.5]], "cover": 0.45, "strength": 0.15}
WEATHERED = [(old, old.split("/")[0] + "/sgmaps_showdown_" + old.split("/")[1].split("_", 1)[1].lower(), cfg)
             for old, cfg in (("sg_wood1/Wood_Roof1e", ROOF), ("sg_wood1/Wood_Roof1b", ROOF),
                              ("sg_wood1/Wood_Roof1c", ROOF), ("sg_wood2/Wood_Wood18c", ROOF),
                              ("sg_wood1/Wood_Gibwood", ROOF), ("sg_wood2/Wood_Wood17", ROOF),
                              ("sg_wood2/Wood_Wood15", ROOF),
                              ("sg_dirt/dirt_erosion3b", WALL), ("sg_dirt/dirt_Erosion3", WALL))]

BUILDINGS = {
    "bevel_min_edge": 16, "fast_occlusion": True, "position_seed": True,
    # the ground and the rock stay brushes (their tops and rock faces unseen, models in front)
    "skip_shaders": GROUND_SHADERS + [ROCK],
    "not_occluders": ["common/weapclip", "common/nodraw", "common/ladder", "common/donotenter"],
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank (dm_fort's)
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117, "min_corner_face": 6},
    # trim only in the wooden towns (wooden_trim()): the doors set in adobe and stone walls paint their own frames
    "window": r"window", "door": r"door",
    "wall": r"^sg_wood",
    "not_wall": r"crate|door|window|roof|furniture|coach|cartwheel|ladder|fence|filling|shelf|books|food|tree|"
                r"gib|barrel|station|hotel|saloon|trainad|woodpile|tank|piano",
    "weather": {
        "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3,
        "shaders": {old: dict(cfg, shader=new) for old, new, cfg in WEATHERED}},
    # crate1 paints a frame and a brace (dm_fort's measurements); each crate face keeps 1.1's number of tiles
    "crates": {"shaders": ["sg_wood1/Wood_Crate1"],
               "layout": {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]],
                          "brace_width": 0.085, "depth": 0.04},
               "tiles_11": True},
}

# joekari's painted wheel (12 spokes) as in dm_fort; layout measured on wood_wheel1_trans
WHEEL = "joekari_wood/sgmaps_showdown_wheel1"
WHEELS = dict(F.WHEELS, face_shader=WHEEL, edge_shader=WHEEL + "_edge")

# br_santacruz's patch_weather(), patch_shader() and unshadowed_patches() read these from their module
SC.WEATHERED = [(old, new, F.image(old), None, cfg) for old, new, cfg in WEATHERED]
SC.BUILDINGS, SC.COUNTS = BUILDINGS, COUNTS

# the manor's glass doors and windows (glass_glass, q3map_surfacelight 600: 24 panes in func_breakables): 1.1's
# compile lit its rooms and porch from them; today's q3map2 lights nothing from brush entities' faces. So
# glass_glass compiles without its light (compile-only, br_elpaso's copy) and every pane gets an unseen world
# brush of WINDOW_SHADER in its middle plane (dm_dry's window_lights()): an area light without backsplash.
# WINDOW_LIGHT as dm_tillian's: the plaster beside the manor's door 229 226 198 against 1.1's 242 245 230 (white
# light: 1 1 0.92 came out yellow)
GLASS_COMPILE = EP.GLASS_COMPILE
# compile-only (loaded before the pk3's shaders, never packaged): 1.1's sky shader with a faint second sun from the
# east (4 at 30 degrees): with 1.1's sun alone the east faces lay at 0.80 of 1.1's light above the floor
# (lightcheck); with this fill about 1.0, the other facings 1.0 to 1.28 (relights in ~/tmp/sgmaps/rockinv/sd_f*)
SKY_COMPILE = f"""textures/{SKY}
{{
	qer_editorimage env/sb-desert512_ft.tga
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm nodlight
	surfaceparm sky
	q3map_sunExt 1 1 1 45 200 55 2 8
	q3map_sunExt 1 1 1 4 0 30 2 8
	q3map_lightmapFilterRadius 0 8
	q3map_skylight 100 6
	skyparms env/sb-desert512 128 -
}}
"""
WINDOW_SHADER = "sg_glass/sgmaps_showdown_windowlight"
WINDOW_LIGHT = 1200
DR.WINDOW_SHADER = WINDOW_SHADER  # (its window_lights() reads it)


def rock_shader(new):
    """1.1's rock with its other image (stone_rock2b) in broad patches"""
    return CN.rock_shader(new, F.image(ROCK_IMAGES[0]), F.image(ROCK_IMAGES[1]), None)


def ground_shader(new, base, second):
    """1.1's ground with its image again blended in by the vertex alpha, shifted against the repeats"""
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
		tcMod transform 1 0 0 1 {SHIFT}
		blendFunc blend
		alphaGen vertex
	}}
}}
"""


GAME_SHADERS = (f"// tools/maps/{NAME}/map.py: shaders of the rebuilt {NAME}\n" +
                "".join(rock_shader(c["model"][len("textures/"):]) for c in CLIFFS.values()) +
                "".join(ground_shader(new, F.image(old), F.image(second))
                        for old, new, second in GROUND.values()) +
                "".join(C.roof_shader(new, F.image(old), None) for old, new, _ in WEATHERED) +
                "".join(SC.patch_shader(new, F.image(old), k) for old, new, cfg in WEATHERED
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

textures/{WINDOW_SHADER}
{{
	qer_editorimage textures/sg_glass/glass_glasstex.tga
	surfaceparm nolightmap
	surfaceparm trans
	surfaceparm nonsolid
	surfaceparm nomarks
	surfaceparm noimpact
	q3map_surfacelight {WINDOW_LIGHT}
	q3map_lightRGB 1 1 1
	q3map_backsplash 0 0
	{{
		map $whiteimage
		blendFunc GL_ZERO GL_ONE
	}}
}}
"""

# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {**{c["model"]: "textures/" + ROCK for c in CLIFFS.values()},
               **{"textures/" + new: "textures/" + old for old, new, _ in GROUND.values()},
               **{"textures/" + new: "textures/" + old for old, new, _ in WEATHERED},
               **{f"textures/{new}_{k:03d}": "textures/" + old
                  for old, new, cfg in WEATHERED if "min_up" not in cfg for k in SC.patch_levels(cfg)},
               "textures/" + WINDOW_SHADER: "textures/sg_glass/glass_glass",
               "textures/" + WHEEL: "textures/" + WHEELS["brush_shader"],
               "textures/" + WHEEL + "_edge": "textures/" + WHEELS["brush_shader"]}


def arena(p):
    for k, (x0, y0, x1, y1) in ARENAS.items():
        if x0 <= p[0] < x1 and y0 <= p[1] < y1:
            return k
    return None


def seen(b):
    return {s for s in b.shaders if not s.startswith("common/")}


def rocks(world):
    """the canyon's walls and plateaus (one mesh), those of them with the earth on top, the boulders and pillar"""
    rock = [b for b in world if ROCK in b.shaders]
    big = [b for b in rock if np.ptp(b.verts()[:, :2], axis=0).max() >= BIG]
    plateaus = [b for b in big if any(sh == SAND_TOP and n[2] > 0.05 for n, _, sh in b.faces)]
    return big, plateaus, [b for b in rock if b not in big]


def rock_input(text, name):
    """the decompiled map for one cliffs.py run: the other group's rock faces caulked (another solid), the sky's
    brushes no solid (common/skip: the mesh is cut at the sky's planes instead, cut_rock); for the walls' mesh
    each plateau split into its rock (the brush less its top TOP units under the earth) and, as another solid of
    caulk, those top units (dm_canyon's rock_input), and the earth's brushes lying on the plateaus caulked too:
    cliffs.py's foot took them for ground running on under their edge, flush with the plateau's wall, and hung a
    sheet of rock 30 units out over the wall from there (with a gap under it)"""
    import mapfile
    world = mapfile.world_brushes(text)
    big, plateaus, boulders = rocks(world)
    swap, num = {}, 97000
    for b in boulders if name == "rock" else big:
        swap[b.span] = b.text.replace(f" {ROCK} ", " common/caulk ")
    for b in world:
        if any(s.startswith("sg_sky/") for s in b.shaders):
            swap[b.span] = re.sub(r" (sg_sky/\S+|common/caulk) ", " common/skip ", b.text)
    if name == "rock":
        for b in world:
            if SAND_TOP in b.shaders and ROCK not in b.shaders and b.verts()[:, 2].min() >= PLATEAU_TOP - TOP:
                swap[b.span] = b.text.replace(f" {SAND_TOP} ", " common/caulk ")
        for b in plateaus:
            lines = [l for l in b.text.splitlines() if mapfile.FACE.search(l)]
            assert len(lines) == len(b.faces)
            caulked = [mapfile.FACE.sub(lambda m: m.group(0).replace(f" {m.group(10)} ", " common/caulk ", 1), l)
                       for l in lines]
            rock = [c if sh == SAND_TOP else l for l, c, (_, _, sh) in zip(lines, caulked, b.faces)]
            tops = [(n, d) for n, d, sh in b.faces if sh == SAND_TOP]
            out = CN.brush_text(rock + [CN.plane_face(n, d - TOP) for n, d in tops], num)
            for n, d in tops:
                num += 1
                out += CN.brush_text(caulked + [CN.plane_face(-n, TOP - d)], num)
            num += 1
            swap[b.span] = out
    return C.replace_brushes(text, [], swap)


def cut_rock(ply):
    """cuts a rock model at the planes of the canyon's sky box"""
    (x0, y0), (x1, y1), z1 = CANYON_SKY
    planes = [((-1, 0, 0), -x0), ((1, 0, 0), x1), ((0, -1, 0), -y0), ((0, 1, 0), y1), ((0, 0, 1), z1)]
    return MI.clip_ply(ply, planes)


def wooden_trim(out, bld):
    """drops the trim boards' triangles outside the wooden towns (du_highnoon's): elsewhere the corner boards'
    walls of wood are the beams, balconies and sheds of adobe and stone houses"""
    from terrain import read_obj
    dropped = 0
    for m in bld["models"]:
        if m["shader"] != BUILDINGS["trim"]["shader"]:
            continue
        path = out / m["model"]
        v, f = read_obj(path)
        keep = [arena(p) in WOODEN for p in v[f].mean(1)]
        k, lines = -1, []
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
    """the decompiled map with the rock's faces and the ground's tops unseen, the coach's wheel discs gone
    (wheels.py's models replace them), a box of caulk around it and the author's credit"""
    import mapfile
    world = mapfile.world_brushes(text)
    big, plateaus, boulders = rocks(world)
    for k, v in (("rock", big), ("plateaus", plateaus), ("boulders", boulders)):
        assert len(v) == COUNTS[k], (k, len(v))
    for name, (sh, _, _) in GROUND.items():
        n = sum(any(s == sh and nn[2] > 0.05 for nn, _, s in b.faces) for b in world)
        assert n == COUNTS["ground"][name], (name, n)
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


def under_earth(ply, slices, margin=8.0, tol=0.6):
    """the triangles of a PLY (y-up) with every corner in a plateau's top slice and at least margin units in from
    its sides left out: the iso surface over the slice, a unit under the earth, unseen. Near the sides it stays:
    there the rock rounds up into the earth's edge (dropped, it left a slit of light under the edge). Returns how
    many"""
    head, body = ply.read_text().split("end_header\n", 1)
    lines = body.splitlines(keepends=True)
    nv = int(re.search(r"element vertex (\d+)", head).group(1))
    V = np.array([l.split()[:3] for l in lines[:nv]], float)
    P = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)
    inside = np.zeros(nv, bool)
    for b in slices:
        n = np.array([f[0] for f in b.faces])
        d = np.array([f[1] for f in b.faces]) - np.where(np.abs(n[:, 2]) > 0.5, -tol, margin)
        inside |= (P @ n.T - d <= 0).all(1)
    faces = [l for l in lines[nv:] if not inside[[int(i) for i in l.split()[1:4]]].all()]
    head = re.sub(r"element face \d+", f"element face {len(faces)}", head)
    ply.write_text(head + "end_header\n" + "".join(lines[:nv] + faces))
    return len(lines) - nv - len(faces)


def straight_rim(ply, slices, out=2.5, depth=3.0, below=4.0):
    """the rock's rim along a plateau's top slice straightened: marching cubes over a slanted edge left it in
    teeth of a voxel each (vertices on the wall, at out units in front of the slice's sides, and sunk a unit
    into it by turns), which stood out from below against the sky. Vertices from below units under the slice
    to its top, out to depth units in, go out to the wall's line. Returns how many"""
    head, body = ply.read_text().split("end_header\n", 1)
    lines = body.splitlines(keepends=True)
    nv = int(re.search(r"element vertex (\d+)", head).group(1))
    V = np.array([l.split() for l in lines[:nv]], float)
    P = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)
    moved = np.zeros(nv, bool)
    for b in slices:
        n = np.array([f[0] for f in b.faces]); d = np.array([f[1] for f in b.faces])
        z = b.verts()[:, 2]
        side = np.abs(n[:, 2]) < 0.5
        n, d = n[side], d[side]
        dist = P @ n.T - d
        k = dist.argmax(1); far = dist.max(1)
        m = (far > -depth) & (far < out) & (P[:, 2] > z.min() - below) & (P[:, 2] < z.max() + 1) & ~moved
        push = (out - far[m])[:, None] * n[k[m]]
        P[m, :2] += push[:, :2]
        moved |= m
    V[:, 0], V[:, 2] = P[:, 0], -P[:, 1]
    fmt = lambda row, l: " ".join("%g" % x for x in row[:3]) + " " + " ".join(l.split()[3:]) + "\n"
    lines[:nv] = [fmt(V[i], lines[i]) if moved[i] else lines[i] for i in range(nv)]
    ply.write_text(head + "end_header\n" + "".join(lines))
    return int(moved.sum())


def rock_models(work):
    """the canyon's two rock meshes (cliffs.py), cut at the sky, out of the other solids and the plateaus' earth"""
    import mapfile
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_decompiled.map"
    bsp = work / f"orig/{NAME}.bsp"
    world = mapfile.world_brushes(src.read_text())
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
        C.blender(work, "cliffs", dict(cfg, name=name, shaders=[ROCK], map=str(rin), out=str(out), paks=PAKS,
                                       bsp=str(bsp)), name)
        ply = out / f"{name}.ply"
        print(name, "triangles cut at the sky:", cut_rock(ply))
        print(name, "triangles inside other solids dropped:", CN.inside_cut(ply, hiding))
        slices = [b for b in mapfile.world_brushes(rin.read_text())
                  if set(b.shaders) == {"common/caulk"} and re.match(r"\t// brush 97\d{3}\n", b.text)]
        print(name, "triangles under the plateaus' earth dropped:", under_earth(ply, slices))
        print(name, "rim vertices put on the wall's line:", straight_rim(ply, slices))
        print(name, "foot vertices sunk under standing solids:", CN.unskirt(ply, standing))


def models(work):
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    out.mkdir(parents=True, exist_ok=True)
    src = work / f"{NAME}_decompiled.map"
    bsp = work / f"orig/{NAME}.bsp"
    C.blender(work, "wheels", dict(WHEELS, map=str(src), out=str(out)))
    rock_models(work)
    for name, (old, _, _) in GROUND.items():
        C.blender(work, "ground", {"name": name, "shaders": [old], "cell": 48, "smooth": 40, "blend": GROUND_BLEND,
                                   "map": str(src), "out": str(out), "paks": PAKS}, name)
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
    print("weathered patches:", used)
    assert sum(used.values()) == COUNTS["weathered_patches"], used
    panes = DR.window_lights(text)
    assert len(panes) == COUNTS["windows"], len(panes)
    at = EP.end_of_world(text)
    text = text[:at] + "".join(panes) + text[at:]
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it); the rock's and
    # the ground's stay opaque: their brushes seal the map and shade it as in 1.1, the models lie on or a few
    # units in front of them
    hid = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    opaque = {HIDDEN + s for s in GROUND_SHADERS + [ROCK]}
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / f"sgmaps_{NAME}.shader").write_text(GAME_SHADERS)
    (scripts / f"aa_{NAME}_glass.shader").write_text(GLASS_COMPILE)
    (scripts / f"aa_{NAME}_sky.shader").write_text(SKY_COMPILE)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n" + ("" if s in opaque else "\tsurfaceparm trans\n") + "}\n"
        for s in hid))
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    # the rock casts its shadow itself: the hidden rock brushes cast none under today's q3map2 (dm_canyon's)
    ents = [dict(lit, model=f"{path}/{name}.ply", _remap=f"*;{c['model']}", _receiveshadows="1")
            for name, c in CLIFFS.items()]
    ents += [dict(lit, model=f"{path}/{name}.ply", _remap=f"*;textures/{new}", _receiveshadows="1")
             for name, (_, new, _) in GROUND.items()]
    ents += [dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}")
             for m in bld["models"] + wheels["models"]]
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    # 1.1 was lit without -patchshadows: its palms, cacti, tepees and arches cast no shadow (br_santacruz's)
    return SC.unshadowed_patches(text)


def package(work, out):
    """the game shaders go into the package with the map (build.py mends the patches' deluxe luxels)"""
    (out / "scripts").mkdir(exist_ok=True)
    shutil.copy(work / f"base/smokinguns/scripts/sgmaps_{NAME}.shader", out / "scripts")
