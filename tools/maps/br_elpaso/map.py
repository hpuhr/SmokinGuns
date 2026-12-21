"""br_elpaso ("El Paso - By DeadKennedy"): the steps tools/maps/build.py runs for this map (1.1 has no dm_
variant).

A town for bank robbery in a desert valley under a rock-mountain sky: two long rows of wooden houses, a
brick block and a hotel along the main street, a grey plaster bank with a paved yard in the south, a railway
along the west edge where the red team starts, the blue team at the east end. The ground is one GenSurf-like
height field of 94 brushes (sg_hrl/sand_elpaso1_hrl, 1.1's sand with its own 1024 lightmap): it becomes a
smoothed, finely noised mesh with 1.1's other El Paso sand (yellower) faintly blended in rare broad
patches (terrain.py); 1.1's brushes stay the collision, so the seen ground keeps within a few units of them. The
opaque brushwork of the houses, the bank and the brick block becomes bevelled models with trim boards around
doors and windows and on corners, raised crate frames and weathered roofs; the wagons' flat wheels become
modelled ones. The railway, 1.1's brush plants, doors, windows (func_breakable) and all other entities keep
their brushes and keys. Brushes a model replaces stay as unseen collision. The lamps of the hotel, the saloon
and the bank light by light entities (LAMPS), the light's floor is raised to 1.1's (MINLIGHT). The original
author stays credited in the map's message.
"""
import json, os, shutil, subprocess

from pathlib import Path

import numpy as np

NAME = "br_elpaso"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
BPY = os.environ.get("BPY_PYTHON", str(Path.home() / "tools/stunts_remaster/env/bin/python"))
SG11 = Path(os.environ.get("SG11", "/usr/games/smokinguns"))
PAKS = [str(SG11 / "smokinguns/sg_pak0.pk3"), str(SG11 / "smokinguns/included_fanpak0.pk3")]
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "El Paso - By DeadKennedy"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
COUNTS = {"ground": 94, "wheels": 20, "lost_tris": 2663}

# the ground: 1.1's height field (128 units per repeat of its 512 image), smoothed across its big facets and
# finely noised; players walk on all of it but the railway's strip behind 1.1's clip in the west, and 1.1's
# brushes stay the collision, so the change is at most `limit` units
SHADER = "sg_hrl/sand_elpaso1_hrl"
GROUND = "textures/sg_sand/sgmaps_elpaso_ground"
TERRAIN = {
    "shader": SHADER, "brushes": "any", "texsize": [128, 128],
    "step": 16, "sigma": 64, "limit": 6, "limit_out": 6, "lock_blend": 96,
    # wavelength, amplitude on flat ground, on slopes (units)
    "noise": [[700, 2.5, 6], [300, 1.5, 3], [110, 0.8, 1.5], [40, 0.4, 0.6]], "noise_out": 1.0,
    "tris": 20000, "clip_tris": 2000, "clip_step": 64,
    # 1.1's darker, yellower sand in rare broad patches, at most BLEND_MAX strong (1.1's street is pale
    # all over; a fifth at full strength turned whole stretches of it orange)
    "blend": {"noise": [[1200, 1.0], [450, 0.6], [160, 0.3]], "slope": 0.2, "outside": 0,
              "bias": 1.8, "softness": 0.3, "max_edge": 96, "tol": 0.12},
}
# the second sand at most at this weight: at full weight a patch stood out as an orange blob on 1.1's pale
# street, at 0.6 a patch still turned the street in front of the hotel orange; at 0.3 it only tints the sand
BLEND_MAX = 0.3
# (1.1's ground shader doubles its lightmap, q3map_lightmapBrightness 2, because its compile drew it as a
# plain texture stage, which no engine scales by overbright; the model's shader has a real lightmap stage,
# which Daemon scales: without the doubling its lightmap is 0.58 of 1.1's and looks as 1.1 did, with it the
# sand came out white)
# (the lowered caulk copies of the ground brushes keep the map's underground structural: hidden brushes are
# trans, and a visible mesh never dips more than limit below the old tops)
SEAL_DEPTH = 16

