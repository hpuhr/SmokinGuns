#!/bin/sh
# Bot matches for weapon balance: every bot spawns with one random weapon (g_balanceTest 1), and
# every kill is logged with both weapons, the distance and indoors/outdoors.
# One free-for-all server per map, sped up with timescale, at the lowest CPU priority.
#   tests/server/balance-test.sh <label> [weapons file] [wall seconds per map] [parallel servers]
# Environment: SKILL (bot skill 1-5, default 4), BOTS (12), TIMESCALE (32), MAPS, PORT (28100).
# The weapons file is a g_weaponConfig value, e.g. weapons-new.cfg; leave it out or give ""
# for the shipped configs/weapons.cfg. Results: build/sgpx/balancetest/<label>/<map>/games.log;
# evaluate with tools/balance_stats.py.
set -u
REPO=$(cd "$(dirname "$0")/../.." && pwd)
BUILD=$REPO/build/sgpx
LABEL=${1:?label}
CONFIG=${2:-}
SECS=${3:-60}
PARALLEL=${4:-6}
TIMESCALE=${TIMESCALE:-32}
BOTS=${BOTS:-12}
SKILL=${SKILL:-4}   # bot skill, 1 to 5
MAPS=${MAPS:-"dm_alamo_2 dm_backwater dm_canyon dm_coyotebluff dm_dawnfort dm_dry dm_fort
	dm_ghosttown dm_hangemhigh dm_lago dm_lake dm_mine dm_newtown dm_nonamecity dm_sancuchillo
	dm_station dm_steamboat dm_tillian dm_train"}
OUT=$BUILD/balancetest/$LABEL

"$REPO/run-sgpx.sh" links   # creates the pk3 links
rm -rf "$OUT"; mkdir -p "$OUT"

run_map() {
	map=$1 port=$2
	home=$OUT/$map; mkdir -p "$home"
	# devmap: timescale is a cheat cvar, and "map" turns cheats off
	timeout -s INT "$SECS" nice -n 19 "$BUILD/daemonded" -homepath "$home" \
		-set server.private 1 -set net_port "$port" -set fs_legacypaks 1 \
		-set fs_basepak smokinguns/sgpx -set vm.sgame.type 3 -set g_log games.log \
		-set g_weaponConfig "$CONFIG" -set g_balanceTest 1 -set g_spSkill "$SKILL" \
		-set bot_minplayers "$BOTS" -set fraglimit 0 -set timelimit 0 -set g_gametype 0 \
		+devmap "$map" +set timescale "$TIMESCALE" > "$home/server.log" 2>&1 < /dev/null
	log=$(find "$home" -name games.log)
	[ -n "$log" ] && mv "$log" "$home/games.log"
	echo "$map: $(grep -c BalanceKill "$home/games.log" 2>/dev/null || echo 0) kills"
}

port=${PORT:-28100}
running=0
for map in $MAPS; do
	port=$((port + 1))
	run_map "$map" "$port" &
	running=$((running + 1))
	if [ "$running" -ge "$PARALLEL" ]; then
		wait
		running=0
	fi
done
wait
