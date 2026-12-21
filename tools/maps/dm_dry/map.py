"""dm_dry ("Dry Gulch"): the steps tools/maps/build.py runs for this map (1.1 has no br_ variant: neither
sg_pak0.pk3 nor included_fanpak0.pk3 has a br_dry).

A wooden town on a dried-up mud flat under a mesa sky: saloons, a hotel, a bank, a jail, barns and sheds round
a square, boardwalks and balconies, cellars of stone under the middle and the north-west, a low stone wall
round it all, and low dunes of the same cracked mud between the wall and the sky (behind 1.1's clip, where
no one walks; cacti stand on them). The ground is 15 large brushes of sg_sand/sand_erosion4c, flat in the town
and wedge-shaped in the dunes. It becomes one mesh (terrain.py): within a few units of the old flat where
players walk, the dunes rounded and rippled; 1.1's sand (sg_sand/sand_ground1) lies on the mud in broad
patches against the tiling of the cracks, more of it on the dunes; 1.1's brushes stay the collision, with
lowered caulk copies sealing the cellars. The opaque brushwork of the buildings becomes bevelled models with
trim boards round doors and on wooden corners, raised crate frames and weathered roofs. The cacti, which
decompiling loses, come back from 1.1's BSP (lostmodels.py). The windows (func_breakable), the lamps
(func_flare), 1.1's brush plants and all other entities keep their brushes and keys; the lamps and the
doorways light by light entities, the panes by unseen area-light brushes in their planes.
Brushes a model replaces stay as unseen collision. The original author stays credited in the map's message.

Helpers come from the maps of the same kind (loaded by path, not copied): br_mexico (cull_unseen) and with it
br_elpaso (blender, hide, lamps, feet, glass, lowered seal), br_cobber (shaders, hull), br_farm (image names).
"""
import importlib.util, json, shutil

from pathlib import Path

NAME = "dm_dry"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "Dry Gulch - by Lt.Frag"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
COUNTS = {"ground": 15, "slabs": 10, "lamps": 31, "windows": 47, "lost_tris": 7584}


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
PAKS = EP.PAKS

# the ground: 1.1's cracked mud (256 image at scale 0.5: 128 units per repeat); in the town the change is at
# most `limit` (1.1's brushes stay the collision), behind the clip the dunes' wedges are rounded and rippled
SHADER = "sg_sand/sand_erosion4c"
GROUND = "textures/sg_sand/sgmaps_dry_ground"
SECOND = "sg_sand/sand_ground1"
TERRAIN = {
    "shader": SHADER, "brushes": "any", "texsize": [128, 128], "trim": 16,
    "step": 16, "sigma": 96, "limit": 3, "limit_out": 40, "lock_blend": 96,
    # wavelength, amplitude on flat ground, on slopes (units)
    "noise": [[700, 1.5, 6], [260, 0.8, 3], [90, 0.4, 1.2]], "noise_out": 4.0,
    "tris": 14000, "clip_tris": 2000, "clip_step": 64,
    # 1.1's sand (SECOND) on the mud in broad patches, more of it on the dunes, towards the sky's sand
    "blend": {"noise": [[900, 1.0], [350, 0.6], [120, 0.3]], "slope": 0, "outside": 0.4,
              "bias": 0.7, "softness": 0.3, "max_edge": 96, "tol": 0.12},
}
# the ten flat ground slabs (z -16..-8) are the map's floor and the ceilings of its cellars; hidden, they are
# trans and seal nothing, so each keeps a structural caulk copy with its top SEAL_DEPTH units lower (the dunes
# lie on the slabs and need none). The seen ground never dips below FLOOR, a unit above those copies (the
# clipped flats' noise would reach -18). The brushes standing on the old ground sink only SINK units, as the
# slabs over the cellars are 8 units thick.
SEAL_DEPTH = 7
# the three stairwells down to the cellars: gaps between the slabs (x0, y0, x1, y1)
STAIRWELLS = [(-56, 328, 30, 408), (1224, 576, 1304, 640), (1484, -1016, 1792, -917)]
FLOOR = -14
SINK = 6

# 1.1's baked models (lostmodels.py): only the cacti on the dunes
LOST = {"drop": [], "remap": {}, "full_names": True}

