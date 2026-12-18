"""dm_fort ("Fort - by Lt.Frag"): the steps tools/maps/build.py runs for this map.

The ground is 800 triangular prisms (a GenSurf height field, texture sg_sand/sand_desert2) over the whole
map: flat inside the fort, dunes outside. They become one smooth Blender-decimated mesh (seen) and a
coarser copy of it (collision, invisible). The original authors stay credited in the map's message.
"""
import json, os, subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
BPY = os.environ.get("BPY_PYTHON", str(Path.home() / "tools/stunts_remaster/env/bin/python"))
SHADER = "sg_sand/sand_desert2"
CLIP_SHADER = "textures/sg_sand/sgmaps_clip"
WALL = "sg_wood2/wood_wood19"
SPIKES = "sg_wood2/wood_spikes"
HIDDEN_WALL = "textures/sg_wood2/sgmaps_hidden"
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
TEX_ALIASES = {CLIP_SHADER: "textures/" + SHADER, HIDDEN_WALL: "textures/" + WALL}

PALISADE = {
    "wall": WALL, "texsize": [200, 137], "texscale": 0.25,
    "gaps": [1, 19, 41, 63, 85, 107, 126, 142, 161, 182],
    "diameter": 12, "sides": 6, "top": 70, "tip": 16,
}


def blender(work, script, cfg):
    settings = work / f"{script}_settings.json"
    settings.write_text(json.dumps(cfg, indent=1))
    cmd = ["systemd-run", "--user", "--scope", "-q", "-p", "MemoryMax=12G", "-p", "MemorySwapMax=0",
           "nice", BPY, str(TOOLS / f"{script}.py"), str(settings)]
    print("+", " ".join(cmd), flush=True)
    with open(work / f"{script}.log", "w") as log:
        subprocess.run(cmd, check=True, stdout=log, stderr=subprocess.STDOUT)
    print((Path(cfg["out"]) / f"{script}.json").read_text())


def models(work):
    out = work / "base/smokinguns/models/sgmaps/dm_fort"
    src = str(work / "dm_fort_decompiled.map")
    blender(work, "terrain", dict(TERRAIN, map=src, out=str(out)))
    blender(work, "palisade", dict(PALISADE, map=src, out=str(out), fields=str(out / "terrain_fields.npz")))


def edit(text, work):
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
    # the walls stay as collision, unseen: the palisade model shows the logs
    spans = [b.span for b in prisms + spikes]
    hidden = {b.span: b.text.replace(f" {WALL} ", f" {HIDDEN_WALL[len('textures/'):]} ") for b in walls}
    out, last = [], 0
    for a, z in sorted(spans + list(hidden)):
        out.append(text[last:a])
        if (a, z) in hidden:
            out.append(hidden[(a, z)])
        last = z
    out.append(text[last:])
    text = "".join(out)
    text = text.replace('"message" "Fort - by Lt.Frag"', f'"message" "{MESSAGE}"', 1)
    ents = [
        {"classname": "misc_model", "origin": "0 0 0", "model": "models/sgmaps/dm_fort/terrain.obj",
         "_remap": f"*;textures/{SHADER}", "spawnflags": "4", "_castshadows": "1", "_receiveshadows": "1"},
        {"classname": "misc_model", "origin": "0 0 0", "model": "models/sgmaps/dm_fort/palisade.obj",
         "_remap": f"*;textures/{WALL}", "spawnflags": "4"},
        # collision: brushes extruded down from each triangle (CLIPMODEL + EXTRUDE_DOWNWARDS)
        {"classname": "misc_model", "origin": "0 0 0", "model": "models/sgmaps/dm_fort/terrain_clip.obj",
         "_remap": f"*;{CLIP_SHADER}", "spawnflags": str(2 | 512), "_clipdepth": "32"},
    ]
    for e in ents:
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    return text
