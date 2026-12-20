"""dm_lago ("Lago - Map by Pardner"): the steps tools/maps/build.py runs for this map, and the recipe br_lago
shares (br_lago/map.py loads this file and changes only what differs).

A western town of wooden houses in a canyon: a ring of red rock cliffs around it, mine tunnels and a flooded
shaft under it. The ground is about 900 GenSurf prisms with 1.1's blend shaders pardner/sand_to_dirt (sand,
and dirt where alphaMod volumes paint it) and pardner/stone_to_sand* (sand into the cliffs' rock); the top of
it becomes a smoothed mesh per shader with 1.1's painting (blendground.py), the tunnels' floors stay brushes.
The cliffs (stone_rock5_phong brushes) become one smoothly lit model with a second, larger copy of the rock
blended in against the tiling (ground.py). The opaque brushwork of the houses becomes bevelled models with
trim boards around doors and windows and on corners, raised crate frames and weathered roofs. 1.1's baked
models (trees, horses, the gunsmith's guns, crate stacks, coaches), which decompiling loses, come back from
its BSP (lostmodels.py); the coaches' and wagons' flat wheels become modelled ones. 1.1's lanterns get the
lights its lightmaps show. Brushes a model replaces stay as unseen collision. The author stays credited in
the map's message.
"""
import json, os, shutil, subprocess, sys

import numpy as np
from pathlib import Path

NAME = "dm_lago"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
sys.path.insert(0, str(TOOLS))
import glass  # noqa: E402

BPY = os.environ.get("BPY_PYTHON", str(Path.home() / "tools/stunts_remaster/env/bin/python"))
SG11 = Path(os.environ.get("SG11", "/usr/games/smokinguns"))
PAKS = [str(SG11 / "smokinguns/sg_pak0.pk3"), str(SG11 / "smokinguns/included_fanpak0.pk3")]
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "Faster than you'll ever live to be. - Map by Pardner"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
# the counts edit() expects (br_lago/map.py has its own)
COUNTS = {"ground_removed": (900, 950), "rock": 470, "discs": 12, "wheels": 14, "lost_tris": (11100, 11250),
          "lanterns": 29, "torches": 12}

# the ground's blend shaders (1.1's own, kept: the _90/_180/_270 turn the rock with stage tcGen vectors) and
# their texture repeat (q3map_tcGen ivector)
GROUND = {"pardner/sand_to_dirt": 256, "pardner/stone_to_sand": 256, "pardner/stone_to_sand_90": 256,
          "pardner/stone_to_sand_180": 256, "pardner/stone_to_sand_270": 256}
BLENDGROUND = {
    "shaders": GROUND,
    "alpha": {"sg_alphamap/alpha_000": 0.0, "sg_alphamap/alpha_050": 0.5, "sg_alphamap/alpha_100": 1.0},
    # alphaMod volumes and the shaft's water don't hold the ground in place
    "ignore": r"^sg_alphamap/|^sg_water/",
    # limit: the most the seen ground lies off 1.1's, which stays the collision, where players walk
    "step": 16, "sigma": 64, "limit": 8, "limit_out": 32, "lock_blend": 96,
    # wavelength, amplitude on flat ground, on slopes (units)
    "noise": [[600, 2, 8], [240, 1, 4], [90, 0.5, 1.5]], "noise_out": 2.0,
    "edge_step": 48, "tris": 16000, "clip_edge_step": 64, "clip_tris": 4000,
}

# the cliffs: stone_rock5 as in 1.1, smoothly lit, with stone_rock5b (the same strata, other veins) in broad
# patches, so the repeat no longer reads as a pattern. Both keep 1.1's projection: at another scale the second
# rock doubled the seams between the brush faces.
ROCK = "sg_stone/stone_rock5_phong"
CLIFFS = "textures/sg_stone/sgmaps_lago_rock"
CLIFFS_CFG = {
    "name": "cliffs", "shaders": [ROCK], "all_faces": True, "cell": 64, "smooth": 75,
    "blend": {"noise": [[700, 1.0], [260, 0.6], [90, 0.25]], "bias": 0.1, "softness": 0.2},
}

