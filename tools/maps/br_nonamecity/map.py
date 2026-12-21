"""br_nonamecity: dm_nonamecity's town in winter, for bank robbery. 1.1 compiled it from a different source, so
it is built on its own, from dm_nonamecity's recipe (dm_nonamecity/map.py), which this file loads with the
winter variant and changes only where br_nonamecity differs.

What differs in 1.1 (decompiled maps compared, brushes by their planes and shaders; 3,384 world brushes
against 3,457):
- snow for grass: the hills are sg_snow/snow_phong, the town's ground sg_blend/snow_to_dirt (snow, and the
  same dirt where the same alphaMod volumes paint it, 158 brushes against 146), the sky
  sg_sky/winter-solstice512 (a low orange sun in the west) for sg_sky/wald;
- snow lying on the roofs of six houses (9 thin brushes of sg_snow/snow_sno1);
- no ferns or brush trees (sg_plant/plant_fern, plant_tree1) in the town, and among 1.1's baked trees no
  leafy one (plant_tree1b on wood_tree1), only pines and bare trunks; some more window glass;
- a crate stack by the bank that is a func_breakable here and world brushes in dm_nonamecity, and the
  bank's vault trigger; money and team spawns instead of dm_nonamecity's weapons.
The saloon doorway's trigger fires the wrong name in 1.1, so its doors never opened; fixed here (edit).
The houses, the wagon and the coach are the same, so they come out the same in both maps (the trim boards'
and wheels' random turns are seeded by their positions). 1.1 lit it brighter and bluer than its sky gives a
relight, hence a stronger, bluer ambient (dm_nonamecity's VARIANTS).
"""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("map_dm_nonamecity_recipe", Path(__file__).resolve().parent.parent /
                                              "dm_nonamecity/map.py")
recipe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recipe)
recipe.NAME = "br_nonamecity"
recipe.V = recipe.VARIANTS["br"]

models, package = recipe.models, recipe.package


def edit(text, work):
    """1.1's trigger in the doorway of the saloon at (390 -1478) fires "saloon6", but its two swing doors are
    "saloon5" (dm_nonamecity's doors and trigger are all "saloon2"), and nothing else fires them: they never
    opened, for players or for bots, whose file leads through the doorway. The trigger fires "saloon5"."""
    old = '"target" "saloon6"'
    assert text.count(old) == 1, text.count(old)
    return recipe.edit(text.replace(old, '"target" "saloon5"'), work)


TEX_ALIASES = recipe.tex_aliases()
