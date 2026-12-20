"""dm_sancuchillo ("San Cuchillo - by DeadKennedy"): the steps tools/maps/build.py runs for this map (1.1 has no
br_ variant: neither sg_pak0.pk3 nor included_fanpak0.pk3 has a br_sancuchillo).

A Mexican village in a desert valley: plastered adobe houses with tiled roofs, wooden balconies and porches, a
jail, a well, around lanes of cracked earth in the east and south, tunnels under them; in the west a rocky hill
of orange rock (sg_stone/stone_rock4e) with a pit and dirt slopes, and a hut on it. The rock is about 180 flat
brush slabs; they become one mesh pushed out by layered noise (cliffs.py), with 1.1's browner stone_rock4c in
broad patches and a sloped foot into the dirt, cleared where it covered dirt tops or came through the houses'
walls, run on into the sky and cut at its planes; the rock brushes stay as unseen solid collision. The ground is
flat lanes and
the hill's large facets of 1.1's cracked earth (sg_dirt/dirt_brown5); their tops become models on the old faces
(ground.py) with normals averaged across the facets and the yellower dirt_brown4 blended in broad patches. All
other opaque brushwork becomes bevelled models (buildings.py): raised crate frames, weathered plaster walls and
roofs (vertex alpha of buildings.py's `weather` cells); the windows and doors are set in plaster walls and paint
their own frames: no trim. The plaster patches (arches) take the weathering of the walls around them
(br_santacruz's patch_weather). The cacti (patches), the windows and doors (func_breakable, func_door_rotating),
the flares (func_flare), the bell (func_pendulum) and all other entities keep their brushes and keys; the
lamps (globes, tunnel lamps) and three rooms' lost fill lights light by point lights calibrated against 1.1
(LAMPS, FILLS; a spotlight for the half globe, SPOTS), the patches cast no shadow (1.1 was lit without
-patchshadows), and a compile-only sky shader gives the light 1.1's bluish shade and strength (SKY_COMPILE). The
original author stays credited in the map's message.

Helpers shared with br_durango, br_elpaso and br_santacruz (maps of the same kind) are taken from their map.py.
"""
import importlib.util, json, shutil

from pathlib import Path

NAME = "dm_sancuchillo"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
OLD_MESSAGE = "San Cuchillo - by DeadKennedy"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)


