#!/usr/bin/env python3
"""Menu tests for the Smokin' Guns Daemon port.

Each test starts a headless client (see sgclient.py), drives it with console
commands and mouse clicks, and checks the UI state that the ui_menus command
prints. Screenshots of failures go to build/sgpx/menutest.

	tests/menus/test_menus.py              run all tests
	tests/menus/test_menus.py main ingame  run the tests whose names contain "main" or "ingame"

Set SGUI_KEEP=1 to keep each client's homepath and log.
"""

import glob
import io
import os
import re
import sys
import time
import traceback
import shutil
import signal
import subprocess
import tempfile
import zipfile

from sgclient import BUILD, REPO, Client, Server, TestFailure, mean_brightness, menu_rects

CA_DISCONNECTED = 1
CA_ACTIVE = 8
KEYCATCH_UI = 1 << 7
SHOTS = os.path.join(BUILD, "menutest")


RELEASE = os.path.join(os.path.dirname(BUILD), "release")
# the engine loads the package of package-sgpx.sh and its NaCl modules
PACKAGE_ARGS = ("-libpath", RELEASE, "-set", "vm.cgame.type", "0", "-set", "vm.sgame.type", "0")


def client_args(*args, requires=None, size=None):
	"""Start the client of a test with more engine arguments. With requires, skip the test
	when that path does not exist. size is the screen's (width, height)."""
	def decorate(fn):
		fn.client_args = args
		fn.requires = requires
		fn.client_size = size
		return fn
	return decorate


def expect(condition, message):
	if not condition:
		raise TestFailure(message)


def in_game(client, timeout=60):
	"""Wait until the client plays a map with no menu open."""
	return client.wait_state(
		lambda s: s["connstate"] == CA_ACTIVE and not s["visible"] and not s["catcher"] & KEYCATCH_UI,
		"playing with no menu open", timeout)


def back_to_main(client, presses=3):
	"""Press Escape until the main menu is back. In the server browser, the first Escape only stops the refresh."""
	for _ in range(presses):
		client.key("Escape")
		if "main" in client.state()["visible"]:
			return
	raise TestFailure(f"{presses} presses of Escape did not return to the main menu: {client.state()}")


@client_args(size=(2580, 1080))
def test_main_menu_props_take_clicks_on_a_wide_screen(client):
	# The main menu's picture fills a wide screen, and its buttons are on its props (artspace),
	# some of them beside the 4:3 middle, such as the oil can right of it at 21:9. A click there
	# is on the fullscreen menu, not outside it.
	client.wait_menu("main")
	time.sleep(1)
	client.screenshot(os.path.join(SHOTS, "main_menu_21_9.png"))
	for button, opens in (("settings_button", "setup_menu"), ("joinserver_button", "pop_multiplayer"),
			("createserver_button", "skirmish"), ("demos_button", "demo"), ("quit_button", "quit_popmenu")):
		x, y, w, h = menu_rects("main.menu", client.screen_size())[button]
		client.click_at(x + w / 2, y + h / 2)
		client.wait_menu(opens)
		back_to_main(client)


def test_main_menu_at_startup(client):
	state = client.wait_menu("main")
	expect(state["catcher"] & KEYCATCH_UI, f"the UI does not catch keys: {state}")
	shot = client.screenshot(os.path.join(SHOTS, "main_menu.png"))
	expect(mean_brightness(shot) > 10, "the main menu screen is black")


def test_main_menu_closes_when_a_map_starts(client):
	client.wait_menu("main")
	client.cmd("devmap br_cobber")
	in_game(client)


def test_escape_opens_ingame_menu(client):
	client.wait_menu("main")
	client.cmd("devmap br_cobber")
	in_game(client)
	client.key("Escape")
	client.wait_menu("ingame")


def test_disconnect_returns_to_main_menu(client):
	client.wait_menu("main")
	client.cmd("devmap br_cobber")
	in_game(client)
	client.cmd("disconnect")
	state = client.wait_menu("main")
	expect(state["connstate"] == CA_DISCONNECTED, f"not disconnected: {state}")


def test_main_menu_buttons_open_their_menus(client):
	# (clicks as (menu file, item), the menu that must open), as in Smokin' Guns 1.1
	paths = [
		([("main.menu", "createserver_button")], "skirmish"),
		([("main.menu", "joinserver_button"), ("pop_multiplayer.menu", "join")], "joinserver"),
		([("main.menu", "joinserver_button"), ("pop_multiplayer.menu", "create")], "createserver"),
		([("main.menu", "settings_button")], "setup_menu"),
		([("main.menu", "quit_button")], "quit_popmenu"),
	]
	for clicks, menu in paths:
		client.wait_menu("main")
		for menu_file, item in clicks:
			client.click(menu_file, item)
		client.wait_menu(menu)
		back_to_main(client)


@client_args(size=(1280, 720))
def test_quit_credits_play_their_video(client):
	# Yes in the quit popup opens the credits, which play video/credit.roq full screen.
	# Daemon plays it as the videoMap of the shader video/credit.
	from PIL import Image, ImageChops
	client.wait_menu("main")
	client.click("main.menu", "quit_button")
	client.click("pop_quit.menu", "yes")
	client.wait_menu("quitCredit")
	first = client.screenshot(os.path.join(SHOTS, "quit_credits_1.png"))
	time.sleep(1)
	second = client.screenshot(os.path.join(SHOTS, "quit_credits_2.png"))
	expect(mean_brightness(first) > 10, "the credits are black")
	changed = ImageChops.difference(Image.open(first).convert("L"), Image.open(second).convert("L")).getbbox()
	expect(changed is not None, "the credits video does not move")
	# the video has the 4:3 area in the middle; beside it the screen is black
	picture = Image.open(second).convert("L")
	side = (picture.width - picture.height * 4 // 3) // 2
	expect(side > 10, f"the screen is not wide: {picture.size}")
	for x in (0, picture.width - side + 2):
		brightest = picture.crop((x, 0, x + side - 2, picture.height)).getextrema()[1]
		expect(brightest < 8, f"the side of the credits at {x} is not black: {brightest}")


def test_options_menu_sets_renamed_engine_cvars(client):
	# Daemon renamed engine cvars that the 1.1 menus set, such as s_muteWhenUnfocused.
	# The UI sets Daemon's cvars in their place (UI_DaemonCvarName).
	renamed = {"s_muteWhenUnfocused": "audio.muteWhenUnfocused", "com_maxfpsUnfocused": "common.framerate.maxUnfocused",
		"r_dynamiclight": "r_drawDynamicLights"}
	client.wait_menu("main")
	client.click("main.menu", "settings_button")
	client.wait_menu("setup_menu")
	client.click("settings.menu", "gameoptions")
	client.wait_menu("options_menu")
	# The items are Yes/No, so a second click switches back. Daemon shows a bool as on or off,
	# and r_drawDynamicLights is on by default.
	def value(name):
		return {"on": "1", "off": "0"}.get(cvar(client, name), cvar(client, name))
	for old, new in renamed.items():
		before = value(new)
		client.click("settings_options.menu", "cvar:" + old)
		after = value(new)
		expect(after != before, f"the {old} item did not change {new}: {before} -> {after}")
		client.click("settings_options.menu", "cvar:" + old)
		expect(value(new) == before, f"a second click on {old} did not set {new} back to {before}")


def open_system_tab(client, tab):
	client.wait_menu("main")
	client.click("main.menu", "settings_button")
	client.wait_menu("setup_menu")
	client.click("settings.menu", "system")
	client.wait_menu("system_menu")
	client.click("settings_system.menu", tab)


def click_slider(client, menu_file, item, fraction):
	"""Click a slider at a fraction of its range. Its label must end at textalignx 128."""
	x, y, w, h = menu_rects(menu_file)[item]
	# the slider is 96 units wide and starts 8 units right of the label
	client.click_at(x + 128 + 8 + fraction * 96, y + h / 2)


def test_settings_menus_set_existing_cvars(client):
	# The 1.1 System and Options menus set cvars that Daemon lacks, such as the OpenAL and
	# console settings. Each cvar of these menus now exists, under the name that the UI uses
	# for it (UI_DaemonCvarName).
	source = open(os.path.join(REPO, "code", "ui", "ui_shared.cpp")).read()
	renamed = dict(re.findall(r'\{ "(\w+)", "([\w.]+)" \},', source[source.index("UI_DaemonCvarName"):]))
	names = sorted({renamed.get(c[5:], c[5:]) for menu in ("settings_system.menu", "ingame_system.menu",
		"settings_options.menu", "ingame_options.menu") for c in menu_rects(menu) if c.startswith("cvar:")})
	client.wait_menu("main")
	client.cmd("devmap dm_fort")   # the cgame registers its cvars
	in_game(client)
	missing = []
	for name in names:
		start = len(client.log_text())
		client.cmd(name)
		client.wait_log(rf'(?i)"{re.escape(name)}" - |unknown cmd', start=start)
		if re.search(r"(?i)unknown cmd", client.log_text()[start:]):
			missing.append(name)
	expect(not missing, f"the menus set cvars that do not exist: {missing}")


def test_menus_have_no_dead_items(client):
	# These cvars do nothing in the port, and the last three did nothing in 1.1 either. No shader of
	# the game has a heat haze stage, and the game sets no color grading map.
	dead = ("r_heatHaze", "r_colorGrading", "sv_pure", "sv_minping", "sv_maxping", "cg_autoswitch",
		"cg_noTaunt", "g_needpassword")
	folder = os.path.join(REPO, "pkg", "smokinguns", "sgpx_src.dpkdir", "ui")
	for menu_file in sorted(f for f in os.listdir(folder) if f.endswith(".menu")):
		text = open(os.path.join(folder, menu_file), encoding="latin-1").read()
		text = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)
		found = [name for name in dead if re.search(rf"\b{name}\b", text, re.I)]
		expect(not found, f"{menu_file} still sets {found}")


def test_system_menu_sets_daemon_rendering(client):
	# The 1.1 System menus set GL extension and framebuffer effect cvars that Daemon lacks. Both
	# now show Daemon's rendering settings in their place. Lighting sets Daemon's r_lightMode in
	# place of r_vertexlight, and Texture Quality (r_texturebits) is gone.
	for menu_file in ("settings_system.menu", "ingame_system.menu"):
		dead = [c for c in menu_rects(menu_file) if re.match(r"cvar:(r_allowExtensions|r_ext_(?!texture_filter)|r_vertexlight|r_texturebits)", c)]
		expect(not dead, f"{menu_file} still sets {dead}")
		expect("cvar:r_lightMode" in menu_rects(menu_file), f"{menu_file} has no Lighting item for r_lightMode")
	open_system_tab(client, "ctr_graphics")
	rendering = [c[5:] for c, (x, y, w, h) in menu_rects("settings_system.menu").items()
		if c.startswith("cvar:") and x == 352]
	expect(len(rendering) == 9, f"the Rendering column has {rendering}")
	for name in rendering:
		start = len(client.log_text())
		client.cmd(name)
		client.wait_log(rf'"{name}" - |Unknown command|unknown', start=start)
		expect("nknown" not in client.log_text()[start:], f"Daemon has no cvar {name}")
	# Daemon applies most of them at the next vid_restart, which Apply runs
	for item, expected in (("cvar:r_bloom", "1"), ("cvar:r_MSAA", "0"), ("cvar:r_sunShadows", "0"), ("cvar:r_lightMode", "1")):
		client.click("settings_system.menu", item)
		start = len(client.log_text())
		client.cmd(item[5:])
		line = client.wait_log(rf'"{item[5:]}" - [^\n]*', start=start).group(0)
		values = re.findall(r'(?:^"\w+" - |latched value )"([^"^]*)', line)
		expect(expected in values, f"{item} is {values} after a click")
	client.screenshot(os.path.join(SHOTS, "system_rendering.png"))


