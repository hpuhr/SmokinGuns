#!/bin/sh
# Run the Smokin' Guns Daemon port from build/sgpx.
#   ./run-sgpx.sh server [map] [args]  dedicated server (default map br_cobber)
#   ./run-sgpx.sh client [args]  graphical client
#   ./run-sgpx.sh links         only create the pk3 links
# Links the SG 1.1 pk3 files under the DEPS names into build/sgpx/pkg (rerunnable),
# and copies the images with invalid names into the dpkdir.
set -eu
REPO=$(cd "$(dirname "$0")" && pwd)
BUILD=$REPO/build/sgpx
SG11=${SG11:-/usr/games/smokinguns}
PKG=$BUILD/pkg/smokinguns

mkdir -p "$PKG" "$BUILD/home"
ln -sfn "$SG11/smokinguns/sg_pak0.pk3"          "$PKG/sg-pak0.pk3"
ln -sfn "$SG11/smokinguns/included_fanpak0.pk3" "$PKG/included-fanpak0.pk3"
ln -sfn "$SG11/baseq3/pak0.pk3"                 "$PKG/baseq3.pak0.pk3"
# The dpkdir links the files of the repository and the NaCl modules of package-sgpx.sh. On a
# server without cheats the client resets vm.cgame.type and loads cgame-amd64.nexe from it.
SRC=$PKG/sgpx_src.dpkdir
[ -L "$SRC" ] && rm "$SRC"
mkdir -p "$SRC"
for f in "$REPO/pkg/smokinguns/sgpx_src.dpkdir"/*; do ln -sfn "$f" "$SRC/$(basename "$f")"; done
for f in "$REPO"/build/nacl/*-stripped.nexe; do
  [ -e "$f" ] && ln -sfn "$f" "$SRC/$(basename "$f" -stripped.nexe).nexe"
done

# Copy the images whose names Daemon refuses under the names of scripts/sgpx_names.shader.
DPK=$REPO/pkg/smokinguns/sgpx_src.dpkdir
awk '/^"/ { gsub(/"/, ""); old = $0 } /diffuseMap/ { print old ".jpg", $2 ".jpg" }' "$DPK/scripts/sgpx_names.shader" |
while read -r old new; do
  [ -e "$DPK/$new" ] && continue
  mkdir -p "$(dirname "$DPK/$new")"
  unzip -p "$PKG/included-fanpak0.pk3" "$old" > "$DPK/$new.tmp" && mv "$DPK/$new.tmp" "$DPK/$new"
done
# 1.1 shaders that Daemon draws wrong (see-through glass and water multiplied by their lightmap) in
# Daemon's terms: tools/sg11_shaders.py writes copies of 1.1's script files with them replaced
python3 "$REPO/tools/sg11_shaders.py" "$SG11/smokinguns/sg_pak0.pk3" "$DPK/scripts"

COMMON="-homepath $BUILD/home -set server.private 1 -set fs_legacypaks 1 -set fs_basepak smokinguns/sgpx -set vm.sgame.type 3 -set vm.cgame.type 3"
mode=${1:-server}; [ $# -gt 0 ] && shift
# the server's map, before the package arguments go in front of the others
if [ "$mode" = server ]; then map=${1:-br_cobber}; [ $# -gt 0 ] && shift; fi
# The HD packages in build/hdpkg, such as smokinguns/sghdfort_src.dpkdir (textures) and
# sgmapfort_src.dpkdir (a rebuilt map), load before the base pak, so their files replace those of
# 1.1. The server needs them too: it runs the map's BSP, and its clients must have the same one.
HD=$REPO/build/hdpkg
EXTRA=$(for d in "$HD"/smokinguns/*_src.dpkdir; do [ -d "$d" ] && printf 'smokinguns/%s ' "$(basename "$d" _src.dpkdir)"; done; true)
if [ "$mode" != links ]; then
  [ -n "$EXTRA" ] || { echo "error: no HD packages in $HD/smokinguns (*_src.dpkdir): the game needs them" >&2; exit 1; }
  set -- -pakpath "$HD" -set fs_extrapaks "${EXTRA% }" "$@"
fi
# A game started from the menus runs on a server without cheats, where the client loads the NaCl
# cgame of build/nacl and not cgame-native-dll: warn when that one is older
NEXE=$REPO/build/nacl/cgame-amd64.nexe
if [ "$mode" = client ] && [ -e "$NEXE" ] && [ "$BUILD/cgame-native-dll.so" -nt "$NEXE" ]; then
  echo "warning: the NaCl cgame is older than cgame-native-dll; rebuild it: cmake --build build/nacl" >&2
fi
# Daemon's console reads its typeface from the home folder: DejaVu Sans Mono, a monospaced
# version of the face of gfx/2d/bigchars, when the system has it (else Daemon's Unifont)
CONFONT=/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf
if [ "$mode" = client ] && [ -f "$CONFONT" ]; then
  mkdir -p "$BUILD/home/fonts"; cp -u "$CONFONT" "$BUILD/home/fonts/console.ttf"
  set -- -set cl_consoleFont fonts/console.ttf "$@"
fi
case $mode in
  # devmap turns on sv_cheats: Daemon lets a client use the native cgame only on such a server
  server) exec "$BUILD/daemonded" $COMMON -set bot_minplayers 4 "$@" +devmap "$map" ;;
  links) exit 0 ;;
  # Daemon loads OpenGL with GLEW through GLX, which fails when SDL picks Wayland
  # F12 issue reports: tools/issue_packer.py turns them into ZIP files in issues/ while the game runs
  client) export SDL_VIDEO_DRIVER="${SDL_VIDEO_DRIVER:-x11}"
    python3 "$REPO/tools/issue_packer.py" "$BUILD/home" "$REPO/issues" & packer=$!
    status=0; "$BUILD/daemon" $COMMON -set client.allowRemotePakDir 1 "$@" || status=$?
    kill "$packer" 2>/dev/null || true
    python3 "$REPO/tools/issue_packer.py" "$BUILD/home" "$REPO/issues" --once
    exit $status ;;
  *) echo "usage: $0 server [map] | client [args]" >&2; exit 2 ;;
esac
