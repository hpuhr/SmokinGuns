"""br_cobber ("Cobber Canyon - by Lixus"): the steps tools/maps/build.py runs for this map
(1.1 has no dm_ variant).

A mining town for bank robbery at sunset, in a canyon of red sandstone walls: wooden houses, a bank, stone
houses, a bridge over a gully in the west where one team starts, and a mine under the town's north part. The
canyon's walls are about 130 large flat brush slabs of sg_stone/stone_rock6; they become one mesh pushed out by
layered noise like weathered sandstone (cliffs.py), its rock brushes stay as unseen solid collision. The ground is
large flat brushes of 1.1's sand set (road with wheel ruts, plain sand, sand with grass); their tops become flat
models on the old faces with a second sand of the set blended in broad patches against the tiling (ground.py).
The opaque brushwork of the houses becomes bevelled models with trim boards around doors and windows and on
corners, raised crate frames and weathered roofs. 1.1's brush trees, plants, the bank's safes, doors and windows
(func_breakable) and all other entities keep their brushes and keys. Brushes a model replaces stay as unseen
collision. The original author stays credited in the map's message.
"""
import json, os, shutil, subprocess

from pathlib import Path

NAME = "br_cobber"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
BPY = os.environ.get("BPY_PYTHON", str(Path.home() / "tools/stunts_remaster/env/bin/python"))
SG11 = Path(os.environ.get("SG11", "/usr/games/smokinguns"))
PAKS = [str(SG11 / "smokinguns/sg_pak0.pk3"), str(SG11 / "smokinguns/included_fanpak0.pk3")]
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "Cobber Canyon - by Lixus"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
COUNTS = {"rock": 130, "road": 42, "sand": 36, "grass": 10, "lamps": 9}

# the canyon's walls: one mesh around the rock brushes (and the ground and houses they meet), pushed out by
# broad bulges, sandstone strata (short wavelength up, long across) and small grain; near the ground and the
# houses, where players walk, at most low units off the brushes, which stay the collision
ROCK = "sg_stone/stone_rock6"
CLIFFS = "textures/sg_stone/sgmaps_cobber_rock"
CLIFFS_CFG = {
    "name": "cliffs", "shaders": [ROCK], "voxel": 6, "iso": 2.5, "keep": 9,
    "displace": {"noise": [[260, 160, 1.0], [400, 22, 0.9], [70, 40, 0.45], [22, 9, 0.2]],
                 "amp": 30, "low": 6, "near": [4, 32, 64, 180],
                 "reach": {"eye": 15, "floor": [30, 72], "max": 10, "fade": 48}},
    # 1.1's settings of most rock faces: scale 0.5, the strata shifted 176 texels
    "tex": {"size": [512, 256], "tex": [0, 176, 0, 0.5, 0.5]},
    "blend": {"noise": [[700, 1.0], [260, 0.6], [90, 0.25]], "bias": 0.2, "softness": 0.35},
    # (the foot's curve takes triangles)
    "tris": 60000,
    # box bevels on the other solids' push field: without them the wedge bboxes left a flat rock flap on the
    # sand at (1179, 8, -35), up to 30 units out from the bevelled mesh (1.1 has none there)
    "bevel": True,
}

# the ground: (1.1 shader, game shader, base image, second image): 1.1's road with wheel ruts gets plain sand
# in patches (the ruts fade), the plain sand a little grass, the grassy sand bare patches
GROUND = {
    "road": ("sg_sand/Sand_Sand3wheels", "sg_sand/sgmaps_cobber_road", "sg_sand/sand_Sand3wheels",
             "sg_sand/sand_Sand3"),
    "sand": ("sg_sand/sand_sand3", "sg_sand/sgmaps_cobber_sand", "sg_sand/sand_Sand3",
             "sg_sand/sand_Sand3grass"),
    "grass": ("sg_sand/sand_sand3grass", "sg_sand/sgmaps_cobber_grass", "sg_sand/sand_Sand3grass",
              "sg_sand/sand_Sand3"),
}
GROUND_BLEND = {
    "road": {"noise": [[700, 1.0], [260, 0.6], [90, 0.3]], "bias": 0.7, "softness": 0.3},
    "sand": {"noise": [[600, 1.0], [220, 0.6], [80, 0.3]], "bias": 1.0, "softness": 0.3},
    "grass": {"noise": [[600, 1.0], [220, 0.6], [80, 0.3]], "bias": 0.9, "softness": 0.3},
}
# the ground brushes' other shaders that stay brushes (buildings.py leaves them alone)
GROUND_OTHER = ["sg_grass/sand_sand3grass", "sg_sand/sand_sand3grassjunction", "sg_sand/sand_sand4b",
                "sg_sand/Sand_Sand3wheelsstart", "sg_grass/grass_drygrass2", "sg_grass/Grass_Drygrass2b",
                "sg_dirt/dirt_Erosion3"]
