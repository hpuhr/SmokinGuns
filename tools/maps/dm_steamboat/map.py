"""dm_steamboat ("Steamboat"): the steps tools/maps/build.py runs for this map (1.1 has no br_ variant: neither
sg_pak0.pk3 nor included_fanpak0.pk3 has a br_steamboat).

A paddle steamer by night on a river: a long wooden boat with a lower deck of cargo and engine, a saloon deck
with cabins, a texas deck and a pilot house on top, two paddle wheels and a pair of chimneys; the river, its
sand banks and the forest on them slide past by scrolling textures (water_river, sand_sand3_moving,
plant_forest_moving) inside a box of 1.1's night sky (nrock). There is no ground: the opaque brushwork of the
boat becomes bevelled models (buildings.py) with trim boards round its windows and doors and on its wooden
corners, raised crate frames and boards, and weathered patches on the decks' boards. The scenery, the water,
the lamps (world brushes of glass_lamp and wood_window3c_glow that light by q3map_surfacelight), the doors, the
swinging lanterns (func_pendulum; they light by light entities) and all other entities keep their brushes and keys.
The patches cast no shadow, as in 1.1's compile.
Brushes a model replaces stay as unseen collision. The original authors stay credited in the map's message.

1.1's paddle wheels and engine (misc_models on func_rotatings) and its baked models (a flag, potted plants, barrels),
which decompiling loses, come back from 1.1's BSP (rotating_models(), lostmodels.py).
Helpers come from the maps of the same kind (loaded by path, not copied): br_mexico (cull_unseen) and with it
br_elpaso (blender, hide), br_cobber (roof shader), br_farm (image names).
"""
import importlib.util, json, shutil

from pathlib import Path

NAME = "dm_steamboat"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "Steamboat - by Lixus (Polished by ReD)"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"


def load(name):
    """another map's recipe, for its helpers"""
    spec = importlib.util.spec_from_file_location(f"map_{name}_helpers", TOOLS / f"{name}/map.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


MX = load("br_mexico")
EP = MX.EP
C = load("br_cobber")
FA = load("br_farm")
SC = load("br_santacruz")
PAKS = EP.PAKS
COUNTS = {"patches": 205, "lampions": 24, "rotating_tris": 2648, "lost_tris": 1902}

# 1.1's baked models (lostmodels.py): the flag and its pole, potted plants and palms, a tree, barrels
LOST = {"drop": [], "remap": {}, "full_names": True}
SC.COUNTS = dict(SC.COUNTS, patches=COUNTS["patches"])  # (its unshadowed_patches() asserts the count)

# the paper lanterns (sg_other/lampion1..5, q3map_surfacelight 10000) swing on func_pendulums over the tables of
# the saloon deck: 1.1's compile lit the deck in their colours, today's q3map2 lights nothing from brush
# entities' faces. Each gets a point light of LAMPION_LIGHT at its box's centre in its image's mean colour,
# calibrated by rays from those centres through both BSPs (~/tmp/sgmaps/steamboat/lampprobe.py lampion).
LAMPION_LIGHT = 25
LAMPION_COLOUR = {"1": "1 0.46 0.48", "2": "0.6 0.87 1", "3": "1 0.95 0.47", "4": "0.8 1 0.65",
                  "5": "0.82 0.57 1"}

# 1.1's lost fill lights: most lamps (world brushes of glass_lamp, q3map_surfacelight 1500) light their
# surroundings as in 1.1 under today's q3map2 (rays from each lamp through both BSPs: within 0.7-1.4 of 1.1's
# lightmaps), but round these 1.1 is two to forty times brighter, with no brush that would light it: 1.1's light
# entities, which the BSP doesn't keep (dm_dry's doorways). A point light of FILL[lamp's centre] where
# br_elpaso's lamps() puts a lamp's light (12 units out from its wall), calibrated by the same rays
# (~/tmp/sgmaps/steamboat/lampprobe.py); the chandelier of four lamps over the lounge gets one light under it
FILL = {(288, -1368, 88): 31, (-288, -1368, 88): 36, (280, -768, 176): 176, (-280, -384, 176): 139,
        (-280, -640, 176): 127, (320, -848, 92): 44, (-320, -848, 92): 81, (-200, 1176, 92): 38,
        (200, 1176, 92): 40, (200, 912, 92): 21, (208, -208, 304): 129, (136, -464, 304): 26,
        (136, -632, 304): 27, (-136, -520, 304): 26, (-136, -352, 304): 47, (-208, -208, 304): 33,
        (-352, -304, 304): 53, (-432, 16, 308): 40, (432, 56, 308): 23, (-244, 552, 308): 26,
        (432, 500, 308): 21}
CHANDELIER = ((0, 1088, 88), 315)
# the wheelhouse on the top deck (its windows a box of glass_factory at -94..94 162..366 624..664): 1.1 lit it
# from the middle, its floor and roof 254 under and over the centre, 50-60 at the walls (a light entity; the glass
# lights outward and lit nothing inside today: floor and roof at the floor of the light, 19). A white point light
# where 1.1's floor and roof peak, between them; 180 gave 1.1's pattern at 1.1-1.2 of its mean; 150 gives 1.02-1.06
# (~/tmp/sgmaps/lights_audit/sb)
WHEELHOUSE = ((-8, 252, 636), 150, "0.91 0.92 1")
FILL_COLOUR = EP.LAMP_COLOUR

# 1.1's _minLight 15 relit today leaves the faces no lamp or moon reaches (west and down) at 15, where 1.1's
# lightmaps have 19 (light check in the build log): the floor raised to 1.1's
MINLIGHT = 19

# the decks' boards (up faces of these shaders), weathered in patches; their walls of the same boards stay
# plain. No normal maps: Daemon draws 1.1's own surfaces of these textures beside them without one.
ROOFS = [("sg_wood2/Wood_Wood4", "sg_wood2/sgmaps_steamboat_wood4", None),
         ("sg_wood1/Wood_Gibwood", "sg_wood1/sgmaps_steamboat_gibwood", None)]

CRATE1 = {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]], "brace_width": 0.085,
          "depth": 0.04}
