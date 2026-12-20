"""br_lago: dm_lago's town at night for bank robbery. 1.1 compiled it from a different source, so it is built on
its own, from dm_lago's recipe (dm_lago/map.py), which this file loads and changes only where br_lago differs.

What differs in 1.1 (decompiled maps compared, brushes by their planes; 5,494 world brushes against 5,592):
- the sky: lethal_night, a moon straight above, instead of silvercitysky's low orange sun from the south;
- paint: 904 brushes carry red copies of their plank textures (pardner/*_red), most of them dm_lago's own
  shapes;
- fire: three houses burn, the stable among them (21 sg_sfx/sgfire brushes, which light, and trigger_hurt);
- about 370 world brushes of dm_lago (shelves, crates, beds, a cellar's planks, ground prisms cut otherwise)
  against 270 of br_lago's own (the fires, glass panes, metal doors, ground prisms); some func_breakable
  crates and doors differ, and br_lago has a trigger_escape, money and its own team spawns.
The ground, the cliffs, the houses' shapes and 1.1's baked models are the same, so they come out the same in
both maps (the trim boards' and wheels' random turns are seeded by their positions).
"""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("map_dm_lago_recipe", Path(__file__).resolve().parent.parent /
                                              "dm_lago/map.py")
recipe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recipe)
recipe.NAME = "br_lago"
recipe.COUNTS = {"ground_removed": (900, 950), "rock": 471, "discs": 12, "wheels": 14, "lost_tris": (5650, 5800),
                 "lanterns": 26, "torches": 12}

# dm_lago's window glass light (GLASS_LIGHT, 570) lifted only 10 of br_lago's cells, to 1.2 of 1.1's: glass.py's 300
recipe.GLASS_LIGHT = {}
models, edit, package = recipe.models, recipe.edit, recipe.package
TEX_ALIASES = recipe.TEX_ALIASES