# a sloped foot into the ground instead of the rock face standing on it in decimated teeth (br_durango's user
# issues): 8 units up at 10 out from the brush, 3 at 15 (a player's edge), into the ground at 20
CLIFFS_CFG["foot"] = {"shaders": [g[0] for g in GROUND.values()] + GROUND_OTHER, "radius": 40, "sink": 7}

# 1.1's lights, which its BSP doesn't keep (relit without them the houses and the mine were black). The lamps
# (func_flare brushes of sg_glass/glass_lamp: the mine's and three on the west houses) light by their shader's
# q3map_surfacelight in 1.1; q3map2 lights nothing from brush entities' surfaces, so each gets a light, in 1.1's
# colour. The houses' and the bank's rooms were lit white: where 1.1's light grid is much brighter than the
# relight's, the cells' groups (k-means) give the rooms' lights. Linear lights with a long fade light a room
# evenly, as 1.1 did; each strength makes the grid cells around the light about as bright as 1.1's.
# (x, y, z, strength)
LAMP_COLOUR = {"mine": "1 0.74 0.47", "outside": "1 0.85 0.6"}
LAMP_LIGHT = {"mine": 175, "outside": 29}
# the mine's lamps light their bit of tunnel and fade out, as in 1.1: point lights (falling off with the square
# of the distance); a linear one lit the whole tunnel from the cellar on
LAMP_LINEAR = {"mine": False, "outside": True}
ROOM_COLOUR = "0.98 1 1"
ROOMS = [(1908, 733, 244, 69), (3200, 1152, -128, 10), (3426, 1403, 384, 28), (3168, 1600, 64, 66),
         (2004, 1442, 128, 12), (3211, 1067, 107, 69), (3051, 981, -128, 120), (3200, 1344, -105, 30),
         (1984, 832, 173, 44), (3193, 1173, 0, 80), (3456, 1408, 149, 28), (3115, 1493, 43, 32),
         (3160, 1296, 112, 80), (1804, 716, 175, 45), (1956, 1280, 128, 101),
         # the alley east of the bank (x 3150-3650, y 1050-1550) is lit white in 1.1's lightmaps too, which the
         # relight left at 0.6-0.8 of 1.1 (upmap.py); two fills bring it to 0.9-1.5 (25 adds about 5-10, 45 30-40)
         (3360, 1400, 64, 27), (3380, 1200, 64, 27)]

# compile-only sky shader (loaded before the pk3's shaders, never packaged): 1.1's sunlit ground and walls are
# about a tenth brighter than the relight from the shipped sundownsky (sun 80, sky light 55), and its shade gets
# more sky light; the same orange sun from the south, a little stronger (95: the south faces lay at 0.91 of 1.1's
# light above the floor with 90). The north faces' 0.77 was the floor (MINLIGHT below): a fill sun of 8 from the
# north with the floor 10 put them at 1.29
# the floor of the light: 1.1's lightmaps are 10 wherever no light reaches (37% of their luxels; its _minlight
# is 8), today's q3map2 makes the _minlight 8 a floor of 8 (31% of the luxels): the shade read 0.8 of 1.1's
# (lmray.py on the north, north_w, rock_e and south cameras: rock 8-10 against 10-13)
MINLIGHT = 10
SKY_COMPILE = """textures/sg_sky/sundownsky
{
	qer_editorimage env/sundown_ft.tga
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm nodlight
	surfaceparm sky
	q3map_sunExt .7 .3 0 95 270 22 1 16
	q3map_lightmapFilterRadius 0 8
	q3map_skylight 70 5
	skyparms env/sundown - -
}
"""

