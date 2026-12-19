"""br_lake: dm_lake's layout for bank robbery. 1.1 compiled it from a different source, so it is built on its
own, from dm_lake's recipe (dm_lake/map.py), which this file loads and changes only where br_lake differs.

What differs in 1.1 (decompiled maps compared, brushes by their planes):
- the cellar: 233 brushes of dm_lake's world (the cellar's floor, stairs, plank walls, gold bars) are one
  func_static ("farclip" "cube 950") in br_lake, with 30 more (gold bars, crates) and a trigger_escape;
  dm_lake has 147 world brushes of the cellar that br_lake lacks, br_lake 9 of its own. Entity brushes stay
  brushes, so br_lake's cellar keeps 1.1's plain brushwork where dm_lake's is bevelled.
- the sky: valley2_skybox, the same valley with the sun from the south-west (azimuth 220, 60 high)
  instead of the north-east (40, 70);
- spawn points, team spawns, money and the scope.
The ground, the bank, the boulders, the cabin, the lake and 1.1's baked models are the same, so they come
out the same in both maps.
"""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("map_dm_lake_recipe", Path(__file__).resolve().parent.parent /
                                              "dm_lake/map.py")
recipe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recipe)
recipe.NAME = "br_lake"
recipe.COUNTS = {"ground": 1468, "bank": 62, "volumes": 833, "boulders": 228, "water": 1}

models, edit, package = recipe.models, recipe.edit, recipe.package
TEX_ALIASES = recipe.TEX_ALIASES
