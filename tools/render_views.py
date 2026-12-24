#!/usr/bin/env python3
"""Render camera views of a map headless, for debugging: issue reports, before/after comparisons.

    tools/render_views.py [options] VIEW...

A VIEW is an issue report (issues/issue-<stamp>.zip, or an extracted issue.json), which brings its
map, camera and field of view, or a camera "x y z pitch yaw" (then --map is needed).

    --out DIR        where the pictures go (default: views/)
    --size WxH       picture size (default 1920x1080; an issue report's aspect ratio is kept)
    --paks hd|orig|both
                     hd: with the HD packages of build/hdpkg, as run-sgpx.sh client loads them;
                     orig: only the textures of 1.1; both: each view twice and a side-by-side
                     picture (needs Pillow) (default hd)
    --hud            draw the HUD and the weapon (default: off)
    --map MAP        map of the camera views
    --load SECONDS   time the map gets to load (default 25)
    --set NAME VALUE set a cvar at startup, such as r_reliefMapping 1 (may be repeated)
    --add DPKDIR     load one more package, such as a relit map in .../smokinguns/sgrelit_src.dpkdir,
                     after the others (may be repeated)
    --cmd COMMAND    run a console command once the map has loaded, before the first view, such as
                     "give all" (may be repeated; each gets 10 frames)
    --player         put the player at the place of each view and look at them from behind, such as
                     to see their shadow; only the yaw of the angles counts

The client runs on a virtual screen (Xvfb) without sound, from build/sgpx, with the native cgame,
whose cg_flyView debug camera places the view; devmap gives the cheats it needs. The game runs once
per map and package set. cg_flyView moves only the camera: the player stays at the spawn point, and
the server sends the entities in the PVS of the player, so the doors, breakables and other movers
near the camera would be missing. sv_novis 1 makes the server send all entities.
"""
import argparse, json, os, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BUILD = REPO / "build/sgpx"
HD = REPO / "build/hdpkg"


def load_view(arg, default_map):
    """(label, map, "x y z pitch yaw", fov or None, aspect or None)"""
    p = Path(arg)
    if p.suffix == ".zip" or p.name.endswith(".json"):
        if p.suffix == ".zip":
            with zipfile.ZipFile(p) as z:
                j = json.loads(z.read("issue.json"))
        else:
            j = json.loads(p.read_text())
        st = j["state"]
        if "camera" not in st:
            sys.exit(f"{arg}: the report has no camera (it was made in a menu)")
        o, a = st["camera"]["origin"], st["camera"]["angles"]
        v = st.get("video", {})
        aspect = v["width"] / v["height"] if v.get("height") else None
        fov = st.get("cvars", {}).get("cg_fov")
        return j["stamp"], st["map"], f"{o[0]} {o[1]} {o[2]} {a[0]} {a[1]}", fov, aspect
    parts = arg.split()
    if len(parts) != 5:
        sys.exit(f"{arg}: not an issue report and not \"x y z pitch yaw\"")
    if not default_map:
        sys.exit("camera views need --map")
    return "_".join(parts).replace("-", "m").replace(".", "p"), default_map, arg, None, None


def hd_paks():
    return sorted("smokinguns/" + d.name[: -len("_src.dpkdir")] for d in (HD / "smokinguns").glob("*_src.dpkdir"))


