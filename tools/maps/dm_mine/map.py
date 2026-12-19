"""dm_mine ("The Golddiggers' Town - by DeadKennedy"): the steps tools/maps/build.py runs for this map (1.1 has
no br_ variant).

A gold diggers' town of plank houses in a red rock canyon in the late sun, a narrow-gauge railway along the east
wall down to a camp in the south, and under the western rock a mine of lamp-lit tunnels on three levels. The
canyon's walls and the mine's tunnels are about 290 flat slabs of 1.1's sg_stone/stone_rock4d; they become one
mesh pushed out by layered noise (cliffs.py), little in the tunnels, where a player's eye can be near the wall,
with a gentle foot into the town's earth; the rock brushes stay the unseen collision and cast the rock's
shadow. The ground is large flat brushes of 1.1's cracked earth (sg_dirt/dirt_brown3); their tops become one
model on the old faces with the earth of the same set (dirt_brown2) blended in broad patches against the tiling
(ground.py); where that earth tops thin rock slabs (the town's floor over the mine) the slabs count as ground for
the rock's foot and their rock faces (the tunnels' ceilings) stay 1.1's. The opaque brushwork of the houses becomes bevelled models with trim boards around doors and windows
and on wooden corners, raised crate frames and weathered roofs. The lamps (sg_glass/glass_lamp, in the world
and as func_flare brushes) get a light entity each, calibrated per lamp against 1.1's lightmaps. The water
troughs, the plants, the mine's wheel, the windows and doors (func_breakable, func_door) and all other entities
keep their brushes and keys; the patches cast no shadow, as in 1.1's compile. 1.1's light (compiled with a gamma,
it seems) comes back through _minLight and a compile-only copy of the sky shader. Brushes a model replaces stay as unseen collision. The original author stays
credited in the map's message.
"""
import importlib.util, json, re, shutil

import numpy as np
from pathlib import Path

NAME = "dm_mine"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
SG11 = Path("/usr/games/smokinguns")
PAKS = [str(SG11 / "smokinguns/sg_pak0.pk3"), str(SG11 / "smokinguns/included_fanpak0.pk3")]
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "The Golddiggers' Town - by DeadKennedy"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
COUNTS = {"rock": 285, "ground": 63, "lamps": 37, "patches": 103}


