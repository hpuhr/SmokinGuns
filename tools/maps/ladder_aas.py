#!/usr/bin/env python3
"""Bot files (.aas) with ladders for Smokin' Guns 1.1's maps.

1.1's bot files have no ladders: SG's BSPs hold shader indexes where the surface flags belong, and
mbspc drops ladder contents from Quake 3 maps anyway. So bots never climb, and roofs and lofts reached
by ladder are out of their reach. This writes, per map, a copy of the BSP with the real flags from
maps/<map>.tex, runs an mbspc with mbspc-ladders.patch on it, and puts the .aas into the package
build/hdpkg/smokinguns/sgbots_src.dpkdir, which run-sgpx.sh, the bundle and the balance tests load
over 1.1's files. Maps with a rebuilt BSP of their own in build/hdpkg (dm_fort) are left out: their
build makes their bot file.

  tools/maps/ladder_aas.py [map ...]      (default: every map in sg_pak0.pk3)
Environment: MBSPC_LADDERS (the patched mbspc), SG11 (1.1's data, default /usr/games/smokinguns),
JOBS (maps built at once, default 8).
"""
import collections
import os
import struct
import subprocess
import sys
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sgbsp import Bsp, read_tex  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
HDPKG = REPO / "build/hdpkg/smokinguns"
OUT = HDPKG / "sgbots_src.dpkdir"
MBSPC = Path(os.environ.get("MBSPC_LADDERS", Path.home() / "tools/mbspc-ladders/mbspc"))
PAK = Path(os.environ.get("SG11", "/usr/games/smokinguns")) / "smokinguns/sg_pak0.pk3"
TRAVEL_LADDER, AREA_LADDER = 6, 2


def real_flags(bsp_data, tex_path):
    bsp = Bsp(bsp_data)
    tex = read_tex(tex_path)
    for k, (_, index, _) in enumerate(bsp.shaders()):
        bsp.set_shader_flags(k, tex[index][0] if 0 <= index < len(tex) else index)
    return bytes(bsp.data)


CONTENTS_DONOTENTER, CONTENTS_BOTCLIP = 0x200000, 0x400000


