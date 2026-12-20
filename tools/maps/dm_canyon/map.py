"""dm_canyon ("Canyon Gulch - by Lt.Frag"): the steps tools/maps/build.py runs for this map (1.1 has no br_
variant).

A wooden town in the floor of a canyon of red rock under a high afternoon sun: two-storey houses, a store, a
saloon and sheds along a main street, raised plateaus in the east where the blue team starts, and under the
town's south half a dark cave with an underground river. The canyon's walls are about 300 flat brush slabs of
sg_stone/stone_rock5; they become one mesh pushed out by layered noise (cliffs.py, br_durango's settings for the
same rock) with 1.1's second image of the rock (stone_rock5b) in broad patches, sloping into the ground in a
gentle foot. The plateaus are rock brushes with the ground's dirt on top: for the mesh their top four units
count as another solid, so the rock rounds into the dirt's edge and never covers it. The cave's walls
(sg_stone/Stone_Rockwall4) become a second mesh pushed out little; its flat ceilings are the ground slabs'
undersides and stay brushes, as do the few rock brushes that also carry a wooden face. The ground is large flat
brushes of 1.1's cracked earth (sg_dirt/dirt_brown4); their tops become models on the old faces with the same
earth's own image again, shifted against the repeats, blended in broad patches (ground.py). The
opaque brushwork of the houses becomes bevelled models with trim boards around doors and windows and on
corners, raised crate frames and weathered roofs; the coach's flat wheels become modelled ones. Doors, windows
(func_breakable), the lamps, the pendulums and all other entities keep their brushes and keys; 1.1's lamps
light nothing in its lightmaps (func_flare brushes), so they get no light entities either; the windows' glass
(glass_glass) lights the porches and rooms as in 1.1 (GLASS_COMPILE: no backsplash, surfacelight 1150 for
1.1's 600). The relight uses 1.1's sky with a weaker sun and more sky light (SKY_COMPILE). Fence posts,
rails and beams are left out of the rock mesh's input (STICKS), and the foot is sunk under crates and walls
standing on the ground (unskirt). Brushes a model replaces stay as unseen collision. The original author stays
credited in the map's message.
"""
import importlib.util, json, re, shutil

from pathlib import Path

import numpy as np

NAME = "dm_canyon"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
SG11 = Path("/usr/games/smokinguns")
PAKS = [str(SG11 / "smokinguns/sg_pak0.pk3"), str(SG11 / "smokinguns/included_fanpak0.pk3")]
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "Canyon Gulch - by Lt.Frag"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
COUNTS = {"rock": 321, "plateaus": 15, "cave": 67, "kept": 23, "dirt": 59, "discs": 4, "wheels": 4}


