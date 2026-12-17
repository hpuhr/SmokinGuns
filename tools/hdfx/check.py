"""Checks: black level at the border, loop seam vs. normal frame steps.

  python3 check.py loop PATTERN...      (frames in order; treats them as a loop)
  python3 check.py black FILE...
"""
import sys

import numpy as np
from PIL import Image


def load(p):
    return np.asarray(Image.open(p).convert('RGB'), dtype=np.float32)


def black(files):
    for p in files:
        a = load(p)
        edge = np.concatenate([a[:2].ravel(), a[-2:].ravel(), a[:, :2].ravel(), a[:, -2:].ravel()])
        zero = (a.max(axis=2) == 0).mean()
        print(f'{p.rsplit("/", 1)[-1]}: border max {edge.max():.0f}, black texels {zero:.0%}, '
              f'peak {a.max():.0f}')


def loop(files):
    fr = [load(p) for p in files]
    steps = [np.abs(fr[i + 1] - fr[i]).mean() for i in range(len(fr) - 1)]
    seam = np.abs(fr[0] - fr[-1]).mean()
    print(f'mean step {np.mean(steps):.2f} (min {min(steps):.2f}, max {max(steps):.2f}), '
          f'seam {seam:.2f}')


if __name__ == '__main__':
    {'loop': loop, 'black': black}[sys.argv[1]](sys.argv[2:])
