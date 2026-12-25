# Maps: 1.1's layouts with more shape and better light

These tools rebuild Smokin' Guns 1.1 maps for the Daemon port. The layout, the collision and the gameplay
stay those of 1.1. What changes is what the player sees: smooth ground instead of big flat facets, round
logs instead of flat walls with painted spikes, buildings whose edges and openings have depth, and new
lighting. The result is a package in `build/hdpkg/smokinguns/` whose map files override 1.1's.

dm_fort is the worked example. Its settings are in `dm_fort/map.py`.

## The idea in short

1. **Start from 1.1's compiled map.** There are no 1.1 map sources, so `build.py` decompiles the BSP from
   `sg_pak0.pk3` with q3map2 (`-convert -format map`). Brushes, entities and texture alignment survive.
   Faces 1.1 never drew (caulked or covered) come back with default texture settings. That doesn't
   matter, because they stay hidden.
2. **Keep the brushes as collision, show models.** Every part that gets new geometry is built in Blender
   and baked into the BSP as a `misc_model`. The brushes it replaces stay in the map, but with an unseen
   copy of their shader. So players, bullets, footsteps and bots meet exactly what they met in 1.1.
3. **Keep the textures where they were.** Model faces get 1.1's texture projection
   (`mapfile.texture_vecs`, the same maths as q3map2), so a converted wall shows the same planks in the
   same place. The HD texture packages then apply to the models as they do to brushes.
4. **Light it again.** q3map2 relights the whole map with deluxe maps (light direction, so the HD normal
   maps work), bounced light, ambient occlusion (`-dirty`) and external 1024² lightmaps. Daemon reads all
   of these.
