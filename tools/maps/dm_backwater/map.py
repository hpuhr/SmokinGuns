"""dm_backwater ("Backwater - By Breli"): the steps tools/maps/build.py runs for this map.

A town above a river gorge between rock cliffs. The ground is about 1,200 hand-made brushes whose tops
carry four of 1.1's terrain blend shaders (two textures mixed by a vertex alpha from alphaMod volumes); the
topmost become one smoothed mesh per shader with the same blend (blendground.py); the brushes stay, unseen,
as the collision. The cliffs (sg_stone/stone_mc2) stay brushes. The wooden houses, the stone church, the
bridges and the train become bevelled models with trim; the shingle roofs get weathered patches. 1.1's
baked models (trees, bushes, wagons, piles of crates), which decompiling loses, come back from its BSP
(lostmodels.py), and the wagons' flat wheels become modelled ones. Brushes a model replaces stay as unseen
collision. The original author stays credited in the map's message.
"""
import json, os, shutil, subprocess

import numpy as np
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
BPY = os.environ.get("BPY_PYTHON", str(Path.home() / "tools/stunts_remaster/env/bin/python"))
SG11 = Path(os.environ.get("SG11", "/usr/games/smokinguns"))
NAME = "dm_backwater"
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
MESSAGE = "Backwater - By Breli, remastered by hpuhr"
# br_backwater's BSP is byte for byte this one's
ALIASES = ["br_backwater"]

# the ground's blend shaders (1.1's own, kept) and their texture repeat (q3map_tcGen ivector)
GROUND = {"sg_blend/sand_ter_grass001_dirt001_blend": 128, "sg_blend/sand_ter_grass001_sand006_blend": 128,
          "sg_blend/sand_ter_stone001_sand002_blend": 128, "sg_blend/grass_dirt": 256}
BLENDGROUND = {
    "shaders": GROUND,
    "alpha": {f"sg_alphamap/alpha_{v:03d}": v / 100 for v in (0, 25, 50, 75, 85, 100)},
    # alphaMod volumes and the river's water don't hold the ground in place
    "ignore": r"^sg_alphamap/|^sg_water/",
    # limit: the most the seen ground lies off 1.1's, which stays the collision, where players walk
    "step": 16, "sigma": 64, "limit": 8, "limit_out": 40, "lock_blend": 96,
    # wavelength, amplitude on flat ground, on slopes (units)
    "noise": [[600, 2, 10], [240, 1, 5], [90, 0.5, 2]], "noise_out": 2.0,
    "edge_step": 48, "tris": 16000, "clip_edge_step": 64, "clip_tris": 6000,
    # ground under other ground stays brushes: the mesh's one x, y triangulation drew only the upper level
    # where two overlap and lost the lower floor beside the ledges (holes; groundholes.py)
    "keep_under_ground": True,
}

# 1.1's baked models. The pine branches are vertex-lit (black on a misc_model) with a darker copy as
# their back side: one lightmapped two-sided copy instead. The wagons' wheels are flat alpha quads of
# metal_cartwheel (its painted wheel fills 0.465 of the image around the centre): discs for wheels.py.
LOST = {
    "drop": ["sg_plant/plant_pinebranch_back_nowind"],
    "remap": {"sg_plant/plant_pinebranch_nowind": "sg_plant/sgmaps_pinebranch"},
    "discs": {"sg_metal/metal_cartwheel": {"tex_centre": [0.5, 0.5], "tex_radius": 0.465}},
}
# no lights at the candles and the camp fire (sg_sfx/sgfire): 1.1's lightmaps show none, only the flames'
# glow, and lights there lit the church and the houses orange and twice as bright inside. The two torches in
# the tunnel under the yard (sgfire on 1.1's baked models, which today's q3map2 takes no light from) did light
# it: the stone 16-64 units from the flame 84 and 42 in 1.1's lightmaps (floor 16), the build 18 and 17.
# A point light in each flame, 1.1's yellow (its excess there: green 0.81 of red, no blue); light 70 gave
# 0.66 of 1.1's excess at 32-64 units, 40 gave 0.43 (~/tmp/sgmaps/lights_audit/bw, ring.py)
# the fireplace's flames (sfx/flame1, two crossed brushes at 2652..2724 -254..-222 -128..-74): 1.1 drew them and they
# blocked players, but lit nothing (1.1's compiler lightmapped their faces and never read sfx.shader's
# q3map_surfacelight 7500: the fireplace at 1.1's floor, 16). Relit, they took the contents of a common/nodraw
# side (players walked through the fire) and the full 7500 lit the fireplace to 250 (115 at 32-64 units), so
# bright that the additive flames were lost in it (at 250 still 84 within 32 units, the flames faint against it).
# The nodraw sides become unseen flame1 (solid, as in 1.1), and a compile-only copy of flame1 emits FLAME_LIGHT,
# dm_mine's glow (tools/maps/dm_mine/map.py)
FLAME = "sfx/flame1"
FLAME_LIGHT = 100