# 1.1's baked models. The trees' leaves (plant_orange) are lightmapped two-sided quads: a copy with
# q3map_forceSunlight, so leaves facing away from the sun don't come out black. The bushes (triangle soups of
# the same leaves) came out blotched with black all the same: Daemon shades a lightmapped surface by its normal
# against the deluxe map's light direction (a vertex-lit one against the light grid's), so the leaves of a dense
# bush that face away were dark from either side. All leaves' normals point up instead (lit like the ground under
# them), and they cast no shadow on each other.
# The vines' back sides are made again from the brushes' fronts (q3map_backShader). The coaches' wheels are flat
# alpha quads of metal_cartwheel (its painted wheel fills 0.465 of the image around the centre): discs for
# wheels.py.
LEAVES = "sg_plant/sgmaps_lago_orange"
LOST = {
    "drop": ["sg_plant/plant_vine04_back", "sg_plant/plant_vine06_back"],
    "discs": {"sg_metal/metal_cartwheel": {"tex_centre": [0.5, 0.5], "tex_radius": 0.465}},
    "lights": ["sg_sfx/sgfire"], "full_names": True,
}
# vertex-lit 1.1 shaders of planar model surfaces: they stay vertex-lit (lightmapped, rgbGen vertex is black)
VERTEX_LIT = {"sg_sfx/wood1toplit"}

# joekari's painted wheel (12 spokes) as in dm_fort; layout measured on wood_wheel1_trans
WHEELS = {
    "brush_shader": "sg_metal/metal_cartwheel",
    "face_shader": "joekari_wood/sgmaps_wheel1", "edge_shader": "joekari_wood/sgmaps_wheel1_edge",
    "layout": {"rim": 0.81, "hub": 0.28, "nut": 0.1, "spoke_width": 0.09,
               "spokes": [12.0, 45.8, 74.2, 106.7, 131.75, 165.8, 192.25, 224.75, 253.2, 284.7, 312.2, 344.1],
               "tex_centre": [0.5011, 0.502], "tex_radius": 0.503},
    "width": 0.12, "segments": 40, "position_seed": True,
}

# 1.1's light. Its lightmaps never fall below (24 18 10), the worldspawn's _color at 24, where today's q3map2
# makes _minlight 15 into (15 11 6): the shade came out at 0.6 of 1.1's. And 1.1's lanterns (pardner/sgfire,
# flames without a light of their own) lit the walls and porches around them, 1.1's BSP keeps no light
# entities: a light at each lantern, soft (_deviance) so a lantern's frame casts no hard stripes.
MINLIGHT = 24
# ... and today's q3map2 truncates the worldspawn's _color (1 .75 .37) times 24 to (24 18 8): the floor's blue was
# 8 against 1.1's 10 (~/tmp/sgmaps/floor/floorstat.py). The same hue with blue .425 gives 1.1's (24 18 10).
OLD_COLOUR, COLOUR = "1.000000 0.751583 0.372335", "1 0.75 0.425"
# compile-only sky shader (dm_lago's silvercitysky; br_lago's sky is another, so this one is unused there): 1.1's
# shade is greyer than the relight's, its walls in the shade at (30 26 23) against (28 21 15) (lightcheck: N, E, W
# 0.41-0.51 of 1.1's light above the floor; ~/tmp/sgmaps/floor/grid.py: 128-unit cells of the town in the shade
# 0.66-0.74). A wide bluish fill from overhead, as dm_ghosttown's: relit with 12 and 18, 18 brought the shaded
# ground to 0.82 and the shaded walls to 0.70 (one fill round; the rest is open)
SKY_COMPILE = """textures/sg_sky/silvercitysky
{
	qer_editorimage env/redrocksky_ft.tga
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm sky
	q3map_sunExt 1 .52 .15 90 271 32 1 16
	q3map_sunExt .25 .55 1 18 0 90 85 64
	q3map_lightmapFilterRadius 0 8
	q3map_skylight 100 5
	skyparms env/redrocksky - -
}
"""
LANTERN = "pardner/sgfire"
LIGHT = {"light": "45", "_color": "1 0.85 0.62", "_deviance": "4", "_samples": "8"}
# the mine's torches (sg_sfx/sgfire on 1.1's baked models) lit the tunnels orange; today's q3map2 takes no
# surface light from a misc_model's surfaces: a light at each (lostmodels.py's "lights")
TORCH = {"light": "70", "_color": "1 0.56 0.26", "_deviance": "4", "_samples": "8"}

