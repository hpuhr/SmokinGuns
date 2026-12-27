"""Drive the Smokin' Guns Daemon client headless, for the menu tests.

The client runs in its own Xvfb display, with no sound, and a fresh homepath.
Console commands reach the running client through Daemon's single-instance
socket: a second engine process with the same homepath forwards its
+commands and exits. Mouse clicks go through xdotool, so they take the same
input path as a player's clicks. Server runs a dedicated server on a LAN port,
for the server browser test.
"""

import os
import re
import shutil
import socket
import subprocess
import tempfile
import time
import zipfile

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BUILD = os.path.join(REPO, "build", "sgpx")
SG11 = os.environ.get("SG11", "/usr/games/smokinguns")
SG_PAK = os.path.join(SG11, "smokinguns", "sg_pak0.pk3")
# The port's menus, which replace those of SG_PAK
SGPX_UI = os.path.join(REPO, "pkg", "smokinguns", "sgpx_src.dpkdir", "ui")

# The client scans these UDP ports for LAN servers (PORT_SERVER and NUM_SERVER_PORTS in Daemon).
LAN_PORT, NUM_LAN_PORTS = 27960, 4

# 4:3, so the 640x480 UI fills the screen with no side bars.
WIDTH, HEIGHT = 1024, 768

# The type of the game modules: 3 loads the native DLLs, 1 the NaCl nexes from the build directory
VM_TYPE = os.environ.get("SGUI_VM_TYPE", "3")

# The HD packages of build/hdpkg (textures, menu art, fonts, rebuilt maps), as the game always loads
# them: before the base pak, so their files replace those of 1.1. Client and server need the same ones.
HDPKG = os.path.join(REPO, "build", "hdpkg")
HD_PAKS = sorted("smokinguns/" + d[:-len("_src.dpkdir")]
	for d in (os.listdir(os.path.join(HDPKG, "smokinguns")) if os.path.isdir(os.path.join(HDPKG, "smokinguns")) else [])
	if d.endswith("_src.dpkdir"))
if not HD_PAKS:
	raise SystemExit(f"no HD packages in {HDPKG}/smokinguns (*_src.dpkdir): the game needs them")
HD_ARGS = ["-pakpath", HDPKG, "-set", "fs_extrapaks", " ".join(HD_PAKS)]

ENGINE_ARGS = HD_ARGS + [
	"-set", "server.private", "1",
	"-set", "fs_legacypaks", "1",
	"-set", "fs_basepak", "smokinguns/sgpx",
	"-set", "vm.cgame.type", VM_TYPE,
	"-set", "vm.sgame.type", VM_TYPE,
	# The servers load the port's dpkdir, so a client that joins over the network must allow that.
	"-set", "client.allowRemotePakDir", "1",
]


class TestFailure(Exception):
	pass


def art_rect(width, height):
	"""The art layer of the fullscreen menus on a screen of this size, as UI_ArtRect has it:
	(x, y, w, h) in pixels."""
	w = height * 16 / 9 if width / height > 16 / 9 else height * 4 / 3 if width / height < 4 / 3 else width
	return (width - w) / 2, 0.0, w, float(height)


def place_rect(rect, place, screen):
	"""Move the rect of an item marked artspace or anchor into the 640x480 units that keep the 4:3
	screen in the middle, as Item_Place does."""
	x, y, w, h = rect
	width, height = screen
	scale = min(width / 640, height / 480)
	bias, ybias = (width - 640 * scale) / 2, (height - 480 * scale) / 2
	if "art" in place:
		ax, ay, aw, ah = art_rect(width, height)
		x, y = (ax + x * aw / 640 - bias) / scale, (ay + y * ah / 480 - ybias) / scale
		w, h = w * aw / 640 / scale, h * ah / 480 / scale
	x += (bias / scale) * (("right" in place) - ("left" in place))
	y += (ybias / scale) * (("bottom" in place) - ("top" in place))
	return x, y, w, h