CRATE3 = {"post": 0.164, "rail": 0.16, "depth": 0.04}
BUILDINGS = {
    "bevel_min_edge": 16, "fast_occlusion": True, "position_seed": True,
    "not_occluders": ["common/weapclip", "common/nodraw", "common/ladder", "common/donotenter"],
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank (dm_fort's)
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117, "min_corner_face": 6},
    "window": r"window", "door": r"door",
    "wall": r"^sg_wood",
    "not_wall": r"crate|door|window|roof|furniture|coach|ladder|fence|filling|shelf|books|food|tresor|"
                r"cartwheel|planks5c",
    "weather": {"shaders": {a: b for a, b, _ in ROOFS}, "min_up": 0.3,
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.45, "strength": 0.25},
    # crate1 and its lettered variants paint a frame and a brace (dm_fort's measurements), crate3 a frame;
    # each crate face keeps 1.1's number of tiles (stacks that are one brush)
    "crates": {"shaders": ["sg_wood1/wood_crate1", "sg_wood1/wood_crate1b", "sg_wood1/wood_crate1c",
                           "sg_wood1/wood_crate3"],
               "layout": CRATE1, "layouts": {"sg_wood1/wood_crate3": CRATE3}, "tiles_11": True},
}

GAME_SHADERS = (f"// tools/maps/{NAME}/map.py: shaders of the rebuilt {NAME}\n" +
                "".join(C.roof_shader(new, FA.image(old), norm) for old, new, norm in ROOFS))

# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {"textures/" + b: "textures/" + a for a, b, _ in ROOFS}


