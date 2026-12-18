"""dm_fort ("Fort - by Lt.Frag"): the steps tools/maps/build.py runs for this map.

The ground is 800 triangular prisms (a GenSurf height field, texture sg_sand/sand_desert2) over the whole
map: flat inside the fort, dunes outside. They become one smooth Blender-decimated mesh (seen) and a
coarser copy of it (collision, invisible). The flat palisade walls with their strip of alpha spikes become
round pointed logs. The opaque brushwork of the buildings becomes bevelled models with trim boards around
windows, doors and corners. Brushes a model replaces stay as unseen collision. The original authors stay
credited in the map's message.
"""
import json, os, shutil, subprocess

import numpy as np
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
BPY = os.environ.get("BPY_PYTHON", str(Path.home() / "tools/stunts_remaster/env/bin/python"))
SG11 = Path(os.environ.get("SG11", "/usr/games/smokinguns"))
SHADER = "sg_sand/sand_desert2"
CLIP_SHADER = "textures/sg_sand/sgmaps_clip"
WALL = "sg_wood2/wood_wood19"
SPIKES = "sg_wood2/wood_spikes"
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
MESSAGE = "Fort - by Lt.Frag, remastered by hpuhr"

TERRAIN = {
    "shader": SHADER, "texsize": [256, 256],
    "step": 16, "sigma": 80, "limit": 24, "limit_out": 72, "lock_blend": 112,
    # wavelength, amplitude on flat ground, on slopes (units)
    "noise": [[900, 3, 22], [360, 1.5, 10], [120, 0.8, 4], [40, 0.4, 1.5]],
    "noise_out": 2.0,
    "tris": 16000, "clip_tris": 7000, "clip_step": 32,
    # weight of the smooth sand: [wavelength, weight] noise, slopes, the clipped outside
    "blend": {"noise": [[1400, 1.0], [500, 0.6], [180, 0.3]], "slope": 0.8, "outside": 1.2,
              "bias": 1.0, "softness": 0.25, "max_edge": 80, "tol": 0.12},
}

# the ground: 1.1's cracked earth, blended by vertex alpha into the smooth sand of the same set (both
# with HD versions and normal maps) in broad drifts, on slopes and outside the fort
GROUND = "textures/sg_sand/sgmaps_fort_ground"
# 1.1's dry plant shaders as copies with q3map_forceSunlight: a two-sided plant has one lightmap, lit from
# its front only, so plants facing away from the sun came out black
PLANTS = {"sgmaps_dryplant1": "sg_plant/plant_dryplant1", "sgmaps_dryplant2": "sg_plant/plant_dryplant2",
          "sgmaps_wheat": "sg_grass/grass_wheat"}


def plant_shader(name, image):
    return f"""
textures/sg_plant/{name}
{{
	qer_editorimage textures/{image}.tga
	surfaceparm trans
	surfaceparm alphashadow
	surfaceparm nonsolid
	surfaceparm nomarks
	cull none
	q3map_forceSunlight
	{{
		diffuseMap textures/{image}
		alphaFunc GE128
	}}
}}
"""


# roofs: weathered copies of their shaders (images in textures/, see BUILDINGS["weather"])
WEATHERED = {"sg_wood1/wood_roof1": ("sg_wood1/sgmaps_roof1", "sg_wood1/wood_Roof1", "sg_wood1/wood_roof1_norm"),
             "sg_wood1/wood_roof1b": ("sg_wood1/sgmaps_roof1b", "sg_wood1/wood_Roof1b",
                                      "sg_wood1/wood_roof1b_norm"),
             # the plank roofs
             **{f"sg_wood2/wood_{c}": (f"sg_wood2/sgmaps_{c}", f"sg_wood2/wood_{c}", f"sg_wood2/wood_{c}_norm")
                for c in ("wood21d", "wood29b", "wood18", "wood15")}}


