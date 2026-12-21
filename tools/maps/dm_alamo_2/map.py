"""dm_alamo_2 ("The Alamo - by Joe Kari and Coup' George"): the steps tools/maps/build.py runs for this map.

A walled mission town: stone walls and houses, wooden buildings, a church, a flat dirt yard. 1.1 baked
90,500 triangles of misc_models into the BSP (barrels, wagons, horses, trees, furniture), half of them
attached to brush entities; decompiling loses them, so soups.py writes them out again and edit() adds
them back as 1.1 had them. 1.1's BSP keeps no light entities either: lights go where 1.1's flames burn.
The opaque brushwork becomes bevelled models with trim boards around the houses' windows and doors and
on the wooden buildings' corners; crates get raised frames and braces; roofs and the big stone walls get
weathered patches. Brushes a model replaces stay as unseen collision. The original authors stay
credited in the map's message.
"""
import json, os, re, shutil, subprocess

from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
BPY = os.environ.get("BPY_PYTHON", str(Path.home() / "tools/stunts_remaster/env/bin/python"))
SG11 = Path(os.environ.get("SG11", "/usr/games/smokinguns"))
NAME = "dm_alamo_2"
# br_alamo_2 is the same BSP in 1.1: it ships as a copy of this one (build.py, package stage)
ALIASES = ["br_alamo_2"]
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
MESSAGE = "The Alamo - by Joe Kari and Coup' George, remastered by hpuhr"
# a q3map2-made shader of 1.1's compile (its own lightmap page) on one patch: the shader it was made from
GENERATED = {"alamo_2/245C403D6C6EC60A05375A8BFC2376B0": "joekari_stone/stone_alamowall2a"}

# 1.1's "_hi_lm" shaders double their lightmap (q3map_lightmapBrightness 2), which 1.1 never showed: its
# compile lit all their surfaces by vertex (q3map2 made them shaders of its own, alamo_2/<hash>), so the church,
# the yard and the floors would come out twice as bright as 1.1 showed them. Compile-only copies without it
HI_LM_SHADERS = r"^textures/joekari_\w+/\w+_hi_lm$"


def undoubled(names):
    """1.1's definitions of the shaders `names`, without q3map_lightmapBrightness"""
    import zipfile
    text = ""
    for pak in ("sg_pak0.pk3", "included_fanpak0.pk3"):
        with zipfile.ZipFile(SG11 / "smokinguns" / pak) as z:
            text += "".join(z.read(n).decode("latin-1") + "\n" for n in z.namelist() if n.endswith(".shader"))
    out = ""
    for name in sorted(names):
        m = re.search(r"^" + re.escape(name) + r"\s*\{.*?^\}", text, re.M | re.S)
        assert m, name
        out += re.sub(r"^\s*q3map_lightmapBrightness.*\n", "", m.group(0), flags=re.M | re.I) + "\n"
    return out


# the floor and the fill of the light. 1.1 lit the town with "_ambient" "8" on top of everything (its lightmaps never
# fall below 8 8 4); today's q3map2 leaves the key without effect (relit at 8, 12 and 15: the same lightmaps), so the
# relight went down to 1-5 and its shade read 0.75 of 1.1's, the walls of the town (128-unit cells) 0.70 at the
# 30-70th percentiles (~/tmp/sgmaps/floor/floorstat.py, grid.py, clcheck.py). A _minlight of 1.1's floor and a weak
# warm floodlight: shade 1.05 of 1.1's, the walls below 0.9 of 1.1 from 37% of their area to 12%, the facings
# 1.10-1.23 (up 1.36, 1.29 before). Floodlight 20 lifted the facings to 1.28-1.42. With the weaker sun (SKY) the
# floodlight's 12 left the shade at 1.21-1.25 of 1.1 (18: 1.4); 10 (~/tmp/sgmaps/alamo_fix/sun.py)
WORLD_LIGHT = {"_minlight": "8", "_floodlight": "255 230 160 1024 10"}