# compile-only (loaded before the pk3's shaders, never packaged): the lit windows (wood_window3c_glow,
# q3map_surfacelight 1000) without q3map2's default backsplash, which lit a halo on the planks round every
# window where 1.1's lightmaps have none (dm_dry, dm_canyon)
GLOW_COMPILE = """textures/sg_wood2/wood_window3c_glow
{
	qer_editorimage textures/sg_wood2/wood_window3c.tga
	q3map_surfacelight 1000
	q3map_backsplash 0 0
	{
		map $lightmap
		rgbGen identity
		tcGen lightmap
	}
	{
		map textures/sg_wood2/wood_window3c.tga
		blendfunc filter
		rgbGen identity
	}
	{
		map textures/sg_wood2/wood_window3d.blend.tga
		blendfunc add
	}
}
"""


def rotating_models(bsp, out):
    """1.1's paddle wheels and engine: misc_models that 1.1's compile attached to the func_rotatings (wheel1,
    wheel2, mech; their own brushes are clip and origin only), so decompiling lost them. Their surfaces from
    1.1's BSP model of each, moved back by the entity's origin into world coordinates (q3map2 subtracts the
    origin of the entity a misc_model targets), one OBJ per entity and shader: [{model, shader, target}]"""
    import re, struct
    import numpy as np
    from bspmodels import VERT, read_bsp
    from terrain import write_obj
    d = read_bsp(str(bsp))
    L = [struct.unpack_from("<ii", d, 8 + 8 * i) for i in range(17)]
    shaders = [d[L[1][0] + i * 72:L[1][0] + i * 72 + 64].split(b"\0")[0].decode() for i in range(L[1][1] // 72)]
    V = np.frombuffer(d[L[10][0]:L[10][0] + L[10][1]], VERT)
    I = np.frombuffer(d[L[11][0]:L[11][0] + L[11][1]], "<i4")
    ents = [dict(re.findall(r'"([^"]*)" "([^"]*)"', e)) for e in
            re.findall(r"\{[^{}]*\}", d[L[0][0]:L[0][0] + L[0][1]].decode("latin-1"))]
    models = []
    for e in ents:
        if e.get("classname") != "func_rotating":
            continue
        o = np.array(e["origin"].split(), float)
        first, num = struct.unpack_from("<6f4i", d, L[7][0] + 40 * int(e["model"][1:]))[6:8]
        by = {}
        for k in range(first, first + num):
            s = struct.unpack_from("<12i", d, L[13][0] + k * 104)
            if s[2] not in (1, 3) or not s[6]:
                continue
            by.setdefault(shaders[s[0]], []).append((V[s[3]:s[3] + s[4]], I[s[5]:s[5] + s[6]].reshape(-1, 3)))
        for sh, parts in sorted(by.items()):
            P, T, ST, N = [], [], [], []
            for v, t in parts:
                t = t + sum(len(x) for x in P)
                P.append(v["p"].astype(float) + o)
                ST.append(v["st"].astype(float))
                N.append(v["n"].astype(float))
                T.append(t)
            P, ST, N, T = np.vstack(P), np.vstack(ST), np.vstack(N), np.vstack(T)
            # write_obj wants faces counter-clockwise seen from the front: the side the normals face
            g = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
            back = np.einsum("ij,ij->i", g, N[T].sum(1)) < 0
            T[back] = T[back][:, ::-1]
            name = f"rot_{e['targetname']}_{len(models):02d}.obj"
            write_obj(out / name, P, T, sh.replace("/", "_"), ST, N)
            models.append({"model": name, "shader": sh, "target": e["targetname"], "tris": len(T)})
    return models


def lampions(text):
    """{centre of a lantern's box: its image's number}"""
    import re
    import numpy as np
    import mapfile
    out = {}
    for e in re.split(r"(?=// entity \d+\n)", text)[1:]:
        if '"func_pendulum"' not in e[:400]:
            continue
        for m in mapfile.BRUSH.finditer(e):
            b = mapfile.Brush(m.group(0), None)
            k = {x[-1] for x in b.shaders if x.startswith("sg_other/lampion")}
            if k:
                v = b.verts()
                out[tuple(np.round((v.min(0) + v.max(0)) / 2, 1))] = k.pop()
    return out


def base_edit(text):
    """the decompiled map with the authors' credit and the minimum light MINLIGHT"""
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text and '"_minLight" "15"' in text
    return text.replace(old, f'"message" "{MESSAGE}"', 1).replace('"_minLight" "15"', f'"_minLight" "{MINLIGHT}"', 1)


def models(work):
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    out.mkdir(parents=True, exist_ok=True)
    src = work / f"{NAME}_decompiled.map"
    bsp = work / f"orig/{NAME}.bsp"
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(src.read_text()))
    EP.blender(work, "lostmodels", dict(LOST, bsp=str(bsp), map=str(src), out=str(out)))
    rot = rotating_models(bsp, out)
    assert sum(m["tris"] for m in rot) == COUNTS["rotating_tris"], rot
    (out / "rotating.json").write_text(json.dumps(rot, indent=1))
    EP.blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=PAKS, fields=None))
    bld = json.loads((out / "buildings.json").read_text())
    culled = {m["model"]: MX.cull_unseen(out / m["model"], bsp) for m in bld["models"]}
    assert all(t > d for d, t in culled.values()), culled  # (an empty model would stop q3map2)
    (out / "culled.json").write_text(json.dumps(culled, indent=1))
    print("culled (unseen in 1.1):", sum(d for d, _ in culled.values()), "of", sum(t for _, t in culled.values()))


