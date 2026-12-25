#!/bin/sh
# Build a Smokin' Guns bundle for Windows (x86-64), the counterpart of make-bundle.sh:
#   tools/bundle/make-bundle-win.sh [version]     (default 0.1)
# ENGINE_ONLY=1 stops after the engine build.
#
# The engine is cross-compiled with mingw-w64 in a Debian 12 container (tools/bundle/Dockerfile.win,
# needs docker), against Daemon's prebuilt windows-amd64-mingw libraries, which the build downloads
# to build/win64-deps. The game package and the 1.1 and HD packages are the same files as in the
# Linux bundle: the NaCl modules run on every platform. If build/bundle/smokinguns-remastered-<version>/
# exists, its packages are taken from there, else they are made the same way as make-bundle.sh does.
#
# Result: build/bundle/smokinguns-remastered-win64-<version>/ and build/bundle/smokinguns-remastered-win64-<version>.zip
set -eu
REPO=$(cd "$(dirname "$0")/../.." && pwd)
VERSION=${1:-0.1}
NAME=smokinguns-remastered-win64-$VERSION
OUT=$REPO/build/bundle/$NAME
LINUX=$REPO/build/bundle/smokinguns-remastered-$VERSION
WIN=$REPO/build/win64
DEPS=$REPO/build/win64-deps
IMAGE=sgpx-bundle-build-win
DAEMON_DIR=$(sed -n 's/^DAEMON_DIR:[A-Z]*=//p' "$REPO/build/sgpx/CMakeCache.txt")

# 1. the engine, in the container; the paths are mounted where they are, so the CMake caches fit
docker build -q -t "$IMAGE" -f "$REPO/tools/bundle/Dockerfile.win" "$REPO/tools/bundle" > /dev/null
mkdir -p "$WIN" "$DEPS"
MOUNTS="-v $REPO:$REPO -v $DAEMON_DIR:$DAEMON_DIR"
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp $MOUNTS -w "$REPO" "$IMAGE" sh -c "
	cmake -S . -B '$WIN' -G Ninja -DDAEMON_DIR='$DAEMON_DIR' -DCMAKE_BUILD_TYPE=Release \
		-DCMAKE_TOOLCHAIN_FILE='$DAEMON_DIR/cmake/cross-toolchain-mingw64.cmake' \
		-DEXTERNAL_DEPS_DIR='$DEPS' \
		-DBUILD_CLIENT=ON -DBUILD_SERVER=ON -DBUILD_TTY_CLIENT=OFF -DBUILD_GAME_NATIVE_DLL=OFF \
		-DBUILD_GAME_NATIVE_EXE=OFF -DBUILD_GAME_NACL=OFF -DUSE_CURSES_NCURSES=OFF -DUSE_MUMBLE=OFF \
		-DUSE_BREAKPAD=OFF -DSGPX_NACL_BUILD_DIR= > '$WIN.configure.log' 2>&1 || { tail -30 '$WIN.configure.log'; exit 1; }
	cmake --build '$WIN' > '$WIN.build.log' 2>&1 || { grep -iE 'error' '$WIN.build.log' | head -20; exit 1; }"
[ "${ENGINE_ONLY:-0}" = 1 ] && exit 0

