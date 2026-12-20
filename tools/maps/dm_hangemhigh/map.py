"""dm_hangemhigh ("Hang'em High - by ReD NeCKersoN"): the steps tools/maps/build.py runs for this map, and the
recipe br_hangemhigh shares (br_hangemhigh/map.py loads this file and changes only what differs).

A town square with the gallows in its middle, between wooden houses, a hotel, a saloon, a bank and two adobe
houses, all on flat ground. The ground is 137 flat brushes, one unit thick, with 1.1's blend shader
sg_hrl/dirt_sand_blend_hrl (sand, and brown dirt where alphaMod volumes set the vertex alpha). It becomes one
flat model on the old tops (ground.py) whose dirt follows 1.1's painting, frayed by broad noise. The opaque
brushwork of the buildings becomes bevelled models with trim boards around doors and on corners, raised
crate frames and weathered roofs. 1.1's baked models (wagons, horses, the noose, crate piles, trees, plants),
which decompiling loses, come back from its BSP (lostmodels.py); the wagons' flat wheels become modelled
ones, and the mountains of 1.1's 3D sky come back as a model in its sky room with a _skybox entity. Brushes a
model replaces stay as unseen collision. The original author stays credited in the map's message.
"""
import json, os, shutil, struct, subprocess

from pathlib import Path

NAME = "dm_hangemhigh"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
BPY = os.environ.get("BPY_PYTHON", str(Path.home() / "tools/stunts_remaster/env/bin/python"))
SG11 = Path(os.environ.get("SG11", "/usr/games/smokinguns"))
GROUND_SHADER = "sg_hrl/dirt_sand_blend_hrl"
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "Hang'em High - by ReD NeCKersoN"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
# the counts edit() expects (br_hangemhigh/map.py has its own)
COUNTS = {"ground": 137, "volumes": 181, "discs": 16, "lost": 37}

# 1.1's alphaMod volumes (q3map_alphaMod volume): small boxes around chosen corners of the ground
VOLUMES = ("sg_alphamap/alpha_0", "sg_alphamap/alpha_025", "sg_alphamap/alpha_050")

# the ground: 1.1's two textures of dirt_sand_blend_hrl (the dirt by 1 - vertex alpha there), the dirt as
# 1.1 painted it (1.1's BSP, linear across its big triangles: 0.59 of the area on average), frayed by noise
GROUND = "textures/sg_sand/sgmaps_hangemhigh_ground"
GROUND_CFG = {
    "shaders": [GROUND_SHADER], "repeat": [256, 256], "cell": 48, "smooth": 40,
    "blend": {"noise": [[700, 1.0], [260, 0.6], [90, 0.3]], "bias": 1.4, "softness": 0.35,
              "bsp_weight": 2.0, "bsp_invert": True, "bsp_soft": 24},
}

# 1.1's sky room: q3map2's _skybox drew what stands in it 64 times as large around the map (the mountains,
# models/backgrounds/background1); decompiling lost the entity and the model. Its origin follows from the
# two copies in 1.1's BSP: big = 64 * (small - origin)
SKYBOX = {"origin": (244, -720, 112), "room": ((-58, -1178, 0), (608, -354, 328))}

# 1.1's baked models; the wheels of the four wagons are flat alpha quads of metal_cartwheel (its painted wheel
# fills 0.465 of the image around the centre): discs for wheels.py. The ground's own surface (q3map2's copy
# of the blend shader under a name of the map's) and the big copy of the sky room are left out.
LOST = {
    "full_names": True,
    "drop": ["sg_sky/rocksky"],
    "discs": {"sg_metal/metal_cartwheel": {"tex_centre": [0.5, 0.5], "tex_radius": 0.465}},
}

# the windows' glass (world and func_breakable brushes): 1.1's shader darkens what lies behind by its
# lightmap in a third stage, which Daemon draws white with the relit map's lightmaps (1.1's own BSP shows
# no glass at all there); a copy under the map's own name, now the global glass_factory (glass.py, legacy)
import glass  # noqa: E402 (tools/maps is on sys.path)
GLASS = "sg_glass/glass_factory"
GLASS_COPY = "sg_glass/sgmaps_hh_glass"

RING_SHADER = "sg_wood1/wood_crate2"  # the wagon wheels' rings in 1.1's baked models