# 1.1's baked models (lostmodels.py): the houses at the east end, built at an angle, and a few doors, windows
# and boards elsewhere were triangles without brushes in 1.1's BSP (their collision is boxes of caulk and
# weapclip), so decompiling loses them; they come back as they were, lightmapped. Left out: 1.1's own ground,
# which shows up under its compile-made shader name (the terrain replaces it).
LOST = {"drop": ["br_elpaso/014F3441102FE5F4D702F9DF4ABBB5EA"], "remap": {}, "full_names": True}

# roofs (up faces, ranked by area high up): (1.1 shader, weathered copy, normal map or None)
# no normal map on planks1b, crate2 and wood29b: on the large roofs and floors they drew light and dark facets
# along the triangles of the weathering grid (normal-map audit, /home/sk/tmp/sgmaps/normals/elpaso/)
ROOFS = [("sg_wood2/Wood_Wood3", "sg_wood2/sgmaps_elpaso_wood3", "textures/sg_wood2/Wood_Wood3_norm"),
         ("sg_wood2/wood_wood13b", "sg_wood2/sgmaps_elpaso_wood13b", "textures/sg_wood2/wood_wood13b_norm"),
         ("sg_wood2/wood_planks1b", "sg_wood2/sgmaps_elpaso_planks1b", None),
         ("sg_wood1/wood_crate", "sg_wood1/sgmaps_elpaso_crate", "textures/sg_wood1/wood_crate_norm"),
         ("sg_wood2/wood_wood15", "sg_wood2/sgmaps_elpaso_wood15", "textures/sg_wood2/wood_wood15_norm"),
         ("sg_wood1/wood_gibwood", "sg_wood1/sgmaps_elpaso_gibwood", "textures/sg_wood1/Wood_Gibwood_norm"),
         ("sg_wood1/wood_crate2", "sg_wood1/sgmaps_elpaso_crate2", None),
         ("sg_wood2/wood_wood27", "sg_wood2/sgmaps_elpaso_wood27", None),
         ("sg_wood2/wood_wood17b", "sg_wood2/sgmaps_elpaso_wood17b", None),
         ("sg_wood2/wood_wood29c", "sg_wood2/sgmaps_elpaso_wood29c", "textures/sg_wood2/wood_wood29c_norm"),
         ("sg_wood2/wood_wood29b", "sg_wood2/sgmaps_elpaso_wood29b", None)]

# the bank's plinth (shader, lowest corner, highest corner): its top is caulked (base_edit)
PLINTH = ("sg_dirt/dirt_wall3f", (-192, -488, -80), (608, 320, -64))

# the railway (sleepers, rails, its bed) stays brushes
RAILWAY = ["sg_sand/sand_sand4c", "sg_wood1/wood_ladder1b", "sg_metal/metal_mat1"]

BUILDINGS = {
    "bevel_min_edge": 16, "fast_occlusion": True, "position_seed": True,
    "skip_shaders": [SHADER] + RAILWAY,
    "not_occluders": ["common/weapclip", "common/nodraw", "common/ladder", "common/donotenter"],
    # the six leaning fence boards at the east end stay brushes: as wall planks they got corner boards and trim
    "skip_boxes": [[[3200, 130, -96], [3370, 250, 80]]],
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank (dm_fort's)
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117},
    "window": r"window", "door": r"door",
    "wall": r"^sg_wood",
    "not_wall": r"crate1|crate3|door|window|roof|furniture|coach|cartwheel|ladder|fence|filling|shelf|books|food|"
                r"tree|safe|elpaso|bed|gib",
    "weather": {"shaders": {a: b for a, b, _ in ROOFS}, "min_up": 0.3,
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3},
    # crate1 paints a frame and a brace (dm_fort's measurements), crate3 a frame of wider posts and rails
    # (dm_newtown's); wood_crate and wood_crate2 are plain planks here (walls, roofs)
    "crates": {"shaders": ["sg_wood1/wood_crate1", "sg_wood1/wood_crate3"],
               "layout": {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]],
                          "brace_width": 0.085, "depth": 0.04},
               "layouts": {"sg_wood1/wood_crate3": {"post": 0.164, "rail": 0.16, "depth": 0.04}}},
}

