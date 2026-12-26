#!/bin/sh
# Start Smokin' Guns Remastered. Engine arguments may follow, for example
#   ./smokinguns.sh +connect 192.168.1.10
DIR=$(cd "$(dirname "$0")" && pwd)
# The engine loads OpenGL with GLEW through GLX, which fails when SDL picks Wayland
export SDL_VIDEO_DRIVER="${SDL_VIDEO_DRIVER:-x11}"
# The HD packages load before the 1.1 data, so their files replace those of 1.1
if ! ls "$DIR"/hd/smokinguns/*.dpk > /dev/null 2>&1; then
	echo "The HD packages are missing ($DIR/hd/smokinguns): unpack the whole bundle again." >&2
	exit 1
fi
HD=$(for d in "$DIR"/hd/smokinguns/*.dpk; do n=$(basename "$d" .dpk); printf 'smokinguns/%s ' "${n%_*}"; done)
set -- -pakpath "$DIR/hd" -set fs_extrapaks "${HD% }" "$@"
# sv_networkScope 2: a game hosted from the menu lets players in from the internet too; Daemon
# lets only the LAN into a game hosted from the client
# vm.timeout: a map may load for longer than the 2 seconds after which the engine gives up on the game code
exec "$DIR/daemon" -libpath "$DIR" -homepath "$DIR/home" \
	-set vm.timeout 30 -set fs_legacypaks 1 -set fs_basepak smokinguns/sgpx -set sv_networkScope 2 "$@"
