"""dm_fort ("Fort - by Lt.Frag"): the steps tools/maps/build.py runs for this map.

The ground is 800 triangular prisms (a GenSurf height field, texture sg_sand/sand_desert2) over the whole
map: flat inside the fort, dunes outside. They become one smooth Blender-decimated mesh (seen) and a
coarser copy of it (collision, invisible). The flat palisade walls with their strip of alpha spikes become
round pointed logs. The opaque brushwork of the buildings becomes bevelled models with trim boards around
windows, doors and corners. Brushes a model replaces stay as unseen collision. The original authors stay
credited in the map's message.
"""
import json, os, subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
BPY = os.environ.get("BPY_PYTHON", str(Path.home() / "tools/stunts_remaster/env/bin/python"))
SG11 = Path(os.environ.get("SG11", "/usr/games/smokinguns"))
SHADER = "sg_sand/sand_desert2"
CLIP_SHADER = "textures/sg_sand/sgmaps_clip"
WALL = "sg_wood2/wood_wood19"
SPIKES = "sg_wood2/wood_spikes"
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
MESSAGE = "Fort - by Lt.Frag, remastered by hpuhr"

TERRAIN = {
    "shader": SHADER, "texsize": [256, 256],
    "step": 16, "sigma": 80, "limit": 24, "limit_out": 72, "lock_blend": 112,
    # wavelength, amplitude on flat ground, on slopes (units)
    "noise": [[900, 3, 22], [360, 1.5, 10], [120, 0.8, 4], [40, 0.4, 1.5]],
    "noise_out": 2.0,
    "tris": 20000, "clip_tris": 7000, "clip_step": 32,
}

# shaders of new surfaces that take another shader's line in maps/dm_fort.tex (material, colour)
TEX_ALIASES = {CLIP_SHADER: "textures/" + SHADER}

PALISADE = {
    "wall": WALL, "texsize": [200, 137], "texscale": 0.25,
    "gaps": [1, 19, 41, 63, 85, 107, 126, 142, 161, 182],
    "diameter": 12, "sides": 6, "top": 70, "tip": 16,
}

BUILDINGS = {
    "bevel_min_edge": 24,
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117},
    "window": r"window", "door": r"door",
    "wall": r"^sg_wood", "not_wall": r"crate|door|window|roof|furniture|coach|cartwheel|ladder|gib|fence|spikes",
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


def base_edit(text):
    """the decompiled map without the terrain prisms and the spike strips, with the walls hidden"""
    import mapfile
    from palisade import is_wall
    brushes = mapfile.world_brushes(text)
    prisms = [b for b in brushes
              if len(b.faces) == 5 and any(s == SHADER and n[2] > 0.05 for n, _, s in b.faces)]
    assert len(prisms) == 800, len(prisms)
    spikes = [b for b in brushes if SPIKES in b.shaders]
    assert len(spikes) == 7, len(spikes)
    walls = [b for b in brushes if is_wall(b, WALL)]
    assert len(walls) == 10, len(walls)
    text = replace_brushes(text, [b.span for b in prisms + spikes], {b.span: hide(b.text, [WALL]) for b in walls})
    return text.replace('"message" "Fort - by Lt.Frag"', f'"message" "{MESSAGE}"', 1)


def models(work):
    out = work / "base/smokinguns/models/sgmaps/dm_fort"
    src = work / "dm_fort_decompiled.map"
    blender(work, "terrain", dict(TERRAIN, map=str(src), out=str(out)))
    blender(work, "palisade", dict(PALISADE, map=str(src), out=str(out), fields=str(out / "terrain_fields.npz")))
    base = work / "dm_fort_base.map"
    base.write_text(base_edit(src.read_text()))
    paks = [str(SG11 / "smokinguns/sg_pak0.pk3"), str(SG11 / "smokinguns/included_fanpak0.pk3")]
    blender(work, "buildings", dict(BUILDINGS, map=str(base), out=str(out), paks=paks,
                                    fields=str(out / "terrain_fields.npz")))


def edit(text, work):
    import mapfile
    text = base_edit(text)
    out = work / "base/smokinguns/models/sgmaps/dm_fort"
    bld = json.loads((out / "buildings.json").read_text())
    spans = {tuple(s) for s in bld["brushes"]}
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    hidden = {s: hide(brushes[s].text, {x for x in brushes[s].shaders if not x.startswith("common/")})
              for s in spans}
    text = replace_brushes(text, [], hidden)
    # compile-only shaders of the hidden brushes: solid, unseen, no shadow (the models cast it)
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n\tsurfaceparm trans\n}}\n" for s in used))
    ents = [
        {"classname": "misc_model", "origin": "0 0 0", "model": "models/sgmaps/dm_fort/terrain.obj",
         "_remap": f"*;textures/{SHADER}", "spawnflags": "4", "_castshadows": "1", "_receiveshadows": "1"},
        {"classname": "misc_model", "origin": "0 0 0", "model": "models/sgmaps/dm_fort/palisade.obj",
         "_remap": f"*;textures/{WALL}", "spawnflags": "4", "_castshadows": "1"},
        # collision: brushes extruded down from each triangle (CLIPMODEL + EXTRUDE_DOWNWARDS)
        {"classname": "misc_model", "origin": "0 0 0", "model": "models/sgmaps/dm_fort/terrain_clip.obj",
         "_remap": f"*;{CLIP_SHADER}", "spawnflags": str(2 | 512), "_clipdepth": "32"},
    ]
    for m in bld["models"]:
        ents.append({"classname": "misc_model", "origin": "0 0 0", "model": f"models/sgmaps/dm_fort/{m['model']}",
                     "_remap": f"*;textures/{m['shader']}", "spawnflags": "4", "_castshadows": "1"})
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    return text