# roofs (up faces, ranked by area): (1.1 shader, weathered copy, normal map or None)
ROOFS = [("sg_wood1/Wood_Roof1g", "sg_wood1/sgmaps_cobber_roof1g", None),
         ("sg_wood1/Wood_Roof1e", "sg_wood1/sgmaps_cobber_roof1e", None),
         ("sg_wood1/wood_roof1", "sg_wood1/sgmaps_cobber_roof1", "textures/sg_wood1/wood_roof1_norm"),
         ("sg_wood2/wood_wood24", "sg_wood2/sgmaps_cobber_wood24", "textures/sg_wood2/wood_wood24_norm")]

BUILDINGS = {
    "bevel_min_edge": 16, "fast_occlusion": True, "position_seed": True,
    # the ground, the mine's rock ceiling and the brush trees' trunks stay brushes
    "skip_shaders": ([g[0] for g in GROUND.values()] + GROUND_OTHER +
                     ["sg_stone/stone_rock5", "sg_wood1/wood_tree1"]),
    "not_occluders": ["common/weapclip", "common/nodraw", "common/ladder", "common/donotenter"],
    # corner and opening boards of the brown timber the map's fences are capped with (grain along t, 73x111)
    "trim": {"shader": "sg_wood2/wood_filling6", "scale": 0.5, "plank": 36},
    "window": r"window", "door": r"door",
    "wall": r"^sg_wood",
    "not_wall": r"crate|door|window|roof|furniture|coach|cartwheel|ladder|fence|filling|shelf|books|food|tree|"
                r"gib",
    "weather": {"shaders": {a: b for a, b, _ in ROOFS}, "min_up": 0.3,
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3},
    # crate1 and crate1b paint a frame and a brace (dm_fort's measurements), crate3 a frame of wider posts and
    # rails without a brace (dm_newtown's); wood_crate is plain planks here
    "crates": {"shaders": ["sg_wood1/wood_crate1", "sg_wood1/wood_crate1b", "sg_wood1/wood_crate3"],
               "layout": {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]],
                          "brace_width": 0.085, "depth": 0.04},
               "layouts": {"sg_wood1/wood_crate3": {"post": 0.164, "rail": 0.16, "depth": 0.04}}},
}


def roof_shader(new, old, norm):
    """the texture, darkened by the vertex alpha of the weathered patches"""
    return f"""
textures/{new}
{{
	qer_editorimage textures/{old}.jpg
	{{
		diffuseMap textures/{old}
""" + (f"\t\tnormalMap {norm}\n" if norm else "") + """	}
	{
		map $whiteimage
		blendFunc GL_ZERO GL_ONE_MINUS_SRC_ALPHA
		alphaGen vertex
	}
}
"""


def ground_shader(new, base, second):
    """1.1's sand with a second sand of its set blended in by the vertex alpha"""
    return f"""
textures/{new}
{{
	qer_editorimage textures/{base}.jpg
	surfaceparm dust
	{{
		diffuseMap textures/{base}
	}}
	{{
		diffuseMap textures/{second}
		blendFunc blend
		alphaGen vertex
	}}
}}
"""


GAME_SHADERS = f"""// tools/maps/br_cobber/map.py: shaders of the rebuilt br_cobber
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
""" + "".join(ground_shader(new, base, second) for _, new, base, second in GROUND.values()) + \
    "".join(roof_shader(new, old, norm) for old, new, norm in ROOFS)

