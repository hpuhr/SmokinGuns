# Map rework: what was done, how, and with which tools

This is the overview of the Smokin' Guns map rework for the Daemon port (branch `daemon-port`, December 2026).
It says what was changed on every map, how the work was organised and checked, which scripts to use, and what is
still open. The details of each generator and of the lighting are in [README.md](README.md); this file points to
them instead of repeating them.

The Daemon port itself was started by others (slipher's SmokinGuns port); the map rework builds on it. Nothing of
it is released yet: test builds 0.2 and 0.3 went to testers, and 0.3 predates the lighting fixes described below.

## 1. The goal and the rules

All 1.1 maps get more shape and better light, while gameplay stays exactly that of 1.1:

- **Same layout, same collision.** 1.1's compiled BSP is decompiled; every brush stays. Brushes that get new
  geometry keep colliding through an unseen copy of their shader (`textures/sgmaps_hidden/...`), so players,
  bullets, footsteps and bots meet what they met in 1.1. The bot file (`.aas`) is rebuilt for every map, now with
  ladders (1.1's had none).
- **1.1's textures first.** New surfaces use 1.1's textures and their HD versions and normal maps from the HD
  packages. No image generation, no new textures, never an ESRGAN upscale as a texture.
- **Everything is compared with 1.1.** Every change gets before/after pictures from the same cameras: "before"
  from the real 1.1 engine (Daemon's renderer flatters 1.1 data), "after" from Daemon, judged in 1:1 crops region
  by region, not in shrunken overviews.
- **Brightness rule.** Nothing may be darker than in 1.1 at the same spot, so players stay visible. Where 1.1
  itself is dark (night maps, cellars, recesses) it stays darkish: about 1.0-1.15x of 1.1.
- **Light sources rule.** No 1.1 light source may go missing: every flame, lamp, window and every light that 1.1's
  lightmap shows must exist in the new map, with its brush or model where 1.1 has one.
- **Triangle budget.** Up to about 500k triangles per map; detail goes to buildings and cover before terrain.

## 2. What was done, map by map

35 recipes in `tools/maps/<map>/map.py` cover all 1.1 maps; four br_ maps are byte-identical to their dm_ map and
ship as aliases (`ALIASES` in the dm_ recipe): br_alamo_2, br_backwater, br_dawnfort, br_newtown. Where a br_ map
differs, `br_<x>/map.py` loads the dm_ recipe and overrides only what differs. All maps share the basics: bevelled
buildings with trim, crates with raised frame boards, modelled wagon wheels, weathered roofs, smoothed and blended
ground, relit with deluxe maps, bounce light and ambient occlusion.

| Map | What is special about it |
|---|---|
| dm_fort | The worked example: round-log palisade, bevels and trim, crates, wheels, blended terrain, scatter, weathered roofs |
| dm/br_newtown | ground.py for ground and rock; two-sun compile-only sky (1.1 was lit by suns the shipped shaders lost) |
| dm/br_dawnfort | bspmodels.py (1.1's baked models back); terrain with exact holes; caulk hull; sun 28 instead of 45 |
| dm/br_backwater | blendground.py; lostmodels.py; 1.1's ground brushes stay the collision; tunnel torches and fireplace relit |
| dm/br_alamo_2 | soups.py (1.1's baked model surfaces); sun 80 in a compile-only sky (today's q3map2 lights 1.1's 120 at 1.4x); 1.1's lost spotlights and upper-window lights back as fitted point lights |
| dm_lake, br_lake | logs.py (log relief on walls); Daemon water shader; cellars kept |
| dm/br_hangemhigh | ground blend from 1.1's alpha; wheels inside rings; sky room cut; window and lamp light raised |
| dm/br_lago | deluxe fix (black luxels); lantern and torch lights (surfacelight models no longer emit); leaf normals up |
| dm/br_coyotebluff | smooth_radius ground; vis-cluster culling; night sky for br; mine lit as in 1.1: one linear light per torch, unshadowed patches, missing lights from 1.1's light grid |
| dm/br_train | buildings `bands`; scrolling ground; moving canyon walls with rock-face models attached to the func_trains; coach lamps and night sky tuned |
| dm/br_nonamecity | terrain `axial` (texture scale on steep hills); upright hill brushes kept; ambient per variant |
| br_cobber | cliffs.py canyon walls; ground.py; lamps as light entities (linear outside, point lights in the mine tunnel); rock bevels |
| br_durango | cliffs.py with the sloped foot; ground.py; `_minLight` 19 |
| br_farm | buildings with corner trims; cliffs.py |
| br_mexico | plaster without normal maps (they drew grey relief) |
| br_comanchecanyon | cliffs.py with lock 1; lower ground floors kept (`ground_under_ground`); rock back to 1.1's walls; torches calibrated |
| br_santacruz | buildings only; ground scale fix (decompile 0.25 -> 1.1's 0.5); patch_weather for arches; patches cast no shadow |
| br_elpaso | lamps as calibrated point lights; blend caps; saloon gallery and bank lamps restored |
| dm_canyon | cliffs.py on 321 rock slabs; rock casts shadows; glass light per map; sky sun 70 |
| dm_dry | terrain on dunes with stairwells; window panes lit by unseen area-light brushes; 1.1's lost doorway lights found and restored |
| dm_mine | cliffs.py, mesh cut exactly at the sky; 37 lamps; flame brushes solid and visible again; jail window light |
| dm_sancuchillo | buildings on 1,612 brushes; cliffs.py with lock 1; arch patches weathered; interiors lit as 1.1 |
| dm_steamboat | paddle wheels and engine turn again (`rotating_models`); lanterns and lost fill lights; wheelhouse light |
| dm_station | rock box bevels; rooms that today's light left black (wagons, passenger car, gun room, upper rooms) lit by fitted fill lights |
| dm_tillian | interiors evenly lit, a bit brighter |
| du_highnoon | cellar doorway fill lights; sun 31 / sky 190 |
| du_showdown | rock and lighting matched to 1.1 |
| dm/br_ghosttown | brighter north walls, tower, rose wall and pane rooms; crypt torch lights moved out of the wall; lights inside solid brushes removed |

More per-map detail (settings, triangle counts, measured light per facing) is in each `map.py` and its commit
messages (`git log --oneline -- tools/maps/<map>`).

### The consolidation pass (21 December)

After every map was built, a pass fixed what showed in side-by-side reviews with 1.1:

1. **Too dark against 1.1.** Fill rounds on 23 maps (one round, only clusters of 10+ dark cells in playable
   space), then targeted fixes: dm_alamo_2 (street too bright, saloon and fort corridors too dark),
   coyotebluff's mines, dm_station's rooms.
2. **Rock in the way.** Rock meshes that covered stairs, rails, frames and sky openings went back to 1.1's walls
   (dm_mine, br_comanchecanyon, br_cobber, dm_canyon, du_showdown, br_durango, dm_station).
3. **Visible errors.** Black deluxe luxels mended on every map at package time; crate boards cut to non-rectangular
   faces; normals mended for lost models.
4. **Light sources audit.** Every map checked for 1.1 lights missing in the build; restored in dm_mine,
   dm_backwater, dm_newtown, dm_dry, br_elpaso, dm_steamboat, dm/br_ghosttown, dm/br_coyotebluff, dm_alamo_2.

## 3. How a map is built

    python3 tools/maps/build.py dm_fort                    # everything, final quality
    python3 tools/maps/build.py dm_fort --to tex --fast    # quick light, no bot file: for looking at shapes
    python3 tools/maps/build.py dm_fort --from light       # again from a stage

Stages: `decompile, models, edit, bsp, vis, light, tex, aas, package`. Work files go to `build/maps/<map>/`, the
package to `build/hdpkg/smokinguns/sgmap<name>_src.dpkdir/`. A recipe (`map.py`) has two steps of its own:
`models()` runs the generators under Blender, `edit()` rewrites the decompiled `.map` (hide replaced brushes, add
models, lights and worldspawn keys) and asserts the counts it expects.

What build.py does on its own:

- relights from a saved copy of the vis BSP (`work/<map>_vis.bsp`), never from the one the tex stage rewrote;
- writes a light check after every light run (`lightcheck.py`: mean light per facing, up/down/N/S/E/W, against
  1.1; warns at 2x; a per-map floor `LIGHT_FLOOR`, default 13);
- mends black deluxe luxels (`deluxefix.py`, also at package time with `patches=True`);
- turns q3map2's surface flags back into SG's `.tex` materials (sand, wood, metal; at most 200 lines so 1.1
  clients work too);
- builds the bot file with an mbspc that keeps ladders (`mbspc-ladders.patch`);
- copies the package for ALIASES and checks those BSPs really are identical.

A build is done when bsp.log, light.log and aas.log show no `************ ERROR` and no leak, and the AAS is built.

Tools needed: NetRadiant-custom's q3map2 and mbspc (`~/tools/netradiant/x/squashfs-root/usr/bin`), Blender 5 as
the Python module bpy (`BPY_PYTHON`), 1.1's data (`SG11`, default `/usr/games/smokinguns`). See README.md, "Tools".

## 4. Scripts in the repository

### Generators and map helpers (tools/maps/)

| Script | What it does |
|---|---|
| `build.py` | the stages above; per-map recipes; packages and aliases |
| `terrain.py` | open ground from GenSurf prisms: smoothed, noised, blended from 1.1's alpha; exact holes; `axial` projection |
| `ground.py` | brush ground or rock faces into one smoothed blended model; `smooth_radius` |
| `blendground.py` | dense towns: top faces of ground brushes, steps kept; `keep_under_ground` keeps lower floors |
| `cliffs.py` | flat rock slabs into a noisy marching-cubes rock mesh; sloped `foot` into the ground; opt-in `bevel`, `fade`, `uv_side` |
| `buildings.py` | bevels, trim, corner boards, crate frames (`tiles_11`), weathered roofs, `bands`, `skip_boxes`, occlusion |
| `palisade.py`, `logs.py` | round log palisades; log relief on walls painted with logs |
| `wheels.py` | modelled cart wheels from disc brushes |
| `scatter.py` | rocks and plants |
| `bspmodels.py`, `lostmodels.py`, `soups.py` | 1.1's baked misc_models back (the decompile drops them); `lostmodels` also mends normals |
| `glass.py` | legacy per-map glass copy; new maps keep 1.1's glass names (global fix below) |
| `deluxefix.py` | `deluxefix.py MAP.bsp LM_DIR [--dry]`: mends deluxe luxels lit by minlight only, and shared lightmap blocks |
| `lightcheck.py` | light per facing against 1.1 |
| `ladder_aas.py` | bot files with ladders for 1.1's other maps (package `sgbots_src.dpkdir`) |
| `sgbsp.py`, `mapfile.py` | BSP and .map reading and writing, SG's shader flags |

### Shared tools outside tools/maps

| Script | What it does |
|---|---|
| `tools/render_views.py` | headless Daemon renders: `--paks hd --map <map> --out DIR "x y z pitch yaw" ...` (`--paks orig` = 1.1 data in Daemon); sets `sv_novis 1` |
| `tools/sg11_shaders.py` + `tools/sg11_shaders.shader` | Daemon versions of 1.1's glass and water shaders, swapped into 1.1's shader files (1.1's draw white in Daemon). Maps keep 1.1's names |
| `tools/hdsky_horizon.py`, `tools/hdsky_sun.py` | HD skies: horizon cap, suns and moons where the maps' light comes from. Rerun `hdsky_horizon.py fix --install` after any HD package rebuild |
| `tools/hdtex_alpha.py` | puts back alpha on HD cutout textures that lost it (fern, webs, wanted posters) |

## 5. How the work was checked

- **Renders against 1.1.** Daemon: `tools/render_views.py`. 1.1: `sg11.py` in the texture showcase
  (`~/image_ai/work/smokinguns_textures/showcase/`; absolute paths only). Daemon draws 1.1's own BSP at 1.00-1.06
  of the 1.1 engine, so render ratios can be read as lighting ratios (awnings and slanting lamp light excepted).
- **Region-by-region review.** Every 1.1|Daemon pair is cut into tiles and compared at 1:1
  (`~/tmp/sgmaps/review/pairtiles.py PAIR OUT [cols]`). A region that differs is a finding to explain from data,
  not "the HD texture".
- **Light measured, not judged by eye.** Lightmaps of 1.1 and the build are compared at matched luxels, per facing,
  per 128-unit cell and per region; a dark spot is a finding only if it is a lower level, not a shadow in another
  place.
- **Geometry checks.** Holes (1.1 surfaces with nothing drawn in their place), lower ground floors lost, coplanar
  overlap (z-fight), lights inside solid brushes.

The check and calibration scripts written during the work are in [checks/](checks/), with a README of their
own; the recurring ones are candidates for build.py checks:

| Script (in `tools/maps/checks/`) | What it does |
|---|---|
| `pairtiles.py` | 1:1 tiles of a 1.1\|Daemon pair, the required review |
| `holes.py ORIG NEW` | 1.1 opaque surfaces with nothing drawn in their place |
| `groundholes.py` | lower ground floors lost under overlapping ground |
| `coplanar_bsp.py` | overlap of all drawn surfaces in a compiled BSP (z-fight) |
| `floorstat.py`, `floor_grid.py`, `clcheck.py` | light floor and shade vs 1.1; dark 128-u cells clustered; level difference vs shifted shadow |
| `halo.py`, `winprobe.py`, `lightpatch.py` | over-lit cells after a change; light round 1.1's emitters; editing a map's own script files |
| `lostlight_grid.py` | grid over 1.1's lightmaps: bright spots with no source = lost 1.1 light entities |
| `lampprobe.py`, `lampprobe_steamboat.py` | 200 rays from a light through both BSPs; calibrate strength by two probe runs |
| `lightaudit.py`, `ringred.py`, `lightsolid.py` | 1.1 light sources missing in a build; red excess round flames; lights inside solid brushes |
| `lightfit.py`, `torchfit.py` | fit point lights to 1.1's lightmap minus the build's (NNLS) |
| `relight.py`, `setkey.py` | change a worldspawn key in the vis BSP and relight without a rebuild |
| `sg11direct.py` | 1.1 shots without slide compensation (narrow rooms) |

Some of them were written for one map and name it inside; checks/README.md says which.

## 6. Lighting: the recipes that worked

Today's q3map2 does not light 1.1's data the way 1.1's compiler did. What was learned (details and numbers in
README.md, "Lighting with today's q3map2"):

- **Sky and sun.** A compile-only sky copy `WORK/base/smokinguns/scripts/aa_<map>_sky.shader` (read before the pk3
  shaders, never packaged) sets the sun 1.1 really had: lost suns (newtown), intensity (dawnfort 28, train 60,
  alamo_2 80: today's q3map2 lights sunlit up faces about 1.4x brighter), night skies per variant. With several
  sky shaders, q3map2 may light from only one: put all suns into one.
- **Light floor.** `_minlight` to 1.1's floor; 1.1's floor can sit above its own key. `_ambient` has no effect
  today; a weak `_floodlight` stands in for it.
- **Lost light sources.** 1.1's BSP keeps no light entities, and flames or lamps that became models emit nothing.
  Find them as lit pools with no emitter, red excess round flames, spotlight targets (`info_null`) with no light,
  or glass whose inner face is brighter than its outer face. Fit point lights to the difference; one linear light
  per torch where a torch lights a whole cave.
- **Lamps.** Point lights, not linear ones, where rooms connect (linear reach is about 0.94 x light / fade units);
  place them outside the lamp box; calibrate by rays from the light.
- **Glass.** Surfacelight per map against the rooms by the panes; `q3map_backsplash` chosen by the glass/wall ratio
  against 1.1 (0 only where those rooms still reach 1.1). For map-local shaders put compile values into the work
  copy of the game shader: q3map2 reads scripts in directory order and the first definition wins.
- **Shadows.** 1.1 lit without `-patchshadows`: patches go into a func_group with `_castshadows 0`
  (`unshadowed_patches()`). Rock meshes must cast shadows; hidden nodraw brushes cast almost none.
- **Brushes and contents.** q3map2 takes a brush's contents from its first side: a nodraw first side made 1.1's
  flame brushes nonsolid. A light inside a solid brush lights nothing.

## 7. How the work was organised

The maps were done by parallel agents, each owning one map or a variant pair, with a lead reviewing every result at
1:1 against 1.1. The working notes are local, under `~/tmp/sgmaps/`:

- `BRIEF.md`: the brief every map agent got (rules, style, lessons per round).
- `CONSOLIDATION.md`: what each agent built: shared generators, helpers copied between recipes, techniques per
  map, lighting recipes, engine issues found, and the consolidation pass with its results.
- `QUEUE.md`: order and log of the work.
- `reports/<agent>.md`: every agent's final report.
- `open_issues/`, `<map>/`, `*_fix/`: review pictures (1.1 left, new right) and the per-map scratch scripts; the
  reusable ones were copied to `tools/maps/checks/`.

Each finished, tested step was committed on its own (`git log --oneline -- tools/maps`, 175 commits).

## 8. Open points

- **dm_station.** The rooms that today's light left black are lit by fitted fill lights, but the wagon bench
  compartments and a few walls are still 0.7-0.9x of 1.1. Fill lights can't reach them without over-lighting the
  faces next to them. Next step: per-map light flags in build.py (no `-fast`, more bounce) to test whether 1.1's
  indoor light comes back by itself.
- **Small accepted differences.** Fires and torches have less light right round the flame (0.7-0.8x within 16
  units), point lights can't match 1.1's falloff there. The dm_mine hearth glows redder than 1.1. Awnings render
  1.4x in Daemon even on 1.1's own BSP. Small geometry flaws in dm_mine (spikes by a ladder rail, streaks in one
  corner).
- **dm_mine collision.** 1.1's jail-bar panels are nonsolid in 1.1 but player clip in the build; left as built.
- **Code to merge** (from CONSOLIDATION.md, section 6): three ways to bring back 1.1's models (bspmodels,
  lostmodels, soups) into one; three ground generators; boilerplate copied into every `map.py` into a shared
  module; one lights module and one ray-probe calibration tool instead of five; holes and z-fight checks as build
  stages; `unshadowed_patches()` and a light per lost flame as build.py options.
- **Not started.** A roof generator (shingle rows, ridge caps, eaves); carrying later techniques back into the
  maps finished first.
- **Release.** The test build 0.3 predates the lighting fixes; the next test build needs the current packages.
