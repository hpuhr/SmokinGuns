#!/usr/bin/env python3
"""Fan maps of Smokin' Guns as packages for the Daemon port.

Reads the players' pk3 files (ModDB's "Smokin' Guns Extra Maps Pack" and download.smokin-guns.org) and
writes one package per map, build/hdpkg/smokinguns/sgmap<name>_src.dpkdir, like the rebuilt 1.1 maps.
The maps stay as their authors made them. What is repaired:

  names       every file in lower case; names Daemon refuses ("!", "#") changed; the bsp's shader names
              and the entities' sounds and models written as the files are, "/" for "\\"
  map info    one maps/<map>.cfg per map: the menu lists only maps that have one, and five maps had it
              as mapname.cfg, which hid all but one
  textures    those a map takes from another pk3 are copied in; those no pk3 has get a stand-in (LOST)
  bot files   built for every map with mbspc-ladders.patch, as for 1.1's maps (ladder_aas.py): some had
              none or one of another version of the map, and none knows ladders
  NightFort   only its .map was published: compiled here, like build.py does

  tools/maps/fanmaps.py [--src DIR] [--no-aas] [name ...]     (default: every map in PACKS)
Environment: FANMAPS (the folder of the pk3 files, default ~/tmp/sgmaps/fanpack), SG11, MBSPC_LADDERS, JOBS.
"""
import argparse
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import br_aas  # noqa: E402
import build  # noqa: E402
import deluxefix  # noqa: E402
import ladder_aas  # noqa: E402
import sgbsp  # noqa: E402

SG11 = Path(os.environ.get("SG11", "/usr/games/smokinguns"))
BASE = [SG11 / "smokinguns/sg_pak0.pk3", SG11 / "smokinguns/included_fanpak0.pk3", SG11 / "baseq3/pak0.pk3"]
OUT = ladder_aas.HDPKG
IMAGES = (".jpg", ".jpeg", ".tga", ".png")
KEEP = IMAGES + (".bsp", ".tex", ".ai", ".cfg", ".shader", ".wav", ".ogg", ".md3", ".skin")

# package name (sgmap<name>): its pk3 files
PACKS = {
    "5gent": ["dm_5gent.pk3"], "aguacaliente": ["aguawoods.pk3"], "arena": ["h2_du_arena.pk3"],
    "barriles": ["LosBarriles.pk3"], "clayborn": ["br_clayborn.pk3"],
    "darkfort": ["DarkFort1.2.pk3"], "deadwood": ["deadwood_v1.4.pk3"],
    "deathvalleymine": ["br_deathvalleymine.pk3"],
    "eltriunfo": ["dm_eltriunfo.pk3"], "fortsumner": ["FortSumner_Dago.pk3"],
    "gstallion": ["dm_gstallion.pk3"], "harbor": ["Zz_harbor.pk3"], "haunted": ["br_haunted.pk3"],
    "julibartigo": ["dm_julibartigo.pk3"], "littletown": ["h2_br_littletown.pk3"],
    "losamigos": ["LosAmigos.pk3"], "mulpris": ["dm_mulpris.pk3"], "nightfort": [],
    "outpost": ["dm_outpost.pk3"], "pueblomuerto": ["pueblomuerto.pk3"],
    "sanjuanico": ["sanjuanico1.pk3"], "santaclare": ["br_santaclare.pk3"], "simpsons": ["br_Simpsons.pk3"],
    "sweetwater": ["Sweetwater.pk3"], "tijuana": ["tijuana_1.5.pk3"], "tinydesert": ["dm_tinyDesertv3.pk3"],
    "tombstone": ["Tombstone.pk3"], "ttstation": ["dm_ttstation.pk3"],
    "villa": ["dm-br_villa.pk3"],
    "wsand": ["dm_wsand.pk3"], "xtown": ["mp_xtown.pk3"],
}

# map info for maps without a usable file: (longname, author, description lines)
INFO = {
    "dm_nightfort": ("NightFort", "Breli", ["A fort by night"]),
    "br_haunted": ("Haunted", "Western Neko Productions", ["A ghost town in New Mexico", "near the Rio Grande"]),
}
# a template's message was left in the map
MESSAGES = {"dm_mulpris": "Mulege Prison - by MachoBastard"}

# sounds no pk3 has: the nearest one of 1.1
SOUNDS = {"sound/wind/tree_wind.wav": "sound/wind/wind_loop_01.wav",
          "sound/wind/wind_gust_01.wav": "sound/wind/wind_gust_04.wav"}

