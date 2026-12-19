"""dm_dawnfort ("DawnFort - By Breli"): the steps tools/maps/build.py runs for this map.

A town in a hollow between stone hills, under pines. The ground is sg_blend/dirt_to_grass (cracked dirt,
grass where 1.1's alphaMod volumes paint it) on GenSurf prisms, quads and hand-made pieces; it becomes one
smooth mesh (seen) and a coarser copy (collision), with 1.1's grass painting frayed by noise. The hills
(sg_stone/stone_mc2) stay brushes, lit smoothly across their facets by a compile-only shader. The opaque
brushwork of the houses becomes bevelled models with corner boards; crates get raised frames, roofs
weathered patches. 1.1's baked misc_models (pines, the oak, wagons, crate stacks, mats, items), which
decompiling loses, come back as models. Bushes and grass on the grassy edges, rocks under the hills.
"""
import json, os, shutil, subprocess

import numpy as np
from pathlib import Path

NAME = "dm_dawnfort"
# 1.1 ships br_dawnfort as the same bsp byte for byte: build.py packages a copy under that name
ALIASES = ["br_dawnfort"]
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
BPY = os.environ.get("BPY_PYTHON", str(Path.home() / "tools/stunts_remaster/env/bin/python"))
SG11 = Path(os.environ.get("SG11", "/usr/games/smokinguns"))
PAK = SG11 / "smokinguns/sg_pak0.pk3"
SHADER = "sg_blend/dirt_to_grass"
HILLS = "sg_stone/stone_mc2"
CLIP_SHADER = "textures/sg_sand/sgmaps_clip"
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
MESSAGE = "DawnFort - By Breli, remastered by hpuhr"
# the inside of 1.1's sky box (sg_sky/fire-storm brushes); the floor is the ground's caulk
SKY_INSIDE = ((-1584, -1488, -1e6), (1088, 1968, 448))

# 1.1's alphaMod volumes: q3map_alphaMod set A on the ground's vertices; dirt_to_grass shows the grass by
# 1 - A (alphaGen oneminusvertex). The terrain takes the grass weight from 1.1's BSP, where q3map2 set it
# on every vertex it made; the volumes' corners of the decompiled ground miss the small ones
VOLUMES = {"sg_alphamap/alpha_0": 1.0, "sg_alphamap/alpha_025": 0.75, "sg_alphamap/alpha_050": 0.5,
           "sg_alphamap/alpha_075": 0.25, "sg_alphamap/alpha_085": 0.15, "sg_alphamap/alpha_100": 0.0}

TERRAIN = {
    # dirt_to_grass: q3map_tcGen ivector ( 256 0 0 ) ( 0 256 0 ), one repeat per 256 units
    "shader": SHADER, "texsize": [256, 256], "brushes": "any", "trim": 32,
    # the town's sightlines stay close to 1.1's: a smaller change where players walk than on dm_fort
    "step": 16, "sigma": 80, "limit": 16, "limit_out": 48, "lock_blend": 112,
    # wavelength, amplitude on flat ground, on slopes (units)
    "noise": [[900, 2, 14], [360, 1.2, 6], [120, 0.8, 3], [40, 0.4, 1.2]],
    "noise_out": 2.0,
    "tris": 14000, "clip_tris": 7000, "clip_step": 32,
    # weight of the grass: 1.1's painting, its half-grass parts mottled by noise
    "blend": {"noise": [[300, 0.4], [120, 0.3], [50, 0.2]], "slope": 0, "outside": 0,
              "bias": 0, "softness": 0.5, "volumes": VOLUMES, "volume_soft": 24, "volume_weight": 2,
              "bsp": f"{PAK}:maps/{NAME}.bsp", "bsp_invert": True, "max_edge": 64, "tol": 0.1},
}