# joekari's painted wheel (12 spokes) as in dm_fort; layout measured on wood_wheel1_trans
WHEELS = {
    "brush_shader": "sg_metal/metal_cartwheel", "position_seed": True,
    "face_shader": "joekari_wood/sgmaps_wheel1", "edge_shader": "joekari_wood/sgmaps_wheel1_edge",
    "layout": {"rim": 0.81, "hub": 0.28, "nut": 0.1, "spoke_width": 0.09,
               "spokes": [12.0, 45.8, 74.2, 106.7, 131.75, 165.8, 192.25, 224.75, 253.2, 284.7, 312.2, 344.1],
               "tex_centre": [0.5011, 0.502], "tex_radius": 0.503},
    "width": 0.12, "segments": 40,
}

# roofs (the up faces open to the sky, ranked by area): (1.1 shader, weathered copy, normal map or None)
ROOFS = [("sg_wood1/wood_gibwood", "sg_wood1/sgmaps_hh_gibwood", "textures/sg_wood1/Wood_Gibwood_norm"),
         ("sg_wood2/wood_wood17b", "sg_wood2/sgmaps_hh_wood17b", None),
         ("sg_wood2/wood_planks3", "sg_wood2/sgmaps_hh_planks3", None),
         ("sg_wood1/wood_crate", "sg_wood1/sgmaps_hh_crate", "textures/sg_wood1/wood_crate_norm"),
         ("sg_wood1/wood_crate2", "sg_wood1/sgmaps_hh_crate2", "textures/sg_wood1/wood_crate2_norm"),
         ("sg_wood2/wood_planks5c", "sg_wood2/sgmaps_hh_planks5c", None),
         ("sg_wood2/wood_wood6", "sg_wood2/sgmaps_hh_wood6", None)]

