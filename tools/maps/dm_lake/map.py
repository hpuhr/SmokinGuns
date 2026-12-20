"""dm_lake ("Green Hill Lake by L3th4l - Original concept by Lt. frag"): the steps tools/maps/build.py runs for
this map, and the recipe br_lake shares (br_lake/map.py loads this file and changes only what differs).

A lake in a bowl of grassy hills under pines. The ground is about 1,500 brushes, mostly GenSurf prisms, with
1.1's blend shader sg_blend/grass_rock_blend (grass, and rock where alphaMod volumes paint it); the lake's
bank (sg_stone/stone_lake_wall, the same rock) joins it. Both become one smooth mesh with 1.1's rock
painting frayed by noise; their brushes stay, unseen, as 1.1's collision. The boulders, brushes lit smoothly
in 1.1, become one smoothly lit model with a second rock blended in against the tiling. The opaque brushwork
of the cabin, the cellar and the walls becomes bevelled models; the log walls get round logs (logs.py), crates
raised frames, the cabin's roof weathered patches. 1.1's baked misc_models (pines, oaks, bushes, logs, stumps,
money bags), which decompiling loses, come back as models; ferns (1.1's plant_leave01a) are scattered. The lake
gets a water shader that Daemon draws. Brushes a model replaces stay as unseen collision. The original authors
stay credited in the map's message.

The light check warns that the walls are brighter than in 1.1, but the sun is 1.1's: it compares all walls,
and here most wall area is new and outdoors (the pines' branches, lightmapped now, and the ground's slopes).
1.1's surfaces alone, shader by shader, keep 1.1's pattern (N and E lit, S and W in shade) at 0.6 to 0.9
times 1.1's light, as on the other relit maps; so no compile-only sky shader.
"""
import json, os, re, shutil, subprocess

import numpy as np
from pathlib import Path

NAME = "dm_lake"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
BPY = os.environ.get("BPY_PYTHON", str(Path.home() / "tools/stunts_remaster/env/bin/python"))
SG11 = Path(os.environ.get("SG11", "/usr/games/smokinguns"))
PAK = SG11 / "smokinguns/sg_pak0.pk3"
SHADER = "sg_blend/grass_rock_blend"
BANK = "sg_stone/stone_lake_wall"  # the lake's bank: stone_rockwall, as the ground's rock
BOULDER = "sg_stone/stone_boulder"
WATER = "sg_water/lake_water"
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "Green Hill Lake by L3th4l -  Original concept by Lt. frag"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
# the counts edit() expects (br_lake/map.py has its own)
COUNTS = {"ground": 1468, "bank": 62, "volumes": 833, "boulders": 228, "water": 1}
# the floor of the light: 1.1's lightmaps never fall below 7 (14% of their luxels; its worldspawn has only
# "ambient" "5"), the relight's went down to 1-5 (floor 5, 4% of the luxels): its shade read 0.61 of 1.1's
# (~/tmp/sgmaps/floor/floorstat.py). A _minlight of 1.1's floor, the same for br_lake
MINLIGHT = 7
# compile-only (loaded before the pk3's shaders, never packaged): the warehouse's and its cellar's hanging lamps
# (patches of sg_sfx/ywhite, surface light 10000) lit their pools at 0.78 of 1.1's light above the floor (cellar
# under the lamps 20-22 against 26-28; 128-unit cells of the warehouse 0.78-0.81, ~/tmp/sgmaps/floor/grid.py):
# 13000 brings them to 0.92-1.02. br_lake's lamps are sg_sfx/ywhite2 (10000 too): at 13000 the cells they lift
# go from 0.86 to 1.10 of 1.1's (median of 37 cells, none above 1.3; ~/tmp/sgmaps/floor/halo.py). Each map
# uses one of the two
LAMP_COMPILE = """textures/sg_sfx/ywhite
{
	qer_editorimage textures/sg_sfx/ywhite.tga
	q3map_lightimage textures/sg_sfx/ywhite.tga
	surfaceparm nomarks
	surfaceparm nolightmap
	q3map_surfacelight 13000
	{
		map textures/sg_sfx/ywhite.tga
		blendFunc GL_ONE GL_ONE
	}
}
textures/sg_sfx/ywhite2
{
	qer_editorimage textures/sg_sfx/ywhite.tga
	q3map_lightimage textures/sg_sfx/ywhite.tga
	light 1
	surfaceparm nomarks
	surfaceparm nolightmap
    q3map_backSplash 0 0
	q3map_surfacelight 13000

	{
		map textures/sg_sfx/ywhite.tga
		blendFunc GL_ONE GL_ONE
	}
}
"""

