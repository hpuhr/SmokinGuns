"""br_farm ("Bobby's Old Farm - by Lt. Frag"): the steps tools/maps/build.py runs for this map (1.1 has no dm_
variant).

A Mexican farm for bank robbery at sunset: a field in the west where the blue team starts, yards of cracked
earth between plastered adobe walls capped with clay tiles, stone walls, a barn and sheds, a hacienda round a
courtyard in the east where the red team starts, and a mine under the middle. The ground is large flat brushes of
1.1's cracked earth (sg_sand/sand_ground1); their tops become models on the old faces with 1.1's plain sand of
the same set blended in broad patches against the tiling of the cracks (ground.py). The rock outcrops in the
field (sg_stone/Stone_Rock4e) and the mine's rock walls (Stone_Rock4c) are flat brush slabs; each set becomes
one mesh pushed out by layered noise (cliffs.py), little in the mine, the outcrops sloping into the earth in a
gentle foot; the rock brushes stay the unseen collision and cast the rock's shadow. The opaque brushwork of the
buildings becomes bevelled models with trim boards around doors and windows and on wooden corners, raised crate
frames and weathered roofs; the flat wheels become modelled ones.
The arcades' arches (patches), 1.1's brush plants and cacti, the windows and doors (func_breakable), the escape
trigger and all other entities keep their brushes and keys. The mine's and the hacienda's lamps (func_flare
patches of sg_sfx/lwhite) still light by their shader: the relight around each is as bright as 1.1's (no light
entities, unlike br_cobber). Brushes a model replaces stay as unseen collision. The original author stays
credited in the map's message.
"""
import importlib.util, json, re, shutil

from pathlib import Path

NAME = "br_farm"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
SG11 = Path("/usr/games/smokinguns")
PAKS = [str(SG11 / "smokinguns/sg_pak0.pk3"), str(SG11 / "smokinguns/included_fanpak0.pk3")]
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "Bobby's Old Farm - by Lt. Frag"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
COUNTS = {"rock": 5, "mine": 23, "sand": 112, "lamps": 20, "discs": 8, "wheels": 8}


