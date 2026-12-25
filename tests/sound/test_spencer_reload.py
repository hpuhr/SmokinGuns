#!/usr/bin/env python3
"""The Spencer's reload clicks once for each of the seven cartridges, as the hand pushes them in.

The sound goes to a file, not to the speakers."""

import os
import sys
import tempfile
import time
import wave

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "menus"))
from sgclient import Client
from test_menus import in_game
from test_reverb import RATE, samples

CLICK = os.path.join(os.path.dirname(os.path.abspath(__file__)),
	"../../pkg/smokinguns/sgpx_src.dpkdir/sound/weapons/spencer_load.wav")
ROUNDS = 7
STEP = 0.425  # seconds from one cartridge to the next


def clicks(sound):
	"""Times at which the click of spencer_load.wav is in the sound."""
	with wave.open(CLICK) as f:
		click = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(float)
		times = np.arange(int(len(click) * RATE / f.getframerate())) * f.getframerate() / RATE
	click = np.interp(times, np.arange(len(click)), click)
	size = 1 << int(np.ceil(np.log2(len(sound) + len(click))))
	match = np.fft.irfft(np.fft.rfft(sound, size) * np.conj(np.fft.rfft(click, size)), size)[:len(sound) - len(click)]
	power = np.convolve(sound ** 2, np.ones(len(click)), "valid")[:len(match)]
	match = np.abs(match) / np.sqrt(np.maximum(power, 1) * (click ** 2).sum())  # 1: the click and nothing else
	found = []
	while match.max() > 0.35:
		at = int(match.argmax())
		found.append(at / RATE)
		match[max(at - RATE // 5, 0):at + RATE // 5] = 0
	return sorted(found)


def main():
	wav = os.path.join(tempfile.mkdtemp(prefix="sgsound-"), "spencer.wav")
	with Client(name="spencer", size=(320, 240), record=wav) as client:
		client.wait_menu("main")
		client.cmd("set audio.volume.music 0")
		client.cmd("set g_gametype 0")
		client.cmd("devmap dm_fort")
		in_game(client)
		client.cmd("team free")
		time.sleep(3)
		client.cmd("give Spencer Carbine")
		client.cmd("give ammo")
		client.cmd("weapon 3")
		time.sleep(2)
		for _ in range(2):  # the first press only confirms the chosen weapon
			client.cmd("+attack")
			time.sleep(0.5)
			client.cmd("-attack")
			time.sleep(1.5)
		time.sleep(2)  # the echo of the shot
		first = len(samples(wav))
		client.cmd("+button5")
		time.sleep(0.3)
		client.cmd("-button5")
		time.sleep(7)
		times = clicks(samples(wav, first))
	print("clicks at", " ".join(f"{t:.2f}" for t in times))
	# the start sound has the same click, at the shutter
	rounds = times[1:]
	gaps = np.diff(rounds)
	good = len(rounds) == ROUNDS and abs(gaps.mean() - STEP) < 0.03 and abs(gaps - STEP).max() < 0.15
	print(f"{'PASS' if good else 'FAIL'}  {len(rounds)} cartridges" + (f", {gaps.mean():.3f} s apart" if len(gaps) else ""))
	return 0 if good else 1


if __name__ == "__main__":
	sys.exit(main())