def menu_rects(menu_file, screen=None):
	"""Return {key: (x, y, w, h)} in 640x480 screen units for the items of one .menu file.
	Items in the art layer or anchored to edges are placed for the screen size (width, height), by
	default that of the test screen.

	The key is the item name, and also "cvar:<cvar>" for items with a cvar, such as the bind
	items ("cvar:+forward") and the sliders. Item rects are relative to the menu rect, except in a fullscreen menu. When two items share
	a key, the first one wins.
	"""
	if os.path.exists(os.path.join(SGPX_UI, menu_file)):
		with open(os.path.join(SGPX_UI, menu_file), "rb") as f:
			text = f.read().decode("latin-1")
	else:
		with zipfile.ZipFile(SG_PAK) as pak:
			text = pak.read("ui/" + menu_file).decode("latin-1")
	text = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)
	defines = dict(re.findall(r"^#define\s+(\w+)\s+(\S+)", text, re.M))
	items = []
	menu = {"x": 0.0, "y": 0.0}
	item = None
	for line in text.splitlines():
		words = line.split()
		if not words:
			continue
		if words[0] == "menuDef":
			menu = {"x": 0.0, "y": 0.0}
			item = None
		elif words[0] == "itemDef":
			item = {"menu": menu}
			items.append(item)
		elif words[0] in ("name", "cvar", "cvarfloat") and len(words) > 1 and item is not None:
			item.setdefault(words[0].replace("cvarfloat", "cvar"), words[1].strip('"'))
		elif words[0] == "artspace" and item is not None:
			item.setdefault("place", set()).add("art")
		elif words[0] == "anchor" and len(words) > 1 and item is not None:
			item.setdefault("place", set()).update(" ".join(words[1:]).strip('"').lower().split())
		elif words[0] == "fullscreen" and item is None:
			menu["fullscreen"] = words[1:2] == ["1"]
		elif words[0] == "rect" and len(words) >= 5:
			x, y, w, h = (float(defines.get(v, v)) for v in words[1:5])
			if item is None:
				menu["x"], menu["y"] = x, y
			else:
				item.setdefault("rect", (x, y, w, h))
	rects = {}
	for item in items:
		if "rect" not in item:
			continue
		x, y, w, h = item["rect"]
		# the UI draws a fullscreen menu at 0 0 640 480, whatever its rect says
		menu = item["menu"]
		if not menu.get("fullscreen"):
			x, y = x + menu["x"], y + menu["y"]
		if "place" in item:
			x, y, w, h = place_rect((x, y, w, h), item["place"], screen or (WIDTH, HEIGHT))
		for key in (item.get("name"), "cvar:" + item["cvar"] if "cvar" in item else None):
			if key and key not in rects:
				rects[key] = (x, y, w, h)
	return rects


def free_lan_port():
	"""Return a free UDP port among the ports that the client scans for LAN servers."""
	for port in range(LAN_PORT, LAN_PORT + NUM_LAN_PORTS):
		with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
			try:
				s.bind(("0.0.0.0", port))
				return port
			except OSError:
				pass
	raise TestFailure(f"no free UDP port from {LAN_PORT} to {LAN_PORT + NUM_LAN_PORTS - 1}")


