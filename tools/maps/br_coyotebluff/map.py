"""br_coyotebluff: dm_coyotebluff's mining camp for bank robbery, at night. 1.1 compiled it from a different
source, so it is built on its own, from dm_coyotebluff's recipe (dm_coyotebluff/map.py), which this file loads
and changes only where br_coyotebluff differs.

What differs in 1.1 (decompiled maps compared, brushes by their planes; 5,060 world brushes against 4,858):
- the sky: sg_sky/danight, a moonlit night, instead of dasky1's sunset (and 1.1's night light was blue:
  SKY_COMPILE below);
- a black fog volume (sg_sfx/fog_black) fills the canyon below the camp up to z 872, over its deadly floor;
- a cave room of rock in the north-east (x 1650..2340, y 1690..2450) where a team starts, with its tunnel
  (about 290 rock brushes more);
- the gold vault under the camp (x 1110..1550, y 1280..1700, z 750..970: gold, crates, rock) and a rock fall
  in the mine (x 390..690, y 730..940) are func_static brushes, so they keep 1.1's plain brushwork where
  dm_coyotebluff's world brushes become models; a trigger_escape, money and team spawns instead of the
  deathmatch items.
The ground, the bluffs, the houses, the mine, the lights in the mine and 1.1's baked models are the same, so
they come out the same in both maps (the trim boards' and wheels' random turns are seeded by their positions).
"""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("map_dm_coyotebluff_recipe", Path(__file__).resolve().parent.parent /
                                              "dm_coyotebluff/map.py")
recipe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recipe)
recipe.NAME = "br_coyotebluff"
recipe.COUNTS = {"rock": 2357, "boulders": 262, "volumes": 388, "wheels": 3, "lost_tris": 12000,
                 "flames": 39, "patches": 129}

# the mine's lights and torches (dm_coyotebluff/map.py's LIGHTS, TORCH) with br's own strengths, by the mean
# lightmap light of each part of the mine against 1.1's at the same spots
# (/home/sk/tmp/sgmaps/coyote_fix/regions.py): dm's left br's mine under the camp and its west end at 0.9-0.94;
# br's 1.1 torches were brighter than dm's
BR_LIGHTS = {("0.8 1 0.3", 24): 26, ("1 0.54 0.68", 33): 35}
recipe.LIGHTS = {(c, BR_LIGHTS.get((c, s), s)): p for (c, s), p in recipe.LIGHTS.items()}
assert len(recipe.LIGHTS) == 8
# br's 12 torches in the cave north-east (lit only by them): 26 left it at 0.85 of 1.1, 30 at 1.12
recipe.TORCH = dict(recipe.TORCH, light=30)
# three torches of br's own lit the walls round them at about twice the other torches' light in 1.1 (red
# within 32-64 units 43-46, the torch light 15-25): a point light of 8 brings that to 0.5-0.8 of 1.1's, within
# 32 units 1.0-1.45 (20 overlit the wall next to the flame 2.2-2.4x)
recipe.FLAME_POINTS = {**recipe.FLAME_POINTS, (960, 429, 1191): 8, (512, 283, 1215): 8, (1384, 541, 1039): 8}

models, edit, package = recipe.models, recipe.edit, recipe.package
TEX_ALIASES = recipe.TEX_ALIASES

# The way to the escape for bots (the aas stage, ladder_aas.open_br_botclips): the escape lies at the east end
# of a channel along the south edge (y -712..-648) that opens to the high ground west at x 200..400. 1.1 keeps bots
# out of its west half with a botclip box (x -192..688, y -728..-496, above z 1200)
BOT_OPEN = [(500, -680, 1300)]

# the window glass's compile-only light (dm_coyotebluff/map.py's GLASS_LIGHT, LIGHT_COMPILE): dm's 480/960 lifted
# br's cells near 1.1's glass_glass only from 0.35-0.63 to 0.61-0.86 of 1.1's light; 660 and 1320: a median 0.84-1.05,
# facings 0.74-1.02 (~/tmp/sgmaps/floor/halo.py, facings.py)
recipe.GLASS_LIGHT = {"textures/sg_glass/sgmaps_coyotebluff_glass": 660}
recipe.LIGHT_COMPILE = recipe.LIGHT_COMPILE.replace("q3map_surfacelight 960", "q3map_surfacelight 1320")
assert "1320" in recipe.LIGHT_COMPILE

# 1.1's night light is blue: relit with the shipped danight (sun .5 .37 .3, sky light of the sky image's colour)
# the camp's up faces came out at a third of 1.1's light above the minimum and brown, the bluffs brown where
# 1.1's are blue-grey (lightcheck.py). A compile-only copy with a bluer sun and sky light, found by relighting
# and comparing the light per facing with 1.1's. Then the shade (luxels 1.1 has at 1-30) still came out at
# 0.2-0.8 of 1.1's at the same spots (~/tmp/sgmaps/floor/floorstat.py, bins.py). Sky light 240 with sun 90 lifted
# the renders to 1.23-1.33 of 1.1's; sky light 190 with sun 98: the shade bins 0.4-0.93 (the deepest are the mine,
# lit by its lamps), the facings 0.73-1.01, the outdoor render frames 1.11-1.20 of 1.1's
recipe.SKY_COMPILE = """textures/sg_sky/danight
{
	qer_editorimage env/danight/danight_ft.tga
	surfaceparm noimpact
	surfaceparm nolightmap
	surfaceparm sky
	q3map_lightRGB 0.33 0.32 1
	q3map_sunExt .5 .42 .52 98 266.5 15 1 16
	q3map_lightmapFilterRadius 0 8
	q3map_skylight 190 5
	skyparms env/danight/danight 128 -
}
"""