def weathered_shader(name, image, norm):
    """the texture, darkened by the vertex alpha of the weathered patches (Daemon ignores alphaGen vertex
    next to rgbGen const, so a tinted copy of the texture does not work)"""
    return f"""
textures/{name}
{{
	qer_editorimage textures/{image}.jpg
	{{
		diffuseMap textures/{image}
		normalMap textures/{norm}
	}}
	{{
		map $whiteimage
		blendFunc GL_ZERO GL_ONE_MINUS_SRC_ALPHA
		alphaGen vertex
	}}
}}
"""


GAME_SHADERS = f"""// tools/maps/dm_fort/map.py: shaders of the rebuilt dm_fort
{GROUND}
{{
	qer_editorimage textures/{SHADER}.jpg
	q3map_shadeAngle 75
	{{
		diffuseMap textures/{SHADER}
		normalMap textures/{SHADER}_norm
	}}
	{{
		diffuseMap textures/sg_sand/sand_desert1
		normalMap textures/sg_sand/sand_desert1_norm
		blendFunc blend
		alphaGen vertex
	}}
}}
""" + "".join(plant_shader(n, i) for n, i in PLANTS.items()) + \
    "".join(weathered_shader(*w) for w in WEATHERED.values()) + """
textures/joekari_wood/sgmaps_wheel1
{
	qer_editorimage textures/joekari_wood/wood_wheel1_trans.tga
	surfaceparm trans
	surfaceparm alphashadow
	surfaceparm nonsolid
	cull none
	{
		diffuseMap textures/joekari_wood/wood_wheel1_trans
		alphaFunc GE128
	}
}

textures/joekari_wood/sgmaps_wheel1_edge
{
	qer_editorimage textures/joekari_wood/wood_wheel1_edge.jpg
	surfaceparm nonsolid
	cull none
	{
		diffuseMap textures/joekari_wood/wood_wheel1_edge
	}
}
"""

# shaders of new surfaces that take another shader's line in maps/dm_fort.tex (material, colour)
TEX_ALIASES = {CLIP_SHADER: "textures/" + SHADER, GROUND: "textures/" + SHADER}

PALISADE = {
    "wall": WALL, "spikes": SPIKES,
    # 1.1's bark (HD version with a normal map) around the logs, the trim's pale planks on the axe-cut points
    "bark": {"shader": "sg_wood1/wood_treebark2", "repeat": 48},
    "cut": {"shader": "sg_wood2/wood_wood28c", "repeat": 62},
    "diameter": 12, "sides": 6, "top": 70, "tip": 16,
}

# 1.1's cart wheels are flat alpha-tested discs; joekari's painted wheel (12 spokes) becomes a modelled
# one. Layout measured on wood_wheel1_trans: rim from 0.81 R, hub 0.28 R, spokes 0.09 R wide at these
# angles (clockwise from the image's x axis); the painted wheel's centre and radius in texture units.
CARTWHEEL = "sg_metal/metal_cartwheel"
WHEELS = {
    "brush_shader": CARTWHEEL,
    "face_shader": "joekari_wood/sgmaps_wheel1", "edge_shader": "joekari_wood/sgmaps_wheel1_edge",
    "layout": {"rim": 0.81, "hub": 0.28, "nut": 0.1, "spoke_width": 0.09,
               "spokes": [12.0, 45.8, 74.2, 106.7, 131.75, 165.8, 192.25, 224.75, 253.2, 284.7, 312.2, 344.1],
               "tex_centre": [0.5011, 0.502], "tex_radius": 0.503},
    "width": 0.12, "segments": 40,
}