# alamosky's sun (q3map_sunExt 1 1 0.65 120) lights today's sunlit ground and up faces to 121 against 1.1's 88 (1.39;
# 1.47 with the floodlight), its colour as in 1.1: the street rendered 1.3-1.6 of 1.1, golden. Sun 78 gave 1.06 and
# renders as Daemon draws 1.1's own bsp, but left the sunlit paving at 0.93: 80. A compile-only copy (aa_, read
# before the pk3's shaders), the game keeps 1.1's
SUN = 80
SKY = f"""
textures/joekari_sky/alamosky
{{
	qer_editorimage textures/joekari_sky/alamosky_ft.jpg
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm nodlight
	surfaceparm sky
	q3map_lightimage textures/joekari_color/white_yellow.jpg
	q3map_lightmapFilterRadius 0 8
	q3map_sunExt 1 1 0.65 {SUN} 210 60 2 32
	q3map_skyLight 30 3
	skyparms textures/joekari_sky/alamosky - -
}}
"""

FLAME = "textures/joekari_sfx/flame_lq"
SOUPS = {"lights": [FLAME]}
# a light at each of 1.1's flames: lamps in the saloon and the houses, soft (_deviance) so that a lamp's
# frame casts no hard stripes on the wall behind it. 1.1's lightmaps show the church's candles
# (func_static_e1..8) as faint glows on the aisle walls: weak lights
LIGHT = {"light": "45", "_color": "1 0.72 0.42", "_deviance": "6", "_samples": "12"}
CANDLE = dict(LIGHT, light="8")
# the saloon's lamps (the flames of t68, t69, t105, t106): at 45 the room's lightmap read 0.70 of 1.1 and rendered
# 0.82; 80 gave 1.00 and rendered 1.06-1.24 in its dark parts (Daemon draws lamp light at a slant brighter): 75
SALOON = {"t68", "t69", "t105", "t106"}
SALOON_LAMP = dict(LIGHT, light="75")
# 1.1's bsp keeps 23 info_null spot targets (t1..t30) but not the lights aimed at them. 1.1's lightmaps show pools
# round 15 of them, in the corridors inside the fort's walls and in a west cellar, which the build lacked (corridor
# walls 0.45 of 1.1, ~/tmp/sgmaps/alamo_fix/lost.py). Fitted to 1.1's lightmap minus the build's (q3map2's point and
# spot models, ~/tmp/sgmaps/alamo_fix/fit.py, evalspot.py): a light 45-80 units from the target towards the outer
# wall, at least 16 units off any surface. A point light alone lit the floor round it but left the inner wall
# 0.7-0.8 of 1.1; a point and a spot (radius 64) aimed at the target from the same place fit 1.1 best (residual
# 8-12% lower) and light the wall across. 1.1's pools are pale warm (1 0.95 0.72). (origin, target, point, spot)
SPOTS = [((1104, 588, 87), "t1", 13, 22), ((1104, 156, 87), "t2", 13, 24), ((1088, -292, 87), "t3", 12, 13),
         ((156, -1104, 87), "t4", 13, 22), ((-404, -1104, 87), "t6", 13, 24), ((640, -872, 87), "t7", 11, 14),
         ((928, -584, 103), "t8", 15, 13), ((-844, -1248, 71), "t10", 11, 0), ((-1024, -1124, 80), "t11", 10, 13),
         ((-1036, -928, 110), "t12", 9, 0), ((-696, -1300, 87), "t17", 9, 0), ((-1700, 1056, 103), "t14", 6, 8),
         ((-1648, 1060, 119), "t15", 3, 0), ((-1820, 1184, 128), "t16", 2, 0), ((-1148, 1272, 49), "t18", 6, 0),
         # the house's upper floor (x 437..815, y -315..235): t24 (t22 faint) lit the south-west room from above,
         # spots (radius 128) under the roof aimed down at them
         ((600, -152, 250), "t24", 0, 15), ((608, -24, 250), "t22", 0, 3)]
SPOT = {"_color": "1 0.95 0.72"}
# the upper floor still read 0.85 of 1.1, its floor 0.71 and its east room 0.2-0.3: 1.1 lit a broad pool on the floor
# inside each of its five windows (peaks 41-81, also on the north and east windows, which the sun never reaches; the
# glass's inner faces 61-66 and the outer ones 11-28), no flame or model at any of them. A point light in each,
# fitted to the pool's peak and width (~/tmp/sgmaps/alamo_fix/hgrid.py), in 1.1's colour there (1 0.93 0.54).
# The north room's two (spot): as points they lit its dark ceiling and it rendered 1.23 of 1.1; spots aimed straight
# down (radius 96 on the floor), 1.13. The south rooms' as spots left their walls dark (0.74): points
WINDOWS = [((455, -156, 195), 13, False), ((452, 94, 200), 6, True), ((530, 220, 200), 10, True),
           ((555, -295, 200), 15, False), ((770, -195, 220), 28, False)]