def recipe(name):
    """another map's recipe, for its helpers"""
    spec = importlib.util.spec_from_file_location(f"map_{name}_helpers", TOOLS / f"{name}/map.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


DG = recipe("br_durango")  # blender, hide, hide_faces, replace_brushes, box_hull, roof_shader
SC = recipe("br_santacruz")  # patch_weather, patch_shader, ground_shader
PAKS = DG.PAKS

ROCK, DIRT, SKY_SHADER = "sg_stone/stone_rock4e", "sg_dirt/dirt_brown5", "sg_sky/desertsky2"
CRATE3 = "sg_wood1/wood_crate3"
COUNTS = {"rock": 179, "dirt": 150, "weathered_patches": 36, "slabs": 8, "dirt_tops": 32, "patches": 547,
          "flares": 15, "sky": 6}

# the hill's rock: one mesh around the rock brushes (and the ground and houses they meet), pushed out by broad
# bulges, strata and grain; near the ground and the houses, where players walk, at most low units off the
# brushes, which stay the collision. 1.1's browner image of the same rock in broad patches
CLIFFS = "textures/sg_stone/sgmaps_sancuchillo_rock"
CLIFFS_CFG = {
    "name": "cliffs", "shaders": [ROCK], "voxel": 6, "iso": 2.5, "keep": 9,
    "displace": {"noise": [[260, 160, 1.0], [400, 22, 0.9], [70, 40, 0.45], [22, 9, 0.2]],
                 "amp": 24, "low": 5, "near": [4, 32, 64, 180]},
    # 1.1's settings of nearly all rock faces: scale 0.5, no shift (the image is 234 x 355)
    "tex": {"size": [234, 355], "tex": [0, 0, 0, 0.5, 0.5]},
    "blend": {"noise": [[700, 1.0], [260, 0.6], [90, 0.25]], "bias": 0.6, "softness": 0.35},
    # (with cliffs.py's default lock of 6 units the decimation spared 82,663 vertices along the dirt and, held to
    # 60,000 triangles, collapsed all the rest into fans: boulders came out as pyramids)
    "tris": 100000,
    # a sloped foot into the dirt instead of the face standing on it in decimated teeth (br_durango's option;
    # lock 1 as br_comanchecanyon's)
    "foot": {"shaders": [DIRT], "radius": 40, "sink": 7, "lock": 1},
}

# the ground: the tops of the dirt brushes, normals averaged over the hill's facets (dm_coyotebluff's
# smooth_radius) so the light turns gradually across them; the yellower dirt_brown4 blended in broad patches
GROUND = "sg_dirt/sgmaps_sancuchillo_dirt"
GROUND_CFG = {"name": "ground", "shaders": [DIRT], "cell": 48, "smooth": 50, "smooth_radius": 96,
              "blend": {"noise": [[700, 1.0], [260, 0.6], [90, 0.3]], "bias": 0.8, "softness": 0.3}}

# weathered copies, darkened by the vertex alpha: (1.1 shader, copy, image, normal map or None, settings). None
# has a normal map (br_santacruz: a copy with one looks unlike 1.1's own surfaces of the texture beside it)
ROOF = {"min_up": 0.3}
WALL = {"cell": 48, "noise": [[400, 1.0], [160, 0.5]], "cover": 0.45, "strength": 0.15}
WEATHERED = [
    ("sg_stone/stone_roof2g", "sg_stone/sgmaps_sancuchillo_roof2g", "sg_stone/stone_Roof2g", None, ROOF),
    ("sg_stone/stone_roof2", "sg_stone/sgmaps_sancuchillo_roof2", "sg_stone/stone_Roof2", None, ROOF),
    ("sg_wood2/wood_wood24", "sg_wood2/sgmaps_sancuchillo_wood24", "sg_wood2/wood_wood24", None, ROOF),
    ("sg_wood1/wood_gibwood", "sg_wood1/sgmaps_sancuchillo_gibwood", "sg_wood1/wood_gibwood", None, ROOF),
    ("sg_dirt/dirt_wall3", "sg_dirt/sgmaps_sancuchillo_wall3", "sg_dirt/dirt_wall3", None, WALL),
    ("sg_dirt/dirt_wall3c", "sg_dirt/sgmaps_sancuchillo_wall3c", "sg_dirt/dirt_wall3c", None, WALL),
]

BUILDINGS = {
    "bevel_min_edge": 16, "fast_occlusion": True, "position_seed": True,
    "skip_shaders": [ROCK, DIRT],
    "not_occluders": ["common/weapclip", "common/nodraw", "common/ladder", "common/donotenter"],
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank (dm_fort's)
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117, "min_corner_face": 6},
    # every window and door is set in a plaster wall and paints its own frame: no trim
    "window": r"(?!)", "door": r"(?!)",
    "wall": r"(?!)", "not_wall": r"(?!)",
    "weather": {
        "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3,
        "shaders": {old: dict(cfg, shader=new) for old, new, _, _, cfg in WEATHERED}},
    # crate1 paints a frame and a brace (dm_fort's measurements), crate3 a frame of wider posts and rails
    # (dm_newtown's)
    "crates": {"shaders": ["sg_wood1/wood_crate1", "sg_wood1/wood_crate3"],
               "layout": {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]],
                          "brace_width": 0.085, "depth": 0.04},
               "layouts": {"sg_wood1/wood_crate3": {"post": 0.164, "rail": 0.16, "depth": 0.04}},
               "tiles_11": True},
}

# compile-only (loaded before the pk3's shaders, never packaged): 1.1's sky shader with the sky light's colour
# taken from the sky's top image (br_mexico's recipe), the sun SUN instead of 90 and the sky's light SKY instead
# of 140. 1.1's shade is bluish (its ground in the shade 18.5 / 21.6 / 31.4 in red / green / blue, the sunlit
# ground 60.9 / 59.4 / 69.9: the sun adds 40 to the sky's 24); with 1.1's values today's q3map2 lit the ground
# 15 / 16 / 20 in the shade and 78 / 74 / 78 in the sun (the sun adding 60 to 17: peach plaster and dirt where
# 1.1's are lilac-grey); less sun and more sky give 1.1's ratio and colour (~/tmp/sgmaps/sancuchillo/suncolour.py).
# The strengths by what a player sees: rays from 297 outdoor eye points hit the same surfaces in both bsps
# (~/tmp/sgmaps/sancuchillo/vprobe.py, 14,898 rays), median relight / 1.1 per facing in sun and in shade. Sun 60
# and sky 230 lit every facing 1.1-1.35 times 1.1 (shaded S and W walls 1.33, sunlit ground 1.26): too much light
# all over, nearly all of it the sky's (without bounce 1.20-1.23: the bounce adds little); sun 62 and sky 171 give
# 0.99-1.05 on every facing in sun and shade with the colour kept (sunlit ground 1 : 1.00 : 1.18 against 1.1's
# 1 : 0.98 : 1.15). The light check's up facing reads low (0.77) by the dirt under the hill's rock model, which
# lies in its shadow and counts as ground; its vertical facings are most of the rock's
SUN = 62
SKY = 171
SKY_COMPILE = f"""textures/sg_sky/desertsky2
{{
	qer_editorimage env/desert_ft.tga
	q3map_lightImage env/desert_up.jpg
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm nodlight
	surfaceparm sky
	q3map_sunExt 1 .8 .6 {SUN} 30 37 1 16
	q3map_lightmapFilterRadius 0 8
	q3map_skylight {SKY} 5
	skyparms env/desert - -
}}
"""

