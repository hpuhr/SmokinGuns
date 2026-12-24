#!/usr/bin/env python3
"""Measure the frame rate of the graphics presets of the System menu on the screen of this computer.

    tools/bench/fpsbench.py [options] BUNDLE

BUNDLE is an unpacked bundle of tools/bundle/make-bundle.sh. Every preset starts the game once per
map, hosted in the client with bots as from the menu, and looks from fixed camera spots (spawn points
of the map, far from each other) for a few seconds each. The values of the presets come from the
table in code/ui/ui_main.cpp, so this measures what the menu sets.

    --presets LIST   of high,medium,low (default: all)
    --maps LIST      default: br_comanchecanyon,du_highnoon,dm_station,dm_fort
    --set NAME VALUE another value than the preset's, or one more cvar (may be repeated)
    --tag TAG        name of the run, for its folder (default: run)
    --out DIR        where runs go (default: ~/sgbench)
    --bots N         default 8
    --seconds S      per camera spot (default 3)
    --fire           at the last spot, burn 8 molotovs and measure again
    --shots          a screenshot at every spot, after its measurement
    --ui FILE        the source with the preset table (default: this repository's)

Prints for every spot: average frames per second, the 1% low (the frame rate of the slowest
hundredth of the frames) and the load of the graphics card. Needs X11, an NVIDIA card and gcc.
Nothing else should run on the computer.
"""
import argparse, json, os, re, shutil, struct, subprocess, sys, time, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRESETS = ["high", "medium", "low"]
RENAMED = {"r_inGameVideo": "r_video_enabled"}   # UI_DaemonCvarName


def preset_table(source):
	block = re.search(r"\} presets\[\] = \{(.*?)\n\t\t\};", Path(source).read_text(), re.S).group(1)
	table = {}
	for name, values in re.findall(r'\{ "([^"]+)", \{([^}]*)\} \}', block):
		table[RENAMED.get(name, name)] = re.findall(r'"([^"]*)"', values)
	return table


def camera_spots(bundle, map_, count=4):
	"""spawn points of the map, as far from each other as possible: "x y z pitch yaw" """
	for pak in sorted((bundle / "hd/smokinguns").glob("sgmap*.dpk")):
		with zipfile.ZipFile(pak) as z:
			if f"maps/{map_}.bsp" in z.namelist():
				data = z.read(f"maps/{map_}.bsp")
				break
	else:
		sys.exit(f"no HD package has the map {map_}")
	start, length = struct.unpack_from("<ii", data, 8)
	spots = []
	for entity in re.findall(r"\{(.*?)\}", data[start:start + length].decode("latin1"), re.S):
		keys = dict(re.findall(r'"([^"]*)"\s+"([^"]*)"', entity))
		if keys.get("classname", "").startswith(("info_player_deathmatch", "info_player_start", "team_CTF_")) and "origin" in keys:
			x, y, z = map(float, keys["origin"].split())
			spots.append((x, y, z + 40, 0, float(keys.get("angle", 0))))
	spots = sorted(set(spots))
	chosen = [spots.pop(0)]
	while spots and len(chosen) < count:
		far = max(spots, key=lambda s: min(sum((a - b) ** 2 for a, b in zip(s[:3], c[:3])) for c in chosen))
		chosen.append(far)
		spots.remove(far)
	return [" ".join(f"{v:g}" for v in s) for s in chosen]