ROOFS = {"sg_wood1/wood_roof1g": "sg_wood1/wood_Roof1g", "sg_wood1/wood_roof1e": "sg_wood1/wood_Roof1e"}
WEATHERED = {k: "sg_wood1/sgmaps_lago_" + k.split("_")[-1] for k in ROOFS}

BUILDINGS = {
    "bevel_min_edge": 24, "fast_occlusion": True, "position_seed": True,
    # brushes that stay brushes: the cliffs (a model of their own), the tunnels' dirt, the hay, the sand
    "skip_shaders": [ROCK, "sg_stone/stone_rock5", "sg_dirt/dirt_brown1", "sg_sand/sand_elpaso3",
                     "sg_grass/grass_drygrass2b", *GROUND],
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117},
    "window": r"window", "door": r"door",
    # the houses' plank walls (br_lago paints some of them red: pardner/<name>_red)
    "wall": r"^(sg_wood2|pardner)/wood_(planks1b|planks1c|planks2|planks5c|wood3b|wood21)(_red)?$",
    "not_wall": r"crate|door|window|roof",
    "weather": {"shaders": WEATHERED, "min_up": 0.3,
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3},
    # crate1b and 1c paint a frame and a brace (dm_fort's measurements), crate3b a frame of wider posts and
    # rails (dm_newtown's); crate2, crateb and cratec are plain planks
    "crates": {"shaders": ["sg_wood1/wood_crate1b", "sg_wood1/wood_crate1c", "sg_wood1/wood_crate3b"],
               "layout": {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]],
                          "brace_width": 0.085, "depth": 0.04},
               "layouts": {"sg_wood1/wood_crate3b": {"post": 0.164, "rail": 0.16, "depth": 0.04}}},
}


def weathered_shader(name, image):
    """the roof, darkened by the vertex alpha of the weathered patches (Daemon ignores alphaGen vertex next to
    rgbGen const, so no tinted copy)"""
    return f"""
textures/{name}
{{
	qer_editorimage textures/{image}.jpg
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


# The window glass: glass.py's copy of the global glass_factory, compiled without q3map2's default backsplash
# (5% of the glass's surface light, 23 units off it), which lit the glass to twice the wall around it (the west
# hut's window 36 against the wall's 21); in 1.1's lightmaps the glass is as bright as its wall (median 1.00,
# /home/sk/tmp/sgmaps/glass/v4/glasswall.py). pardner/glass_factory (the hut west of the bank, four windows, and
# the saloon's upper window) is opaque in 1.1: the glass image times the lightmap, painted on solid blocks with no
# room behind. As see-through glass it showed the block's own lit wall through the panes; the painted copy draws
# black where the glass shows what lies behind, the reflection and the glass image as the other windows.
PAINTED = "sg_glass/sgmaps_lago_painted_glass"
# compile-only surface light of the window glass (glass.py's copies, 300): dm_lago's rooms behind it read 0.45 of
# 1.1's light above the floor around 1.1's glass_factory (~/tmp/sgmaps/floor/winprobe.py; today's q3map2 gives
# area lights less); 570 brings them to 0.65 (24.5 against 27.9), no 128-unit cell lifted past 1.15 of its light,
# the facings unchanged (0.83-0.93). br_lago keeps 300 (br_lago/map.py): it lifted only 10 cells there, to 1.2
GLASS_LIGHT = {"textures/sg_glass/sgmaps_lago_glass": 570, "textures/sg_glass/sgmaps_lago_painted_glass": 570}
GAME_SHADERS = f"""// tools/maps/dm_lago/map.py: shaders of the rebuilt dm_lago and br_lago
{CLIFFS}
{{
	qer_editorimage textures/sg_stone/stone_rock5.jpg
	surfaceparm dust
	q3map_shadeAngle 75
	{{
		diffuseMap textures/sg_stone/stone_rock5
	}}
	{{
		diffuseMap textures/sg_stone/stone_rock5b
		blendFunc blend
		alphaGen vertex
	}}
}}