def farm():
    """br_farm's recipe, for its helpers (and br_cobber's, as farm().C): flat brush ground, rock slabs, a caulk
    hull, the foot's plate under the sky, triangles outside 1.1's map"""
    spec = importlib.util.spec_from_file_location("map_br_farm_helpers", TOOLS / "br_farm/map.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


F = farm()
C = F.C

ROCK = "sg_stone/stone_rock5"
CAVE = "sg_stone/Stone_Rockwall4"
DIRT = "sg_dirt/dirt_brown4"
# the plateaus' top this many units count as another solid for cliffs.py (rock_input): the rock mesh's fillet
# sinks into it under the dirt's edge instead of wrapping the dirt
TOP = 4
# fence posts, rails and beams standing on or across the rock: left out of cliffs.py's input, so the rock
# runs on under them instead of climbing them in fillets that stood as teeth and strips on the plateau tops
STICKS = r"Filling|gibwood|fence"
STICK_THICK = 12

# the canyon: br_durango's settings for the same rock (1.1's scale 0.5 of its 512 image); walls up to 580 units
# high and 3.5 times br_durango's rock area, so more triangles. A sloped foot into the dirt.
# the cave: pushed out little, as players walk beside its walls everywhere (br_farm's mine); 1.1's scale 0.5 of
# its 144 x 171 image
CLIFFS = {
    "rock": {"shaders": [ROCK], "model": "textures/sg_stone/sgmaps_canyon_rock", "image": ROCK,
             "second": ROCK + "b", "shift": None,
             "voxel": 6, "iso": 2.5, "keep": 9,
             "displace": {"noise": [[260, 160, 1.0], [400, 22, 0.9], [70, 40, 0.45], [22, 9, 0.2]],
                          "amp": 30, "low": 6, "near": [4, 32, 64, 180]},
             "tex": {"size": [512, 512], "tex": [0, 0, 0, 0.5, 0.5]},
             "blend": {"noise": [[700, 1.0], [260, 0.6], [90, 0.25]], "bias": 0.4, "softness": 0.35},
             "tris": 100000,
             "foot": {"shaders": [DIRT], "radius": 40, "sink": 7},
             # box bevels on the other solids' push field: without them the wedge bboxes left thin rock sheets
             # standing over the alley's ground at (1113, -956, -192), narrowing it (1.1 has none)
             "bevel": True},
    "cave": {"shaders": [CAVE], "model": "textures/sg_stone/sgmaps_canyon_cave", "image": CAVE,
             "second": CAVE, "shift": "0.43 0.29",
             "voxel": 4, "iso": 1.5, "keep": 6,
             "displace": {"noise": [[120, 90, 1.0], [240, 14, 0.7], [40, 24, 0.45], [12, 6, 0.2]],
                          "amp": 8, "low": 3, "near": [2, 16, 32, 64]},
             "tex": {"size": [144, 171], "tex": [0, 0, 0, 0.5, 0.5]},
             "blend": {"noise": [[400, 1.0], [150, 0.6], [50, 0.25]], "bias": 0.2, "softness": 0.35},
             "tris": 25000},
}
# the rock reaches the sky's ceiling (192 up): the foot's plate under it is left out above this height (unfoot),
# and so is the fillet's strip on the sky's underside, sunk into the sky brush (the sky hides nothing behind it:
# it showed as dark teeth in the sky)
UNFOOT_ABOVE = 184
SKY = 192
# the ground slabs are 8 units thick (-400 to -392) over the cave: the foot runs on under the dirt and, with
# cliffs.py's ground at least 32 units deep, through the slabs into the cave (orange strips on its ceiling); the
# rock's mesh is cut at this height (the canyon's rock stands on the ground everywhere)
FLOOR = -398

# the ground: 1.1's cracked earth with its own image again in broad patches, shifted against the repeats (the
# image repeats every 256 units); its tints of the same image (dirt_brown3, brown5) changed the street's colour
GROUND = ("textures/sg_dirt/sgmaps_canyon_dirt", "sg_dirt/dirt_brown4", "sg_dirt/dirt_brown4")
GROUND_BLEND = {"noise": [[700, 1.0], [260, 0.6], [90, 0.3]], "bias": 0.7, "softness": 0.3}

# roofs (up faces high up, ranked by area): (1.1 shader, weathered copy, normal map or None); no normal maps:
# Daemon draws 1.1's own surfaces of the same textures (the walls beside the roofs) without one, and an explicit
# HD normal map made the copies look unlike them (br_mexico's grey relief and seams)
ROOFS = [("sg_wood2/wood_planks3", "sg_wood2/sgmaps_canyon_planks3", None),
         ("sg_wood1/Wood_roof1c", "sg_wood1/sgmaps_canyon_roof1c", None),
         ("sg_wood2/wood_wood30", "sg_wood2/sgmaps_canyon_wood30", None),
         ("sg_wood2/wood_wood17", "sg_wood2/sgmaps_canyon_wood17", None),
         ("sg_wood2/Wood_Wood19", "sg_wood2/sgmaps_canyon_wood19", None),
         ("sg_wood1/wood_roof1g", "sg_wood1/sgmaps_canyon_roof1g", None),
         ("sg_wood2/wood_wood26", "sg_wood2/sgmaps_canyon_wood26", None),
         ("sg_wood2/Wood_Wood20", "sg_wood2/sgmaps_canyon_wood20", None)]

# joekari's painted wheel (12 spokes) as in dm_fort; layout measured on wood_wheel1_trans
WHEEL = "joekari_wood/sgmaps_canyon_wheel1"
WHEELS = dict(F.WHEELS, face_shader=WHEEL, edge_shader=WHEEL + "_edge")

BUILDINGS = {
    "bevel_min_edge": 16, "fast_occlusion": True, "position_seed": True,
    # the ground, the rock and the cave stay brushes (their faces unseen, models in front, or 1.1's)
    "skip_shaders": [DIRT, ROCK, CAVE],
    "not_occluders": ["common/weapclip", "common/nodraw", "common/ladder", "common/donotenter"],
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank (dm_fort's)
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117, "min_corner_face": 6},
    "window": r"window", "door": r"door",
    "wall": r"^sg_wood",
    "not_wall": r"crate|door|window|roof|furniture|coach|cartwheel|ladder|fence|filling|shelf|books|food|tree|"
                r"gib|woodpile|casket|trainad",
    "weather": {"shaders": {a: b for a, b, _ in ROOFS}, "min_up": 0.3,
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3},
    # crate1 and crate1b paint a frame and a brace (dm_fort's measurements), crate3 a frame of wider posts and
    # rails (dm_newtown's)
    "crates": {"shaders": ["sg_wood1/Wood_Crate1", "sg_wood1/Wood_Crate1b", "sg_wood1/Wood_Crate3"],
               "layout": {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]],
                          "brace_width": 0.085, "depth": 0.04},
               "layouts": {"sg_wood1/Wood_Crate3": {"post": 0.164, "rail": 0.16, "depth": 0.04}}},
}


