"""sg11direct.py VIEWS.json OUTDIR WxH MAP: sg11.py's run() with the start at the target (no slide
compensation; for tight rooms, where the probe's slide pushes the start into a wall)"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_REPO = _os.path.dirname(_os.path.dirname(_os.path.dirname(_HERE)))
import json, sys
from pathlib import Path
src = Path(_os.environ.get("SG11PY", _os.path.expanduser("~/image_ai/work/smokinguns_textures/showcase/sg11.py"))).read_text()
src = src[:src.rindex("main()")]
g = {"__file__": _os.environ.get("SG11PY", _os.path.expanduser("~/image_ai/work/smokinguns_textures/showcase/sg11.py")), "__name__": "sg11"}
sys.argv = [sys.argv[0]] + sys.argv[1:]
exec(compile(src, "sg11.py", "exec"), g)
views = json.load(open(sys.argv[1]))
out = Path(sys.argv[2]).resolve(); out.mkdir(parents=True, exist_ok=True)
w, h = map(int, sys.argv[3].split("x"))
g["MAP"] = sys.argv[4]
cams, shots = g["run"](views, [(v[1], v[2]) for v in views], out, w, h, "final")
from PIL import Image
for (name, *_), s in zip(views, shots):
    Image.open(s).convert("RGB").save(out / f"{name}_sg11.png")
json.dump(cams, open(out / "cams.json", "w"), indent=1)
print(cams)