# 1.1's alphaMod volumes: q3map_alphaMod set A on the ground's vertices; grass_rock_blend shows the rock by
# 1 - A (alphaGen oneminusvertex). The terrain takes the rock weight from 1.1's BSP, where q3map2 set it on
# every vertex it made
VOLUMES = {"sg_alphamap/alpha_0": 1.0, "sg_alphamap/alpha_025": 0.75, "sg_alphamap/alpha_050": 0.5,
           "sg_alphamap/alpha_075": 0.25, "sg_alphamap/alpha_100": 0.0}

TERRAIN = {
    # grass_rock_blend: q3map_tcGen ivector ( 256 0 0 ) ( 0 256 0 ), one repeat per 256 units
    "shader": SHADER, "texsize": [256, 256], "brushes": "any", "trim": 32,
    # limit: players stand on 1.1's ground brushes, so the seen ground keeps within 8 units of them
    "step": 16, "sigma": 48, "limit": 8, "limit_out": 48, "lock_blend": 112,
    # wavelength, amplitude on flat ground, on slopes (units)
    "noise": [[900, 3, 8], [360, 1.5, 4], [120, 0.8, 2], [40, 0.4, 1]],
    "noise_out": 2.0,
    # the collision stays 1.1's ground brushes; terrain.py's collision mesh (terrain_clip.obj) goes unused
    "tris": 14000, "clip_tris": 2000, "clip_step": 64,
    # weight of the rock: 1.1's painting (about half rock on the flat, two thirds on slopes, linear across
    # its big triangles), mottled by noise; softness 1 against volume_weight 2 keeps it near 1.1's share
    # instead of rounding it to all grass or all rock. The bank (no grass_rock_blend surface in 1.1's BSP)
    # is rock (volume_default)
    "blend": {"noise": [[300, 0.5], [120, 0.3]], "slope": 0, "outside": 0,
              "bias": 0, "softness": 1.0, "volumes": VOLUMES, "volume_soft": 24, "volume_weight": 2,
              "volume_default": 1.0, "bsp_invert": True, "max_edge": 128, "tol": 0.15},
}
# players stay inside clip walls around x -2444..3240, y -2180..3188 (the south wall steps back to -2380
# between x -454 and 1206): boxes over the slopes beyond, which terrain.py takes as clipped (unreachable)
# ground. 1.1's clip ceilings (z 416 and 768 up) stand on nothing and are left out of the terrain's map.
OUTSIDE = [((-4000, -4000), (-2444, 6000)), ((3240, -4000), (6000, 6000)), ((-2444, 3188), (3240, 6000)),
           ((-2444, -4000), (-454, -2180)), ((-454, -4000), (1206, -2380)), ((1206, -4000), (3240, -2180))]

# the ground: 1.1's two textures of grass_rock_blend, the rock blended over the grass by vertex alpha
GROUND = "textures/sg_blend/sgmaps_lake_ground"
# the boulders: stone_rockwall as in 1.1, with 1.1's darker, cracked hard rock in broad patches
BOULDERS = "textures/sg_stone/sgmaps_lake_boulder"
BOULDERS_CFG = {
    "name": "boulders", "shaders": [BOULDER], "all_faces": True, "cell": 48, "smooth": 70,
    "blend": {"noise": [[500, 1.0], [200, 0.6], [80, 0.25]], "bias": 0.2, "softness": 0.15},
}
# the lake: 1.1's lake_water adds an environment map and multiplies by its lightmap, which Daemon draws
# white; a see-through layer of the same image instead
LAKE = "textures/sg_water/sgmaps_lake_water"
# vertex-lit and unlit 1.1 shaders of the baked models as lightmapped copies: q3map2 gives a misc_model's
# vertices no light for rgbGen vertex. The branches and leaves are two-sided with one lightmap, so they take
# the sun on both sides (their back sides, which q3map_backShader added in 1.1, are left out).
PINE = "textures/sg_plant/sgmaps_lake_pinebranch"
BUSH = "textures/sg_plant/sgmaps_lake_leaves"
SHRUB = "textures/sg_plant/sgmaps_lake_fern"
BSPMODELS = {
    "skip": ["textures/sg_plant/plant_pinebranch_back_wind", "textures/sg_plant/bush_leaves_back",
             "textures/sg_plant/plant_tree_leaves_back",
             # bits of the old ground and the train roof's curved brush faces, not models
             "textures/" + SHADER, "textures/sg_metal/metal_trainroof"],
    "remap": {"textures/sg_plant/plant_pinebranch_wind": PINE, "textures/sg_plant/bush_leaves": BUSH,
              "textures/sg_plant/plant_tree_leaves": BUSH},
}