def rock_shader(new, image, second, shift):
    """1.1's rock with a second image (or its own, shifted against the repeats) in broad patches"""
    return f"""
textures/{new}
{{
	qer_editorimage textures/{image}.jpg
	surfaceparm dust
	q3map_shadeAngle 80
	{{
		diffuseMap textures/{image}
	}}
	{{
		diffuseMap textures/{second}
""" + (f"\t\ttcMod transform 1 0 0 1 {shift}\n" if shift else "") + """		blendFunc blend
		alphaGen vertex
	}
}
"""


def ground_shader(new, base, second):
    """1.1's earth with a second image blended in by the vertex alpha, shifted against the repeats"""
    return f"""
{new}
{{
	qer_editorimage textures/{base}.jpg
	surfaceparm dust
	{{
		diffuseMap textures/{base}
	}}
	{{
		diffuseMap textures/{second}
		tcMod transform 1 0 0 1 0.37 0.61
		blendFunc blend
		alphaGen vertex
	}}
}}
"""


GAME_SHADERS = (f"// tools/maps/{NAME}/map.py: shaders of the rebuilt {NAME}\n" +
                "".join(rock_shader(c["model"][len("textures/"):], F.image(c["image"]), F.image(c["second"]),
                                    c["shift"]) for c in CLIFFS.values()) +
                ground_shader(GROUND[0], F.image(GROUND[1]), F.image(GROUND[2])) +
                "".join(C.roof_shader(new, F.image(old), norm) for old, new, norm in ROOFS))

GAME_SHADERS += f"""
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
"""

# compile-only (loaded before the pk3's shaders, never packaged): 1.1's desertsky2 with a weaker sun and more
# sky light. Relit with 1.1's (sun 90, sky light 140) the sunlit dirt came out warmer and the shade darker than
# 1.1's (shaded street 60 against 93, sunlit 199/141/93 against 174/130/96 in the same views; 1.1's upward
# light is bluish, B/R 1.2, the relight's 1.08): 1.1 was lit more by the sky than by the sun.
# 65/170 left every facing at 0.93 to 0.98 of 1.1's light above the floor (down 0.79); 70/190 brings them to 1.04
# to 1.11 (down 0.81: the spots that lost light are window-lit wood, Wood_Filling3 58 -> 37, not sky-lit;
# relights ~/tmp/sgmaps/rockinv/can_a, can_b with 72/210: 1.12 to 1.18)
SKY_SUN, SKY_LIGHT = 70, 190
SKY_COMPILE = f"""textures/sg_sky/desertsky2
{{
	qer_editorimage env/desert_ft.tga
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm nodlight
	surfaceparm sky
	q3map_sunExt 1 .8 .6 {SKY_SUN} 30 37 1 16
	q3map_lightmapFilterRadius 0 8
	q3map_skylight {SKY_LIGHT} 5
	skyparms env/desert - -
}}
"""

