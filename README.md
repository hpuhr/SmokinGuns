# Smokin' Guns on the Daemon engine

This branch ports [Smokin' Guns](https://www.smokin-guns.org/) 1.1, a Wild West shooter on ioquake3, to the [Daemon engine](https://github.com/DaemonEngine/Daemon), the engine of Unvanquished.

slipher wrote the port between April and June 2026 and published it as tags `sgpx_1` and `sgpx_2`. The `daemon-port` branch starts at `sgpx_2`.

The game code in `code/game`, `code/cgame`, `code/ui`, and `code/botlib` is C++ now. The game builds as two Daemon game modules, `sgame` and `cgame`. The old ioquake3 engine code (`code/client`, `code/server`, `code/renderer*`, `Makefile`) is still in the tree, but the build does not use it.

The port is playable but not complete. The menus work, and all game modes run with bots. [TODOS.md](TODOS.md) lists what works and what is missing.

## Requirements

- Linux on x86_64. The port was built on Ubuntu 26.04 with gcc 15.2 and cmake 4.2. Windows and macOS builds have not been tried.
- The Smokin' Guns 1.1 data files. The port uses three pk3 files from a 1.1 install:
	- `smokinguns/sg_pak0.pk3`
	- `smokinguns/included_fanpak0.pk3`
	- `baseq3/pak0.pk3`
- A Daemon source tree.
- The development packages that Daemon needs. On Ubuntu, install the packages that a default system often lacks:

	```sh
	sudo apt install libogg-dev libvorbis-dev libopus-dev libopusfile-dev libopenal-dev
	```

	Daemon also needs the development packages for zlib, ncurses, nettle, GMP, curl, WebP, JPEG, PNG, GLEW, and freetype.

## Build

1. Clone the engine next to this repository. The port builds with the `sg-fixes` branch of [hpuhr/Daemon](https://github.com/hpuhr/Daemon): upstream Daemon at commit `71521e0a`, the last `master` commit before `sgpx_2`, plus the engine fixes that the port needs. Nobody recorded which commit slipher used, so this base is a guess that works. [CONTRIBUTING.md](CONTRIBUTING.md) explains the repositories and the branch.

	```sh
	git clone -b sg-fixes https://github.com/hpuhr/Daemon.git ../smoking_guns_daemon
	git -C ../smoking_guns_daemon submodule update --init --recursive
	```

2. Configure the build. The first run downloads Daemon's prebuilt dependencies (SDL3 and the NaCl tools) into `../smoking_guns_daemon/external_deps`.

	```sh
	cmake -S . -B build/sgpx -DDAEMON_DIR=$PWD/../smoking_guns_daemon \
		-DCMAKE_BUILD_TYPE=Debug -DBUILD_GAME_NATIVE_DLL=ON -DBUILD_GAME_NACL=OFF -DBUILD_TTY_CLIENT=OFF
	```

3. Build.

	```sh
	cmake --build build/sgpx -j$(nproc)
	```

The build makes the engine client `daemon`, the dedicated server `daemonded`, and the game modules `sgame-native-dll.so` and `cgame-native-dll.so` in `build/sgpx`.

## Run

`run-sgpx.sh` links the 1.1 pk3 files into `build/sgpx/pkg` under the names that `pkg/smokinguns/sgpx_src.dpkdir/DEPS` asks for. It copies 9 images whose names Daemon refuses from `included_fanpak0.pk3` into the dpkdir under valid names, for `scripts/sgpx_names.shader`. Then it starts the engine with the native game modules and a home directory in `build/sgpx/home`. If your 1.1 install is not in `/usr/games/smokinguns`, set `SG11` to its path.

- To play Bank Robbery on a local map, run `./run-sgpx.sh client +devmap br_cobber`.
- `./run-sgpx.sh client` also loads the HD texture packages in `build/hdpkg/smokinguns`, such as `sgh2_src.dpkdir`. They load before the base pak, so their textures replace those of 1.1. Rebuild that one with `~/image_ai/venv/bin/python tools/hdtex/package.py full build/hdpkg/smokinguns/sgh2_src.dpkdir` after you change the shaders of a map: its copies of the map shader files win over the maps' own.
- A local game without cheats, such as one that Create Server starts, needs the NaCl cgame. Run `./package-sgpx.sh` once and after each change of the code: `run-sgpx.sh` links its modules into the dpkdir.
- To start a dedicated server with 4 bots, run `./run-sgpx.sh server`. Give a map name as the second argument to start another map. The script starts the map with `devmap`, which turns on cheats, so that `./run-sgpx.sh client` can join it.
- To join a server, click Multiplayer, then Join. The Local source lists the servers on your network on UDP ports 27960 to 27963. You can also open the console with the `` ` `` key and type `/connect <address>`. The native cgame can only join a server with `sv_cheats 1`, such as one started with `devmap`. On other servers Daemon resets the cheat cvar `vm.cgame.type` and loads the NaCl cgame from the package, which needs the next section.

The script sets `server.private 1`. Without it, the server announces itself to the Unvanquished master servers as an Unvanquished server.

The client keeps the game's settings in `<homepath>/game/smokinguns.cfg`, here `build/sgpx/home/game/smokinguns.cfg`. The engine keeps its own settings, such as the binds, in `<homepath>/config`.

## Package

`./package-sgpx.sh [version]` builds the game modules for NaCl, Daemon's sandbox, and puts them with the files of `sgpx_src.dpkdir` into `build/release/pkg/smokinguns/sgpx_<version>.dpk`. The version defaults to 0.1. Daemon clients on any system load these modules, also on servers without cheats. Set `NACL_TARGETS` to `all` to build for i686 and armhf too.

`build/release` also holds the NaCl loader of the Daemon build and links to the 1.1 pk3 files. Run the engine with `-libpath build/release`, so that it loads the package and not `sgpx_src.dpkdir`, whose version `src` sorts above all numbers:

```sh
build/sgpx/daemonded -libpath build/release -set fs_legacypaks 1 -set fs_basepak smokinguns/sgpx +map dm_fort
build/sgpx/daemon -libpath build/release -set fs_legacypaks 1 -set fs_basepak smokinguns/sgpx
```

[docs/maps.md](docs/maps.md) lists the maps, 1.1's and the fan maps, and [docs/maps.pdf](docs/maps.pdf) shows them with pictures, and the safes of the bank robbery maps ([docs/maps-bw.pdf](docs/maps-bw.pdf) for black and white printers). The map prefix sets the game type. A `br_` map plays Bank Robbery and a `du_` map plays Duel. On a `dm_` map, `g_gametype` picks Free for All (0), Team Deathmatch (3), or Round Teamplay (4).

## Test the game modes

`./test-modes.sh [seconds]` starts one headless server with bots for each game mode, and for map and mode changes. It runs them all at the same time and prints one line for each scenario. The logs are in `build/sgpx/modetest`. With `VM_TYPE=1` the servers use the NaCl sgame that `package-sgpx.sh` built.

`tests/menus/test_menus.py [filter]` starts the client in a hidden X server and checks the menus, the key binds, and key handling. It needs `Xvfb`, `xdotool`, and ImageMagick. Screenshots go to `build/sgpx/menutest`. With `SGUI_VM_TYPE=1` the tests use the NaCl modules that `package-sgpx.sh` built. The package test runs only after `package-sgpx.sh`. With `SGUI_GDB=1` the client runs in gdb, and a crash writes a backtrace to the client log.

`tests/server/test-bans.sh` checks that IP bans survive a server restart.

## Files

| Path | Content |
| --- | --- |
| `CMakeLists.txt` | Build of the `sgame` and `cgame` modules against `DAEMON_DIR` |
| `code/game`, `code/cgame`, `code/ui`, `code/botlib` | Game code, ported to C++ |
| `pkg/smokinguns/sgpx_src.dpkdir` | The port's package: `DEPS`, `server_public.cfg` (the settings of slipher's public test server, for `+preset server_public.cfg`), the default binds and the 1.1 demo command names in `default.cfg`, shader fixes, the shader of the credits video, a silent jump sound that Daemon can load, and the menus in `ui`, which replace those of `sg_pak0.pk3` |
| `run-sgpx.sh` | Links the 1.1 data, copies the 1.1 images whose names Daemon refuses, and starts the client or a server |
| `package-sgpx.sh` | Builds the NaCl game modules into a package |
| `tools/bundle/` | Archives for players: `make-bundle.sh` (Linux), then `make-bundle-win.sh` (Windows), `make-bundle-11.py` (the original 1.1 with the fan maps), and `setup.html`, the German guide that goes with them |
| `test-modes.sh` | Runs a server for each game mode and reports the result |
| `tests` | Menu tests in a headless client, and server tests |
| `TODOS.md` | What the port lacks before it is a full game |
| `ioq3-readme.md` | The old ioquake3 readme |

## Links

- Port thread on the Unvanquished forum: https://forums.unvanquished.net/viewtopic.php?t=2618
- slipher's repository: https://github.com/slipher/SmokinGuns
- Official Smokin' Guns repository: https://github.com/smokin-guns/SmokinGuns
- Daemon engine: https://github.com/DaemonEngine/Daemon, and the fork the port builds with: https://github.com/hpuhr/Daemon (branch `sg-fixes`)

## License

The code is under the GPL, version 2 or later. See `COPYING.txt`. The Smokin' Guns data files have their own licenses, and the port does not include them.

Third-party assets in the port's package:

- The Spencer carbine (`models/weapons2/spencer`): "1860 Spencer Carbine with engravings" by Ditmur, https://sketchfab.com/3d-models/94a99d051c6b42deb67e2607a83d2f11, licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). The cloth, the leather straps and the carving are removed, the barrel is shortened, and the model is fitted to the Winchester 1866 animation of Smokin' Guns 1.1. See `CREDITS.txt` in its folder.