# br_santacruz's patch_weather(), patch_shader() and unshadowed_patches() read these from their module
SC.WEATHERED, SC.BUILDINGS, SC.COUNTS = WEATHERED, BUILDINGS, COUNTS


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
		diffuseMap textures/sg_stone/stone_rock4c
		blendFunc blend
		alphaGen vertex
	}}
}}
"""


GAME_SHADERS = "// tools/maps/dm_sancuchillo/map.py: shaders of the rebuilt dm_sancuchillo\n" + rock_shader() + \
    SC.ground_shader(GROUND, DIRT, "sg_dirt/dirt_brown4") + \
    "".join(DG.roof_shader(new, image, norm) for _, new, image, norm, _ in WEATHERED) + \
    "".join(SC.patch_shader(new, image, k) for _, new, image, _, cfg in WEATHERED if "min_up" not in cfg
            for k in SC.patch_levels(cfg))

# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {CLIFFS: "textures/" + ROCK, "textures/" + GROUND: "textures/" + DIRT,
               **{"textures/" + new: "textures/" + old for old, new, _, _, _ in WEATHERED},
               **{f"textures/{new}_{k:03d}": "textures/" + old
                  for old, new, _, _, cfg in WEATHERED if "min_up" not in cfg for k in SC.patch_levels(cfg)}}


def slabs(world):
    """the ground's thin slabs (8 units) with a rock face on a side (the edges of the openings down to the tunnels
    under the village): ground, not rock. cliffs.py wrapped each whole, a rounded rock ridge along the ground"""
    return {b.span for b in world if ROCK in b.shaders and DIRT in b.shaders and np_span(b) <= 8}


def np_span(b):
    v = b.verts()
    return v[:, 2].max() - v[:, 2].min()


# wedges: cliffs.py's foot takes the ground as a slab under its tops (deepened(): a brush's downward faces become a
# floor 32 units under its top), and a wedge of dirt whose sloped top and bottom meet in an edge, without a side
# face there, grows past that edge along its top: over the hill's west rock face (-1007 -579 88) it filled the
# air in front of the face, and the rock there was left out as buried (a hole through the hill). Such brushes get
# vertical caulk sides round their corners in the cliffs.py input (no change to their shape)
WEDGES = 45


def walled(b):
    """the brush's text with vertical caulk faces along the outline of its corners seen from above"""
    import numpy as np
    from scipy.spatial import ConvexHull
    v = b.verts()[:, :2]
    h = ConvexHull(v)
    lines = []
    for i, j in zip(h.vertices, np.roll(h.vertices, -1)):  # counter-clockwise
        (ax, ay), (bx, by) = v[i], v[j]
        lines.append(f"\t\t( {ax:.3f} {ay:.3f} 0.000 ) ( {ax:.3f} {ay:.3f} 64.000 ) ( {bx:.3f} {by:.3f} 0.000 ) "
                     "common/caulk 0 0 0 0.25 0.25 134217728 0 0")
    at = b.text.rindex("\n\t}")
    return b.text[:at] + "\n" + "\n".join(lines) + b.text[at:]


def wedges(world):
    """the dirt brushes (cliffs.py's ground) that its foot (deepened()) would grow beyond their outline"""
    import numpy as np
    from cliffs import deepened
    out = []
    for b in world:
        if ROCK in b.shaders or DIRT not in b.shaders or not len(b.verts()):
            continue
        d = deepened(b, CLIFFS_CFG["foot"].get("depth", 32))
        if d is b:
            continue
        lo, hi = b.verts()[:, :2].min(0), b.verts()[:, :2].max(0)
        dv = d.verts()[:, :2] if len(d.verts()) else lo[None]
        if (dv.min(0) < lo - 1).any() or (dv.max(0) > hi + 1).any():
            out.append(b)
    return out


# fins: cliffs.py's field of a brush is its largest plane distance, which for a thin wedge (a sloped face meeting
# another nearly flat) stays under the iso level far past the brush, and the mesh grew a plate of rock there (out
# of the canyon's north wall at (-1755 506 240), 50 units in front of it). Rock brushes whose field reaches past
# their box get caulk sides and bevels at their box (capped(): no change to their shape) in the cliffs.py input
FINS = 8


