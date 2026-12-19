"""br_train: dm_train's train at night for bank robbery. 1.1 compiled it from a different source, so it is built
on its own, from dm_train's recipe (dm_train/map.py), which this file loads and changes only where br_train
differs.

What differs in 1.1 (decompiled maps compared): the sky (lethal_night, a moon straight above, instead of
rocksky2's sun; two brushes of the sky box's south wall kept rocksky2), a trigger_escape and a
trigger_multiple beside the train, other team spawns and money, 20 more world brushes and slightly other
furnishings in the coaches (func_static), thinner window glass (func_breakable), other boulders on the passing
rocks (func_train). The train itself is the same, so it comes out the same in both maps.
"""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("map_dm_train_recipe", Path(__file__).resolve().parent.parent /
                                              "dm_train/map.py")
recipe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recipe)
recipe.NAME = "br_train"
recipe.COUNTS = {"statics": 6, "static_blocks": (820, 845), "brushes": (1300, 1500)}
recipe.SKY_COMPILE = ""

models, edit, package = recipe.models, recipe.edit, recipe.package
TEX_ALIASES = recipe.TEX_ALIASES
