"""The images of the HUD do not repeat, so no edge of an image shows along the opposite edge of its quad.

The game loads scripts/hud.shader from the port's package before the one of sg_pak0.pk3. With map, an
image repeats, and a graphics card that samples a hair outside the image at the edge of its quad draws
the opposite edge of the image there: the black line left of hud/ammo_r on NVIDIA cards."""
import re
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent.parent
OURS = REPO / "pkg/smokinguns/sgpx_src.dpkdir/scripts/hud.shader"
PAK = REPO / "build/sgpx/pkg/smokinguns/sg-pak0.pk3"


def hud_shader() -> str:
    if OURS.exists():
        return OURS.read_text(encoding="latin-1")
    if not PAK.exists():
        pytest.skip("no sg-pak0.pk3 in build/sgpx")
    with zipfile.ZipFile(PAK) as z:
        return z.read("scripts/hud.shader").decode("latin-1")


def stages(text: str):
    """(shader name, stage text) of each stage, comments removed."""
    text = re.sub(r"//[^\n]*", "", text)
    for m in re.finditer(r"([^\s{}]+)\s*\{((?:[^{}]|\{[^{}]*\})*)\}", text):
        for s in re.findall(r"\{([^{}]*)\}", m.group(2)):
            yield m.group(1), s


def test_hud_images_do_not_repeat():
    # models/misc/medal is drawn on a 3D model, with an environment map that needs to repeat
    repeating = [name for name, stage in stages(hud_shader())
                 if not name.startswith(("models/", "textures/")) and re.search(r"^\s*map\s", stage, re.M | re.I)]
    assert not repeating, "these HUD shaders repeat their image: %s" % ", ".join(repeating)