def fins(world):
    """the rock brushes whose plane field stays under cliffs.py's iso level more than a voxel outside their box"""
    import numpy as np
    out = []
    iso, step = CLIFFS_CFG["iso"], CLIFFS_CFG["voxel"]
    for b in world:
        if ROCK not in b.shaders or not len(b.verts()):
            continue
        N, D = np.array([f[0] for f in b.faces]), np.array([f[1] for f in b.faces])
        lo, hi = b.verts().min(0), b.verts().max(0)
        g = [np.arange(a - 30, z + 31, step / 2) for a, z in zip(lo, hi)]
        P = np.stack(np.meshgrid(*g, indexing="ij"), -1).reshape(-1, 3)
        P = P[((P < lo - step) | (P > hi + step)).any(1)]
        if ((P @ N.T - D).max(1) < iso).any():
            out.append(b)
    return out


def capped(b):
    """the brush's text with caulk sides round its corners seen from above (walled()) and caulk bevels at its box
    (as q3map2's axial bevels: a sharp corner's planes alone leave the field low past its tip)"""
    import numpy as np
    lo, hi = b.verts().min(0), b.verts().max(0)
    caps = []
    for k in range(3):
        u, w = np.eye(3)[(k + 1) % 3] * 64, np.eye(3)[(k + 2) % 3] * 64
        for z, a, c in ((hi[k], w, u), (lo[k], u, w)):  # (the normal out of the box: +axis at hi, -axis at lo)
            p = np.eye(3)[k] * z
            caps.append("\t\t" + " ".join("( " + " ".join(f"{x:.3f}" for x in q) + " )" for q in (p, p + a, p + c))
                        + " common/caulk 0 0 0 0.25 0.25 134217728 0 0")
    text = walled(b)
    at = text.rindex("\n\t}")
    return text[:at] + "\n" + "\n".join(caps) + text[at:]


def cliffs_map(text, work):
    """the decompiled map for cliffs.py with the slabs' rock faces as dirt, the wedges walled, the fins capped and
    the sky's brushes not solid (common/skip: the mesh runs on into the sky and clip_sky cuts it at the sky's
    planes)"""
    import mapfile
    world = mapfile.world_brushes(text)
    thin = slabs(world)
    assert len(thin) == COUNTS["slabs"], len(thin)
    wedge = wedges(world)
    print("wedges walled:", [b.verts().min(0).round().tolist() for b in wedge])
    assert len(wedge) == WEDGES, len(wedge)
    sky = {b.span: b.text.replace(f" {SKY_SHADER} ", " common/skip ").replace(" common/caulk ", " common/skip ")
           for b in world if SKY_SHADER in b.shaders}
    assert len(sky) == COUNTS["sky"], len(sky)
    fin = [b for b in fins(world) if b.span not in thin]
    print("rock brushes capped:", [b.verts().min(0).round().tolist() for b in fin])
    assert len(fin) == FINS, len(fin)
    text = DG.replace_brushes(text, [], {**{b.span: b.text.replace(f" {ROCK} ", f" {DIRT} ") for b in world
                                            if b.span in thin}, **{b.span: walled(b) for b in wedge}, **sky,
                                         **{b.span: capped(b) for b in fin}})
    path = work / f"{NAME}_cliffs.map"
    path.write_text(text)
    return path


# dirt on rock: hill brushes with rock sides have 32 dirt tops, and cliffs.py's mesh, which wraps a rock brush
# whole, laid rock over the tops (orange rock where 1.1 shows the dirt); the rock facing up over such a top (up to
# TOP_CLEAR units over it) goes, and the ground model shows (br_comanchecanyon's clear_rock). Higher, up to
# RIM_CLEAR units, the mesh's push left shelves of rock standing over the hill's dirt (the hill by the canyon);
# their corners sink SINK units under the top instead (dm_mine's sinking): dropping them could open the rock of a
# taller brush beside the top
TOP_CLEAR = 14
RIM_CLEAR = 26
SINK = 2


