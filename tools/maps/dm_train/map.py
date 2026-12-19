"""dm_train ("Santa fe Express by L3th4l"): the steps tools/maps/build.py runs for this map, and the recipe
br_train shares (br_train/map.py loads this file and changes only what differs).

A train running through a canyon: a locomotive with its tender, passenger coaches, a bank car, flat and box
cars, on a track that never ends. The train stands still; the cracked earth, the ballast and the rails scroll
under it (tcMod scroll), and the canyon's walls, its boulders, a tunnel and a station pass by as func_trains.
All that moves stays as 1.1 has it: the scrolling ground and track, the func_trains with their brushes and
keys, the doors, the turning wheels (func_rotating, tcMod rotate) and the breakable windows.
The train's opaque brushwork becomes bevelled models with weathered roofs; the bands the crates' and the box
cars' textures paint (iron-bound rails, posts) stand out as boards. The coaches' furnishings were
func_static entities (a far-clip key, which only spared old hardware the drawing); their brushes join the
world, so they become models with the rest of the train. Brushes a model replaces stay as unseen collision.
The author stays credited in the map's message.
"""
import json, os, re, shutil, subprocess, sys

from pathlib import Path

NAME = "dm_train"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
sys.path.insert(0, str(TOOLS))

BPY = os.environ.get("BPY_PYTHON", str(Path.home() / "tools/stunts_remaster/env/bin/python"))
SG11 = Path(os.environ.get("SG11", "/usr/games/smokinguns"))
PAKS = [str(SG11 / "smokinguns/sg_pak0.pk3")]
HIDDEN = "sgmaps_hidden/"  # prefix of the unseen copy of a shader (tools/maps/sgbsp.py)
OLD_MESSAGE = "Santa fe Express by L3th4l -  Original concept by Lt. frag"
MESSAGE = OLD_MESSAGE + ", remastered by hpuhr"
# the counts edit() expects (br_train/map.py has its own)
COUNTS = {"statics": 6, "static_blocks": (835, 845), "brushes": (1300, 1500)}

# the roofs (up faces of the coaches and the bank car): rusty1 on top, rustybarrel1 on the curved edges
ROOFS = ["sg_metal/metal_rusty1", "sg_metal/metal_rustybarrel1"]
WEATHERED = {k: "sg_metal/sgmaps_train_" + k.split("_")[-1] for k in ROOFS}

BUILDINGS = {
    "bevel_min_edge": 8, "fast_occlusion": True, "position_seed": True,
    "skip_shaders": [],
    # boards: wide vertical planks; column 117 of the 248 texels lies in the middle of one plank
    "trim": {"shader": "sg_wood2/wood_wood28c", "scale": 0.25, "plank": 117},
    "window": r"^$", "door": r"^$",
    "wall": r"^$", "not_wall": r"^$",
    # the bands the textures paint, raised: the iron-bound rails of the banded crates, the box cars' posts and
    # top rail (measured on the textures, in tile units)
    "bands": {"sg_wood1/wood_cratec": {"t": [[0.197, 0.305], [0.697, 0.805]], "depth": 0.04},
              "sg_wood1/wood_cratelong": {"t": [[0.178, 0.245], [0.772, 0.842]], "depth": 0.04},
              "sg_wood3/wood_train1a": {"s": [[0.004, 0.044], [0.52, 0.56]], "t": [[0.004, 0.042]], "depth": 0.02,
                                        "min_face": 24}},
    "weather": {"shaders": WEATHERED, "min_up": 0.5,
                "cell": 32, "noise": [[110, 1.0], [45, 0.6]], "cover": 0.5, "strength": 0.3},
}