def plant_shader(name, image, norm=False, deform=""):
    return f"""
{name}
{{
	qer_editorimage textures/{image}.tga
	surfaceparm trans
	surfaceparm alphashadow
	surfaceparm nonsolid
	surfaceparm nomarks
	cull none
	q3map_forceSunlight
{deform}	{{
		diffuseMap textures/{image}
{f"		normalMap textures/{image}_norm" + chr(10) if norm else ""}		alphaFunc GE128
	}}
}}
"""


# the small scattered plants: dirt (q3map2's ambient occlusion) darkened them to near black where they
# stand in the ground, and their lightmap samples sat on it
LOW = "\tq3map_noDirty\n\tq3map_lightmapSampleOffset 4\n"
ROOF = "sg_wood3/wood_roof2"
WEATHERED_ROOF = "sg_wood3/sgmaps_lake_roof2"


def weathered(name, image):
    return f"""
textures/{name}
{{
	qer_editorimage textures/{image}.tga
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


GAME_SHADERS = f"""// tools/maps/dm_lake/map.py: shaders of the rebuilt dm_lake and br_lake
{GROUND}
{{
	qer_editorimage textures/{SHADER}.tga
	surfaceparm dust
	q3map_shadeAngle 75
	{{
		diffuseMap textures/sg_grass/grass_lake1
	}}
	{{
		diffuseMap textures/sg_stone/stone_rockwall
		blendFunc blend
		alphaGen vertex
	}}
}}

{BOULDERS}
{{
	qer_editorimage textures/sg_stone/stone_rockwall.jpg
	surfaceparm dust
	q3map_shadeAngle 70
	{{
		diffuseMap textures/sg_stone/stone_rockwall
	}}
	{{
		diffuseMap textures/sg_stone/stone_dra_hardrock1_1
		blendFunc blend
		alphaGen vertex
	}}
}}