# Shaders no pk3 has: (kind, image). lit: with a lightmap, vertex: lit per vertex (models), cutout: vertex
# with alpha test, both sides; hidden: not drawn. The stand-ins follow the material and mean colour that
# the map's .tex file still holds, or the name. Fort Sumner's were missing for its
# author too (their .tex lines are empty).
LOST = {
    "darkfort": {"textures/ziu_glas/cloth_bible": ("lit", "textures/joekari_picture/book1")},
    "fortsumner": {
        "textures/fake/erosion3": ("lit", "textures/sg_stone/stone_bricks2"),
        "textures/fake/erosion3b": ("lit", "textures/sg_stone/stone_bricks2"),
        "textures/spoon/wall1": ("lit", "textures/sg_stone/stone_bricks2"),
        "textures/fake/crate": ("lit", "textures/sg_wood1/wood_crate2"),
        "textures/fake/wood4b": ("lit", "textures/sg_wood2/wood_wood15"),
        "textures/western/sand1": ("lit", "textures/sg_sand/sand_desert1")},
    "outpost": {
        "textures/plants_soc/leaf01a": ("cutout", "textures/outpost/plant_bushfoil_01a"),
        "textures/plants_soc/leaf01a_back": ("hidden", None),   # the same leaves again, seen from behind
        "textures/outpost/wood_bark_01_v": ("vertex", "textures/outpost/wood_deadbark_01"),
        "textures/plants_soc/mush_stem01": ("lit", "textures/outpost/wood_soc_brownlight"),
        "textures/plants_soc/mush_back01": ("vertex", "textures/outpost/wood_soc_brownlight"),
        "textures/plants_soc/mush_top01": ("vertex", "textures/outpost/wood_rings_01"),
        "textures/outpost/glass_propwindow01_400": ("lit", "textures/sg_wood2/wood_window12"),
        "textures/outpost/glass_propwindow01_nl": ("lit", "textures/sg_wood2/wood_window12")},
    "ttstation": {"textures/joekari_metal/metal_breli_claw_hidden": ("lit", "textures/sg_metal/metal_rusty1")},
}
# Desert Blood: q3map2 made shaders of its own for 28 faces, and the author left its script out of the pk3.
# The brushes under the faces still name the texture (TRACED: found by lost_by_brush).
TRACED = {"tinydesert": r"dm_tinydesert/[0-9a-f]{32}$"}


def stem(n):
    n = n.lower().replace("\\", "/")
    return n.rsplit(".", 1)[0] if n.endswith(IMAGES) else n


def clean(n):
    """a file name Daemon takes"""
    n = n.lower().replace("\\", "/").replace("!nub!", "nub")
    return re.sub(r"[^a-z0-9_\-+~./]", "_", re.sub(r"/+", "/", n))


def shader_blocks(text):
    """[(name, whole text of the shader)] of a script"""
    out, depth, name, start = [], 0, None, 0
    for m in re.finditer(r"//[^\n]*|/\*.*?\*/|[{}]|[^\s{}]+", text, re.S):
        t = m.group()
        if t.startswith(("//", "/*")):
            continue
        if t == "{":
            depth += 1
        elif t == "}":
            depth -= 1
            if depth == 0 and name:
                out.append((name.lower(), text[start:m.end()]))
                name = None
        elif depth == 0:
            name, start = t, m.start()
    return out


class Base:
    """1.1's files and shaders, by lower-case name"""
    def __init__(self):
        self.files, self.images, self.shaders = {}, {}, {}
        for p in BASE:
            with zipfile.ZipFile(p) as z:
                for n in z.namelist():
                    self.files.setdefault(n.lower(), n)
                    if n.lower().endswith(IMAGES):
                        self.images.setdefault(stem(n), n.rsplit(".", 1)[0])
                    if n.lower().startswith("scripts/") and n.lower().endswith(".shader"):
                        for k, body in shader_blocks(z.read(n).decode("latin1")):
                            self.shaders.setdefault(k, body.split(None, 1)[0])


class Bsp(sgbsp.Bsp):
    def set_name(self, k, name):
        raw = name.encode("latin1")
        assert len(raw) < 64, name
        struct.pack_into("64s", self.data, self.lumps[sgbsp.SHADERS][0] + 72 * k, raw)

    def set_entities(self, text):
        raw = text.encode("latin1") + b"\0"
        off, n = self.lumps[0]
        if len(raw) <= n:
            self.data[off:off + n] = raw.ljust(n, b"\0")
        else:   # longer: to the end of the file
            self.data += b"\0" * (-len(self.data) % 4)
            off = len(self.data)
            self.data += raw + b"\0" * (-len(raw) % 4)
        self.lumps[0] = (off, len(raw))
        struct.pack_into("<ii", self.data, 8, off, len(raw))