# the ground: 1.1's two textures of dirt_to_grass, the grass blended over the dirt by vertex alpha
GROUND = "textures/sg_blend/sgmaps_dawnfort_ground"
# vertex-lit 1.1 shaders as lightmapped copies: q3map2 gives a misc_model's vertices no light for
# rgbGen vertex. The pines' branches are two-sided with one lightmap, so they take the sun on both sides
# (their dark back sides, which q3map_backShader added in 1.1, are left out).
PINE = "textures/sg_plant/sgmaps_pinebranch"
# (1.1's fern would fit better, but its HD version lost its alpha channel)
PLANTS = {"sgmaps_mixed": "sg_plant/plant_mixed", "sgmaps_wheat": "sg_grass/grass_wheat"}


def plant_shader(name, image, norm=False):
    return f"""
textures/sg_plant/{name}
{{
	qer_editorimage textures/{image}.tga
	surfaceparm trans
	surfaceparm alphashadow
	surfaceparm nonsolid
	surfaceparm nomarks
	cull none
	q3map_forceSunlight
	{{
		diffuseMap textures/{image}
{f"		normalMap textures/{image}_norm" + chr(10) if norm else ""}		alphaFunc GE128
	}}
}}
"""


def weathered(name, image):
    return f"""
textures/sg_wood3/{name}
{{
	qer_editorimage textures/{image}.jpg
	{{
		diffuseMap textures/{image}
		normalMap textures/{image}_norm
	}}
	{{
		map $whiteimage
		blendFunc GL_ZERO GL_ONE_MINUS_SRC_ALPHA
		alphaGen vertex
	}}
}}
"""