# roofs (up faces high up, ranked by area): (1.1 shader, weathered copy, normal map or None); no normal maps:
# Daemon draws 1.1's own surfaces of these textures beside them without one (a copy with the HD normal map
# showed deep grey relief and seams next to them on br_mexico)
ROOFS = [("sg_wood1/wood_roof1g", "sg_wood1/sgmaps_dry_roof1g", None),
         ("sg_wood1/wood_gibwood", "sg_wood1/sgmaps_dry_gibwood", None),
         ("sg_wood2/wood_wood25b", "sg_wood2/sgmaps_dry_wood25b", None),
         ("sg_wood2/wood_wood18c", "sg_wood2/sgmaps_dry_wood18c", None),
         ("sg_wood2/wood_wood29b", "sg_wood2/sgmaps_dry_wood29b", None)]

CRATE1 = {"post": 0.112, "rail": 0.112, "brace": [[0.182, 0.89], [0.893, 0.12]], "brace_width": 0.085,
          "depth": 0.04}
BUILDINGS = {
    "bevel_min_edge": 16, "fast_occlusion": True, "position_seed": True,
    "skip_shaders": [SHADER],
    "not_occluders": ["common/weapclip", "common/nodraw", "common/ladder", "common/donotenter"],
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank (dm_fort's);
    # the windows are glass panes (func_breakable) in holes of the walls: no trim there
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117, "min_corner_face": 6},
    "window": r"(?!)", "door": r"door",
    "wall": r"^sg_wood",
    "not_wall": r"crate|door|window|roof|furniture|coach|ladder|fence|filling|shelf|books|food|gib|saloon|lawyer|"
                r"drygoods|dryhotel|genstore|laundry|library|sheriff",
    "weather": {"shaders": {a: b for a, b, _ in ROOFS}, "min_up": 0.3,
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3},
    # crate1 and its two lettered variants paint a frame and a brace (dm_fort's measurements)
    "crates": {"shaders": ["sg_wood1/wood_crate1", "sg_wood1/wood_crate1b", "sg_wood1/wood_crate1c"],
               "layout": CRATE1},
}

# the lamps (sg_glass/glass_lamp, func_flare brushes): q3map2 lights nothing from brush entities' faces, so
# each gets a point light of LAMP_LIGHT, 12 units in front of its wall (br_elpaso's lamps()). 1.1's lamps all
# lit their surroundings alike and dimly (a small glow on the wall, the cellars dark round it): measured from
# each lamp's position along 200 rays, the surfaces within 160 units came out 7-25 above the light's floor in
# 1.1's lightmaps, and the same with LAMP_LIGHT (~/tmp/sgmaps/dry/lampprobe.py).
LAMP_COLOUR = EP.LAMP_COLOUR
LAMP_LIGHT = 10

# the doorways: 1.1's open door leaves (sg_wood2/wood_door1/2) glow on the face that looks into their doorway,
# brightest at the hinge and about 45 units up, and the floor glows round the doorway's middle, falling off alike
# indoors and out (porch door: 192 under it, 170 at 20 units either side, 101 at 40 sideways): a light stood in
# each doorway (1.1's map had light entities there; the BSP keeps none, and no brush is there). Each doorway
# whose leaf reads over 100 (the others reach 13-65) gets a point light of 1.1's colour there, half a leaf out
# from the hinge (a pair of leaves: between their hinges), 49 units above the leaf's foot
# (~/tmp/sgmaps/dry/doorways.py); strength so that rays from it find 1.1's light round it
# (~/tmp/sgmaps/dry/lampprobe.py). {position: strength}
DOOR_COLOUR = "1 1 0.63"
DOORWAYS = {(885, 371, 45): 74, (224, 0, 45): 66, (192, -704, 45): 68, (990, -696, 45): 81,
             (768, -1012, 45): 72, (1450, -696, 149): 72, (840, 0, 45): 62, (2056, 188, 45): 69,
             (2056, -290, 45): 70, (2048, 194, 149): 75, (200, -1024, 145): 75, (1411, 131, 53): 70,
             (1411, 131, 149): 72, (1208, 847, 145): 83, (1528, 855, 45): 70, (497, 760, 49): 90,
             (-60, 266, 145): 72,
             # doorways without a leaf, where 1.1 shows the same glow (its lightmaps 104-112 at 32-64 units, the
             # build 13 without them; 70 gives 0.9-1.0; ~/tmp/sgmaps/lights_audit/dry): the back room's door at
             # 526..572 -700, the double door at 1642..1750 -700, the nook in the west wall at -64 444..548
             (549, -698, 45): 70, (1696, -700, 45): 70, (-70, 525, 46): 70}

