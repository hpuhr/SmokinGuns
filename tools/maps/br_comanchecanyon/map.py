"""br_comanchecanyon ("Comanche Canyon - map by Pardner"): the steps tools/maps/build.py runs for this map (1.1 has
no dm_ variant).

A maze of narrow, deep sandstone canyons in the noon sun, where the robbers start in the south and the lawmen
in the north, the gold lies in a cave behind an iron door in the north-west and the escape is in the east;
torches hang in the caves and along the canyons, a stream runs through the middle. The canyon's walls are
about 1,900 slanted brushes of sg_stone/stone_rock5_phong; they become one mesh pushed out by layered noise
like weathered sandstone (cliffs.py), the rock brushes stay as unseen solid collision. The floor is about
3,300 GenSurf prisms of 1.1's sand-to-rock blend (pardner/stone_to_sand2 in four turns, the rock at the
walls' feet painted by alphaMod volumes); its topmost faces become one smoothed mesh per shader with 1.1's
blend (blendground.py), the brushes stay as unseen collision. The crates, the bridge and the gold's cave
become bevelled models with raised crate frames, the coaches' wheels modelled ones. 1.1's baked models
(horses, torches, coaches, the camp fires, bushes), which decompiling loses, come back as models
(lostmodels.py), with a light at each flame as 1.1's lightmaps show. The func_breakable walls, the escape
and all other entities keep their brushes and keys; the stream keeps 1.1's water (tools/sg11_shaders.shader
draws it in Daemon). The original author stays credited in the map's message.
"""
import importlib.util, json, os, re, shutil, subprocess

import numpy as np
from pathlib import Path

NAME = "br_comanchecanyon"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
BPY = os.environ.get("BPY_PYTHON", str(Path.home() / "tools/stunts_remaster/env/bin/python"))
SG11 = Path(os.environ.get("SG11", "/usr/games/smokinguns"))
PAKS = [str(SG11 / "smokinguns/sg_pak0.pk3"), str(SG11 / "smokinguns/included_fanpak0.pk3")]
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "Comanche Canyon - map by Pardner"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
COUNTS = {"rock": 1883, "volumes": 1865, "planks": 19, "wheels": 8, "flames": 29, "lost_tris": (6500, 7500)}

# the canyon's walls: one mesh around the rock brushes (and the ground, the crates and the sky they meet),
# pushed out by broad bulges, sandstone strata (short wavelength up, long across) and small grain; near the
# ground, where players walk, at most low units off the brushes, which stay the collision
ROCK = "sg_stone/stone_rock5_phong"
CLIFFS = "textures/sg_stone/sgmaps_cc_rock"
CLIFFS_CFG = {
    "name": "cliffs", "shaders": [ROCK], "voxel": 6, "iso": 2.5, "keep": 9,
    "displace": {"noise": [[260, 160, 1.0], [400, 22, 0.9], [70, 40, 0.45], [22, 9, 0.2]],
                 "amp": 24, "low": 5, "near": [4, 32, 64, 180]},
    # 1.1's settings of nearly all rock faces: scale 0.5, no shift
    "tex": {"size": [512, 512], "tex": [0, 0, 0, 0.5, 0.5]},
    "blend": {"noise": [[700, 1.0], [260, 0.6], [90, 0.25]], "bias": 0.3, "softness": 0.35},
    # a sloped foot into the floor (br_durango's option; the user there: "ground to rock transition should be
    # flatter") instead of the face standing on it in decimated teeth. The floor is cliffs_map()'s plain sand
    # (blendground.py's floor lies within a unit of 1.1's at the walls' feet) and the horses' pen grass. Radius and
    # sink keep the foot's flat part under the floor: the foot is the smooth minimum of the rock and the floor
    # lowered by sink, and where 1.1's floor is a slab t units thick over rock (much of this canyon's GenSurf
    # floor) that made a sheet of rock parallel to the floor, iso - sink + radius / 4 x (1 - |t - sink| /
    # radius)^2 off it:
    # br_durango's 40 and 7 laid 64,000 u2 of rock within -0.5..0.25 units of the floor (z-fighting) and 420,000
    # u2 of slabs 1..4 units over it; 24 and 10 put that sheet at least 1.5 units under 1.1's floor (24,000 u2
    # within -0.5..0.25 of the seen floor, which lies up to 1.5 off 1.1's; 99,000 1..4 over it, as without a foot)
    # and flare the rock from 2.5 units off the brush to 4.4 at 5 units up and 7 at the floor, which it meets in a
    # smooth line. The decimation spares the vertices within a unit of the floor (cliffs.py's default 6 spared
    # 138,000 along this maze's walls and left the faces in long fans)
    "tris": 140000,
    "foot": {"shaders": ["sg_sand/sand_elpaso1", "sg_grass/grass_drygrass2b"], "radius": 24, "sink": 10,
             "lock": 1},
    # the brushes' fields with their box bevels: thin wedge brushes no longer grow into plates (a56da7a)
    "bevel": True,
    # the sky lid is not a solid for the mesh (cliffs_map makes it SKY_INPUT) and the rock under it is not pushed:
    # the walls run straight up into the sky, cut at its plane (clear_rock), and their rim stays 1.1's
    "fade": {"shaders": ["common/skip_sky"], "near": [16, 64]},
}

# the floor: 1.1's blend shaders (sand with stone_rock5 over it by 1 - vertex alpha) and their texture repeat
# (q3map_tcGen ivector; the turned ones set it in their stages, the same 256 units)
GROUND = {"pardner/stone_to_sand2": 256, "pardner/stone_to_sand2_90": 256, "pardner/stone_to_sand2_180": 256,
          "pardner/stone_to_sand2_270": 256}
