"""Quake 3 BSP helpers for Smokin' Guns maps.

SG's map compiler stored in each shader's surfaceFlags not the flags but the shader's index, and wrote
maps/<map>.tex: one line per shader with the real surface flags (with SG's materials: sand, wood, ...)
and the texture's mean colour. The game reads the flags from there (trap_Trace_New: footsteps, bullet
impacts, debris colour). q3map2 writes the real flags; fix_shader_flags() turns its BSP into SG's form.
"""
import struct
from pathlib import Path

LUMPS = 17
SHADERS, DRAWVERTS, DRAWINDEXES, SURFACES = 1, 10, 11, 13

# SG materials (code/qcommon/surfaceflags.h), chosen by the texture folder like 1.1's maps do
MATERIALS = {
    "sg_wood": 0x80000, "sg_cloth": 0x100000, "sg_dirt": 0x200000, "sg_glass": 0x400000,
    "sg_plant": 0x800000, "sg_sand": 0x1000000, "sg_snow": 0x2000000, "sg_stone": 0x4000000,
    "sg_water": 0x8000000, "sg_grass": 0x10000000, "sg_metal": 0x1000,
}
MATERIAL_BITS = sum(MATERIALS.values())
HIDDEN = "sgmaps_hidden/"


class Bsp:
    def __init__(self, data):
        self.data = bytearray(data)
        assert self.data[:4] == b"IBSP", "not a Quake 3 BSP"
        self.lumps = [struct.unpack_from("<ii", self.data, 8 + 8 * i) for i in range(LUMPS)]

    @classmethod
    def load(cls, path):
        return cls(Path(path).read_bytes())

    def lump(self, i):
        o, n = self.lumps[i]
        return self.data[o:o + n]

    def shaders(self):
        """[(name, surfaceFlags, contentFlags)]"""
        o, n = self.lumps[SHADERS]
        out = []
        for k in range(n // 72):
            p = o + 72 * k
            name = bytes(self.data[p:p + 64]).split(b"\0")[0].decode()
            s, c = struct.unpack_from("<ii", self.data, p + 64)
            out.append((name, s, c))
        return out

    def set_shader_flags(self, k, flags):
        struct.pack_into("<i", self.data, self.lumps[SHADERS][0] + 72 * k + 64, flags)

    def entities(self):
        return bytes(self.lump(0)).rstrip(b"\0").decode(errors="replace")


def read_tex(path):
    """[(surfaceFlags, (r, g, b))] in shader order"""
    tok = Path(path).read_text().split()
    assert tok[0] == "TEXFILE"
    n = int(tok[1])
    return [(int(tok[2 + 4 * i]), tuple(float(v) for v in tok[3 + 4 * i:6 + 4 * i])) for i in range(n)]


def material(name):
    folder = name.split("/")[1] if name.count("/") >= 2 else ""
    for prefix, bit in MATERIALS.items():
        if folder.startswith(prefix):
            return bit
    return 0


MAX_TEX_LINES = 200  # the limit of the 1.1 servers; the port reads MAX_TEXINFO_SHADERS (256, code/game/bg_public.h)
BRUSHES, BRUSHSIDES, SURFACES = 8, 9, 13


def collision_shaders(bsp):
    """the shader numbers a trace can return: those of brush sides, brushes and patches"""
    hit = set()
    o, n = bsp.lumps[BRUSHSIDES]
    hit.update(struct.unpack_from("<ii", bsp.data, o + 8 * i)[1] for i in range(n // 8))
    o, n = bsp.lumps[BRUSHES]
    hit.update(struct.unpack_from("<iii", bsp.data, o + 12 * i)[2] for i in range(n // 12))
    o, n = bsp.lumps[SURFACES]
    for i in range(n // 104):
        shader, _, kind = struct.unpack_from("<iii", bsp.data, o + 104 * i)
        if kind == 2:
            hit.add(shader)
    return hit


def fix_shader_flags(bsp, orig_bsp, orig_tex, colour_of=None, aliases=None):
    """Rewrite bsp's shader flags into SG's indexes; return the .tex text.

    Shaders the original map had keep their .tex line. New ones get q3map2's flags plus the material of
    their texture folder, and the colour colour_of(name) gives (white without it). aliases maps a new
    shader's name to an original one whose line it takes."""
    known = {}
    for (name, _, _), line in zip(orig_bsp.shaders(), orig_tex):
        known.setdefault(name.lower(), line)
    # 1.1 reads at most MAX_TEX_LINES lines (the port MAX_TEXINFO_SHADERS in bg_public.h) and rejects the
    # whole file above that, and a breakable sends its index in an 8-bit event parameter. A remaster adds many shaders
    # (models, terrain), so the lines are shared: the shaders traces can hit (brush sides, patches) keep
    # their own material and colour, a line per distinct one; every other shader only needs its flags
    hit = collision_shaders(bsp)
    lines, index = [], {}
    for k, (name, flags, _) in enumerate(bsp.shaders()):
        # textures/sgmaps_hidden/X: an unseen copy of shader X (brushes kept as collision under a model)
        if name.lower().startswith("textures/" + HIDDEN):
            name = "textures/" + name[len("textures/" + HIDDEN):]
        line = known.get((aliases or {}).get(name, name).lower())
        if line is None:
            colour = colour_of(name) if colour_of else None
            line = (flags & ~MATERIAL_BITS | material(name), colour or (1.0, 1.0, 1.0))
        if k not in hit:
            line = (line[0], (1.0, 1.0, 1.0))
        key = (line[0], tuple(round(c, 6) for c in line[1]))
        if key not in index:
            index[key] = len(lines)
            lines.append(line)
        bsp.set_shader_flags(k, index[key])
    if len(lines) > MAX_TEX_LINES:
        raise SystemExit(f".tex needs {len(lines)} lines, the game reads at most {MAX_TEX_LINES}")
    text = f"TEXFILE\n{len(lines)}\n\n"
    text += "".join(f"{f} {c[0]:f} {c[1]:f} {c[2]:f}\n" for f, c in lines)
    return text