5. **Look at it next to 1.1.** Every change gets before/after pictures from the same cameras. "Before"
   comes from the real 1.1 engine (Daemon's renderer flatters 1.1 data), "after" from Daemon. Judge
   1:1 crops, not shrunken overviews.

## Tools

- **NetRadiant-custom** (q3map2 and mbspc). The Linux AppImage from https://github.com/Garux/netradiant-custom
  releases, unpacked with `--appimage-extract` into `~/tools/netradiant/x/squashfs-root/`. Other places
  are set with the `Q3MAP2` and `MBSPC` variables. q3map2 has no "smokinguns" game: `build.py` runs it as
  `-game quake3 -fs_game smokinguns`.
- **Blender 5 as a Python module** (bpy, with numpy, scipy and PIL), for the mesh work. Set it with
  `BPY_PYTHON`. The map's steps run it memory-capped with `systemd-run`.
- **1.1's data** in `SG11` (default `/usr/games/smokinguns`).

## Running it

    tools/maps/build.py dm_fort                    # everything, final quality
    tools/maps/build.py dm_fort --to tex --fast    # quick lighting, no bot file: for looking at shapes
    tools/maps/build.py dm_fort --from edit        # again from a stage

The stages are `decompile, models, edit, bsp, vis, light, tex, aas, package`. Work files go to
`build/maps/<map>/`, the package to `build/hdpkg/smokinguns/sgmap<name>_src.dpkdir/`.
`run-sgpx.sh client`, `run-sgpx.sh server` and `tools/render_views.py` load that package like the HD
texture packages (the bundle's `smokinguns.sh` and `server.sh` too). The server needs it as much as
the clients: it runs the map's BSP, and players must have the same one.
After a `--fast` build without `package`, copy `maps/<map>.bsp`, `<map>.tex`, the lightmap folder
`maps/<map>/` and the map's game shaders (`base/smokinguns/scripts/sgmaps_<map>.shader` of the work
folder, to `scripts/`) into the package by hand to look at it. Bots need the full build's `.aas`.

A full dm_fort build has two slow parts: lighting and the bot file (mbspc builds single-threaded). The
Blender steps and the BSP stage are quick.

## What is special about SG maps

- **Materials live in `maps/<map>.tex`.** SG's 1.1 compiler stored each shader's *index* in the BSP's
  shader surface flags. The game looks the real flags up in `maps/<map>.tex`: sand, wood, metal and so on,
  for footsteps, bullet impacts and debris colour (`trap_Trace_New` in `code/game/g_main.cpp`). q3map2
  writes real flags. The `tex` stage (`sgbsp.fix_shader_flags`) turns its BSP back into SG's form and
  writes the `.tex`. Shaders 1.1's map had keep their old line. New ones get their texture folder's
  material (`sg_sand` gives sand, and so on). `textures/sgmaps_hidden/X` takes X's line. A map can map
  further names in `TEX_ALIASES`.
- **The bot file must match the BSP.** botlib refuses an `.aas` whose checksum isn't that of the BSP, so
  any rebuilt map needs a new `.aas`. The `aas` stage makes it with mbspc (`-optimize -forcesidesvisible`).
  On 1.1's own BSP this gives nearly the same file as 1.1's (2,145 against 2,173 areas), so mbspc's
  default player size fits SG. `maps/<map>.ai` is copied unchanged.
- **Ladders in the bot file.** 1.1's bot files have no ladders at all, so bots never climbed to a roof.
  mbspc reads surface flags from the BSP, where SG has shader indexes, and drops ladder contents from
  Quake 3 maps anyway. The `aas` stage therefore runs an mbspc built with `mbspc-ladders.patch`
  (`MBSPC_LADDERS`, default `~/tools/mbspc-ladders/mbspc`) on a copy of the BSP with the `.tex` flags
  written in. `ladder_aas.py` does the same for all of 1.1's other maps, into the package
  `build/hdpkg/smokinguns/sgbots_src.dpkdir` (dm_newtown: 0 ladder links before, 122 after).
- **Credits.** Keep the map's `message` as 1.1 has it, with the original author only
  ("Fort - by Lt.Frag"); a remaster adds no name of its own.

## Textures: 1.1's own first

New surfaces use 1.1's textures, whose HD versions (and normal maps, `<name>_norm.png`) the texture
packages already have. 1.1 has far more than one map uses: bark, sands, dirts, planks. Look through the
pk3 files for the material you need and check which have HD versions and normal maps in
`build/hdpkg/smokinguns/sghd*_src.dpkdir` before thinking of a new texture. dm_fort's logs use
`sg_wood1/wood_treebark2`, their points and the trim boards `sg_wood2/wood_wood28c`, the ground
`sg_sand/sand_desert2` blended with `sg_sand/sand_desert1`.

## Game shaders of a map

A map module can define shaders the game needs, such as dm_fort's ground blend (`GAME_SHADERS` in
`dm_fort/map.py`). The `edit` stage writes them to `base/smokinguns/scripts/sgmaps_<map>.shader`, where
q3map2 reads them, and the map's `package()` copies them into the package. Daemon reads its own stage
keywords (`diffuseMap`, `normalMap`); q3map2 ignores those and reads the `q3map_` ones. Name new shaders
in a texture folder of the right material (`textures/sg_sand/...` is sand) or alias them in
`TEX_ALIASES`.

The ground blend: two lit stages, the second `blendFunc blend` with `alphaGen vertex`. The vertex alpha
comes from the terrain model: q3map2 reads PLY files through assimp with their vertex colours and keeps
the alpha through `-light` (OBJ has no alpha).

## Shaders that only q3map2 sees

`compile/smokinguns/scripts/` holds shaders that only exist while compiling. They are never shipped, so the
game draws these surfaces with 1.1's shaders.

- Ground textures without a shader of their own get `q3map_shadeAngle`. Their light is then smoothed
  across the facets of terrain brushes (phong). This alone takes away most of the faceted look.
- `textures/sg_sand/sgmaps_clip`: the invisible collision of a terrain model.
- `build/maps/<map>/base/.../zz_sgmaps_hidden.shader` is written by the `edit` stage: one
  `textures/sgmaps_hidden/X` per shader X of a brush that a model replaces. Each is `nodraw` and `trans`:
  solid, unseen, no shadow (the model casts it).

## The generators

All five are run by a map's `models()` step with a settings dict, and write OBJ (or PLY) files plus a JSON
report.

