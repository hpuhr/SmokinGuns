// Smokin' Guns 1.1 shaders in Daemon's terms. tools/sg11_shaders.py puts each one in place of 1.1's
// shader of the same name in a copy of 1.1's script file (scripts/sg.shader, scripts/pardner.shader) in
// the sgpx package, which Daemon then reads instead of 1.1's file.
//
// Each of these drew a see-through surface and then multiplied the whole picture behind it by the
// surface's lightmap ($lightmap stage with blendFunc GL_DST_COLOR ...). 1.1 clamped that lightmap to 1,
// so the result was at most as bright as the scene behind: dark glass indoors, a blue-grey film on water
// in the sun. Daemon blends in a float buffer with the overbright-scaled lightmap (up to 4), so the same
// stage brightens what lies behind: lake water in the sun draws white, coyote bluff's trough pale grey.
// On a relit map, whose lightmaps are brighter at the glass, windows come out milky. These versions light
// the surface's own texture with the lightmap (diffuseMap), which Daemon does as 1.1 did, and cover the
// scene behind by a constant share (water) or by the vertex light (window glass, see there).
//
// Not here, as Daemon draws them as 1.1 does: the glasses that only add an environment map without a
// lightmap stage (sg_glass/glass_glass, glass_clear, clear_glass_darker, glass_nolight, glass_nolight2,
// glass_nolight2x, train_glass_nolight). With 1.1's br_cobber bsp their windows measure the same in both
// engines (157 vs 157 from the street, 100 vs 103 from inside); their milky haze is 1.1's own look. A
// relit map that wants them clearer needs its own dimmer copy (br_cobber/map.py), not a global change.
// sg_glass/glass_trans and the lamps start with an opaque stage, which the lightmap only lights.
//
// q3map2 never sees these: maps compile against 1.1's scripts, so the keys that matter to it (light
// emission, surfaceparms, tessellation) are kept only so that the two stay alike.


// ****** Window glass ******
// 1.1: environment map + half see-through glass texture that writes depth, all times the lightmap.
// Here: what lies behind times the vertex light, the environment map times 0.8 the vertex light, the
// glass texture lit by the lightmap.
// q3map2's vertex light is the lightmap at the corners. Daemon keeps it in bytes, clamped to 1 as 1.1's
// lightmap was, and rgbGen vertex doesn't scale it by the overbright factor: so the glass is dark from
// the shaded side and pale where the sun lies on it, as in 1.1, and never brighter than what lies
// behind it on a relit map. With 1.1's own bsps, glass area mean 1.1 vs here: br_durango 36/38/32 vs
// 31/34/31 (a constant 35% gave 28/31/28), dm_newtown skylights 140/114 from the roof and 47/32 from
// below vs 130/108 and 40/35 (71/62 and 52/46), br_elpaso 97/57/90 vs 88/56/93 (55/40/55).
// The glass texture writes depth (alphaFunc GT0, as 1.1's depthwrite) so that a window behind it in the
// same sort, drawn later, is hidden: br_durango's brick houses showed the room's far window and its
// grid through the near one (issue 20261219-074630). As in 1.1, which of two windows comes first is
// the draw order, not the distance. depthWrite on the first stage would make it a depth pre-pass
// shader, drawn before everything else, and the glass opaque.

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
		rgbGen vertex
	}
	{
		map textures/effects/sg_tinfx
		tcGen environment
		blendFunc GL_SRC_ALPHA GL_ONE
		rgbGen vertex
		alphaGen const 0.8
	}
	{
		diffuseMap textures/sg_glass/glass_factory
		blendFunc blend
		depthWrite
		alphaFunc GT0
	}
}