def flame_compile():
    """1.1's flame1 (sfx.shader) with FLAME_LIGHT, read only by q3map2"""
    import re, zipfile
    text = zipfile.ZipFile(SG11 / "smokinguns/sg_pak0.pk3").read("scripts/sfx.shader").decode("latin1").replace("\r", "")
    m = re.search(r"(?m)^textures/sfx/flame1[ \t]*\n\{.*?\n\}", text, re.S)
    body, n = re.subn(r"q3map_surfacelight\s+7500", f"q3map_surfacelight {FLAME_LIGHT:g}", m.group(0))
    assert n == 1
    return body + "\n"


TORCHES = [(838, -410, -130), (522, -502, -130)]
TORCH = {"light": "110", "_color": "1 0.84 0.1"}

# joekari's painted wheel (12 spokes) as in dm_fort; layout measured on wood_wheel1_trans
WHEELS = {
    "brush_shader": "sg_metal/metal_cartwheel",
    "face_shader": "joekari_wood/sgmaps_wheel1", "edge_shader": "joekari_wood/sgmaps_wheel1_edge",
    "layout": {"rim": 0.81, "hub": 0.28, "nut": 0.1, "spoke_width": 0.09,
               "spokes": [12.0, 45.8, 74.2, 106.7, 131.75, 165.8, 192.25, 224.75, 253.2, 284.7, 312.2, 344.1],
               "tex_centre": [0.5011, 0.502], "tex_radius": 0.503},
    "width": 0.12, "segments": 40,
}

# roofs: weathered copies of their shaders
WEATHERED = {f"sg_wood3/wood_{c}": (f"sg_wood3/sgmaps_{c}", f"sg_wood3/wood_{c}", f"sg_wood3/wood_{c}_norm")
             for c in ("roof001", "roof002")}

BUILDINGS = {
    "bevel_min_edge": 24,
    # brushes that stay brushes: the cliffs (faceted rock), ropes, ground textures, black and white fills
    "skip_shaders": ["sg_stone/stone_mc2", "sg_cloth/cloth_rope001", "sg_stone/stone_dirt1b",
                     "sg_grass/grass_drygrass2b", "sg_grass/grass_grass2", "sg_sand/sand_sand005",
                     "sg_dirt/dirt_Coal1", "sg_sfx/Black", "sg_sfx/White"],
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117},
    "window": r"window", "door": r"door",
    # the houses' plank walls (wood_wood001-005); not the beams, floors and furniture
    "wall": r"^sg_wood3/wood_wood00", "not_wall": r"crate|door|window|roof",
    "weather": {"shaders": {k: v[0] for k, v in WEATHERED.items()}, "min_up": 0.3,
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3},
    # crate1 paints a frame and a brace as in dm_fort (the other crates are plain planks or an X)
    "crates": {"shaders": ["sg_wood1/wood_crate1"],
               "layout": {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]],
                          "brace_width": 0.085, "depth": 0.04}},
}


def weathered_shader(name, image, norm):
    """the texture, darkened by the vertex alpha of the weathered patches"""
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