def recipe(name):
    """another map's recipe, for its helpers (loaded by path, as br_mexico loads br_elpaso's)"""
    spec = importlib.util.spec_from_file_location(f"map_{name}_helpers", TOOLS / f"{name}/map.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


C = recipe("br_cobber")    # blender, hide, hide_faces, replace_brushes, box_hull, ground_shader, roof_shader
F = recipe("br_farm")      # cull_outside (botclip volumes count as inside), unfoot
E = recipe("br_elpaso")    # lamps

# the canyon's walls and the mine: one mesh around the rock brushes (and the ground and houses they meet), pushed
# out by broad bulges, strata and grain; near the ground and the houses, where players walk, at most low units off
# the brushes, which stay the collision, and where a player's eye can be near the rock (the tunnels) at most
# reach's max. 1.1's own image again in broad patches, shifted against its repeats. 1.1 textured the rock at scale
# 0.5 (about half the seen faces) and 0.25: one scale for the mesh, the larger
ROCK = "sg_stone/stone_rock4d"
CLIFFS = "textures/sg_stone/sgmaps_mine_rock4d"
GROUND_SHADER = "sg_dirt/dirt_brown3"
CLIFFS_CFG = {
    "name": "cliffs", "shaders": [ROCK], "voxel": 6, "iso": 2.5, "keep": 9,
    "displace": {"noise": [[220, 150, 1.0], [360, 20, 0.8], [60, 36, 0.45], [20, 9, 0.2]],
                 "amp": 26, "low": 5, "near": [4, 32, 64, 160],
                 "reach": {"eye": 15, "floor": [30, 72], "max": 6, "fade": 48}},
    "tex": {"size": [234, 355], "tex": [0, 0, 0, 0.5, 0.5]},
    "blend": {"noise": [[600, 1.0], [220, 0.6], [80, 0.25]], "bias": 0.2, "softness": 0.35},
    "tris": 120000,
    # a gently sloped foot into the earth, not the rock face standing on it in teeth (br_durango's 40 / 7)
    "foot": {"shaders": [GROUND_SHADER], "radius": 40, "sink": 7},
}

# the ground: 1.1's cracked earth with the earth of the same set in broad patches (the cracks repeat every 256
# units at 1.1's scale 0.5)
GROUND = "sg_dirt/sgmaps_mine_ground"
GROUND_SECOND = "sg_dirt/dirt_brown2"
GROUND_CFG = {"name": "ground", "shaders": [GROUND_SHADER], "cell": 48, "smooth": 40,
              "blend": {"noise": [[700, 1.0], [260, 0.6], [90, 0.3]], "bias": 0.7, "softness": 0.3}}

# sloped roofs (ranked by area): (1.1 shader, weathered copy, normal map or None)
ROOFS = [("sg_wood2/wood_wood13b", "sg_wood2/sgmaps_mine_wood13b", None),
         ("sg_wood1/wood_roof1", "sg_wood1/sgmaps_mine_roof1", None),
         ("sg_wood1/wood_roof1g", "sg_wood1/sgmaps_mine_roof1g", None)]

BUILDINGS = {
    "bevel_min_edge": 16, "fast_occlusion": True, "position_seed": True,
    # the ground and the rock stay brushes (their tops and rock faces unseen, models in front)
    "skip_shaders": [GROUND_SHADER, ROCK],
    "not_occluders": ["common/weapclip", "common/nodraw", "common/ladder", "common/donotenter"],
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank (dm_fort's)
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117, "min_corner_face": 6},
    "window": r"window", "door": r"door",
    "wall": r"^sg_wood",
    "not_wall": r"crate|door|window|roof|furniture|coach|cartwheel|ladder|fence|filling|shelf|books|food|tree|"
                r"gib|genstore|sheriff|saloon|keepout",
    "weather": {"shaders": {a: b for a, b, _ in ROOFS}, "min_up": 0.3,
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3},
    # crate1 paints a frame and a brace (dm_fort's measurements), crate3 a frame (dm_newtown's); wood_crate and
    # wood_crate2 are plain planks here (the houses' walls); cratec paints two bands (br_durango's)
    "crates": {"shaders": ["sg_wood1/wood_crate1", "sg_wood1/wood_crate3"], "tiles_11": True,
               "layout": {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]],
                          "brace_width": 0.085, "depth": 0.04},
               "layouts": {"sg_wood1/wood_crate3": {"post": 0.164, "rail": 0.16, "depth": 0.04}}},
    "bands": {"sg_wood1/wood_cratec": {"t": [[0.197, 0.305], [0.697, 0.805]], "depth": 0.04}},
}

# the lamps (sg_glass/glass_lamp brushes in the world and func_flare brushes, 37 places): q3map2 lights nothing from
# brush entities' faces, so all go without q3map_surfacelight while compiling (read only by q3map2, never shipped)
# and each gets point lights beside its glass sides (lamp_lights; the mine's boxes sit on the ceilings, and 1.1's
# pool on the ceiling around them needs the light at the box: a light under the box left the ceiling dark), the
# lamp's strength split among them. Strength per lamp so that the surfaces seen from under the lamp (rays in 200
# directions, ~/tmp/sgmaps/mine/lampprobe.py and cal.py, dm_dry's method) get as much above the build without lamps
# as 1.1's lightmaps have there; an average of the lightmap within 96 units (counting the hidden brush faces behind
# the models) had called 9 lamps dark and the mine's ceilings came out without their pools. Linear lights (br_elpaso's)
# reached across the tunnels and lit the whole mine twice as bright as 1.1 (br_cobber's mine lamps are point lights)
LAMP_COLOUR = "1 0.85 0.55"
LAMP_DROP = 12
LAMP_SIDE = 2
LAMPS = {(-962, 554, -232): 45, (-954, -142, -232): 104, (-954, 250, -232): 81, (-858, 778, -24): 35,
         (-834, 442, -104): 50, (-746, -390, -240): 99, (-698, 106, -112): 23, (-658, 778, -24): 47,
         (-634, -726, 104): 112, (-560, 2250, 136): 26, (-560, 2378, 312): 51, (-560, 2434, 136): 46,
         (-458, -254, -104): 77, (-450, 794, -232): 35, (-442, 58, -104): 133, (-442, 354, -172): 74,
         (-358, 2608, 312): 99, (-248, 2390, 312): 192, (-242, -774, 120): 82, (-176, 2326, 208): 193,
         (-176, 2566, 312): 197, (-146, 42, -104): 74, (-8, 2280, 134): 65, (54, 690, -232): 75,
         (56, 2544, 110): 73, (70, -774, 120): 88, (134, 42, -104): 75, (168, 1496, 118): 60, (224, 984, -236): 52,
         (224, 1208, 140): 53, (270, 474, -152): 86, (326, -774, 120): 87, (350, 250, -104): 70,
         (448, 2488, 110): 62, (632, 1088, -20): 50, (728, 1368, 118): 27, (1008, 1568, 118): 261}