GAME_SHADERS = f"""// tools/maps/{NAME}/map.py: shaders of the rebuilt {NAME}
{GROUND}
{{
	qer_editorimage textures/sg_blend/dirt_to_grass.tga
	surfaceparm dust
	{{
		diffuseMap textures/sg_dirt/dirt_mc1
	}}
	{{
		diffuseMap textures/sg_grass/grass_mc2
		blendFunc blend
		alphaGen vertex
	}}
}}
""" + plant_shader("sgmaps_pinebranch", "sg_plant/plant_pinebranch", True) + \
    "".join(plant_shader(n, i) for n, i in PLANTS.items()) + \
    weathered("sgmaps_roof001", "sg_wood3/wood_roof001") + \
    weathered("sgmaps_roof002", "sg_wood3/wood_roof002") + """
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

# read only by q3map2 (the work folder's base, never shipped): the hills' facets lit smoothly, as 1.1's
# own phong cliff shader (textures/sg_stone/stone_gray) does; at runtime stone_mc2 stays implicit
# 1.1's light came from the shipped sky's sun (from 280 at 45, white), but weaker: relit with it the facings
# it reaches were too bright (lightcheck.py: up x1.43, S 1.61, E 1.44 against N 1.19, W 1.24). Compile-only
# copy with the sun 1.1 had (loaded before the pk3's sg.shader, so it wins; not packaged).
SKY_SUN = 28
SKY_COMPILE = f"""textures/sg_sky/fire-storm
{{
	qer_editorimage env/fire-storm512_ft.tga
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm nodlight
	surfaceparm sky
	nopicmip
	nomipmaps
	q3map_sunExt 1 1 1 {SKY_SUN} 280 45 2 8
	q3map_lightmapFilterRadius 0 8
	q3map_skylight 100 3
	skyparms env/fire-storm512 128 -
}}
"""

COMPILE_SHADERS = f"""// tools/maps/{NAME}/map.py: compile-only shaders
textures/{HILLS}
{{
	qer_editorimage textures/{HILLS}.jpg
	q3map_shadeAngle 120
	{{
		map $lightmap
		rgbGen identity
	}}
	{{
		map textures/{HILLS}.jpg
		blendFunc GL_DST_COLOR GL_ZERO
		rgbGen identity
	}}
}}
"""

# shaders of new surfaces that take another shader's line in maps/dm_dawnfort.tex (material, colour)
TEX_ALIASES = {CLIP_SHADER: "textures/" + SHADER, GROUND: "textures/" + SHADER,
               PINE: "textures/sg_plant/plant_pinebranch_nowind",
               "textures/sg_wood3/sgmaps_roof001": "textures/sg_wood3/wood_roof001",
               "textures/sg_wood3/sgmaps_roof002": "textures/sg_wood3/wood_roof002"}
# 1.1's window glass draws milky white in Daemon with relit lightmaps: a copy (glass.py), swapped in
# at the end of edit(), after buildings.py has taken the glass as see-through
import glass  # noqa: E402 (tools/maps is on sys.path)
GAME_SHADERS += glass.shader(NAME)
TEX_ALIASES.update(glass.tex_alias(NAME))

# 1.1's misc_models, baked into its BSP, back as models
BSPMODELS = {
    "bsp": f"{PAK}:maps/{NAME}.bsp",
    "skip": ["textures/sg_plant/plant_pinebranch_back_nowind", "textures/sg_plant/plant_vine06_back"],
    "remap": {"textures/sg_plant/plant_pinebranch_nowind": PINE},
}

# the wagons' flat alpha wheels become modelled ones, after joekari's painted wheel (dm_fort/map.py)
CARTWHEEL = "sg_metal/metal_cartwheel"
WHEELS = {
    "brush_shader": CARTWHEEL,
    "face_shader": "joekari_wood/sgmaps_wheel1", "edge_shader": "joekari_wood/sgmaps_wheel1_edge",
    "layout": {"rim": 0.81, "hub": 0.28, "nut": 0.1, "spoke_width": 0.09,
               "spokes": [12.0, 45.8, 74.2, 106.7, 131.75, 165.8, 192.25, 224.75, 253.2, 284.7, 312.2, 344.1],
               "tex_centre": [0.5011, 0.502], "tex_radius": 0.503},
    "width": 0.12, "segments": 40,
}

# 1.1's textures: stone of the hills under them, bushes and grass (PLANTS: 1.1's shaders with forced
# sunlight) on the grassy edges, few and small where players walk
SCATTER = {
    "keep_off": 40,
    "rocks": {"shaders": [HILLS], "count": 30, "size": [24, 64], "repeat": 128},
    "plants": [
        {"shader": "sg_plant/sgmaps_mixed", "inside": 6, "outside": 80, "size": [44, 40]},
        {"shader": "sg_plant/sgmaps_wheat", "inside": 10, "outside": 110, "size": [56, 22]},
    ],
}

BUILDINGS = {
    "bevel_min_edge": 24,
    # the hills stay brushes (phong-lit, COMPILE_SHADERS)
    "skip_shaders": [HILLS],
    # corner boards of the dark timber the houses are framed with (grain along t; any column is clean)
    "trim": {"shader": "sg_wood2/wood_filling3", "scale": 0.5, "plank": 36},
    "window": r"window", "door": r"door",
    "wall": r"^sg_wood",
    "not_wall": r"crate|door|window|roof|furniture|filling|wood_wood011|ladder|gib|fence|tree|stump",
    # roofs: weathered patches break up the tiling (see dm_fort/map.py)
    "weather": {"shaders": {"sg_wood3/wood_roof001": "sg_wood3/sgmaps_roof001",
                            "sg_wood3/wood_roof002": "sg_wood3/sgmaps_roof002"},
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3, "min_up": 0.3},
    # crate1 paints a frame and a brace (dm_fort's measurements), crate3b a frame of 0.164 of the tile
    "crates": {"shaders": ["sg_wood1/wood_crate1", "sg_wood1/wood_crate3b"],
               "layout": {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]],
                          "brace_width": 0.085, "depth": 0.04},
               "layouts": {"sg_wood1/wood_crate3b": {"post": 0.164, "rail": 0.164, "depth": 0.04}}},
}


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


def lowered(b, fields, margin=4):
    """a ground brush as caulk with its tops lowered under the new ground (by the most the ground sinks
    over the brush, plus margin): the ground brushes were the map's floor and the ceilings of its cellars,
    so they stay, as seal. None where the brush is too thin for that."""
    import mapfile
    from terrain import footprint
    m, v = footprint(b, fields["X"], fields["Y"])
    m = m if m is not None and m.any() else None
    drop = max(float((fields["C"] - fields["H"])[m].max()), 0) + margin if m is not None else margin

    def move(mt):
        p = np.array([float(x) for x in mt.groups()[:9]]).reshape(3, 3)
        n = np.cross(p[2] - p[0], p[1] - p[0])
        dz = drop if n[2] > 0.05 * np.linalg.norm(n) else 0
        pts = " ".join(f"( {x:g} {y:g} {z - dz:g} )" for x, y, z in p)
        return f"{pts} common/caulk 0 0 0 0.5 0.5"
    text = mapfile.FACE.sub(move, b.text)
    v = mapfile.Brush(text, None).verts()
    return text if len(v) >= 4 and np.ptp(v[:, 2]) >= 2 else None


def base_edit(text, work):
    """the decompiled map without the ground brushes, with what stood on the old ground sunk into the new"""
    import mapfile
    from terrain import is_ground, sink_grounded
    brushes = mapfile.world_brushes(text)
    ground = [b for b in brushes if is_ground(b, SHADER, True)]
    assert len(ground) == 785, len(ground)
    prisms = [b for b in ground if len(b.faces) == 5]
    assert len(prisms) == 699, len(prisms)
    every = [mapfile.Brush(m.group(0), (m.start(), m.end())) for m in mapfile.BRUSH.finditer(text)]
    skip = {b.span for b in ground}
    fields = np.load(work / f"base/smokinguns/models/sgmaps/{NAME}/terrain_fields.npz")
    sunk = sink_grounded([b for b in every if b.span not in skip], fields)
    print("sunk into the ground:", len(sunk))
    # the ground brushes were the map's floor: they stay as caulk under the new ground, or go if too thin
    seal = {b.span: lowered(b, fields) for b in ground}
    gone = [s for s, t in seal.items() if t is None]
    print("ground brushes kept as seal:", len(seal) - len(gone), "removed:", len(gone))
    sunk.update({s: t for s, t in seal.items() if t is not None})
    # 1.1's alphaMod volumes would set the alpha of the new ground's vertices too, in 1.1's sense (the
    # terrain has 1.1's weights from its BSP)
    volumes = [b.span for b in every if set(b.shaders) & set(VOLUMES)]
    print("alphaMod volumes removed:", len(volumes))
    text = replace_brushes(text, gone + volumes, sunk)
    text = inside_sky(text)
    assert '"message" "DawnFort - By Breli"' in text
    return text.replace('"message" "DawnFort - By Breli"', f'"message" "{MESSAGE}"', 1)


def inside_sky(text):
    """the brushes cut to the inside of the sky box. Hills reach up to 120 units through its walls; in 1.1
    the void dropped those parts, but the hull (edit) keeps them, and the sky hides nothing behind it"""
    import mapfile
    lo, hi = np.array(SKY_INSIDE[0], float), np.array(SKY_INSIDE[1], float)
    every = [mapfile.Brush(m.group(0), (m.start(), m.end())) for m in mapfile.BRUSH.finditer(text)]
    gone, cut = [], {}
    for b in every:
        if any(s.startswith("sg_sky/") for s in b.shaders):
            continue
        polys = [q for q in (np.array(mapfile.face_polygon(b, i)) for i in range(len(b.faces))) if len(q) >= 3]
        if not polys:
            continue
        p = np.concatenate(polys)
        if (p.min(0) >= hi - 0.5).any() or (p.max(0) <= lo + 0.5).any():
            gone.append(b.span)
            continue
        planes = [(n, hi * np.abs(n)) for n in np.eye(3) if (p.max(0) - hi) @ n > 0.5] + \
                 [(-n, lo * np.abs(n)) for n in np.eye(3) if (lo - p.min(0)) @ n > 0.5]
        if planes:
            faces = plane_brush(planes, "common/caulk").split("\n")[2:-2]
            cut[b.span] = b.text.replace("\n\t}\n", "\n" + "\n".join(faces) + "\n\t}\n")
    print("brushes cut to the sky box:", len(cut), "outside it:", len(gone))
    return replace_brushes(text, gone, cut)


def parts(v, f):
    """the connected parts of a mesh: arrays of vertex indices (union-find over the triangles' corners)"""
    parent = np.arange(len(v))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for a, b, c in f:
        ra, rb, rc = root(a), root(b), root(c)
        parent[rb] = ra
        parent[rc] = ra
    roots = np.array([root(i) for i in range(len(v))])
    return [np.nonzero(roots == r)[0] for r in np.unique(roots[np.unique(f)])]


def model_feet(out):
    """box brushes under the parts of 1.1's models (bspmodels.py) that stand on the ground: terrain.py
    keeps the old ground height under brushes, so trunks and crate stacks neither float nor sink. The
    shader is only a name for terrain.py (any shader but a tool one locks)."""
    from terrain import read_obj
    boxes = []
    for m in json.loads((out / "bspmodels.json").read_text())["models"]:
        v, f = read_obj(out / m["model"])
        for idx in parts(v, f):
            p = v[idx]
            low = p[p[:, 2] < p[:, 2].min() + 8]
            boxes.append((low.min(0) - [1, 1, 0], low.max(0) + [1, 1, 8]))
    text = "".join(box_brush(lo, hi, "sgmaps_lock/model", 90000 + k) for k, (lo, hi) in enumerate(boxes))
    return text, len(boxes)


def plane_brush(planes, shader, num=0):
    """a brush from (outward normal, point) pairs"""
    faces = []
    for n, q in planes:
        n, q = np.asarray(n, float), np.asarray(q, float)
        t1 = np.cross(n, [0, 0, 1] if abs(n[2]) < 0.9 else [1, 0, 0])
        t1 /= np.linalg.norm(t1)
        pts = (q, q + 64 * t1, q + 64 * np.cross(t1, n))  # mapfile: normal = (p2 - p0) x (p1 - p0)
        faces.append("\t\t" + " ".join(f"( {x:.3f} {y:.3f} {z:.3f} )" for x, y, z in pts) +
                     f" {shader} 0 0 0 0.5 0.5 0 0 0")
    return f"\t// brush {num}\n\t{{\n" + "\n".join(faces) + "\n\t}\n"


def wheel_discs(out):
    """1.1's wagon wheels are alpha-tested quads in the wagon models: each becomes a disc brush (in a map of
    its own) for wheels.py, with the radius of the wheel painted on metal_cartwheel (0.465 of the quad)"""
    from terrain import read_obj
    m = next(m for m in json.loads((out / "bspmodels.json").read_text())["models"]
             if m["shader"] == "textures/" + CARTWHEEL)
    v, f = read_obj(out / m["model"])
    brushes = []
    for k, idx in enumerate(parts(v, f)):
        p = v[idx]
        c = p.mean(0)
        a = np.cross(p[1] - p[0], p[2] - p[0])
        a /= np.linalg.norm(a)
        j = 1 + np.argmin(np.linalg.norm(p[1:] - p[0], axis=1))  # a corner next to p[0], not across
        e1 = p[j] - p[0] - a * (a @ (p[j] - p[0]))
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(a, e1)
        h = 0.93 * 0.5 * max(np.ptp(p @ e1), np.ptp(p @ e2))  # the disc's half side: the wheel's radius
        planes = [(sg * e, c + sg * h * e) for e in (e1, e2) for sg in (1, -1)] + \
                 [(sg * a, c + sg * a) for sg in (1, -1)]
        brushes.append(plane_brush(planes, CARTWHEEL, k))
    return '// entity 0\n{\n"classname" "worldspawn"\n' + "".join(brushes) + "}\n", len(brushes)


def models(work):
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_decompiled.map"
    blender(work, "bspmodels", dict(BSPMODELS, map=str(src), out=str(out)))
    # the terrain keeps the ground under 1.1's models as it was
    feet, n = model_feet(out)
    text = src.read_text()
    at = text.index("// entity 1")
    at = text.rindex("}", 0, at)  # the end of the worldspawn
    locked = work / f"{NAME}_terrain.map"
    locked.write_text(text[:at] + feet + text[at:])
    print("model feet:", n)
    blender(work, "terrain", dict(TERRAIN, map=str(locked), out=str(out)))
    discs, n = wheel_discs(out)
    assert n == 8, n  # two wagons
    (work / f"{NAME}_wheels.map").write_text(discs)
    blender(work, "wheels", dict(WHEELS, map=str(work / f"{NAME}_wheels.map"), out=str(out)))
    blender(work, "scatter", dict(SCATTER, fields=str(out / "terrain_fields.npz"), ground=str(out / "terrain.ply"),
                                  out=str(out)))
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(src.read_text(), work))
    paks = [str(PAK), str(SG11 / "smokinguns/included_fanpak0.pk3")]
    blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=paks,
                                    fields=str(out / "terrain_fields.npz")))


