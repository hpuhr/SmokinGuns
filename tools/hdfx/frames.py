"""Render frames one process each, so no sim data piles up in one process.

  python3 frames.py SCRIPT A B [key=val ...]

Runs `run.sh SCRIPT render F F key=val...` for each frame F in A..B and
prints the peak RSS of every frame (from /usr/bin/time).
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    script, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    extra = sys.argv[4:]
    for f in range(a, b + 1):
        cmd = ['systemd-run', '--user', '--scope', '-p', 'MemoryMax=12G',
               '-p', 'MemorySwapMax=0', '-q', '/usr/bin/time', '-v', 'nice',
               os.environ.get('BPY_PYTHON', 'python3'), script,
               'render', str(f), str(f)] + extra
        p = subprocess.run(cmd, capture_output=True, text=True)
        m = re.search(r'Maximum resident set size \(kbytes\): (\d+)', p.stderr)
        rss = int(m.group(1)) / 1e6 if m else -1
        ok = 'Saved:' in p.stdout + p.stderr
        print(f'frame {f}: {"ok" if ok else "FAILED"} peak {rss:.2f} GB', flush=True)
        if not ok:
            print([l for l in (p.stdout + p.stderr).splitlines() if 'Error' in l][-5:])
            sys.exit(1)


if __name__ == '__main__':
    main()