textures/{LEAVES}
{{
	qer_editorimage textures/sg_plant/plant_orange.tga
	surfaceparm trans
	surfaceparm alphashadow
	surfaceparm nonsolid
	surfaceparm nomarks
	cull none
	q3map_forceSunlight
	{{
		diffuseMap textures/sg_plant/plant_orange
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
""" + "".join(weathered_shader(WEATHERED[k], ROOFS[k]) for k in ROOFS) + glass.shader(NAME, backsplash="0 0") + \
    glass.shader(NAME, PAINTED, backsplash="0 0", painted=True)

# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {CLIFFS: "textures/" + ROCK, "textures/" + LEAVES: "textures/sg_plant/plant_orange",
               **{"textures/" + v: "textures/" + k for k, v in WEATHERED.items()}, **glass.tex_alias(NAME),
               "textures/" + PAINTED: "textures/pardner/glass_factory"}



def compile_shaders(text):
    """the work copy of the game shaders, with GLASS_LIGHT's surface lights (compile-only: the packaged file keeps
    glass.py's values). q3map2 reads a scripts dir in readdir order and keeps a shader's first definition, so an aa_
    copy does not reliably win over this file"""
    import re
    for name, v in GLASS_LIGHT.items():
        text, n = re.subn(r"(^" + re.escape(name) + r"\s*\{[^}]*?q3map_surfacelight\s+)[\d.]+", rf"\g<1>{v}", text,
                          count=1, flags=re.M | re.I)
        assert n == 1, name
    return text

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


def seal(brush, depth=40):
    """a replaced ground brush as caulk with its top faces lowered by depth (at most to 2 units above its
    bottom), under the new ground: hidden ground brushes are trans, so detail, and no longer seal the map;
    the new ground sinks 32 units at most"""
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


def base_edit(text, work):
    """the decompiled map with the replaced ground unseen (plus caulk copies under the new ground, which seal
    the map), the cliffs unseen (a model shows them) and what stood on the old ground sunk into the new"""
    import mapfile
    from terrain import sink_grounded
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    g = json.loads((out / "blendground.json").read_text())
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    remove = [tuple(s) for s in g["remove"]]
    tops = [tuple(s) for s in g["hide_tops"]]
    assert set(remove) | set(tops) <= set(brushes), "blendground.json was made from another map text"
    lo, hi = COUNTS["ground_removed"]
    assert lo < len(remove) < hi and len(tops) < 60, (len(remove), len(tops))
    rock = [s for s, b in brushes.items() if ROCK in b.shaders]
    assert len(rock) == COUNTS["rock"], len(rock)
    # the wheels: 1.1's brush discs go (non-solid; wheels.py's models show them), their rims stay solid and
    # unseen. wheels_src.map is the decompiled map with the coaches' discs appended, so its world brushes'
    # spans are this text's
    wheels = json.loads((out / "wheels.json").read_text())
    discs = [tuple(s) for s in wheels["brushes"] if tuple(s) in brushes]
    rims = [tuple(s) for s in wheels["rims"] if tuple(s) in brushes]
    hidden = {s: hide(brushes[s].text, {x for x in brushes[s].shaders if not x.startswith("common/")})
              for s in rims}
    for s in tops:
        b, k = brushes[s], -1

        def one(m):
            nonlocal k
            k += 1
            n = b.faces[k][0]
            return m.group(0).replace(f" {m.group(10)} ", f" {HIDDEN}{m.group(10)} ", 1) \
                if m.group(10) in GROUND and n[2] > 0.05 else m.group(0)
        hidden[s] = mapfile.FACE.sub(one, b.text)
    # every brush, the entities' too (doors, func_breakable crates)
    every = [mapfile.Brush(m.group(0), (m.start(), m.end())) for m in mapfile.BRUSH.finditer(text)]
    skip = set(remove) | set(tops) | set(discs) | set(rims)
    fields = dict(np.load(out / "terrain_fields.npz"))
    # C is NaN where no ground was replaced and under walls; sink_grounded's "> tol" test is false for NaN
    fields["C"] = np.nan_to_num(fields["C"], nan=-1e9)
    sunk = sink_grounded([b for b in every if b.span not in skip], fields)
    print("sunk into the ground:", len(sunk))
    hidden.update(sunk)
    for s in rock:  # ground.py's model shows them
        hidden[s] = hide(hidden.get(s, brushes[s].text), [ROCK])
    # the replaced ground brushes stay as 1.1's collision, all faces unseen (trans: the new ground lies in and
    # over them), each with a sealing caulk copy under the new ground
    seals = {s: seal(brushes[s]) for s in remove}
    print("ground brushes kept as sealing caulk under the new ground:", sum(1 for t in seals.values() if t))
    for s in remove:
        b = brushes[s]
        top = next(sh for n, _, sh in b.faces if sh in GROUND and n[2] > 0.05)
        kept = mapfile.FACE.sub(lambda m: m.group(0).replace(f" {m.group(10)} ", f" {HIDDEN}{top} ", 1), b.text)
        hidden[s] = kept + ("\n" + seals[s] if seals[s] else "")
    text = replace_brushes(text, discs, hidden)
    print("wheel discs removed:", len(discs), "rims hidden:", len(rims))
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    return text.replace(old, f'"message" "{MESSAGE}"', 1)


def tunnel_fields(text, out):
    """terrain_fields.npz for buildings.py with the ground taken away over the mine tunnels (brushes, not
    ground or volumes, that lie 8 units or more below the ground): it drops faces that face down below the
    ground, which there are the tunnels' ceilings and beams"""
    import mapfile
    from scipy import ndimage
    F = dict(np.load(out / "terrain_fields.npz"))
    X, Y, H = F["X"], F["Y"], F["H"]
    tools = {"common/clip", "common/caulk", "common/nodraw", "common/weapclip", "common/botclip"}
    under = np.zeros(H.shape, bool)
    for m in mapfile.BRUSH.finditer(text):
        b = mapfile.Brush(m.group(0), None)
        v = b.verts()
        if not len(v) or set(b.shaders) <= tools or \
                any(s in GROUND or s.startswith("sg_alphamap/") for s in b.shaders):
            continue
        i0, i1 = np.searchsorted(X[0], [v[:, 0].min(), v[:, 0].max()])
        j0, j1 = np.searchsorted(Y[:, 0], [v[:, 1].min(), v[:, 1].max()])
        cells = H[j0:j1 + 1, i0:i1 + 1]
        if cells.size and np.isfinite(cells).any() and v[:, 2].max() < np.nanmin(cells) - 8:
            under[j0:j1 + 1, i0:i1 + 1] = True
    under = ndimage.binary_dilation(ndimage.binary_closing(under, iterations=2), iterations=2)
    F["H"] = np.where(under, -1e5, H)
    np.savez(out / "tunnel_fields.npz", **F)
    print("tunnels: ground taken away over", int(under.sum()), "cells")


def discs_map(text, out):
    """the decompiled map with lostmodels.py's wheel discs (the coaches' quads) added to its world: wheels.py
    finds all discs and the brush rims around them in one map"""
    extra = (out / "lost_discs.map").read_text()
    body = extra[extra.index("\t// brush"):extra.rindex("}")] if "// brush" in extra else ""
    at = end_of_world(text)
    path = out / "wheels_src.map"
    path.write_text(text[:at] + body + text[at:])
    return path


def leaves_up(out):
    """the leaves' normals (lostmodels.py's plant_orange models) straight up; OBJ is y-up"""
    for m in json.loads((out / "lostmodels.json").read_text())["models"]:
        if m["shader"] == "sg_plant/plant_orange":
            f = out / m["model"]
            f.write_text("".join("vn 0.0000 1.0000 0.0000\n" if l.startswith("vn ") else l
                                 for l in f.read_text().splitlines(True)))


def models(work):
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_decompiled.map"
    blender(work, "blendground", dict(BLENDGROUND, map=str(src), out=str(out)))
    blender(work, "lostmodels", dict(LOST, bsp=str(work / f"orig/{NAME}.bsp"), map=str(src), out=str(out)))
    leaves_up(out)
    blender(work, "ground", dict(CLIFFS_CFG, map=str(src), out=str(out), paks=PAKS), "cliffs")
    blender(work, "wheels", dict(WHEELS, map=str(discs_map(src.read_text(), out)), out=str(out)))
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(src.read_text(), work))
    tunnel_fields(src.read_text(), out)
    blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=PAKS,
                                    fields=str(out / "tunnel_fields.npz")))


def lanterns(text):
    """1.1's lanterns: the centres of the pardner/sgfire flames (world and entity brushes), within 24 units
    merged"""
    import mapfile
    pts = []
    for m in mapfile.BRUSH.finditer(text):
        b = mapfile.Brush(m.group(0), None)
        if LANTERN in b.shaders and len(b.verts()):
            p = b.verts().mean(0)
            if all(np.linalg.norm(p - q) > 24 for q in pts):
                pts.append(p)
    return pts


def edit(text, work):
    import mapfile
    lights = lanterns(text)
    assert len(lights) == COUNTS["lanterns"], len(lights)
    text = base_edit(text, work)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    bld = json.loads((out / "buildings.json").read_text())
    wheels = json.loads((out / "wheels.json").read_text())
    assert wheels["report"]["wheels"] == COUNTS["wheels"], wheels["report"]
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    spans = {tuple(s) for s in bld["brushes"]}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    hidden = {s: hide(brushes[s].text, {x for x in brushes[s].shaders if not x.startswith("common/")})
              for s in spans}
    text = replace_brushes(text, [], hidden)
    old = f'"_minlight" "15"'
    assert old in text
    text = text.replace(old, f'"_minlight" "{MINLIGHT}"', 1)
    old = f'"_color" "{OLD_COLOUR}"'
    assert text.split("// brush 0", 1)[0].count(old) == 1
    text = text.replace(old, f'"_color" "{COLOUR}"', 1)
    # compile-only shaders of the hidden brushes: solid and unseen. The ground brushes are trans (the new
    # ground lies in and over them; their caulk copies seal the map); the rest stay structural and opaque
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / "sgmaps_lago.shader").write_text(compile_shaders(GAME_SHADERS))
    (scripts / "aa_lago_sky.shader").write_text(SKY_COMPILE)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n"
        + ("\tsurfaceparm trans\n" if s[len(HIDDEN):] in GROUND else "") + "}\n" for s in used))
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    ground = json.loads((out / "blendground.json").read_text())
    ents = [dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}", _receiveshadows="1")
            for m in ground["models"]]
    ents.append(dict(lit, model=f"{path}/cliffs.ply", _remap=f"*;{CLIFFS}", _receiveshadows="1"))
    lost = json.loads((out / "lostmodels.json").read_text())
    lo, hi = COUNTS["lost_tris"]
    assert lo < lost["report"]["tris_total"] < hi and lost["report"]["discs"] == COUNTS["discs"], lost["report"]
    for m in lost["models"]:
        leaves = m["shader"] == "sg_plant/plant_orange"
        name = LEAVES if leaves else m["shader"]
        sh = name if name.startswith(("textures/", "models/")) else "textures/" + name
        # 1.1 lit its triangle soups by vertex, its planar model surfaces with lightmaps
        vertex = (m["soup"] and not leaves) or m["shader"] in VERTEX_LIT
        if leaves:
            ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;{sh}", _castshadows="0"))
            continue
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;{sh}", spawnflags="0" if vertex else "4"))
    for m in bld["models"] + wheels["models"]:
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}"))
    for x, y, z in lights:
        ents.append(dict({"classname": "light", "origin": f"{x:.0f} {y:.0f} {z:.0f}"}, **LIGHT))
    assert len(lost["lights"]) == COUNTS["torches"], lost["lights"]
    for x, y, z in lost["lights"]:
        ents.append(dict({"classname": "light", "origin": f"{x:.0f} {y:.0f} {z:.0f}"}, **TORCH))
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    return glass.swap(text, NAME).replace(" pardner/glass_factory ", f" {PAINTED} ")


def package(work, out):
    """the game shaders go into the package with the map (the same file for dm_lago and br_lago); the deluxe
    maps are mended by build.py's light stage (deluxefix.py, first written here)"""
    (out / "scripts").mkdir(exist_ok=True)
    # from the recipe, not copied from the edit stage's compile copy: a change to the game shaders alone
    # (glass.py's window glass) then needs only `build.py --from package`
    (out / "scripts" / "sgmaps_lago.shader").write_text(GAME_SHADERS)
