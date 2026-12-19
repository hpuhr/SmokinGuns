"""br_mexico ("Mexican Town - by Lt. Frag"): the steps tools/maps/build.py runs for this map (1.1 has no dm_
variant: neither sg_pak0.pk3 nor included_fanpak0.pk3 has a dm_mexico).

A Mexican town for bank robbery: plastered adobe houses with tiled roofs, balconies and flat roof terraces,
cobbled squares and lanes, a dusty square in the south-west, a few wooden houses in the north where the red
team starts, an arcaded house with a money bag in the east, the blue team behind the gate in the south. The
ground is flat: slabs and raised terraces of cobbles (sg_stone/Stone_Ground1b) and dust (sg_dirt/dirt_brown5),
so there is no height field to smooth. All opaque brushwork, the ground included, becomes bevelled models
(buildings.py): trim boards round the painted windows, corner boards on the wooden houses, raised crate frames;
the cobbles and the dust blend into a worn variant of the same texture in broad patches, the plaster walls and
the roofs get weathered patches (all by the vertex alpha of buildings.py's `weather` cells). Collision stays
1.1's: the brushes a model replaces stay as unseen collision. Model faces that look only into what 1.1's BSP
left outside the map (the insides of closed blocks) are dropped (cull_unseen), and so are window sills lying
flush on flower boxes (trims_on_faces). The arches, barrels and palms (patches), the plants, the windows and
the safe's doors (func_breakable), the lamps (func_flare) and the turning parts (func_rotating) keep their
brushes and keys. The two lamps light by light entities (LAMPS); a compile-only sky shader gives the light 1.1's
balance of sun and blue sky light (SKY_COMPILE). The original author stays credited in the map's message.

Helpers shared with br_elpaso (a town of the same kind) are taken from its map.py (elpaso()).
"""
import importlib.util, json, shutil

from pathlib import Path

NAME = "br_mexico"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
OLD_MESSAGE = "Mexican Town - by Lt. Frag"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)


