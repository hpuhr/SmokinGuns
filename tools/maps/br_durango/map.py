"""br_durango ("Durango - by Spoon"): the steps tools/maps/build.py runs for this map (1.1 has no dm_ variant).

A bank robbery town in a canyon of red rock under an afternoon sun from the south: wooden houses, white plaster
houses, a bank and a jail, a paved plaza with a well, palms. The canyon's walls and the boulders are about 110
flat brush slabs of sg_stone/stone_rock5; they become one mesh pushed out by layered noise (cliffs.py), with
1.1's second rock image stone_rock5b in broad patches; the rock brushes stay as unseen solid collision. The
ground is large flat brushes and a few slopes of 1.1's cracked sand (sg_hrl/sand_ground1*_hrl); their tops
become models on the old faces (ground.py) with 1.1's plain sand sand_ground1d blended in broad patches
against the tiling of the cracks (the cracked image repeats every 64 units). The opaque brushwork of the houses
becomes bevelled models with trim boards around doors and windows and on corners, raised crate frames, the
banded doors' iron bands as boards and weathered roofs; the wagon's flat wheels become modelled ones. 1.1's
baked models (the palms, the wagon), which decompiling loses, come back from its BSP (lostmodels.py). The bank's
safes, doors and windows (func_breakable), the escape trigger and all other entities keep their brushes and
keys. Brushes a model replaces stay as unseen collision. The original author stays credited in the map's
message.
"""
import importlib.util, json, os, re, shutil, subprocess

from pathlib import Path

NAME = "br_durango"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
BPY = os.environ.get("BPY_PYTHON", str(Path.home() / "tools/stunts_remaster/env/bin/python"))
SG11 = Path(os.environ.get("SG11", "/usr/games/smokinguns"))
PAKS = [str(SG11 / "smokinguns/sg_pak0.pk3"), str(SG11 / "smokinguns/included_fanpak0.pk3")]
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "Durango - by Spoon"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
COUNTS = {"rock": 108, "sand": 61, "sandb": 5, "lost": 7, "discs": 4, "wheels": 4}

# the canyon's walls and boulders: one mesh around the rock brushes (and the ground and houses they meet), pushed
# out by broad bulges, strata and grain; near the ground and the houses, where players walk, at most low units
# off the brushes, which stay the collision. 1.1's second image of the rock in broad patches.
ROCK = "sg_stone/stone_rock5"
CLIFFS = "textures/sg_stone/sgmaps_durango_rock"
CLIFFS_CFG = {
    "name": "cliffs", "shaders": [ROCK], "voxel": 6, "iso": 2.5, "keep": 9,
    "displace": {"noise": [[260, 160, 1.0], [400, 22, 0.9], [70, 40, 0.45], [22, 9, 0.2]],
                 "amp": 30, "low": 6, "near": [4, 32, 64, 180]},
    # 1.1's settings of most rock faces: scale 0.5
    "tex": {"size": [512, 512], "tex": [0, 0, 0, 0.5, 0.5]},
    "blend": {"noise": [[700, 1.0], [260, 0.6], [90, 0.25]], "bias": 0.4, "softness": 0.35},
    # (the foot's curve takes triangles: 45000 left long slivers on the faces)
    "tris": 60000,
    # a sloped foot into the sand (the user: "ground to rock transition should be flatter") instead of the face
    # standing on it in decimated teeth: 8 units up at 10 out from the brush, 3 at 15 (a player's edge), into the
    # sand at 20
    "foot": {"shaders": ["sg_hrl/sand_ground1_hrl", "sg_hrl/sand_ground1_phong_hrl", "sg_hrl/sand_ground1b_hrl"],
             "radius": 40, "sink": 7},
}