**About the OBJ and PLY files:** q3map2 reads both as y-up: `(x, y, z)` becomes Quake `(x, -z, y)`,
texture v becomes `1 - t`, and the face order is reversed. `terrain.write_obj` and `terrain.write_ply`
handle that. Write faces counter-clockwise seen from the front, in Quake coordinates. Use one `misc_model` per shader
(`"_remap" "*;textures/<shader>"`) with `"spawnflags" "4"` (lightmapped like brushes) and
`"_castshadows" "1"`.

### terrain.py: ground made of GenSurf prisms

For maps whose ground is a height field of triangular prism brushes with one top texture (dm_fort has
800).

- It rasterises the prisms' tops into a height field (`step` units), smooths it (`sigma`) and adds
  band-limited noise (`noise`: wavelength, amplitude on flat ground, amplitude on slopes).
- The ground keeps its old height wherever another brush stands on it (buildings, fences, walls, the
  sky box), blending into the new shape over `lock_blend` units. So nothing floats or sinks.
- Decimation still moves the seen mesh a few units off the old height beside a brush, which opens a slit
  of light under crates and steps. `sink_grounded` therefore lowers the flat bottom (normal pointing down
  within 18°) of every brush that stands on the old ground by 16 units (dm_fort: 313 brushes). Slanted
  bottoms stay: lowered, a wheel rim's lower faces grew "skis" into the ground.
- Where players can walk, the change is capped at `limit`. In parts that 1.1's clip brushes close off it
  may be `limit_out`, with stronger noise (`noise_out`).
- Blender decimates it to `tris` for the visible mesh and to `clip_tris` (sampled every `clip_step`)
  for the collision copy. The collision becomes q3map2 autoclip brushes: `misc_model` with
  `"spawnflags" "514"` (CLIPMODEL + EXTRUDE_DOWNWARDS) and `"_clipdepth" "32"`.
- The report gives the largest change where players walk and how far the collision lies from the
  visible surface. On dm_fort that is at most 24 units, and within 3 units for 99% of the ground.
- The terrain's triangles make many small bot areas: dm_fort went from 2,154 to about 21,900.
- With `blend` it writes `terrain.ply` with a vertex alpha: the weight of a second ground texture for a
  blending game shader. The weight is broad noise (`noise`: wavelength, weight), more on slopes
  (`slope`), more in the clipped outside (`outside`), shifted by `bias` and soft-edged by `softness`.
  Decimation leaves flat ground as large fans, across which a vertex alpha could only change linearly:
  edges longer than `max_edge` are split where the weight along them is not linear within `tol`.

### palisade.py: flat log walls become round logs

For walls drawn as a flat brush with a log texture, plus a strip of alpha-tested spikes on top.

- Logs (`diameter`, `sides`) stand on each wall brush's centre line, from below the ground to `top`,
  with a cone (`tip`). Size and height vary a little; they lean in and out of the wall, hardly along it.
- The logs are at least 1.16 times the spacing wide. The report's `max_gap` is the widest opening between
  neighbours over their height (negative: they overlap everywhere; dm_fort: by 0.99 units or more).
- Bark (`bark`: a tiling 1.1 texture, `repeat` units) runs around each log at its true size from a random
  place; its wrap seam lies along the wall, where the neighbours cover it. The points have their own
  texture (`cut`), so they look axe-cut.
- The wall brushes stay as unseen collision; the spike strips (non-solid) are deleted. Rails on the walls'
  tops (`on_walls`) are hidden too, as the points cover them; where one ran over a gate, a horizontal log
  (`lintels`) holds what hangs from it.

### buildings.py: brushwork with bevels and trim

For the opaque brushwork of buildings, crates, steps, wagons and the like.

- **Which brushes:** a world brush is converted when all its seen faces have plain opaque shaders. Alpha,
  blending, light-emitting, sky, deformed and animated shaders stay brushes: fences, plants, lamps,
  ladders, wheels. Entity brushes (`func_breakable`) stay too, and so do brushes another generator hid.
- **Faces:** a face is dropped when it is caulked, covered by other brushes, or faces down onto the ground.
  "Covered" is tested on points every 4 units over the face: testing only a few points dropped faces
  that were partly visible, which left holes.