BUILDINGS = {
    "bevel_min_edge": 16, "fast_occlusion": True, "position_seed": True,
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117},
    "window": r"window", "door": r"door",
    # wood_crate and wood_crate2 are plain planks here (walls, roofs); the framed crates are crate1 and crate3
    "wall": r"^sg_wood",
    "not_wall": r"crate1|crate3|cratelong|door|window|roof|furniture|coach|cartwheel|ladder|fence|spikes|"
                r"filling|shelf|books|food|knife|sheriff|genstore|hotel|saloon|library|lawyer|casket|barrel|"
                r"piano|graf",
    "weather": {"shaders": {a: b for a, b, _ in ROOFS}, "min_up": 0.3,
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3},
    # Wood_Crate1 paints a frame and a brace as dm_fort's crates; crate3 a frame of wider posts (0.164 of
    # the tile) and rails (0.16) without a brace (dm_newtown's)
    "crates": {"shaders": ["sg_wood1/Wood_Crate1", "sg_wood1/wood_crate3"],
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


# compile-only (loaded before the pk3's shaders, never packaged): 1.1's window glass (sg_glass/glass_glass, 600)
# and the hanging lamps (sg_sfx/train_ywhite, 10000) lit the rooms at 0.63-0.75 of 1.1's light above the floor
# around them (~/tmp/sgmaps/floor/winprobe.py; today's q3map2 gives area lights less). 1140 and 14000: the cells
# they lift come to a median 1.14 of 1.1's (halo.py; a few cells 1.3-1.5). The window copy sgmaps_hh_glass stays
# at 300: raised as well, the lifted walls reached 1.21 of 1.1's and 17 cells over 1.3 (br_hangemhigh)
LIGHT_COMPILE = """textures/sg_glass/glass_glass
{
 	qer_editorimage textures/sg_glass/glass_glasstex.tga
	qer_trans 0.7 

	surfaceparm nolightmap
	surfaceparm trans

	q3map_surfacelight 1140

	{
	map textures/effects/sg_tinfx.tga
	tcGen environment
	blendfunc GL_ONE GL_ONE
	}
}
textures/sg_sfx/train_ywhite
{
	qer_editorimage textures/sg_sfx/train_ywhite.tga
	q3map_lightimage textures/sg_sfx/train_ywhite.tga
	light 1
	surfaceparm nomarks
	surfaceparm nolightmap
      //q3map_backSplash -1 0
      //q3map_lightsubdivide 128
	q3map_surfacelight 14000

	{
		map textures/sg_sfx/train_ywhite.tga
		blendFunc GL_ONE GL_ONE
	}
}
"""

GAME_SHADERS = f"""// tools/maps/dm_hangemhigh/map.py: shaders of the rebuilt dm_hangemhigh and br_hangemhigh
{GROUND}
{{
	qer_editorimage textures/sg_sand/sand_elpaso3.jpg
	surfaceparm dust
	{{
		diffuseMap textures/sg_sand/sand_elpaso3
	}}
	{{
		diffuseMap textures/sg_dirt/dirt_brown1
		blendFunc blend
		alphaGen vertex
	}}
}}
""" + glass.shader(NAME, GLASS_COPY) + "".join(roof_shader(new, old, norm) for old, new, norm in ROOFS) + """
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

# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {GROUND: "textures/" + GROUND_SHADER, "textures/" + GLASS_COPY: "textures/" + GLASS,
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
    import numpy as np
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


def bsp_ground_shader(bsp):
    """the name q3map2 gave the ground's blend shader in 1.1's BSP (<map>/<hash>, for its tcGen)"""
    own = [s for s in bsp_shaders(bsp) if s.startswith(NAME + "/")]
    assert len(own) == 1, own
    return own[0]


def wheels_in_rings(out, lost):
    """1.1's wagon wheels are a painted quad (the disc) inside a ring of the wagon model (wood_crate2, 4 units
    thick), up to 6 units off the quad's centre: the modelled wheel takes the ring's centre and outer radius
    and the ring goes from the model, as wheels.py does with rings of brushes. A wheel that would end above
    the ground (z 0: one wagon floats 3 units in 1.1) goes down to half a unit in it."""
    import numpy as np
    import mapfile
    from lostmodels import disc_brush
    from terrain import read_obj
    ring = [m for m in lost["models"] if m["shader"] == RING_SHADER]
    assert len(ring) == 1, ring
    obj = out / ring[0]["model"]
    P, F = read_obj(obj)
    gone = np.zeros(len(F), bool)
    discs = []
    for b in mapfile.world_brushes((out / "lost_discs.map").read_text()):
        v = b.verts()
        c = v.mean(0)
        axis = min((n for n, _, _ in b.faces), key=lambda n: np.ptp(v @ n))
        R = 0.5 * max(np.ptp(v @ n) for n, _, _ in b.faces)
        d = P - c
        a = d @ axis
        r = np.linalg.norm(d - np.outer(a, axis), axis=1)
        mine = (np.abs(a[F]) <= 2.1).all(1) & (r[F] > 0.5 * R).all(1) & (r[F] < 1.6 * R).all(1)
        assert mine.sum() > 200, (c, mine.sum())
        q = P[np.unique(F[mine])]
        cc = (q.min(0) + q.max(0)) / 2
        cc -= axis * ((cc - c) @ axis)
        d = q - cc
        Rr = np.linalg.norm(d - np.outer(d @ axis, axis), axis=1).max()
        cc[2] -= max(cc[2] - Rr + 0.5, 0)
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
    (out / "lost_discs.map").write_text("// entity 0\n{\n\"classname\" \"worldspawn\"\n" + "".join(
        f"\t// brush {i}\n{t}" for i, t in enumerate(discs)) + "}\n")
    return int(gone.sum())


def sky_room_only(path, room):
    """the lost background model without its big copy (q3map2 makes that again from the _skybox entity): the
    triangles inside the sky room"""
    lines = path.read_text().splitlines(keepends=True)
    v = [(x, -z, y) for x, y, z in (map(float, l.split()[1:4]) for l in lines if l.startswith("v "))]  # y up
    keep, n = [], 0
    for l in lines:
        if l.startswith("f "):
            idx = [int(t.split("/")[0]) - 1 for t in l.split()[1:4]]
            if not all(room[0][k] <= v[i][k] <= room[1][k] for i in idx for k in range(3)):
                continue
            n += 1
        keep.append(l)
    path.write_text("".join(keep))
    return n


def base_edit(text, work):
    """the decompiled map without the alphaMod volumes, with the ground's tops hidden, a box of caulk around
    it and the author's credit"""
    import mapfile
    brushes = mapfile.world_brushes(text)
    ground = [b for b in brushes if GROUND_SHADER in b.shaders]
    assert len(ground) == COUNTS["ground"], len(ground)
    volumes = [b for b in brushes if set(b.shaders) & set(VOLUMES)]
    assert len(volumes) == COUNTS["volumes"], len(volumes)
    hidden = {b.span: hide(b.text, [GROUND_SHADER]) for b in ground}
    text = replace_brushes(text, [b.span for b in volumes], hidden)
    # hidden brushes don't seal the map (trans), and the town's outer walls and its ground did: a box of
    # caulk around everything keeps it closed, flush with the outermost brushes (the sky box's walls stand
    # on the houses' roofs; the sky hides nothing behind it)
    import numpy as np
    v = np.vstack([b.verts() for b in brushes if len(b.verts())])
    at = end_of_world(text)
    text = text[:at] + box_hull(v.min(0), v.max(0), 16) + text[at:]
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    return text.replace(old, f'"message" "{MESSAGE}"', 1)


