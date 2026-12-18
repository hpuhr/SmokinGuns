// New weapons: the Van Cleef Special (a 12-inch Buntline with a skeleton stock) and the Spencer carbine.
// Built by tools/newweapons (vancleef_build.py, spencer_build.py); see tools/newweapons/HANDOVER.md.

// Van Cleef Special: 1.1's Peacemaker skin with a nickel and blued patch for the stock, lit as 1.1's guns
models/weapons2/vancleef/vancleef
{
	nopicmip
	nomipmaps
	{
		map	models/weapons2/vancleef/vancleef.tga
		rgbGen lightingDiffuse
	}
}

// Spencer carbine: "1860 Spencer Carbine with engravings" by Ditmur, CC BY 4.0 (models/weapons2/spencer/CREDITS.txt)
models/weapons2/spencer/gun_wood
{
	nopicmip
	{
		diffuseMap models/weapons2/spencer/gun_wood_d
		normalMap models/weapons2/spencer/gun_wood_n
		specularMap models/weapons2/spencer/gun_wood_s
	}
}

models/weapons2/spencer/gunmetal
{
	nopicmip
	{
		diffuseMap models/weapons2/spencer/gunmetal_d
		normalMap models/weapons2/spencer/gunmetal_n
		specularMap models/weapons2/spencer/gunmetal_s
	}
}

models/weapons2/spencer/metal_brace
{
	nopicmip
	{
		diffuseMap models/weapons2/spencer/metal_brace_d
		normalMap models/weapons2/spencer/metal_brace_n
		specularMap models/weapons2/spencer/metal_brace_s
	}
}

models/weapons2/spencer/moving_parts
{
	nopicmip
	{
		diffuseMap models/weapons2/spencer/moving_parts_d
		normalMap models/weapons2/spencer/moving_parts_n
		specularMap models/weapons2/spencer/moving_parts_s
	}
}
