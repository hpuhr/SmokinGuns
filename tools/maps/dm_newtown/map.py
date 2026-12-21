"""dm_newtown ("NewTown - A Town Remake by Breli - Original Concept by Spoon"): the steps tools/maps/build.py
runs for this map.

A town in a ring of rock. The ground is brushwork, not GenSurf: large flat and sloped brush tops with 1.1's
blend shader sg_blend/dirt_to_sand (sand, and brown dirt where alphaMod volumes set the vertex alpha).
It becomes one flat model on the old tops (ground.py) whose vertex alpha lays dirt in broad patches as
well as in 1.1's places. The faceted rock walls become a model too, lit smoothly across their facets, with
1.1's second rock of the same set blended in broad patches against the tiling. The opaque brushwork of the buildings becomes bevelled models with trim boards around windows,
doors and corners, raised crate frames and weathered roofs; the cart-wheel discs become modelled wheels.
1.1's own misc_models (trees, barrels, the train, the coach), which decompiling loses, come back from
1.1's BSP (bspmodels.py). Brushes a model replaces stay as unseen collision. The original authors stay
credited in the map's message.
"""
import json, os, shutil, subprocess

from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
BPY = os.environ.get("BPY_PYTHON", str(Path.home() / "tools/stunts_remaster/env/bin/python"))
SG11 = Path(os.environ.get("SG11", "/usr/games/smokinguns"))
NAME = "dm_newtown"
# 1.1 ships br_newtown as the same bsp byte for byte: build.py packages a copy under that name
ALIASES = ["br_newtown"]
GROUND_SHADER = "sg_blend/dirt_to_sand"
# 1.1's dm_newtown is lit by two orange suns: sorbin512's from the south (.79 .18 0, 45, from 280 at 45)
# and a second one high in the north-east, so the north walls are the bright ones. Relit with the shipped
# shaders, only the first one lights: newtown's own sky shader carries a white sun from 40 at 70, but it
# lights nothing in today's q3map2 (moved into sorbin512 it does, white and too bright: 1.1's was orange).
# So sorbin512 carries both at compile time; the second, found by relighting and comparing the light per
# facing with 1.1's (lightcheck.py), comes within 0.74 to 1.18 of 1.1 on every facing, against 0.20 to 0.68
# with the shipped shaders.
SKY_COMPILE = """textures/sg_sky/sorbin512
{
	qer_editorimage env/sorbin512_ft.tga
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm nodlight
	surfaceparm sky
	q3map_sunExt .79 .18 0 45 280 45 2 32
	q3map_sunExt 1 .5 .2 85 70 60 2 32
	q3map_lightmapFilterRadius 0 8
	q3map_skylight 100 6
	skyparms env/sorbin512 128 -
}
"""
ALPHA_VOLUME = "sg_alphamap/alpha_000"  # 1.1's alphaMod volumes: brown dirt inside
ROCK = "sg_stone/stone_mc2"
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "NewTown - A Town Remake by Breli - Original Concept by Spoon"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"

# the ground: 1.1's two textures of dirt_to_sand, the dirt in broad patches besides 1.1's own
GROUND = "textures/sg_sand/sgmaps_newtown_ground"
GROUND_CFG = {
    "shaders": [GROUND_SHADER], "repeat": [256, 256], "cell": 48, "smooth": 40,
    # weight of the dirt: [wavelength, weight] noise; inside 1.1's volumes (blurred) the dirt as in 1.1
    "blend": {"noise": [[1100, 1.0], [420, 0.6], [150, 0.25]], "bias": 1.0, "softness": 0.3,
              "volumes": ALPHA_VOLUME, "volume_blur": 40, "volume_weight": 3.0},
}

# the rock walls: every seen face of the rock brushes, with its brush texture projection; the brown rock of
# the same set (stone_mc1, HD version) in broad patches over the grey (noise in x, y, z)
ROCKS = "textures/sg_stone/sgmaps_newtown_rock"
ROCKS_CFG = {
    "name": "rocks", "shaders": [ROCK], "all_faces": True, "cell": 64, "smooth": 70,
    "blend": {"noise": [[700, 1.0], [260, 0.6], [90, 0.25]], "bias": 0.0, "softness": 0.12},
}

# 1.1's cart wheels are flat alpha-tested discs; joekari's painted wheel (12 spokes) becomes a modelled
# one (the layout is dm_fort's, measured on wood_wood1_trans)
CARTWHEEL = "sg_metal/metal_cartwheel"
WHEELS = {
    "brush_shader": CARTWHEEL,
    "face_shader": "joekari_wood/sgmaps_wheel1", "edge_shader": "joekari_wood/sgmaps_wheel1_edge",
    "layout": {"rim": 0.81, "hub": 0.28, "nut": 0.1, "spoke_width": 0.09,
               "spokes": [12.0, 45.8, 74.2, 106.7, 131.75, 165.8, 192.25, 224.75, 253.2, 284.7, 312.2, 344.1],
               "tex_centre": [0.5011, 0.502], "tex_radius": 0.503},
    "width": 0.12, "segments": 40,
}