GAME_SHADERS = f"""// tools/maps/{NAME}/map.py: shaders of the rebuilt {NAME}
textures/sg_plant/sgmaps_pinebranch
{{
	qer_editorimage textures/sg_plant/plant_pinebranch.tga
	surfaceparm trans
	surfaceparm alphashadow
	surfaceparm nonsolid
	surfaceparm nomarks
	cull none
	q3map_forceSunlight
	{{
		diffuseMap textures/sg_plant/plant_pinebranch
		normalMap textures/sg_plant/plant_pinebranch_norm
		alphaFunc GE128
	}}
}}

textures/joekari_wood/sgmaps_wheel1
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

textures/joekari_wood/sgmaps_wheel1_edge
{{
	qer_editorimage textures/joekari_wood/wood_wheel1_edge.jpg
	surfaceparm nonsolid
	cull none
	{{
		diffuseMap textures/joekari_wood/wood_wheel1_edge
	}}
}}
""" + "".join(weathered_shader(*v) for v in WEATHERED.values())

# shaders of new surfaces that take another shader's line in maps/dm_backwater.tex (material, colour)
TEX_ALIASES = {"textures/sg_plant/sgmaps_pinebranch": "textures/sg_plant/plant_pinebranch_nowind",
               **{"textures/" + v[0]: "textures/" + k for k, v in WEATHERED.items()}}
# 1.1's window glass draws milky white in Daemon with relit lightmaps: a copy (glass.py), swapped in
# at the end of edit(), after buildings.py has taken the glass as see-through
import glass  # noqa: E402 (tools/maps is on sys.path)
GAME_SHADERS += glass.shader(NAME)
TEX_ALIASES.update(glass.tex_alias(NAME))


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


def seal(brush, depth=48):
    """a replaced ground brush as caulk with its top faces lowered by depth (at most to 2 units above its
    bottom), under the new ground: the ground brushes closed the map off below (a cellar leaked without
    them), and the lowered tops stay under the new ground, which sinks 40 units at most"""
    import mapfile
    tops = {i for i, (n, _, sh) in enumerate(brush.faces) if sh in GROUND and n[2] > 0.05}
    v = brush.verts()
    top_z = min(brush.face_verts(i)[:, 2].min() for i in tops)
    rest = [brush.face_verts(i) for i in range(len(brush.faces)) if i not in tops and brush.faces[i][0][2] < -0.05]
    bottom = max(f[:, 2].max() for f in rest) if rest else v[:, 2].min()
    d = min(depth, top_z - bottom - 2)
    if d < 4:
        return None
    k = -1

    def sub(m):
        nonlocal k
        k += 1
        g = [float(x) for x in m.groups()[:9]]
        if k in tops:
            g = [x - d if q % 3 == 2 else x for q, x in enumerate(g)]
        pts = " ".join(f"( {g[3 * q]:g} {g[3 * q + 1]:g} {g[3 * q + 2]:g} )" for q in range(3))
        return f"{pts} common/caulk" + m.group(0)[m.end(10) - m.start(0):]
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


def base_edit(text, work):
    """the decompiled map with the replaced ground unseen, and what stood on the old ground sunk into the
    new one"""
    import mapfile
    from terrain import sink_grounded
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    g = json.loads((out / "blendground.json").read_text())
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    remove = [tuple(s) for s in g["remove"]]
    tops = [tuple(s) for s in g["hide_tops"]]
    assert set(remove) | set(tops) <= set(brushes), "blendground.json was made from another map text"
    assert 1050 < len(remove) < 1200 and len(tops) < 100, (len(remove), len(tops))
    hidden = {s: hide_faces(brushes[s], {i for i, (n, _, sh) in enumerate(brushes[s].faces)
                                         if sh in GROUND and n[2] > 0.05}) for s in tops}
    # every brush, the entities' too (func_breakable crates)
    every = [mapfile.Brush(m.group(0), (m.start(), m.end())) for m in mapfile.BRUSH.finditer(text)]
    skip = set(remove) | set(tops)
    fields = dict(np.load(out / "terrain_fields.npz"))
    # C is NaN where no ground was replaced and under walls; sink_grounded's "> tol" test is false for NaN, so
    # it would lower every brush there (it lowered 2,189, window frames into wedges)
    fields["C"] = np.nan_to_num(fields["C"], nan=-1e9)
    sunk = sink_grounded([b for b in every if b.span not in skip], fields)
    print("sunk into the ground:", len(sunk))
    hidden.update(sunk)
    # the replaced ground brushes stay as they were for collision, all faces unseen (trans: the new ground
    # lies in and over them), each with a sealing caulk copy under the new ground. A collision mesh of the
    # new ground instead made the bots' AAS four times 1.1's areas, past mbspc's reachability limit.
    seals = {s: seal(brushes[s]) for s in remove}
    print("ground brushes kept as sealing caulk under the new ground:", sum(1 for t in seals.values() if t))
    for s in remove:
        b = brushes[s]
        top = next(sh for n, _, sh in b.faces if sh in GROUND and n[2] > 0.05)
        kept = mapfile.FACE.sub(lambda m: m.group(0).replace(f" {m.group(10)} ", f" {HIDDEN}{top} ", 1), b.text)
        hidden[s] = kept + ("\n" + seals[s] if seals[s] else "")
    text = replace_brushes(text, [], hidden)
    old = '"message" "Backwater - By Breli"'
    assert old in text
    return text.replace(old, f'"message" "{MESSAGE}"', 1)


