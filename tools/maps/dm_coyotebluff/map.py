"""dm_coyotebluff ("Coyote Bluff - by ReD NeCKersoN"): the steps tools/maps/build.py runs for this map, and the
recipe br_coyotebluff shares (br_coyotebluff/map.py loads this file and changes only what differs).

A mining camp at sunset in a bowl of brown rock bluffs, with mine tunnels through the bluffs, a canyon with
a dry river bed and rail tracks. The ground is about 460 hand-made brushes whose tops carry 1.1's dirt
(sg_dirt/dirt_mc1) and two blend shaders over it (grass and grey stone where alphaMod volumes set the vertex
alpha); the topmost become one smoothed mesh per shader with 1.1's blend (blendground.py); the brushes stay,
unseen, as the collision. The bluffs (2,200 brushes of sg_stone/stone_mc1) and the grey boulders (stone_mc2)
become models on the old faces, lit smoothly across their facets, with a second rock of 1.1 blended in
broad patches against the tiling (ground.py), without the faces 1.1 left out behind the sky. The opaque
brushwork of the houses, the mine's timbering, the tracks and the carts becomes bevelled models with corner
boards; crates get raised frames, roofs weathered patches, the cart wheels modelled ones. 1.1's baked models
(pines, the torches and the camp fire, barrels), which decompiling loses, come back as models
(lostmodels.py), and lights in the mine where 1.1 had them; the water and the windows get shaders that
Daemon draws as 1.1 did.
Brushes a model replaces stay as unseen collision. The original author stays credited in the map's message.
"""
import json, os, shutil, subprocess

import numpy as np
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import glass  # noqa: E402

NAME = "dm_coyotebluff"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
BPY = os.environ.get("BPY_PYTHON", str(Path.home() / "tools/stunts_remaster/env/bin/python"))
SG11 = Path(os.environ.get("SG11", "/usr/games/smokinguns"))
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "Coyote Bluff - by ReD NeCKersoN"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
# the counts edit() expects (br_coyotebluff/map.py has its own)
COUNTS = {"rock": 2213, "boulders": 274, "volumes": 388, "wheels": 3, "lost_tris": 12000, "flames": 13,
          "patches": 101}

BLUFF = "sg_stone/stone_mc1"
BOULDER = "sg_stone/stone_mc2"
# the ground's shaders (1.1's own, kept) and their texture repeat (q3map_tcGen ivector)
GROUND = {"sg_dirt/dirt_mc1": 256, "sg_blend/dirt_to_grass": 256, "sg_blend/dirt_to_stone": 256}
VOLUMES = {f"sg_alphamap/alpha_{v}": int(v) / 100 for v in ("0", "025", "050", "085", "100")}
BLENDGROUND = {
    "shaders": GROUND,
    "alpha": VOLUMES,
    # alphaMod volumes, the river's water and the fog don't hold the ground in place
    "ignore": r"^sg_alphamap/|^sg_water/|^sg_sfx/fog",
    # limit: the most the seen ground lies off 1.1's, which stays the collision, where players walk
    "step": 16, "sigma": 64, "limit": 8, "limit_out": 40, "lock_blend": 96,
    # wavelength, amplitude on flat ground, on slopes (units)
    "noise": [[600, 2, 10], [240, 1, 5], [90, 0.5, 2]], "noise_out": 2.0,
    "edge_step": 48, "tris": 16000, "clip_edge_step": 64, "clip_tris": 6000,
    # ground under other ground stays brushes: the mesh's one x, y triangulation drew only the upper level
    # where two overlap and lost the lower floor beside the ledges (holes; groundholes.py)
    "keep_under_ground": True,
}

# the bluffs: every seen face of the rock brushes with its brush texture projection, lit smoothly across
# the facets; 1.1's smooth brown hill rock (stone_dra_hillrock1_1, HD version) in broad patches over the
# rough one (noise in x, y, z). The grey boulders the same with the brown rock of their set.
BLUFFS = "textures/sg_stone/sgmaps_cb_bluff"
BLUFFS_CFG = {
    "name": "bluffs", "shaders": [BLUFF], "all_faces": True, "cell": 64, "smooth": 70, "smooth_radius": 128,
    "blend": {"noise": [[900, 1.0], [320, 0.6], [110, 0.25]], "bias": 0.8, "softness": 0.12},
}
BOULDERS = "textures/sg_stone/sgmaps_cb_boulder"
BOULDERS_CFG = {
    "name": "boulders", "shaders": [BOULDER], "all_faces": True, "cell": 48, "smooth": 70, "smooth_radius": 64,
    "blend": {"noise": [[500, 1.0], [200, 0.6], [80, 0.25]], "bias": 0.9, "softness": 0.12},
}

