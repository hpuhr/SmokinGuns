"""br_ghosttown: dm_ghosttown's town for bank robbery. 1.1 compiled it from a different source (both in
included_fanpak0.pk3), so it is built on its own, from dm_ghosttown's recipe (dm_ghosttown/map.py), which this file
loads and changes only where br_ghosttown differs.

What differs in 1.1 (decompiled maps compared, brushes by their planes and shaders; 5,297 world brushes against
5,246):
- the bank's vault in the stone hall's west end (x 100..156, y 642..699, z 156..226): a cage of metal_mat2 bars
  and wood_filling1a_nonsolid shelves with four gold bars (metal_gold) on it, the hall's floor there split
  round it (5 brushes of stone_alamowall2b for 1); dm_ghosttown has an open room there with a cobweb;
- two ceiling lamps (sg_sfx/lightyellow_bright in a metal_mat2 cage) in that room, at y 448 and 613, for
  dm_ghosttown's one at y 473; its cobweb (and the clip brushes round it) at y 475..508 instead of 648..681,
  where the vault stands;
- the sky box's floor (z -242..-226) caulked on top instead of stone_alamofloor4 (seen from nowhere), some clip
  brushes weapclip in one map and clip in the other, and the cemetery fence's clip faces;
- a trigger_escape, money and team spawns instead of dm_ghosttown's deathmatch spawns, and four more
  func_breakables: the vault's door (metal_mat2 bars, breakable by dynamite, x 97..104) and three boards
  (wood_filling1a_nonsolid) nailed over a window in the west wall of the house at x 1571, y 30..95.
The ground, the houses, the church and 1.1's baked models are the same, so they come out the same in both maps
(the trim boards' random turns are seeded by their positions).
"""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("map_dm_ghosttown_recipe", Path(__file__).resolve().parent.parent /
                                              "dm_ghosttown/map.py")
recipe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recipe)
recipe.NAME = "br_ghosttown"

models, edit, package = recipe.models, recipe.edit, recipe.package
TEX_ALIASES = recipe.TEX_ALIASES
LIGHT_FLOOR = recipe.LIGHT_FLOOR