def weathered_shader(name, image):
    """the roof, darkened by the vertex alpha of the weathered patches (Daemon ignores alphaGen vertex next to
    rgbGen const, so no tinted copy)"""
    return f"""
textures/{name}
{{
	qer_editorimage textures/{image}.jpg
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


GAME_SHADERS = "// tools/maps/dm_train/map.py: shaders of the rebuilt dm_train and br_train\n" + \
    "".join(weathered_shader(WEATHERED[k], k) for k in ROOFS)

# 1.1's light came from rocksky2's sun (from yaw -30, 70 up, slightly blue), but weaker: relit with the shipped
# intensity 90, the sunlit facings (up, south, east) came out 1.4 times 1.1's. A compile-only copy of the sky
# shader (WORK/base/smokinguns/scripts, never shipped) with 1.1's strength
SKY = "sg_sky/rocksky2"
SKY_SUN = 60
SKY_COMPILE = f"""textures/{SKY}
{{
	skyparms env/rock 256 -
	q3map_sunExt 1.00 0.949 0.977 {SKY_SUN} -30 70 3 16
	q3map_lightmapFilterRadius 0 8
	q3map_skyLight 100 3
	surfaceparm sky
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm nodlight
	qer_editorimage env/rock_ft.tga
	{{
		map env/train/skies/dragonclouds.tga
		blendFunc GL_ONE GL_ONE
		tcMod scale 3 3
		tcMod scroll 0.01 0.02
	}}
}}
"""

# the track: one quad of alpha-tested rails and sleepers 1 unit over the ballast, both scrolling. 1.1's
# wood_rails has no surfaceparm trans, so today's q3map2 lets the quad cast a solid shadow: the ballast under it
# came out black between the sleepers, where 1.1's lightmap shows it lit. A compile-only copy with trans (no
# alphashadow: a sleeper's shadow would stand still while the sleepers scroll) casts none
RAILS_COMPILE = """textures/sg_wood1/wood_rails
{
	surfaceparm nomarks
	surfaceparm noimpact
	surfaceparm trans
	cull none
	nopicmip
	surfaceparm nolightmap
	{
		map textures/sg_wood1/wood_rails.tga
		blendFunc GL_ONE GL_ZERO
		alphaFunc GE128
		depthWrite
		tcMod scroll 0 -6
	}
}
"""

# shaders of new surfaces that take another shader's line in maps/<map>.tex (material, colour)
TEX_ALIASES = {"textures/" + v: "textures/" + k for k, v in WEATHERED.items()}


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


ENTITY = re.compile(r"// entity \d+\n\{\n(.*?)\n\}\n", re.S)
BLOCK = re.compile(r"\t// (brush|patch) (-?\d+)\n\t\{\n.*?\n\t\}\n", re.S)


def merge_statics(text):
    """the func_static entities' brushes and patches moved into the world, without their origin brushes (the
    decompile's "brush -1"); their far-clip key goes with them"""
    statics = [m for m in ENTITY.finditer(text) if '"classname" "func_static"' in m.group(1)]
    assert len(statics) == COUNTS["statics"], len(statics)
    blocks = [b.group(0) for m in statics for b in BLOCK.finditer(m.group(1) + "\n")
              if not (b.group(1) == "brush" and b.group(2).startswith("-"))]
    lo, hi = COUNTS["static_blocks"]
    assert lo <= len(blocks) <= hi, len(blocks)
    for m in reversed(statics):
        text = text[:m.start()] + text[m.end():]
    at = text.rindex("}", 0, text.index("// entity 1\n"))
    return text[:at] + "".join(blocks) + text[at:]


def models(work):
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    src = work / f"{NAME}_merged.map"
    src.write_text(merge_statics((work / f"{NAME}_decompiled.map").read_text()))
    blender(work, "buildings", dict(BUILDINGS, map=str(src), out=str(out), paks=PAKS, fields=None))


def edit(text, work):
    import mapfile
    text = merge_statics(text)
    out = work / f"base/smokinguns/models/sgmaps/{NAME}"
    bld = json.loads((out / "buildings.json").read_text())
    brushes = {b.span: b for b in mapfile.world_brushes(text)}
    spans = {tuple(s) for s in bld["brushes"]}
    assert spans <= set(brushes), "buildings.json was made from another map text"
    lo, hi = COUNTS["brushes"]
    assert lo <= len(spans) <= hi, len(spans)
    hidden = {s: hide(brushes[s].text, {x for x in brushes[s].shaders if not x.startswith("common/")})
              for s in spans}
    text = replace_brushes(text, [], hidden)
    # compile-only shaders of the hidden brushes: solid and unseen
    used = sorted({l.split()[15] for l in text.splitlines() if f" {HIDDEN}" in l and l.strip().startswith("(")})
    scripts = work / "base/smokinguns/scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / "sgmaps_train.shader").write_text(GAME_SHADERS)
    (scripts / f"aa_{NAME}_sky.shader").write_text(SKY_COMPILE)
    (scripts / f"aa_{NAME}_rails.shader").write_text(RAILS_COMPILE)
    (scripts / "zz_sgmaps_hidden.shader").write_text("".join(
        f"textures/{s}\n{{\n\tsurfaceparm nodraw\n}}\n" for s in used))
    path = f"models/sgmaps/{NAME}"
    lit = {"classname": "misc_model", "origin": "0 0 0", "spawnflags": "4", "_castshadows": "1"}
    for m in bld["models"]:
        e = dict(lit, model=f"{path}/{m['model']}", _remap=f"*;textures/{m['shader']}")
        text += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n"
    old = f'"message" "{OLD_MESSAGE}"'
    assert old in text
    return text.replace(old, f'"message" "{MESSAGE}"', 1)


def package(work, out):
    """the game shaders go into the package with the map (the same file for dm_train and br_train)"""
    (out / "scripts").mkdir(exist_ok=True)
    shutil.copy(work / "base/smokinguns/scripts/sgmaps_train.shader", out / "scripts")