# roofs with weathered patches: (1.1 shader, game shader with the darkening stage, normal map or None)
ROOFS = [("sg_wood2/wood_wood22", "sg_wood2/sgmaps_nt_wood22", None),
         ("sg_wood2/wood_wood3b", "sg_wood2/sgmaps_nt_wood3b", "textures/sg_wood2/wood_wood3b_norm"),
         ("sg_wood2/wood_wood13b", "sg_wood2/sgmaps_nt_wood13b", "textures/sg_wood2/wood_wood13b_norm"),
         ("sg_wood2/wood_wood27", "sg_wood2/sgmaps_nt_wood27", None)]

BUILDINGS = {
    "bevel_min_edge": 24,
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117},
    "window": r"window", "door": r"door",
    # wood_crate is a wall's planks here; the framed crates are crate1, crate3, wood011 and their variants
    "wall": r"^sg_wood",
    "not_wall": r"crate[0-9bcl]|wood011|door|window|roof|furniture|coach|cartwheel|ladder|gib|fence|spikes|"
                r"filling|shelf|books|food|knife|sheriff|genstore|keepout|trainad",
    # roofs: weathered patches break up the tiling, as dm_fort's (only faces that look up, not the walls
    # of the same boards)
    "weather": {"shaders": {a: b for a, b, _ in ROOFS}, "min_up": 0.3,
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3},
    # crate1 (and crate1c, the same with a stencil) paint a frame and a brace as dm_fort's crates;
    # crate3 (and 3b) a frame of wider posts (0.164 of the tile) and rails (0.16) without a brace
    "crates": {"shaders": ["sg_wood1/wood_crate1", "sg_wood1/wood_crate1c", "sg_wood1/wood_crate3",
                           "sg_wood1/wood_crate3b"],
               "layout": {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]],
                          "brace_width": 0.085, "depth": 0.04},
               "layouts": {"sg_wood1/wood_crate3": {"post": 0.164, "rail": 0.16, "depth": 0.04},
                           "sg_wood1/wood_crate3b": {"post": 0.164, "rail": 0.16, "depth": 0.04}}},
}

# 1.1's misc_models, from its BSP; the pine trees' back sides q3map_backShader makes again. Some of 1.1's
# sloped rock faces (and a roof face, four small iron plates) lie up to 27 units off their decompiled brush
# face, so they pass for models, and drawn on the rock and building models they flickered: drop_on leaves
# out what lies on those models
BSPMODELS = {"skip": ["textures/sg_plant/plant_pinebranch_back_nowind"],
             "drop_on": ["rocks.ply", "ground.ply", "bld_*.obj", "bld_*.ply"]}


def roof_shader(new, old, norm):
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