# joekari's painted wheel (12 spokes) as in dm_fort; layout measured on wood_wheel1_trans
CARTWHEEL = "sg_metal/metal_cartwheel"
WHEEL = "joekari_wood/sgmaps_elpaso_wheel1"
WHEELS = {
    "brush_shader": CARTWHEEL, "position_seed": True,
    "face_shader": WHEEL, "edge_shader": WHEEL + "_edge",
    "layout": {"rim": 0.81, "hub": 0.28, "nut": 0.1, "spoke_width": 0.09,
               "spokes": [12.0, 45.8, 74.2, 106.7, 131.75, 165.8, 192.25, 224.75, 253.2, 284.7, 312.2, 344.1],
               "tex_centre": [0.5011, 0.502], "tex_radius": 0.503},
    "width": 0.12, "segments": 40,
}

# (no scattered plants: crossed cards of 1.1's dry plants came out as black specks under Daemon's deluxe
# shading, and with their normals turned up as pale grey ones, the HD images' transparent texels being white;
# 1.1 had none on the open sand, its own brush plants stay)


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


GAME_SHADERS = f"""// tools/maps/br_elpaso/map.py: shaders of the rebuilt br_elpaso
{GROUND}
{{
	qer_editorimage textures/sg_sand/sand_elpaso1.jpg
	surfaceparm dust
	q3map_shadeAngle 75
	{{
		diffuseMap textures/sg_sand/sand_elpaso1
	}}
	{{
		diffuseMap textures/sg_sand/sand_elpaso3
		blendFunc blend
		alphaGen vertex
	}}
}}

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
""" + "".join(roof_shader(new, old, norm) for old, new, norm in ROOFS)

# compile-only (loaded before the pk3's shaders, never packaged): the bank's and the houses' windows
# (func_breakable brushes of sg_glass/glass_glass) light nothing in 1.1's lightmaps, but today's q3map2 lights
# the wall around each from the shader's q3map_surfacelight 600: the same shader without it
GLASS_COMPILE = """textures/sg_glass/glass_glass
{
	qer_editorimage textures/sg_glass/glass_glasstex.tga
	qer_trans 0.7
	surfaceparm nolightmap
	surfaceparm trans
	{
		map textures/effects/sg_tinfx.tga
		tcGen environment
		blendfunc GL_ONE GL_ONE
	}
}
"""

# compile-only too: the lamps (sg_glass/glass_lamp, 7 in the world and 10 func_flare brushes) without their
# q3map_surfacelight; each gets a light entity instead (LAMPS). q3map2 lights nothing from brush entities'
# faces, and the world's lamps lit only a small hot circle on the wallpaper around each, where 1.1 lit the
# rooms broadly and warmly
GLASS_COMPILE += """
textures/sg_glass/glass_lamp
{
	qer_editorimage textures/sg_glass/glass_lamp.tga
	{
		map $lightmap
		rgbGen identity
	}
	{
		map textures/sg_glass/glass_lamp.tga
		blendFunc GL_DST_COLOR GL_ZERO
		rgbGen identity
	}
	{
		map textures/sg_glass/glass_lamp.blend.tga
		blendfunc GL_ONE GL_ONE
	}
}
"""