# the windows (func_breakable panes of sg_glass/glass_glass, q3map_surfacelight 600): 1.1's compile lit the rooms
# and the porches on both sides of each pane from them, today's q3map2 lights nothing from brush entities'
# faces. Each pane gets an unseen world brush of WINDOW_SHADER in its middle plane (window_lights()), an area
# light of 1.1's colour round the panes. Point lights in the panes' place made hot circles on the walls beside
# the windows, and so does q3map2's default backsplash (a point light 23 units out from each light face), off
# here. WINDOW_LIGHT by the light check's facings (down, N, E and W are mostly window light).
WINDOW_SHADER = "sg_glass/sgmaps_dry_windowlight"
WINDOW_LIGHT = 2400


# compile-only (loaded before the pk3's shaders, never packaged): 1.1's sky shader with the sun SUN instead of
# 90 and the sky's light SKY instead of 100. With 1.1's values today's q3map2 lights the up faces yellower than
# 1.1's lightmaps ([1 .93 .73] against [1 1 .89]: more of 1.1's came from the sky); less sun and more sky light
# give 1.1's colour (light check in the build log).
SUN = 70
SKY = 115
SKY_COMPILE = f"""textures/sg_sky/drydesertsky
{{
	qer_editorimage env/drydesertsky_ft.tga
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm nodlight
	surfaceparm sky
	q3map_sunExt 1 .7 .1 {SUN} 255 35 1 16
	q3map_lightmapFilterRadius 0 8
	q3map_skylight {SKY} 5
	skyparms env/drydesertsky - -
}}
"""


def ground_shader():
    return f"""
{GROUND}
{{
	qer_editorimage textures/{SHADER}.jpg
	surfaceparm dust
	q3map_shadeAngle 75
	{{
		diffuseMap textures/{SHADER}
	}}
	{{
		diffuseMap textures/{SECOND}
		blendFunc blend
		alphaGen vertex
	}}
}}
"""


# the panes' light: drawn as nothing in the game (no lightmap, blended away), lit from by q3map2
WINDOW_GAME_SHADER = f"""
textures/{WINDOW_SHADER}
{{
	qer_editorimage textures/sg_glass/glass_glasstex.tga
	surfaceparm nolightmap
	surfaceparm trans
	surfaceparm nonsolid
	surfaceparm nomarks
	surfaceparm noimpact
	q3map_surfacelight {WINDOW_LIGHT}
	q3map_lightRGB 1 1 0.72
	q3map_backsplash 0 0
	{{
		map $whiteimage
		blendFunc GL_ZERO GL_ONE
	}}
}}
"""

GAME_SHADERS = (f"// tools/maps/{NAME}/map.py: shaders of the rebuilt {NAME}\n" + ground_shader() +
                WINDOW_GAME_SHADER +
                "".join(C.roof_shader(new, FA.image(old), norm) for old, new, norm in ROOFS))

# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {GROUND: "textures/" + SHADER, "textures/" + WINDOW_SHADER: "textures/sg_glass/glass_glass",
               **{"textures/" + b: "textures/" + a for a, b, _ in ROOFS}}


def ground(brushes):
    """the ground brushes: an upward face of the ground's shader"""
    return [b for b in brushes if any(s == SHADER and n[2] > 0.05 for n, _, s in b.faces)]


def terrain_input(text):
    """the map for terrain.py: the flat slabs as box pieces of the ground's shader, cut where the stairwells'
    edges run (terrain.py cuts a hole along the ground's top edges whose middles lie beside it; a slab's
    edge 3,800 units long never did, and the mesh covered the stairwells), the dunes with their other faces
    as caulk, so terrain.py takes them as ground"""
    import numpy as np
    import mapfile
    brushes = mapfile.world_brushes(text)
    g = ground(brushes)
    assert len(g) == COUNTS["ground"], len(g)
    swap = {}
    for b in g:
        v = b.verts()
        lo, hi = v.min(0), v.max(0)
        if lo[2] < -15:
            cuts = [sorted({lo[k], hi[k], *(c for h in STAIRWELLS for c in (h[k], h[k + 2]) if lo[k] < c < hi[k])})
                    for k in (0, 1)]
            swap[b.span] = "".join(EP.box_brush((x0, y0, lo[2]), (x1, y1, hi[2]), SHADER)
                                   for x0, x1 in zip(cuts[0], cuts[0][1:]) for y0, y1 in zip(cuts[1], cuts[1][1:]))
            continue
        t = b.text
        for s in set(b.shaders) - {SHADER} - {x for x in b.shaders if x.startswith("common/")}:
            t = t.replace(f" {s} ", " common/caulk ")
        swap[b.span] = t
    text = EP.replace_brushes(text, [], swap)
    return text