def clear_tops(text, ply):
    """drops the rock model's triangles facing up over a seen dirt top of a rock brush, and sinks those higher
    over it under it"""
    import numpy as np
    from matplotlib.path import Path as Outline
    import mapfile
    world = mapfile.world_brushes(text)
    thin = slabs(world)
    head, body = ply.read_text().split("end_header\n", 1)
    nv = int(head.split("element vertex ")[1].split()[0])
    lines = body.split("\n")
    a = np.array([[float(x) for x in l.split()[:3]] for l in lines[:nv]])
    V = np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1)  # y up back to Quake's z up
    faces = [l for l in lines[nv:] if l.strip()]
    F = np.array([[int(x) for x in l.split()[1:4]] for l in faces])
    c = V[F].mean(1)
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    up = n[:, 2] / np.maximum(np.linalg.norm(n, axis=1), 1e-9)
    top = np.zeros(len(F), bool)
    tops = 0
    sunk = set()
    for b in world:
        if ROCK not in b.shaders or b.span in thin:
            continue
        for i, (fn, d, sh) in enumerate(b.faces):
            if sh != DIRT or fn[2] < 0.3:
                continue
            poly = np.array(mapfile.face_polygon(b, i))
            if len(poly) < 3:
                continue
            fn = np.array(fn)
            h = c @ fn - d
            inside = Outline(poly[:, :2]).contains_points(c[:, :2]) & (h > -2) & (up > 0.3)
            top |= inside & (h < TOP_CLEAR)
            # the shelves' corners within RIM_CLEAR over the top, and every copy of such a corner (the model's
            # charts split its vertices: a copy left behind opens a slit)
            ids = np.unique(F[inside & (h >= TOP_CLEAR) & (h < RIM_CLEAR)])
            ids = ids[(V[ids] @ fn - d < RIM_CLEAR) & (V[ids] @ fn - d > -SINK)]
            if len(ids):
                where = {tuple(q) for q in np.round(V[ids], 3)}
                box = ((V >= V[ids].min(0) - 0.01) & (V <= V[ids].max(0) + 0.01)).all(1)
                ids = [k for k in np.nonzero(box)[0] if tuple(np.round(V[k], 3)) in where]
                V[ids, 2] -= (V[ids] @ fn - d + SINK) / fn[2]
                sunk |= set(ids)
            tops += 1
    rows = lines[:nv]
    for k in sunk:  # (the file's y is Quake's z)
        x = rows[k].split()
        rows[k] = " ".join(x[:1] + [f"{V[k, 2]:.3f}"] + x[2:])
    ply.write_text(head.replace(f"element face {len(F)}", f"element face {int((~top).sum())}") + "end_header\n" +
                   "\n".join(rows + [f for f, x in zip(faces, top) if not x]) + "\n")
    print(f"rock triangles dropped: {top.sum()} over {tops} dirt tops of rock brushes, corners sunk: {len(sunk)}")
    return tops


# the sky: rock brushes reach up to the sky's lid (576) and the walls; with the sky solid the mesh lined the lid's
# underside with flat shelves of rock, and dropping them left a saw of decimated ends along the rock's tops against
# the sky. With the sky not solid (cliffs_map) the mesh runs on into it and is cut exactly at the sky's planes
# (dm_mine's clip_ply): the rock runs into the sky as in 1.1
def clip_sky(text, ply):
    """cuts the rock model (PLY: x y z nx ny nz s t r g b a, y up) to the map side of the sky's lid and walls:
    triangles across a plane are split, every property interpolated; the number of triangles cut"""
    import re
    import numpy as np
    import mapfile
    # (the map side of each sky face: outside its brush; the lid and the walls, not the small brush in the east
    # wall)
    planes = [(-np.array(n), -d) for b in mapfile.world_brushes(text) if SKY_SHADER in b.shaders
              for i, (n, d, sh) in enumerate(b.faces)
              if sh == SKY_SHADER and np.ptp(mapfile.face_polygon(b, i), axis=0).max() > 1000]
    assert len(planes) == 5, planes
    head, body = ply.read_text().split("end_header\n", 1)
    nv = int(head.split("element vertex ")[1].split()[0])
    lines = [l for l in body.split("\n") if l.strip()]
    V = [np.array([float(x) for x in l.split()]) for l in lines[:nv]]
    out = [[int(x) for x in l.split()[1:4]] for l in lines[nv:]]
    cut = 0
    for n, d in planes:
        n = np.array([n[0], n[2], -n[1]], float)  # to the file's y up
        new = []
        for tri in out:
            s = [V[i][:3] @ n - d for i in tri]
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
                    v = V[i] + s[k] / (s[k] - s[(k + 1) % 3]) * (V[j] - V[i])
                    v[3:6] /= max(np.linalg.norm(v[3:6]), 1e-9)
                    V.append(v)
                    poly.append(len(V) - 1)
            new += [[poly[0], poly[k], poly[k + 1]] for k in range(1, len(poly) - 1)]
        out = new
    head = re.sub(r"element vertex \d+", f"element vertex {len(V)}", head)
    head = re.sub(r"element face \d+", f"element face {len(out)}", head)
    rows = [" ".join(f"{x:.4f}" for x in v[:8]) + " " + " ".join(str(int(round(x))) for x in v[8:]) for v in V]
    ply.write_text(head + "end_header\n" + "\n".join(rows + [f"3 {a} {b} {c}" for a, b, c in out]) + "\n")
    return cut