def run(map_, views, size, paks, hud, load, out, tag, cvars=(), added=(), cmds=(), player=False):
    """one client run: all views of one map with one package set; returns the picture files"""
    w, h = size
    home = Path(tempfile.mkdtemp(prefix="sgviews-"))
    (home / "config").mkdir()
    lines, f, names = [], 1, []
    for c in cmds:
        lines.append(f"delay {f}f {c}")
        f += 10
    for label, _, cam, fov, _ in views:
        if fov:
            lines.append(f"delay {f}f set cg_fov {fov}")
        if player:
            x, y, z, _, yaw = cam.split()
            lines.append(f"delay {f}f setviewpos {x} {y} {z} {yaw}")
            f += 20  # the player drops to the ground
        else:
            lines.append(f'delay {f}f set cg_flyView "{cam}"')
        f += 20  # frames for the textures and lighting of a new view
        name = f"{label}_{tag}"
        lines.append(f"delay {f}f screenshotPNG {name}")
        names.append(name)
        f += 5
    lines.append(f"delay {f + 10}f quit")
    (home / "config/views.cfg").write_text("\n".join(lines) + "\n")

    xvfb = subprocess.Popen(["Xvfb", "-displayfd", "1", "-screen", "0", f"{w}x{h}x24", "-nolisten", "tcp"],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    display = xvfb.stdout.readline().decode().strip()
    env = dict(os.environ)
    env.pop("WAYLAND_DISPLAY", None)
    env.update(DISPLAY=":" + display, SDL_VIDEO_DRIVER="x11", SDL_AUDIO_DRIVER="dummy", ALSOFT_DRIVERS="null")
    args = [str(BUILD / "daemon"), "-homepath", str(home)]
    if paks:
        args += ["-pakpath", str(HD)]
    for d in added:
        args += ["-pakpath", str(Path(d).resolve().parent.parent)]
    extra = list(paks) + [f"{Path(d).resolve().parent.name}/{Path(d).name[: -len('_src.dpkdir')]}" for d in added]
    if extra:
        args += ["-set", "fs_extrapaks", " ".join(extra)]
    args += ["-set", "server.private", "1", "-set", "fs_legacypaks", "1", "-set", "fs_basepak", "smokinguns/sgpx",
             "-set", "vm.cgame.type", "3", "-set", "vm.sgame.type", "3", "-set", "bot_minplayers", "0",
             "-set", "sv_novis", "1",
             "-set", "r_fullscreen", "0", "-set", "r_mode", "-1", "-set", "r_customwidth", str(w),
             "-set", "r_customheight", str(h), "-set", "cg_draw2D", "1" if hud else "0",
             "-set", "cg_drawGun", "1" if hud else "0", "-set", "con_notifytime", "-1",
             *(x for nv in cvars for x in ("-set", *nv)),
             "+devmap", map_, "+delay", f"{load}s", "exec", "views.cfg"]
    with open(out / f"client_{map_}_{tag}.log", "w") as log:
        proc = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env)
        try:
            # the virtual screen renders in software: a view's 25 frames take longer the bigger the picture
            proc.wait(load + 60 + len(views) * (2 + 4 * w * h / 1e6))
        except subprocess.TimeoutExpired:
            proc.kill(); proc.wait()
    xvfb.terminate(); xvfb.wait()
    files = []
    for name in names:
        src = home / "screenshots" / f"unvanquished-{name}.png"
        if src.exists():
            dst = out / f"{name}.png"
            shutil.move(src, dst); files.append(dst)
        else:
            print(f"missing: {name} (see {out}/client_{map_}_{tag}.log)", file=sys.stderr)
    shutil.rmtree(home, ignore_errors=True)
    return files


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("views", nargs="+")
    ap.add_argument("--out", default="views")
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--paks", choices=["hd", "orig", "both"], default="hd")
    ap.add_argument("--hud", action="store_true")
    ap.add_argument("--map")
    ap.add_argument("--load", type=int, default=25)
    ap.add_argument("--set", nargs=2, action="append", default=[], metavar=("NAME", "VALUE"))
    ap.add_argument("--add", action="append", default=[], metavar="DPKDIR")
    ap.add_argument("--cmd", action="append", default=[], metavar="COMMAND")
    ap.add_argument("--player", action="store_true")
    a = ap.parse_args()
    if a.player:
        a.cmd += ["set cg_thirdPerson 1", "set cg_thirdPersonRange 160", "set cg_thirdPersonAngle 25"]
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    w, h = (int(v) for v in a.size.split("x"))
    views = [load_view(v, a.map) for v in a.views]
    aspect = next((v[4] for v in views if v[4]), None)
    if aspect and "--size" not in sys.argv:  # an issue report's aspect ratio at the default height
        w = int(round(h * aspect / 2)) * 2
    subprocess.run([str(REPO / "run-sgpx.sh"), "links"], check=True)
    sets = {"hd": [("hd", hd_paks())], "orig": [("orig", [])], "both": [("orig", []), ("hd", hd_paks())]}[a.paks]
    for map_ in dict.fromkeys(v[1] for v in views):
        mv = [v for v in views if v[1] == map_]
        done = {tag: run(map_, mv, (w, h), paks, a.hud, a.load, out, tag, a.set, a.add, a.cmd, a.player) for tag, paks in sets}
        if a.paks == "both":
            try:
                from PIL import Image
            except ImportError:
                print("no Pillow: no side-by-side pictures", file=sys.stderr); continue
            for label, *_ in mv:
                pa, pb = out / f"{label}_orig.png", out / f"{label}_hd.png"
                if pa.exists() and pb.exists():
                    A, B = Image.open(pa), Image.open(pb)
                    c = Image.new("RGB", (A.width + B.width + 8, A.height), "white")
                    c.paste(A, (0, 0)); c.paste(B, (A.width + 8, 0))
                    c.save(out / f"{label}_both.jpg", quality=90)
    print(f"pictures in {out}")


if __name__ == "__main__":
    main()