WINDOW = {"_color": "1 0.93 0.6"}



def weathered(name, image, q3map=""):
    """a copy of a lightmapped 1.1 shader whose second stage darkens by the vertex alpha (weathered patches;
    Daemon ignores alphaGen vertex next to rgbGen const, so no tinted copy)"""
    return f"""
textures/{name}
{{
	qer_editorimage textures/{image}.jpg{q3map}
	{{
		diffuseMap textures/{image}
	}}
	{{
		map $whiteimage
		blendFunc GL_ZERO GL_ONE_MINUS_SRC_ALPHA
		alphaGen vertex
	}}
}}
"""


def ground(name, q3map=""):
    """1.1's cracked earth, blended by vertex alpha into the stony soil of the same set"""
    return f"""
textures/{name}
{{
	qer_editorimage textures/joekari_dirt/dirt_alamo1.jpg{q3map}
	{{
		diffuseMap textures/joekari_dirt/dirt_alamo1
	}}
	{{
		diffuseMap textures/joekari_dirt/dirt_alamo2
		blendFunc blend
		alphaGen vertex
	}}
}}
"""


# the q3map2 keywords of 1.1's shaders that the copies keep (no bounce; not dirt_alamo1_hi_lm's doubling)
NO_BOUNCE = "\n\tq3map_bounceScale 0.0"
GAME_SHADERS = "// tools/maps/dm_alamo_2/map.py: shaders of the rebuilt dm_alamo_2\n" + \
    ground("joekari_dirt/sgmaps_alamo_yard", NO_BOUNCE) + ground("joekari_dirt/sgmaps_alamo_ground", NO_BOUNCE) + \
    weathered("joekari_stone/sgmaps_alamowall2b", "joekari_stone/stone_alamowall2b", NO_BOUNCE) + \
    weathered("joekari_stone/sgmaps_alamowall2c", "joekari_stone/stone_alamowall2c", NO_BOUNCE) + \
    weathered("joekari_stone/sgmaps_alamoroof1", "joekari_stone/stone_alamoroof1") + \
    weathered("joekari_wood/sgmaps_alamo1a", "joekari_wood/wood_alamo1a")
# shaders of new surfaces that take another shader's line in maps/dm_alamo_2.tex (material, colour)
TEX_ALIASES = {
    "textures/joekari_dirt/sgmaps_alamo_yard": "textures/joekari_dirt/dirt_alamo1_hi_lm",
    "textures/joekari_dirt/sgmaps_alamo_ground": "textures/joekari_dirt/dirt_alamo1",
    "textures/joekari_stone/sgmaps_alamowall2b": "textures/joekari_stone/stone_alamowall2b",
    "textures/joekari_stone/sgmaps_alamowall2c": "textures/joekari_stone/stone_alamowall2c",
    "textures/joekari_stone/sgmaps_alamoroof1": "textures/joekari_stone/stone_alamoroof1",
    "textures/joekari_wood/sgmaps_alamo1a": "textures/joekari_wood/wood_alamo1a",
}

