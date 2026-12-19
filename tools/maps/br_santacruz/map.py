"""br_santacruz ("Santa Cruz - by DeadKennedy"): the steps tools/maps/build.py runs for this map (1.1 has no dm_
variant: neither sg_pak0.pk3 nor included_fanpak0.pk3 has a dm_santacruz).

A Mexican town for bank robbery inside a town wall: plastered adobe houses with tiled roofs, flat roof terraces
and wooden balconies, a church with a bell tower and a fountain on the cobbled square in the north, a cemetery
in the north-west, the cantina, lanes of cracked dust between. The ground is flat: floor slabs and raised
terraces, steps and ramps of cobbles (sg_hrl/stone_ground1a_hrl) and dust (sg_hrl/dirt_brown5_hrl), so there is
no height field to smooth. All opaque brushwork, the ground included, becomes bevelled models (buildings.py):
raised crate frames, corner boards on wooden walls; the cobbles and the dust blend into a worn variant of the
same texture in broad patches, the plaster walls and the roofs get weathered patches (all by the vertex alpha of
buildings.py's `weather` cells). The windows and doors are wooden ones set into plaster walls, whose images
paint their own frames: they get no trim. Collision stays 1.1's: the brushes a model replaces stay as unseen
collision. The arches, the palms and the barrels (patches), the plants, the windows (func_breakable), the doors
and all other entities keep their brushes and keys; the plaster patches take the weathering of the walls around
them. The original author stays credited in the map's message.

Helpers shared with br_elpaso and br_durango (towns of the same kind) are taken from their map.py.
"""
import importlib.util, json, shutil

from pathlib import Path

NAME = "br_santacruz"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
OLD_MESSAGE = "Santa Cruz - by DeadKennedy"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)


def recipe(name):
    """another map's recipe, for its helpers"""
    spec = importlib.util.spec_from_file_location(f"map_{name}_helpers", TOOLS / f"{name}/map.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


EP = recipe("br_elpaso")  # blender, hide, replace_brushes, end_of_world, box_brush, roof_shader
DG = recipe("br_durango")  # box_hull
PAKS = EP.PAKS

# the ground: cobbles and dust, on floor slabs (z -8 up) and raised terraces, steps and ramps
COBBLES, DUST = "sg_hrl/stone_ground1a_hrl", "sg_hrl/dirt_brown5_hrl"
COUNTS = {"ground": 75, "ground_faces": 134, "slabs": 30, "lost": 1, "candles": 2, "weathered_patches": 92,
          "patches": 397}
# the floor slabs carry the ground's shaders on their tops and close the map below; as unseen (trans) brushes
# they would seal nothing, so each keeps a structural caulk copy cut off at SEAL_TOP, under the seen ground
SEAL_TOP = -4

# blended copies (game shaders): the same stones dustier and browner (stone_ground1c paints 1a's stones), the
# same cracked earth yellower (dirt_brown4 is dirt_brown5's), by the vertex alpha of buildings.py's weather
# cells. 1.1's sg_hrl ground shaders double their lightmap (q3map_lightmapBrightness 2) because 1.1 drew it as a
# plain texture stage, which no engine scales by overbright; the copies' real lightmap stage Daemon scales, and
# with the doubling the sunlit dust and cobbles came out near white (br_elpaso's finding): the copies don't double
GROUNDS = {COBBLES: ("sg_stone/sgmaps_santacruz_cobbles", "sg_stone/stone_ground1a", "sg_stone/stone_ground1c"),
           DUST: ("sg_dirt/sgmaps_santacruz_dust", "sg_dirt/dirt_brown5", "sg_dirt/dirt_brown4")}

# weathered copies, darkened by the vertex alpha: (1.1 shader, copy, image, normal map or None, settings). None
# has a normal map: Daemon draws 1.1's own surfaces of these textures without the HD normal maps, and a copy with
# one looked unlike its neighbours (dirt_wall5d's bumps drew black smudges and bands across the roof terraces in
# the sun's light, where 1.1 shows plain pale plaster)
ROOF = {"min_up": 0.3}
# (plaster: faint broad stains; 0.25 with 50-unit octaves read as soot on the roof terraces)
WALL = {"cell": 48, "noise": [[400, 1.0], [160, 0.5]], "cover": 0.45, "strength": 0.15}
WEATHERED = [
    ("sg_stone/stone_roof2g", "sg_stone/sgmaps_santacruz_roof2g", "sg_stone/stone_Roof2g", None, ROOF),
    ("sg_wood2/wood_wood25d", "sg_wood2/sgmaps_santacruz_wood25d", "sg_wood2/wood_wood25d", None, ROOF),
    ("sg_wood2/wood_wood24", "sg_wood2/sgmaps_santacruz_wood24", "sg_wood2/wood_wood24", None, ROOF),
    ("sg_wood1/wood_gibwood", "sg_wood1/sgmaps_santacruz_gibwood", "sg_wood1/wood_gibwood", None, ROOF),
    ("sg_dirt/dirt_wall4b", "sg_dirt/sgmaps_santacruz_wall4b", "sg_dirt/dirt_wall4b", None, WALL),
    ("sg_dirt/dirt_wall5d", "sg_dirt/sgmaps_santacruz_wall5d", "sg_dirt/dirt_wall5d", None, WALL),
    ("sg_dirt/dirt_wall3", "sg_dirt/sgmaps_santacruz_wall3", "sg_dirt/dirt_wall3", None, WALL),
    ("sg_dirt/dirt_wall3b", "sg_dirt/sgmaps_santacruz_wall3b", "sg_dirt/dirt_wall3b", None, WALL),
]
# (all the ground's faces, the steps' and terraces' sides too: none keeps the doubling sg_hrl shader)
GROUND_NOISE = {"cell": 64, "noise": [[800, 1.0], [300, 0.6], [100, 0.3]], "cover": 0.45, "strength": 0.5}

BUILDINGS = {
    "bevel_min_edge": 16, "fast_occlusion": True, "position_seed": True,
    "not_occluders": ["common/weapclip", "common/nodraw", "common/ladder", "common/donotenter"],
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank (dm_fort's)
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117, "min_corner_face": 6},
    # every window and door is set in a plaster wall and paints its own frame: no trim
    "window": r"(?!)", "door": r"(?!)",
    "wall": r"(?!)", "not_wall": r"(?!)",
    "weather": {
        "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3,
        "shaders": {**{old: dict(cfg, shader=new) for old, new, _, _, cfg in WEATHERED},
                    **{old: dict(GROUND_NOISE, shader=new) for old, (new, _, _) in GROUNDS.items()}}},
    # crate1 paints a frame and a brace (dm_fort's measurements), crate3 a frame of wider posts and rails
    # (dm_newtown's)
    "crates": {"shaders": ["sg_wood1/wood_crate1", "sg_wood1/wood_crate3"],
               "layout": {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]],
                          "brace_width": 0.085, "depth": 0.04},
               "layouts": {"sg_wood1/wood_crate3": {"post": 0.164, "rail": 0.16, "depth": 0.04}}},
}