# compile-only sky shader with the light 1.1 was lit with (br_coyotebluff sets its own). The shipped dasky1 (sun
# 120, sky light 100) left the shade darker than 1.1's: luxels 1.1 has at 1-30 came out at 0.67-0.87 of it at the
# same spots, while the sunlit ones at 1.07-1.15 (~/tmp/sgmaps/floor/floorstat.py, bins.py). Sky light 140 with
# sun 110 lifted the renders to 1.16-1.22 of 1.1's; sky light 120 with sun 115: the shade bins 0.75-1.0, the sunlit
# ones 1.08-1.21, the facings 0.88-1.00 (lightcheck, floor 0), the render frames 0.99-1.19 of 1.1's
SKY_COMPILE = """textures/sg_sky/dasky1
{
	qer_editorimage env/dasky1/dasky1.tga
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm sky
	q3map_sunExt .5 .37 .19 115 260 17 1 16
	q3map_lightmapFilterRadius 0 8
	q3map_skylight 120 5
	skyparms env/dasky1/dashsky 128 -
}
"""

# 1.1's baked models. The pine branches are vertex-lit (black on a misc_model) with a darker copy as their
# back side: one lightmapped two-sided copy instead. (The torches' and the camp fires' flames, sg_sfx/sgfire,
# come back as models, but today's q3map2 takes no surface light from a misc_model: TORCH below.)
PINE = "sg_plant/sgmaps_cb_pinebranch"
LOST = {
    "full_names": True,
    "drop": ["sg_plant/plant_pinebranch_back_nowind"],
    "remap": {"sg_plant/plant_pinebranch_nowind": PINE},
    # two flat alpha wheels of metal_cartwheel (its painted wheel fills 0.465 of the image around the centre):
    # discs for wheels.py, with the wagon's disc of the brushwork
    "discs": {"sg_metal/metal_cartwheel": {"tex_centre": [0.5, 0.5], "tex_radius": 0.465}},
}
# 1.1 lit its mine and caves with coloured lights, which its BSP doesn't keep: relit without them they were
# black. Where they stood follows from 1.1's light grid: in the cells that 1.1 lit and the relight doesn't,
# the grid's directed light points at the strongest light, and the rays from the cells meet at these points
# (all in the open); the colour is the grid's there. 1.1's light falls off gently through the tunnels, not
# in bright pools around each point: the lights are linear with a long fade (about 300 units). The strength
# of each group is set so that the surfaces around them come out about as bright as in 1.1 (mean lightmap
# colour in a box around each group, and pictures at the same cameras).
LIGHTS = {
    # the mine under the camp: teal; the 3rd row's first at 1.1's light (its grid cells round it point at it)
    ("0.18 0.77 1", 34): [(784, 896, 1136), (288, 864, 1104), (576, 896, 1104), (1008, 960, 1152),
                          (1264, 832, 1040), (752, 976, 1088), (896, 912, 1120), (384, 1104, 1152),
                          (567, 1246, 1099), (704, 1168, 1120), (272, 736, 1088), (1232, 1152, 1072),
                          (300, 1340, 1140)],
    # and the passage north of the camp's torches (c6), black in the relight: at 1.1's light, whose grid cells
    # have about two thirds of the light of those round the camp's
    ("0.18 0.77 1", 24): [(545, 1455, 1100)],
    # the mine's west end, where the tunnel from the camp comes in: yellow-green (br_coyotebluff: 26); and the
    # pool beside it
    ("0.8 1 0.3", 24): [(96, 500, 1060), (192, 576, 1060)],
    ("0.68 1 0.6", 13): [(280, 1460, 1050)],
    # the tunnel under the south bluff: yellow; the third at 1.1's light
    ("1 0.81 0.33", 33): [(768, -384, 1168), (928, -416, 1120), (1025, -303, 1083), (1136, -368, 1072),
                           (1264, -304, 1056), (1408, -128, 1000), (1536, 80, 1008)],
    # the shaft in the east, down to the pit: pink (br_coyotebluff: 35); the last two light the pit's floor
    # (z 750-850), which 1.1 lit at 9-15 and the relight left black (1.1's grid cells round them point at them)
    ("1 0.54 0.68", 33): [(1744, 1456, 1296), (1472, 1344, 1136), (1344, 1376, 1296), (1616, 1344, 1280),
                           (1408, 1616, 816), (1552, 1728, 1280), (1552, 1616, 576), (1200, 1472, 832),
                           (1458, 1348, 860), (1580, 1515, 820)],
    # the mine in the west and the cellar under the camp: orange; the second lights the middle of the west mine,
    # dark in the relight (1.1's grid cells round it point at it)
    ("1 0.72 0.2", 38): [(-768, 1520, 1312), (-390, 1695, 1340), (-272, 1760, 1470)],
    ("1 0.72 0.2", 41): [(1048, 1328, 1336)],
}
# 1.1's flames (sg_sfx/sgfire on its baked torches and camp fires: 13 in dm, 39 in br, with br's cave) lit by
# their shader's surface light; the models that bring them back don't emit today (README), so the mine and
# br's cave rendered at about 0.7 of 1.1 (br's cave 0.34). A light at each flame, linear like LIGHTS: 1.1's
# torch light is flat round the torches and reaches 200-300 units (point lights matched near a torch left the
# rooms dark), at 1.1's torch colour (its luxels round the torches); flames larger than a torch's (camp fires)
# get at most twice its light. dm's 1.1 torches lit their walls at about half of br's (luxels within 160 units:
# 8-9 against 17-24), so dm's are weaker (br_coyotebluff: 30)
TORCH = {"light": 24, "fade": 0.14, "_color": "1 0.75 0.25", "spawnflags": "1"}
TORCH_AREA = 362  # a torch's two crossed flame quads, both sides
# and a point light in the flames whose near light the linear one leaves short: the camp fire on top lit the
# ground within 32 units of its flames at 103 (red, 1.1), the torch light 64; 20 here gives 100
# (/home/sk/tmp/sgmaps/lights_audit/ringred.py)
FLAME_POINTS = {(1768, 1128, 1487): 20}