BUILDINGS = {
    "bevel_min_edge": 24, "fast_occlusion": True,
    # see-through tool brushes (q3map2's "trans"): the lightgrid brush spans the whole map
    "not_occluders": ["common/lightgrid", "common/weapclip", "common/nodraw", "common/slick", "common/ladder"],
    # vertex-lit shaders come out black on a lightmapped model; the mosaic floor's hidden copy would have a
    # name longer than q3map2's 63 characters
    "skip_shaders": ["joekari_stone/stone_mossy1_vertex", "joekari_cloth/cloth_alamobook1b_nolightmap",
                     "joekari_stone/stone_alamosaic1_phong_hi_lm"],
    # boards: wood_alamo8's vertical planks (the porches' floor); column 64 of 256 is the middle of one
    "trim": {"shader": "joekari_wood/wood_alamo8", "scale": 0.25, "plank": 64},
    # doors in walls; the church's two door leaves stand open and free, a frame round them would float
    "window": r"window", "door": r"alamodoor",
    "wall": r"^joekari_wood/wood_(alamo1a|alamo9|breli_wall1|js_wall|planks[12])$",
    "not_wall": r"crate|door|window|roof|furniture",
    # joekari's crates paint a frame 0.058 of the tile wide; crate1b a brace from the top left to the
    # bottom right (on its centre line u = v, 0.12 wide across), crate1a none
    "crates": {"shaders": ["joekari_wood/wood_crate1a", "joekari_wood/wood_crate1b"],
               "layout": {"post": 0.058, "rail": 0.058, "brace": [[0.06, 0.06], [0.94, 0.94]],
                          "brace_width": 0.12, "depth": 0.04},
               "layouts": {"joekari_wood/wood_crate1a": {"post": 0.058, "rail": 0.058, "brace": None,
                                                          "depth": 0.04}}},
    # weathered patches break up the tiling: on the slate and plank roofs (cells of `cell` units carry the
    # vertex alpha), broader on the big stone walls; the flat dirt ground blends into a second soil the
    # same way, in patches of a few hundred units
    "weather": {
        "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3,
        "shaders": {
            "joekari_stone/stone_alamoroof1": "joekari_stone/sgmaps_alamoroof1",
            "joekari_wood/wood_alamo1a": {"shader": "joekari_wood/sgmaps_alamo1a", "min_up": 0.2},
            "joekari_stone/stone_alamowall2b": {"shader": "joekari_stone/sgmaps_alamowall2b", "cell": 48,
                                                "noise": [[320, 1.0], [130, 0.6], [50, 0.3]], "cover": 0.45,
                                                "strength": 0.35},
            "joekari_stone/stone_alamowall2c": {"shader": "joekari_stone/sgmaps_alamowall2c", "cell": 48,
                                                "noise": [[320, 1.0], [130, 0.6], [50, 0.3]], "cover": 0.45,
                                                "strength": 0.35},
            "joekari_dirt/dirt_alamo1_hi_lm": {"shader": "joekari_dirt/sgmaps_alamo_yard", "cell": 64,
                                               "noise": [[800, 1.0], [300, 0.6], [100, 0.3]], "cover": 0.45,
                                               "strength": 0.5},
            "joekari_dirt/dirt_alamo1": {"shader": "joekari_dirt/sgmaps_alamo_ground", "cell": 128,
                                         "noise": [[900, 1.0], [300, 0.6], [100, 0.3]], "cover": 0.45,
                                         "strength": 0.5},
        }},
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


def box_brush(lo, hi, shader="common/caulk"):
    """an axial box as a brush of the decompiled map's form"""
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    planes = [((x0, y0, z1), (x0, y0, z0), (x0, y1, z0)), ((x1, y1, z1), (x1, y1, z0), (x1, y0, z0)),
              ((x1, y0, z0), (x0, y0, z0), (x0, y0, z1)), ((x1, y1, z1), (x0, y1, z1), (x0, y1, z0)),
              ((x0, y1, z0), (x0, y0, z0), (x1, y0, z0)), ((x1, y1, z1), (x1, y0, z1), (x0, y0, z1))]
    return "\t// brush sealing\n\t{\n" + "".join(
        "\t\t" + " ".join(f"( {a:.3f} {b:.3f} {c:.3f} )" for a, b, c in pl) + f" {shader} 0 0 0 0.25 0.25 0 0 0\n"
        for pl in planes) + "\t}\n"


# 1.1's map is closed below by its ground and floors, which become unseen "trans" brushes (they seal
# nothing), and its sky box has open corners: a caulk box around all of it closes it again
LO, HI = (-3032, -2584, -320), (2520, 3608, 472)
HULL = [(LO, (HI[0], HI[1], LO[2] + 16)), ((LO[0], LO[1], HI[2] - 16), HI),
        (LO, (LO[0] + 16, HI[1], HI[2])), ((HI[0] - 16, LO[1], LO[2]), HI),
        (LO, (HI[0], LO[1] + 16, HI[2])), ((LO[0], HI[1] - 16, LO[2]), HI)]


def base_edit(text):
    """the decompiled map with 1.1's generated shader undone and the remaster credited"""
    for a, b in GENERATED.items():
        assert text.count(a) == 1, a
        text = text.replace(f"\t{a}\n", f"\t{b}\n")
    old = "\"message\" \"The Alamo - by Joe Kari and Coup' George\""
    assert text.count(old) == 1
    return text.replace(old, f'"message" "{MESSAGE}"')


def models(work):
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    blender(work, "soups", dict(SOUPS, bsp=str(work / f"orig/{NAME}.bsp"),
                                map=str(work / f"{NAME}_decompiled.map"), out=str(out)))
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit((work / f"{NAME}_decompiled.map").read_text()))
    paks = [str(SG11 / "smokinguns/sg_pak0.pk3"), str(SG11 / "smokinguns/included_fanpak0.pk3")]
    blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=paks, fields=None))