# 2. the packages: those of the Linux bundle, or made the same way
rm -rf "$OUT" "$OUT.zip"
mkdir -p "$OUT/pkg/smokinguns"
if [ -d "$LINUX/pkg/smokinguns" ]; then
	# hard links where possible: the same 2 GB need not be on the disk twice
	cp -l "$LINUX"/pkg/smokinguns/* "$OUT/pkg/smokinguns/" 2>/dev/null || cp "$LINUX"/pkg/smokinguns/* "$OUT/pkg/smokinguns/"
	[ -d "$LINUX/hd/smokinguns" ] || { echo "error: $LINUX has no HD packages; build it again" >&2; exit 1; }
	mkdir -p "$OUT/hd/smokinguns"
	cp -l "$LINUX"/hd/smokinguns/* "$OUT/hd/smokinguns/" 2>/dev/null || cp "$LINUX"/hd/smokinguns/* "$OUT/hd/smokinguns/"
else
	ls -d "$REPO"/build/hdpkg/smokinguns/*_src.dpkdir > /dev/null 2>&1 ||
		{ echo "error: no HD packages in $REPO/build/hdpkg/smokinguns (*_src.dpkdir): the game needs them" >&2; exit 1; }
	"$REPO/package-sgpx.sh" "$VERSION" > /dev/null
	cp "$REPO/build/release/pkg/smokinguns/sgpx_$VERSION.dpk" "$OUT/pkg/smokinguns/"
	for f in sg-pak0.pk3 included-fanpak0.pk3 baseq3.pak0.pk3; do
		cp -L "$REPO/build/sgpx/pkg/smokinguns/$f" "$OUT/pkg/smokinguns/"
	done
	mkdir -p "$OUT/hd/smokinguns"
	for d in "$REPO"/build/hdpkg/smokinguns/*_src.dpkdir; do
		(cd "$d" && zip -q -r -0 -X "$OUT/hd/smokinguns/$(basename "$d" _src.dpkdir)_$VERSION.dpk" .)
	done
fi

# 3. the engine: the programs, the NaCl loader and runtime, and the DLLs of the prebuilt libraries
# and of the mingw runtime (libgcc, libstdc++, winpthread), which Windows does not have
for f in daemon.exe daemonded.exe nacl_loader-windows-amd64.exe irt_core-amd64.nexe; do
	cp "$WIN/$f" "$OUT/"
done
cp "$WIN"/*.dll "$OUT/"
docker run --rm --user "$(id -u):$(id -g)" $MOUNTS "$IMAGE" sh -c "
	for dll in libgcc_s_seh-1.dll libstdc++-6.dll libwinpthread-1.dll; do
		f=\$(x86_64-w64-mingw32-g++ -print-file-name=\$dll)
		[ -f \"\$f\" ] || f=\$(find /usr/lib/gcc/x86_64-w64-mingw32 /usr/x86_64-w64-mingw32/lib -name \$dll | head -1)
		[ -n \"\$f\" ] && cp -L \"\$f\" '$OUT/'
	done"
# Every DLL that a program or DLL imports must be in the folder or part of Windows
MISSING=$(for f in "$OUT"/*.exe "$OUT"/*.dll; do objdump -p "$f" | sed -n 's/^\tDLL Name: //p'; done | sort -u |
	while read -r d; do
		[ -n "$(find "$OUT" -maxdepth 1 -iname "$d")" ] && continue
		case $(echo "$d" | tr A-Z a-z) in
		kernel32.dll|user32.dll|gdi32.dll|advapi32.dll|shell32.dll|ole32.dll|oleaut32.dll|ws2_32.dll|\
		winmm.dll|msvcrt.dll|imm32.dll|version.dll|setupapi.dll|shlwapi.dll|dbghelp.dll|psapi.dll|\
		opengl32.dll|crypt32.dll|bcrypt.dll|secur32.dll|iphlpapi.dll|wldap32.dll|normaliz.dll|\
		dnsapi.dll|userenv.dll|cfgmgr32.dll|hid.dll|dinput8.dll|dsound.dll|dwmapi.dll|uxtheme.dll|\
		comdlg32.dll|comctl32.dll|rpcrt4.dll|avrt.dll|ntdll.dll|api-ms-win-*|ucrtbase.dll|mswsock.dll|xinput*|\
		winhttp.dll) ;;
		*) echo "$d" ;;
		esac
	done)
[ -z "$MISSING" ] || { echo "DLLs neither in the bundle nor part of Windows: $MISSING" >&2; exit 1; }
# the list of HD packages for fs_extrapaks, in the order that smokinguns.sh gives them
(cd "$OUT/hd/smokinguns" && LC_ALL=C; for d in *.dpk; do printf 'smokinguns/%s ' "${d%_*}"; done) |
	sed 's/ $/\r\n/' > "$OUT/hd/extrapaks.txt"
cp "$REPO/tools/bundle/smokinguns.bat" "$REPO/tools/bundle/server.bat" "$OUT/"
cp "$REPO/tools/bundle/README-win.txt" "$OUT/README.txt"
# Windows line ends for the batch files and the README
sed -i 's/$/\r/' "$OUT/smokinguns.bat" "$OUT/server.bat" "$OUT/README.txt"

# 4. one archive to copy; the .dpk packages hold their files uncompressed, so they are deflated here
# (3.1 to about 1.9 GB); the .pk3 ones are compressed already
(cd "$OUT/.." && zip -q -r -X -6 -n .pk3 "$NAME.zip" "$NAME")
du -sh "$OUT" "$OUT.zip"