# rock through walls: houses stand up to 8 units off the rock, and the mesh, pushed out from the brushes and
# filleted into the solids it meets, came through their thin plank walls (rock on the tobacco shop's shelves); a
# triangle goes when the way back from it into the rock (against its normal, up to WALL_DEPTH units) passes
# through another solid before it reaches a rock brush
WALL_DEPTH = 40
WALL_GAP = 3
SEAM = 5.5


def clear_walls(text, ply):
    """drops the rock model's triangles that lie behind a house's wall, seen from the rock"""
    import numpy as np
    import mapfile
    world = mapfile.world_brushes(text)
    thin = slabs(world)
    head, body = ply.read_text().split("end_header\n", 1)
    nv = int(head.split("element vertex ")[1].split()[0])
    lines = body.split("\n")
    a = np.array([[float(x) for x in l.split()[:3]] for l in lines[:nv]])
    V = np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1)  # y up back to Quake's z up
    faces = [l for l in lines[nv:] if l.strip()]
    F = np.array([[int(x) for x in l.split()[1:4]] for l in faces])
    c = V[F].mean(1)
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    planes = lambda b: (np.array([f[0] for f in b.faces]), np.array([f[1] for f in b.faces]))
    rock = [planes(b) + (b.verts(),) for b in world if ROCK in b.shaders and b.span not in thin and len(b.verts())]
    walls = [planes(b) + (b.verts(),) for b in world
             if not {ROCK, DIRT} & set(b.shaders) and not any("sky" in s for s in b.shaders)
             and any(not s.startswith("common/") for s in b.shaders) and len(b.verts())]
    steps = np.arange(1, WALL_DEPTH + 1, 1.0)
    first_wall = np.full(len(F), np.inf)
    first_rock = np.full(len(F), np.inf)
    for group, first in ((walls, first_wall), (rock, first_rock)):
        for N, D, v in group:
            sel = np.nonzero((c > v.min(0) - WALL_DEPTH - 1).all(1) & (c < v.max(0) + WALL_DEPTH + 1).all(1))[0]
            if not len(sel):
                continue
            P = c[sel, None, :] - n[sel, None, :] * steps[None, :, None]
            inside = ((P @ N.T) - D < 0).all(2)
            hit = np.where(inside.any(1), steps[inside.argmax(1)], np.inf)
            first[sel] = np.minimum(first[sel], hit)
    # (not the fillets on the walls: they lie on them, sunk a unit in, and close the seam to the rock)
    drop = (first_wall < first_rock) & (first_wall >= WALL_GAP)
    # (nor, in the tunnels under the village, the rock over the seam where the tunnel's lining meets the rock: the
    # rock right behind the wall and its brush within SEAM units; it covers the rock brushes' own faces, and
    # dropping it opened holes from the tunnels into the void behind)
    near = np.full(len(F), np.inf)
    for N, D, v in rock:
        sel = np.nonzero((c > v.min(0) - SEAM).all(1) & (c < v.max(0) + SEAM).all(1) & drop)[0]
        if len(sel):
            near[sel] = np.minimum(near[sel], np.maximum((c[sel] @ N.T - D).max(1), 0))
    seam = drop & (c[:, 2] < 0) & (near < SEAM) & (first_rock <= first_wall + SEAM - 1)
    print(f"rock triangles kept over the tunnels' seams: {seam.sum()}")
    drop &= ~seam
    ply.write_text(head.replace(f"element face {len(F)}", f"element face {int((~drop).sum())}") + "end_header\n" +
                   "\n".join(lines[:nv] + [f for f, x in zip(faces, drop) if not x]) + "\n")
    print(f"rock triangles dropped behind walls: {drop.sum()}")
    return int(drop.sum())


def base_edit(text):
    """the decompiled map with the rock's and the dirt's upward faces unseen (models replace them), a box of
    caulk around it all and the author's credit"""
    import numpy as np
    import mapfile
    world = mapfile.world_brushes(text)
    rock = [b for b in world if ROCK in b.shaders]
    assert len(rock) == COUNTS["rock"], len(rock)
    dirt = [b for b in world if any(sh == DIRT and n[2] > 0.05 for n, _, sh in b.faces)]
    assert len(dirt) == COUNTS["dirt"], len(dirt)
    thin = slabs(world)
    hidden = {}
    for b in world:
        # (the slabs' rock faces stay 1.1's brush faces: cliffs.py took the slabs as ground)
        faces = {i for i, (n, _, sh) in enumerate(b.faces)
                 if (sh == ROCK and b.span not in thin) or (n[2] > 0.05 and sh == DIRT)}
        if faces:
            hidden[b.span] = DG.hide_faces(b, faces)
    # the woodshed by the west houses: its gabled east face (crate3) lies against a house wall and in a dark gap,
    # and the crate boards (buildings.py) fill the face's bounding box, standing as a frame over the woodpile's
    # roof; the plank of its other sides instead
    shed = [b for b in world if {CRATE3, "sg_wood2/wood_woodpile1"} <= set(b.shaders)]
    assert len(shed) == 1, len(shed)
    hidden[shed[0].span] = hidden.get(shed[0].span, shed[0].text).replace(f" {CRATE3} ", " sg_wood2/wood_wood20 ")
    text = DG.replace_brushes(text, [], hidden)
    # the houses' brushes become unseen and trans (detail): a box of caulk around everything keeps the map
    # closed, flush with the outermost brushes (the sky box's walls)
    v = np.vstack([b.verts() for b in world if len(b.verts())])
    at = text.rindex("}", 0, text.index("// entity 1"))
    text = text[:at] + DG.box_hull(v.min(0), v.max(0), 16) + text[at:]
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    return text.replace(old, f'"message" "{MESSAGE}"', 1)