def models(work):
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_decompiled.map"
    blender(work, "blendground", dict(BLENDGROUND, map=str(src), out=str(out)))
    blender(work, "lostmodels", dict(LOST, bsp=str(work / f"orig/{NAME}.bsp"), map=str(src), out=str(out)))
    blender(work, "wheels", dict(WHEELS, map=str(out / "lost_discs.map"), out=str(out)))
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(src.read_text(), work))
    paks = [str(SG11 / "smokinguns/sg_pak0.pk3"), str(SG11 / "smokinguns/included_fanpak0.pk3")]
    blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=paks,
                                    fields=str(out / "terrain_fields.npz")))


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
    # the fireplace's flames: unseen flame1 for their nodraw sides (q3map2 takes a brush's contents from its
    # first side), solid as in 1.1
    flames = [b for b in mapfile.world_brushes(text) if FLAME in b.shaders]
    assert len(flames) == 2, len(flames)
    text = replace_brushes(text, [], {b.span: b.text.replace(" common/nodraw ", f" {HIDDEN}{FLAME} ")
                                      for b in flames})
    # compile-only shaders of the hidden brushes: solid and unseen. Trans (light passes, the model casts the
    # shadow) makes q3map2 take a brush as detail, which no longer seals the map: the cellar leaked through
    # its converted floor. So the buildings' brushes stay structural and opaque, as in 1.1; their bevels,
    # inside the brush, take their light where q3map2 nudges a sample in solid to (a corner, out along the
    # normal). The ground brushes stay trans: the new ground lies in and over them.
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / f"sgmaps_{NAME}.shader").write_text(GAME_SHADERS)
    (scripts / f"aa_{NAME}_flame.shader").write_text(flame_compile())
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n"
        + ("\tsurfaceparm trans\n" if s[len(HIDDEN):] in GROUND or s[len(HIDDEN):] == FLAME else "") + "}\n"
        for s in used))
    path = f"models/sgmaps/{NAME}"
    ground = json.loads((out / "blendground.json").read_text())
    ents = [{"classname": "misc_model", "origin": "0 0 0", "model": f"{path}/{m['model']}",
             "_remap": f"*;textures/{m['shader']}", "spawnflags": "4", "_castshadows": "1",
             "_receiveshadows": "1"} for m in ground["models"]]
    lost = json.loads((out / "lostmodels.json").read_text())
    assert 9000 < lost["report"]["tris_total"] < 10000 and lost["report"]["discs"] == 12, lost["report"]
    for m in lost["models"]:
        # 1.1 lit its triangle soups by vertex, its planar model surfaces with lightmaps
        ents.append({"classname": "misc_model", "origin": "0 0 0", "model": f"{path}/{m['model']}",
                     "_remap": f"*;textures/{m['shader']}", "spawnflags": "0" if m["soup"] else "4",
                     "_castshadows": "1"})
    wheels = json.loads((out / "wheels.json").read_text())
    assert wheels["report"]["wheels"] == 12, wheels["report"]
    for m in bld["models"] + wheels["models"]:
        ents.append({"classname": "misc_model", "origin": "0 0 0", "model": f"{path}/{m['model']}",
                     "_remap": f"*;textures/{m['shader']}", "spawnflags": "4", "_castshadows": "1"})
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
