#!/bin/sh
# Check the weapons file: the server applies configs/weapons.cfg of the game package and the
# override that g_weaponConfig names, warns about mistakes in it, and a client applies exactly
# the server's values, also after a map_restart with another override.
# The client runs headless and silent in Xvfb, as a listen server, with the native modules.
#   tests/server/test-weaponconfig.sh
set -u
REPO=$(cd "$(dirname "$0")/../.." && pwd)
BUILD=$REPO/build/sgpx
OUT=$BUILD/weaponcfgtest
DEFAULTS=$REPO/pkg/smokinguns/sgpx_src.dpkdir/configs/weapons.cfg
"$REPO/run-sgpx.sh" links
rm -rf "$OUT"; mkdir -p "$OUT/home/game"

COMMON="-homepath $OUT/home -set server.private 1 -set fs_legacypaks 1 -set fs_basepak smokinguns/sgpx -set vm.sgame.type 3 -set vm.cgame.type 3"

cat > "$OUT/home/game/test1.cfg" <<'EOF'
// changes four values, and has three mistakes
weapon peacemaker { damage 30 spread 250.5 }
ammo bullets { reserve 30 }
global { walkSpread 1.5 }
weapon peacemaker { colour red }
weapon nosuchgun { price 1 }
weapon schofield { price cheap }
EOF
cat > "$OUT/home/game/test2.cfg" <<'EOF'
weapon sharps { fireInterval 300 }
EOF

# the values, without comments and layout: "section key value" per line
values() {
	sed 's://.*$::' "$1" | tr -s ' \t\n' '   ' | sed 's/ *} */\n/g' |
	awk '{ split($0, a, "{"); n = split(a[2], kv, " "); for (i = 1; i < n; i += 2) print a[1] "" kv[i], kv[i+1] }' |
	sed 's/  */ /g; s/^ //; /^$/d'
}
# the printout of weaponconfig or clientweaponconfig that follows the echo of marker $2
printed() {
	awk -v m="$2" 'index($0, m) == 1 { p = 1; next } p && /^(MARK|Quitting)/ { exit } p' "$1" > "$1.$2"
	values "$1.$2"
}

failed=0
checks=0
check() { # name, expected file, got file
	checks=$((checks + 1))
	if diff "$2" "$3" > "$OUT/check$checks.diff"; then
		echo "PASS  $1"
	else
		echo "FAIL  $1 (diff: $OUT/check$checks.diff)"
		failed=1
	fi
}

# server: the default file, then the override
# Daemon's +delay delays the one command after it, counted from the start
timeout -s INT 60 "$BUILD/daemonded" $COMMON -set net_port 27996 +map dm_fort \
	+delay 3s echo MARK-default +delay 4s weaponconfig \
	+delay 5s set g_weaponConfig test1.cfg +delay 6s map_restart \
	+delay 10s echo MARK-test1 +delay 11s weaponconfig +delay 12s echo MARK-end +delay 13s quit \
	> "$OUT/server.log" 2>&1 < /dev/null
values "$DEFAULTS" > "$OUT/defaults.values"
printed "$OUT/server.log" MARK-default > "$OUT/server-default.values"
check "server applies configs/weapons.cfg" "$OUT/defaults.values" "$OUT/server-default.values"

printed "$OUT/server.log" MARK-test1 > "$OUT/server-test1.values"
diff "$OUT/defaults.values" "$OUT/server-test1.values" | grep '^>' | sed 's/^> //' > "$OUT/test1.changed"
cat > "$OUT/test1.expected" <<'EOF'
global walkSpread 1.5
weapon peacemaker damage 30
weapon peacemaker spread 250.5
ammo bullets reserve 30
EOF
check "override changes only its values" "$OUT/test1.expected" "$OUT/test1.changed"

grep -o 'Warn: test1.cfg: .*' "$OUT/server.log" | sed 's/\^[0-9*]//g' > "$OUT/test1.warnings"
cat > "$OUT/test1.warnings.expected" <<'EOF'
Warn: test1.cfg: "weapon peacemaker" has no key "colour"
Warn: test1.cfg: unknown section "weapon nosuchgun"
Warn: test1.cfg: price of "weapon schofield" must be a whole number, not "cheap"
EOF
check "override warns about its mistakes" "$OUT/test1.warnings.expected" "$OUT/test1.warnings"

# client: a listen server with test1, then a map_restart with test2
export SDL_VIDEO_DRIVER=x11 ALSOFT_DRIVERS=null SDL_AUDIO_DRIVER=dummy
unset WAYLAND_DISPLAY
timeout -s INT 120 xvfb-run -a sh -c '
	case "$DISPLAY" in :0|:0.0) echo "refusing to run on the real display" >&2; exit 1 ;; esac
	exec "$@"' sh "$BUILD/daemon" $COMMON -set net_port 27997 -set g_weaponConfig test1.cfg \
	+devmap dm_fort +delay 20s echo MARK-sv1 +delay 21s weaponconfig \
	+delay 22s echo MARK-cl1 +delay 23s clientweaponconfig \
	+delay 24s set g_weaponConfig test2.cfg +delay 25s map_restart \
	+delay 32s echo MARK-sv2 +delay 33s weaponconfig +delay 34s echo MARK-cl2 \
	+delay 35s clientweaponconfig +delay 36s echo MARK-end +delay 37s quit \
	> "$OUT/client.log" 2>&1 < /dev/null

for n in 1 2; do
	printed "$OUT/client.log" MARK-sv$n > "$OUT/listen-sv$n.values"
	printed "$OUT/client.log" MARK-cl$n > "$OUT/listen-cl$n.values"
	if [ -s "$OUT/listen-sv$n.values" ]; then
		check "client applies the server's values ($n)" "$OUT/listen-sv$n.values" "$OUT/listen-cl$n.values"
	else
		echo "FAIL  client applies the server's values ($n): no printout (log: $OUT/client.log)"
		failed=1
	fi
done
if grep -q 'weapon sharps fireInterval 300' "$OUT/listen-cl2.values"; then
	echo "PASS  client follows the override after map_restart"
else
	echo "FAIL  client follows the override after map_restart"
	failed=1
fi

exit $failed