class Game:
	def __init__(self, bundle, run, cvars, map_, shim):
		self.run = run
		shutil.rmtree(run, ignore_errors=True)
		(run / "home").mkdir(parents=True)
		self.bundle, self.times = bundle, run / "frames.txt"
		env = dict(os.environ, SDL_VIDEO_DRIVER="x11", ALSOFT_DRIVERS="null", SDL_AUDIO_DRIVER="dummy",
			SWAPLOG=str(self.times), LD_PRELOAD=str(shim))
		env.setdefault("DISPLAY", ":0")
		env.setdefault("XAUTHORITY", f"/run/user/{os.getuid()}/gdm/Xauthority")
		self.env = env
		paks = " ".join("smokinguns/" + p.stem.rsplit("_", 1)[0] for p in sorted((bundle / "hd/smokinguns").glob("*.dpk")))
		self.base = [str(bundle / "daemon"), "-libpath", str(bundle), "-homepath", str(run / "home")]
		args = self.base + ["-pakpath", str(bundle / "hd"), "-set", "fs_extrapaks", paks,
			"-set", "fs_legacypaks", "1", "-set", "fs_basepak", "smokinguns/sgpx", "-set", "server.private", "1"]
		for name, value in cvars.items():
			args += ["-set", name, value]
		self.log = open(run / "log.txt", "w")
		self.proc = subprocess.Popen(args + ["+devmap", map_], env=env, cwd=bundle, stdin=subprocess.DEVNULL,
			stdout=self.log, stderr=subprocess.STDOUT)

	def text(self):
		return (self.run / "log.txt").read_text(errors="replace")

	def wait(self, pattern, timeout=120):
		end = time.monotonic() + timeout
		while time.monotonic() < end:
			if re.search(pattern, self.text()):
				return
			if self.proc.poll() is not None:
				raise SystemExit(f"the game ended with {self.proc.returncode}: see {self.run}/log.txt")
			time.sleep(0.2)
		raise SystemExit(f"nothing like {pattern!r} in {self.run}/log.txt")

	def settle(self, quiet=3, timeout=45):
		"""wait until the map runs: its loading screen draws a frame per weapon, some tenths of a second each"""
		end = time.monotonic() + timeout
		while time.monotonic() < end:
			time.sleep(0.5)
			t = [float(line) for line in self.times.read_text().split("\n")[-10000:-1]]
			stalls = [b for a, b in zip(t, t[1:]) if b - a > 0.05]
			if t and t[-1] - (stalls[-1] if stalls else t[0]) > quiet:
				return
		print(f"{self.run.name}: still stalls after {timeout} s", flush=True)

	def cmd(self, *command):
		"""console command, through the engine's single-instance socket"""
		env = {k: v for k, v in self.env.items() if k not in ("LD_PRELOAD", "SWAPLOG")}
		subprocess.run(self.base + ["-forward-only", "+" + command[0], *command[1:]], env=env, cwd=self.bundle, timeout=20,
			stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

	def quit(self):
		self.cmd("quit")
		try:
			self.proc.wait(15)
		except subprocess.TimeoutExpired:
			self.proc.kill()
			self.proc.wait()
		self.log.close()


def others(own=()):
	"""programs other than the desktop and the game that use the graphics card"""
	out = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,name", "--format=csv,noheader"], capture_output=True, text=True).stdout
	out += "\n".join(re.findall(r"^\|\s+\d+\s+\S+\s+\S+\s+(\d+\s+\S+\s+\S+)", subprocess.run(["nvidia-smi"], capture_output=True, text=True).stdout, re.M))
	return sorted({line for line in out.splitlines() if line.strip() and not re.search(r"Xorg|gnome-shell|Xwayland|gnome-system-monitor", line)
		and not any(str(pid) in line.split() for pid in own)})


def gpu():
	return subprocess.Popen(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used", "--format=csv,noheader,nounits", "-lms", "250"],
		stdout=subprocess.PIPE, text=True)


def main():
	p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
	p.add_argument("bundle", type=Path)
	p.add_argument("--presets", default=",".join(PRESETS))
	p.add_argument("--maps", default="br_comanchecanyon,du_highnoon,dm_station,dm_fort")
	p.add_argument("--set", nargs=2, action="append", default=[], metavar=("NAME", "VALUE"))
	p.add_argument("--tag", default="run")
	p.add_argument("--out", type=Path, default=Path.home() / "sgbench")
	p.add_argument("--bots", type=int, default=8)
	p.add_argument("--seconds", type=float, default=3)
	p.add_argument("--fire", action="store_true")
	p.add_argument("--shots", action="store_true")
	p.add_argument("--ui", type=Path, default=HERE.parents[1] / "code/ui/ui_main.cpp")
	a = p.parse_args()
	bundle = a.bundle.resolve()
	table = preset_table(a.ui)
	a.out.mkdir(parents=True, exist_ok=True)
	shim = a.out / "swaplog.so"
	subprocess.run(["gcc", "-shared", "-fPIC", "-O2", "-o", shim, HERE / "swaplog.c", "-ldl"], check=True)
	results = []
	for map_ in a.maps.split(","):
		spots = camera_spots(bundle, map_)
		for preset in a.presets.split(","):
			cvars = {name: values[PRESETS.index(preset)] for name, values in table.items()}
			cvars.update({"r_fullscreen": "1", "r_mode": "-2", "r_swapInterval": "0", "common.framerate.max": "-1",
				"common.framerate.maxUnfocused": "-1", "cg_drawFPS": "0", "bot_minplayers": str(a.bots), "sv_novis": "1"})
			cvars.update(dict(a.set))
			if others():
				sys.exit(f"other programs use the graphics card: {others()}")
			game = Game(bundle, a.out / a.tag / f"{map_}-{preset}", cvars, map_, shim)
			windows = []
			try:
				# the cgame loads once for the menu and once more for the map
				game.wait(r"(?s)Loaded sgame VM.*Loaded cgame VM", 60)
				game.settle()
				def measure(name):
					time.sleep(0.7)
					load = gpu()
					begin = time.monotonic()
					time.sleep(a.seconds)
					end = time.monotonic()
					load.terminate()
					samples = [tuple(map(int, line.split(","))) for line in load.stdout.read().splitlines() if line.count(",") == 1]
					windows.append((name, begin, end, samples))
				for i, spot in enumerate(spots):
					game.cmd("set", "cg_flyView", spot)
					measure(f"spot{i}")
					if a.shots:
						game.cmd("screenshotPNG", f"spot{i}")
						time.sleep(1)
				if a.fire:
					for i in range(8):
						game.cmd("fxtest", "molotov", "0", str(120 + 50 * i))
					measure("fire")
					if a.shots:
						game.cmd("screenshotPNG", "fire")
						time.sleep(1)
				if others([game.proc.pid]):
					print(f"UNRELIABLE, other programs use the graphics card: {others([game.proc.pid])}", flush=True)
			finally:
				game.quit()
			frames = [float(line) for line in game.times.read_text().split()]
			for name, begin, end, samples in windows:
				inside = [t for t in frames if begin <= t <= end]
				lengths = sorted((b - c for b, c in zip(inside[1:], inside)), reverse=True)
				if not lengths:
					raise SystemExit(f"no frames at {map_} {preset} {name}")
				slow = lengths[:max(1, len(lengths) // 100)]
				r = dict(map=map_, preset=preset, spot=name, fps=len(lengths) / sum(lengths), low=len(slow) / sum(slow),
					gpu=sum(s[0] for s in samples) / max(1, len(samples)), mem=max((s[1] for s in samples), default=0))
				results.append(r)
				print(f"{map_:20} {preset:8} {name:6} {r['fps']:7.0f} fps  1% low {r['low']:6.0f}  gpu {r['gpu']:3.0f}%  {r['mem']} MB", flush=True)
	(a.out / a.tag / "results.json").write_text(json.dumps(results, indent=1))
	print("\npreset    worst spot   average   worst 1% low")
	for preset in a.presets.split(","):
		rows = [r for r in results if r["preset"] == preset]
		print(f"{preset:8} {min(r['fps'] for r in rows):8.0f} {sum(r['fps'] for r in rows) / len(rows):10.0f} {min(r['low'] for r in rows):10.0f}")


if __name__ == "__main__":
	main()
