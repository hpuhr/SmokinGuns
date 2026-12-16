#!/usr/bin/env python3
"""Pack the issue reports that F12 ("reportissue") writes in the game's home folder into ZIP files.

    issue_packer.py HOME OUTDIR [--once]

The game writes HOME/game/issues/<stamp>.json and the screenshots
HOME/screenshots/unvanquished-issue-<stamp>.png and ...-<stamp>-marked.png. For each finished report
this writes OUTDIR/issue-<stamp>.zip with issue.json, screenshot.png, screenshot_marked.png and
daemon.log.txt (the last 1000 lines of HOME/daemon.log), then removes the game's files. A cancelled
report only removes them. Without --once it keeps watching until it is stopped or the process that
started it ends. Packers that run at once, such as one left from an earlier game, take turns on each
report, so only one of them packs it.
"""
import fcntl
import json
import os
import sys
import time
import zipfile
from pathlib import Path

LOG_LINES = 1000


def stable(path: Path) -> bool:
    """The file exists and has not grown for half a second (the screenshot is written completely)."""
    if not path.exists():
        return False
    size = path.stat().st_size
    time.sleep(0.5)
    return path.exists() and path.stat().st_size == size and size > 0


def tail(path: Path, n: int) -> str:
    if not path.exists():
        return ""
    with open(path, "rb") as f:
        lines = f.read().decode("utf-8", "replace").splitlines()
    return "\n".join(lines[-n:]) + "\n"


def pack(home: Path, outdir: Path, report: Path, force: bool) -> None:
    with open(report.parent / ".packing", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if report.exists():
            pack_locked(home, outdir, report, force)


def pack_locked(home: Path, outdir: Path, report: Path, force: bool) -> None:
    try:
        data = json.loads(report.read_text())
    except (OSError, ValueError):
        return  # still being written
    shots = home / "screenshots"
    plain = shots / data["screenshot"]
    marked = shots / data["screenshot_marked"]
    if data.get("cancelled"):
        for p in (plain, marked, report):
            p.unlink(missing_ok=True)
        return
    if not force and not (stable(plain) and stable(marked)):
        return
    outdir.mkdir(parents=True, exist_ok=True)
    out = outdir / f"issue-{data['stamp']}.zip"
    with zipfile.ZipFile(out.with_suffix(".tmp"), "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("issue.json", json.dumps(data, indent=2) + "\n")
        if plain.exists():
            z.write(plain, "screenshot.png")
        if marked.exists():
            z.write(marked, "screenshot_marked.png")
        z.writestr("daemon.log.txt", tail(home / "daemon.log", LOG_LINES))
    out.with_suffix(".tmp").rename(out)
    for p in (plain, marked, report):
        p.unlink(missing_ok=True)
    print(f"issue packed: {out}", flush=True)


def main() -> None:
    home, outdir = Path(sys.argv[1]), Path(sys.argv[2])
    once = "--once" in sys.argv
    starter = os.getppid()
    while once or os.getppid() == starter:
        for report in sorted((home / "game" / "issues").glob("*.json")):
            pack(home, outdir, report, force=once)
        if once:
            return
        time.sleep(1)


if __name__ == "__main__":
    main()