def cobber():
    """br_cobber's recipe, for its helpers (the same kind of map: flat brush ground, rock slabs, a caulk hull)"""
    spec = importlib.util.spec_from_file_location("map_br_cobber_helpers", TOOLS / "br_cobber/map.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


C = cobber()

# the rock outcrops in the field: one mesh around their brushes, pushed out by broad bulges, strata and grain;
# 1.1's own image again in broad patches, shifted, against its repeats
ROCK = "sg_stone/Stone_Rock4e"
ROCK_MODEL = "textures/sg_stone/sgmaps_farm_rock4e"
# the mine's walls: the same, pushed out little, as players walk beside them everywhere
MINE = "sg_stone/Stone_Rock4c"
MINE_MODEL = "textures/sg_stone/sgmaps_farm_rock4c"
CLIFFS = {
    "rock": {"shaders": [ROCK], "model": ROCK_MODEL, "image": "sg_stone/stone_rock4e",
             "voxel": 5, "iso": 2, "keep": 8,
             "displace": {"noise": [[160, 110, 1.0], [300, 18, 0.8], [50, 30, 0.45], [16, 8, 0.2]],
                          "amp": 18, "low": 4, "near": [3, 24, 48, 120]},
             "tex": {"size": [234, 355], "tex": [0, 0, 0, 0.5, 0.5]},
             "blend": {"noise": [[500, 1.0], [180, 0.6], [60, 0.25]], "bias": 0.2, "softness": 0.35},
             "tris": 12000,
             # a gently sloped foot into the cracked earth, not the rock face standing on it in teeth
             "foot": {"shaders": ["sg_sand/sand_ground1"], "radius": 40, "sink": 7}},
    "mine": {"shaders": [MINE], "model": MINE_MODEL, "image": "sg_stone/stone_rock4c",
             "voxel": 4, "iso": 1.5, "keep": 6,
             "displace": {"noise": [[120, 90, 1.0], [240, 14, 0.7], [40, 24, 0.45], [12, 6, 0.2]],
                          "amp": 8, "low": 3, "near": [2, 16, 32, 64]},
             "tex": {"size": [234, 355], "tex": [0, 0, 0, 0.5, 0.5]},
             "blend": {"noise": [[400, 1.0], [150, 0.6], [50, 0.25]], "bias": 0.2, "softness": 0.35},
             "tris": 20000},
}

# the ground: name -> (1.1 shaders, game shader, base image, second image): 1.1's cracked earth with its plain
# sand in patches (the cracks' image repeats every 128 units)
GROUND = {
    "sand": (["sg_sand/sand_ground1"], "sg_sand/sgmaps_farm_sand", "sg_sand/sand_ground1",
             "sg_sand/sand_ground1d"),
}
GROUND_BLEND = {"noise": [[700, 1.0], [260, 0.6], [90, 0.3]], "bias": 0.7, "softness": 0.3}

# roofs (up faces, ranked by area): (1.1 shader, weathered copy, normal map or None)
ROOFS = [("sg_stone/Stone_Roof2f", "sg_stone/sgmaps_farm_roof2f", None),
         ("sg_wood2/Wood_Wood25b", "sg_wood2/sgmaps_farm_wood25b", None)]

# joekari's painted wheel (12 spokes) as in dm_fort; layout measured on wood_wheel1_trans
WHEEL = "joekari_wood/sgmaps_farm_wheel1"
WHEELS = {
    "brush_shader": "sg_metal/metal_cartwheel", "position_seed": True,
    "face_shader": WHEEL, "edge_shader": WHEEL + "_edge",
    "layout": {"rim": 0.81, "hub": 0.28, "nut": 0.1, "spoke_width": 0.09,
               "spokes": [12.0, 45.8, 74.2, 106.7, 131.75, 165.8, 192.25, 224.75, 253.2, 284.7, 312.2, 344.1],
               "tex_centre": [0.5011, 0.502], "tex_radius": 0.503},
    "width": 0.12, "segments": 40,
}

BUILDINGS = {
    "bevel_min_edge": 16, "fast_occlusion": True, "position_seed": True,
    # the ground and the rock stay brushes (their tops and rock faces unseen, models in front)
    "skip_shaders": [s for g in GROUND.values() for s in g[0]] + [ROCK, MINE],
    "not_occluders": ["common/weapclip", "common/nodraw", "common/ladder", "common/donotenter"],
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank (dm_fort's)
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117, "min_corner_face": 6},
    "window": r"window", "door": r"door",
    "wall": r"^sg_wood",
    "not_wall": r"crate|door|window|roof|furniture|coach|cartwheel|ladder|fence|filling|shelf|books|food|tree|"
                r"gib|frontwood",
    "weather": {"shaders": {a: b for a, b, _ in ROOFS}, "min_up": 0.3,
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3},
    # crate1 paints a frame and a brace (dm_fort's measurements)
    "crates": {"shaders": ["sg_wood1/Wood_Crate1"],
               "layout": {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]],
                          "brace_width": 0.085, "depth": 0.04}},
}

# the map's ceiling is a sky brush 176 units up, on which flat roofs and walls end: a hidden (see-through)
# brush there let the sky light the luxels under it (an orange band along the tops of the barns' walls). Such
# brushes get an opaque, unseen copy of their top unit, as 1.1's opaque brushes culled the sky's face there;
# opaque whole, they would black out the models' bevels inside them. The 1.1 shaders of those brushes:
SHADE_SHADERS = ["sg_stone/Stone_Roof2f", "sg_wood2/Wood_Wood15", "sg_wood2/Wood_Wood25b",
                 "sg_dirt/dirt_Erosion3", "sg_dirt/dirt_erosion3b", "sg_stone/Stone_Ground1d"]
SHADE = "_shade"  # suffix of the copy's shader names (each takes its 1.1 shader's line in the .tex)

# the mine's and the hacienda's lamps: sg_sfx/lwhite's q3map_surfacelight lights them still; measured around
# each lamp without a light entity, the relight came out 0.8 to 1.6 times 1.1 (one 2.3, where new sunlit roof
# tops lie within reach of the measure) (0 = no light entities)
LAMP_LIGHT = 0
LAMP_COLOUR = "1 0.92 0.8"