# compile-only: 1.1's glass_glass (windows, func_breakable), which lights the porch ceilings and rooms as in 1.1
# (1.1's lightmaps show a bright patch over each window), but without the backsplash: today's q3map2 put a bright
# halo on the wall around each pane, which 1.1's walls don't have. Without it 1.1's surfacelight 600 left the wood
# by the windows at 0.6 of 1.1's light (Wood_Filling3 below them 58 -> 37); 1150 (relights 1000: 0.92, 1300: 1.0
# and the facings up to 1.22)
GLASS_COMPILE = """textures/sg_glass/glass_glass
{
	qer_editorimage textures/sg_glass/glass_glasstex.tga
	qer_trans 0.7
	surfaceparm nolightmap
	surfaceparm trans
	q3map_surfacelight 1150
	q3map_backsplash 0 0
	{
		map textures/effects/sg_tinfx.tga
		tcGen environment
		blendfunc GL_ONE GL_ONE
	}
}
"""

# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {**{c["model"]: "textures/" + c["shaders"][0] for c in CLIFFS.values()},
               GROUND[0]: "textures/" + DIRT,
               **{"textures/" + b: "textures/" + a for a, b, _ in ROOFS},
               "textures/" + WHEEL: "textures/" + WHEELS["brush_shader"],
               "textures/" + WHEEL + "_edge": "textures/" + WHEELS["brush_shader"]}


def seen(b):
    return {s for s in b.shaders if not s.startswith("common/")}


def kinds(world):
    """the rock brushes cliffs.py turns into the canyon's mesh, those of them with the dirt on top (plateaus),
    the cave's, and the rock brushes that stay 1.1's (a wooden face, or the cave's ceilings: the ground slabs'
    undersides)"""
    rock, plateaus, cave, kept = [], [], [], []
    for b in world:
        s = seen(b)
        if ROCK in s:
            if s - {ROCK, DIRT}:
                kept.append(b)
            else:
                rock.append(b)
                if DIRT in s:
                    plateaus.append(b)
        elif CAVE in s:
            v = b.verts()
            if s - {CAVE, DIRT} or (DIRT in s and v[:, 2].max() - v[:, 2].min() <= 16):
                kept.append(b)  # (the ground slabs: their undersides are the cave's ceilings)
            else:
                cave.append(b)
                if DIRT in s:
                    plateaus.append(b)
    return rock, plateaus, cave, kept


def plane_face(n, d, shader="common/caulk"):
    """a face line of the plane n.x = d (n outwards)"""
    n = np.asarray(n, float)
    u = np.cross(n, [0, 0, 1] if abs(n[2]) < 0.9 else [1, 0, 0])
    u /= np.linalg.norm(u)
    p1 = n * d
    pts = [p1, p1 + 64 * u, p1 + 64 * np.cross(u, n)]
    return "\t\t" + " ".join("( %.4f %.4f %.4f )" % tuple(p) for p in pts) + f" {shader} 0 0 0 0.5 0.5 0 0 0"


def brush_text(faces, num):
    return f"\t// brush {num}\n\t{{\n" + "\n".join(faces) + "\n\t}\n"