def checksum(data):
    """Quake 3's Com_BlockChecksum: the four words of the MD4 xor'ed"""
    r = subprocess.run(["openssl", "dgst", "-provider", "legacy", "-provider", "default", "-md4", "-binary"],
                       input=bytes(data), capture_output=True)
    if len(r.stdout) != 16:
        sys.exit(f"openssl has no MD4: {r.stderr.decode()[-300:]}")
    a = struct.unpack("<4I", r.stdout)
    return a[0] ^ a[1] ^ a[2] ^ a[3]


def stand_in(name, kind, image):
    if kind == "hidden":
        return f"{name}\n{{\n\tsurfaceparm nodraw\n\tsurfaceparm nolightmap\n}}\n"
    if kind == "lit":
        return (f"{name}\n{{\n\t{{\n\t\tmap $lightmap\n\t\trgbGen identity\n\t}}\n"
                f"\t{{\n\t\tmap {image}\n\t\tblendFunc GL_DST_COLOR GL_ZERO\n\t\trgbGen identity\n\t}}\n}}\n")
    if kind == "vertex":
        return f"{name}\n{{\n\tsurfaceparm nolightmap\n\t{{\n\t\tmap {image}\n\t\trgbGen vertex\n\t}}\n}}\n"
    assert kind == "cutout"
    return (f"{name}\n{{\n\tsurfaceparm nolightmap\n\tsurfaceparm trans\n\tcull none\n"
            f"\t{{\n\t\tmap {image}\n\t\talphaFunc GE128\n\t\tdepthWrite\n\t\trgbGen vertex\n\t}}\n}}\n")


def lost_by_brush(bsp, pattern):
    """{shader: texture of the brush side under its faces} for the shaders whose names match"""
    lump = [bytes(bsp.lump(i)) for i in range(14)]
    names = [n for n, _, _ in bsp.shaders()]
    planes = list(struct.iter_unpack("<4f", lump[2]))
    brushes, sides = list(struct.iter_unpack("<3i", lump[8])), list(struct.iter_unpack("<2i", lump[9]))
    votes = {}
    for off in range(0, len(lump[13]), 104):
        s = struct.unpack_from("<12i", lump[13], off)
        name = names[s[0]]
        if not re.search(pattern, name.lower()) or s[4] == 0:
            continue
        normal = struct.unpack_from("<3f", lump[13], off + 84)
        verts = [struct.unpack_from("<3f", lump[10], 44 * (s[3] + k)) for k in range(s[4])]
        c = [sum(v[k] for v in verts) / len(verts) for k in range(3)]
        for first, count, _ in brushes:
            ps = [(planes[p], t) for p, t in sides[first:first + count]]
            dist = [sum(a * b for a, b in zip(p, c)) - p[3] for p, _ in ps]
            if max(dist, default=9) < 1.5:
                for (p, t), d in zip(ps, dist):
                    if abs(d) < .6 and sum(a * b for a, b in zip(p, normal)) > .98:
                        votes.setdefault(name.lower(), {}).setdefault(names[t], 0)
                        votes[name.lower()][names[t]] += 1
    return {k: max(v, key=v.get) for k, v in votes.items()}


def info_file(name, texts):
    """the text of maps/<map>.cfg from the pk3's info files"""
    found = {}
    for t in texts:
        for block in re.findall(r"\{(.*?)\}", t, re.S):
            d = dict(re.findall(r'^\s*(\w+)\s+"([^"\r\n]*)"?', block, re.M))
            if d.get("map", "").lower() == name:
                found = d
    if name in INFO:
        longname, author, lines = INFO[name]
        found = {"longname": longname, "author": author}
        found.update({f"desc_line{i + 1}": s for i, s in enumerate(lines)})
    if not found.get("longname"):
        sys.exit(f"{name}: no map info (INFO)")
    found["map"] = name
    keys = ["map", "author", "longname"] + [f"desc_line{i}" for i in range(1, 7)]
    return "{\n" + "".join(f'\t{k}\t"{found[k].strip()}"\n' for k in keys if found.get(k, "").strip()) + "}\n"