{LAKE}
{{
	qer_editorimage textures/sg_water/water_lakewater.jpg
	qer_trans 0.6
	surfaceparm water
	surfaceparm nonsolid
	surfaceparm nomarks
	surfaceparm trans
	surfaceparm nolightmap
	cull disable
	q3map_tessSize 256
	deformVertexes wave 128 sin 1 1 .5 .5
	{{
		map textures/sg_water/water_lakewater
		blendFunc blend
		rgbGen const ( 0.7 0.75 0.9 )
		alphaGen const 0.72
		tcMod scroll 0.006 0.004
	}}
}}
""" + plant_shader(PINE, "sg_plant/plant_pinebranch", True,
                   "\tdeformVertexes wave 128 sin .75 .75 .5 .3\n") + \
    plant_shader(BUSH, "sg_plant/plant_tree_leaves") + \
    plant_shader(SHRUB, "sg_plant/plant_leave01a", deform=LOW) + weathered(WEATHERED_ROOF, ROOF)

# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {GROUND: "textures/" + SHADER,
               BOULDERS: "textures/" + BOULDER, LAKE: "textures/" + WATER,
               PINE: "textures/sg_plant/plant_pinebranch_wind", BUSH: "textures/sg_plant/bush_leaves",
               "textures/" + WEATHERED_ROOF: "textures/" + ROOF,
               SHRUB: "textures/sg_plant/bush_leaves"}

# 1.1's textures: rocks of the boulders' two stones on the slopes beyond the clip walls; ferns, few and small
# where players walk (grass_wheat's HD image is drawn for another shape: thin dark stalks on a quad)
SCATTER = {
    "keep_off": 40,
    "rocks": {"shaders": ["sg_stone/stone_rockwall", "sg_stone/stone_dra_hardrock1_1"], "count": 60,
              "size": [24, 80], "repeat": 128},
    "plants": [
        {"shader": SHRUB[len("textures/"):], "inside": 16, "outside": 160, "size": [26, 44]},
    ],
}

# the log walls of the cabin and the cellar: round logs where 1.1's wood_logs paints them (logs.py); seams
# measured on the image (dark rows at 0, 0.094, 0.258, 0.453, 0.617 and 0.805 of its height)
LOGS = {"shader": "sg_wood3/wood_logs",
        "rows": [[0, 0.094], [0.094, 0.258], [0.258, 0.453], [0.453, 0.617], [0.617, 0.805], [0.805, 1.0]],
        "depth": 0.16, "seam": 0.3, "segments": 5}

BUILDINGS = {
    "bevel_min_edge": 24,
    # the boulders are a smooth model (ground.py); the log walls' faces are logs.py's (hidden in base_edit)
    "skip_shaders": [BOULDER],
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117},
    "window": r"window", "door": r"door",
    # no corner boards: the cabin has log corners, the cellar is lined with planks inside
    "wall": r"^$", "not_wall": r"^$",
    "weather": {"shaders": {ROOF: WEATHERED_ROOF}, "min_up": 0.3,
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3},
    # crate1 (and 1b, 1c) paint a frame and a brace (dm_fort's measurements), crate3 (and 3b) a frame of
    # wider posts and rails (dm_newtown's)
    "crates": {"shaders": ["sg_wood1/wood_crate1", "sg_wood1/wood_crate1b", "sg_wood1/wood_crate1c",
                           "sg_wood1/wood_crate3", "sg_wood1/wood_crate3b"],
               "layout": {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]],
                          "brace_width": 0.085, "depth": 0.04},
               "layouts": {"sg_wood1/wood_crate3": {"post": 0.164, "rail": 0.16, "depth": 0.04},
                           "sg_wood1/wood_crate3b": {"post": 0.164, "rail": 0.16, "depth": 0.04}}},
    "fast_occlusion": True,
}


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


def end_of_world(text):
    """where brushes can be added to the worldspawn"""
    return text.rindex("}", 0, text.index("// entity 1"))


def tamed(text):
    """the decompiled map with its broken brushes boxed in: 14 ground brushes come back from the decompile
    with a face whose texture scale is inf and whose plane is off, and four of them reach out thousands of
    units (a wall of grass up to z 1380 north of the map). Each gets the bounding box of the points its
    faces were given by as six more caulk faces."""
    import mapfile
    swap = {}
    for m in mapfile.BRUSH.finditer(text):
        b = m.group(0)
        if " inf " not in b and " nan " not in b:
            continue
        pts = np.array([[float(x) for x in f.groups()[:9]] for f in mapfile.FACE.finditer(b)]).reshape(-1, 3)
        box = box_brush(pts.min(0), pts.max(0))
        extra = box[box.index("{") + 2:box.rindex("}")].rstrip("\t")
        swap[m.span()] = b[:b.rindex("}")].rstrip("\t") + extra + "\t}\n"
    return replace_brushes(text, [], swap)


def is_bank(b):
    return BANK in b.shaders and all(s == BANK or s.startswith("common/") for s in b.shaders)


def lowered(b, fields, margin=4):
    """a ground brush as caulk with its tops lowered under the new ground (by the most the ground sinks over
    the brush, plus margin): the ground brushes are the map's floor and the ceiling of the cellar, so they
    stay, as seal. None where the brush is too thin for that."""
    import mapfile
    from terrain import footprint
    m, v = footprint(b, fields["X"], fields["Y"])
    m = m if m is not None and m.any() else None
    drop = max(float((fields["C"] - fields["H"])[m].max()), 0) + margin if m is not None else margin

    def move(mt):
        p = np.array([float(x) for x in mt.groups()[:9]]).reshape(3, 3)
        n = np.cross(p[2] - p[0], p[1] - p[0])
        dz = drop if n[2] > 0.05 * np.linalg.norm(n) else 0
        pts = " ".join(f"( {x:g} {y:g} {z - dz:g} )" for x, y, z in p)
        return f"{pts} common/caulk 0 0 0 0.5 0.5"
    text = mapfile.FACE.sub(move, b.text)
    w = mapfile.Brush(text, None).verts()
    # a sliver whose sides meet below the lowered top would open up: then it goes
    inside = len(w) >= 4 and (w[:, :2].min(0) >= v[:, :2].min(0) - 1).all() and \
        (w[:, :2].max(0) <= v[:, :2].max(0) + 1).all()
    return text if inside and np.ptp(w[:, 2]) >= 2 else None


def hide_faces(brush_text, faces):
    """the brush with the faces of these indexes given the unseen copy of their shader"""
    import mapfile
    k = -1

    def one(m):
        nonlocal k
        k += 1
        if k not in faces:
            return m.group(0)
        a, z = m.span(10)
        return m.group(0)[:a - m.start()] + HIDDEN + m.group(0)[a - m.start():]
    return mapfile.FACE.sub(one, brush_text)


def base_edit(text, work):
    """the decompiled map with the ground and the bank unseen (plus caulk copies under the new ground, which seal
    the map), without the alphaMod volumes, with the boulders and the log walls hidden (models show them), the
    lake's water shader and what stood on the old ground sunk into the new"""
    import mapfile
    from terrain import is_ground, sink_grounded
    text = tamed(text)
    brushes = mapfile.world_brushes(text)
    ground = [b for b in brushes if is_ground(b, SHADER, True)]
    assert len(ground) == COUNTS["ground"], len(ground)
    bank = [b for b in brushes if is_bank(b)]
    assert len(bank) == COUNTS["bank"], len(bank)
    boulders = [b for b in brushes if BOULDER in b.shaders]
    assert len(boulders) == COUNTS["boulders"], len(boulders)
    water = [b for b in brushes if WATER in b.shaders]
    assert len(water) == COUNTS["water"], len(water)
    every = [mapfile.Brush(m.group(0), (m.start(), m.end())) for m in mapfile.BRUSH.finditer(text)]
    volumes = [b.span for b in every if set(b.shaders) & set(VOLUMES)]
    assert len(volumes) == COUNTS["volumes"], len(volumes)
    skip = {b.span for b in ground + bank}
    fields = np.load(work / f"base/smokinguns/models/sgmaps/{NAME}/terrain_fields.npz")
    sunk = sink_grounded([b for b in every if b.span not in skip and b.span not in set(volumes)], fields)
    print("sunk into the ground:", len(sunk))
    for b in boulders:  # ground.py's model shows them
        sunk[b.span] = hide(sunk.get(b.span, b.text), [BOULDER])
    logs = {}
    for span, i in json.loads((work / f"base/smokinguns/models/sgmaps/{NAME}/logs.json").read_text())["faces"]:
        logs.setdefault(tuple(span), set()).add(i)
    for span, idx in logs.items():
        sunk[span] = hide_faces(sunk.get(span, text[span[0]:span[1]]), idx)
    for b in water:
        sunk[b.span] = sunk.get(b.span, b.text).replace(f" {WATER} ", f" {LAKE[len('textures/'):]} ")
    # the ground and bank brushes stay as 1.1's collision, unseen (the terrain model shows the ground). Unseen
    # brushes are trans and so detail: a caulk copy with its tops under the new ground seals the map
    seal = [lowered(b, fields) for b in ground + bank]
    for b in ground + bank:
        sunk[b.span] = hide(b.text, [SHADER, BANK])
    print("ground brushes hidden:", len(ground + bank), "caulk copies:", sum(t is not None for t in seal))
    text = replace_brushes(text, volumes, sunk)
    at = end_of_world(text)
    text = text[:at] + "".join(t for t in seal if t is not None) + text[at:]
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    text = text.replace(old, f'"message" "{MESSAGE}"', 1)
    assert "minlight" not in text.split("// brush 0", 1)[0].lower()
    return text.replace('"classname" "worldspawn"', f'"classname" "worldspawn"\n\t"_minlight" "{MINLIGHT}"', 1)