VOLUMES = {"sg_alphamap/alpha_000": 0.0, "sg_alphamap/alpha_075": 0.75, "sg_alphamap/alpha_085": 0.85,
           "sg_alphamap/alpha_100": 1.0}
BLENDGROUND = {
    "shaders": GROUND,
    "alpha": VOLUMES,
    # alphaMod volumes, the stream's water and the vines don't hold the ground in place
    "ignore": r"^sg_alphamap/|^sg_water/|^pardner/plant_vine",
    # limit: the most the seen ground lies off 1.1's, which stays the collision, where players walk
    "step": 16, "sigma": 48, "limit": 8, "limit_out": 24, "lock_blend": 64,
    # wavelength, amplitude on flat ground, on slopes (units)
    "noise": [[500, 2, 8], [200, 1, 4], [80, 0.5, 2]], "noise_out": 1.5,
    "edge_step": 48, "tris": 30000, "clip_edge_step": 64, "clip_tris": 6000,
}
# other ground that stays brushes: sand ledges, the grass in the horses' pen
GROUND_OTHER = ["sg_sand/sand_elpaso1", "sg_grass/grass_drygrass2b"]

# 1.1's baked models. The bushes (plant_orange_brown) are lightmapped two-sided quads: a copy with
# q3map_forceSunlight and their normals up (dm_lago's leaves: Daemon shades them by normal against the deluxe
# map, so leaves facing away came out black). The vines' back sides are made again from the brushes' fronts
# (q3map_backShader); three triangles of rock lie inside the new cliffs. The coaches' wheels are flat alpha
# quads of metal_cartwheel (its painted wheel fills 0.465 of the image around the centre): discs for wheels.py.
LEAVES = "sg_plant/sgmaps_cc_orange_brown"
# with their normals up every leaf in the sun took the whole sun: the bushes came out 1.9 times 1.1's (mean red of
# a sunlit bush's leaves 94 against 51 at the "wall" view); their lightmaps at 0.55
LEAVES_LIGHT = 0.55
LOST = {
    "drop": ["sg_plant/plant_vine05_back", "sg_plant/plant_vine06_back", ROCK],
    "discs": {"sg_metal/metal_cartwheel": {"tex_centre": [0.5, 0.5], "tex_radius": 0.465}},
    "lights": ["sg_sfx/sgfire"], "full_names": True,
}
# vertex-lit 1.1 shaders of planar model surfaces: they stay vertex-lit (lightmapped, rgbGen vertex is black)
VERTEX_LIT = {"sg_sfx/wood1toplit"}
# 1.1's light: compiled with -gamma 1.2, which made the worldspawn's _minlight 10 (times its _color) into (17 15
# 10), the floor of most of its lightmaps (the canyons lie in shade); today's compile has no gamma, and the shade
# came out at 0.6 of 1.1's: the same floor through _minlight. 17 gave (17 15 9), the blue under 1.1's (the most
# common luxel, 89% of the build's); 18 gives (18 16 10). The light grid (what lights the players) in the deep
# canyons got 0.4 of 1.1's directed light (none of it under 0.9 of 1.1 at 30% of the grid points 1.1 lit 20..40):
# the grid's floor MINGRIDLIGHT (times _color) brings that to 10% (~/tmp/sgmaps/mine/clr/gridcmp.py)
MINLIGHT = 18
MINGRIDLIGHT = 26
# read only by q3map2 (the work folder's base, never shipped): 1.1 was lit with -sky 0.6 (its .bat), which scales
# the sky shader's sun and skylight; relit without it the sunlit floor came out at 1.6 times 1.1's lightmap (the
# shade alike). The copy carries the scale in the shader (loaded before the pk3's pardner.shader, so it wins)
SKY_SCALE = 0.6
# ... and the sky light alone SKY_SHADE times that: the deep canyons' floors (shade, lit by the sky) came out at
# 0.7 to 0.9 of 1.1's in 17% of the seen floor (1.1's gamma lifted its shade over the floor;
# ~/tmp/sgmaps/mine/clr/areacheck.py, accells.py)
SKY_SHADE = 1.6
SKY_COMPILE = f"""textures/sg_sky/silvercitysky_skewed
{{
	qer_editorimage env/redrocksky_ft.tga
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm sky
	q3map_sunExt 1 .88 .57 {95 * SKY_SCALE:g} 180 85 1 16
	q3map_lightmapFilterRadius 0 8
	q3map_skylight {100 * SKY_SCALE * SKY_SHADE:g} 5
	skyparms env/redrocksky - -
}}
"""

