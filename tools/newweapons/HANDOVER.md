# Handover: add the Van Cleef Special and the Spencer carbine to the game code

The models, textures, icons and shaders are built and installed in the game package. No game code
or existing game file was changed. Your job is the code: the two weapons, their items, the shop, and
their balance values.

Ask the user before you make balance decisions. The project's balance goals are in `guns.md` and the
`configs/weapons-*.cfg` files. The user's notes on these two guns:

- **Spencer:** a rifle, stronger than the Lightning and weaker than the Sharps.
- **Van Cleef Special:** a 12-inch Colt Buntline with a skeleton shoulder stock; the name stays.
  - Sold only with the stock, and dearer than the Peacemaker.
  - Dual-wielded with the stocks on.
  - Design proposal, not yet decided: one stocked gun gets a tight cone and no fanning.

## What is installed

Everything is under `pkg/smokinguns/sgpx_src.dpkdir/`:

| file | what |
|---|---|
| `models/weapons2/vancleef/v_vancleef.md3` | first person, right hand (gun2 in akimbo). 187 frames, the Peacemaker's frame numbering |
| `models/weapons2/vancleef/v_vancleef_l.md3` | first person, left hand (`l_weaponModel`, found by cgame as v_model + `_l.md3`) |
| `models/weapons2/vancleef/e_vancleef.md3` | third person and pickup (fitted onto `e_peacemaker.md3`; same tags) |
| `models/weapons2/vancleef/vancleef.tga` | skin: 1.1's peacem.tga plus a nickel and blued patch for the stock |
| `models/weapons2/spencer/v_spencer.md3` | first person. 226 frames: 0-115 on the Winchester 1866's frame numbering, 116-225 the Spencer's own reload |
| `models/weapons2/spencer/e_spencer.md3` | third person and pickup (fitted onto `e_winchester66.md3`; same tags) |
| `models/weapons2/spencer/{gun_wood,gunmetal,metal_brace,moving_parts}_{d,n,s}` | Daemon diffuse, normal (DirectX) and specular+gloss maps |
| `models/weapons2/spencer/CREDITS.txt` | the model's licence (CC BY 4.0, see below) |
| `hud/weapons/vancleef.tga`, `hud/weapons/spencer.tga` | HUD and shop icons, 256x64 RGBA like 1.1's |
| `scripts/sgpx_newweapons.shader` | the shaders of both guns |

The hands, cartridges and their textures are 1.1's (`models/weapons2/hand.tga`, `bullet.jpg`), as on
every other gun. Tags are 1.1's (`tag_flash` moved to each new muzzle), so flashes, brass and
third-person attachment work as for the Peacemaker and Winchester.

## Animations

Each model uses the frame numbers of its donor gun. Copy the donor's animation table in
`code/game/bg_misc.cpp` (`bg_weaponlist`).

**Van Cleef Special = WP_PEACEMAKER's table:**
- CHANGE 0-36
- FIRE 43-68
- RELOAD 69-117
- SPECIAL2 83-117
- IDLE 118-155
- ALT_FIRE 156-176 (fanning; the frames exist, whether to allow it is a balance question)
- DROP 177-186

What differs from the Peacemaker's animations:
- **At rest the gun is exactly where the Peacemaker is** (the user found the upright, centred pose out of place among the pistols). With the HD packages it is built on the HD Peacemaker (see "Rebuilding the assets").
- **The recoil is weaker**, because the stock is on the shoulder (a quarter of the Peacemaker's kick, baked into the frames).
- **CHANGE and DROP are new motions.** The gun rises from below the screen and sinks back. The Peacemaker's spin draw would swing the stock through the view. In akimbo, `PM_ReloadStart` (`bg_pmove.cpp`) plays DROP on the gun that is not reloading and CHANGE afterwards. Both take the gun fully off screen and back, as the other pistols do.

**Spencer = WP_WINCHESTER66's table, but with its own reload:**
- CHANGE 0-36
- FIRE 43-64
- IDLE 94-102
- DROP 106-114
- **RELOAD 116-175** (60 frames of 40 ms): 0.4 s to raise the butt, 1 s to take the tube out, 1 s for the first cartridge
- **SPECIAL2 176-190** (15 frames of 40 ms): one more cartridge, played for each further one
- **SPECIAL 191-225** (35 frames of 40 ms): closes the tube. The Winchester's 65-95 stay in the file unused.

`PM_SpencerReload` (`bg_pmove.cpp`) plays them one after the other. `reloadTime` in `configs/weapons.cfg` is the
time to load one round (3.8 s, open and close included), `reloadRound` that of each further one (0.6 s), so all
seven take 7.4 s. The user wants natural hand speeds: the script prints them, at most about 220 view units/s (3 m/s). The magazine fills at the end. Change these times together with the frameLerps, or the picture
and the gun drift apart.

The Spencer reloads through the butt tube:
- The gun turns muzzle down about the left hand, bringing the butt up into view.
- The right hand twists the shutter on the butt plate and pulls the spring tube out, then puts it aside.
- It fetches a handful of cartridges, stays at the hole and pushes the missing ones in one by one, brings the tube back, pushes it home
  and twists it shut.
- The gun returns to rest. Frame 225 is the idle pose (frame 98).
- The hand at the butt is a surface of its own, `Loading_Arm`: 1.1's left hand of the Winchester's loading
  (frame 81, a cartridge between thumb and fingers), mirrored. It changes places with `Right_Arm` out of view.

`PM_ReloadStart` (`bg_pmove.cpp`) gives the all-at-once reload to every weapon except
WP_WINCHESTER66, WP_PEACEMAKER, WP_LIGHTNING and WP_WINCH97.
- **Do not add WP_SPENCER to that list.** The magazine is refilled from the cartridge belt when the tube is closed.
- **Do not add it to the per-cartridge delay switch** either.
- `spencer_open.wav` plays at the start: 1.1's `rifle_reload1.wav` with less silence before it, so that its click
  falls on the twist of the shutter (0.5 s). `spencer_load.wav` plays as each cartridge goes in: the click at the end of
  1.1's `rifle_reload2.wav`. `tests/sound/test_spencer_reload.py` counts them.

The Winchester's special handling in `cgame/cg_weapons.cpp` (around line 530, the WP_ANIM_SPECIAL
reversal with PW_SCOPE) applies only if the Spencer gets a scope too; that is not planned.

