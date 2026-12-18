#!/usr/bin/env python3
"""What bots did in the 3 s before they were killed (g_botLog BotDeath lines, see BotRecentActivity
in code/game/ai_dmq3.cpp): the share of deaths with each activity and in each AI node, by victim
loadout group and distance band.
    tools/bot_deaths.py <balancetest dir or label glob root> [label prefix]"""
import sys
from collections import Counter
from pathlib import Path

M_PER_U = 0.0346
WORDS = ['reload', 'cover', 'buy', 'buywait', 'fire', 'still', 'enemy', 'target', 'seen']
SHOTGUNS = ('sawedoff', 'remington12', 'winchester97')
RIFLES = ('winchester66', 'lightning', 'spencer', 'sharps')


def group(w):
    if w.startswith('2x'):
        return 'two pistols'
    if w in SHOTGUNS:
        return 'shotgun'
    if w in RIFLES:
        return 'rifle'
    return 'one pistol'


root = Path(sys.argv[1])
prefix = sys.argv[2] if len(sys.argv) > 2 else ''
deaths = []
for log in sorted(root.glob(f'{prefix}*/**/games.log')):
    for line in log.read_text(errors='replace').splitlines():
        p = line.split()
        if 'BotDeath:' not in p:
            continue
        f = p[p.index('BotDeath:') + 1:]
        if len(f) < 6:
            continue
        victim, killer, dist, where, node, what = f[:6]
        deaths.append({'g': group(victim), 'm': float(dist) * M_PER_U, 'out': where == 'out',
                       'node': node, 'what': set(what.split(',')) - {'-'}})

print(f'{len(deaths)} bot deaths\n')
rows = [('all', deaths)]
for g in ('one pistol', 'two pistols', 'shotgun', 'rifle'):
    for lo, hi in ((0, 3), (3, 12), (12, 1e9)):
        rows.append((f'{g} {lo}-{hi if hi < 1e9 else ""} m', [d for d in deaths if d['g'] == g and lo <= d['m'] < hi]))
print(f'{"share of deaths":24}{"n":>6}{"out":>6}' + ''.join(f'{w:>9}' for w in WORDS))
for name, ds in rows:
    if not ds:
        continue
    n = len(ds)
    print(f'{name:24}{n:>6}{sum(d["out"] for d in ds) / n:>6.0%}' +
          ''.join(f'{sum(w in d["what"] for d in ds) / n:>9.0%}' for w in WORDS))
print('\nAI node at death:')
for node, c in Counter(d['node'] for d in deaths).most_common(10):
    print(f'  {node:24}{c / len(deaths):6.0%}')
caught = [d for d in deaths if not d['what'] & {'enemy', 'fire'}]
print(f'\ncaught unaware (no enemy, no shot in the last 3 s): {len(caught) / max(len(deaths), 1):.0%}, '
      f'of those outdoors {sum(d["out"] for d in caught) / max(len(caught), 1):.0%}; their nodes: ' +
      ', '.join(f'{k} {v / max(len(caught), 1):.0%}' for k, v in Counter(d['node'] for d in caught).most_common(4)))