def parts(v, f):
    """the connected parts of a mesh: arrays of vertex indices (union-find over the triangles' corners)"""
    parent = np.arange(len(v))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for a, b, c in f:
        ra, rb, rc = root(a), root(b), root(c)
        parent[rb] = ra
        parent[rc] = ra
    roots = np.array([root(i) for i in range(len(v))])
    return [np.nonzero(roots == r)[0] for r in np.unique(roots[np.unique(f)])]


PATCH = re.compile(r"patchDef2\s*\{\s*(\S+)\s*\([^)]*\)\s*\((.*?)\n\t\t\t\)", re.S)


def feet(text, out):
    """box brushes under 1.1's models (bspmodels.py) and patches (tree stumps, fallen trunks) where they
    stand on the ground: terrain.py keeps the old ground height under brushes, so trunks and stumps neither
    float nor sink. The shader is only a name for terrain.py (any shader but a tool one locks)."""
    from terrain import read_obj
    boxes = []
    for m in json.loads((out / "bspmodels.json").read_text())["models"]:
        v, f = read_obj(out / m["model"])
        for idx in parts(v, f):
            p = v[idx]
            low = p[p[:, 2] < p[:, 2].min() + 8]
            boxes.append((low.min(0) - [1, 1, 0], low.max(0) + [1, 1, 8]))
    for m in PATCH.finditer(text):
        p = np.array([[float(x) for x in g.split()[:3]] for g in re.findall(r"\( ([-\d. e]+) \)", m.group(2))])
        if len(p):
            low = p[p[:, 2] < p[:, 2].min() + 8]
            boxes.append((low.min(0) - [1, 1, 0], low.max(0) + [1, 1, 8]))
    text = "".join(box_brush(a, z, "sgmaps_lock/model", 90000 + k) for k, (a, z) in enumerate(boxes))
    return text, len(boxes)