def image(name):
    """a texture's image path as the paks spell it (Daemon looks images up by exact name)"""
    import zipfile
    for pak in PAKS:
        for n in zipfile.ZipFile(pak).namelist():
            if n.lower().rsplit(".", 1)[0] == ("textures/" + name).lower():
                return n.rsplit(".", 1)[0][len("textures/"):]
    raise KeyError(name)


def rock_shader(new, image):
    """1.1's rock with its own image again in broad patches, shifted against the repeats"""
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
		diffuseMap textures/{image}
		tcMod transform 1 0 0 1 0.43 0.29
		blendFunc blend
		alphaGen vertex
	}}
}}
"""


GAME_SHADERS = (f"// tools/maps/{NAME}/map.py: shaders of the rebuilt {NAME}\n" +
                "".join(rock_shader(c["model"][len("textures/"):], image(c["image"])) for c in CLIFFS.values()) +
                "".join(C.ground_shader(new, image(base), image(second))
                        for _, new, base, second in GROUND.values()) +
                "".join(C.roof_shader(new, image(old), norm) for old, new, norm in ROOFS))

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

# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {**{c["model"]: "textures/" + c["shaders"][0] for c in CLIFFS.values()},
               **{f"textures/{s}{SHADE}": "textures/" + s for s in SHADE_SHADERS},
               **{"textures/" + new: "textures/" + old[0] for old, new, _, _ in GROUND.values()},
               **{"textures/" + b: "textures/" + a for a, b, _ in ROOFS}}


def ground_shaders():
    return {s for g in GROUND.values() for s in g[0]}


def lamps(text):
    """the centres of the func_flare lamps (patches of sg_sfx/lwhite)"""
    import numpy as np
    out = []
    for e in re.split(r"(?=// entity \d+\n)", text)[1:]:
        if '"func_flare"' in e and "sg_sfx/lwhite" in e:
            v = np.array([[float(x) for x in m] for m in
                          re.findall(r"\( ([-\d.]+) ([-\d.]+) ([-\d.]+) [-\d.]+ [-\d.]+ \)", e)])
            out.append(np.round((v.min(0) + v.max(0)) / 2, 1))
    return out


def axle_ends(world, discs, depth=6):
    """the faces of other brushes that lie flat inside a wheel's hub (the ends of 1.1's axles): brush -> faces"""
    import numpy as np
    import mapfile
    out = {}
    for d in discs:
        v = d.verts()
        c, size = (v.min(0) + v.max(0)) / 2, v.max(0) - v.min(0)
        a = np.eye(3)[size.argmin()]
        for b in world:
            if b is d:
                continue
            for i, (n, dist, sh) in enumerate(b.faces):
                if sh.startswith("common/") or abs(n @ a) < 0.99 or abs(dist - n @ c) > depth:
                    continue
                p = mapfile.face_polygon(b, i)
                if len(p) and np.linalg.norm((p.mean(0) - c) - ((p.mean(0) - c) @ a) * a) < 0.2 * size.max():
                    out.setdefault(b, set()).add(i)
    return out


def caulk_faces(brush, faces):
    """the brush's text with the faces (indexes) caulked: buildings.py leaves them out, the brush stays solid"""
    import mapfile
    k = -1

    def sub(m):
        nonlocal k
        k += 1
        return m.group(0).replace(f" {m.group(10)} ", " common/caulk ", 1) if k in faces else m.group(0)
    return mapfile.FACE.sub(sub, brush.text)


def shade_tops(bld, hidden, world, depth=1):
    """opaque, unseen copies of the top depth units of the hidden building brushes whose tops touch the sky's
    brushes (the map's ceiling): brush texts for the world"""
    import numpy as np
    sky = [(v.min(0), v.max(0)) for v in (b.verts() for b in world if any("sg_sky/" in s for s in b.shaders))]
    out = []
    for b in bld:
        v = b.verts()
        lo, hi = v.min(0), v.max(0)
        if not any(abs(a[2] - hi[2]) < 0.5 and (lo[:2] < z[:2] - 1).all() and (hi[:2] > a[:2] + 1).all()
                   for a, z in sky):
            continue
        shaders = {s for s in b.shaders if not s.startswith("common/")}
        assert shaders <= set(SHADE_SHADERS), shaders
        t = hidden[b.span]
        for s in shaders:
            t = t.replace(f" {HIDDEN}{s} ", f" {HIDDEN}{s}{SHADE} ")
        z = hi[2] - depth
        face = f"\t\t( 0 0 {z:g} ) ( 1 0 {z:g} ) ( 0 1 {z:g} ) common/caulk 0 0 0 0.5 0.5 0 0 0"
        k = t.rindex("\n\t}")
        out.append(t[:k] + "\n" + face + t[k:])
    print("shaded tops:", len(out))
    return out


