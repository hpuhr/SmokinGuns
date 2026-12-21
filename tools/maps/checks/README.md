# Check and calibration scripts of the map rework

These scripts were written while the maps were reworked, to compare each map with 1.1 and to calibrate its lights.
They are kept as they were used, with the absolute paths made relative to this repository. They are tools for
looking at a map, not build stages: run them by hand from this folder (`python3 tools/maps/checks/<script>.py`).
The overview of the rework is [../readme_map_rework.md](../readme_map_rework.md).

They read 1.1's BSP from the 1.1 data (`/usr/games/smokinguns`), the build from `build/maps/<map>/` and the
package from `build/hdpkg/smokinguns/`. Some import `tools/maps` modules (bspmodels, lightcheck, mapfile) or
`floorstat.py` from this folder. `Q3MAP2` and `SG11PY` (the 1.1 render script) can be set as environment
variables.

Some were written for one map and name it inside (marked "map-specific" below): change the map name and the
work folder in the script before using it on another map.

## Review

| Script | Use | What it does |
|---|---|---|
| `pairtiles.py PAIR.jpg OUT [cols]` | every review | Cuts a side-by-side 1.1\|Daemon pair into tiles, each stacking the same region of 1.1 over Daemon at 1:1. Any region that differs is a finding to explain |
| `sg11direct.py VIEWS.json OUTDIR WxH MAP` | 1.1 renders in narrow rooms | Runs the 1.1 render script without its slide compensation, which pushes cameras out of small rooms |

## Geometry

| Script | What it does |
|---|---|
| `holes.py ORIG.bsp NEW.bsp` | Opaque 1.1 surfaces with nothing drawn in their place in the rebuilt map (walls or floors culled by the generators) |
| `groundholes.py ORIG.bsp NEW.bsp [REGEX] [DZ]` | 1.1's ground faces sampled every 4 units: lower ground floors lost where two ground levels overlap (holes.py misses these) |
| `coplanar_bsp.py` | Drawn triangles of a compiled BSP that lie on other drawn triangles (z-fighting), brush faces and models alike |

## Light against 1.1

| Script | What it does |
|---|---|
| `floorstat.py MAP [--pkg DIR]` | The light floor and the shade of 1.1 and of the build, matched over 1.1's darkest luxels. The module the others import (`samples()`) |
| `floor_grid.py MAP [--cell 128]` | Light per 128-unit cell against 1.1, cells below 0.9 clustered |
| `clcheck.py MAP GRIDTXT [--min 10]` | For each cluster of floor_grid.py: percentiles of 1.1 and of the build, to tell a lower level from a shadow in another place |
| `halo.py MAP VARIANT_DIR` | After a light change: the cells it raised, flagged where they pass 1.3x of 1.1 |
| `winprobe.py MAP SUBSTR...` | Light round 1.1's surfaces whose shader matches (windows, lamps), 1.1 against the build |
| `lightpatch.py MAP SCRIPTSDIR SHADER=FACTOR...` | Scales a shader's surfacelight in the map's own work scripts. q3map2 reads a scripts folder in readdir order and keeps the first definition, so a compile-only copy does not always win |

## Lost and weak light sources

| Script | What it does |
|---|---|
| `lightaudit.py MAP` | 1.1 light sources missing in the build: lit areas of 1.1 with no matching light in the build |
| `ringred.py MAP --new BSP --lm DIR X,Y,Z ...` | Red-channel excess over the floor in bands of 8-32, 32-64 and 64-96 units round a flame, 1.1 against the build (a torch that gives no light shows ~0) |
| `lightsolid.py MAP PKG` | Light entities of the build's .map that sit inside a solid brush, where they light nothing. PKG is the package name, e.g. `sgmapmine` |
| `lostlight_grid.py WHICH AXIS SIGN PLANE A0 A1 B0 B1 STEP` | Lightmap brightness on a grid over a plane, for 1.1 (`old`) or the build (`new`): bright spots in 1.1 with no source are lost light entities. Map-specific (dm_dry); uses lampprobe.py |

## Calibrating lights

| Script | What it does |
|---|---|
| `lampprobe.py [lamp\|POSITIONS.json] [RMAX]` | What each light lights, measured alike in 1.1 and the build: 200 rays from the light's position through both BSPs. Calibrate a strength by two probe runs. Map-specific (dm_dry) |
| `lampprobe_steamboat.py [lamp] [RMAX]` | The same for dm_steamboat, with its pendulum lanterns. Map-specific |
| `lightfit.py T1[,T2...] X0 X1 Y0 Y1 Z0 Z1` | Fits point lights (non-negative least squares) to 1.1's lightmap minus the build's, for 1.1's lost spotlights aimed at the info_nulls T1... Map-specific (dm_alamo_2) |
| `torchfit.py MAP [OFF]` | Fits the light of torches standing at a wall to 1.1's light in bands round each flame. Map-specific (dm_ghosttown's crypt) |
| `relight.py AMBIENT [k=v ...]` | Relights the vis BSP with changed worldspawn keys, without a rebuild. Map-specific (br_durango); writes to `build/relight/` |
| `setkey.py KEY VALUE` | Changes a worldspawn key in the vis BSP's entity lump and the .map, so the next `--from light` uses it. Map-specific (dm_steamboat) |

## Candidates for build.py

holes.py, groundholes.py, coplanar_bsp.py and lightsolid.py would make good automatic checks after a build. The
five lamp calibrations (lampprobe and the per-map scripts of the maps) could become one ray-probe tool.
