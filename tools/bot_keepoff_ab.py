#!/usr/bin/env python3
"""Head to head of pistols and rifles against shotguns, with and without bot_keepoff in the same
games (KEEPOFF=2: bots with an even client number keep out of a shotgun's reach, the others not).
  tools/bot_keepoff_ab.py <balancetest root> <label prefix>...
For each label and group: the share of pistol-or-rifle against shotgun fights the pistol or rifle
won, with its 95% interval, and the median kill distance. Both groups fight the same shotguns, so
the difference is the effect. Uses the Kill line and the BalanceKill line after it (g_balanceTest)."""
import math
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

KILL = re.compile(r'Kill: (\d+) (\d+) \d+:')
SHOTGUNS = {'sawedoff', 'remington12', 'winchester97'}
M_PER_U = 0.0346  # as tools/balance_stats.py: a 52 u player taken as 1.8 m
OTHER = {'gatling', 'knife', 'dynamite', 'molotov', 'none'}


def kind(weapon):
    if weapon in SHOTGUNS:
        return 'shotgun'
    return None if weapon in OTHER else 'gun'


root = Path(sys.argv[1])
for label in sys.argv[2:]:
    won = defaultdict(int)      # group -> fights the pistol or rifle won
    lost = defaultdict(int)
    dist = defaultdict(list)    # group -> kill distances in m
    for log in sorted(root.glob(f'{label}-b*/*/games.log')):
        last = None
        for line in log.open(errors='replace'):
            m = KILL.search(line)
            if m:
                k, v = int(m[1]), int(m[2])
                last = (k, v) if k != v and k < 64 and v < 64 else None
                continue
            if last and 'BalanceKill:' in line:
                f = line.split('BalanceKill:')[1].split()
                k, v = last
                last = None
                if len(f) < 3:
                    continue
                kk, vk = kind(f[0]), kind(f[1])
                if {kk, vk} != {'gun', 'shotgun'}:
                    continue
                gunbot = k if kk == 'gun' else v
                g = 'keepoff' if gunbot % 2 == 0 else 'plain'
                if kk == 'gun':
                    won[g] += 1
                else:
                    lost[g] += 1
                dist[g].append(float(f[2]) * M_PER_U)
    print(label)
    for g in ('keepoff', 'plain'):
        n = won[g] + lost[g]
        if not n:
            print(f'  {g:7} no fights')
            continue
        p = won[g] / n
        tol = 1.96 * math.sqrt(p * (1 - p) / n)
        print(f'  {g:7} pistol/rifle won {p:.1%} ± {tol:.1%} of {n} fights against shotguns, '
              f'median distance {statistics.median(dist[g]):.1f} m')