GLASS_COMPILE = """textures/sg_glass/glass_lamp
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
# 1.1's light looks compiled with a gamma of about 1.2 (as br_comanchecanyon's .bat says it was there): its
# lightmaps' floor is 21 where the worldspawn's _minLight 13 gives 13 today ((13 / 255) ** (1 / 1.2) * 255 = 21),
# and relit as it is (without lamps) the sunlit floor came out at 0.64 of 1.1's, the shade at 0.3. The floor
# through _minLight, the sun and the sky light scaled in a compile-only copy of the sky shader (read only by
# q3map2, loaded before the pk3's sg.shader, never shipped)
MINLIGHT = 21
SKY_SCALE = 1.3
SKY_COMPILE = f"""textures/sg_sky/rocksky
{{
	qer_editorimage env/rock_ft.tga
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm sky
	q3map_sunExt .95 .52 .15 {100 * SKY_SCALE:g} 331 31 1 16
	q3map_lightmapFilterRadius 0 8
	q3map_skylight {150 * SKY_SCALE:g} 5
	skyparms env/rock 128 -
}}
"""


def rock_shader():
    return f"""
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
"""


GAME_SHADERS = (f"// tools/maps/{NAME}/map.py: shaders of the rebuilt {NAME}\n" + rock_shader() +
                C.ground_shader(GROUND, GROUND_SHADER, GROUND_SECOND) +
                "".join(C.roof_shader(new, old, norm) for old, new, norm in ROOFS))

# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {CLIFFS: "textures/" + ROCK, "textures/" + GROUND: "textures/" + GROUND_SHADER,
               **{"textures/" + b: "textures/" + a for a, b, _ in ROOFS}}


# the sky: a lid (one brush) 520 units up over the whole map and two walls, which 1.1's rock brushes reach.
# cliffs.py takes sky brushes for solids and wrapped them: 1.2 million u2 of rock facing down at 515..521, a
# ceiling of rock under the sky, and its edge left teeth against the sky where it was cut away. The rock is made
# without the sky (cliffs_map) and cut exactly at the sky's planes (clip_ply): the walls run into the sky as in
# 1.1 (the sky hides nothing behind it)
SKY = "sg_sky/rocksky"
# ground slabs: rock brushes up to SLAB units thick with a seen top of the earth (the town's and the yards'
# floors over the mine, 8 units thick, with rock faces under them): cliffs.py wrapped them whole and laid rock
# over the streets. They are ground for the rock's foot, and their rock faces (the tunnels' ceilings under them)
# stay 1.1's brush faces
SLAB = 16
# taller rock brushes with a top of the earth (mesas, the plateau): the rock facing up over such a top (up to
# TOP_CLEAR units over it) goes and the earth's model shows (br_comanchecanyon's clear_rock)
TOP_CLEAR = 14


def dirt_topped(text):
    """(ground slabs, taller rock brushes) with a face of the earth looking up"""
    import mapfile
    slabs, tall = [], []
    for b in mapfile.world_brushes(text):
        if ROCK in b.shaders and any(sh == GROUND_SHADER and n[2] > 0.05 for n, _, sh in b.faces):
            v = b.verts()
            (slabs if v[:, 2].max() - v[:, 2].min() <= SLAB else tall).append(b)
    return slabs, tall


def cliffs_map(text, work):
    """the decompiled map for cliffs.py: the sky's brushes not solid (common/skip), the ground slabs' rock faces
    the earth (ground for the foot, not rock)"""
    import mapfile
    slabs, _ = dirt_topped(text)
    swap = {b.span: b.text.replace(f" {ROCK} ", f" {GROUND_SHADER} ") for b in slabs}
    for b in mapfile.world_brushes(text):
        if SKY in b.shaders:
            swap[b.span] = b.text.replace(f" {SKY} ", " common/skip ").replace(" common/caulk ", " common/skip ")
    path = work / f"{NAME}_cliffs.map"
    path.write_text(C.replace_brushes(text, [], swap))
    print("ground slabs:", len(slabs), "sky brushes not solid:", len(swap) - len(slabs))
    return path


def read_ply(ply):
    head, body = ply.read_text().split("end_header\n", 1)
    nv = int(head.split("element vertex ")[1].split()[0])
    lines = [l for l in body.split("\n") if l.strip()]
    V = np.array([[float(x) for x in l.split()] for l in lines[:nv]])
    F = np.array([[int(x) for x in l.split()[1:4]] for l in lines[nv:]])
    return head, V, F


def write_ply(ply, head, V, F):
    head = re.sub(r"element vertex \d+", f"element vertex {len(V)}", head)
    head = re.sub(r"element face \d+", f"element face {len(F)}", head)
    rows = [" ".join(f"{x:.4f}" for x in v[:8]) + " " + " ".join(str(int(round(x))) for x in v[8:]) for v in V]
    ply.write_text(head + "end_header\n" + "\n".join(rows + [f"3 {a} {b} {c}" for a, b, c in F]) + "\n")


def clip_ply(ply, planes):
    """cuts the model (PLY: x y z nx ny nz s t r g b a, y up) to the inside of the planes [(normal, dist)] in Quake
    coordinates (inside: normal . p <= dist): triangles across a plane are split, every property interpolated"""
    head, V, F = read_ply(ply)
    V = list(V)
    out = F
    cut = 0
    for n, d in planes:
        n = np.array([n[0], n[2], -n[1]], float)  # to the file's y up
        side = lambda i: V[i][:3] @ n - d
        new = []
        for tri in out:
            s = [side(i) for i in tri]
            if max(s) <= 0:
                new.append(tri)
                continue
            cut += 1
            if min(s) > 0:
                continue
            poly = []
            for k in range(3):
                i, j = tri[k], tri[(k + 1) % 3]
                if s[k] <= 0:
                    poly.append(i)
                if (s[k] <= 0) != (s[(k + 1) % 3] <= 0):
                    f = s[k] / (s[k] - s[(k + 1) % 3])
                    v = V[i] + f * (V[j] - V[i])
                    v[3:6] /= max(np.linalg.norm(v[3:6]), 1e-9)
                    V.append(v)
                    poly.append(len(V) - 1)
            new += [[poly[0], poly[k], poly[k + 1]] for k in range(1, len(poly) - 1)]
        out = np.array(new)
    write_ply(ply, head, np.array(V), out)
    return cut


def clear_rock(text, ply):
    """cuts the rock model at the sky's planes and drops its triangles facing up over the tops of the earth of
    the taller rock brushes"""
    from matplotlib.path import Path as Outline
    import mapfile
    world = mapfile.world_brushes(text)
    # (the map side of each sky face: outside its brush; the lid and the walls, not the north wall's end, 8
    # units wide)
    sky = [(-n, -d) for b in world if SKY in b.shaders for i, (n, d, sh) in enumerate(b.faces)
           if sh == SKY and np.ptp(mapfile.face_polygon(b, i), axis=0).max() > 1000]
    assert len(sky) == 3, sky
    print("rock triangles cut at the sky:", clip_ply(ply, sky))
    _, tall = dirt_topped(text)
    head, V, F = read_ply(ply)
    P = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)  # y up back to Quake's z up
    c = P[F].mean(1)
    nrm = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    up = nrm[:, 2] / np.maximum(np.linalg.norm(nrm, axis=1), 1e-9)
    top = np.zeros(len(F), bool)
    for b in tall:
        for i, (n, d, sh) in enumerate(b.faces):
            if sh != GROUND_SHADER or n[2] < 0.05:
                continue
            poly = np.array(mapfile.face_polygon(b, i))
            if len(poly) < 3:
                continue
            h = c @ np.array(n) - d
            top |= Outline(poly[:, :2]).contains_points(c[:, :2]) & (h > -2) & (h < TOP_CLEAR) & (up > 0.3)
    write_ply(ply, head, V, F[~top])
    print(f"rock triangles dropped over the earth's tops of {len(tall)} rock brushes: {top.sum()}")


LADDER = "sg_wood1/wood_ladder1b"
NICHE = (8, 24)  # full within 8 units of a ladder's outline, fading out over 24 more


def ladder_niches(text, ply):
    """the rock model laid back flat onto the rock's brush face behind each upright ladder (its rungs, an alpha
    texture, on a brush 4 units in front of the rock): the model's surface lies iso units out from the union of the
    rock and the solids around it, ladders included, and is pushed out further, so it swallowed the rungs. The
    vertices in front of the face within NICHE[0] of the ladder's outline go back to half a unit in front of
    it (normals to the face's), fading to unchanged over NICHE[1]"""
    import mapfile
    world = mapfile.world_brushes(text)
    rock = [b.verts() for b in world if ROCK in b.shaders and len(b.verts())]
    head, V, F = read_ply(ply)
    P = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)
    Nq = np.stack([V[:, 3], -V[:, 5], V[:, 4]], 1)
    moved = 0
    for b in world:
        v = b.verts()
        if LADDER not in b.shaders or not len(v):
            continue
        lo, hi = v.min(0), v.max(0)
        size = hi - lo
        if size[2] < 64 or size[:2].min() > 8:
            continue  # not upright (the track's sleepers use the same texture)
        a = int(np.argmin(size[:2]))
        o = [k for k in range(3) if k != a]

        def rock_at(x):
            return any(r[:, a].min() - 0.5 <= x <= r[:, a].max() + 0.5 and
                       all(r[:, k].min() < hi[k] and r[:, k].max() > lo[k] for k in o) for r in rock)
        sides = [s for s, x in ((1, hi[a] + 0.5), (-1, lo[a] - 0.5)) if rock_at(x)]
        if not sides:
            continue
        s = sides[0]
        face = hi[a] if s > 0 else lo[a]
        out = np.maximum(np.maximum(lo[o] - P[:, o], P[:, o] - hi[o]), 0).max(1)  # outside the outline
        w = 1 - np.clip((out - NICHE[0]) / NICHE[1], 0, 1)
        front = (face - P[:, a]) * s  # how far in front of the face (positive: in the open)
        sel = (w > 0) & (front > 0.5) & (front < 48)
        target = face - s * 0.5
        P[sel, a] += w[sel] * (target - P[sel, a])
        n = np.zeros(3)
        n[a] = -s
        Nq[sel] = Nq[sel] * (1 - w[sel, None]) + n * w[sel, None]
        Nq[sel] /= np.maximum(np.linalg.norm(Nq[sel], axis=1, keepdims=True), 1e-9)
        moved += int(sel.sum())
        print("ladder", lo.round(), hi.round(), "face", "xy"[a], face, "vertices laid back", int(sel.sum()))
    V = V.copy()
    V[:, 0], V[:, 2], V[:, 1] = P[:, 0], -P[:, 1], P[:, 2]
    V[:, 3], V[:, 5], V[:, 4] = Nq[:, 0], -Nq[:, 1], Nq[:, 2]
    write_ply(ply, head, V, F)
    return moved