def models(work):
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_decompiled.map"
    bsp = work / f"orig/{NAME}.bsp"
    DG.blender(work, "cliffs", dict(CLIFFS_CFG, map=str(cliffs_map(src.read_text(), work)), out=str(out),
                                    paks=PAKS, bsp=str(bsp)))
    assert clear_tops(src.read_text(), out / "cliffs.ply") == COUNTS["dirt_tops"]
    print("rock triangles cut at the sky:", clip_sky(src.read_text(), out / "cliffs.ply"))
    print("rock triangles behind walls dropped:", clear_walls(src.read_text(), out / "cliffs.ply"))
    DG.blender(work, "ground", dict(GROUND_CFG, map=str(src), out=str(out), paks=PAKS))
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(src.read_text()))
    DG.blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=PAKS, fields=None))


# the lamps (func_flare: sg_sfx/lwhite globes in the houses, two small lamps in the east house, small lwhite boxes
# in the tunnels under the village; surfacelight 10000). Today's q3map2 lights from the globes' patches in the
# func_flares (the globes over the beds lit their rooms 5 times 1.1's), not from the lamps' brushes, and the three
# globes with a part in the worldspawn twice: compile-only, lwhite gives no light (LIGHT_COMPILE) and every lamp
# a point light at its centre in 1.1's lamp colour, the strength calibrated against 1.1's lightmaps by rays from it
# (mean within 160 units, the tunnel lamps 96). The lightmaps' floor (minlight 10) hides weak lights and the 255
# clamp the strong ones' near rays, so the mean does not follow the strength: iterated with full light runs
# (~/tmp/sgmaps/sancuchillo/calib2.py: a run without these lights, then per run a ray-by-ray fit with the floor
# and the clamp; globes 65: x1.31, 50: x1.20; tunnel lamps 81: x1.07-1.17, 72: x1.05-1.13); 0: 1.1 shows no light
LAMP_COLOUR = "1 1 0.91"
LAMPS = {(168, -852, 203): 34, (-1992, -1308, 129): 34, (216, -1412, 203): 34, (-72, -1210, 112): 43,
         (16, -722, 120): 10, (264, -2, 128): 0, (1332, -996, 106): 4, (1292, -996, 106): 3,
         (698, -1570, -35): 66, (146, -1602, -35): 59, (-414, -1402, -35): 63, (-774, -1306, -35): 71,
         (-942, -1434, -35): 78, (-1070, -1058, -35): 71, (-1886, -906, -27): 145}
# lost fill lights: 1.1's BSP keeps no light entities; rooms that 1.1's lightmaps show lit with no source there
# (the room behind the arch by the well street, the crate room's window wall, the bedroom over the globe at
# (16 -722 120)) at minlight in the relight. A point light each at the spot fitted to 1.1's luxels
# (~/tmp/sgmaps/sancuchillo/luxels.py, lostlight.py), calibrated as the lamps (18/8/12: x0.61/0.41/0.10,
# 28/28/35: x1.21/2.06/1.80). (The windows' glass_glass panes, q3map_surfacelight 600 in func_breakables, give no
# light today either, but 1.1 shows none from them in the rooms behind: 1.1 / relight 1.3-24 / 2.2-25 by rays from
# the rooms' middles)
# The room behind the arch kept its west wall (x 120, y -1340..-1290) at 13-24 where 1.1 has 35-41 (nothing may be
# darker than 1.1 at the same spot: players must stay visible): a spotlight from the room's middle at that wall
# (SPOTS) gives 35-47; a point light there lit the whole room (its ceiling x1.9, ~/tmp/sgmaps/bright/sc/S2)
FILLS = {(472, -626, 64): 24, (190, -1320, 70): 15, (-72, -724, 224): 24, (220, -1300, 55): 36}
FILL_COLOUR = "1 1 1"
# the globe at (-72 -1210 112) is half a shell on its west side: 1.1 lit only the wall behind it (x -120, peak 88
# at (-120 -1230 110), 56 40 units out; ~/tmp/sgmaps/sancuchillo/lp.py grid old 0 1 -120 ...) and left the room
# to its east dark (6.3 within 48 units), where a point light lit it (x4.8) but left the wall at minlight: a
# spotlight at the wall instead, {lamp: (target, the cone's radius at the target)}; its LAMPS strength by the
# wall's grid (18: peak 35, 61: 119, 43: 84 against 1.1's 88, 54 against 56 40 units out)
SPOTS = {(-72, -1210, 112): ((-120, -1216, 104), 150), (220, -1300, 55): ((120, -1305, 55), 130)}
LIGHT_COMPILE = """textures/sg_sfx/lwhite
{
	surfaceparm nomarks
	surfaceparm nolightmap
	{
		map textures/sg_sfx/lwhite.tga
	}
}
"""