# the ground: name -> (1.1 shaders, game shader, base image, second image). 1.1's ground shaders double their
# lightmap (q3map_lightmapBrightness 2) and get a 1024 lightmap page. Copies with the doubling drew the sand at
# 1.53 to 1.82 times 1.1's brightness at every lightmap level, shade and sun alike, sunlit sand near white (8636
# ground pixels of three 1.1|Daemon pairs, ~/tmp/sgmaps/rockinv/durfit.py). 1.25 left shaded sand at 0.93 of 1.1
# (review camera d12): 1.35 = 2 / 1.53 x 1.03 keeps the darkest level at least 1.1's, the sunlit at most ~1.2
GROUND_BRIGHTNESS = 1.35
GROUND = {
    "sand": (["sg_hrl/sand_ground1_hrl", "sg_hrl/sand_ground1_phong_hrl"], "sg_sand/sgmaps_durango_sand",
             "sg_sand/sand_ground1", "sg_sand/sand_ground1d"),
    "sandb": (["sg_hrl/sand_ground1b_hrl"], "sg_sand/sgmaps_durango_sandb", "sg_sand/sand_ground1b",
              "sg_sand/sand_ground1d"),
}
GROUND_BLEND = {"noise": [[700, 1.0], [260, 0.6], [90, 0.3]], "bias": 0.9, "softness": 0.3}
# (1.1's phong ground: q3map_shadeangle 60)
GROUND_SMOOTH = 60
# the generated shaders 1.1's BSP gives its ground faces (the sg_hrl ones with the lightmap page): on brushes,
# not lost models
GROUND_GENERATED = ["br_durango/0C5D7FECE1601DBB7499271E31866D4C", "br_durango/401EAFF94737BCC30CE58FCE8EA88284",
                    "br_durango/2B3D859E5B24E811BEB53BC19932F221"]

# 1.1's baked models: the palms (leaves sg_plant/plant_palm1, plant_palm2 and trunks wood_treetropic, beside the
# palms' patches that decompiling keeps) and the wagon by the north-west houses (wood_crate2 with rings around
# flat alpha quads of metal_cartwheel, as dm_nonamecity's coach: discs for wheels.py)
LOST = {
    "full_names": True,
    "drop": GROUND_GENERATED,
    "remap": {},
    "discs": {"sg_metal/metal_cartwheel": {"tex_centre": [0.5, 0.5], "tex_radius": 0.465}},
}

# joekari's painted wheel (12 spokes) as in dm_fort; layout measured on wood_wheel1_trans
WHEEL = "joekari_wood/sgmaps_durango_wheel1"
WHEELS = {
    "brush_shader": "sg_metal/metal_cartwheel", "position_seed": True,
    "face_shader": WHEEL, "edge_shader": WHEEL + "_edge",
    "layout": {"rim": 0.81, "hub": 0.28, "nut": 0.1, "spoke_width": 0.09,
               "spokes": [12.0, 45.8, 74.2, 106.7, 131.75, 165.8, 192.25, 224.75, 253.2, 284.7, 312.2, 344.1],
               "tex_centre": [0.5011, 0.502], "tex_radius": 0.503},
    "width": 0.12, "segments": 40,
}

# roofs (the up faces open to the sky, ranked by area): (1.1 shader, weathered copy, normal map or None)
ROOFS = [("sg_wood2/wood_planks1d", "sg_wood2/sgmaps_durango_planks1d", "textures/sg_wood2/wood_planks1d_norm"),
         ("sg_dirt/dirt_wall7", "sg_dirt/sgmaps_durango_wall7", None),
         ("sg_wood2/wood_wood32b", "sg_wood2/sgmaps_durango_wood32b", None),
         ("sg_stone/stone_Roof2e", "sg_stone/sgmaps_durango_roof2e", None),
         ("sg_wood2/wood_planks5c", "sg_wood2/sgmaps_durango_planks5c", None),
         ("sg_wood2/wood_wood7", "sg_wood2/sgmaps_durango_wood7", None)]

BUILDINGS = {
    "bevel_min_edge": 16, "fast_occlusion": True, "position_seed": True,
    # the ground's other shaders, the rock and 1.1's sand on two roofs stay brushes
    "skip_shaders": [s for g in GROUND.values() for s in g[0]] + [ROCK, "sg_sand/sand_ground1",
                                                                   "sg_sand/sand_ground1c"],
    "not_occluders": ["common/weapclip", "common/nodraw", "common/ladder", "common/donotenter"],
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank (dm_fort's)
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117},
    # trim only on wooden walls: the windows and doors set in plaster, brick and stone walls have 1.1's painted
    # recesses, and boards stood off those walls like loose frames
    "window": r"^(?!.*(window33|window12$|window9$)).*window",
    "door": r"^(?!.*(door11$|wood_door1$|metal_door1$)).*door",
    "wall": r"^sg_wood",
    "not_wall": r"crate1|crate3|cratec|cratelong|door|window|roof|furniture|ladder|fence|filling|shelf|books|"
                r"food|bank|genstore|tree|gib",
    "weather": {"shaders": {a: b for a, b, _ in ROOFS}, "min_up": 0.3,
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3},
    # crate1 paints a frame and a brace (dm_fort's measurements), crate3 a frame of wider posts and rails
    # (dm_newtown's); wood_crate is plain planks here (walls)
    "crates": {"shaders": ["sg_wood1/wood_crate1", "sg_wood1/wood_crate3"],
               "layout": {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]],
                          "brace_width": 0.085, "depth": 0.04},
               "layouts": {"sg_wood1/wood_crate3": {"post": 0.164, "rail": 0.16, "depth": 0.04}}},
    # the iron bands of the banded doors and crates (dm_train's measurements)
    "bands": {"sg_wood1/wood_cratec": {"t": [[0.197, 0.305], [0.697, 0.805]], "depth": 0.04}},
}

