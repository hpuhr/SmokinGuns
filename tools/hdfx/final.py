"""Final renders of the sim-based flipbooks, one process per frame.

  python final.py fireball|smoke
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import post  # noqa: E402

FB = dict(emit='20.0', soot='15.0', pw='2.0', scale='5.4', cz='0.3', samples='32')


def frame(script, f, **kw):
    args = [f'{k}={v}' for k, v in kw.items()]
    subprocess.run(['python3', f'{HERE}/frames.py', f'{HERE}/{script}', str(f), str(f)] + args,
                   check=True)


def fireball():
    for i, f in enumerate(post.fireball_map()):
        if i in post.FIREBALL_FLASH:
            frame('fireball.py', f, tag='flash', flash=f'{post.FIREBALL_FLASH[i]:.1f}', **FB)
        else:
            frame('fireball.py', f, tag='raw', **FB)


def smoke():
    for i, f in enumerate(post.smoke_map()):
        frame('smoke.py', f, tag='raw', fade=f'{post.smoke_fade(i):.4f}', samples=64)


if __name__ == '__main__':
    globals()[sys.argv[1]]()