- **Bevels:** an edge between two seen faces gets a bevel unless another brush touches it anywhere along
  its length, stands on either face right beside it (probes most of a bevel's width in from the edge, just
  above each face: a chimney on its flared base, with the base's top partly seen inside the flue, got a
  dark groove all round), or the edge runs on into a neighbouring brush. Walls, roofs and beams are often built of
  several brushes in a row; bevelling each piece cut a notch at every seam (the dashed roof edges), and a
  bevel beside a touching brush opened a sliver of light. Edges shorter than `bevel_min_edge` aren't
  bevelled either, and that is the triangle budget's knob. Posts and beams (thin boxes) get a wide bevel,
  so they look hewn; walls get about 1 unit.
- **Coplanar faces:** where faces of two solids lie in one plane and face the same way, both would be
  drawn and flicker (z-fighting). For brushes, q3map2 removes one of them; models need it done here.
  `cut_coplanar` keeps the earlier solid's face whole and cuts the overlap out of the later one (convex
  pieces, same texture projection). On dm_fort that is about 94,000 square units, mostly stacked wall
  boards. To check, look for triangles whose centre lies on another same-facing triangle in the same
  plane: there should be none, and the area in must equal the area out plus the area cut.
- **Trim:** boards (`trim`: a texture of wide planks and the texel column of a clean plank in it) go
  around faces whose shader matches `window` (sides, header, sill) or `door` (sides, header). Corner boards
  go on the convex outer corners of walls (`wall`, minus `not_wall`). Walls stacked from several brushes
  count as one. A board's grain runs along it, and it is only placed where the wall is behind it.
- **Texture of a bevel:** the projection of the seen original face nearest in direction. (bmesh gives a
  bevel face the material of any face at the corner, often an end face whose projection runs along the
  bevel: one texel column smeared over it.) To check, measure the texture stretch per triangle in the
  OBJ files: the largest ratio of the two singular values of the 3D-to-texel map should stay near 1.1's
  own uneven scales (up to about 5).
- Trim boards are visual only: players and bullets pass their 1–2 units.
- **Crates** (`crates`): 1.1's crate textures paint a frame and a diagonal brace on each face, and 1.1
  cut the texture off at any edge (a 48-unit face showed 1.5 tiles). Each crate face is refitted to
  whole tiles, as many as keep a tile near square, with 1.1's rotation and flips (`fit_crate`). Sides are
  fitted from the brush's bottom before `sink_grounded` (`old_bottom`). Then the painted parts stand out
  as boards (`crate_boards`, about 0.04 of the tile): posts, rails, and a slightly lower brace whose ends
  tuck under the frame. `layout` gives the parts in tile units, measured on the texture: the posts' and
  rails' widths, the brace's centre line and width. If the brace is off by a few hundredths, its painted
  shadow lands on the board as a dark stripe. Board tops carry the face's texture. Their sides carry it
  too, projected along the face normal (`Solid.proj`), so an edge shows its own board's wood. A crate
  with boards isn't bevelled itself; the boards are, as if apart. dm_fort: 278 faces, 1,650 boards,
  about 17,600 triangles.
- **Weathered roofs** (`weather`): large roofs tile as visibly as the ground did. Faces of the listed
  shaders that look up at least `min_up` (roofs, not walls of the same boards) are cut into `cell`-unit
  cells and written as PLY with a noise vertex alpha (`weathering`: octaves of value noise, cut by
  quantile so that about `cover` of each shader's area gets patches). Each listed shader maps to a copy
  whose second stage darkens by that alpha (`map $whiteimage`, `blendFunc GL_ZERO
  GL_ONE_MINUS_SRC_ALPHA`, `alphaGen vertex`), up to `strength`. A tinted copy of the texture would be
  nicer, but Daemon ignores `alphaGen vertex` next to `rgbGen const`: the tinted stage covered whole roofs.
  Strong patches read as cloud shadows; dm_fort uses 0.3. dm_fort: 2 shingle and 4 plank roof shaders.

### scatter.py: rocks and plants

For desert ground made by terrain.py. 1.1 has no rock or plant models, so they are built here and take
1.1's textures.

- Rocks: an icosphere cut by random planes, flattened, flat-shaded, a quarter in the ground, with the
  texture projected per facet like a brush. Only deep in the clipped parts, where no one walks: they have
  no collision.
- Plants: crossed quads with 1.1's dry plant and grass textures, in broad patches; where players walk
  only a few small ones, so they hide no one. Their shaders are copies of 1.1's with
  `q3map_forceSunlight` (`PLANTS` in `dm_fort/map.py`): a two-sided quad has one lightmap, lit from its
  front, so plants facing away from the sun came out black. Vertex-lit plant shaders (`rgbGen vertex`)
  come out black on a misc_model.
- Nothing stands within `keep_off` units of a brush, and everything stands on the seen ground mesh.

The terrain's change is capped with a soft knee (`soft_limit`): a hard clip bent the ground sharply along
the contour where the change reached the cap.

### wheels.py: flat alpha discs become modelled wheels

1.1's cart wheels are discs two units thick with an alpha-tested wheel texture (`metal_cartwheel`,
non-solid). On wagons they sit in a ring of 16 brushes that draws the rim.