# the lamps' lights: linear with a long fade (they light a room evenly, as 1.1 did), 12 units in front of a
# wall lamp, in the middle of a hanging one; strength per lamp so the surfaces within 160 units come out
# about as bright as in 1.1's lightmaps (~/tmp/sgmaps/elpaso/lampcheck.py); the colour is 1.1's light above
# its floor in the lamp rooms; 0: none of these (the saloon gallery's two lamps light by POINT_LAMPS).
# {lamp brush centre: strength}
LAMP_COLOUR = "1 0.8 0.45"
LAMPS = {(1368, 744, 184): 20,  # the bank's entrance
         (1584, 1000, 336): 38, (1584, 704, 336): 54, (1584, 856, 336): 44,  # the hotel's corridors
         (1584, 1000, 184): 56, (1584, 856, 184): 56, (1584, 704, 184): 38,
         (-478, 832, 224): 4, (-1068, 990, 224): 61, (-1068, 862, 224): 52,  # the saloon's gallery
         (-974, 724, 224): 0, (-702, 724, 224): 0,
         (-554, 1136, 48): 65, (-558, 720, 48): 20, (-766, 720, 48): 57,  # and its bar
         (-1072, 942, 48): 24, (-1072, 822, 48): 58}
# three lamps whose light was missing: the gallery's two wall lamps over the saloon (LAMPS 0) and the bank's
# entrance (20, linear, lit its wall 30 against 1.1's 65): 1.1 lit a bright circle on the wallpaper round each
# (red 240 within 32 units, 65-84 at 32-64, 31-33 at 64-96; the build 17-33). A point light each, 8 units out
# from the lamp's front, falls off as steeply as 1.1's circle; 45 gave 0.8-0.9 of it at 32-64 units
# (~/tmp/sgmaps/lights_audit/ep) {position: strength}
POINT_LAMPS = {(-702, 740, 224): 52, (-974, 740, 224): 45, (1368, 724, 184): 55}
# the light's floor: with 1.1's _minLight 14 the faces in shade (down, N, W) came out at half of 1.1's light
# above the floor; 17 brings every facing to 0.90-1.10 of 1.1 (19 made them 1.2-1.5)
MINLIGHT = "17"

# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {GROUND: "textures/" + SHADER,
               **{"textures/" + b: "textures/" + a for a, b, _ in ROOFS},
               "textures/" + WHEEL: "textures/" + CARTWHEEL, "textures/" + WHEEL + "_edge": "textures/" + CARTWHEEL}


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


def box_brush(lo, hi, shader="common/caulk", num=0):
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    planes = [((x0, 0, 0), (x0, 1, 0), (x0, 0, 1)), ((x1, 0, 0), (x1, 0, 1), (x1, 1, 0)),
              ((0, y0, 0), (0, y0, 1), (1, y0, 0)), ((0, y1, 0), (1, y1, 0), (0, y1, 1)),
              ((0, 0, z0), (1, 0, z0), (0, 1, z0)), ((0, 0, z1), (0, 1, z1), (1, 0, z1))]
    faces = "\n".join("\t\t" + " ".join(f"( {a:.3f} {b:.3f} {c:.3f} )" for a, b, c in pl) +
                      f" {shader} 0 0 0 0.5 0.5 0 0 0" for pl in planes)
    return f"\t// brush {num}\n\t{{\n{faces}\n\t}}\n"


def feet(out):
    """box brushes under 1.1's baked models (lostmodels.py) where they reach down to the ground: terrain.py
    keeps the old ground height under brushes, so the east houses neither float nor sink (dm_nonamecity's,
    per surface; the shader is only a name for terrain.py: any but a tool shader locks)"""
    from terrain import read_obj
    boxes = []
    for m in json.loads((out / "lostmodels.json").read_text())["models"]:
        v, f = read_obj(out / m["model"])
        for tri in f:
            p = v[tri]
            low = p[p[:, 2] < p[:, 2].min() + 8]
            boxes.append((low.min(0) - [1, 1, 0], low.max(0) + [1, 1, 8]))
    return "".join(box_brush(a, z, "sgmaps_lock/model", 90000 + k) for k, (a, z) in enumerate(boxes)), len(boxes)


