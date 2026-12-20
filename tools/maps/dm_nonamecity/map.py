"""dm_nonamecity ("No Name City - Pardner"): the steps tools/maps/build.py runs for this map, and the recipe
br_nonamecity shares (br_nonamecity/map.py loads this file, picks its winter variant and changes only what
differs).

A town in a green valley: a white church with a graveyard behind a brick wall, wooden houses, a two-storey
hotel, a railway along the east side with a tunnel, all on flat ground between steep grassy hills. The town's
ground is 146 brushes with 1.1's blend shader sg_blend/grass_dirt (grass, and dirt where alphaMod volumes set
the vertex alpha); it becomes one model on the old tops (ground.py) whose dirt follows 1.1's painting, frayed
by broad noise. The hills are 321 hand-made brushes of sg_grass/grass_phong (lit smoothly in 1.1); 165 become
one smoothed terrain (terrain.py) with 1.1's brush texture projection along the nearest axis, so the steep
slopes don't stretch the grass, and a second grass in broad patches; the north and the south hills, walls of
stepped tiers, and the upright cliffs at the ends of the ridge along the railway stay brushes (156), as a
height field has no upright walls. Players can't reach the hills (1.1's clip boxes), so they may change more
than the ground where players walk. The opaque brushwork of the buildings becomes bevelled models with trim
boards around doors and windows and on corners, raised crate frames and weathered roofs; the wagon's flat
wheels become modelled ones. 1.1's baked models (pines, trees, the skeleton, a rifle), which decompiling
loses, come back from its BSP (lostmodels.py). Brushes a model replaces stay as unseen collision. The original
author stays credited in the map's message.
"""
import json, os, re, shutil, struct, subprocess

from pathlib import Path

import numpy as np

NAME = "dm_nonamecity"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
BPY = os.environ.get("BPY_PYTHON", str(Path.home() / "tools/stunts_remaster/env/bin/python"))
SG11 = Path(os.environ.get("SG11", "/usr/games/smokinguns"))
PAK = SG11 / "smokinguns/sg_pak0.pk3"
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "No Name City - Pardner"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"

# what differs between the summer (dm_) and the winter (br_) town: 1.1 gave br_nonamecity snow where
# dm_nonamecity has grass, its own sky, snow on six roofs and no ferns. ground/hill: 1.1's shaders;
# ground_tex: the two images of the ground's blend shader; hill_tex: the hills' image (1.1's) and the second
# one blended in; hill_size: units per repeat of the hills' image (scale 0.5); light: the worldspawn's light
# keys of the relight, in place of 1.1's: with only 1.1's sky and _minlight the relit lightmaps came out at
# 0.3-0.5 of 1.1's (dm) and 0.1-0.2 (br, 1.1 was bluish and bright); a tinted ambient brings them to
# 0.87-0.99 (dm) and 1.04-1.28 (br) on every facing (build.py's light check); trough: what fills the six
# horse troughs (water in summer, ice in winter); counts: what edit() expects. The light's floor: 1.1's lightmaps
# never fall below 24 (dm) and 21 (br), grey, on 42-47% of their luxels; the relight's _minlight (1.1's 15 and 10,
# tinted by the _color) left a floor of (13 14 15) and (8 9 10) where the ambient doesn't reach, and the shade
# read 0.83-0.86 of 1.1's (~/tmp/sgmaps/floor/floorstat.py): a _minlight whose tinted floor is at least 1.1's
# in brightness (dm 26: 23 25 26; br 25: 20 22 25)
VARIANTS = {
    "dm": {
        "ground": "sg_blend/grass_dirt", "ground_tex": ("sg_grass/grass_grass1", "sg_dirt/dirt_floor8"),
        "hill": "sg_grass/grass_phong", "hill_tex": ("sg_grass/grass_grass1", "sg_grass/grass_mc2"),
        "hill_size": [128, 128], "light": {"_color": "0.9 0.95 1.0", "_ambient": "24", "_minlight": "26"},
        "trough": "sg_water/water_water4",
        "counts": {"ground": 146, "hills": 165, "volumes": 101, "lost": 20, "wheels": 8, "discs": 4, "troughs": 6},
    },
    "br": {
        "ground": "sg_blend/snow_to_dirt", "ground_tex": ("sg_snow/snow_sno1", "sg_dirt/dirt_floor8"),
        "hill": "sg_snow/snow_phong", "hill_tex": ("sg_snow/snow_sno1", "sg_snow/snow_sno3"),
        "hill_size": [128, 86.5], "light": {"_color": "0.8 0.9 1.0", "_ambient": "28", "_minlight": "25"},
        "trough": "sg_glass/glass_nolight2x",
        "counts": {"ground": 158, "hills": 165, "volumes": 101, "lost": 19, "wheels": 8, "discs": 4, "troughs": 6},
    },
}
V = VARIANTS["dm"]