# 1.1's baked models that decompiling loses: the church's two candle flames. Left out: 1.1's own ground under its
# compile-made shader names, which lies on brush faces, and three triangles of dirt_mc1 on a ramp's side, which the
# side's model draws too (they z-fought with it)
LOST = {"drop": ["br_santacruz/EC937010866C14720AE7D03B4A609847", "br_santacruz/E7C386A6B078C295FB65A65D3D4DBFAB",
                 "sg_dirt/dirt_mc1"],
        "remap": {}, "full_names": True, "lights": ["sg_sfx/sgfire"]}

# the candles' light: 1.1's lightmaps show a warm glow on the altar's wall around each flame, but q3map2 lights
# nothing from a model's surfacelight shader any more, so each flame gets a light entity, soft (_deviance) so
# that the candle casts no hard shadow (dm_alamo_2's candles)
CANDLE = {"light": "3", "_color": "1 0.72 0.42", "_deviance": "4", "_samples": "8"}

# compile-only: 1.1 lit with luxels of 4 units (_lightmapscale 0.25 at q3map2's default sample size 16); the
# build's sample size is 8, so 0.5 keeps 1.1's 4 units (br_durango's)
LIGHTMAPSCALE = "0.5"


def ground_shader(new, base, second):
    """1.1's ground image with a second one blended in by the vertex alpha"""
    return f"""
textures/{new}
{{
	qer_editorimage textures/{base}.jpg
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


# the patches of a weathered shader (arches, their spandrels, parapets: buildings.py makes models of brushes only)
# take the darkening of the models' walls around them, in steps of PATCH_STEP: left on 1.1's shader they stood
# out as pale panels around every arched window and door (15 % lighter where the wall around is fully weathered)
PATCH_STEP = 0.025
PATCH_NEAR = 48  # units around a control point within which the models' vertices count, inverse-distance weighted


def patch_levels(cfg):
    """the darkening steps of a weathered shader's patch copies, as thousandths"""
    return [round(k * PATCH_STEP * 1000) for k in range(1, round(
        cfg.get("strength", BUILDINGS["weather"]["strength"]) / PATCH_STEP) + 1)]