def terrain(work):
    """the terrain: the bank is the same ground, all rock; the lake's water and 1.1's clip ceilings hold
    nothing in place; the ground keeps its height under 1.1's models and patches"""
    import mapfile
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    text = tamed((work / f"{NAME}_decompiled.map").read_text())
    brushes = mapfile.world_brushes(text)
    swap = {b.span: b.text.replace(f" {BANK} ", f" {SHADER} ") for b in brushes if is_bank(b)}
    gone = [b.span for b in brushes if WATER in b.shaders or
            set(b.shaders) == {"common/clip"} and b.verts()[:, 2].min() > 400]
    text = replace_brushes(text, gone, swap)
    lock, n = feet(text, out)
    print("feet:", n)
    lock += "".join(box_brush((*a, -200), (*z, 1500), "common/clip", 95000 + k)
                    for k, (a, z) in enumerate(OUTSIDE))
    at = end_of_world(text)
    locked = work / f"{NAME}_terrain.map"
    locked.write_text(text[:at] + lock + text[at:])
    blender(work, "terrain", dict(TERRAIN, map=str(locked), out=str(out),
                                  blend=dict(TERRAIN["blend"], bsp=f"{PAK}:maps/{NAME}.bsp")))


def cellar_fields(text, out):
    """terrain_fields.npz for buildings.py with the ground taken away over the cellars (the brushes, not
    ground, boulders or 1.1's blend volumes, that lie 8 units or more below the terrain): it drops faces that
    face down below the ground, which there are the cellars' ceilings"""
    import mapfile
    from scipy import ndimage
    F = dict(np.load(out / "terrain_fields.npz"))
    X, Y, H = F["X"], F["Y"], F["H"]
    tools = {"common/clip", "common/caulk", "common/nodraw"}
    under = np.zeros(H.shape, bool)
    for m in mapfile.BRUSH.finditer(text):
        b = mapfile.Brush(m.group(0), None)
        v = b.verts()
        if not len(v) or set(b.shaders) <= tools or \
                any(s in (SHADER, BOULDER) or s.startswith("sg_alphamap/") for s in b.shaders):
            continue
        i0, i1 = np.searchsorted(X[0], [v[:, 0].min(), v[:, 0].max()])
        j0, j1 = np.searchsorted(Y[:, 0], [v[:, 1].min(), v[:, 1].max()])
        cells = H[j0:j1 + 1, i0:i1 + 1]
        if cells.size and v[:, 2].max() < cells.min() - 8:
            under[j0:j1 + 1, i0:i1 + 1] = True
    under = ndimage.binary_dilation(ndimage.binary_closing(under, iterations=2), iterations=2)
    F["H"] = np.where(under, -1e5, H)
    np.savez(out / "cellar_fields.npz", **F)
    print("cellars: ground taken away over", int(under.sum()), "cells")