# 1.1's textures: sandstone rocks on the dunes players cannot reach; dry plants and grass (PLANTS: 1.1's
# shaders with forced sunlight). (joekari's vertex-lit desert shrubs came out black: q3map2 gives a
# misc_model's vertices no light colour for rgbGen vertex.)
SCATTER = {
    "keep_off": 40,
    "rocks": {"shaders": ["sg_stone/stone_rock4e", "sg_stone/stone_Rockwall8d"], "count": 40,
              "size": [24, 72], "repeat": 96},
    "plants": [
        {"shader": "sg_plant/sgmaps_dryplant2", "inside": 30, "outside": 150, "size": [28, 34]},
        {"shader": "sg_plant/sgmaps_dryplant1", "inside": 12, "outside": 80, "size": [40, 48]},
        {"shader": "sg_plant/sgmaps_wheat", "inside": 0, "outside": 50, "size": [64, 24]},
    ],
}

BUILDINGS = {
    "bevel_min_edge": 24,
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117},
    "window": r"window", "door": r"door",
    "wall": r"^sg_wood", "not_wall": r"crate|door|window|roof|furniture|coach|cartwheel|ladder|gib|fence|spikes",
    # crate1 and crate1b paint a frame (posts and rails 0.112 of the tile wide) and a brace from the
    # bottom left to the top right (0.085 wide, its painted shadow below it); depth: how far the boards
    # stand out, per unit of tile
    # roofs: weathered patches break up the tiling, as the ground's blend does: a second stage darkens by a
    # noise vertex alpha; only faces looking up at least min_up (roofs, not walls of the same boards), cut
    # into cells of `cell` units to carry the alpha
    "weather": {"shaders": {k: v[0] for k, v in WEATHERED.items()}, "min_up": 0.3,
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3},
    "crates": {"shaders": ["sg_wood1/wood_crate1", "sg_wood1/wood_crate1b"],
               "layout": {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]],
                          "brace_width": 0.085, "depth": 0.04}},
}


def blender(work, script, cfg):
    settings = work / f"{script}_settings.json"
    settings.write_text(json.dumps(cfg, indent=1))
    cmd = ["systemd-run", "--user", "--scope", "-q", "-p", "MemoryMax=12G", "-p", "MemorySwapMax=0",
           "nice", BPY, str(TOOLS / f"{script}.py"), str(settings)]
    print("+", " ".join(cmd), flush=True)
    with open(work / f"{script}.log", "w") as log:
        subprocess.run(cmd, check=True, stdout=log, stderr=subprocess.STDOUT)
    print((Path(cfg["out"]) / f"{script}.json").read_text()[:2000])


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


def base_edit(text, work):
    """the decompiled map without the terrain prisms, the spike strips and the cart-wheel discs, with the
    walls hidden and what stood on the old ground sunk into the new one"""
    import mapfile
    from palisade import is_wall, on_walls
    from terrain import sink_grounded
    brushes = mapfile.world_brushes(text)
    prisms = [b for b in brushes
              if len(b.faces) == 5 and any(s == SHADER and n[2] > 0.05 for n, _, s in b.faces)]
    assert len(prisms) == 800, len(prisms)
    spikes = [b for b in brushes if SPIKES in b.shaders]
    assert len(spikes) == 7, len(spikes)
    wheels = [b for b in brushes if CARTWHEEL in b.shaders]  # replaced by wheels.py's models
    assert len(wheels) == 21, len(wheels)
    rims = json.loads((work / "base/smokinguns/models/sgmaps/dm_fort/wheels.json").read_text())["rims"]
    rims = [b for b in brushes if list(b.span) in rims]  # the wheels' brush rims: solid, unseen
    assert len(rims) == 18 * 16, len(rims)
    walls = [b for b in brushes if is_wall(b, WALL)]
    assert len(walls) == 10, len(walls)
    caps = [b for b in on_walls(brushes, WALL) if b not in spikes]  # rails on the walls' tops, now in the logs
    assert len(caps) == 7, len(caps)
    hidden = {b.span: hide(b.text, [WALL]) for b in walls}
    hidden.update({b.span: hide(b.text, {x for x in b.shaders if not x.startswith("common/")})
                   for b in caps + rims})
    # every brush, the entities' too (func_breakable crates)
    every = [mapfile.Brush(m.group(0), (m.start(), m.end())) for m in mapfile.BRUSH.finditer(text)]
    skip = {b.span for b in prisms + spikes + walls + caps + wheels + rims}
    fields = np.load(work / "base/smokinguns/models/sgmaps/dm_fort/terrain_fields.npz")
    sunk = sink_grounded([b for b in every if b.span not in skip], fields)
    print("sunk into the ground:", len(sunk))
    hidden.update(sunk)
    text = replace_brushes(text, [b.span for b in prisms + spikes + wheels], hidden)
    return text.replace('"message" "Fort - by Lt.Frag"', f'"message" "{MESSAGE}"', 1)


