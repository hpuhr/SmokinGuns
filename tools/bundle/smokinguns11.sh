#!/bin/sh
# Start Smokin' Guns 1.1 in the resolution of the screen. Engine arguments may follow, for example
#   ./smokinguns.sh +connect 192.168.1.10
# The Linux program is a 32-bit one and needs the 32-bit libraries of SDL 1.2 and OpenGL. Where they are
# missing (Arch and CachyOS no longer have SDL 1.2), or with SG_WINE=1, Wine runs the Windows program.
# Settings go to the folder home, so those of an older install do not get in the way.
cd "$(dirname "$0")" || exit 1
size=$(xrandr 2>/dev/null | sed -n 's/^.* connected primary \([0-9]*x[0-9]*\)+.*/\1/p' | head -n 1)
[ -n "$size" ] || size=$(xrandr 2>/dev/null | sed -n 's/^.* connected \([0-9]*x[0-9]*\)+.*/\1/p' | head -n 1)
size=${size:-1920x1080}
set -- +set r_mode -1 +set r_customwidth "${size%x*}" +set r_customheight "${size#*x}" "$@"
if [ "${SG_WINE:-0}" = 1 ] || ldd ./smokinguns.i386 2>&1 | grep -q "not found\|not a dynamic"; then
	command -v wine > /dev/null || { echo "Please install Wine (CachyOS, Arch: sudo pacman -S wine) and start again." >&2; exit 1; }
	exec wine smokinguns.exe +set fs_homepath "Z:$PWD/home" "$@"
fi
exec ./smokinguns.i386 +set fs_homepath "$PWD/home" "$@"