def edit(text, work):
    import mapfile
    lights = lampions(text)
    assert len(lights) == COUNTS["lampions"], len(lights)
    lamps = {tuple(int(round(x)) for x in c): p for c, p in EP.lamps(text).items()}
    assert set(FILL) <= set(lamps), set(FILL) - set(lamps)
    fills = [(lamps[c], v) for c, v in sorted(FILL.items())] + [CHANDELIER]
    text = base_edit(text)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    bld = json.loads((out / "buildings.json").read_text())
    spans = {tuple(s) for s in bld["brushes"]}
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    hidden = {s: EP.hide(brushes[s].text, {x for x in brushes[s].shaders if not x.startswith("common/")})
              for s in spans}
    text = EP.replace_brushes(text, [], hidden)
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it)
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / f"sgmaps_{NAME}.shader").write_text(GAME_SHADERS)
    (scripts / f"aa_{NAME}_glow.shader").write_text(GLOW_COMPILE)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n\tsurfaceparm trans\n}}\n" for s in used))
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    ents = [dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}") for m in bld["models"]]
    lost = json.loads((out / "lostmodels.json").read_text())
    assert lost["report"]["tris_total"] == COUNTS["lost_tris"], lost["report"]
    for m in lost["models"]:  # (full_names: models/... keep their whole name)
        sh = m["shader"] if m["shader"].startswith("models/") else "textures/" + m["shader"]
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;{sh}"))
    # the paddle wheels and the engine ride on their func_rotatings (misc_model "target" = its targetname); they
    # turn, so they cast no shadow on the boat
    for m in json.loads((out / "rotating.json").read_text()):
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;{m['shader']}", target=m["target"],
                         _castshadows="0"))
    for (x, y, z), k in sorted(lights.items()):
        ents.append({"classname": "light", "origin": f"{x:g} {y:g} {z:g}", "light": str(LAMPION_LIGHT),
                     "_color": LAMPION_COLOUR[k]})
    for (x, y, z), v in fills:
        ents.append({"classname": "light", "origin": f"{x:g} {y:g} {z:g}", "light": str(v), "_color": FILL_COLOUR})
    (x, y, z), v, colour = WHEELHOUSE
    ents.append({"classname": "light", "origin": f"{x} {y} {z}", "light": str(v), "_color": colour})
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    # 1.1 was lit without -patchshadows: its patches (chimneys, pipes, barrels) cast no shadow
    return SC.unshadowed_patches(text)


def package(work, out):
    """the game shaders go into the package with the map"""
    (out / "scripts").mkdir(exist_ok=True)
    shutil.copy(work / f"base/smokinguns/scripts/sgmaps_{NAME}.shader", out / "scripts")