def mbspc(name, bsp_data, tex):
    """a bot file for the bsp data"""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / f"{name}.bsp").write_bytes(ladder_aas.real_flags(bsp_data, tex))
        with open(tmp / "log", "w") as log:
            subprocess.run([ladder_aas.MBSPC, "-optimize", "-forcesidesvisible", "-threads", "2", "-output", ".",
                            "-bsp2aas", f"{name}.bsp"], stdout=log, stderr=subprocess.STDOUT, cwd=tmp)
        if not (tmp / f"{name}.aas").exists():
            sys.exit(f"{name}: mbspc failed\n{(tmp / 'log').read_text(errors='replace')[-600:]}")
        return (tmp / f"{name}.aas").read_bytes()


def bot_file(out, name):
    """build maps/<name>.aas for the bsp in the package; returns ladder_aas's counts and lines to
    print. In a br_ map the way to the money and the escapes is opened first (br_aas.py)."""
    bsp, tex, log = out / f"maps/{name}.bsp", out / f"maps/{name}.tex", []
    bsp_data = bsp.read_bytes()
    if name.startswith("br_"):
        route, log = br_aas.route_points(mbspc(name, br_aas.open_all(bsp_data), tex), bsp_data)
        bsp_data, opened = br_aas.open_br_botclips(bsp_data, (), route)
        log += [f"{shader} brush {b} {lo}-{hi} taken out" for b, lo, hi, shader in opened]
        bsp.write_bytes(bsp_data)
    data = bytearray(mbspc(name, bsp_data, tex))
    # it was built from a copy with other flags: put in the checksum of the real bsp
    crc = bytearray(struct.pack("<I", checksum(bsp_data)))
    if struct.unpack_from("<i", data, 4)[0] == 5:
        crc = bytearray(b ^ (i * 119 & 0xff) for i, b in enumerate(crc))
    data[8:12] = crc
    (out / f"maps/{name}.aas").write_bytes(data)
    return ladder_aas.aas_counts(bytes(data)), log


def bot_nodes(bsp):
    """the node file (.ai) for a map without one: the points bots walk between while no item draws them (on
    dm_julibartigo, which has no items, they stood where they came in). The start points, items and money,
    each at least 300 units from the others; the game leaves out those a bot can't reach."""
    points = []
    for ent in re.findall(r"\{([^}]*)\}", bsp.entities()):
        e = dict(re.findall(r'"([^"]+)"\s+"([^"]*)"', ent))
        kind = e.get("classname", "").lower()
        if "origin" in e and kind.startswith(("info_player_", "team_ctf_", "item_", "weapon_", "ammo_", "pickup_")) \
                and "intermission" not in kind:
            p = tuple(map(float, e["origin"].split()[:3]))
            if all(math.dist(p, q) >= 300 for q in points):
                points.append(p)
    return b"AI-NODES\0" + b"".join(struct.pack("<3f", *p) for p in points[:100])


def compile_nightfort(src, out):
    name, work = "dm_nightfort", build.REPO / "build/maps/dm_nightfort"
    maps = work / "maps"
    maps.mkdir(parents=True, exist_ok=True)
    (work / "base").mkdir(exist_ok=True)
    mapfile = maps / f"{name}.map"
    shutil.copyfile(src / "dm_NightFort.map", mapfile)
    q3map2 = [build.Q3MAP2, *build.fs(work)]
    build.run([*q3map2, *build.BSP, mapfile], work / "bsp.log")
    build.run([*q3map2, "-vis", "-saveprt", mapfile], work / "vis.log")
    shutil.rmtree(maps / name, ignore_errors=True)
    build.run([*q3map2, *build.LIGHT, mapfile], work / "light.log")
    deluxefix.fix(maps / f"{name}.bsp", maps / name)
    bsp = sgbsp.Bsp.load(maps / f"{name}.bsp")
    tex = sgbsp.fix_shader_flags(bsp, bsp, [], build.colour_of)
    (out / "maps").mkdir(parents=True)
    (out / f"maps/{name}.bsp").write_bytes(bsp.data)
    (out / f"maps/{name}.tex").write_text(tex)
    if (maps / name).is_dir():
        shutil.copytree(maps / name, out / "maps" / name)
        deluxefix.fix(out / f"maps/{name}.bsp", out / "maps" / name, patches=True)
    (out / f"maps/{name}.cfg").write_text(info_file(name, []))
    (out / f"maps/{name}.ai").write_bytes(bot_nodes(bsp))


