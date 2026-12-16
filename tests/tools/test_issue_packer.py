"""tools/issue_packer.py packs each F12 report into one sound ZIP file, also when two packers run at
once, as when a packer of an earlier game was left running."""
import json, os, subprocess, sys, zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
PACKER = REPO / "tools" / "issue_packer.py"


def report(home: Path, stamp: str) -> None:
    (home / "game" / "issues").mkdir(parents=True, exist_ok=True)
    (home / "screenshots").mkdir(exist_ok=True)
    for name in (f"unvanquished-issue-{stamp}.png", f"unvanquished-issue-{stamp}-marked.png"):
        (home / "screenshots" / name).write_bytes(os.urandom(4 << 20))   # does not compress: slow to pack
    (home / "daemon.log").write_text("log line\n" * 5000)
    (home / "game" / "issues" / f"{stamp}.json").write_text(json.dumps(dict(
        stamp=stamp, cancelled=False, description="test",
        screenshot=f"unvanquished-issue-{stamp}.png", screenshot_marked=f"unvanquished-issue-{stamp}-marked.png")))


def test_two_packers_make_one_sound_zip(tmp_path):
    home, out = tmp_path / "home", tmp_path / "issues"
    for k in range(5):
        stamp = f"20261216-1717{k:02d}"
        report(home, stamp)
        packers = [subprocess.Popen([sys.executable, str(PACKER), str(home), str(out), "--once"]) for _ in range(2)]
        for p in packers:
            assert p.wait(60) == 0
        with zipfile.ZipFile(out / f"issue-{stamp}.zip") as z:
            assert z.testzip() is None
            assert sorted(z.namelist()) == ["daemon.log.txt", "issue.json", "screenshot.png", "screenshot_marked.png"]
            assert json.loads(z.read("issue.json"))["stamp"] == stamp
        assert not list(out.glob("*.tmp"))


def test_packer_stops_when_its_starter_is_gone(tmp_path):
    """A packer that watches while the game runs quits once the script that started it has ended."""
    starter = subprocess.Popen(["sh", "-c", f'"{sys.executable}" "{PACKER}" "{tmp_path}" "{tmp_path}/out" & echo $!; sleep 1'],
                               stdout=subprocess.PIPE, text=True)
    pid = int(starter.stdout.readline())
    starter.wait(10)
    try:
        for _ in range(50):
            if not Path(f"/proc/{pid}").exists() or "Z" in Path(f"/proc/{pid}/stat").read_text().split()[2]:
                break
            subprocess.run(["sleep", "0.1"])
        else:
            raise AssertionError("the packer is still running after its starter ended")
    finally:
        subprocess.run(["kill", str(pid)], stderr=subprocess.DEVNULL)
