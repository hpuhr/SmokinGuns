#!/usr/bin/env python3
"""The original Smokin' Guns 1.1 with the fan maps, for Windows and Linux:
    tools/bundle/make-bundle-11.py 1.1_FOLDER

1.1_FOLDER is a 1.1 install with smokinguns.exe. The game's own files stay as they are. The maps of
tools/maps/fanmaps.py go into one more file, smokinguns/fan_maps.pk3, with everything repaired there; one
file, because a pure server sends its players the names of all of them. Different from the Daemon packages:

  map info    in few files instead of one per map: 1.1's menu reads 1024 bytes of file names, then stops
  NightFort   compiled with its light in the bsp: 1.1 has no lightmaps from files without shaders

Result: build/bundle/smokinguns-1.1-fanmaps/ and .zip
"""
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "tools/maps"))
import build  # noqa: E402
import fanmaps  # noqa: E402

NAME = "smokinguns-1.1-fanmaps"
OUT = REPO / "build/bundle" / NAME
GAME = ["smokinguns.exe", "smokinguns_dedicated.exe", "smokinguns.i386", "smokinguns_dedicated.i386", "SDL.dll",
        "libcurl-4.dll", "openal32.dll", "sg_48.png", "README", "COPYING.txt", "LICENSE.txt", "id-readme.txt",
        "baseq3/pak0.pk3", "baseq3/pak0.README", "smokinguns/sg_pak0.pk3", "smokinguns/included_fanpak0.pk3",
        "smokinguns/pak0.README"]
# big maps need more memory than 1.1 asks for; full textures; the start files set the resolution
SETTINGS = {"com_hunkMegs": "512", "com_zoneMegs": "64", "r_mode": "-1", "r_picmip": "0", "r_roundImagesDown": "0",
            "r_textureMode": "GL_LINEAR_MIPMAP_LINEAR"}
INFO_BYTES = 7000       # 1.1 reads less than 8192 of a file


def nightfort():
    """NightFort's bsp with lightmaps of 128 x 128 inside"""
    work = REPO / "build/maps/dm_nightfort11"
    (work / "maps").mkdir(parents=True, exist_ok=True)
    (work / "base").mkdir(exist_ok=True)
    mapfile = work / "maps/dm_nightfort.map"
    shutil.copyfile(Path.home() / "tmp/sgmaps/fanpack/dm_NightFort.map", mapfile)
    q3map2 = [build.Q3MAP2, *build.fs(work)]
    build.run([*q3map2, *build.BSP, mapfile], work / "bsp.log")
    build.run([*q3map2, "-vis", mapfile], work / "vis.log")
    build.run([*q3map2, "-light", "-fast", "-dirty", "-dirtscale", "0.8", "-patchshadows", "-samples", "3", "-bounce",
               "4", "-filter", mapfile], work / "light.log")
    return (work / "maps/dm_nightfort.bsp").read_bytes()


def fan_maps(pk3):
    infos, done = [], set()
    with zipfile.ZipFile(pk3, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for short in fanmaps.PACKS:
            folder = fanmaps.OUT / f"sgmap{short}_src.dpkdir"
            for f in sorted(p for p in folder.rglob("*") if p.is_file()):
                n = f.relative_to(folder).as_posix()
                if n.startswith("maps/") and n.endswith(".cfg"):
                    infos.append(f.read_text("latin1").strip() + "\n")
                elif n.startswith("maps/dm_nightfort/") or n == "maps/dm_nightfort.aas" or n in done:
                    continue
                elif n == "maps/dm_nightfort.bsp":
                    data = nightfort()
                    z.writestr(n, data)
                else:
                    z.write(f, n)
                done.add(n)
        # the bot file belongs to one bsp: made again for this one
        tex = fanmaps.OUT / "sgmapnightfort_src.dpkdir/maps/dm_nightfort.tex"
        aas = bytearray(fanmaps.mbspc("dm_nightfort", data, tex))
        crc = bytearray(fanmaps.struct.pack("<I", fanmaps.checksum(data)))
        if aas[4] == 5:
            crc = bytearray(b ^ (i * 119 & 0xff) for i, b in enumerate(crc))
        aas[8:12] = crc
        z.writestr("maps/dm_nightfort.aas", bytes(aas))
        part, k = "", 1
        for info in [*infos, None]:
            if info is None or len(part) + len(info) > INFO_BYTES:
                z.writestr(f"maps/fan_maps_{k}.cfg", part.encode("latin1"))
                part, k = "", k + 1
            part += info or ""
    return len(infos)


def main():
    src = Path(sys.argv[1])
    shutil.rmtree(OUT, ignore_errors=True)
    for n in GAME + [f"smokinguns/{p.name}" for p in (src / "smokinguns").glob("*.cfg") if p.name != "q3config.cfg"]:
        (OUT / n).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / n, OUT / n)
    cfg = OUT / "smokinguns/default.cfg"
    text = cfg.read_text("latin1")
    text = re.sub(r'^seta (logfile|r_displayrefresh) .*\n?', "", text, flags=re.M)
    for k, v in SETTINGS.items():
        text, n = re.subn(rf'^seta {k} ".*?"', f'seta {k} "{v}"', text, flags=re.M)
        assert n, k
    cfg.write_text(text, "latin1")
    print(fan_maps(OUT / "smokinguns/fan_maps.pk3"), "maps")
    for n in ("smokinguns11.bat", "smokinguns11.sh"):
        shutil.copy2(HERE / n, OUT / n.replace("11", ""))
    bat = OUT / "smokinguns.bat"
    bat.write_bytes(bat.read_bytes().replace(b"\n", b"\r\n"))
    for n in ("smokinguns.sh", "smokinguns.i386", "smokinguns_dedicated.i386"):
        (OUT / n).chmod(0o755)
    archive = OUT.with_name(NAME + ".zip")
    archive.unlink(missing_ok=True)
    subprocess.run(["zip", "-q", "-r", "-X", "-6", "-n", ".pk3", archive.name, NAME], cwd=OUT.parent, check=True)
    print(archive, archive.stat().st_size >> 20, "MB")


if __name__ == "__main__":
    main()