def near_stairwell(b, margin=8):
    """the brush's footprint within margin units of a stairwell"""
    v = b.verts()
    return any((v[:, 0].min() < x1 + margin) & (v[:, 0].max() > x0 - margin) & (v[:, 1].min() < y1 + margin) &
               (v[:, 1].max() > y0 - margin) for x0, y0, x1, y1 in STAIRWELLS)


def cellar_fields(text, out):
    """terrain_fields.npz for buildings.py with the ground taken away over the cellars (cells under brushes
    wholly below the slabs, z < -16): buildings.py drops faces that face down below the ground, which there are
    the cellars' ceilings (dm_lake's cellar_fields, by height alone: the ground here is flat)"""
    import numpy as np
    import mapfile
    from scipy import ndimage
    F = dict(np.load(out / "terrain_fields.npz"))
    X, Y, H = F["X"], F["Y"], F["H"]
    under = np.zeros(H.shape, bool)
    for b in mapfile.world_brushes(text):
        v = b.verts()
        if not len(v) or all(s.startswith("common/") for s in b.shaders) or v[:, 2].max() > -16:
            continue
        i0, i1 = np.searchsorted(X[0], [v[:, 0].min(), v[:, 0].max()])
        j0, j1 = np.searchsorted(Y[:, 0], [v[:, 1].min(), v[:, 1].max()])
        under[j0:j1 + 1, i0:i1 + 1] = True
    under = ndimage.binary_dilation(under, iterations=2)
    F["H"] = np.where(under, -1e5, H)
    np.savez(out / "cellar_fields.npz", **F)
    return int(under.sum())


def floored(ply):
    """the terrain's vertices below FLOOR raised to it (the PLY is y-up: Quake z is its y); returns how many"""
    head, body = ply.read_text().split("end_header\n", 1)
    nv = int(head.split("element vertex ")[1].split()[0])
    lines = body.splitlines(keepends=True)
    n = 0
    for k in range(nv):
        p = lines[k].split()
        if float(p[1]) < FLOOR:
            p[1] = f"{FLOOR:g}"
            lines[k] = " ".join(p) + "\n"
            n += 1
    ply.write_text(head + "end_header\n" + "".join(lines))
    return n


def window_lights(text):
    """world brushes of WINDOW_SHADER in the middle planes of the glass panes, 1 unit thick, a unit inside their
    edges: they light the rooms and porches by q3map_surfacelight as 1.1's panes did"""
    import re
    import numpy as np
    import mapfile
    out = []
    for e in re.split(r"(?=// entity \d+\n)", text)[1:]:
        if '"func_breakable"' not in e[:300] or "sg_glass/glass_glass" not in e:
            continue
        for m in mapfile.BRUSH.finditer(e):
            v = mapfile.Brush(m.group(0), None).verts()
            lo, hi = v.min(0), v.max(0)
            c = (lo + hi) / 2
            k = np.argmin(hi - lo)
            lo, hi = lo + 1, hi - 1
            lo[k], hi[k] = c[k] - 0.5, c[k] + 0.5
            out.append(EP.box_brush(lo, hi, WINDOW_SHADER, 94000 + len(out)))
    return out


def base_edit(text, work):
    """the decompiled map with the ground's tops unseen (and a lowered caulk copy of each ground brush), what
    stood on the old ground sunk SINK units into it, a caulk hull and the author's credit"""
    import numpy as np
    import mapfile
    from terrain import sink_grounded
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    fields = dict(np.load(out / "terrain_fields.npz"))
    brushes = mapfile.world_brushes(text)
    g = ground(brushes)
    assert len(g) == COUNTS["ground"], len(g)
    every = [mapfile.Brush(m.group(0), (m.start(), m.end())) for m in mapfile.BRUSH.finditer(text)]
    skip = {b.span for b in g}
    # (not beside the stairwells: there a sunk wall's side ran on down the stairwell's wall in its plane)
    swap = sink_grounded([b for b in every if b.span not in skip and len(b.verts()) and not near_stairwell(b)],
                         fields, depth=SINK)
    print("sunk into the ground:", len(swap))
    for b in g:
        swap[b.span] = C.hide_faces(b, {i for i, (_, _, s) in enumerate(b.faces) if s == SHADER})
    text = EP.replace_brushes(text, [], swap)
    slabs = [b for b in g if b.verts().min(0)[2] < -15]
    assert len(slabs) == COUNTS["slabs"], len(slabs)
    seal = "".join(EP.lowered(b, SEAL_DEPTH, 95000 + k) for k, b in enumerate(slabs))
    # the sky box's walls stand on the slabs: a caulk box round everything closes the slit under them
    at = EP.end_of_world(text)
    v = np.vstack([b.verts() for b in brushes if len(b.verts())])
    text = text[:at] + seal + C.box_hull(v.min(0), v.max(0), 16) + text[at:]
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    return text.replace(old, f'"message" "{MESSAGE}"', 1)