def models(work):
    out = work / "base/smokinguns/models/sgmaps/dm_fort"
    src = work / "dm_fort_decompiled.map"
    blender(work, "terrain", dict(TERRAIN, map=str(src), out=str(out)))
    blender(work, "palisade", dict(PALISADE, map=str(src), out=str(out), fields=str(out / "terrain_fields.npz")))
    blender(work, "scatter", dict(SCATTER, fields=str(out / "terrain_fields.npz"), ground=str(out / "terrain.ply"),
                                  out=str(out)))
    blender(work, "wheels", dict(WHEELS, map=str(src), out=str(out)))
    base = work / "dm_fort_base.map"
    base.write_text(base_edit(src.read_text(), work))
    paks = [str(SG11 / "smokinguns/sg_pak0.pk3"), str(SG11 / "smokinguns/included_fanpak0.pk3")]
    blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=paks,
                                    fields=str(out / "terrain_fields.npz")))


def edit(text, work):
    import mapfile
    text = base_edit(text, work)
    out = work / "base/smokinguns/models/sgmaps/dm_fort"
    bld = json.loads((out / "buildings.json").read_text())
    spans = {tuple(s) for s in bld["brushes"]}
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    hidden = {s: hide(brushes[s].text, {x for x in brushes[s].shaders if not x.startswith("common/")})
              for s in spans}
    text = replace_brushes(text, [], hidden)
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it)
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / "sgmaps_dm_fort.shader").write_text(GAME_SHADERS)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n\tsurfaceparm trans\n}}\n" for s in used))
    ents = [
        {"classname": "misc_model", "origin": "0 0 0", "model": "models/sgmaps/dm_fort/terrain.ply",
         "_remap": f"*;{GROUND}", "spawnflags": "4", "_castshadows": "1", "_receiveshadows": "1"},
        # collision: brushes extruded down from each triangle (CLIPMODEL + EXTRUDE_DOWNWARDS)
        {"classname": "misc_model", "origin": "0 0 0", "model": "models/sgmaps/dm_fort/terrain_clip.obj",
         "_remap": f"*;{CLIP_SHADER}", "spawnflags": str(2 | 512), "_clipdepth": "32"},
    ]
    wheels = json.loads((out / "wheels.json").read_text())["models"]
    for m in json.loads((out / "palisade.json").read_text())["models"] + bld["models"] + wheels:
        ents.append({"classname": "misc_model", "origin": "0 0 0", "model": f"models/sgmaps/dm_fort/{m['model']}",
                     "_remap": f"*;textures/{m['shader']}", "spawnflags": "4", "_castshadows": "1"})
    for m in json.loads((out / "scatter.json").read_text())["models"]:
        # the plants' alpha casts their shadows (alphashadow)
        ents.append({"classname": "misc_model", "origin": "0 0 0", "model": f"models/sgmaps/dm_fort/{m['model']}",
                     "_remap": f"*;textures/{m['shader']}", "spawnflags": "4", "_castshadows": "1"})
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    return text


def package(work, out):
    """the game shaders go into the package with the map"""
    (out / "scripts").mkdir(exist_ok=True)
    shutil.copy(work / "base/smokinguns/scripts/sgmaps_dm_fort.shader", out / "scripts")