- Each disc becomes a wheel: rim, 12 spokes, hub and nut, after joekari's painted wheel
  (`wood_wheel1_trans`). Its fronts carry that texture projected along the axle, alpha-tested to the
  painted outline; the tread and the sides carry its edge strip (`wood_wheel1_edge`). `layout` gives the
  painted wheel in units of its outer radius (rim, hub, spoke width, the spokes' angles), measured on the
  texture. Each wheel is turned by a random angle.
- A disc in a brush rim takes the rim's radius, width and centre, and the rim's brushes are hidden (solid
  and unseen, `rims` in `wheels.json`). The discs are deleted.
- Both shaders are copies in the map's game shader (`cull none`, lightmapped): joekari's own wheel shader
  is vertex-lit, which comes out black on a misc_model.
- dm_fort: 21 wheels (18 on wagons), 11,600 triangles.

## Lighting with today's q3map2

1.1 was compiled with an older q3map. Today's q3map2 lights the same keys differently in several ways,
found while relighting the 34 maps. Each point below names the map where it was measured.

- **Sky light has one colour, whatever the sky shader says.** On dm_ghosttown, changing
  `q3map_lightImage`, `q3map_lightRGB` or the editor image of the sky shader gave byte-identical
  lightmaps (4 relights). 1.1's blue night shade came back from a second, coloured fill sun in the
  compile-only sky shader. It shines from overhead, spread wide (`q3map_sunExt .24 .27 1 61 0 90 85 64`),
  and the sky light is lowered to match.
- **The default backsplash leaks through thin walls.** Without `q3map_backsplash`, q3map2 lights from a
  point 23 units behind each surfacelight face, at 5% of its strength. A chandelier 28 units inside
  dm_station's hotel lit a pool on the front wall outside (lightmap 164 against 1.1's 20). Glass gets lit
  by its own light and looks milky (dm_coyotebluff, dm_lago). Compile-only light copies get
  `q3map_backsplash 0 0`; windows that should light their own frame get a small value chosen against 1.1
  (`q3map_backsplash 3 23` on coyotebluff, 1 on nonamecity).
- **Window panes of brush entities emit from every face.** A pane's edges and outer face lit bright rims
  on the walls outside (dm_station's hotel front: 63 against 1.1's 22). The panes emit nothing now. An
  unseen copy of each inner face, as a world brush, lights the room behind it (dm_station `ENTITY_LIGHTS`).