GAME_SHADERS = f"""// tools/maps/dm_newtown/map.py: shaders of the rebuilt dm_newtown
{GROUND}
{{
	qer_editorimage textures/sg_sand/sand_elpaso3.tga
	surfaceparm dust
	{{
		diffuseMap textures/sg_sand/sand_elpaso3
	}}
	{{
		diffuseMap textures/sg_dirt/dirt_brown1
		blendFunc blend
		alphaGen vertex
	}}
}}

{ROCKS}
{{
	qer_editorimage textures/{ROCK}.tga
	q3map_shadeAngle 70
	{{
		diffuseMap textures/{ROCK}
	}}
	{{
		diffuseMap textures/sg_stone/stone_mc1
		blendFunc blend
		alphaGen vertex
	}}
}}
""" + "".join(roof_shader(new, old, norm) for old, new, norm in ROOFS) + """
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

# shaders of new surfaces that take another shader's line in maps/dm_newtown.tex (material, colour)
TEX_ALIASES = {GROUND: "textures/" + GROUND_SHADER, ROCKS: "textures/" + ROCK}
# 1.1's window glass draws milky white in Daemon with relit lightmaps: a copy (glass.py), swapped in
# at the end of edit(), after buildings.py has taken the glass as see-through
import glass  # noqa: E402 (tools/maps is on sys.path)
GAME_SHADERS += glass.shader(NAME)
TEX_ALIASES.update(glass.tex_alias(NAME))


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


def base_edit(text, work):
    """the decompiled map without the alphaMod volumes and the cart-wheel discs, with the ground's and the
    rock's faces and the wheels' brush rims hidden"""
    import mapfile
    brushes = mapfile.world_brushes(text)
    ground = [b for b in brushes if GROUND_SHADER in b.shaders]
    assert len(ground) == 233, len(ground)
    rock = [b for b in brushes if ROCK in b.shaders]
    assert len(rock) == 473, len(rock)
    volumes = [b for b in brushes if ALPHA_VOLUME in b.shaders]
    assert len(volumes) == 14, len(volumes)
    wheels = [b for b in brushes if CARTWHEEL in b.shaders]  # replaced by wheels.py's models
    assert len(wheels) == 8, len(wheels)
    rims = json.loads((work / f"base/smokinguns/models/sgmaps/{NAME}/wheels.json").read_text())["rims"]
    rims = [b for b in brushes if list(b.span) in rims]  # the wheels' brush rims: solid, unseen
    hidden = {b.span: hide(b.text, [x for x in (GROUND_SHADER, ROCK) if x in b.shaders]) for b in ground + rock}
    hidden.update({b.span: hide(b.text, {x for x in b.shaders if not x.startswith("common/")}) for b in rims})
    text = replace_brushes(text, [b.span for b in volumes + wheels], hidden)
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    return text.replace(old, f'"message" "{MESSAGE}"', 1)


def models(work):
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_decompiled.map"
    paks = [str(SG11 / "smokinguns/sg_pak0.pk3"), str(SG11 / "smokinguns/included_fanpak0.pk3")]
    blender(work, "wheels", dict(WHEELS, map=str(src), out=str(out)))
    blender(work, "ground", dict(GROUND_CFG, map=str(src), out=str(out), paks=paks))
    blender(work, "ground", dict(ROCKS_CFG, map=str(src), out=str(out), paks=paks), "rocks")
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(src.read_text(), work))
    blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=paks, fields=None))
    # last: what lies on the models made from brush faces is left out (BSPMODELS's drop_on)
    blender(work, "bspmodels", dict(BSPMODELS, bsp=str(work / f"orig/{NAME}.bsp"), map=str(src), out=str(out)))


# the torches (sg_sfx/sgfire on 1.1's baked models, bspmodels.py): today's q3map2 takes no surface light from a
# model's faces, so they lit nothing, where 1.1 lit the wall round each (red 32-64 units from the flame 32-61 in
# 1.1's lightmaps, floor 13; relit 13). A point light in each flame, 1.1's orange (its excess there: green 0.61 of
# red, blue 0.07); 35 gave a median 1.3 of 1.1's excess at 32-64 units, 110 3.5
# (~/tmp/sgmaps/lights_audit/nt, ringred.py)
TORCHES = [(364, -1762, 76), (324, -1954, 76), (298, -1980, 292), (212, -1802, 76), (52, -2498, 12),
           (-84, -2186, 36), (-364, -1802, 68), (-572, -1690, 68), (-1236, -2138, 172), (-1460, -1620, 106),
           (-1908, -998, 156), (-1996, -1682, 76)]
TORCH = {"light": "30", "_color": "1 0.6 0.05"}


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
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it)
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / f"sgmaps_{NAME}.shader").write_text(GAME_SHADERS)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n\tsurfaceparm trans\n}}\n" for s in used))
    # compile-only: the sun 1.1 was lit with (loaded before the pk3's sg.shader, so it wins; not packaged)
    (scripts / f"aa_{NAME}_sky.shader").write_text(SKY_COMPILE)
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    ents = [dict(lit, model=f"models/sgmaps/{NAME}/ground.ply", _remap=f"*;{GROUND}", _receiveshadows="1"),
            dict(lit, model=f"models/sgmaps/{NAME}/rocks.ply", _remap=f"*;{ROCKS}", _receiveshadows="1")]
    wheels = json.loads((out / "wheels.json").read_text())["models"]
    for m in bld["models"] + wheels + json.loads((out / "bspmodels.json").read_text())["models"]:
        shader = m["shader"].removeprefix("textures/")  # (bspmodels.py gives the BSP's full names)
        ents.append(dict(lit, model=f"models/sgmaps/{NAME}/{m['model']}", _remap=f"*;textures/{shader}"))
    for x, y, z in TORCHES:
        ents.append(dict({"classname": "light", "origin": f"{x} {y} {z}"}, **TORCH))
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    return glass.swap(text, NAME)


def package(work, out):
    """the game shaders go into the package with the map"""
    (out / "scripts").mkdir(exist_ok=True)
    # from the recipe, not copied from the edit stage's compile copy: a change to the game shaders alone
    # (glass.py's window glass) then needs only `build.py --from package`
    (out / "scripts" / f"sgmaps_{NAME}.shader").write_text(GAME_SHADERS)
