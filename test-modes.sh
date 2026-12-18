#!/bin/sh
# Smoke-test every game mode of the Daemon port on dedicated servers with bots.
# Each scenario runs headless for $SECS seconds in its own homepath and port, all in parallel.
# The joins column counts "connected" messages: bots that stay over a map_restart do not join again.
# Result per scenario: "survived" (still running at the timeout), "GAME STOPPED" (the game module
# stopped with an error but the server process kept running), or the exit code and signal.
# Logs: build/sgpx/modetest/<scenario>.log
#   ./test-modes.sh [seconds]      (default 90)
# VM_TYPE=1 runs the NaCl sgame that package-sgpx.sh built, instead of the native one (3).
# SGPX_BUILD picks another engine build directory than build/sgpx.
set -u
REPO=$(cd "$(dirname "$0")" && pwd)
BUILD=${SGPX_BUILD:-$REPO/build/sgpx}
OUT=$BUILD/modetest
SECS=${1:-90}
VM_TYPE=${VM_TYPE:-3}
"$REPO/run-sgpx.sh" links   # creates the pk3 links
rm -rf "$OUT"; mkdir -p "$OUT"

# name|gametype|map|extra commands (Daemon's "delay"; give each word separately, never quoted)
SCENARIOS='
ffa|0|dm_fort|
ffa-warmup|0|dm_fort|+set g_doWarmup 1 +set g_warmup 20 +delay 2s map_restart
duel|1|du_highnoon|
tdm|3|dm_fort|
rtp|4|dm_fort|
br|5|br_cobber|
br-mapchange|5|br_cobber|+delay 30s map br_durango
br-restart|5|br_cobber|+delay 30s map_restart
vote-br-to-ffa|5|br_cobber|+delay 30s g_gametype 0 +delay 35s map_restart
vote-ffa-to-tdm|0|dm_fort|+delay 30s g_gametype 3 +delay 35s map_restart
switch-br-to-dm|5|br_cobber|+delay 30s g_gametype 0 +delay 31s map dm_train
'

port=27970
while IFS='|' read -r name gt map extra; do
	[ -z "$name" ] && continue
	port=$((port + 1))
	home=$OUT/home-$name; mkdir -p "$home"
	(
		eval "set -- $extra"
		timeout -s INT "$SECS" "$BUILD/daemonded" -homepath "$home" \
			-set server.private 1 -set net_port $port -set fs_legacypaks 1 \
			-set fs_basepak smokinguns/sgpx -set vm.sgame.type "$VM_TYPE" \
			-set bot_minplayers 4 -set g_gametype "$gt" +map "$map" "$@" \
			> "$OUT/$name.log" 2>&1 < /dev/null
		rc=$?
		case $rc in
			124) res=survived ;;
			*) [ $rc -gt 128 ] && res="died, signal $((rc - 128))" || res="exited, code $rc" ;;
		esac
		echo "$res" > "$OUT/$name.result"
	) &
done <<EOF
$SCENARIOS
EOF
wait

printf '%-18s %-22s %-8s %-6s %-6s %-10s %s\n' scenario result rounds errors joins gametypes last-map
for r in "$OUT"/*.result; do
	name=$(basename "$r" .result); log=$OUT/$name.log
	rounds=$(grep -c '^Round ' "$log")
	errs=$(grep -ciE 'error|fatal|assert|segmentation|crash' "$log")
	joins=$(grep -c '^Broadcast: .* connected$' "$log")
	lastmap=$(grep -o 'mapname\\[a-z_]*' "$log" | tail -1 | cut -d'\' -f2)
	res=$(cat "$r")
	# a game module error (G_Error) stops the game, but the server process keeps running
	vmerr=$(grep -m1 -o 'SGame VM: .*' "$log")
	[ -n "$vmerr" ] && res="GAME STOPPED: ${vmerr#SGame VM: }"
	# the game type at each map start, from the InitGame lines
	gametypes=$(grep -o 'g_gametype\\[0-9]' "$log" | cut -d'\' -f2 | tr '\n' ' ')
	printf '%-18s %-22s %-8s %-6s %-6s %-10s %s\n' "$name" "$res" "$rounds" "$errs" "$joins" "$gametypes" "$lastmap"
done
