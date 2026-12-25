#!/bin/sh
# Loads every map of the fan map packages (tools/maps/fanmaps.py) in a server with bots, sped up
# with timescale: does the map load, is its bot file accepted, do the bots fight and rob.
#   tests/server/fanmaps-test.sh [wall seconds per map] [parallel servers] [map ...]
# Environment: PORT (28400), TIMESCALE (16), BOTS (6). Results: build/sgpx/fantest/<map>/.
set -u
REPO=$(cd "$(dirname "$0")/../.." && pwd)
BUILD=$REPO/build/sgpx
HD=$REPO/build/hdpkg/smokinguns
OUT=$BUILD/fantest
SECS=${1:-30}
PARALLEL=${2:-6}
[ $# -gt 2 ] && shift 2 || set --
WANT=" $* "

"$REPO/run-sgpx.sh" links
mkdir -p "$OUT"

run_map() {
	map=$1 pak=$2 port=$3
	home=$OUT/$map; rm -rf "$home"; mkdir -p "$home"
	# bank robbery, a duel, or everyone against everyone
	case $map in br_*) type=5 ;; du_*) type=1 ;; *) type=0 ;; esac
	bots="" i=0
	for name in Clint Sentenza Unknown ManWithNoName Tuco TheMexican Jane Oakley; do
		[ "$i" -ge "${BOTS:-6}" ] && break
		team=free
		[ "$type" = 5 ] && { team=red; [ $((i % 2)) = 1 ] && team=blue; }
		bots="$bots +addbot $name 4 $team 0 $name$i"
		i=$((i + 1))
	done
	timeout --foreground -s INT -k 10 "$SECS" nice -n 19 "$BUILD/daemonded" -homepath "$home" \
		-pakpath "$REPO/build/hdpkg" -set fs_extrapaks "smokinguns/$pak" \
		-set server.private 1 -set net_port "$port" -set fs_legacypaks 1 \
		-set fs_basepak smokinguns/sgpx -set vm.sgame.type 3 -set g_log games.log \
		-set g_botLog 1 -set bot_decisionlog 1 -set bot_minplayers 0 -set g_gametype $type -set g_roundtime 4 \
		-set fraglimit 0 -set timelimit 0 -set scorelimit 0 -set g_teamAutoJoin 0 \
		+devmap "$map" $bots +set timescale "${TIMESCALE:-16}" > "$home/server.log" 2>&1 < /dev/null
	log=$(find "$home" -name games.log)
	[ -n "$log" ] && [ "$log" != "$home/games.log" ] && mv "$log" "$home/games.log"
	touch "$home/games.log"
	count() { grep -ciE "$1" "$home/games.log"; }
	bad=$(grep -iE 'crashed|error:|out of date|not loaded' "$home/server.log" | grep -vE 'Invalid filename|BotConstructChat' | sort | uniq -c | sort -rn | head -3 | cut -c1-150)
	grep -q "loaded maps/$map.aas" "$home/server.log" || bad="$bad
      bot file not loaded"
	printf '%-20s kills %4d (falls and hazards %3d) rounds %3d safes %3d escapes %3d\n%s' "$map" "$(count '^ *[0-9:]+ Kill:')" \
		"$(count 'MOD_(FALLING|LAVA|SLIME|WATER|CRUSH|TRIGGER_HURT|SUICIDE)')" "$(count 'BankRobbery: round')" \
		"$(count 'BankRobbery: safe')" "$(count 'BankRobbery: .*escape')" "${bad:+$bad
}"
}

port=${PORT:-28400}
running=0
for bsp in $(for p in $(python3 "$REPO/tools/maps/fanmaps.py" --list); do ls "$HD/${p}"_src.dpkdir/maps/*.bsp; done); do
	dir=${bsp%/maps/*}
	map=$(basename "$bsp" .bsp)
	[ "$WANT" != "  " ] && case $WANT in *" $map "*) ;; *) continue ;; esac
	pak=$(basename "$dir" _src.dpkdir)
	port=$((port + 1))
	run_map "$map" "$pak" "$port" &
	running=$((running + 1))
	[ "$running" -ge "$PARALLEL" ] && { wait; running=0; }
done
wait
