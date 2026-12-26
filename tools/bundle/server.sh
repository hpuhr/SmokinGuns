#!/bin/sh
# Start a dedicated Smokin' Guns Remastered server on UDP port 27960:
#   ./server.sh [map] [engine arguments]       for example  ./server.sh dm_fort +set g_gametype 3
# BOTS=4 keeps the server filled up to 4 players with bots.
DIR=$(cd "$(dirname "$0")" && pwd)
MAP=${1:-dm_fort}
[ $# -gt 0 ] && shift
# The HD packages, as for the game: the server runs the rebuilt maps' BSP files from them
if ! ls "$DIR"/hd/smokinguns/*.dpk > /dev/null 2>&1; then
	echo "The HD packages are missing ($DIR/hd/smokinguns): unpack the whole bundle again." >&2
	exit 1
fi
HD=$(for d in "$DIR"/hd/smokinguns/*.dpk; do n=$(basename "$d" .dpk); printf 'smokinguns/%s ' "${n%_*}"; done)
set -- -pakpath "$DIR/hd" -set fs_extrapaks "${HD% }" "$@"
# server.private 1: not listed on the internet, but found by the LAN list of the game
# vm.timeout: a map may load for longer than the 2 seconds after which the engine gives up on the game code
exec "$DIR/daemonded" -libpath "$DIR" -homepath "$DIR/home-server" \
	-set vm.timeout 30 -set fs_legacypaks 1 -set fs_basepak smokinguns/sgpx -set server.private 1 \
	-set bot_minplayers "${BOTS:-0}" "$@" +map "$MAP"