def patch_shader(new, image, level):
    """a weathered copy for patches, which have no vertex alpha: the texture darkened by a constant"""
    f = f"{1 - level / 1000:.3f}"
    return f"""
textures/{new}_{level:03d}
{{
	qer_editorimage textures/{image}.jpg
	{{
		diffuseMap textures/{image}
	}}
	{{
		map $whiteimage
		blendFunc GL_ZERO GL_SRC_COLOR
		rgbGen const ( {f} {f} {f} )
	}}
}}
"""


GAME_SHADERS = "// tools/maps/br_santacruz/map.py: shaders of the rebuilt br_santacruz\n" + \
    "".join(ground_shader(*v) for v in GROUNDS.values()) + \
    "".join(EP.roof_shader(new, image, norm) for _, new, image, norm, _ in WEATHERED) + \
    "".join(patch_shader(new, image, k) for _, new, image, _, cfg in WEATHERED if "min_up" not in cfg
            for k in patch_levels(cfg))

# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {**{"textures/" + v[0]: "textures/" + k for k, v in GROUNDS.items()},
               **{"textures/" + new: "textures/" + old for old, new, _, _, _ in WEATHERED},
               **{f"textures/{new}_{k:03d}": "textures/" + old
                  for old, new, _, _, cfg in WEATHERED if "min_up" not in cfg for k in patch_levels(cfg)}}


def ground_brushes(brushes):
    return [b for b in brushes if {COBBLES, DUST} & set(b.shaders)]


def floor_seal(brush, num):
    """a caulk copy of a floor slab cut off at SEAL_TOP: its upward faces replaced by one plane there"""
    faces = iter(brush.faces)
    lines = []
    for line in brush.text.split("\n"):
        if line.strip().startswith("("):
            if next(faces)[0][2] > 0.05:
                continue
            line = line.replace(f" {line.split()[15]} ", " common/caulk ", 1)
        lines.append(line)
    z = SEAL_TOP
    lines.insert(lines.index("\t}"), f"\t\t( 0 0 {z} ) ( 0 1 {z} ) ( 1 0 {z} ) common/caulk 0 0 0 0.5 0.5 0 0 0")
    lines[0] = f"\t// brush {num}"
    return "\n".join(lines)


def ground_scale(text):
    """the ground's faces at 1.1's texture scale: 1.1's BSP draws them under compile-made shader names, so
    decompiling found no drawn surface for them and gave every face the default scale 0.25, half of what 1.1
    drew (cobbles 128 units a tile, dust 256: scale 0.5 in all but one of 1.1's surfaces)"""
    import re
    pat = re.compile(r" (" + "|".join(re.escape(s) for s in (COBBLES, DUST)) +
                     r") 0\.00000000 0\.00000000 0\.00000000 0\.25000000 0\.25000000 ")
    text, n = pat.subn(r" \1 0.00000000 0.00000000 0.00000000 0.50000000 0.50000000 ", text)
    assert n == COUNTS["ground_faces"], n
    return text


def base_edit(text):
    """the decompiled map with the ground at 1.1's texture scale, structural caulk copies of the floor slabs, a
    box of caulk around it all, 1.1's luxel size and the author's credit"""
    import numpy as np
    import mapfile
    text = ground_scale(text)
    brushes = mapfile.world_brushes(text)
    ground = ground_brushes(brushes)
    assert len(ground) == COUNTS["ground"], len(ground)
    slabs = [b for b in ground if b.verts().min(0)[2] < -7.9]
    assert len(slabs) == COUNTS["slabs"], len(slabs)
    seal = "".join(floor_seal(b, 95000 + k) for k, b in enumerate(slabs))
    # the houses' and the ground's brushes become unseen and trans (detail): a box of caulk around everything
    # keeps the map closed, flush with the outermost brushes (the sky box's walls)
    v = np.vstack([b.verts() for b in brushes if len(b.verts())])
    at = EP.end_of_world(text)
    text = text[:at] + seal + DG.box_hull(v.min(0), v.max(0), 16) + text[at:]
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    text = text.replace(old, f'"message" "{MESSAGE}"', 1)
    old = '"_lightmapscale" "0.25"'
    assert old in text
    return text.replace(old, f'"_lightmapscale" "{LIGHTMAPSCALE}"', 1)


def read_ply(path):
    """world positions and alpha (0..1) of a weathered model's vertices (write_ply stores x, z, -y)"""
    import numpy as np
    lines = path.read_text().splitlines()
    n = int(next(l for l in lines if l.startswith("element vertex")).split()[2])
    a = np.array([l.split() for l in lines[lines.index("end_header") + 1:][:n]], float)
    return np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1), a[:, 11] / 255


