"""In-game pictures of the new view models through cgame's testgun (no game code needed).

    python3 ingame.py OUTDIR MODEL:FRAME [MODEL:FRAME ...]

One client run per picture, with the repository's package (the new files installed in it; HD=1 adds the HD packages) and the
camera of an issue report. testgun shows a model as the view weapon at frame 0; nextframe steps it,
all at once through one cvar run with vstr.
"""
import os, sys
from pathlib import Path
sys.path.insert(0, '/home/sk/workspace/smoking_guns/tools')
import render_views as rv  # noqa: E402

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
view = rv.load_view('/home/sk/workspace/smoking_guns/issues/issue-20261216-053345.zip', None)
for spec in sys.argv[2:]:
    model, frame = spec.rsplit(':', 1)
    tag = f'{Path(model).stem}_{frame}'
    steps = ';'.join(['nextframe'] * int(frame)) or 'echo frame0'
    files = rv.run(view[1], [view], (1280, 720), rv.hd_paks() if os.environ.get('HD') else [], True, 25, out, tag,
                   cvars=[('nf', steps), ('cg_drawCrosshair', '4')], cmds=[f'testgun {model}', 'vstr nf'])
    print(spec, '->', files)