def models(work):
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_decompiled.map"
    bsp = work / f"orig/{NAME}.bsp"
    EP.blender(work, "lostmodels", dict(LOST, bsp=str(bsp), map=str(src), out=str(out)))
    text = terrain_input(src.read_text())
    lock, n = EP.feet(out)
    print("feet:", n)
    at = EP.end_of_world(text)
    locked = work / f"{NAME}_terrain.map"
    locked.write_text(text[:at] + lock + text[at:])
    EP.blender(work, "terrain", dict(TERRAIN, map=str(locked), out=str(out)))
    print("terrain vertices raised to the floor:", floored(out / "terrain.ply"))
    base = work / f"{NAME}_base.map"
    base.write_text(base_edit(src.read_text(), work))
    print("cellars: ground taken away over", cellar_fields(src.read_text(), out), "cells")
    EP.blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=PAKS,
                                       fields=str(out / "cellar_fields.npz")))
    bld = json.loads((out / "buildings.json").read_text())
    culled = {m["model"]: MX.cull_unseen(out / m["model"], bsp) for m in bld["models"]}
    assert all(t > d for d, t in culled.values()), culled  # (an empty model would stop q3map2)
    (out / "culled.json").write_text(json.dumps(culled, indent=1))
    print("culled (unseen in 1.1):", sum(d for d, _ in culled.values()), "of", sum(t for _, t in culled.values()))


def edit(text, work):
    import mapfile
    lights = EP.lamps(text)
    assert len(lights) == COUNTS["lamps"], len(lights)
    text = base_edit(text, work)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    bld = json.loads((out / "buildings.json").read_text())
    spans = {tuple(s) for s in bld["brushes"]}
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    hidden = {s: EP.hide(brushes[s].text, {x for x in brushes[s].shaders if not x.startswith("common/")})
              for s in spans}
    text = EP.replace_brushes(text, [], hidden)
    panes = window_lights(text)
    assert len(panes) == COUNTS["windows"], len(panes)
    at = EP.end_of_world(text)
    text = text[:at] + "".join(panes) + text[at:]
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it)
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / f"sgmaps_{NAME}.shader").write_text(GAME_SHADERS)
    # compile-only: glass_glass and glass_lamp without q3map_surfacelight (br_elpaso's; the lamps get lights)
    (scripts / f"aa_{NAME}_glass.shader").write_text(EP.GLASS_COMPILE)
    (scripts / f"aa_{NAME}_sky.shader").write_text(SKY_COMPILE)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n\tsurfaceparm trans\n}}\n" for s in used))
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    ents = [dict(lit, model=f"{path}/terrain.ply", _remap=f"*;{GROUND}", _receiveshadows="1")]
    lost = json.loads((out / "lostmodels.json").read_text())
    assert lost["report"]["tris_total"] == COUNTS["lost_tris"], lost["report"]
    for m in lost["models"]:
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}"))
    for m in bld["models"]:
        ents.append(dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}"))
    for x, y, z in lights.values():
        ents.append({"classname": "light", "origin": f"{x:g} {y:g} {z:g}", "light": str(LAMP_LIGHT),
                     "_color": LAMP_COLOUR})
    for (x, y, z), s in DOORWAYS.items():
        ents.append({"classname": "light", "origin": f"{x} {y} {z}", "light": str(s), "_color": DOOR_COLOUR})
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    return text


def package(work, out):
    """the game shaders go into the package with the map"""
    (out / "scripts").mkdir(exist_ok=True)
    shutil.copy(work / f"base/smokinguns/scripts/sgmaps_{NAME}.shader", out / "scripts")