class Server:
	"""One dedicated server on a LAN port, with no bots. Use it as a context manager."""

	def __init__(self, hostname, map_name="br_cobber", extra_args=(), cheats=True):
		self.hostname = hostname
		self.map_name = map_name
		self.extra_args = list(extra_args)
		self.cheats = cheats
		self.home = tempfile.mkdtemp(prefix="sgsrv-")
		self.log_path = os.path.join(self.home, "server.log")
		self.port = None
		self.proc = None

	def __enter__(self):
		self.port = free_lan_port()
		self.log = open(self.log_path, "w")
		self.proc = subprocess.Popen(
			[os.path.join(BUILD, "daemonded"), "-homepath", self.home, *HD_ARGS,
				"-set", "server.private", "1", "-set", "net_port", str(self.port),
				"-set", "fs_legacypaks", "1", "-set", "fs_basepak", "smokinguns/sgpx",
				"-set", "vm.sgame.type", VM_TYPE, "-set", "bot_minplayers", "0",
				# devmap sets sv_cheats 1. The client resets its cheat cvars on a server without
				# cheats, and vm.cgame.type is one, so it would load a NaCl cgame that the port lacks.
				*(["-set", "sv_hostname", self.hostname] if self.hostname else []), *self.extra_args,
				"+devmap" if self.cheats else "+map", self.map_name],
			stdout=self.log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
		try:
			self.wait_log(r"InitGame:", timeout=60)
		except Exception:
			self.__exit__()
			raise
		return self

	def __exit__(self, *exc):
		if self.proc.poll() is None:
			self.proc.terminate()
			try:
				self.proc.wait(10)
			except subprocess.TimeoutExpired:
				self.proc.kill()
				self.proc.wait()
		self.log.close()
		if os.environ.get("SGUI_KEEP"):
			print(f"  kept {self.home}")
		else:
			shutil.rmtree(self.home, ignore_errors=True)
		return False

	def log_text(self):
		with open(self.log_path, errors="replace") as f:
			return f.read()

	def wait_log(self, pattern, timeout=20):
		deadline = time.time() + timeout
		while time.time() < deadline:
			m = re.search(pattern, self.log_text())
			if m:
				return m
			if self.proc.poll() is not None:
				raise TestFailure(f"the server exited with code {self.proc.returncode}."
					f" Last log lines:\n" + "\n".join(self.log_text().splitlines()[-15:]))
			time.sleep(0.2)
		raise TestFailure(f"server: no log line matched {pattern!r} within {timeout}s")


class Client:
	"""One headless client. Use it as a context manager."""

	def __init__(self, *extra_args, name="client", home=None, size=None, record=None):
		"""home reuses the home directory of an earlier client, and keeps it. size is the screen's
		(width, height), by default WIDTH and HEIGHT. record is a .wav file that receives the sound."""
		self.name = name
		self.width, self.height = size or (WIDTH, HEIGHT)
		self.extra_args = list(extra_args)
		self.record = record
		self.own_home = home is None
		self.home = home or tempfile.mkdtemp(prefix="sgui-")
		self.log_path = os.path.join(self.home, f"{name}.log")
		self.xvfb = None
		self.proc = None
		self.env = None

	def __enter__(self):
		subprocess.run([os.path.join(REPO, "run-sgpx.sh"), "links"], check=True)
		self.xvfb = subprocess.Popen(
			["Xvfb", "-displayfd", "1", "-screen", "0", f"{self.width}x{self.height}x24", "-nolisten", "tcp"],
			stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
		display = self.xvfb.stdout.readline().decode().strip()
		env = dict(os.environ)
		env.pop("WAYLAND_DISPLAY", None)
		env.update(DISPLAY=":" + display, SDL_VIDEO_DRIVER="x11",
			SDL_AUDIO_DRIVER="dummy", ALSOFT_DRIVERS="null")
		if self.record:
			conf = os.path.join(self.home, "alsoft.conf")
			with open(conf, "w") as f:
				f.write(f"[general]\nchannels=stereo\nfrequency=48000\nsample-type=int16\n[wave]\nfile={self.record}\n")
			env.update(ALSOFT_DRIVERS="wave", ALSOFT_CONF=conf)
		self.env = env
		self.log = open(self.log_path, "w")
		# SGUI_GDB=1 runs the client in gdb, which writes a backtrace to the log when it crashes
		debugger = ["gdb", "-q", "-batch", "-ex", "run", "-ex", "bt", "--args"] if os.environ.get("SGUI_GDB") else []
		self.proc = subprocess.Popen(
			debugger + [os.path.join(BUILD, "daemon"), "-homepath", self.home] + ENGINE_ARGS + [
				"-set", "r_fullscreen", "0", "-set", "r_mode", "-1",
				"-set", "r_customwidth", str(self.width), "-set", "r_customheight", str(self.height),
			] + self.extra_args,
			stdout=self.log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env)
		self.wait_log(r"ui_menus|UI menu load time", timeout=60, start=0)
		return self

	def __exit__(self, *exc):
		if self.proc and self.proc.poll() is None:
			self.proc.terminate()
			try:
				self.proc.wait(10)
			except subprocess.TimeoutExpired:
				self.proc.kill()
		if self.xvfb:
			self.xvfb.terminate()
			self.xvfb.wait()
		self.log.close()
		keep = os.environ.get("SGUI_KEEP")
		if keep:
			print(f"  kept {self.home}")
		elif self.own_home:
			shutil.rmtree(self.home, ignore_errors=True)
		return False

	# --- log ---

	def log_text(self):
		with open(self.log_path, errors="replace") as f:
			return f.read()

	def wait_log(self, pattern, timeout=20, start=None):
		"""Wait for a log line that matches pattern, after offset start. Return the match."""
		if start is None:
			start = len(self.log_text())
		deadline = time.time() + timeout
		while time.time() < deadline:
			self.check_alive()
			m = re.search(pattern, self.log_text()[start:])
			if m:
				return m
			time.sleep(0.2)
		raise TestFailure(f"{self.name}: no log line matched {pattern!r} within {timeout}s")

	def check_alive(self):
		# a crash in a game module leaves the engine process waiting, so look for the log line too
		if "Crashed with signal" in self.log_text():
			raise TestFailure(f"{self.name}: the client crashed. Last log lines:\n"
				+ "\n".join(self.log_text().splitlines()[-15:]))
		if self.proc.poll() is not None:
			raise TestFailure(f"{self.name}: the client exited with code {self.proc.returncode}."
				f" Last log lines:\n" + "\n".join(self.log_text().splitlines()[-15:]))

	# --- commands and state ---

	def cmd(self, command):
		"""Run a console command in the running client."""
		self.check_alive()
		subprocess.run([os.path.join(BUILD, "daemon"), "-homepath", self.home, "-forward-only", "+" + command],
			env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30, check=False)

	def state(self):
		"""Return the UI state that the ui_menus command prints."""
		start = len(self.log_text())
		self.cmd("ui_menus")
		# a client that loads a map answers between the loading steps: with the HD packages under
		# software rendering (Xvfb), a map takes 16 s alone and 23 s beside another client
		m = self.wait_log(r"ui_menus: connstate=(\d+) catcher=(\d+) focus=(\S+) visible=(\S+)"
			r" source=(\S+) servers=(\d+) bindwait=(\d) status=(\d+) found=(\d+)", timeout=60, start=start)
		visible = [] if m.group(4) == "-" else m.group(4).split(",")
		return {"connstate": int(m.group(1)), "catcher": int(m.group(2)),
			"focus": m.group(3), "visible": visible, "source": m.group(5), "servers": int(m.group(6)),
			"bindwait": m.group(7) == "1", "status": int(m.group(8)), "found": int(m.group(9))}

	def wait_state(self, check, what, timeout=20):
		"""Poll the UI state until check(state) is true."""
		deadline = time.time() + timeout
		state = None
		while time.time() < deadline:
			state = self.state()
			if check(state):
				return state
			time.sleep(0.5)
		raise TestFailure(f"{self.name}: {what} did not happen within {timeout}s. Last state: {state}")

	def wait_menu(self, menu, timeout=20):
		return self.wait_state(lambda s: menu in s["visible"], f"menu {menu!r} visible", timeout)

	# --- input ---

	def screen_size(self):
		return self.width, self.height

	def click_at(self, x, y):
		"""Click at a point in 640x480 UI units. The UI keeps its proportions, centered on the screen."""
		width, height = self.screen_size()
		scale = min(width / 640, height / 480)
		sx, sy = int(x * scale + (width - 640 * scale) / 2), int(y * scale + (height - 480 * scale) / 2)
		subprocess.run(["xdotool", "mousemove", str(sx), str(sy)], env=self.env, check=True)
		time.sleep(0.3)
		subprocess.run(["xdotool", "click", "1"], env=self.env, check=True)
		time.sleep(0.5)

	def click(self, menu_file, item):
		"""Click the middle of a named item from a .menu file."""
		rects = menu_rects(menu_file, self.screen_size())
		if item not in rects:
			raise TestFailure(f"no item {item!r} in {menu_file}. Items: {sorted(rects)}")
		x, y, w, h = rects[item]
		self.click_at(x + w / 2, y + h / 2)

	def key_down(self, key):
		subprocess.run(["xdotool", "keydown", key], env=self.env, check=True)
		time.sleep(0.3)

	def key_up(self, key):
		subprocess.run(["xdotool", "keyup", key], env=self.env, check=True)
		time.sleep(0.3)

	def key(self, *keys):
		subprocess.run(["xdotool", "key"] + list(keys), env=self.env, check=True)
		time.sleep(0.3)

	# --- screen ---

	def screenshot(self, path):
		"""Save the Xvfb screen. This bypasses the engine, so it shows what a player sees."""
		subprocess.run(["import", "-display", self.env["DISPLAY"], "-window", "root", path], check=True)
		return path


def mean_brightness(path):
	"""Mean grey level of an image, from 0 (black) to 255 (white)."""
	from PIL import Image, ImageStat
	return ImageStat.Stat(Image.open(path).convert("L")).mean[0]