def flares(text):
    """[(centre, kind)] of the func_flare entities: kind patch (a globe) or brush (a small lamp)"""
    import re
    import numpy as np
    out = []
    for e in re.split(r"(?=// entity \d+\n)", text)[1:]:
        if '"func_flare"' not in e[:200]:
            continue
        # (a patch's control points; not its size, "( 9 7 0 0 0 )")
        rows = re.findall(r"\( (-?\d+\.\d+) (-?\d+\.\d+) (-?\d+\.\d+) [-\d.]+ [-\d.]+ \)", e)
        kind = "patch" if "patchDef2" in e else "brush"
        if kind == "brush":
            rows = re.findall(r"\( ([-\d.]+) ([-\d.]+) ([-\d.]+) \)", e)
        v = np.array(rows, float)
        out.append((np.round((v.min(0) + v.max(0)) / 2, 1), kind))
    return out


def edit(text, work):
    import mapfile
    text = base_edit(text)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    bld = json.loads((out / "buildings.json").read_text())
    spans = {tuple(s) for s in bld["brushes"]}
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    hidden = {s: DG.hide(brushes[s].text, {x for x in brushes[s].shaders if not x.startswith("common/")})
              for s in spans}
    text = DG.replace_brushes(text, [], hidden)
    text, used = SC.patch_weather(text, out, bld)
    assert sum(used.values()) == COUNTS["weathered_patches"], used
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it); the rock's and
    # the dirt's stay opaque: their brushes seal the map and shade it as in 1.1, the models lie on or a few
    # units in front of them
    hid = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    opaque = {HIDDEN + ROCK, HIDDEN + DIRT}
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / "sgmaps_sancuchillo.shader").write_text(GAME_SHADERS)
    (scripts / f"aa_{NAME}_sky.shader").write_text(SKY_COMPILE)
    (scripts / f"aa_{NAME}_light.shader").write_text(LIGHT_COMPILE)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n" + ("" if s in opaque else "\tsurfaceparm trans\n") + "}\n"
        for s in hid))
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    ents = [dict(lit, model=f"{path}/cliffs.ply", _remap=f"*;{CLIFFS}", _receiveshadows="1"),
            dict(lit, model=f"{path}/ground.ply", _remap=f"*;textures/{GROUND}", _receiveshadows="1")]
    ents += [dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}") for m in bld["models"]]
    fl = flares(text)
    assert len(fl) == COUNTS["flares"], len(fl)
    assert sorted(tuple(int(v) for v in c) for c, _ in fl) == sorted(LAMPS), fl
    lights = [(c, LAMPS[tuple(int(v) for v in c)], LAMP_COLOUR) for c, _ in fl]
    lights += [(c, v, FILL_COLOUR) for c, v in FILLS.items()]
    for c, v, col in lights:
        if not v:
            continue
        key = tuple(int(x) for x in c)
        at = " ".join(f"{x:g}" for x in c)
        ents.append({"classname": "light", "origin": at, "light": str(v), "_color": col})
        if key in SPOTS:  # a spotlight: aimed at an info_null, the cone's radius there
            (target, radius), name = SPOTS[key], f"spot_{len(ents)}"
            ents[-1].update(target=name, radius=str(radius))
            at = " ".join(f"{x:g}" for x in target)
            ents.append({"classname": "info_null", "origin": at, "targetname": name})
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    # 1.1 was lit without -patchshadows: its cacti and arches cast no shadow (br_santacruz's)
    return SC.unshadowed_patches(text)


def package(work, out):
    """the game shaders go into the package with the map"""
    (out / "scripts").mkdir(exist_ok=True)
    shutil.copy(work / "base/smokinguns/scripts/sgmaps_sancuchillo.shader", out / "scripts")