# the flames (sg_sfx/sgfire on 1.1's baked models): 27 torches and two camp fires. Today's q3map2 takes no surface
# light from a misc_model's surfaces: a point light for each (lostmodels.py's "lights"). 1.1's torches light little
# of the wall at their back and a pool 60 to 110 units out and below them (excess over this map lit without flames
# 15 to 25, out to 200 units); a light at the flame burns the wall to orange before the pool is lit. So each light
# sits off its flame, toward 1.1's pool: the place an unshadowed point light fits 1.1's pool best (cos/d^2 against
# 1.1's lightmaps), its strength brought to the pool's mean in light runs (pool ratios 0.98 to 1.03). The pools'
# peaks come out brighter than 1.1's; lights raised to 20 under the flame evened them but doubled the camp's back
# wall around its torches. Low values fall off faster than linear (-fast drops dim light).
# ~/tmp/sgmaps/comanchecanyon/torch: poolstat.py, fit.py, poolcal.py. The torch at -962 -603 has
# none: 1.1 lit nothing within 96 units of it, and no light placement matched its far pool without the wall burning
FLAME = {"_color": "1 0.88 0.36"}  # 1.1's pools: green 0.8 of red, blue 0.32
FLAMES = {  # flame: (offset of the light, strength)
    (1552, 251, -280): (-50, 75, -40, 52), (1552, 251, -496): (-50, 50, -40, 44),
    (1548, 2055, -304): (-50, -50, -40, 30), (1548, 503, -496): (-75, -75, -20, 40),
    (1483, 152, 46): (-50, 0, -20, 61), (1483, -336, 46): (-75, 0, -20, 72), (1468, -589, 6): (-50, 50, -20, 37),
    (1377, -87, 44): (50, 0, -40, 65), (1325, 803, -252): (75, 0, -40, 53), (1287, 552, -280): (50, -50, -40, 54),
    (1286, 1797, -264): (75, 75, -60, 32), (1286, 1173, -280): (50, 50, -60, 25),
    (1283, 1510, -280): (50, -50, -40, 53), (1224, 279, -280): (50, 50, -20, 84),
    (1224, 279, -496): (75, 50, -40, 46), (912, 2083, -263): (0, -45, -55, 48), (468, 2083, -290): (0, -50, -60, 42),
    (349, 2075, 204): (75, 0, -40, 54), (146, 2055, -267): (15, -30, -40, 61), (-286, 579, -248): (-50, -25, 0, 49),
    (-286, 187, -248): (-50, 25, -20, 60), (-756, 1792, 119): (-75, 0, 0, 67), (-805, 1024, -56): (-100, 0, -20, 65),
    (-916, 1407, 42): (75, 0, -20, 63), (-962, -603, -176): (25, 40, -20, 0), (-1036, 587, -108): (75, -75, -80, 39),
    (-1036, 185, -108): (50, 75, -80, 41),
    (-48, 2430, -223): (0, -25, 20, 95), (-446, 386, -87): (0, 0, 20, 81)}  # the camp fires
# the torches' heads and the fires' logs: the light sits in the flame just above them, and their shadow left
# the floor below a torch dark where 1.1's flames lit it
FLAME_PARTS = {"sg_sfx/wood1burnt", "sg_sfx/wood1toplit"}

# joekari's painted wheel (12 spokes) as in dm_fort; layout measured on wood_wheel1_trans
WHEELS = {
    "brush_shader": "sg_metal/metal_cartwheel", "position_seed": True,
    "face_shader": "joekari_wood/sgmaps_wheel1", "edge_shader": "joekari_wood/sgmaps_wheel1_edge",
    "layout": {"rim": 0.81, "hub": 0.28, "nut": 0.1, "spoke_width": 0.09,
               "spokes": [12.0, 45.8, 74.2, 106.7, 131.75, 165.8, 192.25, 224.75, 253.2, 284.7, 312.2, 344.1],
               "tex_centre": [0.5011, 0.502], "tex_radius": 0.503},
    "width": 0.12, "segments": 40,
}

BUILDINGS = {
    "bevel_min_edge": 16, "fast_occlusion": True, "position_seed": True,
    # the ground under other ground and the sand ledges stay brushes, and so do the camp fires' vertex-lit
    # tops
    "skip_shaders": list(GROUND) + GROUND_OTHER + [ROCK, "sg_sfx/wood1toplit"],
    "not_occluders": ["common/weapclip", "common/nodraw", "common/ladder", "common/donotenter"],
    # corner boards of the ladders' dark posts (grain along t)
    "trim": {"shader": "sg_wood2/wood_filling4", "scale": 0.5, "plank": 36},
    "window": r"window", "door": r"door",
    "wall": r"^sg_wood",
    "not_wall": r"crate|door|window|roof|furniture|coach|cartwheel|ladder|fence|filling|shelf|food|tree|stump",
    # crate1 paints a frame and a brace (dm_fort's measurements); as many crates on a face as 1.1 drew (stacks
    # of 2 x 2 and 4 x 2 crates are one brush each, and came out as one or two crates twice the size)
    "crates": {"shaders": ["sg_wood1/wood_crate1"], "tiles_11": True,
               "layout": {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]],
                          "brace_width": 0.085, "depth": 0.04}},
}

GAME_SHADERS = f"""// tools/maps/br_comanchecanyon/map.py: shaders of the rebuilt br_comanchecanyon
{CLIFFS}
{{
	qer_editorimage textures/sg_stone/stone_rock5.jpg
	surfaceparm dust
	q3map_shadeAngle 80
	{{
		diffuseMap textures/sg_stone/stone_rock5
	}}
	{{
		diffuseMap textures/sg_stone/stone_rock5b
		tcMod transform 1 0 0 1 0.5 0
		blendFunc blend
		alphaGen vertex
	}}
}}

textures/{LEAVES}
{{
	qer_editorimage textures/sg_plant/plant_orange_brown.tga
	surfaceparm trans
	surfaceparm alphashadow
	surfaceparm nonsolid
	surfaceparm nomarks
	cull none
	q3map_forceSunlight
	q3map_lightmapBrightness {LEAVES_LIGHT}
	{{
		diffuseMap textures/sg_plant/plant_orange_brown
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
"""

# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {CLIFFS: "textures/" + ROCK, "textures/" + LEAVES: "textures/sg_plant/plant_orange_brown"}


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


def seal(brush, depth=40):
    """a replaced ground brush as caulk with its top faces lowered by depth (at most to 2 units above its
    bottom), under the new ground: the ground brushes closed the map off below, and the lowered tops stay
    under the new ground, which sinks 24 units at most (dm_backwater/map.py)"""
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