// lago's pardner/glass_factory (the hut west of the bank, the saloon's upper window): 1.1 draws it opaque, the
// glass image times the lightmap, on solid blocks with no room behind. Daemon's lightmapped image came out twice
// 1.1's (glass mean 31/103/56 against 15/49/34); here black where the window glass shows what lies behind, the
// reflection and the glass image as glass_factory: 23/70/40. Only dm_lago and br_lago use the name.
textures/pardner/glass_factory
{
	qer_editorimage textures/sg_glass/glass_factory.tga
	qer_trans 0.5
	q3map_surfacelight 300
	surfaceparm alphashadow
	surfaceparm trans
	{
		map $whiteimage
		rgbGen const ( 0 0 0 )
	}
	{
		map textures/effects/sg_tinfx
		tcGen environment
		blendFunc GL_SRC_ALPHA GL_ONE
		rgbGen vertex
		alphaGen const 0.8
	}
	{
		diffuseMap textures/sg_glass/glass_factory
		blendFunc blend
		depthWrite
		alphaFunc GT0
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
		rgbGen vertex
	}
	{
		map textures/effects/sg_tinfx
		tcGen environment
		blendFunc GL_SRC_ALPHA GL_ONE
		rgbGen vertex
		alphaGen const 0.8
	}
	{
		diffuseMap textures/sg_glass/glass_factory
		blendFunc blend
		depthWrite
		alphaFunc GT0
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
		rgbGen vertex
	}
	{
		map textures/effects/sg_tinfx
		tcGen environment
		blendFunc GL_SRC_ALPHA GL_ONE
		rgbGen vertex
		alphaGen const 0.8
	}
	{
		diffuseMap textures/sg_glass/glass_factory
		blendFunc blend
		depthWrite
		alphaFunc GT0
	}
	{
		diffuseMap textures/pardner/glass_hotel
		alphaFunc GE128
	}
}


// ****** Water ******
// 1.1: the water image as an environment map added, all times the lightmap (dark where the light is low).
// Here: the water image lit by the lightmap, laid at 60% over the bed. An unlit shine on top would brighten
// water in the shade (coyote bluff's trough) above 1.1's.

// Lake Water by L3th4l (dm_lake, br_lake, br_comanchecanyon, du_highnoon)
textures/sg_water/lake_water
{
	qer_editorimage textures/sg_water/water_lakewater.tga
	qer_trans 0.75
	sort banner
	surfaceparm water
	surfaceparm nonsolid
	surfaceparm nomarks
	surfaceparm trans
	cull disable
	q3map_tessSize 512
	deformVertexes normal 0.1 0.1
	deformVertexes wave 128 sin 1 1 .5 .5
	{
		diffuseMap textures/sg_water/water_lakewater
		blendFunc blend
		alphaGen const 0.6
		tcMod scroll 0.006 0.004
	}
}

// Lake Water without the waves (dm_coyotebluff, br_coyotebluff, br_durango, dm_ghosttown, br_ghosttown,
// du_highnoon)
textures/sg_water/water_lakewater_nomove
{
	qer_editorimage textures/sg_water/water_lakewater.tga
	qer_trans 0.75
	sort banner
	surfaceparm water
	surfaceparm nonsolid
	surfaceparm nomarks
	surfaceparm trans
	cull disable
	q3map_material water
	{
		diffuseMap textures/sg_water/water_lakewater
		blendFunc blend
		alphaGen const 0.6
	}
}

// Lake Water with underwater fog (dm_lago, br_lago)
textures/sg_water/lake_water_fog
{
	qer_editorimage textures/sg_water/water_lakewater.tga
	qer_trans 0.75
	sort banner
	surfaceparm water
	surfaceparm nonsolid
	surfaceparm nomarks
	surfaceparm trans
	cull disable
	q3map_tessSize 512
	fogparms ( 0 0 0 ) 250
	{
		diffuseMap textures/sg_water/water_lakewater
		blendFunc blend
		alphaGen const 0.6
	}
}

// Breli's animated water (dm_backwater, br_backwater)
textures/sg_water/water_water001
{
	qer_editorimage textures/sg_water/water_water001.tga
	qer_trans 0.75
	sort banner
	surfaceparm water
	surfaceparm nonsolid
	surfaceparm nomarks
	surfaceparm trans
	cull disable
	q3map_tessSize 512
	deformVertexes normal 0.1 0.1
	deformVertexes wave 128 sin 1 1 .5 .5
	{
		diffuseMap textures/sg_water/water_water001
		blendFunc blend
		alphaGen const 0.6
		tcMod scroll 0.006 0.004
	}
}
