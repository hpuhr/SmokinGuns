// Smokin' Guns 1.1 shaders in Daemon's terms. tools/sg11_shaders.py puts each one in place of 1.1's
// shader of the same name in a copy of 1.1's script file (scripts/sg.shader, scripts/pardner.shader) in
// the sgpx package, which Daemon then reads instead of 1.1's file.
//
// Each of these drew a see-through surface and then multiplied the whole picture behind it by the
// surface's lightmap ($lightmap stage with blendFunc GL_DST_COLOR ...). 1.1 clamped that lightmap to 1,
// so the result was at most as bright as the scene behind: dark glass indoors, a blue-grey film on water
// in the sun. Daemon blends in a float buffer with the overbright-scaled lightmap (up to 4), so the same
// stage brightens what lies behind: lake water in the sun draws white, coyote bluff's trough pale grey.
// On a relit map, whose lightmaps are brighter at the glass, windows come out milky. These versions cover
// the scene behind by a constant share and light the surface's own texture with the lightmap
// (diffuseMap), which Daemon does as 1.1 did.
//
// q3map2 never sees these: maps compile against 1.1's scripts, so the keys that matter to it (light
// emission, surfaceparms, tessellation) are kept only so that the two stay alike.


// ****** Window glass ******
// 1.1: environment map + half see-through glass texture, all times the lightmap.
// Here: what lies behind dimmed to 35%, a faint environment shine, the glass texture lit.

textures/sg_glass/glass_factory
{
	qer_editorimage textures/sg_glass/glass_factory.tga
	qer_trans 0.5
	q3map_surfacelight 300
	surfaceparm alphashadow
	surfaceparm trans
	{
		map $whiteimage
		blendFunc GL_ZERO GL_SRC_COLOR
		rgbGen const ( 0.35 0.35 0.35 )
	}
	{
		map textures/effects/sg_tinfx
		tcGen environment
		blendFunc GL_ONE GL_ONE
		rgbGen const ( 0.12 0.12 0.12 )
	}
	{
		diffuseMap textures/sg_glass/glass_factory
		blendFunc blend
	}
}

// the glass_factory windows with "Saloon" and "Hotel" in lago: the lettering is cut out with alphaFunc
textures/pardner/glass_saloon
{
	qer_editorimage textures/pardner/glass_saloon.tga
	qer_trans 0.5
	surfaceparm alphashadow
	surfaceparm trans
	{
		map $whiteimage
		blendFunc GL_ZERO GL_SRC_COLOR
		rgbGen const ( 0.35 0.35 0.35 )
	}
	{
		map textures/effects/sg_tinfx
		tcGen environment
		blendFunc GL_ONE GL_ONE
		rgbGen const ( 0.12 0.12 0.12 )
	}
	{
		diffuseMap textures/sg_glass/glass_factory
		blendFunc blend
	}
	{
		diffuseMap textures/pardner/glass_saloon
		alphaFunc GE128
	}
}

textures/pardner/glass_hotel
{
	qer_editorimage textures/pardner/glass_hotel.tga
	qer_trans 0.5
	surfaceparm alphashadow
	surfaceparm trans
	{
		map $whiteimage
		blendFunc GL_ZERO GL_SRC_COLOR
		rgbGen const ( 0.35 0.35 0.35 )
	}
	{
		map textures/effects/sg_tinfx
		tcGen environment
		blendFunc GL_ONE GL_ONE
		rgbGen const ( 0.12 0.12 0.12 )
	}
	{
		diffuseMap textures/sg_glass/glass_factory
		blendFunc blend
	}
	{
		diffuseMap textures/pardner/glass_hotel
		alphaFunc GE128
	}
}