# a brush the decompile breaks: 1.1's rock sliver (640..712, 256..271, -280..-88) beside the stream comes back
# with planes so far off that it is a 16-unit slab reaching down and west through the canyon to z -1304 (an
# unseen wall across it once its rock is a model). It is written again from 1.1's BSP, plane for plane.
# (index in the world's brushes, its broken bounds, 1.1's bounds)
BROKEN = [(107, ((-512, 256, -1304), (640, 272, -152)), ((640, 256, -280), (712, 272, -88)))]


def bsp_brush(bsp, index, tex="0 0 0 0.5 0.5 0 0 0"):
    """brush text of the world's brush index in a BSP from its exact planes (q3map2's bevels included, as caulk),
    with the sides' shaders and one texture setting"""
    import struct
    d = Path(bsp).read_bytes()
    L = [struct.unpack_from("<ii", d, 8 + 8 * i) for i in range(17)]
    shaders = [d[L[1][0] + i * 72:L[1][0] + i * 72 + 64].split(b"\0")[0].decode() for i in range(L[1][1] // 72)]
    planes = np.frombuffer(d, np.float32, L[2][1] // 4, L[2][0]).reshape(-1, 4).astype(float)
    brushes = np.frombuffer(d, np.int32, L[8][1] // 4, L[8][0]).reshape(-1, 3)
    sides = np.frombuffer(d, np.int32, L[9][1] // 4, L[9][0]).reshape(-1, 2)
    first = struct.unpack_from("<6f4i", d, L[7][0])[8]
    s0, n, _ = brushes[first + index]
    lines = []
    for plane, shader in sides[s0:s0 + n]:
        nrm, dist = planes[plane, :3], planes[plane, 3]
        u = np.cross(nrm, [0, 0, 1] if abs(nrm[2]) < 0.9 else [1, 0, 0])
        u /= np.linalg.norm(u)
        v = np.cross(nrm, u)
        # mapfile.Brush: normal = (p2 - p0) x (p1 - p0)
        p0 = nrm * dist
        pts = [p0, p0 + 256 * v, p0 + 256 * u]
        # (bevels have no shader)
        name = shaders[shader].removeprefix("textures/") if shaders[shader] != "noshader" else "common/caulk"
        lines.append("\t\t" + " ".join("( %.6f %.6f %.6f )" % tuple(q) for q in pts) + f" {name} {tex}")
    return f"\t// brush {index}\n\t{{\n" + "\n".join(lines) + "\n\t}"


def mended(text, bsp):
    """the decompiled map with the broken brushes as 1.1 had them"""
    import mapfile
    world = mapfile.world_brushes(text)
    swap = {}
    for i, broken, _ in BROKEN:
        b = world[i]
        v = b.verts()
        assert np.allclose(v.min(0), broken[0], atol=1) and np.allclose(v.max(0), broken[1], atol=1), \
            (i, v.min(0), v.max(0))
        swap[b.span] = bsp_brush(bsp, i)
    text = replace_brushes(text, [], swap)
    for i, _, box in BROKEN:
        v = mapfile.world_brushes(text)[i].verts()
        assert np.allclose(v.min(0), box[0], atol=1) and np.allclose(v.max(0), box[1], atol=1), (i, v)
    return text


def end_of_world(text):
    """where brushes can be added to the worldspawn"""
    return text.rindex("}", 0, text.index("// entity 1"))


def cull_outside_obj(obj, bsp):
    """drops the triangles of a model that have 1.1's map on neither side (faces of brushes that faced the
    void: 1.1's BSP left them out; inside the caulk box they would be drawn and lit) (br_cobber/map.py)"""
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


def leaves_up(out):
    """the bushes' normals (lostmodels.py's plant_orange_brown model) straight up; OBJ is y-up"""
    for m in json.loads((out / "lostmodels.json").read_text())["models"]:
        if m["shader"] == "sg_plant/plant_orange_brown":
            f = out / m["model"]
            f.write_text("".join("vn 0.0000 1.0000 0.0000\n" if l.startswith("vn ") else l
                                 for l in f.read_text().splitlines(True)))


def cliffs_map(text, work):
    """the decompiled map for cliffs.py with the floor's blend shaders as plain sand: cliffs.py takes only
    opaque shaders' brushes as the solids the rock meets (the blend shaders count as see-through), and the
    rock must stay near the brushes where it meets the floor, where players walk; and the sky's brush not a
    solid (SKY_INPUT, an unseen tool name): the mesh wrapped the lid's underside (rock shelves against the sky)"""
    import mapfile
    sky = {b.span: b.text.replace(f" {SKY} ", f" {SKY_INPUT} ").replace(" common/caulk ", f" {SKY_INPUT} ")
           for b in mapfile.world_brushes(text) if SKY in b.shaders}
    assert len(sky) == 1, len(sky)
    text = replace_brushes(text, [], sky)
    for s in GROUND:
        text = text.replace(f" {s} ", " sg_sand/sand_elpaso1 ")
    path = work / f"{NAME}_cliffs.map"
    path.write_text(text)
    return path



# the bridges' planks: where an end plank lies on a canyon's rim, the rock's rounded rim (and its foot into the
# floor there) rose up to 10 units over the plank's end
DECK = "sg_wood2/wood_wood32d"
DECK_CLEAR = 16
# the sky: 1.1's rock brushes reach up into the one sky brush (a lid, 376..384 high). cliffs.py took it for a
# solid and its mesh ran on under the lid (485,000 u2 of rock facing down, shelves against the sky); dropping the
# rock in the top 12 units left the walls' rim ragged, ending some 12 units under the sky with spikes. Now the sky
# is no solid for the mesh (cliffs_map), the rock near it unpushed (CLIFFS_CFG fade), and the mesh is cut exactly
# at the lid's underside (dm_mine's clip_ply): the walls run into the sky as in 1.1
SKY = "sg_sky/silvercitysky_skewed"
SKY_INPUT = "common/skip_sky"
# sand on rock: 110 tops of rock brushes are sand or the floor's blend (ledges and the plateaus over the canyons),
# and the mesh, which wraps a rock brush whole, laid 612,000 u2 of rock over them (bright orange rock where 1.1
# showed pale sand). Dropping the triangles facing up over such a top left the rock's edge along the top in
# teeth (rock shards standing on the sand at the plateaus' rims, "overn"): the rock's vertices up to TOP_CLEAR
# units over a top, within TOP_EDGE units of its outline, go TOP_SINK units under it (the rim becomes a lip just
# under the top, a rock wall rising over the top meets it in a crease), the triangles then wholly under it go
TOP_CLEAR, TOP_EDGE, TOP_SINK = 14, 12, 1.0
# over the players' heads the rock at most ROCK_HIGH units out; in a slit narrower than ROCK_GAP[0] (out along
# the rock's normal to the other wall) at most ROCK_GAP[1] of it: the sky seen through the slit far down the
# canyon in "west" (12 units wide in 1.1) was closed by the rock of both walls
ROCK_HIGH = 8
ROCK_GAP = (64, 0.25)
_MINE = None


def mine():
    """dm_mine's map.py (its PLY helpers, clip_ply, solid_brushes and clearance), loaded once"""
    global _MINE
    if _MINE is None:
        spec = importlib.util.spec_from_file_location("dm_mine_map", TOOLS / "dm_mine/map.py")
        _MINE = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_MINE)
    return _MINE


def clear_rock(text, ply):
    """drops the rock model's triangles in the bridges' planks or at most DECK_CLEAR units over them (the planks
    cover the cut), sinks the rock over a seen top of a rock brush that isn't rock under it, cuts all at the sky"""
    from matplotlib.path import Path as Outline
    import mapfile
    M = mine()
    world = mapfile.world_brushes(text)
    planks = [b for b in world if DECK in b.shaders]
    assert len(planks) == COUNTS["planks"], len(planks)
    sky = [b for b in world if SKY in b.shaders]
    assert len(sky) == 1, len(sky)
    head, V, F = M.read_ply(ply)
    P = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)  # y up back to Quake's z up
    c = P[F].mean(1)
    deck = np.zeros(len(F), bool)
    for b in planks:
        n = np.array([f[0] for f in b.faces])
        d = np.array([f[1] for f in b.faces]) + np.where(n[:, 2] > 0.5, DECK_CLEAR, 0)
        deck |= (c @ n.T - d <= 0).all(1)
    # (not the alphaMod volumes, which lie over the ground's edges at the walls' feet, nor water or vines)
    solids = [(np.array([f[0] for f in b.faces]), np.array([f[1] for f in b.faces])) for b in world
              if not all(x.startswith("common/") and x != "common/caulk" for x in b.shaders)
              and not any(re.search(BLENDGROUND["ignore"], x) for x in b.shaders)]
    sunk = np.zeros(len(P), bool)
    under = np.zeros(len(F), bool)
    tops = 0
    for b in world:
        if ROCK not in b.shaders:
            continue
        for i, (n, d, sh) in enumerate(b.faces):
            if sh == ROCK or sh.startswith("common/") or n[2] < 0.3:
                continue
            poly = np.array(mapfile.face_polygon(b, i))
            if len(poly) < 3:
                continue
            m = poly.mean(0) + 2 * np.array(n)
            if any((sn @ m - sd <= 0).all() for sn, sd in solids):
                continue  # under another brush
            n = np.array(n)
            h = P @ n - d
            out = Outline(poly[:, :2])
            lo, hi = poly[:, :2].min(0) - TOP_EDGE, poly[:, :2].max(0) + TOP_EDGE
            k = np.nonzero(((P[:, :2] >= lo) & (P[:, :2] <= hi)).all(1) & (h > -TOP_SINK - TOP_CLEAR))[0]
            # in the outline, or within TOP_EDGE of its edges: there the top's height at the nearest edge point
            # (the top's plane carried on outward fell away steeply on slanted tops and tore the lip into teeth)
            e0, e1 = poly[:, :2], np.roll(poly[:, :2], -1, 0)
            q = P[k, None, :2]
            t = np.clip(((q - e0) * (e1 - e0)).sum(2) / np.maximum(((e1 - e0) ** 2).sum(1), 1e-9), 0, 1)
            foot = e0 + t[..., None] * (e1 - e0)
            dist = np.linalg.norm(q - foot, axis=2)
            j = dist.argmin(1)
            inside = out.contains_points(P[k, :2]) if len(k) else np.zeros(0, bool)
            ref = np.where(inside[:, None], P[k, :2], foot[np.arange(len(k)), j])
            zref = (d - ref @ n[:2]) / n[2]
            rise = P[k, 2] - zref
            ok = (inside | (dist.min(1) <= TOP_EDGE)) & (rise > -TOP_SINK - 0.01) & (rise < TOP_CLEAR)
            k, zref = k[ok], zref[ok]
            P[k, 2] = zref - TOP_SINK
            sunk[k] = True
            hh = (P[F] @ n - d).max(1)
            under |= (hh <= -TOP_SINK + 0.01) & out.contains_points(c[:, :2]) & sunk[F].all(1)
            tops += 1
    V = V.copy()
    V[:, 0], V[:, 2], V[:, 1] = P[:, 0], -P[:, 1], P[:, 2]
    drop = deck | under
    M.write_ply(ply, head, V, F[~drop])
    print(f"rock triangles cut at the sky: {M.clip_ply(ply, [((0, 0, 1), sky[0].verts()[:, 2].min())])}")
    print(f"rock triangles dropped: {deck.sum()} in or over the bridges' planks, {under.sum()} under {tops} "
          f"tops of rock brushes that aren't rock ({sunk.sum()} vertices sunk under them)")


def snap_to_kept(text, out):
    """the ground models' vertices on the edges of the ground faces that stay brushes (under the ledges and in
    the caves) to those edges' exact height: blendground.py's change, sampled bilinearly from its 16-unit grid,
    is 0 at the edge only up to a third of a unit, which opened slits of light along them"""
    import mapfile
    from scipy.spatial import cKDTree
    g = json.loads((out / "blendground.json").read_text())
    done = {tuple(s) for s in g["remove"]} | {tuple(s) for s in g["hide_tops"]}
    edges = []
    for b in mapfile.world_brushes(text):
        if b.span in done:
            continue
        for i, (n, _, sh) in enumerate(b.faces):
            if sh in GROUND and n[2] > 0.05:
                p = mapfile.face_polygon(b, i)
                edges += [(p[k], p[(k + 1) % len(p)]) for k in range(len(p))]
    moved = 0
    for m in g["models"] + [{"model": "ground_all.ply"}]:
        f = out / m["model"]
        head, body = f.read_text().split("end_header\n", 1)
        nv = int(head.split("element vertex ")[1].split()[0])
        lines = body.split("\n")
        rows = [l.split() for l in lines[:nv]]
        V = np.array([[float(r[0]), -float(r[2]), float(r[1])] for r in rows])  # y up back to Quake's z up
        tree = cKDTree(V[:, :2])
        for a, b in edges:
            ab = b[:2] - a[:2]
            length = np.linalg.norm(ab)
            if length < 0.1:
                continue
            near = tree.query_ball_point([a[:2] + ab * t for t in np.linspace(0, 1, int(length) + 2)], 0.6)
            for i in set(sum(near, [])):
                t = np.clip((V[i, :2] - a[:2]) @ ab / length ** 2, 0, 1)
                q = a + (b - a) * t
                if np.linalg.norm(V[i, :2] - q[:2]) < 0.05 and 0 < abs(V[i, 2] - q[2]) < 1:
                    V[i, 2] = q[2]
                    rows[i][1] = f"{q[2]:.4f}"
                    moved += 1
        f.write_text(head + "end_header\n" + "\n".join([" ".join(r) for r in rows] + lines[nv:]))
    print("ground vertices snapped to the edges of the ground that stays brushes:", moved)


def convex_overlap(p, q):
    """area and centre of the overlap of two convex polygons in x, y (Sutherland-Hodgman); the corners go
    through a convex hull first (a thin brush's face_polygon repeats corners, whose near-zero edges point
    anywhere)"""
    from scipy.spatial import ConvexHull, QhullError

    def area(r):
        return 0.5 * (r[:, 0] * np.roll(r[:, 1], -1) - np.roll(r[:, 0], -1) * r[:, 1]).sum()
    try:
        p, q = (r[:, :2][ConvexHull(r[:, :2]).vertices] for r in (p, q))  # counter-clockwise
    except (QhullError, ValueError):
        return 0.0, None
    out = list(p)
    for a, b in zip(q, np.roll(q, -1, 0)):
        if not out:
            break
        e, src, out = b - a, out, []
        side = [e[0] * (x[1] - a[1]) - e[1] * (x[0] - a[0]) for x in src]
        for k in range(len(src)):
            c, d, sc, sd = src[k], src[(k + 1) % len(src)], side[k], side[(k + 1) % len(src)]
            if sc >= 0:
                out.append(c)
            if (sc >= 0) != (sd >= 0):
                out.append(c + (d - c) * sc / (sc - sd))
    if len(out) < 3:
        return 0.0, None
    r = np.array(out)
    return abs(area(r)), r.mean(0)


def ground_under_ground(text):
    """the ground brushes with a top face that another ground face lies over (more than 16 units higher)
    anywhere: blendground.py's mesh is one triangulation in x, y, where the faces of two levels overlap only
    the upper is drawn, and it replaces a lower face that is less than a quarter under the upper (the shelter
    floor beside the crates at 562 2332 -192 had a sliver open to the canyon 130 units below)"""
    import mapfile
    faces = []
    for b in mapfile.world_brushes(text):
        for i, (nrm, d, sh) in enumerate(b.faces):
            if sh in GROUND and nrm[2] > 0.05:
                poly = mapfile.face_polygon(b, i)
                if len(poly) >= 3:
                    faces.append((b, np.array(nrm), d, poly))
    lo = np.array([f[3][:, :2].min(0) for f in faces])
    hi = np.array([f[3][:, :2].max(0) for f in faces])
    under = {}
    for k, (b, nrm, d, poly) in enumerate(faces):
        near = np.where((lo[:, 0] < hi[k, 0]) & (hi[:, 0] > lo[k, 0]) & (lo[:, 1] < hi[k, 1]) &
                        (hi[:, 1] > lo[k, 1]))[0]
        for j in near:
            bj, nj, dj, pj = faces[j]
            if bj.span == b.span:
                continue
            a, c = convex_overlap(poly, pj)
            if a < 4:
                continue
            z = (d - nrm[:2] @ c) / nrm[2]
            zj = (dj - nj[:2] @ c) / nj[2]
            if zj > z + 16:
                under[b.span] = b
                break
    return list(under.values())


def blendground_map(text, work):
    """the decompiled map for blendground.py with 1.1's clip ceilings (thin slabs over the canyons, which
    stop jumps onto the walls' ledges) as skip: blendground.py takes the ground under a clip brush that
    reaches 64 units above it as closed off, with more change allowed; and the ground brushes under other
    ground (ground_under_ground) with their ground shaders renamed (stone_to_sandK), so blendground.py keeps
    them as brushes; the same text length, so the brushes' places in the text stay those of the decompiled
    map"""
    import mapfile
    edits = {}
    for b in mapfile.world_brushes(text):
        v = b.verts()
        if set(b.shaders) == {"common/clip"} and len(v) and (v.max(0) - v.min(0))[2] <= 40 and \
                ((v.max(0) - v.min(0))[:2] > 200).all():
            edits[b.span] = b.text.replace(" common/clip ", " common/skip ")
    under = ground_under_ground(text)
    print("ground brushes under other ground, kept as brushes:", len(under))
    for b in under:
        edits[b.span] = b.text.replace("/stone_to_sand2", "/stone_to_sandK")
    out, last = [], 0
    for (a, z), t in sorted(edits.items()):
        assert len(t) == z - a
        out += [text[last:a], t]
        last = z
    out.append(text[last:])
    path = work / f"{NAME}_blendground.map"
    path.write_text("".join(out))
    return path


def base_edit(text, work):
    """the decompiled map without the alphaMod volumes, with the replaced ground's and the rock's faces unseen,
    a box of caulk around it and the author's credit"""
    import mapfile
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    g = json.loads((out / "blendground.json").read_text())
    world = mapfile.world_brushes(text)
    brushes = {b.span: b for b in world}
    remove = [tuple(s) for s in g["remove"]]
    tops = [tuple(s) for s in g["hide_tops"]]
    assert set(remove) | set(tops) <= set(brushes), "blendground.json was made from another map text"
    rock = [b for b in world if ROCK in b.shaders]
    assert len(rock) == COUNTS["rock"], len(rock)
    volumes = [b for b in world if set(b.shaders) & set(VOLUMES)]
    assert len(volumes) == COUNTS["volumes"], len(volumes)
    # the rock's faces unseen (cliffs.py's model lies in front of them); the replaced ground's tops too
    hidden = {}
    for s in tops:
        b = brushes[s]
        hidden[s] = hide_faces(b, {i for i, (n, _, sh) in enumerate(b.faces)
                                   if (sh in GROUND and n[2] > 0.05) or sh == ROCK})
    for b in rock:
        if b.span not in hidden and b.span not in remove:
            hidden[b.span] = hide(b.text, [ROCK])
    # the replaced ground brushes stay as they were for collision, all faces unseen (trans: the new ground
    # lies in and over them), each with a sealing caulk copy under the new ground
    seals = {s: seal(brushes[s]) for s in remove}
    print("ground brushes kept as sealing caulk under the new ground:", sum(1 for t in seals.values() if t))
    for s in remove:
        b = brushes[s]
        top = next(sh for n, _, sh in b.faces if sh in GROUND and n[2] > 0.05)
        kept = mapfile.FACE.sub(lambda m: m.group(0).replace(f" {m.group(10)} ", f" {HIDDEN}{top} ", 1), b.text)
        hidden[s] = kept + ("\n" + seals[s] if seals[s] else "")
    # 1.1's alphaMod volumes would set the alpha of the new models' vertices too (the ground has 1.1's alpha);
    # those at the corners of the ground that stays brushes (under the ledges and in the caves) stay, cut to a
    # few units around the corner's height, or that ground loses the rock at the walls' feet
    done = {s for s in remove} | set(tops)
    corners = np.vstack([b.face_verts(i) for b in world if b.span not in done
                         for i, (n, _, sh) in enumerate(b.faces) if sh in GROUND and n[2] > 0.05])
    kept = {}
    for b in volumes:
        v = b.verts()
        lo, hi = v.min(0), v.max(0)
        inside = corners[((corners >= lo) & (corners <= hi)).all(1)]
        if len(inside):
            sh = next(x for x in b.shaders if x in VOLUMES)
            kept[b.span] = box_brush([*lo[:2], inside[:, 2].min() - 4], [*hi[:2], inside[:, 2].max() + 4], sh)
    print("alphaMod volumes kept at the corners of ground that stays brushes:", len(kept))
    hidden.update(kept)
    text = replace_brushes(text, [b.span for b in volumes if b.span not in kept], hidden)
    # unseen trans brushes don't seal the map: a box of caulk around everything keeps it closed, flush with
    # the outermost brushes
    v = np.vstack([b.verts() for b in world if len(b.verts())])
    at = end_of_world(text)
    text = text[:at] + box_hull(v.min(0), v.max(0), 16) + text[at:]
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    return text.replace(old, f'"message" "{MESSAGE}"', 1)


def models(work):
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_decompiled.map"
    bsp = work / f"orig/{NAME}.bsp"
    text = mended(src.read_text(), bsp)
    src = work / f"{NAME}_mended.map"
    src.write_text(text)
    blender(work, "lostmodels", dict(LOST, bsp=str(bsp), map=str(src), out=str(out)))
    leaves_up(out)
    blender(work, "blendground", dict(BLENDGROUND, map=str(blendground_map(text, work)), out=str(out)))
    snap_to_kept(text, out)
    blender(work, "cliffs", dict(CLIFFS_CFG, map=str(cliffs_map(text, work)), out=str(out), paks=PAKS,
                                 bsp=str(bsp)))
    shutil.copy(out / "cliffs.ply", work / "cliffs_raw.ply")  # cliffs.py's own, for trying the steps below
    clear_rock(text, out / "cliffs.ply")
    # where players are, the rock back to 1.1's walls (dm_mine's clearance(): cliffs.py's push and foot put it 2 to
    # 5 units in front of them at body height, up to 28 at a wall's foot; ~/tmp/sgmaps/mine/clr/clear.py), and over
    # the players' heads at most ROCK_HIGH units out: the full push closed the narrow slits between the walls' tops
    # (the sky slit in "west", 26 units wide in 1.1)
    import mapfile
    rock = [b for b in mapfile.world_brushes(text) if ROCK in b.shaders and len(b.verts())]
    # (the floors as cliffs.py's input has them: the blend shaders, see-through for the paks' scripts, as sand)
    floors = (work / f"{NAME}_cliffs.map").read_text()
    solids = mine().solid_brushes(floors, PAKS, (SKY, SKY_INPUT))
    cfg = dict(mine().CLEAR, high=ROCK_HIGH, gap=ROCK_GAP, drop=None)  # no stairs of rock here
    mine().clearance(out / "cliffs.ply", rock, solids, CLIFFS_CFG["tex"], cfg)
    # the wheels: the coaches' lost discs, added to the worldspawn's end (the decompiled map's brushes keep
    # their places in the text); the clip brushes 1.1 put around the gold coach's wheels as caulk, or wheels.py
    # takes them for the brush rims of 1.1's wagons and the wheels for as big as they are (the map is only
    # wheels.py's: its spans are used nowhere else)
    at = end_of_world(text)
    lost = (out / "lost_discs.map").read_text()
    lost = lost[lost.index("\t// brush"):lost.rindex("}")]
    wheels_map = (text[:at] + lost + text[at:]).replace(" common/clip ", " common/caulk ")
    (work / f"{NAME}_wheels.map").write_text(wheels_map)
    blender(work, "wheels", dict(WHEELS, map=str(work / f"{NAME}_wheels.map"), out=str(out)))
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(text, work))
    blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=PAKS, fields=None))
    bld = json.loads((out / "buildings.json").read_text())
    gone = [cull_outside_obj(out / m["model"], bsp) for m in bld["models"]]
    print("buildings: dropped %d of %d triangles outside the map" % tuple(map(sum, zip(*gone))))


