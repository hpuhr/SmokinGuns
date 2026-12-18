#!/usr/bin/env python3
"""Bot buying in plain deathmatch (balance-test.sh with BALANCE=0): how many purchases were made
in an unsafe spot, and how often a bot died within 5 s after a shopping stop (the purchases of
one moment).
    tools/bot_buys.py <balancetest dir>..."""
import re
import sys
from pathlib import Path

LINE = re.compile(r'^\s*(\d+):(\d+) (BotBuy|Kill): (.*)$')
for root in sys.argv[1:]:
    buys = unsafe = died = stops = 0
    for log in sorted(Path(root).rglob('games.log')):
        pending = []          # (client, time) of purchases still within 5 s
        for line in log.read_text(errors='replace').splitlines():
            m = LINE.match(line)
            if not m:
                if 'InitGame' in line:
                    pending = []
                continue
            t = int(m[1]) * 60 + int(m[2])
            pending = [(c, bt) for c, bt in pending if t - bt <= 5]
            if m[3] == 'BotBuy':
                f = m[4].split()
                if len(f) < 3:        # a log still being written
                    continue
                client, safe = f[0], f[2]
                buys += 1
                unsafe += safe == '0'
                if all(c != client for c, _ in pending):
                    pending.append((client, t))
                    stops += 1
            else:
                victim = m[4].split()[1]
                if any(c == victim for c, _ in pending):
                    died += 1
                    pending = [(c, bt) for c, bt in pending if c != victim]
    print(f'{root}: {buys} purchases, {unsafe} in an unsafe spot ({unsafe / max(buys, 1):.0%}), '
          f'{stops} shopping stops, {died} ({died / max(stops, 1):.0%}) ended in death within 5 s')
