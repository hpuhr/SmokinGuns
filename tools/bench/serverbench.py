#!/usr/bin/env python3
"""Compare the load of the dedicated servers of several bundles, with bots.

  tools/bench/serverbench.py [--maps dm_fort,dm_newtown] [--bots 8] [--seconds 45] [--gametype 0] bundle...

The servers of all bundles play the same map at the same time, each on two CPU cores of its own, so
they meet the same conditions; the next map moves each one to other cores. The numbers per bundle:
the CPU time of the server and its game module per server frame, and how long the frames took, in ms.
A frame that takes longer than its share of a second (25 ms at 40 frames per second) is late."""

import argparse
import glob
import os
import re
import subprocess
import tempfile
import time

TICK = os.sysconf("SC_CLK_TCK")
# the bots of botfiles; more than these play under another name
BOTS = "Clint Sentenza Unknown ManWithNoName Tuco TheMexican Jane Oakley".split()
FRAME = re.compile(r"frame:(\d+) all:\s*(\d+)")


def tree(pid):
	"""The process and all its children."""
	children = {}
	for stat in glob.glob("/proc/[0-9]*/stat"):
		try:
			fields = open(stat).read().rsplit(")", 1)[1].split()
		except OSError:
			continue
		children.setdefault(int(fields[1]), []).append(int(stat.split("/")[2]))
	found, todo = [], [pid]
	while todo:
		found.append(todo.pop())
		todo += children.get(found[-1], [])
	return found


def cpu_ms(pid):
	total = 0
	for p in tree(pid):
		fields = open(f"/proc/{p}/stat").read().rsplit(")", 1)[1].split()
		total += int(fields[11]) + int(fields[12])
	return total * 1000 / TICK


def start(bundle, map_name, args, port, cores, home):
	hd = " ".join("smokinguns/" + os.path.basename(p)[:-4].rsplit("_", 1)[0]
		for p in sorted(glob.glob(f"{bundle}/hd/smokinguns/*.dpk")))
	log = open(os.path.join(home, "server.log"), "w")
	command = ["taskset", "-c", cores, f"{bundle}/daemonded", "-libpath", bundle, "-homepath", home,
		"-set", "fs_legacypaks", "1", "-set", "fs_basepak", "smokinguns/sgpx", "-set", "server.private", "1",
		"-pakpath", f"{bundle}/hd", "-set", "fs_extrapaks", hd, "-set", "net_port", str(port),
		"-set", "bot_minplayers", "0", "-set", "sv_maxclients", "24", "-set", "g_gametype", str(args.gametype),
		"-set", "timelimit", "0", "-set", "fraglimit", "0", "-set", "logs.suppression.enabled", "0", "+set", "com_speeds", "1", "+map", map_name]
	for i in range(args.bots):
		team = "free" if args.gametype < 3 else ("red", "blue")[i % 2]
		command += ["+addbot", BOTS[i % len(BOTS)], "3", team, "0", f"{BOTS[i % len(BOTS)]}{i}"]
	return subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)


def bots_in(log):
	return len(set(re.findall(r"ClientBegin: (\d+)", log)))


def main():
	parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
	parser.add_argument("bundles", nargs="+")
	parser.add_argument("--maps", default="dm_fort,dm_newtown")
	parser.add_argument("--bots", type=int, default=8)
	parser.add_argument("--seconds", type=int, default=45)
	parser.add_argument("--gametype", type=int, default=0)
	parser.add_argument("--slots", help="pairs of cores to use, e.g. 0,1,2; for a second run at the same time")
	parser.add_argument("--port", type=int, default=28500, help="UDP port of the first server")
	args = parser.parse_args()
	bundles = [os.path.abspath(b) for b in args.bundles]
	cores = os.cpu_count() // 2   # with two threads per core, N and N + cores are the same core
	slots = [f"{c},{c + 1},{c + cores},{c + 1 + cores}" for c in range(0, cores - 1, 2)]
	if args.slots:
		slots = [slots[int(s)] for s in args.slots.split(",")]
	if len(bundles) > len(slots):
		raise SystemExit(f"only {len(slots)} servers fit on this PC at the same time")

	for round_, map_name in enumerate(args.maps.split(",")):
		with tempfile.TemporaryDirectory(prefix="sgserver-") as folder:
			servers = []
			for i, bundle in enumerate(bundles):
				home = os.path.join(folder, str(i))
				os.mkdir(home)
				slot = slots[(i + round_) % len(slots)]
				servers.append((bundle, home, start(bundle, map_name, args, args.port + i, slot, home)))
			read = lambda home: open(os.path.join(home, "server.log"), errors="replace").read()
			try:
				deadline = time.time() + 90
				while any(bots_in(read(home)) < args.bots for _, home, _ in servers):
					if time.time() > deadline or any(p.poll() is not None for _, _, p in servers):
						for bundle, home, p in servers:
							print(f"{os.path.basename(bundle)}: exit code {p.poll()}, {bots_in(read(home))} bots")
							print("\n".join(l for l in read(home).splitlines() if not FRAME.search(l))[-1500:])
						raise SystemExit("the servers did not get their bots")
					time.sleep(0.5)
				time.sleep(5)
				before = [(cpu_ms(p.pid), len(read(home)), time.time()) for _, home, p in servers]
				time.sleep(args.seconds)
				for (bundle, home, p), (cpu, offset, then) in zip(servers, before):
					used, wall = cpu_ms(p.pid) - cpu, time.time() - then
					text = read(home)[offset:]
					frames = sorted(int(m.group(2)) for m in FRAME.finditer(text))
					if not frames:
						raise SystemExit(f"no frame times in the log of {bundle}")
					n = len(frames)
					print(f"{map_name:18} {args.bots:2} bots  {os.path.basename(bundle):22} "
						f"cpu/frame {used / n:5.2f}  cpu {used / wall / 10:4.1f}% of a core  {n / wall:4.1f} fps  "
						f"frame mean {sum(frames) / n:5.2f}  99% {frames[int(n * 0.99)]:3}  max {frames[-1]:3}  "
						f"late {sum(f > 1000 * wall / n for f in frames)} of {n}", flush=True)
			finally:
				for _, _, p in servers:
					p.terminate()
				for _, _, p in servers:
					try:
						p.wait(10)
					except subprocess.TimeoutExpired:
						p.kill()


if __name__ == "__main__":
	main()