# 1.1's alphaMod volumes (q3map_alphaMod volume): small boxes around chosen corners of the ground
VOLUMES = tuple(f"sg_alphamap/alpha_{v}" for v in ("0", "025", "050", "075", "085", "100"))

# the town's ground: 1.1's two textures of its blend shader (the dirt by 1 - vertex alpha there), the dirt as
# 1.1 painted it (1.1's BSP, linear across its big triangles): tracks along the streets, about a fifth of the
# area. Weak noise frays their edges and leaves a few worn patches beside them; stronger noise drowned the
# tracks in blotches.
GROUND_CFG = {
    "repeat": [256, 256], "cell": 48, "smooth": 60,
    "blend": {"noise": [[700, 0.5], [260, 0.35], [90, 0.2]], "bias": 1.6, "softness": 0.35,
              "bsp_weight": 3.0, "bsp_invert": True, "bsp_soft": 24},
}

# the hills: every brush with an upward face of the hill shader and only tool shaders besides; they end at
# their footprint (trim), under the town's ground. 1.1's ground brushes stay the collision, so where players
# walk (the foot of the southern hills) the seen ground keeps within 8 units of them; the rest lies in 1.1's
# clip boxes
# hill brushes that stay brushes (cliffs_of): their number, and the north hill's from y BANDS[0] on and the
# south hill's up to BANDS[1]
CLIFFS, BANDS = 156, (1550, -2400)
TERRAIN = {
    "brushes": "any", "trim": 32, "axial": True,
    "step": 16, "sigma": 56, "limit": 8, "limit_out": 40, "lock_blend": 96,
    # wavelength, amplitude on flat ground, on slopes (units)
    "noise": [[700, 3, 10], [300, 1.5, 5], [110, 0.8, 2], [40, 0.4, 1]], "noise_out": 2.0,
    "tris": 16000, "clip_tris": 2000, "clip_step": 64,
    # the second image in broad patches over about a quarter of the hills, 1.1's grass stays the main one
    "blend": {"noise": [[600, 1.0], [220, 0.6], [80, 0.25]], "slope": 0.1, "outside": 0,
              "bias": 1.1, "softness": 0.3, "max_edge": 128, "tol": 0.15},
}

# 1.1's baked models. The pine branches are vertex-lit (black on a misc_model) with a darker copy as their
# back side: one lightmapped two-sided copy instead. Left out: the trees' untextured caps (radiant/notex,
# inside the crowns) and bits of the ground's blend shader (the ground model has them). The coach's wheels are
# flat alpha quads of metal_cartwheel (its painted wheel fills 0.465 of the image around the centre): discs
# for wheels.py.
PINE = "sg_plant/sgmaps_nnc_pinebranch"
LOST = {
    "full_names": True,
    "drop": ["sg_plant/plant_pinebranch_back_nowind", "radiant/notex"],
    "remap": {"sg_plant/plant_pinebranch_nowind": PINE},
    "discs": {"sg_metal/metal_cartwheel": {"tex_centre": [0.5, 0.5], "tex_radius": 0.465}},
}
# the saloon's swing doors: 1.1 squeezed their louvres (wood_fence3b, three slats per tile) to a 2.56-unit
# tile, a slat every 0.85 units, far finer than a pixel at any distance, which shimmers in Daemon (moire).
# At 0.04 a slat comes every 3.4 units, seven across the door's 24-unit panel.
LOUVRES = ("sg_wood1/wood_fence3b", 0.01, 0.04)
RING_SHADER = "sg_wood1/wood_crate2"  # the coach's wheels' rings in 1.1's baked models