def models(work):
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_tamed.map"
    src.write_text(tamed((work / f"{NAME}_decompiled.map").read_text()))
    blender(work, "bspmodels", dict(BSPMODELS, bsp=f"{PAK}:maps/{NAME}.bsp", map=str(src), out=str(out)))
    terrain(work)
    paks = [str(PAK), str(SG11 / "smokinguns/included_fanpak0.pk3")]
    blender(work, "ground", dict(BOULDERS_CFG, map=str(src), out=str(out), paks=paks), "boulders")
    blender(work, "logs", dict(LOGS, map=str(src), out=str(out), paks=paks))
    blender(work, "scatter", dict(SCATTER, fields=str(out / "terrain_fields.npz"), ground=str(out / "terrain.ply"),
                                  out=str(out)))
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit((work / f"{NAME}_decompiled.map").read_text(), work))
    cellar_fields(src.read_text(), out)
    blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=paks,
                                    fields=str(out / "cellar_fields.npz")))


def box_brush(lo, hi, shader="common/caulk", num=0):
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    planes = [((x0, 0, 0), (x0, 1, 0), (x0, 0, 1)), ((x1, 0, 0), (x1, 0, 1), (x1, 1, 0)),
              ((0, y0, 0), (0, y0, 1), (1, y0, 0)), ((0, y1, 0), (1, y1, 0), (0, y1, 1)),
              ((0, 0, z0), (1, 0, z0), (0, 1, z0)), ((0, 0, z1), (0, 1, z1), (1, 0, z1))]
    faces = "\n".join("\t\t" + " ".join(f"( {a:.3f} {b:.3f} {c:.3f} )" for a, b, c in pl) +
                      f" {shader} 0 0 0 0.5 0.5 0 0 0" for pl in planes)
    return f"\t// brush {num}\n\t{{\n{faces}\n\t}}\n"


def box_hull(lo, hi, t):
    """six caulk slabs t thick around lo..hi"""
    lo, hi = np.round(lo), np.round(hi)
    out = ""
    for k in range(3):
        for side in (0, 1):
            a, b = lo - t, hi + t
            if side:
                a = a.copy(); a[k] = hi[k]
            else:
                b = b.copy(); b[k] = lo[k]
            out += box_brush(a, b)
    return out


def edit(text, work):
    import mapfile
    text = base_edit(text, work)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    bld = json.loads((out / "buildings.json").read_text())
    spans = {tuple(s) for s in bld["brushes"]}
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    hidden = {s: hide(brushes[s].text, {x for x in brushes[s].shaders if not x.startswith("common/")})
              for s in spans}
    text = replace_brushes(text, [], hidden)
    # hidden brushes don't seal the map (trans), nor do the thin ground brushes without a caulk copy: a box of
    # caulk around everything keeps it closed
    v = np.vstack([b.verts() for b in brushes.values() if len(b.verts())])
    at = end_of_world(text)
    text = text[:at] + box_hull(v.min(0) - 64, v.max(0) + 64, 16) + text[at:]
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it)
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / "sgmaps_lake.shader").write_text(GAME_SHADERS)
    (scripts / "aa_lake_lamp.shader").write_text(LAMP_COMPILE)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n\tsurfaceparm trans\n}}\n" for s in used))
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    ents = [
        dict(lit, model=f"models/sgmaps/{NAME}/terrain.ply", _remap=f"*;{GROUND}", _receiveshadows="1"),
        dict(lit, model=f"models/sgmaps/{NAME}/boulders.ply", _remap=f"*;{BOULDERS}", _receiveshadows="1"),
    ]
    for m in json.loads((out / "bspmodels.json").read_text())["models"] + bld["models"] + \
            json.loads((out / "logs.json").read_text())["models"] + \
            json.loads((out / "scatter.json").read_text())["models"]:
        # (bspmodels.py gives the BSP's full names, such as models/items/moneybag)
        shader = m["shader"] if m["shader"].startswith(("textures/", "models/")) else "textures/" + m["shader"]
        ents.append(dict(lit, model=f"models/sgmaps/{NAME}/{m['model']}", _remap=f"*;{shader}"))
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    return text


def package(work, out):
    """the game shaders go into the package with the map (the same file for dm_lake and br_lake)"""
    (out / "scripts").mkdir(exist_ok=True)
    shutil.copy(work / "base/smokinguns/scripts/sgmaps_lake.shader", out / "scripts")
