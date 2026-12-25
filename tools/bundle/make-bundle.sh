#!/bin/sh
# Build a Smokin' Guns bundle that runs on other Linux PCs without installing anything:
#   tools/bundle/make-bundle.sh [version]     (default 0.1)
# The HD packages of build/hdpkg (about 1.7 GB) are part of every bundle: the game needs them, and
# the server checks that its players have its packages.
#
# The engine is built in a Debian 11 container (tools/bundle/Dockerfile, needs docker), so that it
# needs only glibc 2.30; the libraries it uses that a desktop may lack go along in lib/. The game
# modules are the NaCl ones of package-sgpx.sh, which run on any x86-64 Linux.
#
# Result: build/bundle/smokinguns-remastered-<version>/ and build/bundle/smokinguns-remastered-<version>.tar.gz
set -eu
REPO=$(cd "$(dirname "$0")/../.." && pwd)
VERSION=${1:-0.1}
NAME=smokinguns-remastered-$VERSION
OUT=$REPO/build/bundle/$NAME
ls -d "$REPO"/build/hdpkg/smokinguns/*_src.dpkdir > /dev/null 2>&1 ||
	{ echo "error: no HD packages in $REPO/build/hdpkg/smokinguns (*_src.dpkdir): the game needs them" >&2; exit 1; }
PORTABLE=$REPO/build/portable
IMAGE=sgpx-bundle-build
DAEMON_DIR=$(sed -n 's/^DAEMON_DIR:[A-Z]*=//p' "$REPO/build/sgpx/CMakeCache.txt")

# 1. the engine, in the container; the paths are mounted where they are, so the CMake caches fit
docker build -q -t "$IMAGE" "$REPO/tools/bundle" > /dev/null
MOUNTS="-v $REPO:$REPO -v $DAEMON_DIR:$DAEMON_DIR"
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp $MOUNTS -w "$REPO" "$IMAGE" sh -c "
	cmake -S . -B '$PORTABLE' -G Ninja -DDAEMON_DIR='$DAEMON_DIR' -DCMAKE_BUILD_TYPE=Release \
		-DBUILD_CLIENT=ON -DBUILD_SERVER=ON -DBUILD_TTY_CLIENT=OFF -DBUILD_GAME_NATIVE_DLL=OFF \
		-DBUILD_GAME_NATIVE_EXE=OFF -DBUILD_GAME_NACL=OFF -DUSE_CURSES_NCURSES=OFF -DUSE_MUMBLE=OFF \
		-DSGPX_NACL_BUILD_DIR= > '$PORTABLE.configure.log' 2>&1 || { tail -30 '$PORTABLE.configure.log'; exit 1; }
	cmake --build '$PORTABLE' > '$PORTABLE.build.log' 2>&1 || { grep -iE 'error' '$PORTABLE.build.log' | head -20; exit 1; }"

# 2. the game package with the NaCl modules
"$REPO/package-sgpx.sh" "$VERSION" > /dev/null

# 3. the bundle
rm -rf "$OUT" "$OUT.tar.gz"
mkdir -p "$OUT/lib" "$OUT/pkg/smokinguns"
for f in daemon daemonded nacl_loader-linux-amd64 irt_core-amd64.nexe; do
	cp "$PORTABLE/$f" "$OUT/"
done
[ -e "$PORTABLE/nacl_helper_bootstrap" ] && cp "$PORTABLE/nacl_helper_bootstrap" "$OUT/"
# Every library the engine links that is not part of glibc, the graphics driver, X11, ALSA or the
# compiler runtime, which the system must provide in its own version, goes to lib/; DT_RPATH (not
# RUNPATH) makes the loader search lib/ for the libraries of those libraries too.
docker run --rm --user "$(id -u):$(id -g)" $MOUNTS "$IMAGE" sh -c "
	for b in '$OUT/daemon' '$OUT/daemonded'; do ldd \"\$b\"; done | awk '/=> \// {print \$3}' | sort -u |
	grep -vE '/(ld-linux|libc|libm|libmvec|libdl|librt|libpthread|libresolv|libutil|libGL|libGLX|libGLdispatch|libEGL|libOpenGL|libX11|libX11-xcb|libxcb|libXau|libXdmcp|libasound|libstdc\+\+|libgcc_s)\.so' |
	while read -r lib; do cp -L \"\$lib\" '$OUT/lib/'; done
	patchelf --force-rpath --set-rpath '\$ORIGIN/lib' '$OUT/daemon' '$OUT/daemonded'"
cp "$REPO/build/release/pkg/smokinguns/sgpx_$VERSION.dpk" "$OUT/pkg/smokinguns/"
for f in sg-pak0.pk3 included-fanpak0.pk3 baseq3.pak0.pk3; do
	cp -L "$REPO/build/sgpx/pkg/smokinguns/$f" "$OUT/pkg/smokinguns/"
done
# as package files: a server with game data from a folder turns remote players away
mkdir -p "$OUT/hd/smokinguns"
for d in "$REPO"/build/hdpkg/smokinguns/*_src.dpkdir; do
	(cd "$d" && zip -q -r -0 -X "$OUT/hd/smokinguns/$(basename "$d" _src.dpkdir)_$VERSION.dpk" .)
done
cp "$REPO/tools/bundle/smokinguns.sh" "$REPO/tools/bundle/server.sh" "$REPO/tools/bundle/README.txt" "$OUT/"
chmod +x "$OUT/smokinguns.sh" "$OUT/server.sh"

# 4. one archive to copy
tar -C "$OUT/.." -c "$NAME" | pigz -1 > "$OUT.tar.gz"
du -sh "$OUT" "$OUT.tar.gz"