# joekari's painted wheel (12 spokes) as in dm_fort; layout measured on wood_wheel1_trans. The four wheels
# of the wagon by the stable are brush discs (metal_cartwheel), the coach's come from its model.
WHEEL = "joekari_wood/sgmaps_nnc_wheel1"
WHEELS = {
    "brush_shader": "sg_metal/metal_cartwheel", "position_seed": True,
    "face_shader": WHEEL, "edge_shader": WHEEL + "_edge",
    "layout": {"rim": 0.81, "hub": 0.28, "nut": 0.1, "spoke_width": 0.09,
               "spokes": [12.0, 45.8, 74.2, 106.7, 131.75, 165.8, 192.25, 224.75, 253.2, 284.7, 312.2, 344.1],
               "tex_centre": [0.5011, 0.502], "tex_radius": 0.503},
    "width": 0.12, "segments": 40,
}

# roofs (the up faces open to the sky, ranked by area): (1.1 shader, weathered copy, normal map or None)
ROOFS = [("sg_wood3/wood_roof", "sg_wood3/sgmaps_nnc_roof", None),
         ("sg_wood2/wood_planks4", "sg_wood2/sgmaps_nnc_planks4", None),
         ("sg_wood2/wood_wood13", "sg_wood2/sgmaps_nnc_wood13", None),
         ("sg_wood2/wood_wood12", "sg_wood2/sgmaps_nnc_wood12", None)]

BUILDINGS = {
    "bevel_min_edge": 16, "fast_occlusion": True, "position_seed": True,
    # SG's tool shaders that are trans as well (q3map2 culled no face against them): a donotenter brush
    # against the stilt house's wall took the wall and half its floor
    "not_occluders": ["common/donotenter", "common/weapclip", "common/nodraw"],
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117},
    "window": r"window", "door": r"door",
    "wall": r"^sg_wood",
    "not_wall": r"crate1|crate3|cratelong|door|window|roof|furniture|coach|cartwheel|ladder|fence|spikes|"
                r"filling|shelf|books|food|knife|sheriff|genstore|hotel|saloon|library|lawyer|casket|barrel|"
                r"piano|graf|gibwood",
    "weather": {"shaders": {a: b for a, b, _ in ROOFS}, "min_up": 0.3,
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3},
    # crate1 (and 1b, 1c) paint a frame and a brace (dm_fort's measurements), crate3 a frame of wider posts
    # and rails (dm_newtown's)
    "crates": {"shaders": ["sg_wood1/wood_crate1", "sg_wood1/wood_crate1b", "sg_wood1/wood_crate1c",
                           "sg_wood1/wood_crate3"],
               "layout": {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]],
                          "brace_width": 0.085, "depth": 0.04},
               "layouts": {"sg_wood1/wood_crate3": {"post": 0.164, "rail": 0.16, "depth": 0.04}}},
}

# the ferns on the railway's bed (brushes of 1.1's sg_plant/plant_fern): the HD plant_fern has no alpha, so
# Daemon draws them as dark squares; the same shader with 1.1's other fern, plant_leave01a (its HD image has
# the alpha), on plant_fern's texture size so the brushes' texture coordinates stay
FERN = "sg_plant/plant_fern"
FERN_COPY = "sg_plant/sgmaps_nnc_fern"

GROUND = "textures/sg_blend/sgmaps_nnc_ground"
HILLS = "textures/sg_blend/sgmaps_nnc_hills"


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