def lamp_boxes(text):
    """{centre of a glass_lamp brush (rounded): (its min, its max)}, in the world and in func_flare entities"""
    import re
    import mapfile
    boxes = {}
    for e in re.split(r"(?=// entity \d+\n)", text)[1:]:
        if not ('"worldspawn"' in e[:200] or '"func_flare"' in e[:200]):
            continue
        for m in mapfile.BRUSH.finditer(e):
            b = mapfile.Brush(m.group(0), (m.start(), m.end()))
            if "sg_glass/glass_lamp" in b.shaders:
                v = b.verts()
                boxes[tuple(int(round(q)) for q in (v.min(0) + v.max(0)) / 2)] = (v.min(0), v.max(0))
    return boxes


def lamp_points(text, bsp):
    """{lamp: one point by it}: LAMP_DROP units under the lamp's box, else as far beside it, the first such point
    in 1.1's map (a vis cluster) and outside every lamp box; where lampprobe.py measures each lamp"""
    from cliffs import clusters
    boxes = lamp_boxes(text)
    out = {}
    for c, (lo, hi) in boxes.items():
        h = (hi - lo) / 2 + LAMP_DROP
        cands = [np.array(c) + o for o in ([0, 0, -h[2]], [h[0], 0, 0], [-h[0], 0, 0], [0, h[1], 0], [0, -h[1], 0])]
        ok = [p for p, k in zip(cands, clusters(bsp, np.array(cands))) if k >= 0 and
              not any((p >= a - 1).all() and (p <= z + 1).all() for a, z in boxes.values())]
        assert ok, c
        out[c] = np.round(ok[0])
    return out


