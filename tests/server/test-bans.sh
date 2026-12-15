#!/bin/sh
# Check that IP bans survive a server restart. A dedicated Daemon server does not save
# archived cvars, so the game keeps g_banIPs in <homepath>/game/banips.txt.
# Runs three short dedicated servers in a row on one homepath.
#   tests/server/test-bans.sh
set -u
REPO=$(cd "$(dirname "$0")/../.." && pwd)
BUILD=$REPO/build/sgpx
OUT=$BUILD/bantest
"$REPO/run-sgpx.sh" links
rm -rf "$OUT"; mkdir -p "$OUT"

# run <name> <console commands...>: start dm_fort, run the commands, print the ban list, quit
run() {
	name=$1; shift
	timeout -s INT 60 "$BUILD/daemonded" -homepath "$OUT/home" \
		-set server.private 1 -set net_port 27995 -set fs_legacypaks 1 \
		-set fs_basepak smokinguns/sgpx -set vm.sgame.type 3 +map dm_fort \
		+delay 3s "$@" +delay 4s listip +delay 5s quit > "$OUT/$name.log" 2>&1 < /dev/null
}

# the value that listip prints without the color reset, such as: "g_banIPs" - "1.2.3.4 10.0.*.* ^*"
bans() {
	grep -o '^"g_banIPs" - "[^"]*"' "$OUT/$1.log" | tail -1 | sed 's/^"g_banIPs" - //; s/\^\*"$/"/'
}

failed=0
expect() {
	got=$(bans "$1")
	if [ "$got" = "\"$2\"" ]; then
		echo "PASS  $1: $got"
	else
		echo "FAIL  $1: expected \"$2\", got ${got:-nothing} (log: $OUT/$1.log)"
		failed=1
	fi
}

run add addip 1.2.3.4 +delay 3s addip 10.0.*.*
expect add "1.2.3.4 10.0.*.* "
run restart
expect restart "1.2.3.4 10.0.*.* "
run remove removeip 1.2.3.4
expect remove "10.0.*.* "
run restart-after-remove
expect restart-after-remove "10.0.*.* "
exit $failed