def blend_shader(name, a, b, dust):
    return f"""
{name}
{{
	qer_editorimage textures/{a}.jpg
	surfaceparm {dust}
	{{
		diffuseMap textures/{a}
	}}
	{{
		diffuseMap textures/{b}
		blendFunc blend
		alphaGen vertex
	}}
}}
"""


def glass_compile():
    """compile-only (loaded before the pk3's shaders, never packaged): 1.1's glass_factory with 1% backsplash.
    q3map2's default (5% of the glass's q3map_surfacelight 300, 23 units off it) lit the windows by themselves:
    glass lightmap 57 against the wall's 23 (glass/wall median 2.47; 1.1's 1.18) and the windows milky. Without
    it 1.24, but the glass 22 (sunlit 38) against 1.1's 28-30 (48), the relit walls here being darker than 1.1's
    (18 against 24), and the windows dimmer than 1.1's in pictures (29 against 41) than the default was bright."""
    import zipfile
    text = zipfile.ZipFile(PAK).read("scripts/sg.shader").decode("latin-1").replace("\r\n", "\n")
    start = text.index("\ntextures/sg_glass/glass_factory\n") + 1
    end = text.index("\n}\n", start) + 3
    body = text[start:end]
    light = "\tq3map_surfacelight 300\n"
    assert body.count("{") == body.count("}") and light in body
    return body.replace(light, light + "\tq3map_backsplash 1 23\n")


def game_shaders():
    """the map's shaders (the same file for both variants: each map uses its own ground and hill shaders)"""
    out = f"// tools/maps/dm_nonamecity/map.py: shaders of the rebuilt dm_nonamecity and br_nonamecity\n"
    for k, v in VARIANTS.items():
        suffix = "" if k == "dm" else "_" + k
        out += blend_shader(GROUND + suffix, *v["ground_tex"], "dust")
        out += blend_shader(HILLS + suffix, *v["hill_tex"], "dust")
    out += "".join(roof_shader(new, old, norm) for old, new, norm in ROOFS)
    out += f"""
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

textures/{FERN_COPY}
{{
	qer_editorimage textures/{FERN}.tga
	surfaceparm alphashadow
	surfaceparm nonsolid
	surfaceparm trans
	surfaceparm nolightmap
	deformVertexes wave 256 sin .25 .25 .25 .125
	cull disable
	{{
		map textures/sg_plant/plant_leave01a
		rgbGen vertex
		depthWrite
		alphaFunc GE128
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
"""
    return out


def variant_suffix():
    return "" if NAME.startswith("dm_") else "_" + NAME.split("_")[0]


def tex_aliases():
    """shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)"""
    s = variant_suffix()
    return {GROUND + s: "textures/" + V["ground"], HILLS + s: "textures/" + V["hill"],
            "textures/" + PINE: "textures/sg_plant/plant_pinebranch_nowind",
            "textures/" + FERN_COPY: "textures/" + FERN,
            **{"textures/" + b: "textures/" + a for a, b, _ in ROOFS}}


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


