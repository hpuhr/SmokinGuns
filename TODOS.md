# What the Daemon port lacks

This list compares the port at tag `sgpx_2` with Smokin' Guns 1.1. Each item says how we know about it.

- **Tested** means that a run of the port on 2026-12-15 showed it.
- **Code** means that we read the code, but did not run the case.
- **Forum** means that slipher or illwieckz reported it in the [port thread](https://forums.unvanquished.net/viewtopic.php?t=2618).

The code has 92 `DAEMON_TODO` comments. slipher rated them from 1 (important) to 4 (pedantry). To list them, run `grep -rn DAEMON_TODO code`.

| Rating | Count |
| --- | --- |
| 1, important | 7 |
| 2, maybe important | 20 |
| 3, polish | 24 |
| 4, pedantry | 24 |
| Not rated | 17 |

46 of the 92 comments are in `code/ui`.

## What works

These results come from `./test-modes.sh 90`. Each scenario ran a dedicated server with 4 bots for 90 seconds.

| Game mode | Map | Result |
| --- | --- | --- |
| Free for All | `dm_fort` | Bots fight. 5 kills. |
| Duel | `du_highnoon` | Bots fight. 6 kills. |
| Team Deathmatch | `dm_fort` | Bots fight. 3 kills. |
| Round Teamplay | `dm_fort` | Rounds run. 5 kills. |
| Bank Robbery | `br_cobber` | Rounds start and bots buy weapons. |

A map change (`map br_durango`) and `map_restart` work in Bank Robbery. A switch from Bank Robbery to Free for All with a new map (`g_gametype 0`, then `map dm_train`) plays on `dm_train`. The game stopped in the second between the two commands, because of the first item in the next section, and the new map started it again. A vote from Free for All to Team Deathmatch on `dm_fort` works.

The client loads `br_cobber` and draws it correctly with the native game modules.

## Blocks play

1. **A game type vote on a Bank Robbery map stops the game.** Tested. The vote runs `g_gametype 0`, and the new value takes effect at once. The next player who spawns gets `Couldn't find a spawn point`, because `br_cobber` has no Free for All spawn points. The game module shuts down. The server process keeps running with no map, so nobody can play on it. This is the crash that illwieckz saw on the public server. The cause is that `g_gametype` is not latched any more (`code/game/g_main.cpp:204`, commit `8ccf25b`). In 1.1 the change waited for the next map, and `BG_MapPrefix` then forced Bank Robbery again. `server_public.cfg` hides the problem with `g_disabledVotes`.
2. **The main menu does not appear.** Tested. At startup the client shows a black screen. You can only use the console. `ui_main.cpp:5125` never activates the main menu. Rating 1.
3. **The server browser lists only LAN servers, and the native cgame joins only servers with cheats.** Tested. The Local source finds the servers on UDP ports 27960 to 27963. It shows the host name, the map, the players with bots, and the ping. Sorting, the Join button, and a double click on a row work (`tests/menus/test_menus.py join_lan`). Daemon's server info has no game type, so the Type column shows it only for `br_` and `du_` maps, and `?` for the others. The Internet sources ask no master server and stay empty (item 7). Favorites shows the Local list, and Server Info and Find Friend are still compiled out (`DAEMON_TODO3`, `DAEMON_TODO4`). A client with the native cgame can only join a server with `sv_cheats 1`, such as one started with `devmap`. On other servers Daemon resets the cheat cvar `vm.cgame.type` and looks for a NaCl cgame, which the port does not have (item 6).
4. **A new player has no key binds.** Tested. The key binding menu works now: it shows the bound keys, binds a key to a command, and replaces the old keys (`tests/menus/test_menus.py bind controls`). But a fresh home directory starts with no binds at all, so every command shows `???`. Unvanquished's default binds are not loaded, and the port has no Smokin' Guns defaults. The **Defaults** button in the menus and a default bind file need a look. The menus bind letters and other characters by scan code, like Daemon's console `bind` command, so one physical key has one bind. Keys that the 1.1 menus cannot name, such as non-ASCII characters, do not show.
5. **Movement keys can stick.** Forum. The UI calls `trap_Key_ClearStates` at the wrong time. Daemon's `Key_ClearStates` does not release `+` commands. This is [Daemon#1961](https://github.com/DaemonEngine/Daemon/issues/1961).
6. **There is no client that players can download.** Code. The package `sgpx_src.dpkdir` has no game modules, and the build makes only native Linux modules. The NaCl build of the game modules compiles but has not been tested or shipped. Nothing builds for Windows or macOS.
7. **The servers do not appear in any server list.** Code. Daemon announces servers to `master.unvanquished.net` as Unvanquished servers (`src/common/Defs.h` in Daemon). Smokin' Guns 1.1 used `master.smokin-guns.org`, which has been offline since about 2026-12-11. The version string and the screenshot file names also say Unvanquished.

## Degrades play

1. **Fire and molotovs can make the frame rate very low.** Forum. illwieckz measured 4 to 6 fps with fire and 200 fps without it. slipher saw 30 fps with 5 molotovs and MSAA on. At a low frame rate the game does not read input correctly. Commit `3ab2329` (entityMergable) may fix it, but nobody has confirmed that.
2. **Movement speed depends on the frame rate.** Forum. A higher client frame rate gives slower acceleration. The bug comes from ioquake3. `server_public.cfg` sets `sv_fps 20` as a workaround.
3. **Bots leave after a warmup.** Code, not tested. With `g_doWarmup 1`, Free for All and Team Deathmatch maps send `map_restart` after the warmup. Daemon then reconnects the bots, and `ClientConnect` rejects them (`g_client.cpp:1379`). `bot_minplayers` adds new bots with zero scores. Bot state is also not kept over `map_restart` (`g_main.cpp:823`).
4. **Bots do not dodge dynamite or molotovs.** Code. Without `trap_BotGetSnapshotEntity`, bots never see entity events (`ai_main.cpp:278`).
5. **Game code cannot save cvars.** Code. `CVAR_ARCHIVE` is defined as 0, so the client forgets settings such as the player model. The server forgets `g_banIPs`, so bans do not persist (`g_main.cpp:244`, rating 1). `CVAR_LATCH` and `CVAR_ROM` are also 0 (`bg_public.h:32`). Besides `g_gametype`, `sv_maxclients`, `g_maxGameClients`, `g_maxMoney`, and `g_newShotgunPattern` now change in the middle of a map. [Daemon#1964](https://github.com/DaemonEngine/Daemon/issues/1964) asks for an ioquake3 compatibility library that would help here.
6. **Clients do not get `pmove_fixed`, `pmove_msec`, and `sv_fps` from the server.** Code. `CVAR_SYSTEMINFO` was removed (commit `c21911a`).
7. **Demo recording and playback do not work from the game.** Code. Daemon names the commands `demo_record` and `demo_play`. The UI and cgame still send `record` and `demo` (`cg_servercmds.cpp:451`, `ui_main.cpp:3431`). The demo browser is compiled out.
8. **The server has no ban commands.** Code. Smokin' Guns 1.1 had `banaddr` and `listbans` in the engine. Daemon has no ban commands.
9. **The in-game menu assumes that you are client 0.** Code. Daemon has no `trap_GetClientState` (`ui_main.cpp:1980`, rating 2).
10. **Menus do not pause a local game.** Code. Daemon has no `cl_paused` (`ui_main.cpp:4854`).
11. **`EXEC_NOW` and `EXEC_INSERT` act like `EXEC_APPEND`.** Code (`g_local.h:1296`, `ui_local.h:1131`).
12. **Missiles and movers lose `SVF_USE_CURRENT_ORIGIN`.** Code. The flag is defined as 0 (`bg_qsharedcompat.h:399`).
13. **VoIP does not exist.** Code. Daemon has no VoIP, but the controls menu still binds `+voiprecord`.
14. **Map download for players without the map is untested.** The maps are legacy pk3 files.

## Polish

1. **Cinematics do not play.** Forum and code. `trap_CIN_PlayCinematic` returns -1 (`ui_shared.h:477`). The menu video and the quit video `credit.roq` are disabled. Daemon plays RoQ only as a `videoMap` shader.
2. **Particles use a fixed grey light.** Code. Daemon has no `R_LightForPoint` (`cg_sg_utils.cpp:664`).
3. **About 10 file names in the 1.1 pk3 files are invalid for Daemon.** Tested. Daemon skips files whose names contain a space, `'`, or `#`. The skipped files include the Remington '58 model in `included_fanpak0.pk3`.
4. **`sound/player/male/jump1.wav` does not load.** Tested.
5. **Some cvars are registered twice.** Tested. The client prints warnings for `sv_fps`, `cl_timeNudge`, `g_warmup`, `pmove_fixed`, and others.
6. **Server console text does not go to players as `say`.** Code (`g_svcmds.cpp:1139`).
7. **Timestamps from `trap_RealTime` are zero.** Code.

## Not code

1. **Agree on the menus.** The 1.1 menus are Quake 3 menu scripts. Unvanquished uses RmlUi. slipher and illwieckz should agree on the approach before anyone ports the menus.
2. **Settle the asset licenses.** Nobody has checked the licenses of the 1.1 data for a new release.
3. **Agree where the port lives.** The port exists only as tags in slipher's repository, and the official repository has had no merges since 2014.
