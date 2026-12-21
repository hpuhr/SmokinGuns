#!/usr/bin/env python3
"""Rebuild a Smokin' Guns 1.1 map: decompile its BSP, edit it, compile and light it again with q3map2,
restore SG's material table and rebuild the bot navigation.

    tools/maps/build.py MAP [--from STAGE] [--to STAGE] [--fast]

Stages: decompile, models, edit, bsp, vis, light, tex, aas, package.
The work files go to build/maps/MAP/, the result to build/hdpkg/smokinguns/sgmap<name>_src.dpkdir/
(MAP without its dm_/br_ prefix), which run-sgpx.sh client and tools/render_views.py load.

Per-map steps live in tools/maps/MAP/map.py: models(work) builds the meshes the map gets as
misc_models (with Blender), edit(text, work) changes the decompiled .map text.
--fast lights quickly, for looking at shapes; the package is always lit fully otherwise.

Tools: NetRadiant-custom's q3map2 and mbspc (Q3MAP2, MBSPC, default ~/tools/netradiant/...), for the
bot file an mbspc with mbspc-ladders.patch (MBSPC_LADDERS, see ladder_aas.py),
1.1's data in SG11 (default /usr/games/smokinguns).
"""
import argparse, importlib.util, os, shutil, subprocess, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(HERE))
import sgbsp  # noqa: E402
import ladder_aas  # noqa: E402
import br_aas  # noqa: E402
import lightcheck  # noqa: E402
import deluxefix  # noqa: E402

RADIANT = Path.home() / "tools/netradiant/x/squashfs-root/usr/bin"
Q3MAP2 = os.environ.get("Q3MAP2", str(RADIANT / "q3map2"))
MBSPC = os.environ.get("MBSPC", str(RADIANT / "mbspc"))
SG11 = Path(os.environ.get("SG11", "/usr/games/smokinguns"))
# 1.1's maps and textures: the main pak, then the fan pak (dm_station, br_ and dm_ghosttown)
PAKS = [SG11 / "smokinguns/sg_pak0.pk3", SG11 / "smokinguns/included_fanpak0.pk3"]
STAGES = ["decompile", "models", "edit", "bsp", "vis", "light", "tex", "aas", "package"]

def fs(work):
    """Quake 3 rules with SG's data, the compile-only shaders of tools/maps/compile and the models the
    map's models() step made in WORK/base"""
    return ["-game", "quake3", "-fs_basepath", str(SG11), "-fs_basepath", str(HERE / "compile"),
            "-fs_basepath", str(work / "base"), "-fs_game", "smokinguns",
            "-fs_homepath", str(REPO / "build/maps/.nohome")]
BSP = ["-bsp", "-meta", "-samplesize", "8"]
LIGHT = ["-light", "-fast", "-dirty", "-dirtscale", "0.8", "-patchshadows", "-samples", "3",
         "-samplesize", "8", "-bounce", "8", "-bouncegrid", "-deluxe", "-lightmapsize", "1024",
         "-external", "-filter"]
LIGHT_FAST = ["-light", "-faster", "-samplesize", "16", "-deluxe", "-lightmapsize", "1024", "-external"]


def run(cmd, log, cwd=None):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    with open(log, "w") as f:
        r = subprocess.run([str(c) for c in cmd], cwd=cwd, stdout=f, stderr=subprocess.STDOUT)
    if r.returncode:
        sys.exit(f"failed ({r.returncode}), see {log}")
    text = Path(log).read_text(errors="replace")
    # q3map2 prints "******* leaked *******" without -leaktest, "MAP LEAKED" with it
    if "leaked" in text.lower():
        sys.exit(f"LEAKED in {log}")
    if "************ ERROR" in text:
        sys.exit(f"ERROR in {log}")