def hide_faces(brush_text, faces):
    """the brush with the faces of these indexes given the unseen copy of their shader (dm_lake's)"""
    import mapfile
    k = -1

    def one(m):
        nonlocal k
        k += 1
        if k not in faces:
            return m.group(0)
        a = m.start(10) - m.start()
        return m.group(0)[:a] + HIDDEN + m.group(0)[a:]
    return mapfile.FACE.sub(one, brush_text)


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
    d = Path(bsp).read_bytes()
    o, n = struct.unpack_from("<ii", d, 8 + 8 * 1)
    return [d[o + i * 72:o + i * 72 + 64].split(b"\0")[0].decode() for i in range(n // 72)]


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


def feet(out):
    """box brushes under 1.1's models (lostmodels.py) where they stand: terrain.py keeps the old ground
    height under brushes, so the trees on the hills neither float nor sink. The shader is only a name for
    terrain.py (any shader but a tool one locks)."""
    from terrain import read_obj
    boxes = []
    for m in json.loads((out / "lostmodels.json").read_text())["models"]:
        if m["shader"] == PINE:  # (branches high up in the pines)
            continue
        v, f = read_obj(out / m["model"])
        for idx in parts(v, f):
            p = v[idx]
            low = p[p[:, 2] < p[:, 2].min() + 8]
            boxes.append((low.min(0) - [1, 1, 0], low.max(0) + [1, 1, 8]))
    return "".join(box_brush(a, z, "sgmaps_lock/model", 90000 + k) for k, (a, z) in enumerate(boxes)), len(boxes)


def tamed(text):
    """the decompiled map with its broken brush mended: the railway's bed (one long ground brush) comes back
    with an inf texture scale on its south end, which drops that face, and with it the brush"""
    import mapfile
    swap = {m.span(): m.group(0).replace(" inf ", " -4.00000000 ") for m in mapfile.BRUSH.finditer(text)
            if " inf " in m.group(0)}
    assert len(swap) <= 1, len(swap)  # (none when mended already)
    return replace_brushes(text, [], swap)


def wheels_in_rings(out, lost, discs_map):
    """1.1's coach wheels are a painted quad (the disc) inside a ring of the coach model (wood_crate2): the
    modelled wheel takes the ring's centre and outer radius and the ring goes from the model, as wheels.py
    does with rings of brushes (dm_hangemhigh's wagons). Returns the disc brushes and the ring triangles
    taken out."""
    import mapfile
    from lostmodels import disc_brush
    from terrain import read_obj
    ring = [m for m in lost["models"] if m["shader"] == RING_SHADER]
    assert len(ring) == 1, ring
    obj = out / ring[0]["model"]
    P, F = read_obj(obj)
    gone = np.zeros(len(F), bool)
    discs = []
    for b in mapfile.world_brushes(discs_map.read_text()):
        v = b.verts()
        c = v.mean(0)
        axis = min((n for n, _, _ in b.faces), key=lambda n: np.ptp(v @ n))
        R = 0.5 * max(np.ptp(v @ n) for n, _, _ in b.faces)
        d = P - c
        a = d @ axis
        r = np.linalg.norm(d - np.outer(a, axis), axis=1)
        mine = (np.abs(a[F]) <= 2.1).all(1) & (r[F] > 0.5 * R).all(1) & (r[F] < 1.6 * R).all(1)
        print("coach wheel at", c.round(), "radius", round(R, 1), "ring triangles", int(mine.sum()))
        if mine.sum() < 40:
            discs.append(b.text)
            continue
        q = P[np.unique(F[mine])]
        cc = (q.min(0) + q.max(0)) / 2
        cc -= axis * ((cc - c) @ axis)
        d = q - cc
        Rr = np.linalg.norm(d - np.outer(d @ axis, axis), axis=1).max()
        e1 = np.cross(axis, [0, 0, 1.0])
        discs.append(disc_brush(cc, axis, e1 / np.linalg.norm(e1), 0.985 * Rr, b.faces[0][2]))
        gone |= mine
    # the model's faces without the rings (q3map2 reads OBJ faces in file order: the k-th "f" line is F[k])
    k = -1
    lines = []
    for l in obj.read_text().splitlines(keepends=True):
        if l.startswith("f "):
            k += 1
            if gone[k]:
                continue
        lines.append(l)
    obj.write_text("".join(lines))
    return discs, int(gone.sum())


def cliffs_of(brushes):
    """the spans of the hill brushes that stay 1.1's brushes. A height field has no upright walls: a cliff
    comes out with teeth, a wall at the terrain's edge drops to its foot and leaves a notch to the sky, and
    a row of upright and steep columns between smoothed ones looks like a comb. So these stay: the north and
    the south hills (BANDS: walls of three stepped tiers in 64-unit columns, upright or nearly so in the
    middle), every other hill brush with an upright side (the cliffs at the ends of the ridge along the
    railway), and what is stacked on the same ground with them or with a wall of the hills' shader that is
    no terrain (caulk on top: the south hill's base)"""
    from terrain import is_ground
    hill = [b for b in brushes if is_ground(b, V["hill"], True)]
    walls = [b for b in brushes if V["hill"] in b.shaders and not is_ground(b, V["hill"], True)
             and V["ground"] not in b.shaders]
    box = {b.span: (b.verts().min(0), b.verts().max(0)) for b in hill + walls}

    def stacked(a, b):
        (a0, a1), (b0, b1) = box[a.span], box[b.span]
        shared = np.clip(np.minimum(a1[:2], b1[:2]) - np.maximum(a0[:2], b0[:2]), 0, None).prod()
        return shared > 0.25 * min(np.prod(a1[:2] - a0[:2]), np.prod(b1[:2] - b0[:2])) and \
            a0[2] <= b1[2] + 16 and b0[2] <= a1[2] + 16
    kept = [b for b in hill if box[b.span][0][1] >= BANDS[0] or box[b.span][1][1] <= BANDS[1] or
            any(s == V["hill"] and abs(n[2]) < 0.05 for n, _, s in b.faces)]
    grown = True
    while grown:
        more = [b for b in hill if b not in kept and any(stacked(b, w) for w in walls + kept)]
        kept += more
        grown = bool(more)
    return {b.span for b in kept}


def base_edit(text, work):
    """the decompiled map without the alphaMod volumes, with the town's ground tops and the hills unseen
    (models show them), what stands on the hills sunk into them, a box of caulk around everything and the
    author's credit"""
    import mapfile
    from terrain import is_ground, sink_grounded
    text = tamed(text)
    brushes = mapfile.world_brushes(text)
    ground = [b for b in brushes if V["ground"] in b.shaders]
    assert len(ground) == V["counts"]["ground"], len(ground)
    kept = cliffs_of(brushes)
    hills = [b for b in brushes if is_ground(b, V["hill"], True) and b.span not in kept]
    assert len(hills) == V["counts"]["hills"], len(hills)
    cliffs = [b for b in brushes if b.span in kept]
    assert len(cliffs) == CLIFFS, len(cliffs)
    every = [mapfile.Brush(m.group(0), (m.start(), m.end())) for m in mapfile.BRUSH.finditer(text)]
    volumes = [b.span for b in every if set(b.shaders) & set(VOLUMES)]
    assert len(volumes) == V["counts"]["volumes"], len(volumes)
    # what stood on the old hills goes 16 units down into them (the smoothed, decimated hills can dip below
    # a fence post's corner); only over the hills' own footprint
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    F = dict(np.load(out / "terrain_fields.npz"))
    F["C"] = np.where(F["inside"], F["C"], np.nan)
    # the wheels' discs go (wheels.py's models replace them), rims of brushes stay as unseen collision
    discs = [b.span for b in brushes if WHEELS["brush_shader"] in b.shaders]
    assert len(discs) == V["counts"]["discs"], len(discs)
    rims = {tuple(s) for s in json.loads((out / "wheels.json").read_text())["rims"]}
    rims = [b for b in brushes if b.span in rims]
    skip = {b.span for b in ground + hills + cliffs + rims} | set(volumes) | set(discs)
    swap = sink_grounded([b for b in every if b.span not in skip], F)
    print("sunk into the hills:", len(swap))
    for b in rims:
        swap[b.span] = hide(b.text, {x for x in b.shaders if not x.startswith("common/")})
    for b in ground:
        swap[b.span] = hide(swap.get(b.span, b.text), [V["ground"]])
    for b in hills:
        swap[b.span] = hide(b.text, [V["hill"]])
    # (the cliffs' caulk sides face the terrain now, not the old hills' brushes)
    for b in cliffs:
        swap[b.span] = b.text.replace(" common/caulk ", f" {V['hill']} ")
    text = replace_brushes(text, volumes + discs, swap)
    # hidden brushes don't seal the map (trans), and the ground and the hills did: a box of caulk around
    # everything keeps it closed, flush with the outermost brushes (the sky box's walls)
    v = np.vstack([b.verts() for b in brushes if len(b.verts())])
    at = end_of_world(text)
    text = text[:at] + box_hull(v.min(0), v.max(0), 16) + text[at:]
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    return text.replace(old, f'"message" "{MESSAGE}"', 1)


def models(work):
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_tamed.map"
    src.write_text(tamed((work / f"{NAME}_decompiled.map").read_text()))
    bsp = work / f"orig/{NAME}.bsp"
    paks = [str(PAK), str(SG11 / "smokinguns/included_fanpak0.pk3")]
    blender(work, "lostmodels", dict(LOST, drop=LOST["drop"] + [V["ground"]], bsp=str(bsp), map=str(src),
                                     out=str(out)))
    lost = json.loads((out / "lostmodels.json").read_text())
    import mapfile
    # the wheels: the wagon's discs (brushes) and the coach's (from its model, rings taken out of it)
    coach, n = wheels_in_rings(out, lost, out / "lost_discs.map")
    print("ring triangles taken from the coach:", n)
    wagon = [b.text for b in mapfile.world_brushes(src.read_text()) if WHEELS["brush_shader"] in b.shaders]
    (work / f"{NAME}_wheels.map").write_text("// entity 0\n{\n\"classname\" \"worldspawn\"\n" + "".join(
        f"\t// brush {i}\n{t}" for i, t in enumerate(wagon + coach)) + "}\n")
    blender(work, "wheels", dict(WHEELS, map=str(work / f"{NAME}_wheels.map"), out=str(out)))
    blender(work, "ground", dict(GROUND_CFG, shaders=[V["ground"]], map=str(src), out=str(out), paks=paks,
                                 blend=dict(GROUND_CFG["blend"], bsp=str(bsp),
                                            bsp_shader="textures/" + V["ground"])))
    # the hills' height stays where 1.1's models stand on them
    text = src.read_text()
    lock, n = feet(out)
    print("feet:", n)
    at = end_of_world(text)
    locked = work / f"{NAME}_terrain.map"
    # (the cliffs under another name: brushes that the terrain keeps its height at, as at the feet)
    kept = cliffs_of(mapfile.world_brushes(text))
    cliffs = {b.span: b.text.replace(f" {V['hill']} ", " sgmaps_lock/cliff ")
              for b in mapfile.world_brushes(text) if b.span in kept}
    locked.write_text(replace_brushes(text[:at] + lock + text[at:], [], cliffs))
    blender(work, "terrain", dict(TERRAIN, shader=V["hill"], texsize=V["hill_size"], map=str(locked),
                                  out=str(out)))
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(text, work))
    blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=paks, fields=None,
                                    skip_shaders=[V["ground"], V["hill"]]))