def edit(text, work):
    import mapfile
    text = base_edit(text)
    assert "minlight" not in text.split("// brush 0", 1)[0].lower()
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    soups = json.loads((out / "soups.json").read_text())
    assert soups["report"]["tris"] == 101518 and soups["report"]["entities"] == 91, soups["report"]
    assert len(soups["lights"]) == 25, len(soups["lights"])
    bld = json.loads((out / "buildings.json").read_text())
    spans = {tuple(s) for s in bld["brushes"]}
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    hidden = {s: hide(brushes[s].text, {x for x in brushes[s].shaders if not x.startswith("common/")})
              for s in spans}
    text = replace_brushes(text, [], hidden)
    # after the brushes buildings.json names by their place in the text
    text = text.replace('"classname" "worldspawn"', '"classname" "worldspawn"' + "".join(
        f'\n\t"{k}" "{v}"' for k, v in WORLD_LIGHT.items()), 1)
    end = text.rindex("}", 0, text.index("// entity 1"))  # the worldspawn's closing brace
    text = text[:end] + "".join(box_brush(lo, hi) for lo, hi in HULL) + "\n" + text[end:]
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it)
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / f"sgmaps_{NAME}.shader").write_text(GAME_SHADERS)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n\tsurfaceparm trans\n}}\n" for s in used))
    # compile-only: the hi_lm shaders undoubled (loaded before the pk3's shaders, so they win; not packaged)
    names = {"textures/" + n for n in re.findall(r"\bjoekari_\w+/\w+", text)}
    names |= {m["shader"] for m in soups["models"]}
    hi_lm = {n for n in names if re.match(HI_LM_SHADERS, n)}
    (scripts / f"aa_{NAME}_light.shader").write_text(undoubled(hi_lm) + SKY)
    ents = []
    # 1.1's misc_models, lit by vertex or lightmapped as in 1.1; a brush entity's are attached to it by
    # target, as in 1.1
    for m in soups["models"]:
        e = {"classname": "misc_model", "origin": m.get("origin", "0 0 0"),
             "model": f"models/sgmaps/{NAME}/{m['model']}", "_remap": f"*;{m['shader']}"}
        if m.get("target"):
            e["target"] = m["target"]
        if m["lightmapped"]:
            e["spawnflags"] = "4"
        ents.append(e)
    for m in bld["models"]:
        ents.append({"classname": "misc_model", "origin": "0 0 0", "model": f"models/sgmaps/{NAME}/{m['model']}",
                     "_remap": f"*;textures/{m['shader']}", "spawnflags": "4", "_castshadows": "1"})
    for lt in soups["lights"]:
        x, y, z = lt["origin"]
        candle = re.match(r"func_static_e\d$", lt["entity"] or "")
        lamp = (CANDLE if candle else SALOON_LAMP if lt["entity"] in SALOON else
                LIGHT)
        ents.append(dict({"classname": "light", "origin": f"{x} {y} {z + 2}"}, **lamp))
    for i, ((x, y, z), light, spot) in enumerate(WINDOWS):
        e = dict({"classname": "light", "origin": f"{x} {y} {z}", "light": str(light)}, **WINDOW)
        if spot:
            ents.append({"classname": "info_null", "origin": f"{x} {y} 142", "targetname": f"sgmaps_window{i}"})
            e.update(target=f"sgmaps_window{i}", radius="96")
        ents.append(e)
    for (x, y, z), target, point, spot in SPOTS:
        org = {"classname": "light", "origin": f"{x} {y} {z}"}
        if point:
            ents.append(dict(org, light=str(point), **SPOT))
        if spot:
            ents.append(dict(org, light=str(spot), target=target, radius="128" if z > 200 else "64", **SPOT))
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    return text


def package(work, out):
    """the game shaders go into the package with the map"""
    (out / "scripts").mkdir(exist_ok=True)
    shutil.copy(work / f"base/smokinguns/scripts/sgmaps_{NAME}.shader", out / "scripts")
