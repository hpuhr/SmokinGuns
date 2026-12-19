#!/usr/bin/env python3
"""Head to head of bots with and without a bot behaviour in the same games, set to 2 so that only
bots with an even client number have it (TACTICS=2, RANGEWEAPON=2 or RETREAT=2 of
tests/server/balance-test.sh).
  tools/bot_ab.py <balancetest root> <label prefix>...
For each label: kills of one group by the other and the share the even group won, with its 95%
interval, then per group what the bots did in their last 3 s (from the BotDeath line that follows
each Kill line, g_botLog 1). A control run with the behaviour off should come out at 50%."""
import math
import re
import sys
from collections import Counter
from pathlib import Path

KILL = re.compile(r'Kill: (\d+) (\d+) \d+:')
WORDS = ('reload', 'cover', 'retreat', 'fire', 'still')

root = Path(sys.argv[1])
for label in sys.argv[2:]:
    h2h = Counter()      # (killer group, victim group)
    deaths = Counter()
    out = Counter()
    words = Counter()
    for log in sorted(root.glob(f'{label}-b*/*/games.log')):
        last = None
        for line in log.open(errors='replace'):
            m = KILL.search(line)
            if m:
                k, v = int(m[1]), int(m[2])
                last = None
                if k == v or k >= 64 or v >= 64:
                    continue
                kg, vg = ('even' if k % 2 == 0 else 'odd'), ('even' if v % 2 == 0 else 'odd')
                if kg != vg:
                    h2h[kg, vg] += 1
                last = vg
                continue
            if last and 'BotDeath:' in line:
                f = line.split('BotDeath:')[1].split()
                if len(f) >= 6:
                    deaths[last] += 1
                    out[last] += f[3] == 'out'
                    for w in WORDS:
                        words[last, w] += w in f[5].split(',')
                last = None
    n = h2h['even', 'odd'] + h2h['odd', 'even']
    if not n:
        print(f'{label}: no kills')
        continue
    p = h2h['even', 'odd'] / n
    tol = 1.96 * math.sqrt(p * (1 - p) / n)
    print(f'{label}: even group won {p:.1%} ± {tol:.1%} of {n} fights between the groups')
    for g in ('even', 'odd'):
        d = max(deaths[g], 1)
        print(f'  {g:4} deaths {deaths[g]:6}  out {out[g] / d:4.0%}  ' +
              '  '.join(f'{w} {words[g, w] / d:4.0%}' for w in WORDS))