def own_levelshots(out, maps):
    """pictures taken in the game (fanshots/) for the maps that came without one"""
    notes = []
    for m in maps:
        if any((out / f"levelshots/{m}{e}").exists() for e in IMAGES):
            continue
        if (HERE / f"fanshots/{m}.jpg").exists():
            (out / "levelshots").mkdir(exist_ok=True)
            shutil.copyfile(HERE / f"fanshots/{m}.jpg", out / f"levelshots/{m}.jpg")
        else:
            notes.append(f"no picture for {m}")
    return notes


def convert(short, src, base, donors):
    """write the package without its bot files; returns [notes]"""
    out, notes = OUT / f"sgmap{short}_src.dpkdir", []
    shutil.rmtree(out, ignore_errors=True)
    if short == "nightfort":
        compile_nightfort(src, out)
        return notes + own_levelshots(out, ["dm_nightfort"])
    files, infos, scripts = {}, [], []
    for pk3 in PACKS[short]:
        with zipfile.ZipFile(src / pk3) as z:
            for i in z.infolist():
                n = clean(i.filename)
                if i.is_dir():
                    continue
                if n.endswith(".txt") and re.search("licen[cs]e|readme|install", n):
                    files[f"about/{short}/{Path(n).name}"] = z.read(i)     # the authors' terms
                elif not n.endswith(KEEP):
                    continue
                elif n.endswith(".cfg"):
                    infos.append(z.read(i).decode("latin1"))
                elif n.endswith(".shader"):
                    scripts += shader_blocks(z.read(i).decode("latin1"))
                else:
                    files[n] = z.read(i)
    # MachoBastard's "Weapon Mode": the same map with weapons lying around, no money for the shop
    files = {n: d for n, d in files.items() if not re.match(r"(maps|levelshots)/[^/]+-w[./]", n)}
    maps = sorted(n[5:-4] for n in files if n.startswith("maps/") and n.endswith(".bsp"))
    files = {n: d for n, d in files.items() if not re.match(r"maps/[^/]+\.(tex|ai)$", n) or n[5:].rsplit(".", 1)[0] in maps}
    dropped = [k for k, _ in scripts if k in base.shaders]
    if dropped:
        notes.append(f"left out, 1.1 has them: {', '.join(dropped)}")
    shaders = {}
    for k, body in scripts:
        if k not in base.shaders:
            shaders.setdefault(k, body)
    lost = {k: stand_in(k, *v) for k, v in LOST.get(short, {}).items()}
    own = {stem(n) for n in files if n.endswith(IMAGES)}

    def borrow(ref):
        """an image or shader that only another pk3 has: copy it in"""
        ref = stem(ref)
        for donor in donors:
            d = donor["shaders"].get(ref)
            img = donor["images"].get(ref)
            if d is None and img is None:
                continue
            if img is not None and ref not in own:
                files[img[0]] = img[1]
                own.add(ref)
            if d is not None and ref not in shaders:
                shaders[ref] = d
                for r in re.findall(r"^\s*(?:map|clampmap)\s+([^\s$*]\S*)", d, re.M | re.I):
                    if stem(r) not in own and stem(r) not in base.images:
                        borrow(r)
            notes.append(f"{ref} copied from {donor['name']}")
            return True
        return False

    def actual(ref):
        """a shader's or image's name as the file has it (Daemon tells capitals apart)"""
        s = stem(ref)
        if s in own or s in shaders or s in lost:
            return s
        return base.shaders.get(s) or base.images.get(s)

    for m in maps:
        bsp = Bsp(files[f"maps/{m}.bsp"])
        if short in TRACED:
            for k, t in lost_by_brush(bsp, TRACED[short]).items():
                lost[k] = stand_in(k, "lit", actual(t) or t)
        used = {struct.unpack_from("<i", bsp.lump(sgbsp.SURFACES), o)[0] for o in range(0, bsp.lumps[sgbsp.SURFACES][1], 104)}
        for k, (name, _, _) in enumerate(bsp.shaders()):
            s = stem(name)
            if not actual(name) and k in used and s != "noshader" and not s.startswith("textures/common/"):
                if not borrow(name):
                    notes.append(f"MISSING {m}: {name}")
            bsp.set_name(k, actual(name) or s)
        text = bytes(bsp.lump(0)).rstrip(b"\0").decode("latin1")

        def value(match):
            key, v = match.group(1), match.group(2)
            if key.lower() in ("noise", "model", "model2", "music") and re.search(r"[/\\]", v):
                n = clean(v)
                n = SOUNDS.get(n, n)
                if key == "noise" and not n.endswith((".wav", ".ogg")):
                    n += ".wav"
                if n in files:
                    v = n
                elif n in base.files:
                    v = base.files[n]
                elif not n.startswith("models/"):
                    notes.append(f"MISSING {m}: {key} {v}")
            elif key == "message" and m in MESSAGES and "Test Map" in v:
                v = MESSAGES[m]
            return f'"{key}" "{v}"'
        new = re.sub(r'"([^"\n]*)"[ \t]+"([^"\n]*)"', value, text)
        if new != text:
            bsp.set_entities(new)
        # caulk and clip of some maps hold the flags themselves, not the number of their .tex line
        n_tex = int(files[f"maps/{m}.tex"].split()[1])
        for k, (_, line, _) in enumerate(bsp.shaders()):
            if not 0 <= line < n_tex:
                bsp.set_shader_flags(k, k if k < n_tex else 0)
        files[f"maps/{m}.bsp"] = bytes(bsp.data)
        if f"maps/{m}.ai" not in files:
            files[f"maps/{m}.ai"] = bot_nodes(bsp)
        files[f"maps/{m}.cfg"] = info_file(m, infos).encode("latin1")
    # the authors' libraries define far more than a map uses: keep what a bsp, a model or an entity names
    seen = b"\0".join(d for n, d in files.items() if n.endswith((".bsp", ".md3", ".skin"))).lower().replace(b"\\", b"/")
    shaders = {k: v for k, v in shaders.items() if stem(k).encode("latin1") in seen}
    for k in list(shaders):     # images of the pack's own shaders
        def image(match):
            ref = match.group(2)
            if ref.startswith(("$", "*")):
                return match.group()
            if stem(ref) not in own and stem(ref) not in base.images:
                borrow(ref)
            s = stem(ref)
            return match.group(1) + (s if s in own else base.images.get(s, ref))
        shaders[k] = re.sub(r"(?im)^(\s*(?:map|clampmap)\s+)(\S+)", image, shaders[k])
        head = shaders[k].split(None, 1)[0]
        shaders[k] = k + shaders[k][len(head):]
    # a shader whose image no pk3 has: only its stand-in
    shaders = {k: v for k, v in shaders.items() if k not in lost}
    if shaders or lost:
        files[f"scripts/fan_{short}.shader"] = "\n".join([*shaders.values(), *lost.values()]).encode("latin1")
    for n, d in files.items():
        p = out / n
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(d)
    return notes + own_levelshots(out, maps)