# joekari's painted wheel (12 spokes) as in dm_fort; layout measured on wood_wheel1_trans
WHEELS = {
    "brush_shader": "sg_metal/metal_cartwheel", "position_seed": True,
    "face_shader": "joekari_wood/sgmaps_wheel1", "edge_shader": "joekari_wood/sgmaps_wheel1_edge",
    "layout": {"rim": 0.81, "hub": 0.28, "nut": 0.1, "spoke_width": 0.09,
               "spokes": [12.0, 45.8, 74.2, 106.7, 131.75, 165.8, 192.25, 224.75, 253.2, 284.7, 312.2, 344.1],
               "tex_centre": [0.5011, 0.502], "tex_radius": 0.503},
    "width": 0.12, "segments": 40,
}

# roofs (the up faces, ranked by area): (1.1 shader, weathered copy, normal map or None)
ROOFS = [("sg_wood2/wood_wood6", "sg_wood2/sgmaps_cb_wood6", None),
         ("sg_wood2/wood_wood15", "sg_wood2/sgmaps_cb_wood15", "textures/sg_wood2/wood_wood15_norm"),
         # without the HD package's Wood_Gibwood_norm: with it the attic floors lit by a window's grazing light
         # came out a third brighter than without it, with a straight brightness step along the texture's wrap
         # line (/home/sk/tmp/sgmaps/normals/coyotebluff)
         ("sg_wood1/wood_gibwood", "sg_wood1/sgmaps_cb_gibwood", None)]

