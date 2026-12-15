#!/usr/bin/env python3
"""Menu tests for the Smokin' Guns Daemon port.

Each test starts a headless client (see sgclient.py), drives it with console
commands and mouse clicks, and checks the UI state that the ui_menus command
prints. Screenshots of failures go to build/sgpx/menutest.

	tests/menus/test_menus.py              run all tests
	tests/menus/test_menus.py main ingame  run the tests whose names contain "main" or "ingame"

Set SGUI_KEEP=1 to keep each client's homepath and log.
"""

import os
import sys
import time
import traceback

from sgclient import BUILD, Client, TestFailure, mean_brightness

CA_DISCONNECTED = 1
CA_ACTIVE = 8
KEYCATCH_UI = 1 << 7
SHOTS = os.path.join(BUILD, "menutest")


def expect(condition, message):
	if not condition:
		raise TestFailure(message)


def in_game(client, timeout=60):
	"""Wait until the client plays a map with no menu open."""
	return client.wait_state(
		lambda s: s["connstate"] == CA_ACTIVE and not s["visible"] and not s["catcher"] & KEYCATCH_UI,
		"playing with no menu open", timeout)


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
	for button, menu in [
		("joinserver_button", "joinserver"),
		("createserver_button", "createserver"),
		("settings_button", "settings"),
	]:
		client.wait_menu("main")
		client.click("main.menu", button)
		client.wait_menu(menu)
		client.key("Escape")


TESTS = [(name, fn) for name, fn in globals().items() if name.startswith("test_")]


def main(filters):
	os.makedirs(SHOTS, exist_ok=True)
	selected = [(n, f) for n, f in TESTS if not filters or any(x in n for x in filters)]
	failed = []
	for name, fn in selected:
		start = time.time()
		try:
			with Client(name=name) as client:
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
	print(f"\n{len(selected) - len(failed)} passed, {len(failed)} failed")
	return 1 if failed else 0


if __name__ == "__main__":
	sys.exit(main(sys.argv[1:]))
