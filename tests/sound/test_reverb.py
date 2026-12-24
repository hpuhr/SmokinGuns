#!/usr/bin/env python3
"""The game selects a reverb from the surroundings of the player, and the player's own sounds have it.

Usage: test_reverb.py [map ...]. The sound goes to a file, not to the speakers."""

import os
import re
import sys
import tempfile
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "menus"))
from sgclient import Client

# map: (place, x, y, z of the feet, presets that suit it)
PLACES = {
	"dm_mine": [
		("tunnel of the mine", -696, 752, -319, ("stonecorridor", "cave")),
		("wide part of the mine", -344, 840, -318, ("stonecorridor", "cave")),
		("room of a house", 464, 2400, 32, ("wooden_smallroom", "wooden_mediumroom")),
		("street", 1120, 2096, 25, ("city_streets",)),
	],
	"br_comanchecanyon": [("cave", 89, -692, -319, ("cave",))],
	"dm_lake": [("wide land", 1216, 1592, 464, ("outdoors_valley", "outdoors_rollingplains"))],
	"dm_fort": [("yard of the fort", -656, -1744, -32, ("city_streets",)),
		("room of the fort", -472, -1216, -32, ("wooden_smallroom", "wooden_mediumroom"))],
	"dm_steamboat": [("cabin", 104, 1312, 41, ("wooden_smallroom", "wooden_mediumroom"))],
}

# a map without ambient sounds, which would cover the echo
QUIET_MAP = "dm_fort"

RATE = 48000


def samples(path, first=0):
	"""The recording so far, mono, from the frame first. The writer fills in the header only at the end."""
	with open(path, "rb") as f:
		f.seek(0, 2)
		size = f.tell()
		f.seek(0)
		start = f.read(4096).index(b"data") + 8
		f.seek(start + first * 4)
		data = f.read((size - start) // 4 * 4 - first * 4)
	return np.frombuffer(data, "<i2").reshape(-1, 2).mean(axis=1)


def pull_trigger(client, wav, seconds):
	"""Returns the recording from just before the trigger."""
	first = len(samples(wav))
	client.cmd("+attack")
	time.sleep(0.1)
	client.cmd("-attack")
	time.sleep(seconds)
	return samples(wav, first)


def echo_of_click(client, wav):
	"""The loudness of 0.2 to 0.8 s after the click of the empty gun, in dB relative to the click."""
	time.sleep(1.2)
	s = pull_trigger(client, wav, 1.5)
	peak = int(np.abs(s).argmax())
	def rms(a, b):
		return float(np.sqrt(np.mean(s[peak + int(a * RATE):peak + int(b * RATE)] ** 2))) + 1e-3
	return 20 * np.log10(rms(0.2, 0.8) / rms(0, 0.05))


def main(maps):
	with tempfile.TemporaryDirectory(prefix="sgreverb-") as folder:
		return check(maps, os.path.join(folder, "sound.wav"))


def check(maps, wav):
	failures = 0
	with Client("-set", "audio.volume.music", "0", "-set", "cg_debugReverb", "1", size=(320, 240), record=wav) as c:
		for name in maps:
			start = len(c.log_text())
			c.cmd("devmap " + name)
			c.wait_log(r"reverb: \S+", timeout=60, start=start)
			time.sleep(1)
			c.cmd("team f")
			time.sleep(2)
			for place, x, y, z, presets in PLACES[name]:
				c.cmd(f"setviewpos {x} {y} {z} 0")
				time.sleep(1.5)
				chosen = re.findall(r"reverb: (\S+) [\d.]+", c.log_text())[-1]
				ok = chosen in presets
				failures += not ok
				print(f"{'ok  ' if ok else 'FAIL'} {name}, {place}: {chosen}", flush=True)
			if name == QUIET_MAP:
				# The shots have an echo in their sound files, the click of the empty gun has none.
				for _ in range(12):
					if 500 < np.abs(pull_trigger(c, wav, 0.6)).max() < 8000:
						break
				echo = {}
				for intensity in ("1", "0"):
					c.cmd("audio.reverbIntensity " + intensity)
					echo[intensity] = echo_of_click(c, wav)
				ok = echo["1"] > -50 and echo["0"] < -65
				failures += not ok
				print(f"{'ok  ' if ok else 'FAIL'} {name}: the click of the empty gun echoes at {echo['1']:.0f} dB,"
					f" with the Reverb slider at 0 at {echo['0']:.0f} dB", flush=True)
	return failures


if __name__ == "__main__":
	sys.exit(1 if main(sys.argv[1:] or list(PLACES)) else 0)
