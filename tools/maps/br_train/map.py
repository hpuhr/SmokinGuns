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
# compile-only lethal_night (the moon straight above): with the shipped one (sun 30, sky light 45) the walls came
# out at 0.61-0.79 of 1.1's light per facing and the train's shaded sides at 0.6 (~/tmp/sgmaps/floor/grid.py);
# a weaker moon and more sky light: facings 0.91-1.01, the shaded sides 0.69-0.75 (one round; the rest is open)
recipe.SKY_COMPILE = """textures/sg_sky/lethal_night
{
	qer_editorimage env/train/skies/lethal_night.tga
	surfaceparm sky
	surfaceparm noimpact
	surfaceparm nolightmap
	q3map_globaltexture
	q3map_lightimage env/train/skies/lightimages/white.tga
	q3map_sunExt 1 .98 .9 20 0 90 3 16
	q3map_lightmapFilterRadius 0 8
	q3map_skyLight 60 3
	q3map_lightsubdivide 256
	q3map_surfacelight 10
	skyparms env/train/skies/lethal_night 256 -
}
"""

models, edit, package = recipe.models, recipe.edit, recipe.package
TEX_ALIASES = recipe.TEX_ALIASES