def rock_input(text, sticks=True):
    """the decompiled map as cliffs.py should see it: each plateau split into its rock (the brush less its top
    TOP units under each dirt face) and, as another solid of caulk, those top units; the rock faces of the
    brushes that stay 1.1's caulked (other solids for both meshes); without sticks, the STICKS brushes left out
    (the canyon's rock; the cave keeps them, its mine beams stand against the walls)"""
    import mapfile
    world = mapfile.world_brushes(text)
    _, plateaus, _, kept = kinds(world)
    swap, num = {}, 97000
    gone = [b.span for b in world if not sticks and (s := seen(b)) and all(re.search(STICKS, x) for x in s)
              and (b.verts().max(0) - b.verts().min(0)).min() <= STICK_THICK]
    for b in kept:
        swap[b.span] = b.text.replace(f" {ROCK} ", " common/caulk ").replace(f" {CAVE} ", " common/caulk ")
    for b in plateaus:
        lines = [l for l in b.text.splitlines() if mapfile.FACE.search(l)]
        assert len(lines) == len(b.faces)
        caulked = [mapfile.FACE.sub(lambda m: m.group(0).replace(f" {m.group(10)} ", " common/caulk ", 1), l)
                   for l in lines]
        rock = [c if sh == DIRT else l for l, c, (_, _, sh) in zip(lines, caulked, b.faces)]
        tops = [(n, d) for n, d, sh in b.faces if sh == DIRT]
        out = brush_text(rock + [plane_face(n, d - TOP) for n, d in tops], num)
        for n, d in tops:
            num += 1
            out += brush_text(caulked + [plane_face(-n, TOP - d)], num)
        num += 1
        swap[b.span] = out
    return C.replace_brushes(text, gone, swap)


def base_edit(text, work):
    """the decompiled map with the meshes' rock faces and the ground's tops unseen, the coach's wheel discs gone
    (wheels.py's models replace them), a box of caulk around it and the author's credit"""
    import mapfile
    world = mapfile.world_brushes(text)
    rock, plateaus, cave, kept = kinds(world)
    for k, v in (("rock", rock), ("plateaus", plateaus), ("cave", cave), ("kept", kept)):
        assert len(v) == COUNTS[k], (k, len(v))
    dirt = [b for b in world if any(sh == DIRT and n[2] > 0.05 for n, _, sh in b.faces)]
    assert len(dirt) == COUNTS["dirt"], len(dirt)
    meshed = {b.span for b in rock + cave}
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    discs = [b for b in world if WHEELS["brush_shader"] in b.shaders]
    assert len(discs) == COUNTS["discs"], len(discs)
    rims = {tuple(s) for s in json.loads((out / "wheels.json").read_text())["rims"]}
    hidden = {}
    for b in world:
        if b.span in rims:
            hidden[b.span] = C.hide(b.text, seen(b))
            continue
        faces = {i for i, (n, _, sh) in enumerate(b.faces)
                 if (b.span in meshed and sh in (ROCK, CAVE)) or (n[2] > 0.05 and sh == DIRT)}
        if faces:
            hidden[b.span] = C.hide_faces(b, faces)
    for b, faces in F.axle_ends(world, discs).items():
        hidden[b.span] = F.caulk_faces(b, faces)
    text = C.replace_brushes(text, [b.span for b in discs], hidden)
    # the houses' brushes become unseen and trans (detail), and some sealed the map: a box of caulk around
    # everything keeps it closed, flush with the outermost brushes (the sky box's walls)
    v = np.vstack([b.verts() for b in world if len(b.verts())])
    at = text.rindex("}", 0, text.index("// entity 1"))
    text = text[:at] + C.box_hull(v.min(0), v.max(0), 16) + text[at:]
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    return text.replace(old, f'"message" "{MESSAGE}"', 1)


def clip_z(ply, lo, hi):
    """the triangles of a PLY (y-up) wholly above hi or below lo left out, the other vertices beyond them moved to
    them: returns how many triangles"""
    head, body = ply.read_text().split("end_header\n", 1)
    lines = body.splitlines(keepends=True)
    nv = int(re.search(r"element vertex (\d+)", head).group(1))
    z = np.array([float(l.split()[1]) for l in lines[:nv]])
    out = (z > hi) | (z < lo)
    faces = [l for l in lines[nv:] if not ((z > hi)[[int(i) for i in l.split()[1:4]]].all() or
                                           (z < lo)[[int(i) for i in l.split()[1:4]]].all())]
    verts = [l if not o else " ".join([l.split()[0], f"{np.clip(zz, lo, hi):g}"] + l.split()[2:]) + "\n"
             for l, o, zz in zip(lines, out, z)]
    head = re.sub(r"element face \d+", f"element face {len(faces)}", head)
    ply.write_text(head + "end_header\n" + "".join(verts + faces))
    return len(lines) - nv - len(faces)