def troughs(text):
    """the horse troughs' fills (water or ice) with only their top face seen. Their sides lie inside the
    troughs' slanted walls, 0.9 units within the outer face, their ends and bottom on the walls' inner faces;
    1.1 culled them against the wall brushes. The walls are models now, which cull nothing: the water's
    wave (deformVertexes, up to 2 units out) came through the outside of the walls as a slanted band, and
    the ends z-fought. Returns the map text and the hidden copies' extra surfaceparms (the brushes keep
    their contents: q3map2 gives a brush the union of its faces' contents, so the water stays nonsolid)"""
    import mapfile
    fill = {b.span: hide_faces(b.text, [i for i, (n, _, _) in enumerate(b.faces) if n[2] < 0.9])
            for b in mapfile.world_brushes(text) if set(b.shaders) == {V["trough"]} and
            abs(b.verts()[:, 2].min() + 54) < 1 and abs(b.verts()[:, 2].max() + 32) < 1}
    assert len(fill) == V["counts"]["troughs"], len(fill)
    parms = {"sg_water/water_water4": ["nonsolid", "water"], "sg_glass/glass_nolight2x": []}[V["trough"]]
    return replace_brushes(text, [], fill), {V["trough"]: parms}


def louvres(text):
    """the saloon doors' louvres at LOUVRES' scale (their faces' first texture scale)"""
    shader, old, new = LOUVRES
    face = re.compile(rf"( {re.escape(shader)} \S+ \S+ \S+ )(-?){old:.8f}( )")
    text, n = face.subn(lambda m: f"{m.group(1)}{m.group(2)}{new:.8f}{m.group(3)}", text)
    assert n == 2, n
    return text


