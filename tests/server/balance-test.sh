#!/bin/sh
# Bot matches for weapon balance: every bot spawns with one random weapon (g_balanceTest 1), and
# every kill is logged with both weapons, the distance and indoors/outdoors.
# One free-for-all server per map, sped up with timescale, at the lowest CPU priority.
#   tests/server/balance-test.sh <label> [weapons file] [wall seconds per map] [parallel servers]
# Environment: SKILL (bot skill 1-5, default 4), BOTS (6), TIMESCALE (32), MATCH_MINUTES (5),
# MAPS, PORT (28100), BALANCE (1; 0 for plain deathmatch, where bots buy their weapons),
# TACTICS (bot_tactics: 0 default, 1 bots fight near cover, 2 only those with an even client number),
# RANGEWEAPON (bot_rangeweapon: 1 default, the weapon by the enemy's distance; 2 even clients only; 0),
# KEEPOFF (bot_keepoff: 1 default, pistols and rifles keep out of shotgun reach; 2 even clients only; 0),
# RETREAT (bot_retreat: 1 default, wounded bots fall back to cover; 2 even clients only; 0),
# BOTSKILLS (g_botSkillConfig: a bot skill file, e.g. one in configs/ of the package),
# DECISIONS (bot_decisionlog: 0 default; 1 logs what bots decide, for tools/bot_decisions.py;
# 2 also a BotTrace line per bot and frame: weapon choice, movement, firing, for one short round),
# LADDERS (1: the bot files with ladders of build/hdpkg/smokinguns/sgbots_src.dpkdir if there; 0: 1.1's).
# Each match restarts the same map with the same bots. A map given as map@n is played once
# more, with its results in <map>-n.
# The weapons file is a g_weaponConfig value, e.g. weapons-11.cfg; leave it out or give ""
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
BOTS=${BOTS:-6}
SKILL=${SKILL:-4}   # bot skill, 1 to 5
MATCH_MINUTES=${MATCH_MINUTES:-5}
MAPS=${MAPS:-"dm_alamo_2 dm_backwater dm_canyon dm_coyotebluff dm_dawnfort dm_dry dm_fort
	dm_ghosttown dm_hangemhigh dm_lago dm_lake dm_mine dm_newtown dm_nonamecity dm_sancuchillo
	dm_station dm_steamboat dm_tillian dm_train"}
OUT=$BUILD/balancetest/$LABEL

# KEEP=1 (balance-matrix.sh): the links exist, and other maps of this label may be in $OUT
if [ "${KEEP:-0}" != 1 ]; then
	"$REPO/run-sgpx.sh" links   # creates the pk3 links
	rm -rf "$OUT"
fi
mkdir -p "$OUT"

# Exactly $BOTS bots, added by name. Keep games small: with many players, fast-firing guns
# profit from the crowd. bot_minplayers is no use: bot_minplayers adds or removes bots by game time but runs
# their addbot commands per real frame, so with timescale it ends up with too few or too many.
# There are 8 bot definitions; past them the names repeat under another name.
NAMES="Clint Sentenza Unknown ManWithNoName Tuco TheMexican Jane Oakley"
ADDBOTS=""
i=0
while [ "$i" -lt "$BOTS" ]; do
	name=$(echo $NAMES | cut -d' ' -f$((i % 8 + 1)))
	ADDBOTS="$ADDBOTS +addbot $name $SKILL free 0 $name$i"
	i=$((i + 1))
done

# the bot files with ladders (tools/maps/ladder_aas.py), if built
BOTPAK=""
[ "${LADDERS:-1}" = 1 ] && [ -d "$REPO/build/hdpkg/smokinguns/sgbots_src.dpkdir" ] &&
	BOTPAK="-pakpath $REPO/build/hdpkg -set fs_extrapaks smokinguns/sgbots"

run_map() {
	map=${1%@*} port=$2
	home=$OUT/$(echo "$1" | tr @ -); mkdir -p "$home"
	# devmap: timescale is a cheat cvar, and "map" turns cheats off. With the game module in the
	# server process, a crash in it hangs the server, so kill it if SIGINT doesn't end it.
	timeout --foreground -s INT -k 10 "$SECS" nice -n 19 "$BUILD/daemonded" -homepath "$home" \
		-set server.private 1 -set net_port "$port" -set fs_legacypaks 1 \
		-set fs_basepak smokinguns/sgpx -set vm.sgame.type 3 -set g_log games.log \
		$BOTPAK \
		-set g_weaponConfig "$CONFIG" -set g_balanceTest "${BALANCE:-1}" -set g_botLog 1 \
		-set bot_tactics "${TACTICS:-0}" -set bot_keepoff "${KEEPOFF:-1}" \
		-set g_botSkillConfig "${BOTSKILLS:-}" -set bot_decisionlog "${DECISIONS:-0}" -set bot_retreat "${RETREAT:-1}" \
		-set bot_rangeweapon "${RANGEWEAPON:-1}" \
		-set bot_minplayers 0 -set g_gametype 0 -set fraglimit 0 \
		-set timelimit "$MATCH_MINUTES" -set nextmap "map_restart 0" \
		+devmap "$map" $ADDBOTS +set timescale "$TIMESCALE" > "$home/server.log" 2>&1 < /dev/null
	log=$(find "$home" -name games.log)
	[ -n "$log" ] && mv "$log" "$home/games.log"
	echo "$1: $(grep -c BalanceKill "$home/games.log" 2>/dev/null || echo 0) kills"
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