def base_edit(text, work):
    """the decompiled map with the rock's and the replaced ground's faces unseen, the wheel discs gone (wheels.py's
    models replace them, their rims hidden), a box of caulk around it and the author's credit"""
    import numpy as np
    import mapfile
    world = mapfile.world_brushes(text)
    for name, c in CLIFFS.items():
        n = sum(1 for b in world if set(c["shaders"]) & set(b.shaders))
        assert n == COUNTS[name], (name, n)
    for name, (shaders, _, _, _) in GROUND.items():
        tops = [b for b in world if any(sh in shaders and n[2] > 0.05 for n, _, sh in b.faces)]
        assert len(tops) == COUNTS[name], (name, len(tops))
    rocks = {s for c in CLIFFS.values() for s in c["shaders"]}
    ground = ground_shaders()
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    discs = [b for b in world if WHEELS["brush_shader"] in b.shaders]
    assert len(discs) == COUNTS["discs"], len(discs)
    rims = {tuple(s) for s in json.loads((out / "wheels.json").read_text())["rims"]}
    hidden = {}
    for b in world:
        if b.span in rims:
            hidden[b.span] = C.hide(b.text, {x for x in b.shaders if not x.startswith("common/")})
            continue
        faces = {i for i, (n, _, sh) in enumerate(b.faces) if sh in rocks or (n[2] > 0.05 and sh in ground)}
        if faces:
            hidden[b.span] = C.hide_faces(b, faces)
    for b, faces in axle_ends(world, discs).items():
        hidden[b.span] = caulk_faces(b, faces)
    text = C.replace_brushes(text, [b.span for b in discs], hidden)
    # the buildings' brushes become unseen and trans (detail), and some sealed the map: a box of caulk around
    # everything keeps it closed, flush with the outermost brushes (the sky box's walls)
    v = np.vstack([b.verts() for b in world if len(b.verts())])
    at = text.rindex("}", 0, text.index("// entity 1"))
    text = text[:at] + C.box_hull(v.min(0), v.max(0), 16) + text[at:]
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    return text.replace(old, f'"message" "{MESSAGE}"', 1)


def cull_outside(obj, bsp, clips):
    """br_cobber's cull_outside_obj (drops the triangles of a model with 1.1's map on neither side), but a point
    inside a botclip brush counts as inside the map: 1.1's BSP gives those volumes no vis cluster (the closed
    houses west of the barn lie in one), though it drew the faces in them, the windows' reveals among them"""
    import numpy as np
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
    inside = clusters(bsp, P) >= 0
    for b in clips:
        inside |= np.all([P @ nn <= d for nn, d, _ in b.faces], axis=0)
    keep = inside.reshape(8, -1).any(0)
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


def unfoot(ply, text, c, above=168):
    """cliffs.py keeps triangles up to the foot's radius from the rock, along every solid it meets: under the
    sky's ceiling (176 up), which the outcrops at the field's edge reach, that drew a plate 40 units wide.
    Triangles more than keep (+1) units from the rock brushes and above the given height are left out (the
    rock's own push stays far below: faces looking up get at most low)"""
    import numpy as np
    import mapfile
    rock = [b for b in mapfile.world_brushes(text) if set(c["shaders"]) & set(b.shaders)]
    head, body = ply.read_text().split("end_header\n", 1)
    lines = body.splitlines(keepends=True)
    nv = int(re.search(r"element vertex (\d+)", head).group(1))
    V = np.array([l.split()[:3] for l in lines[:nv]], float)
    P = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)  # the file is y-up
    F = np.array([l.split()[1:4] for l in lines[nv:]], int)
    C = P[F].mean(1)
    d = np.min([np.max([C @ n - dd for n, dd, _ in b.faces], axis=0) for b in rock], axis=0)
    drop = (d > c["keep"] + 1) & (C[:, 2] > above)
    faces = [l for l, x in zip(lines[nv:], drop) if not x]
    head = re.sub(r"element face \d+", f"element face {len(faces)}", head)
    ply.write_text(head + "end_header\n" + "".join(lines[:nv] + faces))
    return int(drop.sum())