def lamp_lights(text, bsp):
    """{lamp: its lights}: LAMP_SIDE units out from each of the box's four glass sides at its middle's height, those
    in 1.1's map (a vis cluster) and outside every lamp box (a side against a wall has none), as 1.1's glass lit
    out of its sides (q3map_surfacelight): the mine's boxes sit on the ceilings and lit them around the box"""
    from cliffs import clusters
    boxes = lamp_boxes(text)
    out = {}
    for c, (lo, hi) in boxes.items():
        h = (hi - lo) / 2 + LAMP_SIDE
        cands = [np.array(c, float) + o for o in ([h[0], 0, 0], [-h[0], 0, 0], [0, h[1], 0], [0, -h[1], 0])]
        ok = [p for p, k in zip(cands, clusters(bsp, np.array(cands))) if k >= 0 and
              not any((p >= a - 1).all() and (p <= z + 1).all() for a, z in boxes.values())]
        assert ok, c
        out[c] = [np.round(p) for p in ok]
    return out


def base_edit(text, work):
    """the decompiled map with the rock's and the ground's top faces unseen, a box of caulk around it and the
    author's credit"""
    import mapfile
    world = mapfile.world_brushes(text)
    n = sum(1 for b in world if ROCK in b.shaders)
    assert n == COUNTS["rock"], n
    tops = [b for b in world if any(sh == GROUND_SHADER and n[2] > 0.05 for n, _, sh in b.faces)]
    assert len(tops) == COUNTS["ground"], len(tops)
    slabs = {b.span for b in dirt_topped(text)[0]}
    hidden = {}
    for b in world:
        faces = {i for i, (n, _, sh) in enumerate(b.faces)
                 if (sh == ROCK and b.span not in slabs) or (n[2] > 0.05 and sh == GROUND_SHADER)}
        if faces:
            hidden[b.span] = C.hide_faces(b, faces)
    text = C.replace_brushes(text, [], hidden)
    # the buildings' brushes become unseen and trans (detail): a box of caulk around everything keeps the map
    # closed, flush with the outermost brushes
    v = np.vstack([b.verts() for b in world if len(b.verts())])
    at = text.rindex("}", 0, text.index("// entity 1"))
    text = text[:at] + C.box_hull(v.min(0), v.max(0), 16) + text[at:]
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    return text.replace(old, f'"message" "{MESSAGE}"', 1)