def patch_weather(text, out, bld):
    """the patches of the weathered shaders onto their copies darkened as the models' walls around them;
    returns the text and the number of patches per copy"""
    import re
    import numpy as np
    verts = {}
    for m in bld["models"]:
        if m["model"].endswith(".ply"):
            p, a = read_ply(out / m["model"])
            q, b = verts.get(m["shader"], (np.zeros((0, 3)), np.zeros(0)))
            verts[m["shader"]] = np.vstack([q, p]), np.concatenate([b, a])
    # (not the roofs' shaders: they weather only faces turned up, and their few patches stand upright)
    copy = {old.lower(): (new, cfg) for old, new, _, _, cfg in WEATHERED if "min_up" not in cfg}
    used = {}
    parts, at = [], 0
    for m in re.finditer(r"patchDef2\s*\{\s*(\S+)", text):
        if m.group(1).lower() not in copy:
            continue
        new, cfg = copy[m.group(1).lower()]
        end = text.index("}", m.end())
        # the control points (x y z s t), after the patch's size
        nums = np.array(re.findall(r"\(\s*(\S+) (\S+) (\S+) \S+ \S+\s*\)", text[m.end():end])[1:], float)
        p, a = verts[new]
        d = np.linalg.norm(nums[:, None, :] - p[None], axis=2)
        w = np.where(d < PATCH_NEAR, 1 / np.maximum(d, 4), 0)
        near = w.sum(1) > 0
        dark = (w[near] @ a / w[near].sum(1)).mean() if near.any() else 0
        levels = patch_levels(cfg)
        k = min(levels, key=lambda v: abs(v - dark * 1000)) if dark * 1000 >= levels[0] / 2 else 0
        if k:
            name = f"{new}_{k:03d}"
            parts += [text[at:m.start(1)], name]
            at = m.end(1)
            used[name] = used.get(name, 0) + 1
    return "".join(parts) + text[at:], used


def unshadowed_patches(text):
    """the worldspawn's patches moved into a func_group that casts no shadow (q3map2 merges it into the world):
    1.1 was lit without -patchshadows, so its palms, trees and arches cast none, and the sun lit the cantina
    street, the crate courtyard, the cemetery and the church floor through them; build.py lights with
    -patchshadows, under which they shaded all of those (traced through the BSP to plant_palm1/2,
    wood_treetropic and dirt_wall5d patches)"""
    import re
    end = EP.end_of_world(text)
    pat = re.compile(r"[ \t]*(?://[^\n]*\n[ \t]*)?\{\s*patchDef2\s*\{[^{}]*\}\s*\}\n?")
    found = list(pat.finditer(text, 0, end))
    assert len(found) == COUNTS["patches"], len(found)
    group = "".join(m.group(0) for m in found)
    for m in reversed(found):
        text = text[:m.start()] + text[m.end():]
    return text + '{\n"classname" "func_group"\n"_castshadows" "0"\n' + group + "}\n"


def models(work):
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_decompiled.map"
    EP.blender(work, "lostmodels", dict(LOST, bsp=str(work / f"orig/{NAME}.bsp"), map=str(src), out=str(out)))
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(src.read_text()))
    EP.blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=PAKS, fields=None))


def edit(text, work):
    import mapfile
    text = base_edit(text)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    bld = json.loads((out / "buildings.json").read_text())
    spans = {tuple(s) for s in bld["brushes"]}
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    hidden = {s: EP.hide(brushes[s].text, {x for x in brushes[s].shaders if not x.startswith("common/")})
              for s in spans}
    text = EP.replace_brushes(text, [], hidden)
    text, used = patch_weather(text, out, bld)
    assert sum(used.values()) == COUNTS["weathered_patches"], used
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it)
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / "sgmaps_santacruz.shader").write_text(GAME_SHADERS)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n\tsurfaceparm trans\n}}\n" for s in used))
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    ents = [dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}") for m in bld["models"]]
    lost = json.loads((out / "lostmodels.json").read_text())
    assert len(lost["models"]) == COUNTS["lost"], lost["report"]
    assert len(lost["lights"]) == COUNTS["candles"], lost["lights"]
    for m in lost["models"]:
        # 1.1 lit its triangle soups by vertex (the flames light nothing themselves: nolightmap), its planar model
        # surfaces with lightmaps
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}",
                         spawnflags="0" if m["soup"] else "4"))
    for x, y, z in lost["lights"]:
        ents.append(dict({"classname": "light", "origin": f"{x:g} {y:g} {z:g}"}, **CANDLE))
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    return unshadowed_patches(text)


def package(work, out):
    """the game shaders go into the package with the map"""
    (out / "scripts").mkdir(exist_ok=True)
    shutil.copy(work / "base/smokinguns/scripts/sgmaps_santacruz.shader", out / "scripts")
