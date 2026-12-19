"""br_hangemhigh: dm_hangemhigh's town for bank robbery. 1.1 compiled it from a different source, so it is built on
its own, from dm_hangemhigh's recipe (dm_hangemhigh/map.py), which this file loads and changes only where
br_hangemhigh differs.

What differs in 1.1 (decompiled maps compared, brushes by their planes; 3,312 world brushes against 3,228):
- the bank's vault in the north-east (x 1636..1827, y 2112..2220): metal doors, gold bars and a wall of
  dirt_wall5d, mostly entity brushes (func_static, func_door), and a second safe in the east wall
  (x 1735..1852, y 904..952) with gold and a metal door; dm_hangemhigh has a cupboard of train models there;
- about 120 brushes (shelves, books, cupboards, the bank's counter, two lamps) that are world brushes in one
  map and func_static or func_breakable brushes in the other; entity brushes stay brushes, so they keep 1.1's
  plain brushwork where the other map bevels them;
- a trigger_escape, money and item spawns instead of dm_hangemhigh's weapons and ammo.
The ground, the houses, the wagons, 1.1's baked models and the sky room are the same, so they come out the
same in both maps (the trim boards' and wheels' random turns are seeded by their positions).
"""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("map_dm_hangemhigh_recipe", Path(__file__).resolve().parent.parent /
                                              "dm_hangemhigh/map.py")
recipe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recipe)
recipe.NAME = "br_hangemhigh"
recipe.COUNTS = {"ground": 137, "volumes": 181, "discs": 16, "lost": 37}

models, edit, package = recipe.models, recipe.edit, recipe.package
TEX_ALIASES = recipe.TEX_ALIASES