def elpaso():
    """br_elpaso's recipe, for its helpers (blender, hide, replace_brushes, end_of_world, lowered, lamps)"""
    spec = importlib.util.spec_from_file_location("map_br_elpaso_helpers", TOOLS / "br_elpaso/map.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


EP = elpaso()
PAKS = EP.PAKS

# the ground: cobbles and dust, on 1.1's floor slabs (z 0..8) and raised terraces
COBBLES, DUST = "sg_stone/Stone_Ground1b", "sg_dirt/dirt_brown5"
COUNTS = {"ground": 122, "slabs": 6, "lamps": 2}
# the floor slabs carry the ground's shaders on their tops and close the map below; as unseen (trans) brushes
# they would seal nothing, so each keeps a structural caulk copy with its top SEAL_DEPTH units lower
SEAL_DEPTH = 4
# the sky box's walls stand on the floor slabs (z 8 up), so the lowered copies leave a slit under them: a caulk
# box round the whole map (1.1's bounds -904..2800, -3208..648, -8..400) closes it, as dm_alamo_2's does
LO, HI = (-936, -3240, -40), (2832, 680, 432)
HULL = [(LO, (HI[0], HI[1], LO[2] + 16)), ((LO[0], LO[1], HI[2] - 16), HI),
        (LO, (LO[0] + 16, HI[1], HI[2])), ((HI[0] - 16, LO[1], LO[2]), HI),
        (LO, (HI[0], LO[1] + 16, HI[2])), ((LO[0], HI[1] - 16, LO[2]), HI)]

# blended copies (game shaders): the same texture's worn variant (stone_ground1c has 1b's stones, dustier and
# browner; dirt_brown4 is 5's cracked earth, yellower), by the vertex alpha of buildings.py's weather cells
GROUNDS = {COBBLES: ("sg_stone/sgmaps_mexico_cobbles", "sg_stone/stone_ground1b", "sg_stone/stone_ground1c"),
           DUST: ("sg_dirt/sgmaps_mexico_dust", "sg_dirt/dirt_brown5", "sg_dirt/dirt_brown4")}

# weathered copies, darkened by the vertex alpha: (1.1 shader, copy, image, normal map or None). No normal map
# for the plaster: Daemon draws 1.1's own dirt_Wall5d (the arches, parapets and other patches beside the models)
# without the HD package's dirt_wall5d_norm, and with it the models' walls came out a grey, blotchy wash of deep
# relief next to the beige patches (the arcade's wall in the east, ~/tmp/sgmaps/mexico/rarch*)
WEATHERED = [("sg_stone/Stone_Roof2g", "sg_stone/sgmaps_mexico_roof2g", "sg_stone/stone_Roof2g", None),
             ("sg_wood1/Wood_Roof1f", "sg_wood1/sgmaps_mexico_roof1f", "sg_wood1/wood_Roof1f", None),
             ("sg_wood1/Wood_Roof1e", "sg_wood1/sgmaps_mexico_roof1e", "sg_wood1/wood_Roof1e", None),
             ("sg_wood2/Wood_Wood21", "sg_wood2/sgmaps_mexico_wood21", "sg_wood2/wood_wood21", None),
             ("sg_dirt/dirt_Wall5d", "sg_dirt/sgmaps_mexico_wall5d", "sg_dirt/dirt_wall5d", None)]
WALL_NOISE = {"cell": 48, "noise": [[320, 1.0], [130, 0.6], [50, 0.3]], "cover": 0.45, "strength": 0.25}
GROUND_NOISE = {"cell": 64, "noise": [[800, 1.0], [300, 0.6], [100, 0.3]], "cover": 0.45, "strength": 0.7}

BUILDINGS = {
    "bevel_min_edge": 16, "fast_occlusion": True, "position_seed": True,
    "not_occluders": ["common/weapclip", "common/nodraw", "common/ladder", "common/donotenter"],
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank (dm_fort's)
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117, "min_corner_face": 6},
    "window": r"window", "door": r"door",
    # corner boards only on the wooden houses' plank walls
    "wall": r"^sg_wood2/Wood_Wood18[bc]$", "not_wall": r"crate|door|window|roof",
    "weather": {
        "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3,
        "shaders": {
            "sg_stone/Stone_Roof2g": {"shader": "sg_stone/sgmaps_mexico_roof2g", "min_up": 0.3},
            "sg_wood1/Wood_Roof1f": {"shader": "sg_wood1/sgmaps_mexico_roof1f", "min_up": 0.3},
            "sg_wood1/Wood_Roof1e": {"shader": "sg_wood1/sgmaps_mexico_roof1e", "min_up": 0.3},
            "sg_wood2/Wood_Wood21": {"shader": "sg_wood2/sgmaps_mexico_wood21", "min_up": 0.7},
            "sg_dirt/dirt_Wall5d": dict(WALL_NOISE, shader="sg_dirt/sgmaps_mexico_wall5d"),
            COBBLES: dict(GROUND_NOISE, shader=GROUNDS[COBBLES][0], min_up=0.7),
            DUST: dict(GROUND_NOISE, shader=GROUNDS[DUST][0], min_up=0.5, strength=0.5),
        }},
    # crate1 paints a frame and a brace (dm_fort's measurements)
    "crates": {"shaders": ["sg_wood1/Wood_Crate1"],
               "layout": {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]],
                          "brace_width": 0.085, "depth": 0.04}},
}

# the bank's two wall lamps (func_flare brushes of sg_glass/glass_lamp): q3map2 lights nothing from brush
# entities' faces, so each gets a light entity, 12 units in front of the wall, as br_elpaso's. 1.1's lightmaps
# show them faintly (the surfaces within 160 units 1-2 above the light's floor); 40 made them 1.25 times as
# bright as 1.1 there, 12 makes them 1.04 (~/tmp/sgmaps/mexico/lampcheck.py). {lamp brush centre: strength}
LAMP_COLOUR = EP.LAMP_COLOUR
LAMPS = {(2698.0, -192.0, 174.0): 12, (2698.0, 116.0, 174.0): 12}


# compile-only (loaded before the pk3's shaders, never packaged): 1.1's sky shader with a weaker sun and a
# bluer, stronger sky light. 1.1's light is bluish in the shade (its north and west walls 0.7 / 1.0 / 2.3 above
# the light's floor in red / green / blue); today's q3map2 lit them from this shader grey and weak (0.4 / 0.4 /
# 0.8) and the sunny sides 1.2 times as bright as 1.1 (--fast), so the town came out orange and hard. With the
# sky light's colour taken from the sky's top image, q3map_skylight 115 instead of 80 and the sun 70 instead of
# 80 the full build's facings are up 1.14, N 0.85, S 1.01, E 1.02, W 0.81 of 1.1 (light check)
SKY_COMPILE = """textures/sg_sky/mexsky
{
	qer_editorimage env/mex_ft.tga
	q3map_lightImage env/mex_up.jpg
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm nodlight
	surfaceparm sky
	q3map_sunExt 1 .78 .4 70 -31 37.5 1 16
	q3map_lightmapFilterRadius 0 8
	q3map_skylight 115 5
	skyparms env/mex - -
}
"""