def edit(text, work):
    import mapfile
    text = base_edit(mended(text, work / f"orig/{NAME}.bsp"), work)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    bld = json.loads((out / "buildings.json").read_text())
    wheels = json.loads((out / "wheels.json").read_text())
    assert wheels["report"]["wheels"] == COUNTS["wheels"] and not wheels["report"]["rim_brushes"], wheels["report"]
    spans = {tuple(s) for s in bld["brushes"]}
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    hidden = {s: hide(brushes[s].text, {x for x in brushes[s].shaders if not x.startswith("common/")})
              for s in spans}
    text = replace_brushes(text, [], hidden)
    old = '"_minlight" "10"'
    assert old in text
    text = text.replace(old, f'"_minlight" "{MINLIGHT}"\n"_mingridlight" "{MINGRIDLIGHT}"', 1)
    # compile-only shaders of the hidden brushes: solid and unseen. The replaced ground's are trans (the new
    # ground lies in and over them; their caulk copies seal the map), the rock's opaque (its brushes seal the
    # map and shade it as in 1.1; the model lies 1 to 30 units in front of them); the rest are trans with no
    # shadow (the models cast it)
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / "sgmaps_comanchecanyon.shader").write_text(GAME_SHADERS)
    (scripts / f"aa_{NAME}_sky.shader").write_text(SKY_COMPILE)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n" + ("" if s == HIDDEN + ROCK else "\tsurfaceparm trans\n") +
        "}\n" for s in used))
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    ground = json.loads((out / "blendground.json").read_text())
    ents = [dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}", _receiveshadows="1")
            for m in ground["models"]]
    # the rock model casts the canyons' shade: the unseen rock brushes cast next to none under today's q3map2
    # (with the model's _castshadows 0 the floor came out at 4.4 times 1.1's light, br_durango's choice)
    ents.append(dict(lit, model=f"{path}/cliffs.ply", _remap=f"*;{CLIFFS}", _receiveshadows="1"))
    lost = json.loads((out / "lostmodels.json").read_text())
    lo, hi = COUNTS["lost_tris"]
    assert lo < lost["report"]["tris_total"] < hi and lost["report"]["discs"] == COUNTS["wheels"], lost["report"]
    for m in lost["models"]:
        leaves = m["shader"] == "sg_plant/plant_orange_brown"
        name = LEAVES if leaves else m["shader"]
        sh = name if name.startswith(("textures/", "models/")) else "textures/" + name
        # 1.1 lit its triangle soups by vertex, its planar model surfaces with lightmaps
        vertex = (m["soup"] and not leaves) or m["shader"] in VERTEX_LIT
        if leaves:
            ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;{sh}", _castshadows="0"))
            continue
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;{sh}", spawnflags="0" if vertex else "4",
                         _castshadows="0" if m["shader"] in FLAME_PARTS else "1"))
    for m in bld["models"] + wheels["models"]:
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}"))
    assert len(lost["lights"]) == COUNTS["flames"], lost["lights"]
    flames = {tuple(int(round(c)) for c in q): q for q in lost["lights"]}
    assert set(flames) == set(FLAMES), set(flames) ^ set(FLAMES)
    for k, (dx, dy, dz, v) in FLAMES.items():
        if v:
            ents.append(dict(FLAME, classname="light", origin="%d %d %d" % (k[0] + dx, k[1] + dy, k[2] + dz),
                             light=str(v)))
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    return text


def package(work, out):
    """the game shaders go into the package with the map"""
    (out / "scripts").mkdir(exist_ok=True)
    shutil.copy(work / "base/smokinguns/scripts/sgmaps_comanchecanyon.shader", out / "scripts")
