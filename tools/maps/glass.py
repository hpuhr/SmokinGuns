"""Legacy: per-map copies of 1.1's window glass. New maps must not use this.

1.1's sg_glass/glass_factory darkens what lies behind it by the lightmap in a third stage
($lightmap, blendFunc GL_DST_COLOR GL_ONE_MINUS_SRC_ALPHA), which Daemon drew milky white with a relit
map's lightmaps. The maps remastered before that was fixed for every map (dm_backwater, dm_coyotebluff and
br_coyotebluff, dm_dawnfort, dm_lago and br_lago, dm_newtown; dm_hangemhigh and br_hangemhigh under the
name sgmaps_hh_glass) put a copy under a name of their own on their brushes, and their bsps carry that name.

tools/sg11_shaders.shader now replaces 1.1's glass_factory itself (and lago's glass_saloon and glass_hotel)
for every map, remastered or not; run-sgpx.sh links writes it into the sgpx package's copy of
scripts/sg.shader. New maps keep glass_factory on their brushes. That version multiplies what lies behind
by q3map2's vertex light, adds the environment map at 0.8 of it, and lights the glass texture, which writes
depth so that a window behind a window is hidden as in 1.1 (commit 4f6a300).

The copy written here is that global glass_factory under the map's name, read from
tools/sg11_shaders.shader when the recipe loads, so a package step picks up any change to the global one.
Its q3map2 keys (light emission, see-through flags) are 1.1's, so the bsp needs no rebuild for it.

Swap after buildings.py has run: it takes 1.1's glass shader as see-through. In a map.py:

    GAME_SHADERS += glass.shader(NAME)
    TEX_ALIASES.update(glass.tex_alias(NAME))
    ...at the end of edit(): text = glass.swap(text, NAME)
"""
from pathlib import Path

GLASS = "sg_glass/glass_factory"
GLOBAL = Path(__file__).resolve().parent.parent / "sg11_shaders.shader"


def copy_name(name):
    """the copy's shader name; one per map, so two map packages never define the same shader"""
    short = (name.split("_", 1)[1] if "_" in name else name).replace("_", "")
    return f"sg_glass/sgmaps_{short}_glass"


def shader(name, copy=None, backsplash=None, painted=False):
    """the global glass_factory renamed to the map's copy (copy: a shader name other than copy_name(name)).
    backsplash: q3map_backsplash for the compile ("percent distance"; None: q3map2's default, 5% at 23 units).
    The default lights the glass by its own q3map_surfacelight: on a relit map the glass's lightmap and vertex
    light come out up to twice the wall's around it, and the window milky (dm_coyotebluff, dm_lago).
    painted: a window on a solid wall (lago's pardner/glass_factory, opaque in 1.1): black, not what lies behind."""
    text = GLOBAL.read_text()
    start = text.index(f"\ntextures/{GLASS}\n{{\n") + 1
    end = text.index("\n}\n", start) + 3
    body = text[start:end].split("\n", 1)[1]
    if backsplash is not None:
        body = body.replace("\tq3map_surfacelight 300\n", f"\tq3map_surfacelight 300\n\tq3map_backsplash {backsplash}\n")
    if painted:
        behind = "\t{\n\t\tmap $whiteimage\n\t\tblendFunc GL_ZERO GL_SRC_COLOR\n\t\trgbGen vertex\n\t}\n"
        assert behind in body
        body = body.replace(behind, "\t{\n\t\tmap $whiteimage\n\t\trgbGen const ( 0 0 0 )\n\t}\n")
    return f"\ntextures/{copy or copy_name(name)}\n{body}"


def tex_alias(name):
    """for TEX_ALIASES: the copy takes glass_factory's line in maps/<map>.tex"""
    return {"textures/" + copy_name(name): "textures/" + GLASS}


def swap(text, name):
    """the brush faces' glass shader -> the copy (map text; models keep theirs)"""
    return text.replace(f" {GLASS} ", f" {copy_name(name)} ")
