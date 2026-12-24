#!/usr/bin/env python3
"""List the pictures that the visible surfaces of the maps use, for draw.py.

    tools/hdtex/texlist.py SET [--share 0.002]

Reads the maps of 1.1 and of build/hdpkg, takes every shader that covers at least --share of the visible
surface of some map, and follows it through the shader scripts to its pictures. Copies 1.1's file of each
picture to ~/image_ai/work/sg_hd2/orig and writes maps/SET.tsv (root, picture, shaders, -) and maps/SET.json
(per picture: size, share of the maps, the stages that use it).
"""
import argparse, collections, io, json, re, struct, zipfile
from pathlib import Path
import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parent.parent.parent
HD = REPO / "build/hdpkg/smokinguns"
PAKS = [REPO / "build/sgpx/pkg/smokinguns" / p for p in ("sg-pak0.pk3", "included-fanpak0.pk3", "baseq3.pak0.pk3")]
WORK = Path.home() / "image_ai/work/sg_hd2"
EXT = (".tga", ".jpg", ".jpeg", ".png", ".webp")
UNSEEN = re.compile(r"sky|common/|caulk|clip|nodraw|trigger|hint|areaportal|models/backgrounds|^noshader$|^flareshader$")


def surface_shares(d):
    """share of the map's visible surface per shader"""
    L = [struct.unpack_from("<ii", d, 8 + 8 * i) for i in range(17)]
    names = [d[o:o + 64].split(b"\0")[0].decode("latin1").lower() for o in range(L[1][0], L[1][0] + L[1][1], 72)]
    v = np.frombuffer(d, "<f4", L[10][1] // 4, L[10][0]).reshape(-1, 11)[:, :3].astype(float)
    ix = np.frombuffer(d, "<i4", L[11][1] // 4, L[11][0])
    area = collections.Counter()
    for o in range(L[13][0], L[13][0] + L[13][1], 104):
        s, _, kind, fv, n, fi, ni = struct.unpack_from("<7i", d, o)
        if UNSEEN.search(names[s]):
            continue
        if kind in (1, 3) and ni:
            p = v[fv + ix[fi:fi + ni]].reshape(-1, 3, 3)
            area[names[s]] += np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1).sum() / 2
        elif kind == 2:
            w, h = struct.unpack_from("<2i", d, o + 96)
            p = v[fv:fv + n].reshape(h, w, 3)
            area[names[s]] += np.linalg.norm(np.cross(p[1:, :-1] - p[:-1, :-1], p[:-1, 1:] - p[:-1, :-1]), axis=2).sum()
    total = sum(area.values())
    return {k: a / total for k, a in area.items()}


def parse_shaders(text, where, into):
    text = re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S)
    tok = re.findall(r'\n|"[^"]*"|[{}]|[^\s{}"]+', text)
    i, name = 0, None
    while i < len(tok):
        if tok[i] == "\n":
            i += 1; continue
        if tok[i] != "{":
            name = tok[i].strip('"').lower(); i += 1; continue
        depth, i, line, lines, stages = 1, i + 1, [], [], []
        while i < len(tok) and depth:
            t = tok[i]; i += 1
            if t in "{}\n":
                if line:
                    (stages[-1] if depth == 2 else lines).append(line); line = []
                if t == "{":
                    depth += 1; stages.append([])
                elif t == "}":
                    depth -= 1
            else:
                line.append(t)
        if name:
            into.setdefault(name, dict(where=where, head=lines, stages=stages))
        name = None


def pictures(stage):
    for l in stage:
        k = l[0].lower()
        if k in ("map", "clampmap", "diffusemap") and len(l) > 1 and l[1][0] not in "$*":
            yield l[1]
        elif k == "animmap":
            yield from l[2:]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("set"); ap.add_argument("--share", type=float, default=0.002)
    a = ap.parse_args()
    zips = [zipfile.ZipFile(p) for p in PAKS]
    files = {}   # picture without extension, lower case -> (reader, real name); the first package wins
    for z in zips:
        for e in EXT:
            for n in z.namelist():
                if n.lower().endswith(e):
                    files.setdefault(n.lower()[:-len(e)], (z.read, n))
    shaders = {}
    for f in sorted(f for f in HD.glob("*/scripts/*.shader") if "sgh2_src" not in str(f)) + sorted((REPO / "pkg/smokinguns/sgpx_src.dpkdir/scripts").glob("*.shader")):
        parse_shaders(f.read_text(encoding="latin1"), f.name, shaders)
    for z in zips:
        for n in z.namelist():
            if n.lower().startswith("scripts/") and n.lower().endswith(".shader"):
                parse_shaders(z.read(n).decode("latin1"), n, shaders)
    maps = {f.stem.lower(): f.read_bytes for f in sorted(HD.glob("sgmap*/maps/*.bsp"))}
    for z in zips[:2]:
        for n in z.namelist():
            if n.lower().endswith(".bsp"):
                maps.setdefault(Path(n).stem.lower(), lambda z=z, n=n: z.read(n))
    share = collections.defaultdict(dict)
    for m, read in maps.items():
        for k, x in surface_shares(read()).items():
            share[k][m] = x
    big = {k for k, s in share.items() if max(s.values()) >= a.share}
    out, missing = {}, collections.defaultdict(list)
    for s in sorted(big):
        sh = shaders.get(s)
        uses = [(p, st) for st in sh["stages"] for p in pictures(st)] if sh else [(s, None)]
        for p, st in uses:
            key = re.sub(r"\.(tga|jpe?g|png|webp)$", "", p.lower().replace("\\", "/"))
            if key not in files:
                missing[key].append(s); continue
            o = out.setdefault(key, dict(file=files[key][1], shaders=[], stages=[], share=0.0, maps=0))
            o["shaders"].append(s) if s not in o["shaders"] else None
            o["stages"].append([" ".join(l) for l in st] if st else ["implicit"])
            o["share"] = max(o["share"], max(share[s].values())); o["maps"] = max(o["maps"], len(share[s]))
    (WORK / "maps").mkdir(parents=True, exist_ok=True)
    with open(WORK / "maps" / f"{a.set}.tsv", "w") as t:
        for k, o in sorted(out.items()):
            read, n = files[k]
            dst = WORK / "orig" / n.lower(); dst.parent.mkdir(parents=True, exist_ok=True); dst.write_bytes(read(n))
            im = Image.open(io.BytesIO(read(n))); o.update(size=im.size, mode=im.mode)
            t.write(f"orig\t{n.lower()}\t{','.join(o['shaders'])}\t-\n")
    json.dump(out, open(WORK / "maps" / f"{a.set}.json", "w"), indent=1)
    cover = np.mean([sum(share[k].get(m, 0) for k in big) for m in maps])
    print(f"{len(maps)} maps, {len(share)} shaders, {len(big)} big ones cover {cover:.1%}; {len(out)} pictures")
    print("no 1.1 picture:", {k: v[:2] for k, v in missing.items()})


if __name__ == "__main__":
    main()