What differs from the Winchester's animations:
- The Spencer's own lever, hammer and trigger move about their own pivots.
- The lever has a finger ring behind the trigger guard, like the Winchester's. The right hand pushes and pulls the lever by it.
- The spent case still flies out on firing.
- New parts make the butt reload possible:
  - the spring tube in the stock (Ditmur's model has only its shutter); tube and cartridges run on the axis of the model's own
    bore (`TUBE_OUT`, `TUBE_DIR` in `spencer_build.py`), do not add a second hole
  - the hole behind the shutter
  - a `Cartridge` surface: one of 1.1's cartridges, hidden outside the reload

## Code to change

The enum is in `code/game/bg_public.h`:

```
WP_KNIFE, WP_REM58, WP_SCHOFIELD, WP_PEACEMAKER, [WP_VANCLEEF]   pistols
WP_WINCHESTER66, WP_LIGHTNING, [WP_SPENCER], WP_SHARPS           rifles
```

Placement:
- **WP_VANCLEEF:** must stay before WP_WINCHESTER66 ("should always be the first weapon after pistols"). Pistol checks run from WP_KNIFE (or WP_PEACEMAKER) up to WP_WINCHESTER66. Search for both names; there are about 45 uses.
- **WP_SPENCER:** put it between the Lightning and the Sharps, or anywhere in the rifle range before the shotguns.

Two capacity limits come with two more weapons:

1. **STAT_WEAPONS is networked as 16 bits**, signed (`MSG_WriteBits(..., -16)` in Daemon's `msg.cpp`).
   - Today the weapons use bits 1-13. `WP_AKIMBO` (15) is used only in `entityState.time2` (`bg_misc.cpp`, around lines 2774 and 2883; `cg_players.cpp` around line 2369).
   - With two more weapons, WP_MOLOTOV becomes bit 15, the sign bit. A client that rebuilds `time2` from a received `ps->stats[STAT_WEAPONS]` gets bits 16-31 set by sign extension. WP_AKIMBO (17 by then) would then read as set.
   - Fix: mask `STAT_WEAPONS & 0xFFFF` where `time2` is built from it, or give the weapons field more room.

2. **The ammo array overflows.** The clip types sit after `WP_NUM_WEAPONS`: WP_BULLETS_CLIP .. WP_SHARPS_CLIP are 16..20 today, and `MAX_WEAPONS` is 21 (`bg_qsharedcompat.h`). After the change they are 18..22, so:
   - Raise `MAX_WEAPONS` to 23.
   - Add `ammo[21]` and `ammo[22]` to `playerStateFields` (`bg_misc.cpp`, around line 3283). Today `ammo[0..15]` go as a stats group and `ammo[16..20]` one by one.

The places to extend:

- **`bg_weaponlist` entries** (`bg_misc.cpp`). The new entries:

  | | Van Cleef Special | Spencer |
  |---|---|---|
  | v_model | `models/weapons2/vancleef/v_vancleef.md3` | `models/weapons2/spencer/v_spencer.md3` |
  | path | `models/weapons2/vancleef/` | `models/weapons2/spencer/` |
  | sort | `WPS_PISTOL` | the rifle sort |
  | clip | WP_BULLETS_CLIP | WP_CART_CLIP |
  | magazine | 6 | 7 (a real Spencer's tube holds 7) |
  | sounds | the Peacemaker's (`sound/weapons/peacem_`, `peacem_reload1.wav`) | the Winchester's (`sound/weapons/winch66_`, `rifle_reload1.wav`) |

  No new sound files exist.
- **Items** (`bg_itemlist`, `bg_misc.cpp`): add `weapon_vancleef` and `weapon_spencer`. Their world models are the e_ models, and their icons are `hud/weapons/vancleef` and `hud/weapons/spencer`. Copy the `weapon_peacemaker` and `weapon_winch66` entries; prices come from the weapons file.
- **Weapons file:** add the names to `code/game/bg_weaponcfg.cpp` (around line 88, with their key masks). Then add a `weapon vancleef { ... }` and a `weapon spencer { ... }` block to each `configs/weapons*.cfg` that a server may load. Check `tests/server/test-weaponconfig.sh`.
- **cgame** (`cg_weapons.cpp`):
  - The register switch near line 268 sets the flash light colour and the puff shaders by weapon. Add both guns.
  - Check the akimbo pairing logic near lines 1304 and 1542, which handles the Peacemaker specially.
- **Shop / buy menu:** search `code/ui` and the menu files in the package and in sg-pak0 for `peacemaker` and `winch66`.
- **Bots:** look up the bot weapon and item weights, and the fight bands added in the recent bot commits. Give the Spencer the rifle and Sharps behaviour of holding long-view spots.
- **Duel and modes:** add `duelSpread` and `duelDamage` for the new guns where the other bullet guns have them (`bg_weaponcfg.cpp`, around line 328).

## Checking the models without code

[ingame.py](ingame.py) shows any view model at any frame in the real client through cgame's `testgun`
cheat, for example:

```
python3 tools/newweapons/ingame.py ~/tmp/shots models/weapons2/spencer/v_spencer.md3:58
```

`testgun` shows one model, so it cannot show akimbo. For akimbo, use [preview.py](preview.py) in
Blender, which draws the pair as the game does (the left model mirrored and moved 2 units back).
Once the code is in, test in the game:
- draw and holster
- fire
- reload, both single and akimbo: the idle gun must leave the screen and come back
- the third-person model, including the holstered pistol
- the pickup model
- the icons in the HUD and the shop

## Rebuilding the assets

The scripts are in `tools/newweapons`. Run the Blender ones with Blender's Python (bpy), memory-capped
as usual. They import `md3`, `subdiv` and `analyze` from `tools/hdweapons`, which is not committed yet
(it is the user's working folder). Their inputs are outside the repository:

| input | where |
|---|---|
| 1.1's files, unzipped from sg_pak0.pk3 | `~/tmp/newweap/src` (`models/weapons2/{peacemaker,winch66}`, `hand.tga`, `bullet.jpg`, `winch97/winch97.tga`, `scripts/weapons.shader`) |
| the Buntline stock | `~/tmp/sgmodels/buntline/buntline.blend`, made by `~/tmp/sgmodels/buntline/build.py` |
| the cleaned Spencer | `~/tmp/sgmodels/spencer_ditmur/spencer_carbine.blend` (cloth, straps and carving removed, barrel shortened) |
| the Spencer textures | `~/tmp/newweap/spencer_tex`: Ditmur's `textures/` from `~/Downloads/1860-spencer-carbine-with-engravings.zip`, plus `Gun_Wood_{BaseColor,Normal}_plain.png` from `~/tmp/sgmodels/spencer_ditmur/` |

```
vancleef_build.py SRC STOCK_BLEND PKG [HDPKG]         # v_vancleef(_l), e_vancleef, vancleef.tga;
                                                       # HDPKG (build/hdpkg/smokinguns/sghdweap_src.dpkdir):
                                                       # also v_vancleef(_l) on the HD Peacemaker there
spencer_build.py  SRC SPENCER_BLEND TEXDIR PKG         # v_spencer, e_spencer, textures, CREDITS.txt
icon.py e_vancleef.md3 hud/weapons/vancleef.tga --search PKG SRC --tilt -5
icon.py e_spencer.md3  hud/weapons/spencer.tga  --search PKG SRC TEXDIR --tilt -8 --light 0.35 --contrast 1.5 --saturation 1.5
preview.py OUT.png FRAMES RIGHT.md3 [LEFT.md3] --search PKG SRC [--view eye|side|outside]
```

## Licence

The Spencer model and textures are "1860 Spencer Carbine with engravings" by Ditmur on Sketchfab
(uid 94a99d051c6b42deb67e2607a83d2f11), licensed CC BY 4.0. The attribution is in
`models/weapons2/spencer/CREDITS.txt`. It must also appear wherever the game credits third-party
assets, such as the README or the credits menu.

The Van Cleef Special is 1.1's Peacemaker with a stock modelled for this project. Its source model
used only for shape is listed in `~/tmp/sgmodels/buntline/ref/SOURCES.md`.