# compile-only: 1.1 lit with luxels of 4 units (_lightmapscale 0.25 at q3map2's default sample size 16); the
# build's sample size is 8, so 0.5 keeps 1.1's 4 units (0.25 would make four times as many lightmap pages)
LIGHTMAPSCALE = "0.5"
# the floor of the light: with 1.1's _minLight 14 the faces in shade (N, E, W, down) came out at about half of
# 1.1's light above the floor (1.1's shade is a flat neutral grey, about 19 in its lightmaps); 19 brings every
# facing to 0.90-1.10 of 1.1 (build.py's light check). (_ambient 5 to 40 changed no luxel of this map.)
MINLIGHT = "19"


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
    """1.1's sand with a second sand blended in by the vertex alpha, lit as 1.1's sg_hrl shaders"""
    return f"""
textures/{new}
{{
	qer_editorimage textures/{base}.jpg
	surfaceparm dust
	q3map_lightmapSize 1024 1024
	q3map_lightmapBrightness {GROUND_BRIGHTNESS}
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


GAME_SHADERS = f"""// tools/maps/br_durango/map.py: shaders of the rebuilt br_durango
{CLIFFS}
{{
	qer_editorimage textures/{ROCK}.jpg
	surfaceparm dust
	q3map_shadeAngle 80
	{{
		diffuseMap textures/{ROCK}
	}}
	{{
		diffuseMap textures/{ROCK}b
		blendFunc blend
		alphaGen vertex
	}}
}}
""" + "".join(ground_shader(new, base, second) for _, new, base, second in GROUND.values()) + \
    "".join(roof_shader(new, old, norm) for old, new, norm in ROOFS)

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

def tex_aliases():
    """shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)"""
    return {CLIFFS: "textures/" + ROCK,
            **{"textures/" + new: "textures/" + old[0] for old, new, _, _ in GROUND.values()},
            **{"textures/" + b: "textures/" + a for a, b, _ in ROOFS}}


def nonamecity():
    """dm_nonamecity's recipe, for its helpers (the wagon's wheels in rings of its model)"""
    spec = importlib.util.spec_from_file_location("map_dm_nonamecity_helpers", TOOLS / "dm_nonamecity/map.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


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


def ground_shaders():
    return {s for g in GROUND.values() for s in g[0]}


def base_edit(text, work):
    """the decompiled map with the rock's and the replaced ground's faces unseen, the wagon's wheel discs gone
    (wheels.py's models replace them), a box of caulk around it and the author's credit"""
    import numpy as np
    import mapfile
    world = mapfile.world_brushes(text)
    rock = [b for b in world if ROCK in b.shaders]
    assert len(rock) == COUNTS["rock"], len(rock)
    for name, (shaders, _, _, _) in GROUND.items():
        tops = [b for b in world if any(sh in shaders and n[2] > 0.05 for n, _, sh in b.faces)]
        assert len(tops) == COUNTS[name], (name, len(tops))
    ground = ground_shaders()
    hidden = {}
    for b in world:
        faces = {i for i, (n, _, sh) in enumerate(b.faces) if sh == ROCK or (n[2] > 0.05 and sh in ground)}
        if faces:
            hidden[b.span] = hide_faces(b, faces)
    text = replace_brushes(text, [], hidden)
    # the houses' brushes become unseen and trans (detail), and some sealed the map: a box of caulk around
    # everything keeps it closed, flush with the outermost brushes (the sky box's walls)
    v = np.vstack([b.verts() for b in world if len(b.verts())])
    at = text.rindex("}", 0, text.index("// entity 1"))
    text = text[:at] + box_hull(v.min(0), v.max(0), 16) + text[at:]
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    text = text.replace(old, f'"message" "{MESSAGE}"', 1)
    for old, new in (('"_lightmapscale" "0.25"', f'"_lightmapscale" "{LIGHTMAPSCALE}"'),
                     ('"_minLight" "14"', f'"_minLight" "{MINLIGHT}"')):
        assert old in text, old
        text = text.replace(old, new, 1)
    return text


def models(work):
    import mapfile
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_decompiled.map"
    bsp = work / f"orig/{NAME}.bsp"
    blender(work, "lostmodels", dict(LOST, bsp=str(bsp), map=str(src), out=str(out)))
    lost = json.loads((out / "lostmodels.json").read_text())
    # the wagon's wheels: discs from its model, the rings taken out of it (dm_nonamecity's coach)
    discs, n = nonamecity().wheels_in_rings(out, lost, out / "lost_discs.map")
    assert len(discs) == COUNTS["discs"], len(discs)
    print("ring triangles taken from the wagon:", n)
    (work / f"{NAME}_wheels.map").write_text("// entity 0\n{\n\"classname\" \"worldspawn\"\n" + "".join(
        f"\t// brush {i}\n{t}" for i, t in enumerate(discs)) + "}\n")
    blender(work, "wheels", dict(WHEELS, map=str(work / f"{NAME}_wheels.map"), out=str(out)))
    blender(work, "cliffs", dict(CLIFFS_CFG, map=str(src), out=str(out), paks=PAKS, bsp=str(bsp)))
    for name, (shaders, _, _, _) in GROUND.items():
        blender(work, "ground", {"name": name, "shaders": shaders, "cell": 48, "smooth": GROUND_SMOOTH,
                                 "blend": GROUND_BLEND, "map": str(src), "out": str(out), "paks": PAKS}, name)
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(src.read_text(), work))
    assert not any(WHEELS["brush_shader"] in b.shaders for b in mapfile.world_brushes(base.read_text()))
    blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=PAKS, fields=None))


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
    hidden = {s: hide(brushes[s].text, {x for x in brushes[s].shaders if not x.startswith("common/")})
              for s in spans}
    text = replace_brushes(text, [], hidden)
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it); the rock's and
    # the ground's stay opaque: their brushes seal the map and shade it as in 1.1, the models lie on or a few
    # units in front of them
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    opaque = {HIDDEN + ROCK} | {HIDDEN + s for s in ground_shaders()}
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / "sgmaps_durango.shader").write_text(GAME_SHADERS)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n" + ("" if s in opaque else "\tsurfaceparm trans\n") + "}\n"
        for s in used))
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    # the rock model casts no shadow: its bulges stand out of the rock brushes' shadow, and in the narrow passages
    # they shaded the sand 1.1 has in sun but for sunlit blotches through their gaps (the user's issue 074812)
    ents = [dict(lit, model=f"{path}/cliffs.ply", _remap=f"*;{CLIFFS}", _receiveshadows="1", _castshadows="0")]
    for name, (_, new, _, _) in GROUND.items():
        ents.append(dict(lit, model=f"{path}/{name}.ply", _remap=f"*;textures/{new}", _receiveshadows="1"))
    lost = json.loads((out / "lostmodels.json").read_text())
    assert len(lost["models"]) == COUNTS["lost"], (len(lost["models"]), lost["report"])
    for m in lost["models"]:
        # (the wagon's wood_crate2 is only its wheels' rings, which wheels_in_rings took out: nothing left)
        if not re.search(r"^f ", (out / m["model"]).read_text(), re.M):
            continue
        # 1.1 lit its triangle soups by vertex, its planar model surfaces with lightmaps
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}",
                         spawnflags="0" if m["soup"] else "4"))
    for m in bld["models"] + wheels["models"]:
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}"))
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    return text


def package(work, out):
    """the game shaders go into the package with the map"""
    (out / "scripts").mkdir(exist_ok=True)
    shutil.copy(work / "base/smokinguns/scripts/sgmaps_durango.shader", out / "scripts")


TEX_ALIASES = tex_aliases()
