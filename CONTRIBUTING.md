# Working on the port

This guide says where the code of the port lives, how to keep the game and the engine in step, and how commit messages look.

## The repositories

| Repository | Branch or tags | What it holds |
| --- | --- | --- |
| [hpuhr/SmokinGuns](https://github.com/hpuhr/SmokinGuns) | `daemon-port` | The game. All game work goes here. |
| [slipher/SmokinGuns](https://github.com/slipher/SmokinGuns) | tags `sgpx_1`, `sgpx_2` | slipher's port. `daemon-port` starts at `sgpx_2`. |
| [smokin-guns/SmokinGuns](https://github.com/smokin-guns/SmokinGuns) | `ioq3-synchro` | Smokin' Guns 1.1 on ioquake3, the official repository. |
| [hpuhr/Daemon](https://github.com/hpuhr/Daemon) | `sg-fixes` | The engine that the port builds with: upstream Daemon plus our engine fixes. |
| [DaemonEngine/Daemon](https://github.com/DaemonEngine/Daemon) | `master` | Upstream Daemon, shared with Unvanquished. |
| [slipher/Daemon](https://github.com/slipher/Daemon) | | slipher's engine fork. |

Both checkouts name their remotes the same way:

| Remote | Points to |
| --- | --- |
| `origin` | Your fork, where you push: `hpuhr/SmokinGuns` or `hpuhr/Daemon` |
| `official` | The upstream repository: `smokin-guns/SmokinGuns` or `DaemonEngine/Daemon` |
| `slipher` | slipher's fork |

The game expects the engine next to it in `../smoking_guns_daemon` (see the README).

## Game changes

1. Work on `daemon-port`. Each fix is one commit with its test and its update of [TODOS.md](TODOS.md).
2. Run the tests that the change touches, and the whole menu suite before you push:

	```sh
	cmake --build build/sgpx -j$(nproc)
	tests/menus/test_menus.py                 # all menu tests, native modules
	SGUI_VM_TYPE=1 tests/menus/test_menus.py  # the same with the NaCl modules (after ./package-sgpx.sh)
	```

	`tests/menus/test_menus.py fps settings` runs only the tests whose names contain `fps` or `settings`. `./test-modes.sh 90` plays every game mode with bots, and `tests/server/test-bans.sh` tests the bans.
3. Push with `git push origin daemon-port`.

slipher may tag new versions of the port. To take over their commits:

```sh
git fetch slipher --tags
git log --oneline daemon-port..<new tag>
git cherry-pick <commit>
```

## Engine changes

Fix a problem in the game if the game can do it. An engine fix reaches only the people who build our engine fork, until upstream merges it. For example, the images with `#` in their names and the light of particles are fixed in the game.

When the fix has to be in the engine:

1. Commit it to `sg-fixes` in `../smoking_guns_daemon`, with a test in the game's tests if possible.
2. Push with `git push origin sg-fixes`. Name the engine commit in the game's commit or TODOS item that needs it.
3. If the fix is useful beyond Smokin' Guns, offer it upstream. Daemon's `master` has moved on from our base, so make a branch from it and pick the commit:

	```sh
	git fetch official
	git switch -c fix-<topic> official/master
	git cherry-pick <commit>
	git push origin fix-<topic>
	```

	Then open a pull request against `DaemonEngine/Daemon`. Keep it small and about one thing. Daemon is also the engine of Unvanquished, so explain how the fix behaves for Unvanquished too.

To move `sg-fixes` to a newer Daemon, rebase it onto `official/master`, update the submodules, rebuild, and run all tests. Commits that upstream merged drop out in the rebase. A rebase rewrites `sg-fixes`, so push it with `git push --force-with-lease origin sg-fixes`, and tell anyone else who builds from it.

Design questions that change Daemon for every game, such as the hard-coded master server, home folder, and version string in `src/common/Defs.h`, need a discussion with the Daemon developers before anyone writes code. The [port thread](https://forums.unvanquished.net/viewtopic.php?t=2618) is the place to start it.

## Commit messages

slipher's port tags each commit by its purpose, and we use the same tags, so that each side can see which commits to take over:

| Tag | Meaning |
| --- | --- |
| no tag | Makes the port behave like Smokin' Guns 1.1. |
| `#improvement` | Makes the game nicer than 1.1, for example with a feature of Daemon. |
| `#upstream` | Fixes a bug that Smokin' Guns 1.1 has too, so the official 1.1 code could take the fix. |
| `#unvanquished` | Only for hosting the game as an Unvanquished "mod" for Unvanquished players, such as binds that match the Unvanquished controls. A standalone game would not want it. |

A commit message looks like this:

```
Show the frame rate by default and add a frame rate limit

New players see the FPS counter, and the frame rate is limited to 120.
The Options menus get a Limit FPS item for common.framerate.max, with
30, 60, 120, 144, 240, and Off.

 #improvement

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
```

- **Subject:** one line in the imperative ("Show", "Fix", "Let"), at most about 70 characters, about what changes for a player or server admin, not about the code.
- **Body:** plain sentences: what was wrong, why, and what the change does. Name the test if the name says something. Wrap at about 72 characters.
- **Tag:** on its own line at the end of the body, with a space before the `#`. Git's commit editor drops lines that start with `#` as comments. Leave the tag out for a 1.1 fix.
- **AI help:** a commit that an AI wrote ends with its `Co-Authored-By:` line.
- One change per commit. The commit holds its test and its TODOS.md update.

Engine commits meant for upstream get no tag, since the tags mean something only in the port. Say in the body why Smokin' Guns needs the change.
