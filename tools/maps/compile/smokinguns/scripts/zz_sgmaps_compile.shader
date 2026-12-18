// Read only by q3map2 when tools/maps compiles a map; never shipped.
// The ground textures have no shader of their own in 1.1. These give them smooth (phong) lighting
// across the facets of terrain brushes; at runtime they stay implicit shaders.

textures/sg_sand/sand_desert2
{
	qer_editorimage textures/sg_sand/sand_desert2.jpg
	q3map_shadeAngle 75
	{
		map $lightmap
		rgbGen identity
	}
	{
		map textures/sg_sand/sand_desert2.jpg
		blendFunc GL_DST_COLOR GL_ZERO
		rgbGen identity
	}
}

textures/sg_dirt/dirt_erosion3b
{
	qer_editorimage textures/sg_dirt/dirt_erosion3b.jpg
	q3map_shadeAngle 75
	{
		map $lightmap
		rgbGen identity
	}
	{
		map textures/sg_dirt/dirt_erosion3b.jpg
		blendFunc GL_DST_COLOR GL_ZERO
		rgbGen identity
	}
}

// Collision of terrain models (misc_model with CLIPMODEL): solid, never drawn. maps/<map>.tex gives it
// the material of the ground it stands for (TEX_ALIASES in tools/maps/<map>/map.py). trans: it casts no
// shadow, where it lies a little above the mesh that is seen.
textures/sg_sand/sgmaps_clip
{
	qer_editorimage textures/sg_sand/sand_desert2.jpg
	surfaceparm nodraw
	surfaceparm trans
	surfaceparm nolightmap
	surfaceparm nomarks
}

// Wall brushes that stay as collision inside a model that shows them (the palisade logs): solid, unseen,
// no shadow of their own. Their .tex line is the wall texture's (TEX_ALIASES).
textures/sg_wood2/sgmaps_hidden
{
	qer_editorimage textures/sg_wood2/wood_wood19.jpg
	surfaceparm nodraw
	surfaceparm trans
}