def blended(name, image, second):
    """1.1's ground texture, blended by vertex alpha into its worn variant"""
    return f"""
textures/{name}
{{
	qer_editorimage textures/{image}.jpg
	{{
		diffuseMap textures/{image}
	}}
	{{
		diffuseMap textures/{second}
		blendFunc blend
		alphaGen vertex
	}}
}}
"""


GAME_SHADERS = "// tools/maps/br_mexico/map.py: shaders of the rebuilt br_mexico\n" + \
    "".join(blended(*v) for v in GROUNDS.values()) + \
    "".join(EP.roof_shader(new, image, norm) for _, new, image, norm in WEATHERED)

# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {**{"textures/" + v[0]: "textures/" + k for k, v in GROUNDS.items()},
               **{"textures/" + new: "textures/" + old for old, new, _, _ in WEATHERED}}


def ground_brushes(brushes):
    return [b for b in brushes if {COBBLES, DUST} & set(b.shaders)]


def base_edit(text):
    """the decompiled map with structural caulk copies of the floor slabs and the author's credit"""
    import mapfile
    brushes = mapfile.world_brushes(text)
    ground = ground_brushes(brushes)
    assert len(ground) == COUNTS["ground"], len(ground)
    slabs = [b for b in ground if b.verts().min(0)[2] < 1]
    assert len(slabs) == COUNTS["slabs"], len(slabs)
    seal = "".join(EP.lowered(b, SEAL_DEPTH, 95000 + k) for k, b in enumerate(slabs))
    at = EP.end_of_world(text)
    text = text[:at] + seal + text[at:]
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    return text.replace(old, f'"message" "{MESSAGE}"', 1)


def cull_unseen(path, bsp):
    """drops the triangles of a generated OBJ or PLY that face only into what 1.1's BSP left outside its map:
    the insides of closed blocks (1.1's houses are partly solid boxes whose inner faces q3map2 culled, since no
    entity reaches them; the models' copies came out black and cost lightmap space). A triangle stays when a
    point 2 units in front of it (sampled every 8 units) lies in one of 1.1's vis clusters (dm_coyotebluff's
    cull_outside, sampled densely, for OBJ too); returns (dropped, triangles)"""
    import numpy as np
    from cliffs import clusters
    lines = path.read_text().split("\n")
    if path.suffix == ".ply":
        end = lines.index("end_header")
        nv = int(next(l for l in lines if l.startswith("element vertex ")).split()[2])
        a = np.array([[float(x) for x in l.split()[:6]] for l in lines[end + 1:end + 1 + nv]])
        v, n = a[:, :3], a[:, 3:6]
        rows = [k for k in range(end + 1 + nv, len(lines)) if lines[k].strip()]
        f = np.array([[int(x) for x in lines[k].split()[1:4]] for k in rows])
    else:
        v = np.array([[float(x) for x in l.split()[1:4]] for l in lines if l.startswith("v ")])
        n = np.array([[float(x) for x in l.split()[1:4]] for l in lines if l.startswith("vn ")])
        rows = [k for k, l in enumerate(lines) if l.startswith("f ")]
        f = np.array([[int(x.split("/")[0]) - 1 for x in lines[k].split()[1:4]] for k in rows])
    quake = lambda a: np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1)  # y up back to Quake's z up
    v, n = quake(v), quake(n)
    T, N = v[f], n[f].mean(1)
    # points every 8 units over each triangle (pulled a little inside), 2 units in front: a big face whose
    # corners and middle lie in other solids can still show in between (a ceiling between two floors)
    k = np.clip(np.ceil(np.linalg.norm(T - np.roll(T, 1, 1), axis=2).max(1) / 8), 1, 64).astype(int)
    keep = np.zeros(len(f), bool)
    for kk in np.unique(k):
        sel = np.nonzero(k == kk)[0]
        a, b = np.meshgrid(np.arange(kk + 1), np.arange(kk + 1))
        m = a + b <= kk
        W = np.stack([1 - (a[m] + b[m]) / kk, a[m] / kk, b[m] / kk], 1)
        W = (W - 1 / 3) * 0.96 + 1 / 3
        P = np.einsum("pk,tkj->tpj", W, T[sel]) + 2 * N[sel][:, None]
        keep[sel] = (clusters(bsp, P.reshape(-1, 3)).reshape(len(sel), -1) >= 0).any(1)
    drop = {k for k, ok in zip(rows, keep) if not ok}
    if path.suffix == ".ply":
        lines = [f"element face {int(keep.sum())}" if l.startswith("element face ") else l for l in lines]
    path.write_text("\n".join(l for k, l in enumerate(lines) if k not in drop))
    return len(drop), len(f)