# the windows' glass (func_breakable brushes): 1.1's sg_glass/glass_glass is only an additive environment map,
# which Daemon draws as a milky haze over the rooms behind it (1.1 shows them clearly); a copy with the reflection
# dimmed, with 1.1's light emission for q3map2 (the glass_factory windows of other maps: tools/maps/glass.py).
# The patches under the hotel's windows stay at 0.5-0.8 of 1.1's light; a stronger glass doesn't fit here: 1150
# put the side facings at 1.5-1.85 of 1.1 (1.3-1.5 without the backsplash), and 900 without the backsplash
# darkened the rooms by the panes to 0.8 of 600's (relights ~/tmp/sgmaps/rockinv/cob_v3, v4, g800, g900)
GLASS = "sg_glass/glass_glass"
GLASS_COPY = "sg_glass/sgmaps_cobber_glass"
GAME_SHADERS += f"""
textures/{GLASS_COPY}
{{
	qer_editorimage textures/sg_glass/glass_glasstex.tga
	qer_trans 0.7
	surfaceparm nolightmap
	surfaceparm trans
	q3map_surfacelight 600
	{{
		map textures/effects/sg_tinfx
		tcGen environment
		blendFunc GL_ONE GL_ONE
		rgbGen const ( 0.25 0.25 0.25 )
	}}
}}
"""

# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {CLIFFS: "textures/" + ROCK,
               **{"textures/" + new: "textures/" + old for old, new, _, _ in GROUND.values()},
               **{"textures/" + b: "textures/" + a for a, b, _ in ROOFS},
               "textures/" + GLASS_COPY: "textures/" + GLASS}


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


def hide_faces(brush, faces):
    """the brush's text with the faces (indexes) unseen"""
    import mapfile
    k = -1

    def sub(m):
        nonlocal k
        k += 1
        if k not in faces:
            return m.group(0)
        return m.group(0).replace(f" {m.group(10)} ", f" {HIDDEN}{m.group(10)} ", 1)
    return mapfile.FACE.sub(sub, brush.text)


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
    import numpy as np
    lo, hi = np.round(lo), np.round(hi)
    out = ""
    for k in range(3):
        for side in (0, 1):
            a, b = lo - t, hi + t
            if side:
                a = a.copy()
                a[k] = hi[k]
            else:
                b = b.copy()
                b[k] = lo[k]
            out += box_brush(a, b, num=99000 + 2 * k + side)
    return out


def cull_outside_obj(obj, bsp):
    """drops the triangles of a model that have 1.1's map on neither side (faces of the houses' brushes that
    faced the void: 1.1's BSP left them out; inside the caulk box they would be drawn and lit)"""
    import numpy as np
    from cliffs import clusters
    from terrain import read_obj
    V, F = read_obj(obj)
    if not len(F):
        return 0, 0
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    c = V[F].mean(1)
    pts = [c] + [0.8 * V[F[:, k]] + 0.2 * c for k in range(3)]
    P = np.concatenate([p + s * 1.5 * n for p in pts for s in (1, -1)])
    keep = (clusters(bsp, P).reshape(8, -1) >= 0).any(0)
    k = -1
    lines = []
    for line in obj.read_text().splitlines(keepends=True):
        if line.startswith("f "):
            k += 1
            if not keep[k]:
                continue
        lines.append(line)
    obj.write_text("".join(lines))
    return int((~keep).sum()), len(F)


def lamps(text):
    """the centres of the func_flare lamps (sg_glass/glass_lamp brushes)"""
    import re
    import numpy as np
    out = []
    for e in re.split(r"(?=// entity \d+\n)", text)[1:]:
        if '"func_flare"' in e and "sg_glass/glass_lamp" in e:
            v = np.array([[float(x) for x in m] for m in re.findall(r"\( ([-\d.]+) ([-\d.]+) ([-\d.]+) \)", e)])
            out.append(np.round((v.min(0) + v.max(0)) / 2, 1))
    return out


def base_edit(text, work):
    """the decompiled map with the rock's and the replaced ground's faces unseen, a box of caulk around it and
    the author's credit"""
    import numpy as np
    import mapfile
    world = mapfile.world_brushes(text)
    rock = [b for b in world if ROCK in b.shaders]
    assert len(rock) == COUNTS["rock"], len(rock)
    hidden = {}
    for name, (shader, _, _, _) in GROUND.items():
        tops = [b for b in world if any(sh == shader and n[2] > 0.05 for n, _, sh in b.faces)]
        assert len(tops) == COUNTS[name], (name, len(tops))
    hidden = {}
    for b in world:
        faces = {i for i, (n, _, sh) in enumerate(b.faces)
                 if sh == ROCK or (n[2] > 0.05 and any(sh == g[0] for g in GROUND.values()))}
        if faces:
            hidden[b.span] = hide_faces(b, faces)
    text = replace_brushes(text, [], hidden)
    # the houses' brushes become unseen and trans (detail), and some sealed the map (the floors over the
    # mine): a box of caulk around everything keeps it closed, flush with the outermost brushes; the models'
    # triangles outside 1.1's map are left out (cliffs.py, cull_outside_obj)
    v = np.vstack([b.verts() for b in world if len(b.verts())])
    at = text.rindex("}", 0, text.index("// entity 1"))
    text = text[:at] + box_hull(v.min(0), v.max(0), 16) + text[at:]
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    return text.replace(old, f'"message" "{MESSAGE}"', 1)