- **Inverse-square lamps matched at the lamp leave rooms dark.** A point light strong enough to match
  1.1 right by the lamp lit dm_station's hotel rooms to 0.3-0.4 of 1.1. Use linear falloff for room fill:
  `spawnflags 1` with `fade` (0.08-0.12 there). Linear light reaches about 0.94 x light / fade units, so its
  strength and reach can't be tuned apart. Where rooms or tunnels connect, inverse-square points are
  still the right choice (br_cobber's mine, dm_mine).
- **q3map_surfacelight is ignored on brush entities.** func_breakable glass and brush lamps (func_flare
  glass_lamp) light nothing, although their shaders carry a surfacelight (br_cobber, dm_mine). Give them
  point lights, calibrated per lamp against 1.1's lightmaps by rays from the light (lampprobe), or unseen
  world copies of their faces (above).
- **Patches lit only by `_minLight` render black.** Their deluxe luxels hold no light direction, and Daemon
  shades by it (du_highnoon's cellar vaults). The package stage runs `deluxefix.py` with `patches=True` on
  every map. The light stage's run, without patches, mends brush faces and models. For a finished map,
  `build.py MAP --from package` is enough.
- The light check (`lightcheck.py`, run after each light) measures light above 1.1's floor of the light.
  The default floor is 13. A map whose 1.1 floor is different sets `LIGHT_FLOOR` in its map.py
  (dm_ghosttown: 9.9).
- **1.1's floor of the light can sit above its `_minlight` key.** br_cobber's 1.1 lightmaps bottom out at 10
  (37% of luxels) with `_minlight 8`; today's q3map2 gives exactly 8, and shaded views rendered at 0.78-0.86
  of 1.1. Compare the most common lowest luxel of 1.1's BSP with the build's and set `_minlight` to 1.1's
  real floor (cobber 10, nonamecity 26/25, lake 7, train 3). `_ambient` changes nothing today (dm_alamo_2:
  identical lightmaps at 8, 12 and 15); a weak `_floodlight` stands in for it.
- **Glass surfacelight gives less light than in 1.1, by a different amount per map.** 1.1's 600 lit
  dm_canyon's window wood to about 0.6 of 1.1; 1150 brought it to 1.0. On br_cobber, with far more panes,
  1150 put the walls at 1.3-1.85 of 1.1, so it kept 600. Calibrate per map against the rooms by the panes
  and the per-facing ratios. `q3map_backsplash 0` takes the light away from the rooms right by the panes:
  keep it only where those rooms still reach 1.1.
- **The first definition of a shader wins, and scripts are read in directory order.** q3map2 reads a
  scripts folder in readdir order, not alphabetically. A compile-only `aa_` copy reliably beats only pk3
  shaders; against the map's own `sgmaps_*.shader` it wins by chance (dm_hangemhigh and br_hangemhigh read
  them in opposite orders). Put compile-only values for map-local shaders into the work copy of the game
  shader text, and check the light log's "entering scripts/" order.
- **Spotlight targets come from the BSP.** `q3map2 -light` takes extra light entities from the .map, but
  looks up a spotlight's `target` in the BSP's entity lump. A new `info_null` needs a build `--from bsp`,
  or the spot becomes a point light ("missing target").
- **Per-facing means hide local dark areas.** Check 1.1 against the build at the same spots (luxels sampled
  densely over the surfaces, grouped into cells), and tell a shadow in another place from a lower level
  before adding fill lights.
- **No 1.1 light source may go missing.** Lights get lost in four ways:
  - A flame or lamp surface that became a misc_model or brush entity emits nothing in q3map2: add a point
    (small lamps) or a linear light (torches lighting a whole room, coyotebluff) per source in map.py.
  - q3map2 takes a brush's contents from its first side: a brush whose first side is nodraw loses its
    contents (1.1's flame1 brushes went nonsolid in dm_mine and dm_backwater). Give every side the real or a
    hidden copy of the shader.
  - A light inside a solid brush lights nothing (ghosttown's light_points): test positions against the
    brushes.
  - 1.1's light entities were stripped from its BSP. Find them as lit pools with no emitter, red excess
    32-64 u round flames, `info_null` spot targets with no light (dm_alamo_2 t1..t30), or glass whose inner
    face is brighter than its outer face (alamo's upper windows). Fit points to 1.1's lightmap minus the
    build's.
- **Daemon draws 1.1's own BSP at 1.00-1.06 of the 1.1 engine**, so render ratios against 1.1 can be read
  as lighting ratios. Exceptions are awnings (1.4x) and slanting lamp light, which Daemon draws brighter
  than its lightmap.
- **Today's q3map2 lights 1.1's sun about 1.4x brighter on up faces** (dm_alamo_2's sunExt 120 needed 80 in a
  compile-only `aa_` sky copy). Check sunlit up faces against 1.1 before adding a floodlight.
- **Some 1.1 rooms have light that no source explains** (dm_station's wagons, gun room and upper rooms: 15-40
  in 1.1, the 8 floor today). Fill points fitted to 1.1 (NNLS) get most faces to 0.8-1.2, but not the
  sheltered corners. A higher `_minlight` lifts shade over the whole map and was dropped.

## Triangle budget

1.1's maps are tiny for current hardware: dm_fort had 8,300 triangles. Integrated graphics of the last
few years draws 1–3 million triangles per frame at 60 fps, a mid-range card several times that. A frame of
about 1 million is the budget: players are 7,800–9,500 triangles each, the HD first-person guns up to
18,400. So a map may have up to about 500,000, spent where players look and take cover: buildings,
crates, wagons, fences. The engine draws only what the view can see, typically a third to half of it.
What limits a map first is the number of surfaces (draw calls), the lightmap pages and the light
compile time; watch those in each build.

| dm_fort | triangles |
|---|---|
| 1.1 total | 8,300 |
| terrain (seen, split for the blend) | 18,300 |
| palisade logs and lintels | 14,300 |
| buildings with bevels, trim, crate boards and roof cells | 44,800 |
| rocks and plants | 4,500 |
| wagon wheels | 11,600 |
| new total | ~93,000 (about 11x) |

## Doing another map

1. Make `tools/maps/<map>/map.py` (copy dm_fort's). Run `build.py <map> --to tex --fast` with only an
   empty `edit()` first. That gives the relit map (step 1 above) and shows whether decompiling worked:
   the compile must not leak, and no `************ ERROR` may appear in the logs.
2. Find what the map is made of. The top-down plan and shader statistics scripts used for dm_fort did
   this: which shaders cover most area, how big the triangles are, whether the ground is GenSurf prisms,
   where the clip brushes are. Look at the map in-game.
3. Pick the generators that fit, with the map's numbers: ground shader and texture size, wall shader,
   trim texture. Write assertions in `edit()` for the counts you expect (dm_fort asserts 800 prisms,
   7 spike strips, 10 walls), so a wrong match fails loudly.
4. Look at it with `--fast`. Then build fully, render before/after (1.1 engine for "before") and check
   1:1 crops of every new kind of part.
5. Play it: walk the edges of the new ground, shoot walls and ground (impact effects and sounds show the
   materials), add bots.

## Fan maps

`fanmaps.py` makes the packages of the fan maps, `build/hdpkg/smokinguns/sgmap<name>_src.dpkdir`, from
the pk3s of ModDB's "Extra Maps Pack". They stay the authors' maps: nothing is rebuilt or relit (only
NightFort came as a `.map` and gets compiled). `--src` names the folder of the pk3s
(`~/tmp/sgmaps/fanpack`). `PACKS` lists which pk3 makes which package. What the script does:

- Names in lower case, no `#` or `!` in them, only the shaders and images a map uses, one map info file
  per map (`INFO` for maps that came without one), a menu picture from `fanshots/` where the pk3 has none.
- Images that a pk3 forgot come from another pk3 that has them. Shaders nobody has get a stand-in (`LOST`).
- Bot files with ladders for all maps. In `br_` maps `br_aas.py` opens the botclip on the way to the
  money and the escapes, as in our own. Maps without bot nodes (`.ai`) get them from their start points
  and items, for the times when no item draws the bots.

`tests/server/fanmaps-test.sh` loads each of them in a server with bots and counts kills, rounds and
robberies. `maplist.py` writes [the list of all maps](../../docs/maps.md), with
[pictures](../../docs/maps.pdf), also [for black and white printers](../../docs/maps-bw.pdf); a new map needs a line in its `MAPS`, a bank robbery map also one in `SAFES`.

Left out as test maps: Eboa (a beta), Fun, Range and Training. Left out for a newer version: Ghost Town,
Station 2.8, Lago and No Name City (1.1 has them), `ttstation.pk3` and `dm_bartigo.pk3` (Juli-Bartigo). Left out
as far too small: Knivefun, Christmas (`dm_xmas`) and Warehouse Mini, in both its forms. Left out from four pk3s
of MachoBastard: `dm_<name>-w`, the same maps with weapons lying around instead of money.

## Open points

- A third ground texture would need a second blend weight.
- Roofs keep their flat slabs: shingle rows and fascia boards would be the next building step.