def box_brush(lo, hi, shader="common/caulk", num=0):
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    planes = [((x0, 0, 0), (x0, 1, 0), (x0, 0, 1)), ((x1, 0, 0), (x1, 0, 1), (x1, 1, 0)),
              ((0, y0, 0), (0, y0, 1), (1, y0, 0)), ((0, y1, 0), (1, y1, 0), (0, y1, 1)),
              ((0, 0, z0), (1, 0, z0), (0, 1, z0)), ((0, 0, z1), (0, 1, z1), (1, 0, z1))]
    faces = "\n".join("\t\t" + " ".join(f"( {a:g} {b:g} {c:g} )" for a, b, c in pl) +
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
                a = a.copy(); a[k] = hi[k]
            else:
                b = b.copy(); b[k] = lo[k]
            out += box_brush(a, b)
    return out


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
    # hidden brushes don't seal the map (trans), and the tunnels under the town were walled by them: a box
    # of caulk around everything keeps the map closed
    v = np.vstack([b.verts() for b in brushes.values() if len(b.verts())])
    at = text.rindex("}", 0, text.index("// entity 1"))
    text = text[:at] + box_hull(v.min(0) - 64, v.max(0) + 64, 16) + text[at:]
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it)
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / f"sgmaps_{NAME}.shader").write_text(GAME_SHADERS)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n\tsurfaceparm trans\n}}\n" for s in used))
    (scripts / f"zz_sgmaps_{NAME}_compile.shader").write_text(COMPILE_SHADERS)
    (scripts / f"aa_{NAME}_sky.shader").write_text(SKY_COMPILE)
    ents = [
        {"classname": "misc_model", "origin": "0 0 0", "model": f"models/sgmaps/{NAME}/terrain.ply",
         "_remap": f"*;{GROUND}", "spawnflags": "4", "_castshadows": "1", "_receiveshadows": "1"},
        # collision: brushes extruded down from each triangle (CLIPMODEL + EXTRUDE_DOWNWARDS)
        {"classname": "misc_model", "origin": "0 0 0", "model": f"models/sgmaps/{NAME}/terrain_clip.obj",
         "_remap": f"*;{CLIP_SHADER}", "spawnflags": str(2 | 512), "_clipdepth": "32"},
    ]
    for m in json.loads((out / "bspmodels.json").read_text())["models"]:
        if m["shader"] == "textures/" + CARTWHEEL:  # modelled wheels instead (wheels.py)
            continue
        ents.append({"classname": "misc_model", "origin": "0 0 0", "model": f"models/sgmaps/{NAME}/{m['model']}",
                     "_remap": f"*;{m['shader']}", "spawnflags": "4", "_castshadows": "1"})
    # the plants' alpha casts their shadows (alphashadow)
    for m in bld["models"] + json.loads((out / "scatter.json").read_text())["models"] + \
            json.loads((out / "wheels.json").read_text())["models"]:
        ents.append({"classname": "misc_model", "origin": "0 0 0", "model": f"models/sgmaps/{NAME}/{m['model']}",
                     "_remap": f"*;textures/{m['shader']}", "spawnflags": "4", "_castshadows": "1"})
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    return glass.swap(text, NAME)


def package(work, out):
    """the game shaders go into the package with the map"""
    (out / "scripts").mkdir(exist_ok=True)
    # from the recipe, not copied from the edit stage's compile copy: a change to the game shaders alone
    # (glass.py's window glass) then needs only `build.py --from package`
    (out / "scripts" / f"sgmaps_{NAME}.shader").write_text(GAME_SHADERS)