def test_quality_presets_set_daemon_rendering(client):
	# The Quality item of the System menu sets a preset. In 1.1 the presets set r_vertexlight and
	# GL extension cvars that Daemon lacks, and also changed the video mode and fullscreen. They
	# now set Daemon's rendering cvars and keep the video mode.
	open_system_tab(client, "ctr_graphics")
	mode, fullscreen = cvar(client, "r_mode"), cvar(client, "r_fullscreen")
	for _ in range(4):   # Low, Medium, High and Custom
		if cvar(client, "ui_glCustom") == "2":
			break
		client.click("settings_system.menu", "cvar:ui_glCustom")
	expect(cvar(client, "ui_glCustom") == "2", "the Quality item never chose Low")
	for name, expected in (("r_lightMode", "3"), ("r_MSAA", "2"), ("r_sunShadows", "1"), ("r_picmip", "0"),
			("r_ext_texture_filter_anisotropic", "8"), ("cg_mapLOD", "2")):
		start = len(client.log_text())
		client.cmd(name)
		line = client.wait_log(rf'"{name}" - [^\n]*', start=start).group(0)
		values = re.findall(r'(?:^"[\w.]+" - |latched value )"([^"^]*)', line)
		expect(expected in values, f"Low left {name} at {values}, expected {expected}")
	expect(cvar(client, "r_mode") == mode, "Low changed the video mode")
	expect(cvar(client, "r_fullscreen") == fullscreen, "Low changed fullscreen")


def test_system_menu_sets_the_volume(client):
	# The menus set s_volume and s_musicvolume (cg_musicvolume in the 1.1 pak), which Daemon
	# calls audio.volume.effects and audio.volume.music (UI_DaemonCvarName).
	open_system_tab(client, "ctr_sound")
	for item, daemon, fraction in (("cvar:s_volume", "audio.volume.effects", 0.25),
			("cvar:s_musicvolume", "audio.volume.music", 0.75)):
		click_slider(client, "settings_system.menu", item, fraction)
		value = float(cvar(client, daemon))
		expect(abs(value - fraction) < 0.05, f"the {item[5:]} slider set {daemon} to {value}, expected {fraction}")


def test_system_menu_has_mumble_and_no_voip(client):
	# Daemon has no VoIP but has the Mumble link, so the System menu has a Mumble tab in place of
	# the VoIP tab of 1.1. In the menus of the 1.1 pak, the item at this place enables VoIP.
	rects = menu_rects("settings_system.menu")
	expect(not [k for k in rects if "voip" in k.lower()], "the System menu still has VoIP items")
	open_system_tab(client, "ctr_mumble")
	client.click("settings_system.menu", "cvar:cl_useMumble")
	# Daemon latches cl_useMumble until the next start
	start = len(client.log_text())
	client.cmd("cl_useMumble")
	client.wait_log(r'"cl_useMumble" - .*latched value "1', start=start)
	client.screenshot(os.path.join(SHOTS, "system_mumble.png"))


def test_client_keeps_engine_settings(client):
	# Daemon saves only the cvars that seta set, and audio.volume.effects has no flag that saves it
	# when the menu changes it. The UI marks the engine cvars that the menus set for saving.
	open_system_tab(client, "ctr_sound")
	click_slider(client, "settings_system.menu", "cvar:s_volume", 0.25)
	client.cmd("quit")
	client.proc.wait(20)
	with Client(name="restarted", home=client.home) as again:
		again.wait_menu("main")
		value = float(cvar(again, "audio.volume.effects"))
		expect(abs(value - 0.25) < 0.05, f"the restarted client has audio.volume.effects {value}, expected 0.25")


def test_client_keeps_its_settings(client):
	# The cgame and the UI keep their settings in <homepath>/game/smokinguns.cfg and not in
	# the engine's config, which a client without -homepath shares with Unvanquished.
	client.wait_menu("main")
	client.cmd("set cg_drawFPS 0")
	settings = os.path.join(client.home, "game", "smokinguns.cfg")
	deadline = time.time() + 10
	while not (os.path.exists(settings) and "cg_drawFPS" in open(settings).read()):
		expect(time.time() < deadline, f"the client did not write cg_drawFPS to {settings}")
		time.sleep(0.2)
	client.cmd("quit")
	client.proc.wait(20)
	with Client(name="restarted", home=client.home) as again:
		again.wait_menu("main")
		expect(cvar(again, "cg_drawFPS") == "0", "the restarted client lost cg_drawFPS")
	for folder, _, files in os.walk(os.path.join(client.home, "config")):
		for name in files:
			expect("cg_drawFPS" not in open(os.path.join(folder, name), errors="replace").read(),
				f"the engine's config {name} has cg_drawFPS")


@client_args(*PACKAGE_ARGS, requires=os.path.join(RELEASE, "pkg"))
def test_create_server_starts_a_game_with_bots(client):
	# The main menu's Create Server opens the skirmish menu. Its Accept button, which the
	# mouse shows as accept_alt, starts a local game with bots (uiScript SkirmishStart).
	# The game starts with map, so without cheats, and needs the NaCl cgame of the package.
	# The addbot commands used to run before the map, and the bots never came.
	client.wait_menu("main")
	client.click("main.menu", "createserver_button")
	client.wait_menu("skirmish")
	client.cmd("set ui_redteam1 2")   # the bot slots of the menu: 0 nobody, 1 human, 2 the first bot
	client.cmd("set ui_blueteam1 3")
	client.click("skirmish.menu", "accept")
	in_game(client, timeout=90)
	deadline = time.time() + 20
	while len(bots_in_status(client)) != 2:
		expect(time.time() < deadline, f"{len(bots_in_status(client))} of the 2 bots joined")
		time.sleep(1)


def test_create_server_sets_duel_trios(client):
	# The Duel settings Enable Trios and Force Trios of 1.1 set g_enabletrio and g_forcetrio,
	# but the game reads du_enabletrio and du_forcetrio.
	client.wait_menu("main")
	client.cmd("set ui_netGameType 1")  # Duel
	client.click("main.menu", "createserver_button")
	client.wait_menu("skirmish")
	for name in ("du_enabletrio", "du_forcetrio"):
		# the game registers these cvars when a map starts, so the Yes/No items read them as No
		client.click("skirmish.menu", "cvar:" + name)
		expect(cvar(client, name) == "1", f"the item did not set {name}")


