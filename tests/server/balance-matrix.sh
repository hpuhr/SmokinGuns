#!/bin/sh
# Balance test over a grid: every weapons file x bot count x bot skill, every deathmatch map,
# as one queue of single-map servers ($PARALLEL at a time). Results per combination in
# build/sgpx/balancetest/<label>-b<bots>-s<skill>/; evaluate with tools/balance_stats.py.
#   tests/server/balance-matrix.sh [wall seconds per map] [parallel servers]
# Environment: CONFIGS ("label:file ..." with an empty file for configs/weapons.cfg),
# BOT_COUNTS ("4 6 8"), SKILLS ("2 4 5"), TIMESCALE (64), MAPS (all deathmatch maps),
# OPEN_MAPS and OPEN_WEIGHT: the maps with the most fights beyond 40 m are played OPEN_WEIGHT
# times, as bots fight at shorter range than humans.
# QUICK=1, for head-to-head tests of a bot behaviour (TACTICS=2 and the like): 8 bots at skill 5,
# every map once, 16 servers at a time, the combination with by far the most kills per wall
# second (round rt2: 23,000 kills against 2,300 for 4 bots at skill 2). With 80 s a server it
# took 160 s on crunch for 14,000 kills, 8,000 fights between even and odd bots (+-1.1 points),
# against 23 minutes for the full grid.
# The servers stay in the script's process group: kill -- -<its pgid> stops them all.
set -u
if [ "${QUICK:-0}" = 1 ]; then
	BOT_COUNTS=${BOT_COUNTS:-8} SKILLS=${SKILLS:-5} OPEN_WEIGHT=${OPEN_WEIGHT:-1}
	set -- "${1:-80}" "${2:-16}"
fi
REPO=$(cd "$(dirname "$0")/../.." && pwd)
SECS=${1:-180}
PARALLEL=${2:-14}
CONFIGS=${CONFIGS:-"old:weapons-11.cfg new:"}
BOT_COUNTS=${BOT_COUNTS:-"4 6 8"}
SKILLS=${SKILLS:-"2 4 5"}
export TIMESCALE=${TIMESCALE:-64}
MAPS=${MAPS:-"dm_alamo_2 dm_backwater dm_canyon dm_coyotebluff dm_dawnfort dm_dry dm_fort
	dm_ghosttown dm_hangemhigh dm_lago dm_lake dm_mine dm_newtown dm_nonamecity dm_sancuchillo
	dm_station dm_steamboat dm_tillian dm_train"}
OPEN_MAPS=${OPEN_MAPS:-"dm_lake dm_backwater dm_nonamecity dm_station"}
OPEN_WEIGHT=${OPEN_WEIGHT:-3}
n=2
while [ "$n" -le "$OPEN_WEIGHT" ]; do
	for m in $OPEN_MAPS; do MAPS="$MAPS $m@$n"; done
	n=$((n + 1))
done

"$REPO/run-sgpx.sh" links
jobs=$REPO/build/sgpx/balancetest/matrix.jobs
mkdir -p "$(dirname "$jobs")"; : > "$jobs"
port=28100
for c in $CONFIGS; do
	label=${c%%:*} file=${c#*:}
	for b in $BOT_COUNTS; do
		for s in $SKILLS; do
			rm -rf "$REPO/build/sgpx/balancetest/$label-b$b-s$s"
			for m in $MAPS; do
				port=$((port + 1))
				echo "$label-b$b-s$s|$file|$b|$s|$m|$port" >> "$jobs"
			done
		done
	done
done
echo "$(wc -l < "$jobs") servers of $SECS s, $PARALLEL at a time"

# one line per server: label|file|bots|skill|map|port
tr '\n' '\0' < "$jobs" | xargs -0 -P "$PARALLEL" -I{} sh -c '
	IFS="|" read -r label file bots skill map port <<JOB
{}
JOB
	KEEP=1 BOTS=$bots SKILL=$skill PORT=$((port - 1)) MAPS=$map \
		"$0/tests/server/balance-test.sh" "$label" "$file" "$1" 1 | sed "s|^|$label |"
' "$REPO" "$SECS"
