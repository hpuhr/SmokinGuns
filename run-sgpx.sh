#!/bin/sh
# Run the Smokin' Guns Daemon port from build/sgpx.
#   ./run-sgpx.sh server [map]   dedicated server (default map br_cobber)
#   ./run-sgpx.sh client [args]  graphical client
#   ./run-sgpx.sh links         only create the pk3 links
# Links the SG 1.1 pk3 files under the DEPS names into build/sgpx/pkg (rerunnable).
set -eu
REPO=$(cd "$(dirname "$0")" && pwd)
BUILD=$REPO/build/sgpx
SG11=${SG11:-/usr/games/smokinguns}
PKG=$BUILD/pkg/smokinguns

mkdir -p "$PKG" "$BUILD/home"
ln -sfn "$SG11/smokinguns/sg_pak0.pk3"          "$PKG/sg-pak0.pk3"
ln -sfn "$SG11/smokinguns/included_fanpak0.pk3" "$PKG/included-fanpak0.pk3"
ln -sfn "$SG11/baseq3/pak0.pk3"                 "$PKG/baseq3.pak0.pk3"
ln -sfn "$REPO/pkg/smokinguns/sgpx_src.dpkdir"  "$PKG/sgpx_src.dpkdir"

COMMON="-homepath $BUILD/home -set server.private 1 -set fs_legacypaks 1 -set fs_basepak smokinguns/sgpx -set vm.sgame.type 3 -set vm.cgame.type 3"
mode=${1:-server}; [ $# -gt 0 ] && shift
case $mode in
  # devmap turns on sv_cheats: Daemon lets a client use the native cgame only on such a server
  server) exec "$BUILD/daemonded" $COMMON -set bot_minplayers 4 -set sv_wwwDownload 0 +devmap "${1:-br_cobber}" ;;
  links) exit 0 ;;
  client) exec "$BUILD/daemon" $COMMON -set client.allowRemotePakDir 1 "$@" ;;
  *) echo "usage: $0 server [map] | client [args]" >&2; exit 2 ;;
esac