# solids whose inside hides a mesh's triangles (inside_cut): not see-through
SEE_THROUGH = r"water|glass|plant|fence|ladder|cartwheel|sky|lamp|web|trigger|clip"


def inside_cut(ply, brushes, tol=0.6):
    """the triangles of a PLY (y-up) with every corner inside (or within tol of) one of the brushes left out:
    cliffs.py sinks the fillet one unit into the solids the rock meets, but decimated it can lie on their faces
    (z-fighting with a balcony's floor, the ground); covered there anyway. Returns how many"""
    head, body = ply.read_text().split("end_header\n", 1)
    lines = body.splitlines(keepends=True)
    nv = int(re.search(r"element vertex (\d+)", head).group(1))
    V = np.array([l.split()[:3] for l in lines[:nv]], float)
    P = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)
    inside = np.zeros(nv, bool)
    for b in brushes:
        v = b.verts()
        if not len(v):
            continue
        k = np.flatnonzero(((P >= v.min(0) - tol) & (P <= v.max(0) + tol)).all(1) & ~inside)
        if len(k):
            n = np.array([f[0] for f in b.faces])
            d = np.array([f[1] for f in b.faces])
            inside[k[(P[k] @ n.T - d <= tol).all(1)]] = True
    faces = [l for l in lines[nv:] if not inside[[int(i) for i in l.split()[1:4]]].all()]
    head = re.sub(r"element face \d+", f"element face {len(faces)}", head)
    ply.write_text(head + "end_header\n" + "".join(lines[:nv] + faces))
    return len(lines) - nv - len(faces)


def unskirt(ply, brushes, reach=3.0, rise=8.0):
    """the foot's vertices within reach of a solid standing on the ground (a crate, a woodpile, a wall) and at most
    rise above its bottom moved to one unit under its bottom: cliffs.py places the foot by its field, not sunk into
    the solids it meets like the fillet, so where a plateau's rock lies under its top (TOP units) the foot
    stood as a band of rock around the crates on it. Returns how many vertices"""
    head, body = ply.read_text().split("end_header\n", 1)
    lines = body.splitlines(keepends=True)
    nv = int(re.search(r"element vertex (\d+)", head).group(1))
    V = np.array([l.split()[:3] for l in lines[:nv]], float)
    P = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)
    z = P[:, 2].copy()
    for b in brushes:
        v = b.verts()
        if not len(v):
            continue
        z0 = v[:, 2].min()
        k = np.flatnonzero(((P >= v.min(0) - reach) & (P <= v.max(0) + reach)).all(1) & (P[:, 2] > z0 - 1)
                           & (P[:, 2] <= z0 + rise))
        if len(k):
            n = np.array([f[0] for f in b.faces])
            d = np.array([f[1] for f in b.faces])
            near = k[(P[k] @ n.T - d <= reach).all(1)]
            z[near] = np.minimum(z[near], z0 - 1)
    moved = np.flatnonzero(z != P[:, 2])
    for i in moved:
        f = lines[i].split()
        lines[i] = " ".join([f[0], f"{z[i]:g}"] + f[2:]) + "\n"
    ply.write_text(head + "end_header\n" + "".join(lines))
    return len(moved)