BUILDINGS = {
    "bevel_min_edge": 16, "fast_occlusion": True, "position_seed": True,
    # the ground under other ground (tunnel floors, the canyon under the arch) stays brushes, and so do the
    # torches' vertex-lit tops
    "skip_shaders": list(GROUND) + ["sg_sfx/wood1topout", "sg_sfx/wood1toplit"],
    # see-through tool brushes
    "not_occluders": ["common/weapclip", "common/nodraw", "common/ladder", "common/donotenter"],
    # corner boards of the dark timber the houses and the mine are framed with (grain along t)
    "trim": {"shader": "sg_wood2/wood_filling3", "scale": 0.5, "plank": 36},
    "window": r"window", "door": r"door",
    "wall": r"^sg_wood",
    "not_wall": r"crate|door|window|roof|furniture|coach|cartwheel|ladder|fence|filling|shelf|food|knife|"
                r"tnt|danger|keepout|tree|stump",
    "weather": {"shaders": {a: b for a, b, _ in ROOFS}, "min_up": 0.3,
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3},
    # crate1 paints a frame and a brace (dm_fort's measurements), crate3 a frame of wider posts (0.164 of the
    # tile) and rails (0.16) without a brace (dm_newtown's)
    "crates": {"shaders": ["sg_wood1/wood_crate1", "sg_wood1/wood_crate3"],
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


def rock_shader(name, base, second):
    """1.1's rock, with a second rock blended in by the vertex alpha, lit smoothly across facets"""
    return f"""
{name}
{{
	qer_editorimage textures/{base}.jpg
	surfaceparm dust
	q3map_shadeAngle 70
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


# compile-only surface light of the window glass: glass.py's copy (300, backsplash 3 23) in GLASS_LIGHT, 1.1's
# glass_glass (600, from the pk3) in LIGHT_COMPILE. The rooms read 0.82 of 1.1's light above the floor around 1.1's
# glass_glass (~/tmp/sgmaps/floor/winprobe.py), the 128-unit cells near them 0.63-0.83; 480 and 960 lift those
# cells to a median 1.0-1.05 of 1.1's, facings 0.88-1.01. br_coyotebluff sets its own (br_coyotebluff/map.py)
GLASS_LIGHT = {"textures/sg_glass/sgmaps_coyotebluff_glass": 480}
LIGHT_COMPILE = """textures/sg_glass/glass_glass
{
 	qer_editorimage textures/sg_glass/glass_glasstex.tga
	qer_trans 0.7 

	surfaceparm nolightmap
	surfaceparm trans

	q3map_surfacelight 960

	{
	map textures/effects/sg_tinfx.tga
	tcGen environment
	blendfunc GL_ONE GL_ONE
	}
}
"""
GAME_SHADERS = f"""// tools/maps/dm_coyotebluff/map.py: shaders of the rebuilt dm_coyotebluff and br_coyotebluff
""" + rock_shader(BLUFFS, BLUFF, "sg_stone/stone_dra_hillrock1_1") + \
    rock_shader(BOULDERS, BOULDER, BLUFF) + f"""
textures/{PINE}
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

# the windows' glass (world and func_breakable brushes): 1.1's shader draws milky white in Daemon with the
# relit lightmaps; glass.py's copy in Daemon's terms (the same for both maps: the copy's name drops the prefix).
# q3map2's default backsplash (5% of the glass's surface light, 23 units off it) lit the glass to twice 1.1's
# (the window east of the camp's door: 49 against 22, the wall around it 48 against 50), and the window milky.
# 1.1's glass lightmaps match 2-3%; the windows' mean in pictures, 1.1 / 5% / 2% / 3%: from the porch 28/54/39/44,
# from inside 27/33/15/21 and 21/31/14/20 (the relit rooms are darker than 1.1's); 3% is nearest over all
GAME_SHADERS += glass.shader(NAME, backsplash="3 23")

# the water in the camp's trough and the mine's pool: 1.1's shader adds an environment map and multiplies by
# the lightmap, which Daemon draws pale grey; a see-through lightmapped layer of the same image instead
WATER = "sg_water/water_lakewater_nomove"
NEW_WATER = "sg_water/sgmaps_cb_water"
GAME_SHADERS += f"""
textures/{NEW_WATER}
{{
	qer_editorimage textures/sg_water/water_lakewater.tga
	qer_trans 0.75
	sort banner
	surfaceparm water
	surfaceparm nonsolid
	surfaceparm nomarks
	surfaceparm trans
	cull disable
	{{
		diffuseMap textures/sg_water/water_lakewater
		blendFunc blend
		alphaGen const 0.8
	}}
}}
"""

# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {BLUFFS: "textures/" + BLUFF, BOULDERS: "textures/" + BOULDER,
               "textures/" + PINE: "textures/sg_plant/plant_pinebranch_nowind",
               **{"textures/" + b: "textures/" + a for a, b, _ in ROOFS}}
TEX_ALIASES.update(glass.tex_alias(NAME))
TEX_ALIASES["textures/" + NEW_WATER] = "textures/" + WATER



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
    bottom), under the new ground: the ground brushes closed the map off below, and the lowered tops stay
    under the new ground, which sinks 40 units at most (dm_backwater/map.py)"""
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
                a = a.copy()
                a[k] = hi[k]
            else:
                b = b.copy()
                b[k] = lo[k]
            out += box_brush(a, b, num=99000 + 2 * k + side)
    return out


def bsp_shaders(bsp):
    import struct
    d = Path(bsp).read_bytes()
    o, n = struct.unpack_from("<ii", d, 8 + 8 * 1)
    return [d[o + i * 72:o + i * 72 + 64].split(b"\0")[0].decode() for i in range(n // 72)]


def unshadowed_patches(text):
    """the worldspawn's patches (barrels, carts, rails, beams) moved into a func_group that casts no shadow (q3map2
    merges it into the world), as br_santacruz's: 1.1 was lit without -patchshadows, build.py lights with it, and
    the barrels came out black on the sides away from a light (their lightmaps 0-8 where 1.1's are 15-47, by the
    torch in the south tunnel) and shaded the walls behind them"""
    import re
    end = text.rindex("}", 0, text.index("// entity 1"))
    pat = re.compile(r"[ \t]*(?://[^\n]*\n[ \t]*)?\{\s*patchDef2\s*\{[^{}]*\}\s*\}\n?")
    found = list(pat.finditer(text, 0, end))
    assert len(found) == COUNTS["patches"], len(found)
    group = "".join(m.group(0) for m in found)
    for m in reversed(found):
        text = text[:m.start()] + text[m.end():]
    return text + '{\n"classname" "func_group"\n"_castshadows" "0"\n' + group + "}\n"


def flames(bsp, shader="textures/sg_sfx/sgfire"):
    """centres and areas of the flame surfaces in 1.1's BSP (those within 16 units of each other merged)"""
    import struct
    d = Path(bsp).read_bytes()
    L = [struct.unpack_from("<ii", d, 8 + 8 * i) for i in range(17)]
    names = [d[L[1][0] + i * 72:L[1][0] + i * 72 + 64].split(b"\0")[0].decode() for i in range(L[1][1] // 72)]
    V = np.frombuffer(d, np.float32, L[10][1] // 4, L[10][0]).reshape(-1, 11)[:, :3]
    I = np.frombuffer(d, np.int32, L[11][1] // 4, L[11][0])
    out = []
    for k in range(L[13][1] // 104):
        si, _, _, fv, nv, fi, ni, _ = struct.unpack_from("<8i", d, L[13][0] + k * 104)
        if names[si] != shader or not ni:
            continue
        t = V[I[fi:fi + ni].reshape(-1, 3) + fv]
        area = 0.5 * np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum()
        c = V[fv:fv + nv].mean(0)
        near = [o for o in out if np.linalg.norm(o[0] - c) < 16]
        if near:
            near[0][1] += area
        else:
            out.append([c, area])
    return out


def clusters(bsp, P):
    """1.1's vis cluster of each point (-1: solid or outside the map, where q3map2 drew no face)"""
    import struct
    d = bsp.read_bytes()
    L = [struct.unpack_from("<ii", d, 8 + 8 * i) for i in range(17)]
    planes = np.frombuffer(d, np.float32, L[2][1] // 4, L[2][0]).reshape(-1, 4)
    nodes = np.frombuffer(d, np.int32, L[3][1] // 4, L[3][0]).reshape(-1, 9)
    leafs = np.frombuffer(d, np.int32, L[4][1] // 4, L[4][0]).reshape(-1, 12)
    at = np.zeros(len(P), int)
    while (on := at >= 0).any():
        n = nodes[at[on]]
        pl = planes[n[:, 0]]
        front = np.einsum("ij,ij->i", pl[:, :3], P[on]) - pl[:, 3] >= 0
        at[on] = np.where(front, n[:, 1], n[:, 2])
    return leafs[-at - 1, 0]


def cull_outside(ply, bsp):
    """drops the triangles 1.1 did not draw: brush faces outside the sealed map (behind the sky). 1.1's BSP
    left them out; a model keeps them, seen over the sky and casting shadows into the map."""
    text = ply.read_text()
    head, body = text.split("end_header\n", 1)
    nv = int(head.split("element vertex ")[1].split()[0])
    lines = body.split("\n")
    a = np.array([[float(x) for x in l.split()[:6]] for l in lines[:nv]])
    v = np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1)  # y up back to Quake's z up
    n = np.stack([a[:, 3], -a[:, 5], a[:, 4]], 1)
    faces = [l for l in lines[nv:] if l.strip()]
    f = np.array([[int(x) for x in l.split()[1:4]] for l in faces])
    # a point just off each corner and the middle, on the seen side
    P = np.concatenate([v[f[:, k]] + 2 * n[f[:, k]] for k in range(3)] +
                       [v[f].mean(1) + 2 * n[f].mean(1)])
    keep = (clusters(bsp, P).reshape(4, -1) >= 0).any(0)
    head = head.replace(f"element face {len(f)}\n", f"element face {keep.sum()}\n")
    ply.write_text(head + "end_header\n" + "\n".join(lines[:nv] + [l for l, k in zip(faces, keep) if k]) + "\n")
    return len(f) - int(keep.sum()), len(f)


def base_edit(text, work):
    """the decompiled map without the alphaMod volumes, with the replaced ground, the bluffs and the boulders
    unseen, a box of caulk around it and the author's credit"""
    import mapfile
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    g = json.loads((out / "blendground.json").read_text())
    world = mapfile.world_brushes(text)
    brushes = {b.span: b for b in world}
    remove = [tuple(s) for s in g["remove"]]
    tops = [tuple(s) for s in g["hide_tops"]]
    assert set(remove) | set(tops) <= set(brushes), "blendground.json was made from another map text"
    rock = [b for b in world if BLUFF in b.shaders]
    assert len(rock) == COUNTS["rock"], len(rock)
    boulders = [b for b in world if BOULDER in b.shaders]
    assert len(boulders) == COUNTS["boulders"], len(boulders)
    volumes = [b for b in world if set(b.shaders) & set(VOLUMES)]
    assert len(volumes) == COUNTS["volumes"], len(volumes)
    # the rock's faces unseen (ground.py's models lie on them); the replaced ground's tops too
    hidden = {}
    for s in tops:
        b = brushes[s]
        hidden[s] = hide_faces(b, {i for i, (n, _, sh) in enumerate(b.faces)
                                   if (sh in GROUND and n[2] > 0.05) or sh in (BLUFF, BOULDER)})
    for b in rock + boulders:
        if b.span not in hidden and b.span not in remove:
            hidden[b.span] = hide(b.text, [BLUFF, BOULDER])
    # the replaced ground brushes stay as they were for collision, all faces unseen (trans: the new ground
    # lies in and over them), each with a sealing caulk copy under the new ground (dm_backwater's way: a
    # collision mesh of the new ground makes the bot file's areas many times 1.1's)
    seals = {s: seal(brushes[s]) for s in remove}
    print("ground brushes kept as sealing caulk under the new ground:", sum(1 for t in seals.values() if t))
    for s in remove:
        b = brushes[s]
        top = next(sh for n, _, sh in b.faces if sh in GROUND and n[2] > 0.05)
        kept = mapfile.FACE.sub(lambda m: m.group(0).replace(f" {m.group(10)} ", f" {HIDDEN}{top} ", 1), b.text)
        hidden[s] = kept + ("\n" + seals[s] if seals[s] else "")
    # the wagon's wheel disc goes (wheels.py's model replaces it), its brush rim stays solid and unseen
    wheels = json.loads((out / "wheels.json").read_text())
    assert wheels["report"]["wheels"] == COUNTS["wheels"], wheels["report"]
    discs = [tuple(s) for s in wheels["brushes"] if tuple(s) in brushes]
    assert len(discs) == 1, discs
    for s in wheels["rims"]:
        b = brushes[tuple(s)]
        hidden[b.span] = hide(b.text, {x for x in b.shaders if not x.startswith("common/")})
    # 1.1's alphaMod volumes would set the alpha of the new models' vertices too (the ground has 1.1's alpha)
    text = replace_brushes(text, [b.span for b in volumes] + discs, hidden)
    # unseen brushes don't seal the map (trans), and the bluffs did: a box of caulk around everything keeps
    # it closed, flush with the outermost brushes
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
    paks = [str(SG11 / "smokinguns/sg_pak0.pk3"), str(SG11 / "smokinguns/included_fanpak0.pk3")]
    blender(work, "lostmodels", dict(LOST, bsp=str(bsp), map=str(src), out=str(out)))
    blender(work, "blendground", dict(BLENDGROUND, map=str(src), out=str(out)))
    blender(work, "ground", dict(BLUFFS_CFG, map=str(src), out=str(out), paks=paks), "bluffs")
    blender(work, "ground", dict(BOULDERS_CFG, map=str(src), out=str(out), paks=paks), "boulders")
    for name in ("bluffs", "boulders"):
        print(f"{name}: dropped %d of %d triangles outside the map" % cull_outside(out / f"{name}.ply", bsp))
    # the wheels: the wagon's disc brush in its rim and the lost discs, added to the worldspawn's end (the
    # decompiled map's brushes keep their places in the text)
    text = src.read_text()
    at = text.rindex("}", 0, text.index("// entity 1"))
    lost = (out / "lost_discs.map").read_text()
    lost = lost[lost.index("\t// brush"):lost.rindex("}")]
    (work / f"{NAME}_wheels.map").write_text(text[:at] + lost + text[at:])
    blender(work, "wheels", dict(WHEELS, map=str(work / f"{NAME}_wheels.map"), out=str(out)))
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(src.read_text(), work))
    blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=paks, fields=None))


def edit(text, work):
    import mapfile
    text = base_edit(text, work)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    wheels = json.loads((out / "wheels.json").read_text())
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
    (scripts / "sgmaps_coyotebluff.shader").write_text(compile_shaders(GAME_SHADERS))
    (scripts / f"aa_{NAME}_light.shader").write_text(LIGHT_COMPILE)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n\tsurfaceparm trans\n}}\n" for s in used))
    # compile-only: the sky's light as 1.1 had it (loaded before the pk3's shaders, so it wins; not packaged)
    sky = scripts / f"aa_{NAME}_sky.shader"
    if SKY_COMPILE:
        sky.write_text(SKY_COMPILE)
    elif sky.exists():
        sky.unlink()
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    ground = json.loads((out / "blendground.json").read_text())
    ents = [dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}", _receiveshadows="1")
            for m in ground["models"]]
    ents += [dict(lit, model=f"{path}/bluffs.ply", _remap=f"*;{BLUFFS}", _receiveshadows="1"),
             dict(lit, model=f"{path}/boulders.ply", _remap=f"*;{BOULDERS}", _receiveshadows="1")]
    lost = json.loads((out / "lostmodels.json").read_text())
    assert lost["report"]["tris_total"] > COUNTS["lost_tris"], lost["report"]
    # (lostmodels.py's full_names: shaders outside textures/, such as models/misc/fly, keep their name)
    named = set(bsp_shaders(work / f"orig/{NAME}.bsp"))
    for m in lost["models"]:
        # 1.1 lit its triangle soups by vertex, its planar model surfaces with lightmaps
        shader = m["shader"] if m["shader"] in named else "textures/" + m["shader"]
        ents.append({"classname": "misc_model", "origin": "0 0 0", "model": f"{path}/{m['model']}",
                     "_remap": f"*;{shader}", "spawnflags": "0" if m["soup"] else "4", "_castshadows": "1"})
    for m in bld["models"] + wheels["models"]:
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}"))
    for (colour, strength), points in LIGHTS.items():
        for x, y, z in points:
            ents.append({"classname": "light", "origin": f"{x} {y} {z}", "light": str(strength), "_color": colour,
                         "spawnflags": "1", "fade": "0.12"})
    fl = flames(work / f"orig/{NAME}.bsp")
    assert len(fl) == COUNTS["flames"], len(fl)
    for c, area in fl:
        e = dict({"classname": "light", "origin": "%.0f %.0f %.0f" % tuple(c)}, **TORCH)
        e["light"] = f"{TORCH['light'] * min(area / TORCH_AREA, 2):g}"
        ents.append(e)
    for p, s in FLAME_POINTS.items():
        ents.append({"classname": "light", "origin": "%d %d %d" % p, "light": str(s), "_color": TORCH["_color"]})
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    # (after buildings.py, which takes 1.1's glass shader as see-through)
    text = text.replace(f" {WATER} ", f" {NEW_WATER} ")
    return unshadowed_patches(glass.swap(text, NAME))


def package(work, out):
    """the game shaders go into the package with the map"""
    (out / "scripts").mkdir(exist_ok=True)
    # from the recipe, not copied from the edit stage's compile copy: a change to the game shaders alone
    # (glass.py's window glass) then needs only `build.py --from package`
    (out / "scripts" / "sgmaps_coyotebluff.shader").write_text(GAME_SHADERS)