def models(work):
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_decompiled.map"
    bsp = work / f"orig/{NAME}.bsp"
    paks = [str(SG11 / "smokinguns/sg_pak0.pk3"), str(SG11 / "smokinguns/included_fanpak0.pk3")]
    own = bsp_ground_shader(bsp)
    blender(work, "lostmodels", dict(LOST, drop=LOST["drop"] + [own], bsp=str(bsp), map=str(src), out=str(out)))
    lost = json.loads((out / "lostmodels.json").read_text())
    bg = [m for m in lost["models"] if m["shader"] == "models/backgrounds/background1"]
    assert len(bg) == 1, bg
    assert sky_room_only(out / bg[0]["model"], SKYBOX["room"]) == 200
    print("ring triangles taken from the wagons:", wheels_in_rings(out, lost))
    blender(work, "wheels", dict(WHEELS, map=str(out / "lost_discs.map"), out=str(out)))
    blender(work, "ground", dict(GROUND_CFG, map=str(src), out=str(out), paks=paks,
                                 blend=dict(GROUND_CFG["blend"], bsp=str(bsp), bsp_shader=own)))
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(src.read_text(), work))
    blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=paks, fields=None))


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
    # (after buildings.py, which takes 1.1's glass shader as see-through)
    text = text.replace(f" {GLASS} ", f" {GLASS_COPY} ")
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it)
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / "sgmaps_hangemhigh.shader").write_text(GAME_SHADERS)
    (scripts / "aa_hangemhigh_light.shader").write_text(LIGHT_COMPILE)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n\tsurfaceparm trans\n}}\n" for s in used))
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    ents = [dict(lit, model=f"{path}/ground.ply", _remap=f"*;{GROUND}", _receiveshadows="1")]
    lost = json.loads((out / "lostmodels.json").read_text())
    assert len(lost["models"]) == COUNTS["lost"] and lost["report"]["discs"] == COUNTS["discs"], \
        (len(lost["models"]), lost["report"])
    # (lostmodels.py's full_names: shaders outside textures/, such as models/misc/noose, keep their name)
    named = set(bsp_shaders(work / f"orig/{NAME}.bsp"))
    for m in lost["models"]:
        shader = m["shader"] if m["shader"] in named else "textures/" + m["shader"]
        # 1.1 lit its triangle soups by vertex, its planar model surfaces with lightmaps
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;{shader}",
                         spawnflags="0" if m["soup"] else "4"))
    wheels = json.loads((out / "wheels.json").read_text())
    assert wheels["report"]["wheels"] == COUNTS["discs"], wheels["report"]
    for m in bld["models"] + wheels["models"]:
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}"))
    # the sky room's mountains, 64 times as large around the map
    ents.append({"classname": "_skybox", "origin": " ".join(str(x) for x in SKYBOX["origin"])})
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    return text


def package(work, out):
    """the game shaders go into the package with the map (the same file for dm_ and br_hangemhigh)"""
    (out / "scripts").mkdir(exist_ok=True)
    # from the recipe, not copied from the edit stage's compile copy: a change to the game shaders alone
    # (glass.py's window glass) then needs only `build.py --from package`
    (out / "scripts" / "sgmaps_hangemhigh.shader").write_text(GAME_SHADERS)
