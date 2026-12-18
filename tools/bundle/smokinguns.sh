#!/bin/sh
# Start Smokin' Guns. Engine arguments may follow, for example
#   ./smokinguns.sh +connect 192.168.1.10
DIR=$(cd "$(dirname "$0")" && pwd)
# The engine loads OpenGL with GLEW through GLX, which fails when SDL picks Wayland
export SDL_VIDEO_DRIVER="${SDL_VIDEO_DRIVER:-x11}"
# The HD packages load before the 1.1 data, so their files replace those of 1.1
if [ -d "$DIR/hd/smokinguns" ]; then
	HD=$(for d in "$DIR"/hd/smokinguns/*_src.dpkdir; do printf 'smokinguns/%s ' "$(basename "$d" _src.dpkdir)"; done)
	set -- -pakpath "$DIR/hd" -set fs_extrapaks "${HD% }" "$@"
fi
exec "$DIR/daemon" -libpath "$DIR" -homepath "$DIR/home" \
	-set fs_legacypaks 1 -set fs_basepak smokinguns/sgpx "$@"