def test_mouse_wheel_scrolls_the_map_list(client):
	# The wheel over a list box scrolls its rows and keeps the selected map.
	from PIL import Image, ImageChops
	from sgclient import HEIGHT, WIDTH
	client.wait_menu("main")
	client.click("main.menu", "createserver_button")
	client.wait_menu("skirmish")
	x, y, w, h = menu_rects("skirmish.menu")["maplist"]
	box = tuple(int(v) for v in (x * WIDTH / 640, y * HEIGHT / 480, (x + w) * WIDTH / 640, (y + h) * HEIGHT / 480))
	# the list takes the focus when the mouse moves onto it
	subprocess.run(["xdotool", "mousemove", str((box[0] + box[2]) // 2), str((box[1] + box[3]) // 2)],
		env=client.env, check=True)
	time.sleep(0.5)
	selected = cvar(client, "ui_mapIndex")

	def wheel(button, name):
		subprocess.run(["xdotool", "click", "--repeat", "2", "--delay", "100", button], env=client.env, check=True)
		time.sleep(0.5)
		return Image.open(client.screenshot(os.path.join(SHOTS, f"maplist_{name}.png"))).convert("RGB").crop(box)

	top = Image.open(client.screenshot(os.path.join(SHOTS, "maplist_top.png"))).convert("RGB").crop(box)
	down = wheel("5", "down")
	expect(ImageChops.difference(top, down).getbbox(), "the wheel did not scroll the map list down")
	up = wheel("4", "up")
	expect(not ImageChops.difference(top, up).getbbox(), "the wheel did not scroll the map list back up")
	expect(cvar(client, "ui_mapIndex") == selected, "the wheel changed the selected map")


def test_menu_lists_every_map(client):
	# The menu reads one info file per map. With the fan maps the names of these files outgrew
	# the 1024 bytes that 1.1 had for them, which cut the list off without a word.
	client.wait_menu("main")
	infos = {}
	for pak in glob.glob(os.path.join(BUILD, "pkg/smokinguns/*.pk3")):
		with zipfile.ZipFile(pak) as z:
			for name in z.namelist():
				if re.fullmatch(r"maps/[^/]+\.cfg", name):
					infos.setdefault(name, z.read(name).decode("latin1"))
	for path in glob.glob(os.path.join(REPO, "build/hdpkg/smokinguns/*_src.dpkdir/maps/*.cfg")):
		with open(path, encoding="latin1") as f:
			infos["maps/" + os.path.basename(path)] = f.read()
	want = sum(len(re.findall(r'^\s*map\s+"', text, re.M)) for text in infos.values())
	# the list is read when the menu of a new game opens
	client.click("main.menu", "createserver_button")
	client.wait_menu("skirmish")
	start = len(client.log_text())
	client.cmd("ui_menus")
	got = int(client.wait_log(r"ui_menus: .* maps=(\d+)", start=start).group(1))
	expect(got == want, f"the menu lists {got} maps of {want}")


def test_defaults_button_resets_settings(client):
	# Settings, Defaults, Yes sets the controls, graphics, and game options back to their
	# defaults. 1.1 did it with "exec default.cfg" and cvar_restart, which Daemon lacks.
	client.wait_menu("main")
	client.cmd("set cg_drawFPS 0")
	client.cmd("set common.framerate.max 30")
	client.cmd("set r_drawDynamicLights 0")
	client.cmd('bind x "say hi"')
	client.cmd("unbind w")
	client.click("main.menu", "settings_button")
	client.wait_menu("setup_menu")
	client.click("settings.menu", "defaults")
	client.wait_menu("default_menu")
	client.click("settings_default.menu", "yes")
	time.sleep(3)   # vid_restart
	client.wait_state(lambda s: s["visible"], "a menu after vid_restart")
	expect(cvar(client, "cg_drawFPS") == "1", "Defaults did not reset cg_drawFPS")
	expect(cvar(client, "common.framerate.max") == "120", "Defaults did not reset the frame rate limit")
	expect(cvar(client, "r_drawDynamicLights") in ("on", "1"), "Defaults did not reset r_drawDynamicLights")
	expect(binding(client, "w") == "+forward", "Defaults did not bind w again")
	expect(not binding(client, "x"), "Defaults kept the bind of x")


def test_join_lan_server_from_browser(client):
	with Server(hostname="sgui-lan-test") as server:
		client.wait_menu("main")
		client.click("main.menu", "joinserver_button")
		client.click("pop_multiplayer.menu", "join")
		client.wait_menu("joinserver")
		# The source button steps through the sources. Go once around and back to Local.
		client.click("joinserver.menu", "gametypefield")
		state = client.state()
		expect(state["source"] == "Internet", f"the source button did not switch to Internet: {state}")
		expect(state["servers"] == 0, f"the Internet source lists servers: {state}")
		for _ in range(8):
			client.click("joinserver.menu", "gametypefield")
			if client.state()["source"] == "Local":
				break
		client.wait_state(lambda s: s["source"] == "Local" and s["servers"] >= 1, "a LAN server listed")
		refreshed = cvar(client, "ui_lastServerRefresh_0")
		expect(time.strftime("%Y") in refreshed, f"the time of the last refresh is wrong: {refreshed!r}")
		client.screenshot(os.path.join(SHOTS, "joinserver_lan.png"))
		x, y, w, h = menu_rects("joinserver.menu")["serverlist"]
		client.click_at(x + w / 4, y + 10)   # the first row
		client.click("joinserver.menu", "accept")
		in_game(client)
		server.wait_log(r"ClientBegin: 0")


def browse_lan(client):
	"""Open the server browser on the Local source and wait for a server."""
	client.wait_menu("main")
	client.click("main.menu", "joinserver_button")
	client.click("pop_multiplayer.menu", "join")
	client.wait_menu("joinserver")
	for _ in range(9):
		if client.state()["source"] == "Local":
			break
		client.click("joinserver.menu", "gametypefield")
	client.wait_state(lambda s: s["source"] == "Local" and s["servers"] >= 1, "a LAN server listed")


def test_unnamed_server_has_the_game_name(client):
	# Daemon names a server without sv_hostname "Unnamed Unvanquished Server". The server list
	# shows the sv_hostname of the server info.
	with Server(hostname=None) as server:
		m = server.wait_log(r"InitGame: .*?\\sv_hostname\\([^\\\n]*)")
		expect(m.group(1) == "Unnamed Smokin' Guns Server", f"the server is named {m.group(1)!r}")


def test_scores_have_the_ping(client):
	# The ioq3 engine wrote each ping into the player state, which the score log and, with
	# g_truePing 0, the scoreboard read. Daemon gives the game the pings on request. Over the
	# loopback the ping is about 0, so the client stops shortly before the time limit: the
	# engine gives a client that acknowledges no snapshot the ping 999.
	with Server(hostname="sgui-ping-test", map_name="dm_fort",
			extra_args=["-set", "g_gametype", "0", "-set", "g_truePing", "0", "-set", "timelimit", "1"]) as server:
		map_start = time.time()
		client.cmd(f"connect localhost:{server.port}")
		m = server.wait_log(r"ClientBegin: (\d+)", timeout=40)
		client.cmd("team free")
		time.sleep(max(0, map_start + 52 - time.time()))
		client.proc.send_signal(signal.SIGSTOP)
		try:
			m = server.wait_log(rf"score: +-?\d+ +ping: (\d+) +client: {m.group(1)} ", timeout=30)
		finally:
			client.proc.send_signal(signal.SIGCONT)
		expect(m.group(1) == "999", f"the score log has the ping {m.group(1)} of a stopped client")


def test_server_info_shows_the_server_status(client):
	# Server Info asks the selected server for its status: its settings and players.
	with Server(hostname="sgui-info-test"):
		browse_lan(client)
		x, y, w, h = menu_rects("joinserver.menu")["serverlist"]
		client.click_at(x + w / 4, y + 10)   # the first row
		client.click("joinserver.menu", "serverinfo")
		client.wait_menu("serverinfo_popmenu")
		client.wait_state(lambda s: s["status"] > 5, "the status of the server")
		client.screenshot(os.path.join(SHOTS, "serverinfo.png"))


def test_find_friend_finds_a_player(client):
	# Find Friend asks each listed server for its players and lists the servers with a
	# player of that name, here the bot Clint.
	with Server(hostname="sgui-find-test", extra_args=["+delay", "3s", "addbot", "Clint"]) as server:
		server.wait_log(r"ClientBegin: \d+", timeout=30)
		browse_lan(client)
		client.cmd("set ui_findPlayer clint")
		client.click("joinserver.menu", "findplayer")
		client.wait_menu("findplayer_popmenu")
		client.wait_state(lambda s: s["found"] == 1, "a server with Clint")


def cvar(client, name):
	"""Return the value of a cvar, as the console prints it."""
	start = len(client.log_text())
	client.cmd(name)
	m = client.wait_log(rf'"{name}" - "([^"]*?)(?:\^\*)?"', start=start)
	return m.group(1)


def test_player_menu_chooses_a_model(client):
	client.wait_menu("main")
	client.click("main.menu", "settings_button")
	client.wait_menu("setup_menu")
	client.click("settings.menu", "player")
	client.wait_menu("player_menu")
	x, y = 67, 50 + 160 # the list headlist in the menu at y 50
	chosen = []
	for i in range(8): # beginning with the first, which was not selectable
		client.click_at(x + 32 * i + 16, y + 16)
		chosen.append(cvar(client, "model"))
	client.screenshot(os.path.join(SHOTS, "player_menu.png"))
	expect(sorted(chosen) == sorted(f"wq_{m}/{s}" for m in ("male1", "male2", "male3", "female1") for s in ("red", "blue")),
		f"the 8 icons chose {chosen}")


def test_backspace_deletes_in_the_player_name(client):
	client.wait_menu("main")
	client.cmd("set ui_Name Clint; set name Clint")
	client.click("main.menu", "settings_button")
	client.wait_menu("setup_menu")
	client.click("settings.menu", "player")
	client.wait_menu("player_menu")
	client.click("settings_player.menu", "namefield")
	client.key("BackSpace", "BackSpace", "f", "f")
	client.key("Return")
	client.screenshot(os.path.join(SHOTS, "player_name.png"))
	names = [cvar(client, "ui_Name"), cvar(client, "name")]
	expect("Cliff" in names, f"the name is {names}, not 'Cliff'")


def test_backspace_deletes_in_every_text_field(client):
	wrong = []

	def check(where, cvar_name, rect):
		"""rect None: the field is reached with Tab from the one before"""
		client.cmd(f"set {cvar_name} 123")
		if rect:
			x, y, w, h = rect
			client.click_at(x + w / 2, y + h / 2)
		else:
			client.key("Tab")
		client.key("BackSpace", "7")
		value = cvar(client, cvar_name)
		if value != "127":
			wrong.append(f"{where} {cvar_name} {value!r}")

	client.wait_menu("main")
	client.click("main.menu", "joinserver_button")
	client.click("pop_multiplayer.menu", "join")
	client.wait_menu("joinserver")
	for button, name, file, fields in (
			("password", "password_popmenu", "pop_password.menu", {"passwordEntry": "password"}),
			("createFavorite", "createfavorite_popmenu", "pop_createfavorite.menu", {"nameEntry": "ui_favoriteName", "addressEntry": "ui_favoriteAddress"}),
			("findplayer", "findplayer_popmenu", "pop_findplayer.menu", {"namefield": "ui_findplayer"})):
		client.click("joinserver.menu", button)
		client.wait_menu(name)
		rects = menu_rects(file, client.screen_size())
		for field, cvar_name in fields.items():
			check(name, cvar_name, rects[field])
			client.key("Return")
		if name == "createfavorite_popmenu":
			check(name, "ui_favoriteName", rects["nameEntry"])
			check(name + " with Tab", "ui_favoriteAddress", None)
			client.key("Return")
		client.key("Escape")
		client.wait_state(lambda s: name not in s["visible"], f"{name} closed")
	back_to_main(client)

	server = ("sv_hostname", "g_password", "timelimit", "g_roundtime", "sv_maxrate", "sv_zombietime", "sv_reconnectlimit", "ui_blueteam", "ui_redteam")
	for file, name in (("skirmish.menu", "skirmish"), ("createserver.menu", "createserver")):
		if name == "skirmish":
			client.click("main.menu", "createserver_button")
		else:
			client.click("main.menu", "joinserver_button")
			client.click("pop_multiplayer.menu", "create")
		client.wait_menu(name)
		rects = menu_rects(file, client.screen_size())
		for cvar_name in (c for c in server if "cvar:" + c in rects):
			check(name, cvar_name, rects["cvar:" + cvar_name])
			client.key("Return")
		client.screenshot(os.path.join(SHOTS, f"fields_{name}.png"))
		back_to_main(client)
	expect(not wrong, f"Backspace fails in {wrong}")


def test_specify_takes_the_address_at_once(client):
	def typed(expected, what):
		value = cvar(client, "ui_specifyAddress")
		expect(value == expected, f"{what}: the address is {value!r}, not {expected!r}")

	client.wait_menu("main")
	client.cmd("set ui_specifyAddress 10.0.0.12")
	client.click("main.menu", "joinserver_button")
	client.click("pop_multiplayer.menu", "join")
	client.wait_menu("joinserver")
	client.click("joinserver.menu", "specify")
	client.wait_menu("specify_popmenu")
	client.key("BackSpace", "BackSpace", "3", "4") # without a click into the field
	typed("10.0.0.34", "after opening")
	client.click("pop_specify.menu", "addressEntry")
	client.key("BackSpace", "5")
	typed("10.0.0.35", "after a click")
	for _ in range(9):
		client.key("BackSpace")
	name = "a-rather-long-host-name.for-the-lan-party.example"
	client.key(*({"-": "minus", ".": "period"}.get(c, c) for c in name))
	typed(name, "a long name")
	client.screenshot(os.path.join(SHOTS, "specify.png"))
	client.key("Return")
	client.click("pop_specify.menu", "yes")
	client.wait_state(lambda s: "specify_popmenu" not in s["visible"] and "joinserver" in s["visible"], "back in the browser")


def bots_in_status(client):
	start = len(client.log_text())
	client.cmd("status")
	status = client.wait_log(r"(?s)\(begin server status\)(.*?)\(end server status\)", start=start).group(1)
	return re.findall(r"^\s*\d+\s+-?\d+\s+\d+\s+bot\s", status, re.M)


def test_bots_hear_the_chat(client):
	# Daemon gives a bot its server commands without their text, so the bots heard no chat:
	# they neither answered nor took orders. The game now hands the bots their chat. With
	# bot_testrchat 1 a bot prints the replies that it knows for each chat line.
	client.wait_menu("main")
	client.cmd("set g_gametype 0")
	client.cmd("set bot_testrchat 1")
	client.cmd("devmap dm_fort")
	in_game(client)
	client.cmd("addbot Clint")
	deadline = time.time() + 20
	while not bots_in_status(client) and time.time() < deadline:
		time.sleep(1)
	start = len(client.log_text())
	client.cmd("say i hate bots")
	client.wait_log(r"i hate bots\n(.+\n)+-{24}\n", timeout=10, start=start)


def test_ingame_bots_menu_adds_and_removes_bots(client):
	# The in-game Bots menu adds the chosen bot (uiScript addBot) and removes all bots (kickbots).
	client.wait_menu("main")
	client.cmd("set g_gametype 0")
	client.cmd("devmap dm_fort")
	in_game(client)
	client.key("Escape")
	client.wait_menu("ingame")
	client.click("ingame.menu", "addBot")
	client.wait_menu("ingame_bots")
	client.click("ingame_bots.menu", "ok")
	deadline = time.time() + 15
	while len(bots_in_status(client)) != 1:
		expect(time.time() < deadline, "the Bots menu added no bot")
		time.sleep(1)
	client.click("ingame_bots.menu", "remove")
	deadline = time.time() + 15
	while bots_in_status(client):
		expect(time.time() < deadline, "the Bots menu did not remove the bot")
		time.sleep(1)


def test_ingame_menu_knows_which_client_you_are(client):
	# Two private slots with a password put the client in slot 2. The in-game menu used to assume slot 0,
	# so it showed the team of whoever had slot 0, and the team vote list did not have you.
	with Server(hostname="sgui-slot-test", extra_args=["-set", "sv_privateClients", "2", "-set", "sv_privatePassword", "private"]) as server:
		client.wait_menu("main")
		client.cmd(f"connect localhost:{server.port}")
		in_game(client)
		server.wait_log(r"ClientBegin: 2")
		client.key("Escape")
		client.wait_menu("ingame")
		name = cvar(client, "name")
		selected = cvar(client, "cg_selectedPlayerName")
		expect(selected == name, f"the in-game menu selected {selected!r}, not the player {name!r}")


def test_bank_robbery_chooses_a_model_after_5_seconds(client):
	# In bank robbery the lawmen get Clint and the outlaws the woman when nobody clicks a model within
	# 5 seconds. A click still chooses another one, and Escape joins no team.
	def open_models(team):
		client.key("Escape")
		client.wait_menu("ingame")
		client.click("ingame.menu", "join")
		client.click("ingame_join.menu", f"team_{team}")
		client.wait_menu(f"ingame_join{team}")
		return time.time()

	def on_server():
		return re.findall(r"ClientUserinfoChanged: 0 \\?n\\.*?\\t\\(\d)\\model\\(\w+)", server.log_text())[-1]

	def joined(teams, model):
		deadline = time.time() + 12
		while time.time() < deadline and not (on_server()[0] in teams and on_server()[1] == model):
			time.sleep(0.2)
		expect(on_server()[0] in teams and on_server()[1] == model,
			f"the server has team and model {on_server()}, not {teams} {model}")
		in_game(client)

	# TEAM_RED or TEAM_RED_SPECTATOR (waits for the next round), and the same for blue
	lawmen, outlaws = "14", "25"
	with Server(hostname="sgui-model-test") as server:
		client.wait_menu("main")
		client.cmd("set team_model wq_male3")
		client.cmd(f"connect localhost:{server.port}")
		in_game(client)
		open_models("red")
		client.key("Escape")
		time.sleep(6)
		expect(on_server() == ("3", "wq_male3"), f"Escape did not stop the choice: {on_server()}")
		in_game(client)
		for team, teams, model in (("red", lawmen, "wq_male2"), ("blue", outlaws, "wq_female1")):
			opened = open_models(team)
			client.screenshot(os.path.join(SHOTS, f"default_model_{team}.png"))
			text = cvar(client, "ui_defaultModelText")
			expect(re.fullmatch(r"Marked model in [1-5] seconds?", text), f"the countdown shows {text!r}")
			joined(teams, model)
			expect(time.time() - opened > 2, "the model was chosen too early")
			time.sleep(5)  # the server lets players change the team every 5 seconds
		open_models("red")
		client.click("ingame_joinred.menu", "red_player_1")
		joined(lawmen, "wq_male1")
		time.sleep(6)
		expect(on_server()[1] == "wq_male1", "the default replaced the model that was clicked")


@client_args("-set", "g_gametype", "3")
def test_team_deathmatch_waits_for_a_model(client):
	client.wait_menu("main")
	client.cmd("devmap dm_fort")
	in_game(client)
	client.key("Escape")
	client.wait_menu("ingame")
	client.click("ingame.menu", "join")
	client.click("ingame_join.menu", "team_red")
	client.wait_menu("ingame_joinred")
	time.sleep(7)
	client.screenshot(os.path.join(SHOTS, "model_tdm.png"))
	expect("ingame_joinred" in client.state()["visible"], "the menu closed without a click")


def test_server_sends_movement_settings(client):
	# The server sends pmove_fixed to its clients, so that client prediction and the server
	# move the player in the same fixed steps. Predicting with pmove_fixed used to crash.
	# The cgame needs the server's sv_fps to place missiles.
	settings = {"pmove_fixed": "0", "pmove_msec": "11", "sv_fps": "30"}
	args = [a for name, value in settings.items() for a in ("-set", name, value)]
	with Server(hostname="sgui-pmove-test", extra_args=args) as server:
		client.wait_menu("main")
		client.cmd(f"connect localhost:{server.port}")
		in_game(client)
		time.sleep(2)
		client.check_alive()
		for name, value in settings.items():
			expect(cvar(client, name) == value, f"the client did not get {name} {value} from the server")


def test_server_moves_players_in_fixed_steps(client):
	# Without pmove_fixed a player with a higher frame rate accelerates more slowly: a 0.3 s
	# step moved 135 units at 20 fps and 118 at 96 fps. The port turns pmove_fixed on.
	with Server(hostname="sgui-fixed-test") as server:
		client.wait_menu("main")
		client.cmd(f"connect localhost:{server.port}")
		in_game(client)
		expect(cvar(client, "pmove_fixed") == "1", "the server does not use pmove_fixed")


def draw_calls(client):
	"""The most draw calls of a frame in half a second, from r_speeds."""
	start = len(client.log_text())
	client.cmd("r_speeds 1")
	time.sleep(0.5)
	client.cmd("r_speeds 0")
	time.sleep(0.3)
	client.cmd("showfps")  # its line ends the frames to count
	end = client.wait_log(r"FPS: ", start=start).start()
	draws = [int(n) for n in re.findall(r"(\d+) draws", client.log_text()[start:start + end])]
	expect(draws, "r_speeds printed no draw calls")
	return max(draws)


def test_fire_draws_are_merged(client):
	# Fire made the frame rate very low (TODOS.md). The fire shader is entityMergable, so the
	# flames of all fires share draw calls. Four fires added 23 draw calls with it and 88 without.
	client.wait_menu("main")
	client.cmd("set g_gametype 0")
	client.cmd("devmap dm_fort")
	in_game(client)
	client.cmd("team free")
	time.sleep(3)
	client.cmd("set logs.suppression.enabled 0")  # r_speeds prints the same lines each frame
	client.cmd("god")
	client.cmd("give all")
	for _ in range(4):  # the fourth weapon of category 4 is the molotov
		client.cmd("weapon 4")
		time.sleep(0.8)
	client.cmd("+attack")
	time.sleep(0.2)
	client.cmd("-attack")
	time.sleep(1.5)
	client.cmd("+lookdown")
	time.sleep(0.5)
	client.cmd("-lookdown")
	before = draw_calls(client)
	for _ in range(4):
		client.cmd("give all")
		client.cmd("+button6")  # light it
		time.sleep(0.1)
		client.cmd("-button6")
		time.sleep(1.2)
		client.cmd("+attack")  # throw it
		time.sleep(0.1)
		client.cmd("-attack")
		time.sleep(0.8)
	burning = draw_calls(client)
	client.screenshot(os.path.join(SHOTS, "fire.png"))
	expect(burning - before < 50, f"four fires added {burning - before} draw calls ({before} -> {burning})")
	expect(burning - before > 10, f"no fire burns: {before} -> {burning} draw calls")


def light_at(client, viewpos):
	client.cmd("setviewpos " + viewpos)
	time.sleep(1)
	start = len(client.log_text())
	client.cmd("viewlight")
	match = client.wait_log(r"light at \([-\d ]+\): (\d+) (\d+) (\d+)", start=start)
	return [int(v) for v in match.groups()]


def test_surfaces_flagged_nodraw_are_drawn(client):
	# The doors of dm_steamboat, and plants, lamps, and crates in other maps, are surfaces whose
	# flags in the map file say nodraw. The 1.1 renderer drew them, and Daemon skipped them until
	# the sg-fixes branch of the engine asked the shader instead. A door draws if hiding the
	# entities (r_drawentities 0) changes the doorway.
	from PIL import Image, ImageChops
	client.wait_menu("main")
	client.cmd("devmap dm_steamboat")
	in_game(client)
	client.cmd("cg_draw2D 0; cg_drawGun 0; noclip")
	client.cmd("setviewpos -160 650 50 90")   # in front of the door at -182 740 86
	time.sleep(1.5)
	shots = []
	for draw in ("1", "0"):
		client.cmd(f"r_drawentities {draw}")
		time.sleep(1)
		path = os.path.join(SHOTS, f"steamboat_door_{draw}.png")
		client.screenshot(path)
		shots.append(Image.open(path).convert("RGB"))
	box = (330, 400, 690, 740)   # inside the door frame, at 1024x768
	diff = ImageChops.difference(shots[0].crop(box), shots[1].crop(box))
	change = sum(max(p) for p in diff.get_flattened_data()) / (diff.width * diff.height)
	expect(change > 15, f"the door of dm_steamboat is not drawn: hiding entities changed the doorway by {change:.1f} of 255")


PLAYER_IQM = os.path.join(REPO, "pkg", "smokinguns", "sgpx_src.dpkdir", "models", "wq3_players", "wq_male1", "lower.iqm")


def corpse_shot(client, path):
	"""On dm_fort, kill the player at the spawn point and take a picture of the corpse from above,
	and one without entities. Return the console text of listModels and the two pictures."""
	from PIL import Image
	client.wait_menu("main")
	client.cmd("devmap dm_fort")
	in_game(client)
	# In first person the cgame hides the torso and head of the local player, also its corpse.
	# The kill message would show in one picture and not in the other.
	client.cmd("cg_draw2D 0; cg_drawGun 0; cg_thirdPerson 1; con_notifytime 0")
	time.sleep(1)
	# The spawn point comes from the sgame's rand(), which differs between the native and the
	# NaCl sgame, so look at where the player is.
	x, y, z, _ = viewpos(client)
	client.cmd("kill")
	time.sleep(2.5)   # the dead player lies still after the death animation
	client.cmd(f'cg_flyView "{x - 46} {y} {z + 28} 50 0"')   # above and behind the corpse
	time.sleep(0.7)
	client.screenshot(path)
	client.cmd("r_drawentities 0")
	time.sleep(0.7)
	empty = path.replace(".png", "_empty.png")
	client.screenshot(empty)
	start = len(client.log_text())
	client.cmd("listModels")
	client.wait_log(r"total models", start=start)
	return client.log_text()[start:], Image.open(path).convert("RGB"), Image.open(empty).convert("RGB")


def mean_difference(a, b):
	"""Mean of the largest channel difference of two pictures, from 0 to 255."""
	from PIL import ImageChops
	diff = ImageChops.difference(a, b)
	return sum(max(p) for p in diff.get_flattened_data()) / (diff.width * diff.height)


@client_args(requires=PLAYER_IQM)
def test_skeletal_players_look_like_md3(client):
	# tools/skeletal/md3toiqm.py makes skeletal IQM copies of the MD3 parts of the player models,
	# with the same frames and tags, and rounder shapes. The cgame draws them where they exist,
	# unless cg_skeletalPlayers is off. A corpse rests in one frame, so it looks much the same
	# either way.
	from PIL import ImageChops
	shots = {}
	for skeletal in ("1", "0"):
		path = os.path.join(SHOTS, f"corpse_skeletal_{skeletal}.png")
		if skeletal == "1":
			models, shot, empty = corpse_shot(client, path)
		else:
			with Client("-set", "cg_skeletalPlayers", "0", name="md3") as md3_client:
				models, shot, empty = corpse_shot(md3_client, path)
		part = "iqm" if skeletal == "1" else "md3"
		for name in ("lower", "upper", "head"):
			expect(f"wq_male1/{name}.{part}" in models, f"with cg_skeletalPlayers {skeletal}, {name}.{part} is not loaded")
		shots[skeletal] = (shot, empty)
	# The outline of the corpse and of the guns that it dropped: where a picture differs from the
	# one without entities. The rounder skeletal model changes the pixels, but hardly the outline,
	# which moves away when a part plays the wrong frames (an overlap of 0.14 for 30 frames off).
	outline = {k: ImageChops.difference(shot, empty).convert("L").point(lambda v: 255 if v > 20 else 0)
		for k, (shot, empty) in shots.items()}
	shown = sum(1 for v in outline["1"].get_flattened_data() if v) / (outline["1"].width * outline["1"].height)
	expect(shown > 0.005, f"the corpse is not in the picture: {shown:.3%} of it")
	both = ImageChops.logical_and(outline["1"].convert("1"), outline["0"].convert("1"))
	either = ImageChops.logical_or(outline["1"].convert("1"), outline["0"].convert("1"))
	overlap = sum(1 for v in both.get_flattened_data() if v) / max(1, sum(1 for v in either.get_flattened_data() if v))
	expect(overlap > 0.6, f"the corpse lies differently with the skeletal model: its outlines overlap by {overlap:.2f}")


def viewpos(client):
	"""The view position, and the game time in seconds."""
	start = len(client.log_text())
	client.cmd("viewpos")
	match = client.wait_log(r"\(([-\d.]+) ([-\d.]+) ([-\d.]+)\) : \([-\d. ]+\) at (\d+)", start=start)
	x, y, z, at = match.groups()
	return float(x), float(y), float(z), int(at) / 1000


def test_legs_follow_the_speed_of_the_player(client):
	# The legs animation plays at the speed that the player moves at (BG_LegsAnimSpeedScale). A
	# player who runs into a wall stands still, so the run cycle of 0.7 s plays at a quarter of
	# its speed: 0.7 s after a picture, the legs are not back in the same pose. Game time runs
	# slow, and viewpos tells it around each picture.
	from PIL import Image, ImageChops
	client.wait_menu("main")
	client.cmd("devmap dm_fort")
	in_game(client)
	client.cmd("cg_draw2D 0; cg_drawGun 0; cg_thirdPerson 1; con_notifytime 0")   # no viewpos text
	x, y, z, _ = viewpos(client)
	client.cmd(f"setviewpos {x} {y} {z} 90")   # a wall stops the player after 30 units
	client.cmd("+forward")
	time.sleep(2)
	x, y, z, _ = viewpos(client)
	client.cmd(f'cg_flyView "{x + 70} {y - 10} {z} 15 180"')   # beside the player
	client.cmd("timescale 0.05")
	time.sleep(1)
	shots = []
	while not shots or shots[-1][0] - shots[0][0] < 0.9:
		before = viewpos(client)[3]
		path = os.path.join(SHOTS, f"legs_{len(shots)}.png")
		client.screenshot(path)
		shots.append(((before + viewpos(client)[3]) / 2, Image.open(path).convert("RGB")))
	client.cmd("-forward; timescale 1; r_drawentities 0")
	time.sleep(1)
	empty = Image.open(client.screenshot(os.path.join(SHOTS, "legs_empty.png"))).convert("RGB")
	first = shots[0][1]
	box = ImageChops.difference(first, empty).point(lambda v: 255 if v > 20 else 0).getbbox()
	expect(box is not None, "the player is not in the picture")
	changes = [(at - shots[0][0], mean_difference(first.crop(box), shot.crop(box))) for at, shot in shots]
	# a picture takes some 0.07 s of game time, so look around the end of the cycle
	cycle = min(d for at, d in changes if 0.6 <= at <= 0.8)
	most = max(d for at, d in changes if at < 0.6)
	listed = ", ".join(f"{at:.2f}:{d:.1f}" for at, d in changes)
	expect(most > 3, f"the legs barely move against the wall: {most:.1f} of 255; {listed}")
	expect(cycle > most * 0.65, f"the legs run at full speed against the wall: 0.6 to 0.8 s after the "
		f"first picture they come back to {cycle:.1f} from its pose, and were {most:.1f} away before; "
		f"seconds:distance {listed}")


def test_legs_keep_their_step_when_the_cycle_changes(client):
	# Starting or stopping to strafe while running changes the legs from one cycle to another.
	# 1.1 began the new cycle at its first frame, so the legs jumped. Now it goes on from the
	# step that the old cycle was at (BG_LegsCycleStartIndex). cg_debugAnim 2 prints each new
	# frame of the legs of the local player.
	client.wait_menu("main")
	client.cmd("devmap dm_fort")
	in_game(client)
	x, y, z, _ = viewpos(client)
	client.cmd(f"setviewpos {x} {y} {z} 180")   # open ground ahead
	client.cmd("cg_thirdPerson 1; cg_debugAnim 2")
	start = len(client.log_text())
	client.cmd("+forward")
	for _ in range(5):
		time.sleep(0.37)
		client.cmd("+moveright")
		time.sleep(0.37)
		client.cmd("-moveright")
	time.sleep(0.3)
	client.cmd("-forward; cg_debugAnim 0")
	time.sleep(0.5)
	frames = [tuple(int(v) for v in m) for m in re.findall(
		r"Legs: animation (\d+) frame (\d+) of (\d+) to (\d+)", client.log_text()[start:])]
	changes = []
	for (anim, frame, first, last), (new_anim, new_frame, new_first, new_last) in zip(frames, frames[1:]):
		# running and running sideways have the same frames
		if new_anim != anim and (first, last) == (new_first, new_last):
			changes.append((frame, new_frame, first, last))
	expect(len(changes) >= 6, f"the legs did not change between running and running sideways: {frames}")
	# a slow software renderer may print every second frame
	jumps = [(frame, new) for frame, new, first, last in changes if not 1 <= (new - frame) % (last - first + 1) <= 3]
	expect(not jumps, f"at a change of cycle the legs jumped from one frame to another: {jumps} of {changes}")


def test_particles_get_the_light_of_the_map(client):
	# Daemon has no R_LightForPoint, so smoke and dust took a fixed grey everywhere. The cgame
	# now reads the light grid of the map. On br_cobber a corner at -288 -288 is dark and the
	# street at 2080 32 is in the warm sun.
	client.wait_menu("main")
	client.cmd("devmap br_cobber")
	in_game(client)
	time.sleep(2)
	dark = light_at(client, "-288 -288 -80 0")
	bright = light_at(client, "2080 32 170 0")
	expect(max(dark) < 60, f"the dark corner has light {dark}")
	expect(min(bright) > 30 and bright[0] > dark[0] + 60, f"the sunny street has light {bright}")
	expect(bright[0] > bright[2] + 30, f"the sun is not warm: {bright}")


def test_no_prediction(client):
	# Without prediction the cgame updates the view angles alone. That used to crash.
	client.wait_menu("main")
	client.cmd("set cg_nopredict 1")
	client.cmd("devmap dm_fort")
	in_game(client)
	time.sleep(2)
	client.check_alive()


def test_maps_find_all_textures(client):
	# Daemon refuses file names with # or ', such as models/grave/grave#1.jpg, which these maps
	# use. scripts/sgpx_names.shader points the maps' shader names at copies with valid names.
	client.wait_menu("main")
	for map_name in ("dm_ghosttown", "br_ghosttown", "dm_station"):
		start = len(client.log_text())
		client.cmd(f"devmap {map_name}")
		client.wait_log(rf"Client: Loading tex-file\.\.\. maps/{map_name}\.tex", timeout=90, start=start)
		in_game(client, timeout=90)
	missing = sorted(set(re.findall(r"Couldn't find image file '(.*)'$", client.log_text(), re.M)))
	expect(not missing, f"missing images: {missing}")


def test_record_and_play_demo_with_1_1_commands(client):
	# default.cfg makes the 1.1 commands record, stoprecord, and demo aliases of Daemon's
	# demo_record, demo_record_stop, and demo_play.
	client.wait_menu("main")
	client.cmd("devmap dm_fort")
	in_game(client)
	start = len(client.log_text())
	client.cmd("record sgtest")
	client.wait_log(r"recording to demos/sgtest\.dm_\d+", start=start)
	time.sleep(3)
	client.cmd("stoprecord")
	client.wait_log(r"Stopped demo", start=start)
	client.cmd("disconnect")
	client.wait_menu("main")
	client.cmd("demo sgtest")
	client.wait_log(r"Loading tex-file\.\.\. maps/dm_fort\.tex", start=start)
	client.wait_log(r"Demo completed", start=start, timeout=30)
	client.wait_menu("main")


# The release directory of package-sgpx.sh: the NaCl game modules in sgpx_<version>.dpk.
# Type 0 loads the modules from the package.
@client_args(*PACKAGE_ARGS, requires=os.path.join(RELEASE, "pkg"))
def test_package_joins_server_without_cheats(client):
	# The native cgame needs a server with cheats. The NaCl cgame of the package does not.
	with Server(hostname="sgui-package-test", map_name="dm_fort", extra_args=PACKAGE_ARGS, cheats=False) as server:
		client.wait_menu("main")
		client.cmd(f"connect localhost:{server.port}")
		in_game(client)
		server.wait_log(r"ClientBegin: 0")
		expect(cvar(client, "sv_cheats") == "0", "the server has cheats")
		expect(re.search(r"Loading VM module cgame-\w+\.nexe", client.log_text()), "the client did not load the NaCl cgame")
		client.screenshot(os.path.join(SHOTS, "package_ingame.png"))


def test_local_game_without_cheats(client):
	# Create Server starts a local game with map, without cheats. The client then resets
	# vm.cgame.type and loads the NaCl cgame, which run-sgpx.sh links into the dpkdir.
	client.wait_menu("main")
	client.cmd("set g_gametype 0")
	client.cmd("map dm_fort")
	in_game(client)
	expect(cvar(client, "sv_cheats") == "0", "the server has cheats")
	expect(re.search(r"Loading VM module cgame-\w+\.nexe", client.log_text()), "the client did not load the NaCl cgame")


def test_server_console_say_reaches_players(client):
	# An admin talks to the players with say on the server console, here through rcon.
	# Daemon calls the rconPassword of 1.1 rcon.server.password and rcon.client.password.
	with Server(hostname="sgui-say-test", extra_args=["-set", "rcon.server.password", "sgtest"]) as server:
		client.wait_menu("main")
		client.cmd(f"connect localhost:{server.port}")
		in_game(client)
		start = len(client.log_text())
		client.cmd("set rcon.client.password sgtest")
		client.cmd("rcon say hello from the console")
		client.wait_log(r"server: hello from the console", start=start)


def test_kicked_player_sees_why(client):
	# Daemon puts the reason of a disconnect into com_errorMessage, and the UI opens the
	# error popup over the main menu. Daemon has no engine kick, so the game has one.
	args = ["-set", "rcon.server.password", "sgtest", "+delay", "3s", "addbot", "Clint"]
	with Server(hostname="sgui-kick-test", extra_args=args) as server:
		client.wait_menu("main")
		client.cmd("set name Kicked")
		client.cmd(f"connect localhost:{server.port}")
		in_game(client)
		bot = server.wait_log(r"ClientUserinfoChanged: (\d+) n\\Clint\\").group(1)
		client.cmd("set rcon.client.password sgtest")
		client.cmd("rcon kick allbots")
		server.wait_log(rf"ClientDisconnect: {bot}\n")
		expect(client.state()["connstate"] == CA_ACTIVE, "kick allbots kicked the player too")
		client.cmd("rcon kick Kicked")
		client.wait_menu("error_popmenu")
		expect("was kicked" in cvar(client, "com_errorMessage"), "the error popup does not say why")


def test_wrong_password_is_told_after_singleplayer(client):
	# A singleplayer game sets ui_singlePlayerActive, which hides the error popup. Specify did not
	# reset it, so a player with a wrong password came back to the main menu without a word.
	with Server(hostname="sgui-password-test", extra_args=["-set", "g_password", "right", "-set", "g_needpass", "1"]) as server:
		client.wait_menu("main")
		client.cmd("set ui_singlePlayerActive 1")
		client.cmd("set password wrong")
		client.cmd(f"set ui_specifyAddress localhost:{server.port}")
		client.click("main.menu", "joinserver_button")
		client.wait_menu("pop_multiplayer")
		client.click("pop_multiplayer.menu", "join")
		client.wait_menu("joinserver")
		client.click("joinserver.menu", "specify")
		client.wait_menu("specify_popmenu")
		client.click("pop_specify.menu", "yes")
		client.wait_menu("error_popmenu")
		expect("Invalid password" in cvar(client, "com_errorMessage"), "the error popup does not say why")


def test_server_leaves_the_end_screen_by_itself(client):
	# 1.1 stayed on the end screen until a player pressed fire. A LAN server waited there for hours.
	with Server(hostname="sgui-end-test", map_name="dm_fort", extra_args=["-set", "timelimit", "1"]) as server:
		client.wait_menu("main")
		client.cmd(f"connect localhost:{server.port}")
		in_game(client, timeout=120)
		server.wait_log(r"Exit: Timelimit hit", timeout=80)
		start = time.time()
		server.wait_log(r"(?s)Exit: Timelimit hit.*InitGame:", timeout=40)
		waited = time.time() - start
		expect(15 < waited < 30, f"the next round began after {waited:.0f} s, not about 20 s")


def test_client_downloads_missing_map(client):
	# A server can run a map from a pk3 that the client does not have. The client downloads
	# the pk3 from the server. The map is a copy of dm_fort, whose textures every client has.
	paks = tempfile.mkdtemp(prefix="sgdl-")
	os.makedirs(os.path.join(paks, "smokinguns"))
	with zipfile.ZipFile(os.path.join(BUILD, "pkg", "smokinguns", "sg-pak0.pk3")) as src, \
			zipfile.ZipFile(os.path.join(paks, "smokinguns", "sgtestdl.pk3"), "w", zipfile.ZIP_DEFLATED) as dst:
		dst.writestr("maps/dm_testdl.bsp", src.read("maps/dm_fort.bsp"))
	try:
		with Server(hostname="sgui-download-test", map_name="dm_testdl", extra_args=["-pakpath", paks]) as server:
			client.wait_menu("main")
			client.cmd(f"connect localhost:{server.port}")
			in_game(client, timeout=120)
			downloaded = os.path.join(client.home, "pkg", "smokinguns", "sgtestdl.pk3")
			expect(os.path.exists(downloaded), "the client did not download the map pk3")
	finally:
		shutil.rmtree(paks, ignore_errors=True)


def binding(client, key):
	"""Return the command bound to key, or None. Reads the output of Daemon's bind command."""
	start = len(client.log_text())
	client.cmd("bind " + key)
	# Daemon names a key bound by scan code "hw:k"
	m = client.wait_log(rf"(?m)^(?:hw:)?{key} (?:\[\w+\] → (.+)|is not bound)$", start=start)
	return m.group(1).strip().strip('"') if m.group(1) else None


def bind_in_controls_menu(client, command, key):
	"""Open Settings, click the bind item of command, press key, and leave the menus."""
	client.wait_menu("main")
	client.click("main.menu", "settings_button")
	client.wait_menu("control_menu")
	client.screenshot(os.path.join(SHOTS, "controls_menu.png"))
	client.click("settings_controls.menu", "cvar:" + command)
	client.key(key)
	back_to_main(client)  # closing control_menu runs saveControls


def test_bind_key_in_controls_menu(client):
	bind_in_controls_menu(client, "+forward", "k")
	expect(binding(client, "k") == "+forward", f"k is bound to {binding(client, 'k')!r}, not +forward")


def test_controls_menu_replaces_both_old_keys(client):
	# A command has at most two keys in the menu. A third key replaces both,
	# so the menu must read the current keys first.
	client.cmd("unbindall")
	client.cmd("bind j +forward")
	client.cmd("bind l +forward")
	bind_in_controls_menu(client, "+forward", "k")
	found = {key: binding(client, key) for key in "jlk"}
	expect(found == {"j": None, "l": None, "k": "+forward"}, f"bindings after the menu: {found}")


def test_controls_menu_commands_exist(client):
	# The controls menus bind these commands. Each must be a command of the port.
	from sgclient import menu_rects
	commands = sorted({k[len("cvar:"):] for menu in ("settings_controls.menu", "ingame_controls.menu")
		for k in menu_rects(menu) if k.startswith("cvar:+")})
	expect(commands, "no +commands found in settings_controls.menu")
	client.wait_menu("main")
	client.cmd("devmap br_cobber")
	in_game(client)
	start = len(client.log_text())
	for command in commands:
		client.cmd(command)
		client.cmd("-" + command[1:])
	client.state()  # wait until the commands above have run
	# the client prints 'name', the server's reply prints "name"
	log = client.log_text()[start:]
	unknown = [c for c in commands if re.search(rf"Unknown command ['\"]{re.escape(c)}['\"]", log)]
	expect(not unknown, f"unknown commands: {unknown}")


def test_new_player_has_default_binds(client):
	client.wait_menu("main")
	expected = {"w": "+forward", "a": "+moveleft", "SPACE": "+moveup", "r": "+button5",
		"e": "+button2", "f": "+button7", "MOUSE1": "+attack", "MOUSE2": "+button6",
		"BACKSLASH": "scoresDown"}
	found = {key: binding(client, key) for key in expected}
	expect(found == expected, f"default binds: {found}")


MAXIMUM_QUALITY = {"r_MSAA": "8", "r_sunShadows": "3", "r_ext_texture_filter_anisotropic": "16", "r_subdivisions": "1",
	"cg_mapLOD": "3", "ui_farclip": "0", "cg_farclip": "0"}


def test_new_player_sees_fps_with_a_limit_of_120(client):
	# Show FPS is on by default, and default.cfg limits the frame rate to 120. Daemon's default
	# is 125. The Display tab of the System menu sets the limit.
	client.wait_menu("main")
	expect(cvar(client, "cg_drawFPS") == "1", "Show FPS is off")
	expect(cvar(client, "common.framerate.max") == "120", "the frame rate limit is not 120")
	open_system_tab(client, "ctr_display")
	client.click("settings_system.menu", "cvar:common.framerate.max")
	time.sleep(0.5)
	expect(cvar(client, "common.framerate.max") == "144", "Limit FPS did not go from 120 to 144")
	client.screenshot(os.path.join(SHOTS, "options_fps.png"))


def test_fps_counter_is_readable(client):
	# The FPS counter changed its number each frame, so it flickered, and from 100 fps its
	# number left the screen. It shows the frames of the last half second now, so over 3 seconds
	# it changes at most 6 times, and it leaves room for three digits.
	from PIL import ImageGrab
	client.wait_menu("main")
	for name in ("r_MSAA", "r_SSAO", "common.framerate.max"):   # for a frame rate near 100
		client.cmd(f"set {name} 0")
	client.cmd("vid_restart")
	time.sleep(3)
	client.cmd("set g_gametype 0")
	client.cmd("devmap dm_fort")
	in_game(client)
	client.cmd("+lookdown")   # the floor behind the counter stays the same
	time.sleep(1.5)
	client.cmd("-lookdown")
	time.sleep(1)
	changes, last, samples, start = 0, None, 0, time.time()
	while time.time() - start < 3:
		corner = ImageGrab.grab(bbox=(824, 0, 1024, 60), xdisplay=client.env["DISPLAY"])
		changes += last is not None and corner.tobytes() != last.tobytes()
		last, samples = corner, samples + 1
		time.sleep(0.05)
	last.save(os.path.join(SHOTS, "fps_corner.png"))
	expect(samples > 30, f"only {samples} samples")
	expect(changes <= 6, f"the FPS counter changed {changes} times in 3 seconds")
	# the white text keeps 8 of 640 units, 12 pixels, away from the right edge
	edge = [p for p in last.crop((200 - 12, 0, 200, 60)).getdata() if min(p[:3]) > 200]
	expect(not edge, f"the FPS counter reaches the right edge of the screen: {len(edge)} pixels")
	expect([p for p in last.getdata() if min(p[:3]) > 200], "no FPS counter in the corner")


def test_new_player_has_maximum_quality(client):
	# default.cfg sets the highest values of the System menu, also after Settings, Defaults.
	client.wait_menu("main")
	client.cmd("devmap dm_fort")   # the cgame registers cg_mapLOD and cg_farclip
	in_game(client)
	found = {name: cvar(client, name) for name in MAXIMUM_QUALITY}
	expect(found == MAXIMUM_QUALITY, f"a new player has {found}")
	client.cmd("disconnect")
	client.wait_menu("main")
	client.cmd("set cg_mapLOD 0")
	client.cmd("set r_MSAA 0")
	client.click("main.menu", "settings_button")
	client.wait_menu("setup_menu")
	client.click("settings.menu", "defaults")
	client.wait_menu("default_menu")
	client.click("settings_default.menu", "yes")
	time.sleep(3)   # vid_restart
	client.wait_state(lambda s: s["visible"], "a menu after vid_restart")
	found = {name: cvar(client, name) for name in MAXIMUM_QUALITY}
	expect(found == MAXIMUM_QUALITY, f"Defaults set {found}")


def view_position(client):
	"""The view origin that the cgame command viewpos prints."""
	start = len(client.log_text())
	client.cmd("viewpos")
	m = client.wait_log(r"\((-?[\d.]+) (-?[\d.]+) (-?[\d.]+)\) : ", start=start)
	return tuple(float(v) for v in m.groups())


def distance(a, b):
	return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def walk_through_menu(client, release_in_menu):
	"""Hold w, open and close the in-game menu, release w, and return how far the player moves afterwards."""
	client.key_down("w")
	time.sleep(0.5)
	client.key("Escape")
	client.wait_menu("ingame")
	if release_in_menu:
		client.key_up("w")
	client.key("Escape")
	in_game(client)
	if not release_in_menu:
		client.key_up("w")
	time.sleep(0.5)
	stopped = view_position(client)
	time.sleep(1)
	return distance(stopped, view_position(client))


def test_movement_keys_do_not_stick_after_menu(client):
	# Daemon issue 1961: Key_ClearStates, which the UI calls when a menu closes, can leave
	# a + command pressed, and the player keeps moving after the key is released.
	client.wait_menu("main")
	client.cmd("devmap dm_fort")
	in_game(client)
	time.sleep(2)
	# Without noclip a player who spawns facing a wall cannot move, and the test cannot tell.
	client.cmd("noclip")
	start = view_position(client)
	client.key_down("w")
	time.sleep(1)
	client.key_up("w")
	expect(distance(start, view_position(client)) > 20, "holding w did not move the player")
	for release_in_menu in (True, False):
		moved = walk_through_menu(client, release_in_menu)
		where = "inside" if release_in_menu else "after"
		expect(moved < 5, f"w released {where} the menu, and the player still moved {moved:.0f} units")


def click_apply(client, menu_file):
	"""Click the Apply button of a System menu, whose highlight item has the same rect."""
	x, y, w, h = menu_rects(menu_file)["ctr_apply_alt"]
	client.click_at(x + w / 2, y + h / 2)


def keep_display(client):
	"""Answer the question after Apply: keep the new display settings."""
	client.wait_menu("display_keep_popmenu", timeout=30)
	client.click("pop_display_keep.menu", "keep")
	client.wait_state(lambda s: "display_keep_popmenu" not in s["visible"], "the keep question closed")
	expect(cvar(client, "ui_displayRevert") == "", "Keep left the old settings to revert to")


def apply_fullscreen(client):
	"""From the main menu: Fullscreen at the desktop's size, YES. Return the log offset."""
	open_system_tab(client, "ctr_display")
	client.click("settings_system.menu", "cvar:ui_windowMode")
	client.click("settings_system.menu", "cvar:ui_resolution")
	click_apply(client, "settings_system.menu")
	client.wait_menu("vid_restart_popmenu")
	start = len(client.log_text())
	client.click("pop_vid_restart.menu", "yes")
	client.wait_log(r"MODE: -2, 1024 x 768 fullscreen", timeout=60, start=start)
	return start


def test_display_tab_applies_the_window_mode_and_resolution(client):
	# The Display tab lists the screens and resolutions that the engine reads from the display
	# (r_availableDisplays, r_availableModes), not the fixed r_mode table of 1.1, whose numbers
	# meant other resolutions in Daemon. Its items change the window only at Apply.
	open_system_tab(client, "ctr_display")
	expect(cvar(client, "ui_windowMode") == "2", "a window shows as another display mode")
	expect(cvar(client, "ui_resolution") == "1024x768", "the 1024x768 window shows as another resolution")
	client.click("settings_system.menu", "cvar:ui_windowMode")
	expect(cvar(client, "ui_windowMode") == "0", "the Display Mode item did not go from Window to Fullscreen")
	client.click("settings_system.menu", "cvar:ui_resolution")
	expect(cvar(client, "ui_resolution") == "desktop", "the Resolution item did not go to Desktop")
	expect(cvar(client, "r_fullscreen") == "0", "a click switched to fullscreen before Apply")
	client.screenshot(os.path.join(SHOTS, "system_display.png"))
	# NO in the confirmation leaves the window as it is: Apply set r_fullscreen, which takes
	# effect at once, and the window went fullscreen at its old size before YES
	click_apply(client, "settings_system.menu")
	client.wait_menu("vid_restart_popmenu")
	expect(cvar(client, "r_fullscreen") == "0", "Apply switched to fullscreen before YES")
	client.click("pop_vid_restart.menu", "no")
	client.wait_menu("system_menu")
	expect((cvar(client, "r_fullscreen"), cvar(client, "r_mode")) == ("0", "-1"), "NO changed the display settings")
	# the choices stay in the menu for the next Apply
	client.click("settings_system.menu", "ctr_display")
	expect((cvar(client, "ui_windowMode"), cvar(client, "ui_resolution")) == ("0", "desktop"),
		"after NO the menu lost the choices")
	click_apply(client, "settings_system.menu")
	client.wait_menu("vid_restart_popmenu")
	start = len(client.log_text())
	client.click("pop_vid_restart.menu", "yes")
	client.wait_log(r"MODE: -2, 1024 x 768 fullscreen", timeout=60, start=start)
	keep_display(client)
	expect(cvar(client, "r_noBorder") == "0", "Fullscreen set r_noBorder")
	# the menus load again after vid_restart, and read the new state
	open_system_tab(client, "ctr_display")
	expect(cvar(client, "ui_windowMode") == "0", "after Apply the menu does not show Fullscreen")
	expect(cvar(client, "ui_resolution") == "desktop", "after Apply the menu does not show Desktop")
	client.click("settings_system.menu", "cvar:ui_windowMode")
	expect(cvar(client, "ui_windowMode") == "1", "the Display Mode item did not go to Borderless Window")
	click_apply(client, "settings_system.menu")
	client.wait_menu("vid_restart_popmenu")
	start = len(client.log_text())
	client.click("pop_vid_restart.menu", "yes")
	client.wait_log(r"MODE: -2, 1024 x 768 fullscreen", timeout=60, start=start)
	keep_display(client)
	expect(cvar(client, "r_noBorder") == "1", "Borderless Window did not set r_noBorder")
	open_system_tab(client, "ctr_display")
	expect(cvar(client, "ui_windowMode") == "1", "after Apply the menu does not show Borderless Window")


def test_ingame_display_tab_applies_fullscreen(client):
	# The in-game System menu has the same Display tab. Its Apply restarts sound and video, for
	# the sound device of the Sound tab, and the game goes on.
	client.wait_menu("main")
	client.cmd("devmap dm_fort")
	in_game(client)
	client.key("Escape")
	client.wait_menu("ingame")
	client.click("ingame.menu", "system")
	client.wait_menu("ingame_system")
	for tab in ("ctr_graphics", "ctr_sound", "ctr_other", "ctr_display"):
		client.click("ingame_system.menu", tab)
		client.screenshot(os.path.join(SHOTS, f"ingame_system_{tab[4:]}.png"))
	expect(cvar(client, "ui_windowMode") == "2", "a window shows as another display mode")
	client.click("ingame_system.menu", "cvar:ui_windowMode")
	expect(cvar(client, "ui_windowMode") == "0", "the Display Mode item did not go from Window to Fullscreen")
	start = len(client.log_text())
	click_apply(client, "ingame_system.menu")
	client.wait_log(r"MODE: -1, 1024 x 768 fullscreen", timeout=60, start=start)
	client.wait_state(lambda s: s["connstate"] == CA_ACTIVE, "back in the game", timeout=60)
	# the question comes over the game, and Keep goes back to playing
	keep_display(client)
	in_game(client)


def test_display_change_reverts_without_an_answer(client):
	# A new display mode can show nothing. After Apply a question asks to keep it, and without
	# an answer the old settings come back after 15 seconds.
	client.wait_menu("main")
	start = apply_fullscreen(client)
	client.wait_menu("display_keep_popmenu", timeout=30)
	expect(cvar(client, "ui_displayRevert") == "0 0 -1 1024 768 0",
		f"the old settings to revert to are {cvar(client, 'ui_displayRevert')!r}")
	client.screenshot(os.path.join(SHOTS, "display_keep.png"))
	text = cvar(client, "ui_displayRevertText")
	asked = time.time()
	shown = re.fullmatch(r"Reverting in (\d+) seconds", text)
	expect(shown and 8 <= int(shown[1]) <= 15, f"the countdown shows {text!r}")
	client.wait_log(r"display settings not kept: back to 0 0 -1 1024 768 0", timeout=30, start=start)
	waited = time.time() - asked
	expect(int(shown[1]) - 2 <= waited <= int(shown[1]) + 2,
		f"the old settings came back {waited:.0f} s after the countdown showed {shown[1]}")
	client.wait_log(r"MODE: -1, 1024 x 768 windowed", timeout=60, start=start)
	client.wait_menu("main", timeout=30)
	expect((cvar(client, "r_fullscreen"), cvar(client, "r_mode"), cvar(client, "ui_displayRevert")) == ("0", "-1", ""),
		"the revert did not restore the settings")
	time.sleep(1)
	expect("display_keep_popmenu" not in client.state()["visible"], "the question came back after the revert")


def test_display_change_reverts_at_escape_and_at_the_next_start(client):
	# Escape answers the question with Revert. A game that ended before an answer, such as one
	# killed with a black screen, starts with the old settings again.
	client.wait_menu("main")
	start = apply_fullscreen(client)
	client.wait_menu("display_keep_popmenu", timeout=30)
	client.key("Escape")
	client.wait_log(r"MODE: -1, 1024 x 768 windowed", timeout=60, start=start)
	expect(cvar(client, "ui_displayRevert") == "", "Escape left the old settings to revert to")
	start = apply_fullscreen(client)
	client.wait_menu("display_keep_popmenu", timeout=30)
	time.sleep(1)  # the settings file is written each frame
	client.proc.kill()
	client.proc.wait(20)
	# the harness sets a window on the command line: the restarted game starts as the killed one
	# left it instead
	with Client("-set", "r_fullscreen", "1", "-set", "r_mode", "-2", name="restarted", home=client.home) as again:
		again.wait_log(r"MODE: -2, 1024 x 768 fullscreen", timeout=60, start=0)
		again.wait_log(r"display settings not kept: back to 0 0 -1 1024 768 0", timeout=60, start=0)
		again.wait_log(r"MODE: -1, 1024 x 768 windowed", timeout=60, start=0)
		again.wait_menu("main", timeout=30)
		expect((cvar(again, "r_fullscreen"), cvar(again, "ui_displayRevert")) == ("0", ""),
			"the restarted game kept the settings that were not kept")


def test_numpad_types_digits_in_text_fields(client):
	# With NumLock on, a keypad key in a text field types its digit and nothing else. The
	# engine sends it as a keypad key (KP_LEFTARROW for 4) and as the character, and the text
	# field also moved the cursor for the keypad key, so "1245" became "1452".
	client.wait_menu("main")
	client.click("main.menu", "settings_button")
	client.wait_menu("setup_menu")
	client.click("settings.menu", "player")
	client.wait_menu("player_menu")
	client.cmd("set name x")
	client.click("settings_player.menu", "namefield")
	client.key("End", "BackSpace", "BackSpace")
	client.key("Num_Lock")
	client.key("KP_1", "KP_2", "KP_4", "KP_5", "KP_0", "KP_3", "KP_6", "KP_7", "KP_8", "KP_9", "KP_Decimal")
	client.key("Num_Lock")
	time.sleep(0.5)
	expect(cvar(client, "name") == "1245036789.", f"numpad 1 2 4 5 0 3 6 7 8 9 . typed {cvar(client, 'name')!r}")


def test_escape_while_a_local_map_loads_keeps_the_game(client):
	# Escape on the connect screen gives up on a server that does not answer, but Daemon names
	# the server of a local game "loopback", not "localhost": Escape during a map change ended
	# the game, and the next Escape opened the quit menu.
	client.wait_menu("main")
	client.cmd("devmap dm_fort")
	in_game(client)
	client.cmd("devmap br_cobber")
	for _ in range(10):
		client.key("Escape")
		time.sleep(0.3)
	state = client.wait_state(lambda s: s["connstate"] == CA_ACTIVE or "main" in s["visible"],
		"the map loaded or the game ended", timeout=60)
	expect(state["connstate"] == CA_ACTIVE, f"Escape during the map change ended the game: {state}")


def test_escape_gives_up_on_a_silent_server(client):
	# A server that does not answer keeps the client on the connect screen; Escape gives up.
	client.wait_menu("main")
	client.cmd("connect 127.0.0.1:27999")
	client.wait_state(lambda s: s["connstate"] > CA_DISCONNECTED, "connecting", timeout=20)
	time.sleep(2)
	client.key("Escape")
	state = client.wait_state(lambda s: s["connstate"] == CA_DISCONNECTED and "main" in s["visible"],
		"back in the main menu", timeout=20)


def test_buy_menu_closes_when_the_player_dies(client):
	# A dead player cannot buy, and the open buy menu kept the keys: Escape only closed it.
	KEYCATCH_CGAME = 1 << 9
	client.wait_menu("main")
	client.cmd("devmap dm_fort")
	in_game(client)
	time.sleep(1)
	client.key("b")
	client.wait_state(lambda s: s["catcher"] & KEYCATCH_CGAME, "the buy menu open", timeout=10)
	client.cmd("kill")
	client.wait_state(lambda s: not s["catcher"] & KEYCATCH_CGAME, "the buy menu closed", timeout=10)
	client.screenshot(os.path.join(SHOTS, "buy_menu_after_death.png"))
	client.key("Escape")
	client.wait_menu("ingame")


def test_display_mode_keeps_the_resolution_over_borderless(client):
	# Borderless Window shows the desktop's size; the resolution chosen before comes back with
	# the next mode. It was lost: Fullscreen at 1280x720, over Borderless to Window, made a
	# window as large as the desktop (seen on a real 1920x1200 screen).
	open_system_tab(client, "ctr_display")
	steps = []
	for _ in range(3):
		client.click("settings_system.menu", "cvar:ui_windowMode")
		steps.append((cvar(client, "ui_windowMode"), cvar(client, "ui_resolution")))
	expect(steps == [("0", "1024x768"), ("1", "desktop"), ("2", "1024x768")],
		f"display mode and resolution at each click: {steps}")


class WebDav:
	"""A WebDAV folder on localhost for the issue reports: it keeps what is uploaded with PUT."""

	def __init__(self):
		import http.server
		import threading
		self.files, self.folders, self.requests = {}, set(), []
		dav = self

		class Handler(http.server.BaseHTTPRequestHandler):
			def log_message(self, *args):
				pass

			def answer(self, code):
				self.send_response(code)
				self.send_header("Content-Length", "0")
				self.end_headers()

			def do_MKCOL(self):
				dav.requests.append(("MKCOL", self.path))
				if self.path in dav.folders:
					return self.answer(405)
				dav.folders.add(self.path)
				self.answer(201)

			def do_PUT(self):
				dav.requests.append(("PUT", self.path))
				dav.files[self.path] = self.rfile.read(int(self.headers["Content-Length"]))
				self.answer(201)

		self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
		self.url = f"http://127.0.0.1:{self.server.server_port}/issues"
		threading.Thread(target=self.server.serve_forever, daemon=True).start()

	def close(self):
		self.server.shutdown()


def screen_difference(a, b, top):
	"""Mean difference of two screenshots per channel (0-255), below the row top."""
	from PIL import Image, ImageChops, ImageStat
	ia, ib = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
	box = (0, top, ia.width, ia.height)
	return sum(ImageStat.Stat(ImageChops.difference(ia.crop(box), ib.crop(box))).mean) / 3


def make_issue(client, text, cancel=False):
	"""Press F12, mark an area, type text and press Enter (or Escape). Return the log offset before."""
	start = len(client.log_text())
	client.key("F12")
	time.sleep(1.5)
	subprocess.run(["xdotool", "mousemove", "300", "300", "mousedown", "1"], env=client.env, check=True)
	time.sleep(0.3)
	subprocess.run(["xdotool", "mousemove", "500", "450"], env=client.env, check=True)
	time.sleep(0.3)
	subprocess.run(["xdotool", "mouseup", "1"], env=client.env, check=True)
	subprocess.run(["xdotool", "type", "--delay", "30", text], env=client.env, check=True)
	time.sleep(0.5)
	client.key("Escape" if cancel else "Return")
	return start


def test_player_name_defaults_to_the_os_user(client):
	# A player who has not chosen a name plays under the name of their user on the computer, not
	# as UnnamedPlayer.
	import getpass
	client.wait_menu("main")
	name = cvar(client, "name")
	expect(name == getpass.getuser(), f"name {name!r}, the OS user is {getpass.getuser()!r}")


@client_args("-set", "name", "Gunslinger")
def test_player_name_keeps_a_chosen_name(client):
	client.wait_menu("main")
	name = cvar(client, "name")
	expect(name == "Gunslinger", f"name {name!r}")


def test_issue_report_freezes_the_screen_and_is_uploaded(client):
	# F12 shows the frame of the moment it was pressed while the report is written, also when the
	# view turns below it. Enter packs the report with the log and system.txt into a ZIP, which
	# goes to issue.uploadURL/<player name>/, or to the folder of the OS user while the player has
	# the default name. A report that could not be uploaded goes with the next one; a cancelled
	# report leaves no files.
	import getpass
	import json
	dav = WebDav()
	try:
		client.wait_menu("main")
		client.cmd("devmap br_cobber")
		in_game(client)
		client.cmd("set name Tester^1Red")
		client.cmd(f'set issue.uploadURL "{dav.url}"')
		time.sleep(1)

		# the frozen frame: the view turns under it, the screen stays
		client.key("F12")
		time.sleep(1.5)
		frozen = client.screenshot(os.path.join(SHOTS, "issue_frozen.png"))
		client.cmd("+left")
		time.sleep(1.5)
		turned = client.screenshot(os.path.join(SHOTS, "issue_frozen_turned.png"))
		client.cmd("-left")
		top = client.height // 8   # below the panel with its blinking caret
		expect(screen_difference(frozen, turned, top) < 0.5,
			f"the screen changed under the report: {screen_difference(frozen, turned, top):.2f}")
		client.key("Escape")
		time.sleep(1)
		client.cmd("+left")
		time.sleep(1)
		client.cmd("-left")
		live = client.screenshot(os.path.join(SHOTS, "issue_after.png"))
		expect(screen_difference(frozen, live, top) > 5, "the view did not turn: the test shows nothing")

		# a report while the server cannot be reached stays, and goes with the next one
		client.cmd('set issue.uploadURL "http://127.0.0.1:1/issues"')
		start = make_issue(client, "first report")
		client.wait_log(r"Could not upload the issue reports", timeout=30, start=start)
		client.cmd(f'set issue.uploadURL "{dav.url}"')
		start = make_issue(client, "second report")
		client.wait_log(r"Issue report uploaded: TesterRed/issue-\S+\.zip(.|\n)*Issue report uploaded", timeout=30, start=start)
		zips = sorted(path for path in dav.files if path.startswith("/issues/TesterRed/"))
		expect(len(zips) == 2, f"uploaded: {sorted(dav.files)}")

		with zipfile.ZipFile(io.BytesIO(dav.files[zips[1]])) as z:
			expect(sorted(z.namelist()) == ["daemon.log.txt", "issue.json", "screenshot.png", "screenshot_marked.png",
				"system.txt"], f"files in the ZIP: {z.namelist()}")
			report = json.loads(z.read("issue.json"))
			expect(report["description"] == "second report" and len(report["marks"]) == 1, f"report: {report}")
			system = z.read("system.txt").decode()
			for line in ("OS: ", "CPU: ", "RAM: ", "GPU: ", "Driver: OpenGL"):
				expect(line in system, f"no {line!r} in system.txt:\n{system}")
			log = z.read("daemon.log.txt").decode()
			expect("OpenGL renderer" in log, "the log in the ZIP has no OpenGL renderer line")
			expect(log.startswith(open(os.path.join(client.home, "daemon.log")).read()[:200]),
				"the log in the ZIP does not begin as daemon.log does")

		# the default name: the folder of the user on the computer
		client.cmd("set name UnnamedPlayer")
		start = make_issue(client, "nameless")
		client.wait_log(r"Issue report uploaded", timeout=30, start=start)
		expect(any(path.startswith(f"/issues/{getpass.getuser()}/") for path in dav.files),
			f"no report of the OS user {getpass.getuser()}: {sorted(dav.files)}")

		# a cancelled report leaves nothing
		count = len(dav.files)
		make_issue(client, "never mind", cancel=True)
		time.sleep(2)
		expect(len(dav.files) == count, "a cancelled report was uploaded")
		left = os.listdir(os.path.join(client.home, "game", "issues"))
		shots = [f for f in os.listdir(os.path.join(client.home, "screenshots")) if "issue" in f]
		expect(not left and not shots, f"files left: {left} {shots}")
		local = sorted(f for f in os.listdir(os.path.join(client.home, "issues")) if f.endswith(".zip"))
		uploaded = open(os.path.join(client.home, "issues", "uploaded.txt")).read().split()
		expect(len(local) == 3 and sorted(uploaded) == local, f"local {local}, uploaded.txt {uploaded}")
	finally:
		dav.close()


TESTS = [(name, fn) for name, fn in globals().items() if name.startswith("test_")]


def main(filters):
	os.makedirs(SHOTS, exist_ok=True)
	selected = [(n, f) for n, f in TESTS if not filters or any(x in n for x in filters)]
	failed = []
	skipped = 0
	for name, fn in selected:
		requires = getattr(fn, "requires", None)
		if requires and not os.path.exists(requires):
			skipped += 1
			print(f"SKIP  {name}  (no {requires})")
			continue
		start = time.time()
		try:
			with Client(*getattr(fn, "client_args", ()), name=name, size=getattr(fn, "client_size", None)) as client:
				try:
					fn(client)
				except Exception:
					client.screenshot(os.path.join(SHOTS, name + ".fail.png"))
					raise
			print(f"PASS  {name}  ({time.time() - start:.0f}s)")
		except TestFailure as e:
			failed.append(name)
			print(f"FAIL  {name}  ({time.time() - start:.0f}s)\n      {e}")
		except Exception:
			failed.append(name)
			print(f"ERROR {name}\n{traceback.format_exc()}")
	print(f"\n{len(selected) - len(failed) - skipped} passed, {len(failed)} failed, {skipped} skipped")
	return 1 if failed else 0


if __name__ == "__main__":
	sys.exit(main(sys.argv[1:]))
