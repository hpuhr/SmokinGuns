"""1.1's window glass in Daemon's terms.

1.1's sg_glass/glass_factory darkens what lies behind it by the lightmap in a third stage
($lightmap, blendFunc GL_DST_COLOR GL_ONE_MINUS_SRC_ALPHA). Daemon draws that stage milky white with a
relit map's lightmaps, so the windows look frosted where 1.1 shows dark or clear glass (dm_backwater,
dm_dawnfort, dm_newtown, dm_hangemhigh). The copy keeps 1.1's light emission and see-through flags for
q3map2, and draws the glass as a lightmapped diffuse map over a dimmed reflection.

Per-map copies are no longer needed: tools/sg11_shaders.shader replaces 1.1's glass_factory itself (and
lago's glass_saloon and glass_hotel) for every map, remastered or not; run-sgpx.sh links writes it into
the sgpx package's copy of scripts/sg.shader. That version dims what lies behind to 35% and lights the
glass texture, so windows look dark from inside as in 1.1, where this copy is clear. A rebuilt map can
keep glass_factory on its brushes and drop the copy (and dm_hangemhigh its sgmaps_hh_glass); the copies
in the map packages built so far keep working until then.

Swap after buildings.py has run: it takes 1.1's glass shader as see-through. In a map.py:

    GAME_SHADERS += glass.shader(NAME)
    TEX_ALIASES.update(glass.tex_alias(NAME))
    ...at the end of edit(): text = glass.swap(text, NAME)
"""
GLASS = "sg_glass/glass_factory"


def copy_name(name):
    """the copy's shader name; one per map, so two map packages never define the same shader"""
    short = (name.split("_", 1)[1] if "_" in name else name).replace("_", "")
    return f"sg_glass/sgmaps_{short}_glass"


def shader(name):
    return f"""
textures/{copy_name(name)}
{{
	qer_editorimage textures/{GLASS}.tga
	qer_trans 0.5
	q3map_surfacelight 300
	surfaceparm alphashadow
	surfaceparm trans
	{{
		map textures/effects/sg_tinfx
		tcGen environment
		blendFunc GL_ONE GL_ONE
		rgbGen const ( 0.2 0.2 0.2 )
	}}
	{{
		diffuseMap textures/{GLASS}
		blendFunc blend
	}}
}}
"""


def tex_alias(name):
    """for TEX_ALIASES: the copy takes glass_factory's line in maps/<map>.tex"""
    return {"textures/" + copy_name(name): "textures/" + GLASS}


def swap(text, name):
    """the brush faces' glass shader -> the copy (map text; models keep theirs)"""
    return text.replace(f" {GLASS} ", f" {copy_name(name)} ")