def models(work):
    import mapfile
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_decompiled.map"
    bsp = work / f"orig/{NAME}.bsp"
    blender = C.blender
    blender(work, "wheels", dict(WHEELS, map=str(src), out=str(out)))
    world = mapfile.world_brushes(src.read_text())
    rock, _, cave, _ = kinds(world)
    meshed = {b.span for b in rock + cave}
    hiding = [b for b in world if b.span not in meshed and seen(b) and not any(re.search(SEE_THROUGH, x, re.I)
                                                                               for x in seen(b))]
    tops = [(b.verts().min(0), b.verts().max(0)) for b in world
            if any(sh == DIRT and n[2] > 0.05 for n, _, sh in b.faces)]
    standing = [b for b in hiding if not {ROCK, CAVE, DIRT} & set(b.shaders) and
                any(abs(b.verts()[:, 2].min() - hi[2]) < 1.5 and (b.verts().min(0)[:2] < hi[:2]).all() and
                    (b.verts().max(0)[:2] > lo[:2]).all() for lo, hi in tops)]
    for name, c in CLIFFS.items():
        rin = work / f"{NAME}_{name}.map"
        rin.write_text(rock_input(src.read_text(), sticks=name != "rock"))
        cfg = {k: v for k, v in c.items() if k not in ("model", "image", "second", "shift")}
        blender(work, "cliffs", dict(cfg, name=name, map=str(rin), out=str(out), paks=PAKS, bsp=str(bsp)), name)
        if "foot" in c:
            print(name, "fillet triangles dropped:", F.unfoot(out / f"{name}.ply", rin.read_text(), c, UNFOOT_ABOVE))
            print(name, "triangles in the sky or the cave dropped:", clip_z(out / f"{name}.ply", FLOOR, SKY - 0.25))
        print(name, "triangles inside other solids dropped:", inside_cut(out / f"{name}.ply", hiding))
        if "foot" in c:
            print(name, "foot vertices sunk under standing solids:", unskirt(out / f"{name}.ply", standing))
    blender(work, "ground", {"name": "dirt", "shaders": [DIRT], "cell": 48, "smooth": 40,
                             "blend": GROUND_BLEND, "map": str(src), "out": str(out), "paks": PAKS}, "dirt")
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(src.read_text(), work))
    blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=PAKS, fields=None))
    bld = json.loads((out / "buildings.json").read_text())
    clips = [b for b in mapfile.world_brushes(src.read_text()) if set(b.shaders) == {"common/botclip"}]
    gone = [F.cull_outside(out / m["model"], bsp, clips) for m in bld["models"]]
    print("buildings: dropped %d of %d triangles outside the map" % tuple(map(sum, zip(*gone))))


def edit(text, work):
    import mapfile
    text = base_edit(text, work)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    bld = json.loads((out / "buildings.json").read_text())
    wheels = json.loads((out / "wheels.json").read_text())
    assert wheels["report"]["wheels"] == COUNTS["wheels"], wheels["report"]
    spans = {tuple(s) for s in bld["brushes"]}
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    hidden = {s: C.hide(brushes[s].text, seen(brushes[s])) for s in spans}
    text = C.replace_brushes(text, [], hidden)
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it); the rock's, the
    # cave's and the ground's stay opaque: their brushes seal the map and shade it as in 1.1, the models lie on
    # or a few units in front of them
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    opaque = {HIDDEN + s for s in (ROCK, CAVE, DIRT)}
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / f"sgmaps_{NAME}.shader").write_text(GAME_SHADERS)
    (scripts / f"aa_{NAME}_sky.shader").write_text(SKY_COMPILE)
    (scripts / f"aa_{NAME}_glass.shader").write_text(GLASS_COMPILE)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n" + ("" if s in opaque else "\tsurfaceparm trans\n") + "}\n"
        for s in used))
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    # the rock casts its shadow itself: the hidden rock brushes cast none under today's q3map2 (br_comanchecanyon's
    # finding; here with _castshadows 0 the ground in the canyon walls' shade came out sunlit, 60-75 against
    # 1.1's 16-25, e.g. at -768 -1832 and under the porch at -1762 -338)
    ents = [dict(lit, model=f"{path}/{name}.ply", _remap=f"*;{c['model']}", _receiveshadows="1")
            for name, c in CLIFFS.items()]
    ents.append(dict(lit, model=f"{path}/dirt.ply", _remap=f"*;{GROUND[0]}", _receiveshadows="1"))
    for m in bld["models"] + wheels["models"]:
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}"))
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    return text


def package(work, out):
    """the game shaders go into the package with the map"""
    (out / "scripts").mkdir(exist_ok=True)
    shutil.copy(work / f"base/smokinguns/scripts/sgmaps_{NAME}.shader", out / "scripts")