def models(work):
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_decompiled.map"
    bsp = work / f"orig/{NAME}.bsp"
    blender(work, "cliffs", dict(CLIFFS_CFG, map=str(src), out=str(out), paks=PAKS, bsp=str(bsp)))
    for name, (shader, _, _, _) in GROUND.items():
        blender(work, "ground", {"name": name, "shaders": [shader], "cell": 48, "smooth": 40,
                                 "blend": GROUND_BLEND[name], "map": str(src), "out": str(out),
                                 "paks": PAKS}, name)
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(src.read_text(), work))
    blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=PAKS, fields=None))
    bld = json.loads((out / "buildings.json").read_text())
    gone = [cull_outside_obj(out / m["model"], bsp) for m in bld["models"]]
    print("buildings: dropped %d of %d triangles outside the map" % tuple(map(sum, zip(*gone))))


def edit(text, work):
    import mapfile
    lights = lamps(text)
    assert len(lights) == COUNTS["lamps"], len(lights)
    text = base_edit(text, work)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    bld = json.loads((out / "buildings.json").read_text())
    spans = {tuple(s) for s in bld["brushes"]}
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    hidden = {s: hide(brushes[s].text, {x for x in brushes[s].shaders if not x.startswith("common/")})
              for s in spans}
    text = replace_brushes(text, [], hidden)
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it); the rock's and
    # the ground's stay opaque: their brushes seal the map and shade it as in 1.1, the models lie on or a few
    # units in front of them
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    opaque = {HIDDEN + ROCK} | {HIDDEN + g[0] for g in GROUND.values()}
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / "sgmaps_cobber.shader").write_text(GAME_SHADERS)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n" + ("" if s in opaque else "\tsurfaceparm trans\n") + "}\n"
        for s in used))
    (scripts / f"aa_{NAME}_sky.shader").write_text(SKY_COMPILE)
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    # the rock model casts no shadow: its bulges stand out of the rock brushes' shadow, which shade the ground as
    # in 1.1 (br_durango: in narrow passages they left only sunlit blotches through their gaps)
    ents = [dict(lit, model=f"{path}/cliffs.ply", _remap=f"*;{CLIFFS}", _receiveshadows="1", _castshadows="0")]
    for name, (_, new, _, _) in GROUND.items():
        ents.append(dict(lit, model=f"{path}/{name}.ply", _remap=f"*;textures/{new}", _receiveshadows="1"))
    for m in bld["models"]:
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}"))
    for x, y, z in lights:
        kind = "mine" if z < 0 else "outside"
        ents.append({"classname": "light", "origin": f"{x:g} {y:g} {z:g}", "light": str(LAMP_LIGHT[kind]),
                     "_color": LAMP_COLOUR[kind]} |
                    ({"spawnflags": "1", "fade": "0.12"} if LAMP_LINEAR[kind] else {}))
    for x, y, z, strength in ROOMS:
        ents.append({"classname": "light", "origin": f"{x} {y} {z}", "light": str(strength), "_color": ROOM_COLOUR,
                     "spawnflags": "1", "fade": "0.12"})
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    old = '"_minlight" "8"'
    assert old in text
    text = text.replace(old, f'"_minlight" "{MINLIGHT}"', 1)
    return text.replace(f" {GLASS} ", f" {GLASS_COPY} ")


def package(work, out):
    """the game shaders go into the package with the map"""
    (out / "scripts").mkdir(exist_ok=True)
    shutil.copy(work / "base/smokinguns/scripts/sgmaps_cobber.shader", out / "scripts")
