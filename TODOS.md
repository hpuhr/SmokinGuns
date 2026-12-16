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

A map change (`map br_durango`) and `map_restart` work in Bank Robbery. Bots stay connected over a `map_restart`, such as the one after a warmup (scenario `ffa-warmup`), and keep their names and slots. The `joins` column of `test-modes.sh` counts the bots that join. Bots see entity events and thrown dynamite again: in a 90 second run of `test-modes.sh`, each bot saw every kill, and bots avoided lit dynamite in each mode where it was thrown. Game type votes work: `g_gametype` is latched again, so a new game type starts with the next map or `map_restart`, as in 1.1. A vote from Free for All to Team Deathmatch on `dm_fort` plays Team Deathmatch after `map_restart`. On a `br_` map the map prefix keeps Bank Robbery. `test-modes.sh` prints the game type of each map start. `server_public.cfg` still disables the game type vote, because the other game modes have not been played with people.

The client loads `br_cobber` and draws it correctly with the native game modules. The graves and paintings of `dm_ghosttown` and `br_ghosttown` and the Remington rifle model in `dm_station` have their textures again (`test_menus.py textures`). Daemon refuses the names of their images, such as `models/grave/grave#1.jpg`, so `run-sgpx.sh` copies them under valid names, and `scripts/sgpx_names.shader` maps the old names to the copies. The other refused names in the 1.1 pk3 files are text files and models that the maps already contain.