def load_map_module(name):
    path = HERE / name / "map.py"
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location(f"map_{name}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def colour_of(name):
    """Mean colour of a texture, scaled so its brightest channel is 1, like 1.1's .tex files."""
    from PIL import Image
    import io
    for pak in PAKS:
        with zipfile.ZipFile(pak) as z:
            names = {n.lower(): n for n in z.namelist()}
            for ext in (".jpg", ".tga"):
                n = names.get(name.lower() + ext)
                if n:
                    im = Image.open(io.BytesIO(z.read(n))).convert("RGB").resize((1, 1), Image.BOX)
                    c = im.getpixel((0, 0))
                    m = max(max(c), 1)
                    return tuple(v / m for v in c)
    return None


def map_files(name, dest):
    """1.1's bsp, aas, tex and ai of a map, from the first pak that has it"""
    for pak in PAKS:
        with zipfile.ZipFile(pak) as z:
            if f"maps/{name}.bsp" not in z.namelist():
                continue
            for ext in ("bsp", "aas", "tex", "ai"):
                n = f"maps/{name}.{ext}"
                if n in z.namelist():
                    (dest / f"{name}.{ext}").write_bytes(z.read(n))
            return
    sys.exit(f"{name}: not in {', '.join(str(p) for p in PAKS)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("map")
    ap.add_argument("--from", dest="start", choices=STAGES, default=STAGES[0])
    ap.add_argument("--to", dest="stop", choices=STAGES, default=STAGES[-1])
    ap.add_argument("--fast", action="store_true")
    a = ap.parse_args()
    name = a.map
    work = REPO / "build/maps" / name
    orig = work / "orig"
    maps = work / "maps"
    mapfile = maps / f"{name}.map"
    # Daemon package names may not contain "_" (it separates the version): dm_alamo_2 -> sgmapalamo2
    short = (name.split("_", 1)[1] if "_" in name else name).replace("_", "")
    out = REPO / "build/hdpkg/smokinguns" / f"sgmap{short}_src.dpkdir"
    mod = load_map_module(name)
    todo = STAGES[STAGES.index(a.start):STAGES.index(a.stop) + 1]
    FS = fs(work)

    if "decompile" in todo:
        shutil.rmtree(orig, ignore_errors=True)
        orig.mkdir(parents=True)
        map_files(name, orig)
        maps.mkdir(parents=True, exist_ok=True)
        shutil.copy(orig / f"{name}.bsp", maps / f"{name}_orig.bsp")
        run([Q3MAP2, *FS, "-convert", "-format", "map", maps / f"{name}_orig.bsp"], work / "decompile.log")
        shutil.move(maps / f"{name}_orig_converted.map", work / f"{name}_decompiled.map")
        (maps / f"{name}_orig.bsp").unlink()

    if "models" in todo and mod and hasattr(mod, "models"):
        mod.models(work)

    if "edit" in todo:
        text = (work / f"{name}_decompiled.map").read_text()
        if mod and hasattr(mod, "edit"):
            text = mod.edit(text, work)
        mapfile.write_text(text)

    if "bsp" in todo:
        run([Q3MAP2, *FS, *BSP, mapfile], work / "bsp.log")
    if "vis" in todo:
        run([Q3MAP2, *FS, "-vis", "-saveprt", mapfile], work / "vis.log")
        shutil.copyfile(maps / f"{name}.bsp", work / f"{name}_vis.bsp")
    if "light" in todo:
        # always light the bsp as vis left it: the tex stage rewrites surface flags in place, and q3map2
        # lights such a bsp much brighter (dm_alamo_2: W 30.7 against 20.5), so `--from light` after a
        # full build would relight the wrong file
        vis_bsp = work / f"{name}_vis.bsp"
        if not vis_bsp.exists():
            sys.exit(f"no {vis_bsp}: run from bsp or vis once, then --from light can relight it")
        shutil.copyfile(vis_bsp, maps / f"{name}.bsp")
        shutil.rmtree(maps / name, ignore_errors=True)
        run([Q3MAP2, *FS, *(LIGHT_FAST if a.fast else LIGHT), mapfile], work / "light.log")
        # q3map2 lights some maps unlike their 1.1 (dm_newtown: sky shader suns changed after 1.1's
        # compile): compare the light per facing with 1.1's (lightcheck.py) and warn
        with open(work / "light.log", "a") as log:
            # LIGHT_FLOOR in map.py: 1.1's floor of the light where it is not lightcheck's 13 (dm_ghosttown 9.9)
            lightcheck.check(maps / f"{name}.bsp", maps / name, (orig / f"{name}.bsp").read_bytes(),
                             floor=getattr(mod, "LIGHT_FLOOR", lightcheck.FLOOR),
                             report=lambda s: (print(s), log.write(s + "\n")))
            # luxels lit by _minlight alone have no usable direction: Daemon would shade them black
            report = f"deluxe luxels given the surface's normal: {deluxefix.fix(maps / f'{name}.bsp', maps / name)}"
            print(report)
            log.write(report + "\n")
        shutil.copyfile(maps / f"{name}.bsp", work / f"{name}_lit.bsp")

    if "tex" in todo:
        # the tex stage rewrites the shaders' flags in place: always start from the bsp as light left it
        lit = work / f"{name}_lit.bsp"
        if not lit.exists():
            sys.exit(f"no {lit}: run from light once, then --from tex can redo it")
        bsp = sgbsp.Bsp.load(lit)
        tex = sgbsp.fix_shader_flags(bsp, sgbsp.Bsp.load(orig / f"{name}.bsp"),
                                     sgbsp.read_tex(orig / f"{name}.tex"), colour_of,
                                     getattr(mod, "TEX_ALIASES", None))
        (maps / f"{name}.bsp").write_bytes(bsp.data)
        (maps / f"{name}.tex").write_text(tex)

    if "aas" in todo:
        aas = work / "aas"
        shutil.rmtree(aas, ignore_errors=True)
        aas.mkdir()
        mbspc = ladder_aas.MBSPC if ladder_aas.MBSPC.exists() else MBSPC
        if mbspc == MBSPC:
            print(f"no patched mbspc at {ladder_aas.MBSPC}: the bot file gets no ladders")

        def bot_file(bsp_data, folder, log):
            # mbspc reads the real surface flags (ladders) from a copy, see ladder_aas.py. Relative paths:
            # mbspc overflows a path buffer on long absolute ones ("buffer overflow detected", br_comanchecanyon)
            folder.mkdir(exist_ok=True)
            (folder / f"{name}.bsp").write_bytes(ladder_aas.real_flags(bsp_data, maps / f"{name}.tex"))
            run([mbspc, "-optimize", "-forcesidesvisible", "-threads", "16", "-output", ".",
                 "-bsp2aas", f"{name}.bsp"], log, cwd=folder)
            (folder / f"{name}.bsp").unlink()
            return (folder / f"{name}.aas").read_bytes()

        if name.startswith("br_"):
            # bots to the money and the escapes past 1.1's botclip, in the map itself (br_aas.py): the way
            # from a bot file without any botclip
            bsp_data = (maps / f"{name}.bsp").read_bytes()
            noclip = bot_file(br_aas.open_all(bsp_data), aas / "noclip", work / "aas_noclip.log")
            route, log = br_aas.route_points(noclip, bsp_data)
            print("\n".join(log))
            shutil.rmtree(aas / "noclip")
            bsp_data, opened = br_aas.open_br_botclips(bsp_data, getattr(mod, "BOT_OPEN", ()), route)
            for b, lo, hi, shader in opened:
                print(f"{shader} brush {b} {lo}-{hi} taken out: by the money, an escape or the way between")
            (maps / f"{name}.bsp").write_bytes(bsp_data)
        bot_file((maps / f"{name}.bsp").read_bytes(), aas, work / "aas.log")

    if "package" in todo:
        # a br_ and a dm_ variant share the package: replace only this map's files. ALIASES in map.py: 1.1
        # maps whose bsp is byte for byte this one's (br_dawnfort = dm_dawnfort) ship as copies of it, each
        # with its own bot item file (.ai)
        aliases = getattr(mod, "ALIASES", [])
        for n in [name, *aliases]:
            for f in (out / "maps").glob(f"{n}.*"):
                f.unlink()
            # ladder_aas.py's bot file for 1.1's BSP would load over this map's own (sgbots sorts first)
            (ladder_aas.OUT / "maps" / f"{n}.aas").unlink(missing_ok=True)
            shutil.rmtree(out / "maps" / n, ignore_errors=True)
        (out / "maps").mkdir(parents=True, exist_ok=True)
        for f in (maps / f"{name}.bsp", maps / f"{name}.tex", work / "aas" / f"{name}.aas"):
            shutil.copy(f, out / "maps")
        if (orig / f"{name}.ai").exists():
            shutil.copy(orig / f"{name}.ai", out / "maps")
        if (maps / name).is_dir():
            shutil.copytree(maps / name, out / "maps" / name)
            # the light stage's deluxefix leaves the patches out; patches lit by _minlight alone hold no light
            # direction and render black in Daemon (du_highnoon's cellar vaults, dm_mine, dm_sancuchillo)
            print("patch luxels given the surface's normal:",
                  deluxefix.fix(out / "maps" / f"{name}.bsp", out / "maps" / name, patches=True))
        for n in aliases:
            a_orig = work / "alias" / n
            shutil.rmtree(a_orig, ignore_errors=True)
            a_orig.mkdir(parents=True)
            map_files(n, a_orig)
            if (a_orig / f"{n}.bsp").read_bytes() != (orig / f"{name}.bsp").read_bytes():
                sys.exit(f"{n} is not {name} in 1.1: it needs its own build, not an alias")
            for ext in ("bsp", "tex", "aas"):
                shutil.copy(out / "maps" / f"{name}.{ext}", out / "maps" / f"{n}.{ext}")
            # the engine finds external lightmaps by the bsp's own name: maps/<alias>/lm_*.tga
            if (out / "maps" / name).is_dir():
                shutil.copytree(out / "maps" / name, out / "maps" / n)
            if (a_orig / f"{n}.ai").exists():
                shutil.copy(a_orig / f"{n}.ai", out / "maps")
        if mod and hasattr(mod, "package"):
            mod.package(work, out)
        print("package:", out)


if __name__ == "__main__":
    main()