def models(work):
    import mapfile
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_decompiled.map"
    bsp = work / f"orig/{NAME}.bsp"
    blender = C.blender
    text = src.read_text()
    blender(work, "cliffs", dict(CLIFFS_CFG, map=str(cliffs_map(text, work)), out=str(out), paks=PAKS,
                                 bsp=str(bsp)))
    clear_rock(text, out / "cliffs.ply")
    ladder_niches(text, out / "cliffs.ply")
    blender(work, "ground", dict(GROUND_CFG, map=str(src), out=str(out), paks=PAKS))
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(src.read_text(), work))
    blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=PAKS, fields=None))
    bld = json.loads((out / "buildings.json").read_text())
    clips = [b for b in mapfile.world_brushes(src.read_text()) if set(b.shaders) == {"common/botclip"}]
    gone = [F.cull_outside(out / m["model"], bsp, clips) for m in bld["models"]]
    print("buildings: dropped %d of %d triangles outside the map" % tuple(map(sum, zip(*gone))))


def unshadowed_patches(text):
    """the worldspawn's patches (cacti, arches, barrels, rails) moved into a func_group that casts no shadow
    (q3map2 merges it into the world): 1.1 was lit without -patchshadows, so they cast none in 1.1; build.py
    lights with it (br_santacruz's unshadowed_patches)"""
    end = text.rindex("}", 0, text.index("// entity 1"))
    pat = re.compile(r"[ \t]*(?://[^\n]*\n[ \t]*)?\{\s*patchDef2\s*\{[^{}]*\}\s*\}\n?")
    found = list(pat.finditer(text, 0, end))
    assert len(found) == COUNTS["patches"], len(found)
    group = "".join(m.group(0) for m in found)
    for m in reversed(found):
        text = text[:m.start()] + text[m.end():]
    return text + '{\n"classname" "func_group"\n"_castshadows" "0"\n' + group + "}\n"