def load_donors(src):
    out = []
    for p in sorted(src.glob("*.pk3")):
        with zipfile.ZipFile(p) as z:
            d = {"name": p.name, "images": {}, "shaders": {}}
            for i in z.infolist():
                n = clean(i.filename)
                if n.endswith(IMAGES):
                    d["images"].setdefault(stem(n), (n, z.read(i)))
                elif n.endswith(".shader"):
                    for k, body in shader_blocks(z.read(i).decode("latin1")):
                        d["shaders"].setdefault(k, body)
            out.append(d)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", type=Path, default=Path(os.environ.get("FANMAPS", Path.home() / "tmp/sgmaps/fanpack")))
    ap.add_argument("--no-aas", action="store_true")
    ap.add_argument("--list", action="store_true", help="only print the package names")
    ap.add_argument("names", nargs="*")
    a = ap.parse_args()
    if a.list:
        print(*(f"sgmap{n}" for n in PACKS))
        return
    unknown = set(a.names) - set(PACKS)
    if unknown:
        sys.exit(f"not in PACKS: {', '.join(sorted(unknown))}")
    names = a.names or list(PACKS)
    base, donors, todo = Base(), load_donors(a.src), []
    for short in names:
        notes = convert(short, a.src, base, donors)
        maps = sorted(p.stem for p in (OUT / f"sgmap{short}_src.dpkdir/maps").glob("*.bsp"))
        todo += [(short, m) for m in maps]
        print(f"{short:16} {' '.join(maps)}")
        for n in dict.fromkeys(notes):
            print(f"                 {n}")
    if a.no_aas:
        return
    with ThreadPoolExecutor(int(os.environ.get("JOBS", 12))) as ex:
        res = ex.map(lambda t: bot_file(OUT / f"sgmap{t[0]}_src.dpkdir", t[1]), todo)
        for (_, m), ((areas, ladder, links), log) in zip(todo, res):
            print(f"{m:20} bot file: {areas:6} areas, {ladder:4} ladder areas, {links:4} ladder links")
            print("".join(f"                 {n}\n" for n in log), end="")


if __name__ == "__main__":
    main()