def edit(text, work):
    import mapfile
    text = base_edit(text, work)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    bld = json.loads((out / "buildings.json").read_text())
    wheels = json.loads((out / "wheels.json").read_text())
    assert wheels["report"]["wheels"] == V["counts"]["wheels"], wheels["report"]
    spans = {tuple(s) for s in bld["brushes"]}
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    hidden = {s: hide(brushes[s].text, {x for x in brushes[s].shaders if not x.startswith("common/")})
              for s in spans}
    text = replace_brushes(text, [], hidden)
    text = louvres(text.replace(f" {FERN} ", f" {FERN_COPY} "))
    text, parms = troughs(text)
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it)
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / "sgmaps_nonamecity.shader").write_text(game_shaders())
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n\tsurfaceparm trans\n" +
        "".join(f"\tsurfaceparm {x}\n" for x in parms.get(s[len(HIDDEN):], [])) + "}\n" for s in used))
    (scripts / "aa_sgmaps_nonamecity_glass.shader").write_text(glass_compile())
    path = f"models/sgmaps/{NAME}"
    s = variant_suffix()
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    ents = [dict(lit, model=f"{path}/ground.ply", _remap=f"*;{GROUND + s}", _receiveshadows="1"),
            dict(lit, model=f"{path}/terrain.ply", _remap=f"*;{HILLS + s}", _receiveshadows="1")]
    lost = json.loads((out / "lostmodels.json").read_text())
    assert len(lost["models"]) == V["counts"]["lost"], (len(lost["models"]), lost["report"])
    # (lostmodels.py's full_names: shaders outside textures/, such as models/mapobjects/..., keep their name)
    named = set(bsp_shaders(work / f"orig/{NAME}.bsp"))
    for m in lost["models"]:
        shader = m["shader"] if m["shader"] in named else "textures/" + m["shader"]
        # 1.1 lit its triangle soups by vertex, its planar model surfaces with lightmaps
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;{shader}",
                         spawnflags="0" if m["soup"] else "4"))
    for m in bld["models"] + wheels["models"]:
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}"))
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    return with_light(text)


def with_light(text):
    """the worldspawn with the variant's ambient light (VARIANTS' light), in place of 1.1's colour keys"""
    head, rest = text.split("\n\t// brush 0\n", 1)
    assert '"classname" "worldspawn"' in head
    head = re.sub(r'\n\t"_?color" "[^"]*"', "", head)
    for k in V["light"]:  # 1.1's own key of that name (_minlight) gives way
        head = re.sub(r'\n\t"' + re.escape(k) + r'" "[^"]*"', "", head, flags=re.I)
    keys = "".join(f'\n\t"{k}" "{v}"' for k, v in V["light"].items())
    head = head.replace('\t"classname" "worldspawn"', '\t"classname" "worldspawn"' + keys, 1)
    return head + "\n\t// brush 0\n" + rest


def package(work, out):
    """the game shaders go into the package with the map (the same file for dm_ and br_nonamecity)"""
    (out / "scripts").mkdir(exist_ok=True)
    shutil.copy(work / "base/smokinguns/scripts/sgmaps_nonamecity.shader", out / "scripts")


TEX_ALIASES = tex_aliases()