def open_br_botclips(bsp_data, extra=()):
    """Bank robbery needs bots at the money and the escapes, which some maps keep bots out of
    (br_coyotebluff: common/botclip over the money in the cave room north and over the escape in the
    channel south, common/donotenter on the floor by that money). These world brushes get a shader
    of their own without contents, so mbspc leaves them out and the game lets bots through (botclip
    stops bots' movement too, g_active.cpp): botclip that holds an item_money, the middle of a
    trigger_escape or a point of extra (the map's BOT_OPEN: the way to them), donotenter within 48
    units of an item_money. Neither stops players nor is drawn, so for them the map stays the same.
    Returns (data, [(brush, mins, maxs, shader)])."""
    import re
    bsp = Bsp(bsp_data)
    ents = [dict(re.findall(r'"([^"]+)"\s+"([^"]*)"', e)) for e in re.findall(r"\{([^}]*)\}", bsp.entities())]
    d = bsp.data
    lump = lambda i: struct.unpack_from("<ii", d, 8 + 8 * i)
    planes = [struct.unpack_from("<4f", d, lump(2)[0] + 16 * k) for k in range(lump(2)[1] // 16)]
    models = [struct.unpack_from("<6f4i", d, lump(7)[0] + 40 * k) for k in range(lump(7)[1] // 40)]
    brushes = [struct.unpack_from("<3i", d, lump(8)[0] + 12 * k) for k in range(lump(8)[1] // 12)]
    sides = [struct.unpack_from("<2i", d, lump(9)[0] + 8 * k) for k in range(lump(9)[1] // 8)]
    shaders = bsp.shaders()
    money, points = [], [tuple(p) for p in extra]
    for e in ents:
        if e.get("classname") == "item_money" and "origin" in e:
            money.append(tuple(map(float, e["origin"].split())))
        elif e.get("classname") == "trigger_escape" and e.get("model", "").startswith("*"):
            m = models[int(e["model"][1:])]
            points.append(tuple((m[i] + m[i + 3]) / 2 for i in range(3)))
    points += money

    def bounds(b):
        fs, ns, _ = brushes[b]
        lo, hi = [-1e9] * 3, [1e9] * 3
        for k in range(fs, fs + ns):
            p = planes[sides[k][0]]
            for a in range(3):
                if abs(p[a]) == 1 and all(p[j] == 0 for j in range(3) if j != a):
                    if p[a] > 0:
                        hi[a] = min(hi[a], p[3])
                    else:
                        lo[a] = max(lo[a], -p[3])
        return lo, hi

    opened = []
    for b in range(models[0][8], models[0][8] + models[0][9]):
        fs, ns, s = brushes[b]
        c = shaders[s][2]
        if c & CONTENTS_BOTCLIP:
            pl = [planes[sides[k][0]] for k in range(fs, fs + ns)]
            if any(all(q[0] * p[0] + q[1] * p[1] + q[2] * p[2] <= q[3] for q in pl) for p in points):
                opened.append(b)
        elif c & CONTENTS_DONOTENTER:
            lo, hi = bounds(b)
            if any(sum(max(lo[a] - p[a], 0, p[a] - hi[a]) ** 2 for a in range(3)) <= 48 ** 2 for p in money):
                opened.append(b)
    if not opened:
        return bytes(d), []
    # a shader without contents, added at the end of the file: the shader lump moves there
    so, sn = lump(1)
    new = bytearray(d[so:so + sn]) + struct.pack("<64sii", b"textures/common/bot_opened", 0, 0)
    struct.pack_into("<ii", d, 8 + 8 * 1, len(d), len(new))
    d += new
    report = []
    for b in opened:
        report.append((b, *[[round(v) for v in x] for x in bounds(b)], shaders[brushes[b][2]][0]))
        struct.pack_into("<i", d, lump(8)[0] + 12 * b + 8, sn // 72)
    return bytes(d), report


def aas_counts(data):
    """(areas, ladder areas, ladder reachabilities)"""
    hdr = bytearray(data[:12 + 14 * 8])
    if struct.unpack_from("<i", hdr, 4)[0] == 5:        # version 5 headers are xor'ed
        for i in range(8, len(hdr)):
            hdr[i] ^= (i - 8) * 119 & 0xff
    lumps = [struct.unpack_from("<ii", hdr, 12 + 8 * i) for i in range(14)]
    o, n = lumps[8]
    areas = [struct.unpack_from("<i", data, o + 28 * k + 4)[0] for k in range(n // 28)]
    o, n = lumps[9]
    travel = collections.Counter(struct.unpack_from("<i", data, o + 44 * k + 36)[0] & 0xffffff
                                 for k in range(n // 44))
    return len(areas), sum(1 for f in areas if f & AREA_LADDER), travel[TRAVEL_LADDER]


def build(name, pak):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / f"{name}.tex").write_bytes(pak.read(f"maps/{name}.tex"))
        (tmp / f"{name}.bsp").write_bytes(real_flags(pak.read(f"maps/{name}.bsp"), tmp / f"{name}.tex"))
        log = tmp / "mbspc.log"
        with log.open("w") as f:
            subprocess.run([MBSPC, "-optimize", "-forcesidesvisible", "-threads", "2", "-output", tmp,
                            "-bsp2aas", tmp / f"{name}.bsp"], stdout=f, stderr=subprocess.STDOUT, cwd=tmp)
        aas = tmp / f"{name}.aas"
        if not aas.exists():
            return name, None, log.read_text()[-400:]
        data = bytearray(aas.read_bytes())
        # keep 1.1's BSP checksum (bytes 8-11, xor'ed alike in both): the file belongs to 1.1's BSP
        data[8:12] = pak.read(f"maps/{name}.aas")[8:12]
        (OUT / "maps" / f"{name}.aas").write_bytes(data)
        return name, aas_counts(bytes(data)), None


def main():
    if not MBSPC.exists():
        sys.exit(f"no patched mbspc at {MBSPC} (MBSPC_LADDERS): build NetRadiant-custom's tools/mbspc "
                 "with tools/maps/mbspc-ladders.patch")
    pak = zipfile.ZipFile(PAK)
    names = {n.lower(): n for n in pak.namelist()}
    maps = sys.argv[1:] or sorted(n[5:-4] for n in names if n.startswith("maps/") and n.endswith(".bsp"))
    rebuilt = {p.stem for p in HDPKG.glob("sgmap*_src.dpkdir/maps/*.bsp")}
    (OUT / "maps").mkdir(parents=True, exist_ok=True)
    todo = []
    for m in maps:
        if m in rebuilt:
            # its own build makes its bot file; one of 1.1's left here would load over it
            (OUT / "maps" / f"{m}.aas").unlink(missing_ok=True)
            print(f"{m:18} skipped: rebuilt in build/hdpkg")
        elif all(f"maps/{m}.{e}" in names for e in ("bsp", "tex", "aas")):
            todo.append(m)
        else:
            print(f"{m:18} skipped: no bsp, tex and aas in {PAK.name}")

    class Reader:   # zipfile is not thread-safe for reads: one ZipFile per thread
        def read(self, n):
            with zipfile.ZipFile(PAK) as z:
                return z.read(names[n.lower()])

    with ThreadPoolExecutor(int(os.environ.get("JOBS", 8))) as ex:
        for name, counts, err in ex.map(lambda m: build(m, Reader()), todo):
            if counts is None:
                print(f"{name:18} FAILED\n{err}")
                continue
            old = aas_counts(Reader().read(f"maps/{name}.aas"))
            print(f"{name:18} areas {old[0]:6} -> {counts[0]:6}, ladder areas {counts[1]:4}, "
                  f"ladder links {counts[2]:4}")


if __name__ == "__main__":
    main()