def edit(text, work):
    import mapfile
    lights = lamp_lights(text, work / f"orig/{NAME}.bsp")
    assert len(lights) == COUNTS["lamps"] and set(lights) == set(LAMPS), len(lights)
    text = base_edit(text, work)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    bld = json.loads((out / "buildings.json").read_text())
    spans = {tuple(s) for s in bld["brushes"]}
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    hidden = {s: C.hide(brushes[s].text, {x for x in brushes[s].shaders if not x.startswith("common/")})
              for s in spans}
    text = C.replace_brushes(text, [], hidden)
    if MINLIGHT:
        old = '"_minLight" "13"'
        assert old in text
        text = text.replace(old, f'"_minLight" "{MINLIGHT}"', 1)
    # compile-only shaders of the hidden brushes: solid, unseen; the rock's and the ground's stay opaque (their
    # brushes seal the map and shade it as in 1.1, the models lie on or a few units in front of them), the rest
    # trans without a shadow (the models cast it)
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    opaque = {HIDDEN + ROCK, HIDDEN + GROUND_SHADER}
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / f"sgmaps_{NAME}.shader").write_text(GAME_SHADERS)
    (scripts / f"aa_{NAME}_glass.shader").write_text(GLASS_COMPILE)
    (scripts / f"aa_{NAME}_sky.shader").write_text(SKY_COMPILE)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n" + ("" if s in opaque else "\tsurfaceparm trans\n") + "}\n"
        for s in used))
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    ents = [dict(lit, model=f"{path}/cliffs.ply", _remap=f"*;{CLIFFS}", _receiveshadows="1"),
            dict(lit, model=f"{path}/ground.ply", _remap=f"*;textures/{GROUND}", _receiveshadows="1")]
    for m in bld["models"]:
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}"))
    for c, points in lights.items():
        s = LAMPS[c] / len(points)
        for x, y, z in points if s else []:
            ents.append({"classname": "light", "origin": f"{x:g} {y:g} {z:g}", "light": f"{s:g}",
                         "_color": LAMP_COLOUR})
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    return unshadowed_patches(text)


def package(work, out):
    """the game shaders go into the package with the map"""
    (out / "scripts").mkdir(exist_ok=True)
    (out / "scripts" / f"sgmaps_{NAME}.shader").write_text(GAME_SHADERS)
