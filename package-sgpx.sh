#!/bin/sh
# Build the NaCl game modules and put them with the port's files in a package that any
# Daemon client can load, also on servers without cheats.
#   ./package-sgpx.sh [version]     (default 0.1)
# NACL_TARGETS picks the architectures of the modules: amd64 (default), i686, armhf, or all.
# USE_NACL_SAIGO=OFF builds them with PNaCl instead of Saigo (default ON).
#
# The result is a release directory, build/release: the NaCl loader files of the Daemon build,
# and pkg/smokinguns with sgpx_<version>.dpk and links to the Smokin' Guns 1.1 pk3 files.
# Run the engine with -libpath build/release, so that it loads this package and not the
# sgpx_src.dpkdir of build/sgpx, whose version "src" would win:
#   build/sgpx/daemon -libpath build/release -set fs_legacypaks 1 -set fs_basepak smokinguns/sgpx
set -eu
REPO=$(cd "$(dirname "$0")" && pwd)
BUILD=$REPO/build/sgpx
NACL=$REPO/build/nacl
RELEASE=$REPO/build/release
VERSION=${1:-0.1}
TARGETS=${NACL_TARGETS:-amd64}

"$REPO/run-sgpx.sh" links
DAEMON_DIR=$(sed -n 's/^DAEMON_DIR:[A-Z]*=//p' "$BUILD/CMakeCache.txt")
cmake -S "$REPO" -B "$NACL" -DDAEMON_DIR="$DAEMON_DIR" -DCMAKE_BUILD_TYPE=Release \
	-DBUILD_GAME_NATIVE_DLL=OFF -DBUILD_GAME_NATIVE_EXE=OFF -DBUILD_GAME_NACL=ON \
	-DBUILD_GAME_NACL_TARGETS="$TARGETS" -DUSE_NACL_SAIGO="${USE_NACL_SAIGO:-ON}" -DBUILD_CLIENT=OFF -DBUILD_SERVER=OFF -DBUILD_TTY_CLIENT=OFF > /dev/null
cmake --build "$NACL" -j"$(nproc)" > "$NACL/build.log" 2>&1 || { tail -20 "$NACL/build.log"; exit 1; }

rm -rf "$RELEASE"
mkdir -p "$RELEASE/pkg/smokinguns"
STAGE=$RELEASE/stage
cp -r "$REPO/pkg/smokinguns/sgpx_src.dpkdir/." "$STAGE"
for module in "$NACL"/*-stripped.nexe; do
	name=$(basename "$module" -stripped.nexe)
	cp "$module" "$STAGE/$name.nexe"
	# vm.*.type 1 loads the modules from the directory of the engine
	ln -sfn "$module" "$BUILD/$name.nexe"
done
(cd "$STAGE" && zip -q -r -X "$RELEASE/pkg/smokinguns/sgpx_$VERSION.dpk" .)
rm -rf "$STAGE"

for f in sg-pak0.pk3 included-fanpak0.pk3 baseq3.pak0.pk3; do
	ln -s "$(readlink -f "$BUILD/pkg/smokinguns/$f")" "$RELEASE/pkg/smokinguns/$f"
done
for f in "$BUILD"/nacl_loader* "$BUILD"/nacl_helper_bootstrap* "$BUILD"/irt_core-*.nexe; do
	[ -e "$f" ] && ln -s "$f" "$RELEASE/$(basename "$f")"
done

echo "$RELEASE/pkg/smokinguns/sgpx_$VERSION.dpk:"
unzip -l "$RELEASE/pkg/smokinguns/sgpx_$VERSION.dpk" | sed -n 's/^ *[0-9]* *[0-9-]* *[0-9:]* *//p' | grep nexe
