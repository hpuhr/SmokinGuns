#!/usr/bin/env python3
"""Build the package of the redrawn textures: colours, normal maps, and the shaders that name them.

    tools/hdtex/package.py SET OUT_src.dpkdir [--orm] [-j N]          (with ~/image_ai/venv/bin/python)

Colours come from ~/image_ai/work/sg_hd2/out/SET/final, the maps from derive.py. Daemon finds a normal
map with green pointing down only through a shader, so:
  - a texture that 1.1's maps use by its plain name gets a shader (scripts/sghd_materials.shader);
  - 1.1's shaders of the usual forms (a lightmap and one texture, a cutout, a blend of two grounds) are rewritten
    with diffuseMap in copies of 1.1's script files, as tools/sg11_shaders.py does; it starts from its files;
  - the shaders of the rebuilt maps (build/hdpkg/smokinguns/sgmap*) get the maps in copies of their files.
Other shaders (vertex light, glass, water, effects) get the colours only. The package must load before the
others: Daemon takes a file from the first package that has it.

The installed one is build/hdpkg/smokinguns/sgh2_src.dpkdir. It holds copies of the shader files of the rebuilt maps, which
win over the maps' own: build it again after a change of a map's shaders or of tools/sg11_shaders.py.

--orm adds the ORM maps as physicalMap. They are off: Daemon's physical lighting made the shaded palisade of
dm_fort 30% darker than its lightmap, also with neutral maps, and showed nothing that the normal map does not.
"""
import argparse, json, re, shutil, sys, zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from derive import derive  # noqa: E402
from sg11_shaders import blocks  # noqa: E402
import texlist as T  # noqa: E402

FILTER = {"filter", "gl_dst_color gl_zero"}


ORM = False


def make_maps(job):
    src, kind, out, with_orm = job
    n, orm = derive(Image.open(src), kind)
    n.save(out + "_n.png")
    if with_orm:
        orm.save(out + "_orm.png")


def map_lines(k):
    return [f"normalMap {k}_n"] + ([f"physicalMap {k}_orm"] if ORM else [])


def named(word):
    return re.sub(r"\.(tga|jpe?g|png|webp)$", "", word.lower().replace("\\", "/"))


def convert(sh, have):
    """The Daemon form of a parsed 1.1 shader, or None: exactly one lightmap stage and textures under or over it"""
    light, stages = 0, []
    for st in sh["stages"]:
        d = {l[0].lower(): " ".join(l[1:]) for l in st}
        if d.get("map", "").lower() == "$lightmap":
            light += 1
            if set(d) - {"map", "rgbgen", "blendfunc", "tcgen", "depthfunc"}:
                return None
            continue
        pic, blend = d.get("map", ""), d.get("blendfunc", "").lower()
        if not pic or pic[0] in "$*" or d.get("rgbgen", "identity").lower() != "identity" or "environment" in d.get("tcgen", ""):
            return None
        if blend in FILTER and not stages:
            blend = ""   # the texture over the lightmap: the light comes with diffuseMap
        elif blend == "gl_one gl_zero":
            blend = ""
        if blend not in ("", "blend", "gl_src_alpha gl_one_minus_src_alpha") or (blend == "" and stages):
            return None
        k = named(pic)
        out = [f"diffuseMap {pic}"] + (map_lines(k) if k in have else [])
        out += [f"blendFunc {blend}"] if blend else []
        out += [" ".join(l) for l in st if l[0].lower() not in ("map", "rgbgen", "blendfunc")]
        stages.append(out)
    if light != 1 or not any("normalMap" in " ".join(s) for s in stages):
        return None
    head = ["\t" + " ".join(l) for l in sh["head"]]
    return "\n".join(["{", *head, *("\t{\n" + "\n".join("\t\t" + l for l in s) + "\n\t}" for s in stages), "}"])


def add_maps(text, have):
    """The maps after each diffuseMap that has them, in place of a normalMap that stood there"""
    out, lines, i = [], text.split("\n"), 0
    while i < len(lines):
        out.append(lines[i]); m = re.match(r"(\s*)diffuseMap\s+(\S+)", lines[i], re.I); i += 1
        if m and named(m[2]) in have:
            out += [m[1] + l for l in map_lines(named(m[2]))]
            while i < len(lines) and re.match(r"\s*(normalMap|physicalMap)\b", lines[i], re.I):
                i += 1
    return "\n".join(out)


def main():
    global ORM
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("set"); ap.add_argument("out"); ap.add_argument("-j", type=int, default=12)
    ap.add_argument("--orm", action="store_true")
    a = ap.parse_args(); ORM = a.orm
    spec = {}; exec((T.WORK / "maps" / f"{a.set}_prompts.py").read_text(), spec)
    final, out = T.WORK / "out" / a.set / "final", Path(a.out)
    assert out.name.endswith("_src.dpkdir"), "OUT must be NAME_src.dpkdir"
    shutil.rmtree(out, ignore_errors=True); (out / "scripts").mkdir(parents=True)
    jobs, have = [], set()
    for f in sorted(p for p in final.rglob("*") if p.is_file()):
        rel = f.relative_to(final); k = rel.with_suffix("").as_posix()
        dst = out / rel; dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy(f, dst)
        jobs.append((str(f), spec["KIND"][k], str(out / k), ORM)); have.add(k)
    with ProcessPoolExecutor(a.j) as ex:
        list(ex.map(make_maps, jobs, chunksize=2))

    known, count = {}, dict(plain=0, converted=0, maps=0)
    # 1.1's script files, in the versions that the game loads now
    scripts = {}
    for p in T.PAKS:
        z = zipfile.ZipFile(p)
        for n in z.namelist():
            if n.lower().startswith("scripts/") and n.lower().endswith(".shader"):
                scripts.setdefault(n, z.read(n).decode("latin1"))
    for f in (T.REPO / "pkg/smokinguns/sgpx_src.dpkdir/scripts").glob("*.shader"):
        scripts[f"scripts/{f.name}"] = f.read_text(encoding="latin1")
    for n, text in sorted(scripts.items()):
        parsed = {}; T.parse_shaders(text, n, parsed); known.update(parsed); new, end = [], 0
        for name, s, e in blocks(text):
            c = convert(parsed[name.lower()], have) if name.lower() in parsed else None
            if c:
                new += [text[end:s], name, "\n", c]; end = e; count["converted"] += 1
        if new:
            (out / n).write_text("".join(new) + text[end:], encoding="latin1")
    for f in sorted(T.HD.glob("sgmap*/scripts/*.shader")):
        text = f.read_text(encoding="latin1"); T.parse_shaders(text, f.name, known); new = add_maps(text, have)
        if new != text:
            assert not (out / "scripts" / f.name).exists(), f.name
            (out / "scripts" / f.name).write_text(new, encoding="latin1"); count["maps"] += 1
    plain = []
    for k in sorted(have - set(known)):
        plain.append("\n\t\t".join([k + "\n{\n\t{", f"diffuseMap {k}", *map_lines(k)]) + "\n\t}\n}\n"); count["plain"] += 1
    (out / "scripts/sghd_materials.shader").write_text("// written by tools/hdtex/package.py\n\n" + "\n".join(plain))
    print(f"{len(have)} textures; shaders: {count['plain']} new, {count['converted']} of 1.1 converted, {count['maps']} map files changed")


if __name__ == "__main__":
    main()