def lowered(brush, depth, num):
    """a caulk copy of a ground brush with its tops depth units lower (structural, under the seen ground)"""
    import mapfile
    k = -1

    def sub(m):
        nonlocal k
        k += 1
        g = [float(x) for x in m.groups()[:9]]
        dz = depth if brush.faces[k][0][2] > 0.05 else 0
        pts = " ".join(f"( {g[3 * q]:g} {g[3 * q + 1]:g} {g[3 * q + 2] - dz:g} )" for q in range(3))
        return pts + " common/caulk" + m.group(0)[m.end(10) - m.start():]
    body = mapfile.FACE.sub(sub, brush.text)
    return body.replace(body[:body.index("{")], f"\t// brush {num}\n\t", 1)


def lamps(text):
    """{(x, y, z) of a glass_lamp brush's centre: where its light goes}"""
    import re
    import mapfile
    out = {}
    for e in re.split(r"(?=// entity \d+\n)", text)[1:]:
        if not ('"worldspawn"' in e[:200] or '"func_flare"' in e[:200]):
            continue
        for m in mapfile.BRUSH.finditer(e):
            b = mapfile.Brush(m.group(0), (m.start(), m.end()))
            if "sg_glass/glass_lamp" not in b.shaders:
                continue
            v = b.verts()
            c = (v.min(0) + v.max(0)) / 2
            # a wall lamp's back (its one upright face of another shader) is on the wall
            back = [n for n, _, sh in b.faces if sh != "sg_glass/glass_lamp" and abs(n[2]) < 0.1]
            p = c - back[0] * (abs((v.max(0) - v.min(0)) / 2 @ back[0]) + 12) if back else c
            out[tuple(np.round(c, 1))] = np.round(p, 1)
    return out


def caulk_up(brush_text):
    """the brush's faces that face straight up caulked (unseen, the brush stays as it was)"""
    import mapfile

    def sub(m):
        g = np.array([float(x) for x in m.groups()[:9]]).reshape(3, 3)
        n = np.cross(g[2] - g[0], g[1] - g[0])
        if n[2] < 0.999 * np.linalg.norm(n):
            return m.group(0)
        return m.group(0)[:m.start(10) - m.start()] + "common/caulk" + m.group(0)[m.end(10) - m.start():]
    return mapfile.FACE.sub(sub, brush_text)


def base_edit(text, work):
    """the decompiled map with the ground's tops unseen (and a lowered caulk copy of each ground brush), the
    wheels' discs gone, what stood on the old ground sunk 16 units into it and the author's credit"""
    import mapfile
    from terrain import is_ground, sink_grounded
    brushes = mapfile.world_brushes(text)
    ground = [b for b in brushes if is_ground(b, SHADER, True)]
    assert len(ground) == COUNTS["ground"], len(ground)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    discs = [b for b in brushes if CARTWHEEL in b.shaders]
    assert len(discs) == COUNTS["wheels"], len(discs)
    rims = {tuple(s) for s in json.loads((out / "wheels.json").read_text())["rims"]}
    rims = [b for b in brushes if b.span in rims]
    every = [mapfile.Brush(m.group(0), (m.start(), m.end())) for m in mapfile.BRUSH.finditer(text)]
    skip = {b.span for b in ground + discs + rims}
    F = dict(np.load(out / "terrain_fields.npz"))
    swap = sink_grounded([b for b in every if b.span not in skip], F)
    print("sunk into the ground:", len(swap))
    for b in rims:
        swap[b.span] = hide(b.text, {x for x in b.shaders if not x.startswith("common/")})
    for b in ground:
        swap[b.span] = hide(b.text, [SHADER])
    # the bank's plinth: its top lies at the old ground's height under the yard and the steps, so where the
    # ground brushes no longer hide it (they are unseen now) it z-fought with the terrain in front of the steps
    plinth = [b for b in every if PLINTH[0] in b.shaders and np.allclose(b.verts().min(0), PLINTH[1])
              and np.allclose(b.verts().max(0), PLINTH[2])]
    assert len(plinth) == 1, len(plinth)
    swap[plinth[0].span] = caulk_up(swap.get(plinth[0].span, plinth[0].text))
    text = replace_brushes(text, [b.span for b in discs], swap)
    seal = "".join(lowered(b, SEAL_DEPTH, 95000 + k) for k, b in enumerate(ground))
    at = end_of_world(text)
    text = text[:at] + seal + text[at:]
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    text = text.replace(old, f'"message" "{MESSAGE}"', 1)
    assert '"_minLight" "14"' in text
    return text.replace('"_minLight" "14"', f'"_minLight" "{MINLIGHT}"', 1)


