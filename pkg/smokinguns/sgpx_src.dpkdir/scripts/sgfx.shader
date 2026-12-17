// Effects of cg_fx.cpp

// glowing ember of the dynamite explosion: a sprite tinted by the entity colour, its alpha fades it
sgfx/ember
{
	nopicmip
	cull none
	{
		clampmap gfx/fx/ember.png
		blendFunc GL_SRC_ALPHA GL_ONE
		rgbGen vertex
		alphaGen vertex
	}
}