def models(work):
    import mapfile
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_decompiled.map"
    bsp = work / f"orig/{NAME}.bsp"
    blender = C.blender
    blender(work, "wheels", dict(WHEELS, map=str(src), out=str(out)))
    for name, c in CLIFFS.items():
        cfg = {k: v for k, v in c.items() if k not in ("model", "image")}
        blender(work, "cliffs", dict(cfg, name=name, map=str(src), out=str(out), paks=PAKS, bsp=str(bsp)), name)
        if "foot" in c:
            print(name, "fillet triangles dropped:", unfoot(out / f"{name}.ply", src.read_text(), c))

    for name, (shaders, _, _, _) in GROUND.items():
        blender(work, "ground", {"name": name, "shaders": shaders, "cell": 48, "smooth": 40,
                                 "blend": GROUND_BLEND, "map": str(src), "out": str(out), "paks": PAKS}, name)
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(src.read_text(), work))
    blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=PAKS, fields=None))
    bld = json.loads((out / "buildings.json").read_text())
    clips = [b for b in mapfile.world_brushes(src.read_text()) if set(b.shaders) == {"common/botclip"}]
    gone = [cull_outside(out / m["model"], bsp, clips) for m in bld["models"]]
    print("buildings: dropped %d of %d triangles outside the map" % tuple(map(sum, zip(*gone))))


def edit(text, work):
    import mapfile
    lights = lamps(text)
    assert len(lights) == COUNTS["lamps"], len(lights)
    text = base_edit(text, work)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    bld = json.loads((out / "buildings.json").read_text())
    wheels = json.loads((out / "wheels.json").read_text())
    assert wheels["report"]["wheels"] == COUNTS["wheels"], wheels["report"]
    spans = {tuple(s) for s in bld["brushes"]}
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    hidden = {s: C.hide(brushes[s].text, {x for x in brushes[s].shaders if not x.startswith("common/")})
              for s in spans}
    text = C.replace_brushes(text, [], hidden)
    at = text.rindex("}", 0, text.index("// entity 1"))
    text = text[:at] + "".join(shade_tops([brushes[s] for s in spans], hidden, brushes.values())) + text[at:]
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it); the rock's and
    # the ground's stay opaque: their brushes seal the map and shade it as in 1.1, the models lie on or a few
    # units in front of them; so do the top units under the sky (shade_tops)
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    opaque = {HIDDEN + s for c in CLIFFS.values() for s in c["shaders"]} | {HIDDEN + s for s in ground_shaders()}
    opaque |= {s for s in used if s.endswith(SHADE)}
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / f"sgmaps_{NAME}.shader").write_text(GAME_SHADERS)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n" + ("" if s in opaque else "\tsurfaceparm trans\n") + "}\n"
        for s in used))
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    # the rock casts no shadow of its own: its opaque brushes inside cast 1.1's, and the mesh's bumps, shadowing
    # each other in the low sun, drew the shadow's edge across the decimated triangles in teeth
    ents = [dict(lit, model=f"{path}/{name}.ply", _remap=f"*;{c['model']}", _receiveshadows="1", _castshadows="0")
            for name, c in CLIFFS.items()]
    for name, (_, new, _, _) in GROUND.items():
        ents.append(dict(lit, model=f"{path}/{name}.ply", _remap=f"*;textures/{new}", _receiveshadows="1"))
    for m in bld["models"] + wheels["models"]:
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}"))
    for x, y, z in lights if LAMP_LIGHT else []:
        ents.append({"classname": "light", "origin": f"{x:g} {y:g} {z:g}", "light": str(LAMP_LIGHT),
                     "_color": LAMP_COLOUR})
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    return text


def package(work, out):
    """the game shaders go into the package with the map"""
    (out / "scripts").mkdir(exist_ok=True)
    shutil.copy(work / f"base/smokinguns/scripts/sgmaps_{NAME}.shader", out / "scripts")