def trims_on_faces(out, bld):
    """drops the trim boards' triangles that lie in the plane of another model's face, facing the same way, and
    overlap it (probes: the middle and halfway to each corner): the sills of nine windows lie flush with the tops
    of the flower boxes under them and z-fought with them; the box's top covers the sill but for a strip of a
    unit at one end. Returns the number dropped"""
    import numpy as np
    from terrain import read_obj
    trim = "sg_wood2/wood_wood28c"
    others = []
    for m in bld["models"]:
        if m["model"].endswith(".obj") and m["shader"] != trim:
            v, f = read_obj(out / m["model"])
            if len(f):
                others.append(v[f])
    O = np.concatenate(others)
    On = np.cross(O[:, 1] - O[:, 0], O[:, 2] - O[:, 0])
    On /= np.maximum(np.linalg.norm(On, axis=1), 1e-9)[:, None]
    Od = np.einsum("ij,ij->i", On, O[:, 0])
    dropped = 0
    for m in bld["models"]:
        if m["shader"] != trim:
            continue
        path = out / m["model"]
        v, f = read_obj(path)
        T = v[f]
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
        drop = set()
        for i, (t, nn) in enumerate(zip(T, n)):
            c = (On @ nn > 0.999) & (np.abs(On @ t[0] - Od) < 0.1)
            for o, on in zip(O[c], On[c]):
                p = np.vstack([t.mean(0), 0.5 * t.mean(0) + 0.5 * t])
                inside = np.ones(4, bool)
                for e in range(3):
                    inside &= np.cross(o[(e + 1) % 3] - o[e], p - o[e]) @ on >= -0.01
                if inside.any():
                    drop.add(i)
                    break
        rows = [k for k, l in enumerate(path.read_text().split("\n")) if l.startswith("f ")]
        gone = {rows[i] for i in drop}
        lines = path.read_text().split("\n")
        path.write_text("\n".join(l for k, l in enumerate(lines) if k not in gone))
        dropped += len(drop)
    return dropped


def models(work):
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_decompiled.map"
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(src.read_text()))
    EP.blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=PAKS, fields=None))
    bld = json.loads((out / "buildings.json").read_text())
    print("trim triangles on other faces dropped:", trims_on_faces(out, bld))
    culled = {m["model"]: cull_unseen(out / m["model"], work / f"orig/{NAME}.bsp") for m in bld["models"]}
    assert all(t > d for d, t in culled.values()), culled  # (an empty model would stop q3map2)
    (out / "culled.json").write_text(json.dumps(culled, indent=1))
    print("culled (unseen in 1.1):", sum(d for d, _ in culled.values()), "of", sum(t for _, t in culled.values()))


def edit(text, work):
    import mapfile
    lights = EP.lamps(text)
    assert len(lights) == COUNTS["lamps"] and sorted(lights) == sorted(LAMPS), sorted(lights)
    text = base_edit(text)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    bld = json.loads((out / "buildings.json").read_text())
    spans = {tuple(s) for s in bld["brushes"]}
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    hidden = {s: EP.hide(brushes[s].text, {x for x in brushes[s].shaders if not x.startswith("common/")})
              for s in spans}
    text = EP.replace_brushes(text, [], hidden)
    at = EP.end_of_world(text)
    text = text[:at] + "".join(EP.box_brush(a, z, num=96000 + k) for k, (a, z) in enumerate(HULL)) + text[at:]
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it)
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / "sgmaps_mexico.shader").write_text(GAME_SHADERS)
    # compile-only: glass_glass and glass_lamp without q3map_surfacelight (br_elpaso's; 1.1's windows light
    # nothing, and the lamps get light entities)
    (scripts / f"aa_{NAME}_glass.shader").write_text(EP.GLASS_COMPILE)
    (scripts / f"aa_{NAME}_sky.shader").write_text(SKY_COMPILE)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n\tsurfaceparm trans\n}}\n" for s in used))
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    ents = [dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}") for m in bld["models"]]
    for c, (x, y, z) in lights.items():
        if LAMPS[c]:
            ents.append({"classname": "light", "origin": f"{x:g} {y:g} {z:g}", "light": str(LAMPS[c]),
                         "_color": LAMP_COLOUR, "spawnflags": "1", "fade": "0.12"})
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    return text


def package(work, out):
    """the game shaders go into the package with the map"""
    (out / "scripts").mkdir(exist_ok=True)
    shutil.copy(work / "base/smokinguns/scripts/sgmaps_mexico.shader", out / "scripts")