def weaken(ply, k):
    """the second sand's vertex alpha (terrain.ply's last vertex property) times k"""
    lines = ply.read_text().splitlines(True)
    nv = int(next(l for l in lines if l.startswith("element vertex")).split()[2])
    at = lines.index("end_header\n") + 1
    for i in range(at, at + nv):
        p = lines[i].split()
        p[-1] = str(round(int(p[-1]) * k))
        lines[i] = " ".join(p) + "\n"
    ply.write_text("".join(lines))


def models(work):
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_decompiled.map"
    blender(work, "lostmodels", dict(LOST, bsp=str(work / f"orig/{NAME}.bsp"), map=str(src), out=str(out)))
    # the ground's height stays where 1.1's baked models stand on it
    text = src.read_text()
    lock, n = feet(out)
    print("feet:", n)
    at = end_of_world(text)
    locked = work / f"{NAME}_terrain.map"
    locked.write_text(text[:at] + lock + text[at:])
    blender(work, "terrain", dict(TERRAIN, map=str(locked), out=str(out)))
    blender(work, "wheels", dict(WHEELS, map=str(src), out=str(out)))
    weaken(out / "terrain.ply", BLEND_MAX)
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(src.read_text(), work))
    blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=PAKS,
                                    fields=str(out / "terrain_fields.npz")))


def edit(text, work):
    import mapfile
    lights = lamps(text)
    assert sorted(lights) == sorted(LAMPS), sorted(lights)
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
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it)
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / "sgmaps_elpaso.shader").write_text(GAME_SHADERS)
    (scripts / f"aa_{NAME}_glass.shader").write_text(GLASS_COMPILE)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n\tsurfaceparm trans\n}}\n" for s in used))
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    ents = [dict(lit, model=f"{path}/terrain.ply", _remap=f"*;{GROUND}", _receiveshadows="1")]
    lost = json.loads((out / "lostmodels.json").read_text())
    assert lost["report"]["tris_total"] == COUNTS["lost_tris"], lost["report"]
    assert not any(m["soup"] for m in lost["models"])  # (all planar: 1.1 lightmapped them)
    # (full_names: a shader outside textures/ would keep its whole name; here all are in textures/)
    for m in lost["models"]:
        sh = m["shader"] if m["shader"].startswith(("textures/", "models/")) else "textures/" + m["shader"]
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;{sh}"))
    for m in bld["models"] + wheels["models"]:
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}"))
    for c, (x, y, z) in lights.items():
        if LAMPS[c]:
            ents.append({"classname": "light", "origin": f"{x:g} {y:g} {z:g}", "light": str(LAMPS[c]),
                         "_color": LAMP_COLOUR, "spawnflags": "1", "fade": "0.12"})
    for (x, y, z), v in POINT_LAMPS.items():
        ents.append({"classname": "light", "origin": f"{x} {y} {z}", "light": str(v), "_color": LAMP_COLOUR})
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    return text


def package(work, out):
    """the game shaders go into the package with the map"""
    (out / "scripts").mkdir(exist_ok=True)
    # written here rather than copied from the edit stage, so a shader-only change needs only --from package
    (out / "scripts" / "sgmaps_elpaso.shader").write_text(GAME_SHADERS)
