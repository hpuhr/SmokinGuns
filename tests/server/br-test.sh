#!/bin/sh
# Bank robbery with bots only: one server per map, sped up with timescale, at the lowest CPU
# priority. Writes what happens to the bank to the game log ("BankRobbery: ..." lines: safes
# opened, bags taken, escapes, how each round ended); evaluate with tools/br_stats.py.
#   tests/server/br-test.sh <label> [wall seconds per map] [parallel servers]
# Environment: BOTS (per team, 3), SKILL (bot skill 1-5, 4), TIMESCALE (32), ROUNDTIME (minutes,
# 4: g_roundtime), MAPS, PORT (28300), DECISIONS (bot_decisionlog, 0),
# LADDERS (1: the bot files of build/hdpkg/smokinguns/sgbots_src.dpkdir if there; 0: 1.1's),
# MAPPAK (1: the rebuilt map of build/hdpkg/smokinguns/sgmap<name>_src.dpkdir if there; 0: 1.1's).
# Results: build/sgpx/brtest/<label>/<map>/games.log.
set -u
REPO=$(cd "$(dirname "$0")/../.." && pwd)
BUILD=$REPO/build/sgpx
LABEL=${1:?label}
SECS=${2:-90}
PARALLEL=${3:-6}
TIMESCALE=${TIMESCALE:-32}
BOTS=${BOTS:-3}
SKILL=${SKILL:-4}
MAPS=${MAPS:-"br_cobber br_comanchecanyon br_coyotebluff br_durango br_elpaso br_farm
	br_hangemhigh br_lago br_lake br_mexico br_nonamecity br_santacruz br_train"}
OUT=$BUILD/brtest/$LABEL

"$REPO/run-sgpx.sh" links   # creates the pk3 links
rm -rf "$OUT"
mkdir -p "$OUT"

# $BOTS bots on each team, added by name (see balance-test.sh: no bot_minplayers with timescale)
NAMES="Clint Sentenza Unknown ManWithNoName Tuco TheMexican Jane Oakley"
ADDBOTS=""
i=0
while [ "$i" -lt $((BOTS * 2)) ]; do
	name=$(echo $NAMES | cut -d' ' -f$((i % 8 + 1)))
	team=red; [ $((i % 2)) = 1 ] && team=blue
	ADDBOTS="$ADDBOTS +addbot $name $SKILL $team 0 $name$i"
	i=$((i + 1))
done

HD=$REPO/build/hdpkg/smokinguns
BOTPAK=""
[ "${LADDERS:-1}" = 1 ] && [ -d "$HD/sgbots_src.dpkdir" ] && BOTPAK="smokinguns/sgbots"

run_map() {
	map=$1 port=$2
	home=$OUT/$map; mkdir -p "$home"
	# the rebuilt map of build/hdpkg (br_alamo_2: sgmapalamo2), with its own bot file, as players get it
	paks=$BOTPAK
	mappak=sgmap$(echo "${map#*_}" | tr -d _)
	[ "${MAPPAK:-1}" = 1 ] && [ -d "$HD/${mappak}_src.dpkdir" ] && paks="$paks smokinguns/$mappak"
	paks=${paks# }
	set --
	[ -n "$paks" ] && set -- -pakpath "$REPO/build/hdpkg" -set fs_extrapaks "$paks"
	# devmap: timescale is a cheat cvar. g_gametype 5: bank robbery
	timeout --foreground -s INT -k 10 "$SECS" nice -n 19 "$BUILD/daemonded" -homepath "$home" \
		-set server.private 1 -set net_port "$port" -set fs_legacypaks 1 \
		-set fs_basepak smokinguns/sgpx -set vm.sgame.type 3 -set g_log games.log \
		"$@" -set g_botLog 1 -set bot_decisionlog "${DECISIONS:-0}" \
		-set bot_minplayers 0 -set g_gametype 5 -set g_roundtime "${ROUNDTIME:-4}" \
		-set fraglimit 0 -set timelimit 0 -set scorelimit 0 -set g_teamAutoJoin 0 \
		+devmap "$map" $ADDBOTS +set timescale "$TIMESCALE" > "$home/server.log" 2>&1 < /dev/null
	log=$(find "$home" -name games.log)
	[ -n "$log" ] && [ "$log" != "$home/games.log" ] && mv "$log" "$home/games.log"
	echo "$map: $(grep -c 'BankRobbery: round' "$home/games.log" 2>/dev/null || echo 0) rounds"
}

port=${PORT:-28300}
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