The doors of `dm_steamboat` are drawn again, and so are surfaces in nine more maps, such as the plants and food of `dm_alamo_2`, the crates and trees of `dm_backwater`, the nooses of `dm_hangemhigh`, and the doors of `dm_lago` (`test_menus.py nodraw`). The map files store flags that say nodraw for the shaders of these surfaces, probably from old tools that used other flag bits. The 1.1 renderer ignored these flags for faces, but Daemon skipped the surfaces. This needs the engine fix `fd9cfe4f` on the `sg-fixes` branch of [hpuhr/Daemon](https://github.com/hpuhr/Daemon), which asks the shader instead. slipher's `server_public.cfg` still leaves `dm_steamboat` out of its map rotation, since that server runs the upstream engine.

The server sends `pmove_fixed`, `pmove_msec`, and `sv_fps` to its clients again (`test_menus.py movement_settings`). Movement no longer depends on the frame rate, because `pmove_fixed` is on by default (`test_menus.py fixed_steps`). Without it a player with a higher frame rate accelerated more slowly, as the forum reported: holding forward for 0.3 s moved a player 135 units at 20 fps, 128 at 40 fps, and 118 at 96 fps. With `pmove_fixed 1` it moved 100 to 105 units at each rate. The steps of `pmove_msec 8` match Daemon's default frame rate cap of 125. The game modules read cvars that the engine owns, such as `sv_fps`, and cvars that both modules of a local game register, such as `g_warmup`, from the engine (`GAMELOGIC_CVAR_SHARED`). Before, one of the two copies kept its default value, and the client printed "cannot be registered twice".

The game has the pings of the players again (`test_menus.py scores_have`). Daemon does not write them into the player states as the ioq3 engine did, so the score log at the end of a match and, with `g_truePing 0`, the scoreboard showed 0.

Bots hear the chat again, so they answer it (`test_menus.py bots_hear`). Orders from players in the chat reach them the same way. Daemon gives a bot its server commands without their text (`SV_BotGetConsoleMessage`), so the game hands the bots their chat itself. Other server commands, such as `print`, do not reach the bots.

The client keeps its settings again, such as the player model and the crosshair (`test_menus.py keeps_its_settings`). They go to `<homepath>/game/smokinguns.cfg` and not to the engine's `autogen.cfg`, which a client without `-homepath` shares with Unvanquished (item 3 of Blocks play). Commit `5c77aa4` had turned `CVAR_ARCHIVE` off for that reason. Now `vmcvar.cpp` writes the cgame and UI cvars with `CVAR_ARCHIVE` to the game's file instead (`GAMELOGIC_CVAR_ARCHIVE`). The engine keeps its own settings, such as the binds, the mouse sensitivity, and the volume, in its config. Daemon saves only the engine cvars that `seta` sets, so the UI marks the engine cvars that the menus change for saving (`test_menus.py engine_settings`). The game's server cvars stay unarchived: a server sets them in its config files, and keeps the IP bans of `addip` in `<homepath>/game/banips.txt` (`tests/server/test-bans.sh`).

The menus work again, and `tests/menus/test_menus.py` checks them in a headless client:

- The main menu opens at startup and after a disconnect, and closes when a map starts. Escape opens the in-game menu.
- The main menu buttons open their menus. Create Server starts a local game with the bots chosen in the menu (`test_menus.py create_server`, with the package, because the game starts without cheats).
- The in-game menu knows which client you are, also when you are not in slot 0, so its team lists show your team.
- The in-game menu joins a team with the chosen player model, adds and removes bots (`test_menus.py ingame_bots`), and calls votes. A vote for a map restart passes and restarts the map. The server refuses votes in the first 30 seconds of a level. The buy menu opens and buys weapons with the number keys.
- The key binding menu shows the bound keys, binds a key, and replaces the old keys. It binds letters by scan code, like Daemon's console `bind`, so one physical key has one bind. Keys that the 1.1 menus cannot name, such as non-ASCII characters, do not show.
- The settings that Daemon renamed work again in the Options and System menus: the frame rate limit and muting when the window is minimized or unfocused, in-game video, dynamic lights, anisotropic filtering, and anti-aliasing (`test_menus.py renamed_engine`), and the effects and music volume (`test_menus.py volume`). The UI sets Daemon's cvars in their place (`UI_DaemonCvarName` in `ui_shared.cpp`), and reads Daemon's `on` and `off` as 1 and 0.
- When a server drops the player, the error popup says why, for example after a kick.
- The Defaults button of the settings binds the default keys again and resets the settings of the Controls, System, and Options menus (`test_menus.py defaults_button`).
- A new player gets the 1.1 default binds from `pkg/smokinguns/sgpx_src.dpkdir/default.cfg` (`test_menus.py default_binds`), and the highest quality that the System menu offers: 4x anti-aliasing, 16x anisotropic filtering, very high curve detail, cinematic map detail, and no far clipping (`test_menus.py maximum_quality`). Show FPS is on by default, and the frame rate limit is 120, which Limit FPS in the Options menus changes (`test_menus.py fps_with`). Settings, Defaults sets them again.
- Yes in the quit popup plays the credits video `credit.roq` again (`test_menus.py quit_credits`). Daemon plays RoQ videos only as the `videoMap` of a shader, so the menus play `name.roq` through the shader `video/name` from `scripts/sgpx_video.shader`. The 1.1 data has no other videos, such as the map previews that the server menus would play.
- Movement keys do not stick when a key is held while the in-game menu opens and closes (`test_menus.py movement`). The forum reported stuck keys, and slipher filed [Daemon#1961](https://github.com/DaemonEngine/Daemon/issues/1961): `Key_ClearStates` can leave a `+` command pressed. The UI call that caused it is compiled out (`ui_main.cpp`, `_UI_KeyEvent`). From reading Daemon's code, a key still sticks if its press and a `Key_ClearStates` fall into the same frame. The port's UI calls `Key_ClearStates` only while a menu has the keys, and Daemon runs no binds then, so the UI cannot cause that.

## Blocks play

1. **The server browser lists only LAN servers.** Tested. The Local source finds the servers on UDP ports 27960 to 27963. It shows the host name, the map, the players with bots, and the ping. Sorting, the Join button, and a double click on a row work (`tests/menus/test_menus.py join_lan`). Daemon's server info has no game type, so the Type column shows it only for `br_` and `du_` maps, and `?` for the others. The Internet sources ask no master server and stay empty (item 3). Server Info shows the settings and players of the selected server (`test_menus.py server_info`), and Find Friend finds the listed servers with a player of that name (`test_menus.py find_friend`). Favorites shows the Local list, because Daemon's game API has no favorites (`DAEMON_TODO4`).
2. **Nobody has published a release that players can download.** Code. `package-sgpx.sh` builds the game modules for NaCl into `sgpx_<version>.dpk`. NaCl modules run on every system that Daemon supports. On Linux amd64, a client with the package joins a server without cheats (`test_menus.py package`), while the native cgame joins only servers with `sv_cheats 1`. All menu tests pass with the NaCl modules (`SGUI_VM_TYPE=1`). Nobody has tried the package on Windows or macOS, or the i686 and armhf modules. A release still needs Daemon engine builds for Linux, Windows, and macOS, the 1.1 data, and a place to download them.
3. **The servers do not appear in any server list.** Code. Daemon announces servers to `master.unvanquished.net` as Unvanquished servers (`src/common/Defs.h` in Daemon). Smokin' Guns 1.1 used `master.smokin-guns.org`, which has been offline since about 2026-12-11. The version string, the screenshot file names, and the default home folder `~/.local/share/unvanquished` also come from Unvanquished. Daemon hard-codes them in `src/common/Defs.h`, so a game cannot change them without changing the engine. Of the names in `Defs.h`, the game replaces only the default server name `Unnamed Unvanquished Server`, with `Unnamed Smokin' Guns Server` (`test_menus.py unnamed`).

## Degrades play

1. **Fire and molotovs can make the frame rate very low.** Forum and tested. illwieckz measured 4 to 6 fps with fire and 200 fps without it. slipher saw 30 fps with 5 molotovs and MSAA on. At a low frame rate the game does not read input correctly. Commit `3ab2329` made the fire shader `entityMergable`, so the flames of all fires share draw calls. With four burning molotovs in the headless client, the fire adds 23 draw calls, and 88 without the commit (`test_menus.py fire_draws`). The software renderer of the headless client still drops from 105 to 40 fps, because the flames cover the screen many times over. Nobody has measured fire on a GPU since the commit.
2. **The demo browser in the menu is empty.** Tested. Recording and playback work with Daemon's `demo_record`, `demo_record_stop`, and `demo_play`, and with the 1.1 names `record`, `stoprecord`, and `demo`, which `default.cfg` defines as aliases (`test_menus.py demo`). The menu lists demos with `trap_FS_GetFileList`, which in Daemon lists the paks and `<homepath>/game`, but not `<homepath>/demos`. `UI_LoadDemos` is still compiled out (`DAEMON_TODO3`).
3. **The engine ban commands of 1.1 are missing.** Tested. Smokin' Guns 1.1 had `banaddr` and `listbans` in the engine, and Daemon has neither. The game's `addip`, `removeip`, and `listip` work, and the bans survive a restart (`tests/server/test-bans.sh`). The game now has the `kick` of the 1.1 engine, with a player name, a client number, `all`, or `allbots` (`test_menus.py kicked`), besides `clientkick`, `kicknum`, and `sendaway`.
4. **Menus do not pause a local game.** Code. Daemon has no `cl_paused` (`ui_main.cpp:4854`).
5. **`EXEC_NOW` and `EXEC_INSERT` act like `EXEC_APPEND`.** Code (`g_local.h:1296`, `ui_local.h:1131`).
6. **VoIP does not exist.** Tested. Daemon has no VoIP, so the menus no longer offer it. Daemon has the Mumble link, which the System menu now has in the place of the VoIP tab (`test_menus.py mumble`). Daemon applies a change of the Mumble link at the next start.
7. **Map downloads are slow.** Tested. A client without the map downloads its pk3 from the server (`test_menus.py downloads`). Daemon's default `sv_wwwBaseURL` sends clients to Unvanquished's web server, so the game turns `sv_wwwDownload` off while `sv_wwwBaseURL` has that value. The server then sends the pak over the game connection at about 26 KB/s with the default client `rate`. A 3.3 MB map took about 2 minutes. A web server for the paks, with `sv_wwwDownload 1` and `sv_wwwBaseURL`, would be faster.

## Polish

1. **Particles get the light of the map.** Tested. Daemon has no `R_LightForPoint`, so the cgame reads the light grid from the map file and lights smoke, dust, and sparks as the 1.1 renderer did in a window (`test_menus.py particles_get`). The console command `viewlight` prints the light at the view.
2. **1.1 configs need changes.** Tested. Daemon calls the `rconPassword` of 1.1 `rcon.server.password`, and a client sets `rcon.client.password`. A client's frame rate limit `com_maxfps` is `common.framerate.max`, with a default of 125. `say` on the server console reaches the players (`test_menus.py say`). In 1.1 any other text that was not a command also reached them, but Daemon passes the game only the commands that it registered.
3. **Some menu settings do nothing in Daemon.** Tested. The Create Server and Skirmish menus set `sv_pure`, `sv_minping`, and `sv_maxping`, which Daemon lacks. The Autoswitch and Require Password items were already without effect in 1.1. Every cvar of the System and Options menus now exists (`test_menus.py existing_cvars`). The GL extension and framebuffer effect items of 1.1 are gone: both System menus show Daemon's rendering settings in their place, such as anti-aliasing, ambient occlusion, HDR, and bloom (`test_menus.py daemon_rendering`). Lighting sets Daemon's `r_lightMode` in place of `r_vertexlight`, and Texture Quality (`r_texturebits`) is gone. The Quality presets set Daemon's rendering cvars and keep the video mode (`test_menus.py quality_presets`). The console sliders set Daemon's `con_color*` cvars, and the console type item is gone. The OpenAL items are gone. The Sound tab has Master Volume, Doppler Effect, and Reverb sliders for Daemon's `audio.*` cvars in their place. Vertical Sync sets `r_swapInterval` (1.1 had "Sync Every Frame" on a broken cvar), Low Quality Sky (`r_fastsky`) is gone, and the team-chat-only item, dead in 1.1, is now a Chat item for `cg_chatMode`. The Duel items Enable Trios and Force Trios set the wrong cvars in 1.1 and now set the game's `du_enabletrio` and `du_forcetrio` (`test_menus.py duel_trios`).
4. **Game cvars cannot be read-only.** Code. `CVAR_ROM` is 0 (`bg_public.h:33`). `vmcvar.cpp` emulates `CVAR_LATCH` for game cvars such as `g_gametype`, `g_maxGameClients`, `g_maxMoney`, and `g_newShotgunPattern`. `sv_maxclients` is an engine cvar, and the game does not register it. [Daemon#1964](https://github.com/DaemonEngine/Daemon/issues/1964) asks for an ioquake3 compatibility library that would help here.
5. **Player models are skeletal only after a local build.** Tested. `tools/skeletal/build-players.sh` fits bones and skin weights to the frames of the four player models with Dem Bones, and writes `lower.iqm` and `upper.iqm` with the same frames and tags. The head has one frame and stays an MD3. The cgame draws the IQM parts where they exist, unless `cg_skeletalPlayers` is off, and the server keeps using the hit files of 1.1. A corpse looks the same with either model (`test_menus.py skeletal`). The vertices of the IQM parts are 0.1 to 0.4 units from the MD3 frames on average, and at most 1.6 units, or 3.9 for the poncho of `wq_male2`, on players about 56 units tall. The fits come from the 1.1 data, so they are not in the repository until the asset licenses are settled (Not code 2). The legs step as fast as the player moves, at a quarter to 1.25 times the 1.1 rate, in the cgame and in the hit cylinders of the server alike, with either model (`test_menus.py legs_follow`). A crossfade between animations was tried and barely showed, because 1.1 already lerps into a new animation over 40 to 130 ms. Next: denser meshes and new animations.

## Not code

1. **Agree on the menus.** The 1.1 menus are Quake 3 menu scripts. Unvanquished uses RmlUi. slipher and illwieckz should agree on the approach before anyone ports the menus.
2. **Settle the asset licenses.** Nobody has checked the licenses of the 1.1 data for a new release.
3. **Agree where the port lives.** The port exists only as tags in slipher's repository, and the official repository has had no merges since 2014.
