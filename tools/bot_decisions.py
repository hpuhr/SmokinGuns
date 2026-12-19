#!/usr/bin/env python3
"""What bots do, from the bot_decisionlog lines (BotNode, BotEnemy, BotState) of games.log files.
  tools/bot_decisions.py <games.log or directory>...
A directory is searched for games.log files. Prints, from the once-a-second BotState samples:
time per AI node, standing still, what battle fight did, distance to the enemy against the band
the bot means to keep by weapon kind, backing off when too near, weapons held at the wrong range,
reloading in sight; from BalanceKill (g_balanceTest): kills per bot minute and their distance;
from Shot: hit share per trigger pull by weapon kind and distance band, pellets hit per shotgun
shell; from BotEnemy: the distance at which bots took on a new enemy; from BotNode:
node changes per bot minute and the most common reasons; from BotFight: per weapon kind, the fights
of a second or more, the time spent nearer than, in and beyond the band, the speed towards the enemy
and how they ended. --fights lists each of those fights, for a short test round."""
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

SHOTGUNS = {'sawedoff', 'remington12', 'winchester97'}
RIFLES = {'winchester66', 'lightning', 'spencer'}


def kind(weapon):
    w = weapon.removeprefix('2x').removeprefix('fan-')
    if w in SHOTGUNS:
        return 'shotgun'
    if w in RIFLES:
        return 'rifle'
    if w == 'sharps':
        return 'sharps'
    if weapon.startswith('2x'):
        return 'dual'
    if weapon.startswith('fan-'):
        return 'fanned'
    if w in {'remington58', 'schofield', 'peacemaker', 'vancleef'}:
        return 'pistol'
    return 'other'


def logs(args):
    for a in map(Path, args):
        yield from sorted(a.rglob('games.log')) if a.is_dir() else [a]


def pct(n, d):
    return f'{n / d:4.0%}' if d else '   -'


LIST = '--fights' in sys.argv
states, enemies, nodes, killdist, shots, fights = [], [], [], [], [], []
for log in logs(a for a in sys.argv[1:] if a != '--fights'):
    for line in log.open(errors='replace'):
        if 'BotState:' in line:
            f = line.split('BotState:')[1].split()
            if len(f) >= 17:
                states.append(dict(node=f[1], weapon=f[2], health=int(f[3]), rounds=int(f[4]),
                                   reload=f[5] == '1', enemy=int(f[6]), eweapon=f[7], dist=float(f[8]),
                                   visible=f[9] == '1', keepoff=f[10] == '1', bandmin=float(f[11]),
                                   bandmax=float(f[12]), move=f[13], away=float(f[14]),
                                   speed=float(f[15]), goal=f[16]))
        elif 'BotFight:' in line:
            f = line.split('BotFight:')[1].split()
            if len(f) >= 15:
                fights.append(dict(client=int(f[0]), enemy=int(f[1]), weapon=f[2], eweapon=f[3],
                                   band=(float(f[4]), float(f[5])), d0=float(f[6]), d1=float(f[7]),
                                   secs=float(f[8]), near=int(f[9]), inband=int(f[10]), far=int(f[11]),
                                   closing=float(f[12]), other=int(f[13]), outcome=f[14],
                                   moves=dict((m.split(':')[0], int(m.split(':')[1])) for m in f[15:])))
        elif 'BotEnemy:' in line:
            f = line.split('BotEnemy:')[1].split()
            enemies.append(dict(dist=float(f[2]), weapon=f[3], eweapon=f[4], visible=f[5] == '1'))
        elif 'Shot:' in line:
            f = line.split('Shot:')[1].split()
            if len(f) >= 8:
                shots.append(dict(bot=f[1] == '1', weapon=f[2], hit=f[3] == '1', dist=float(f[5]),
                                  pellets=int(f[6]), phits=int(f[7])))
        elif 'BalanceKill:' in line:
            killdist.append(float(line.split('BalanceKill:')[1].split()[2]) * 0.0346)
        elif 'BotNode:' in line:
            f = line.split('BotNode:')[1].split(None, 2)
            nodes.append((f[1], f[2].strip() if len(f) > 2 else ''))

n = len(states)
if not n:
    sys.exit('no BotState lines: run with bot_decisionlog 1')
print(f'{n} bot seconds, {len(enemies)} new enemies, {len(nodes)} node changes '
      f'({len(nodes) / (n / 60):.0f} per bot minute)')
if killdist:
    print(f'{len(killdist)} kills ({len(killdist) / (n / 60):.2f} per bot minute), median distance '
          f'{statistics.median(killdist):.1f} m, under 12 m {pct(sum(d < 12 for d in killdist), len(killdist))}')
print()

print('time per AI node, and standing still (under 40 u/s) in it')
nc = Counter(s['node'] for s in states)
for node, c in nc.most_common():
    still = sum(1 for s in states if s['node'] == node and s['speed'] < 40)
    print(f'  {node:16} {pct(c, n)}  still {pct(still, c)}')

fight = [s for s in states if s['node'] == 'battle_fight' and s['enemy'] >= 0]
print(f'\nbattle fight, {len(fight)} s: movement')
mc = Counter(s['move'] for s in fight)
print('  ' + '  '.join(f'{m} {pct(c, len(fight))}' for m, c in mc.most_common()))

print('\nbattle fight by weapon kind: distance to the enemy against the band, enemy in sight, '
      'reloading, backing off when too near')
print('  kind     secs  median m  near  in band  far   in sight  reload  near: away u/s  moving away')
byk = defaultdict(list)
for s in fight:
    byk[kind(s['weapon'])].append(s)
for k in ('pistol', 'dual', 'fanned', 'rifle', 'sharps', 'shotgun', 'other'):
    ss = byk.get(k)
    if not ss:
        continue
    near = [s for s in ss if s['dist'] < s['bandmin']]
    far = [s for s in ss if s['dist'] > s['bandmax']]
    away = statistics.median([s['away'] for s in near]) if near else 0
    moving = sum(1 for s in near if s['away'] > 40)
    print(f'  {k:7} {len(ss):6} {statistics.median(s["dist"] for s in ss):8.1f}  {pct(len(near), len(ss))}  '
          f'{pct(len(ss) - len(near) - len(far), len(ss))}     {pct(len(far), len(ss))}  '
          f'{pct(sum(s["visible"] for s in ss), len(ss))}      {pct(sum(s["reload"] for s in ss), len(ss))}'
          f'    {away:6.0f}         {pct(moving, len(near))}')

print('\nwith an enemy, the weapon held at the wrong range (short < 12 m, long > 40 m)')
armed = [s for s in states if s['enemy'] >= 0]
for k, test, what in (('shotgun', lambda d: d > 40, 'shotgun beyond 40 m'),
                      ('sharps', lambda d: d < 12, 'Sharps under 12 m'),
                      ('rifle', lambda d: d < 12, 'rifle under 12 m')):
    ss = [s for s in armed if kind(s['weapon']) == k]
    print(f'  {what:22} {pct(sum(1 for s in ss if test(s["dist"])), len(ss))} of {len(ss)} s')

keep = [s for s in fight if s['keepoff']]
if keep:
    near = [s for s in keep if s['dist'] < s['bandmin']]
    print(f'\nbot_keepoff applies: {len(keep)} s; nearer than the keep-off distance {pct(len(near), len(keep))}, '
          f'of those moving away {pct(sum(1 for s in near if s["away"] > 40), len(near))}; movement '
          + '  '.join(f'{m} {pct(c, len(near))}' for m, c in Counter(s['move'] for s in near).most_common(6)))

if enemies:
    print('\nnew enemy: distance when the bot took it on, by the bot\'s weapon kind')
    byk = defaultdict(list)
    for e in enemies:
        byk[kind(e['weapon'])].append(e)
    print('  kind     count  median m  under 12 m  over 40 m  in sight')
    for k, es in sorted(byk.items(), key=lambda x: -len(x[1])):
        ds = [e['dist'] for e in es]
        print(f'  {k:7} {len(es):6} {statistics.median(ds):8.1f}  {pct(sum(d < 12 for d in ds), len(ds))}'
              f'        {pct(sum(d > 40 for d in ds), len(ds))}       {pct(sum(e["visible"] for e in es), len(es))}')

print('\nmost common node changes')
for (node, reason), c in Counter(nodes).most_common(12):
    print(f'  {c:6}  {node:16} {reason}')

if shots:
    print('\nshots (one per trigger pull; a hit: any bullet or pellet hit a player), by the distance to the '
          'player hit or, missed, the enemy nearest the aim line')
    bands = (('<12 m', 0, 12), ('12-40 m', 12, 40), ('>40 m', 40, 1e9), ('no target', -2, 0))
    print('  who    kind      shots  hit    ' + '  '.join(f'{b:>14}' for b, _, _ in bands))
    for who in (True, False):
        for k in ('pistol', 'dual', 'fanned', 'rifle', 'sharps', 'shotgun', 'other', 'all'):
            ss = [s for s in shots if s['bot'] == who and (k == 'all' or kind(s['weapon']) == k)]
            if not ss:
                continue
            cells = []
            for b, lo, hi in bands:
                bs = [s for s in ss if lo <= s['dist'] < hi] if lo >= 0 else [s for s in ss if s['dist'] < 0]
                cells.append(f'{pct(sum(s["hit"] for s in bs), len(bs))} of {len(bs):6}')
            print(f'  {"bot" if who else "human":6} {k:7} {len(ss):7} {pct(sum(s["hit"] for s in ss), len(ss))}   '
                  + '  '.join(f'{c:>14}' for c in cells))
    sg = [s for s in shots if kind(s['weapon']) == 'shotgun' and s['pellets'] > 1]
    if sg:
        print('\nshotgun shells: pellets that hit, per shell, by distance (all shells, then hits only)')
        for b, lo, hi in bands[:3]:
            bs = [s for s in sg if lo <= s['dist'] < hi]
            hs = [s for s in bs if s['phits']]
            if bs:
                print(f'  {b:8} {len(bs):6} shells: {sum(s["phits"] for s in bs) / len(bs):4.1f} of '
                      f'{sum(s["pellets"] for s in bs) / len(bs):4.1f} pellets'
                      + (f'; hits {len(hs)}: {sum(s["phits"] for s in hs) / len(hs):4.1f} pellets each' if hs else ''))

long_fights = [f for f in fights if f['secs'] >= 1]
if long_fights:
    print(f'\nfights of a second or more ({len(long_fights)} of {len(fights)}): time nearer than, in and '
          'beyond the band, speed towards the enemy (- away), time outside battle fight, how they ended')
    print('  kind     fights  secs  start m  end m   near   in  far  closing u/s  other  died  enemy died  switched  lost'
          '  movement')
    byk = defaultdict(list)
    for f in long_fights:
        byk[kind(f['weapon'])].append(f)
    for k in ('pistol', 'dual', 'fanned', 'rifle', 'sharps', 'shotgun', 'other'):
        fs = byk.get(k)
        if not fs:
            continue
        t = sum(f['secs'] for f in fs)
        w = lambda key: sum(f[key] * f['secs'] for f in fs) / t
        mv = Counter()
        for f in fs:
            for m, p in f['moves'].items():
                mv[m] += p * f['secs']
        oc = Counter(f['outcome'] for f in fs)
        print(f'  {k:7} {len(fs):6} {statistics.median(f["secs"] for f in fs):5.1f} '
              f'{statistics.median(f["d0"] for f in fs):7.1f} {statistics.median(f["d1"] for f in fs):6.1f}  '
              f'{w("near"):4.0f}% {w("inband"):3.0f}% {w("far"):3.0f}%  {w("closing"):9.0f}  {w("other"):5.0f}%  '
              f'{pct(oc["died"], len(fs))}        {pct(oc["enemy_died"], len(fs))}      {pct(oc["switched"], len(fs))}  {pct(oc["lost"], len(fs))}  '
              + ' '.join(f'{m} {c / t:.0f}%' for m, c in mv.most_common(4)))
if LIST and long_fights:
    print('\neach fight of a second or more: bot, weapon, band, against whom, distance from start to end, '
          'time near/in/far the band, speed towards the enemy, outcome, movement')
    for f in long_fights:
        print(f'  {f["client"]:2} {f["weapon"]:15} band {f["band"][0]:4.0f}-{min(f["band"][1], 999):<4.0f} m  '
              f'vs {f["enemy"]:2} {f["eweapon"]:15} {f["d0"]:5.1f} -> {f["d1"]:5.1f} m in {f["secs"]:4.1f} s  '
              f'near/in/far {f["near"]:3}/{f["inband"]:3}/{f["far"]:3}%  closing {f["closing"]:4.0f} u/s  '
              f'{f["outcome"]:10}  other {f["other"]}%  ' + ' '.join(f'{m}:{p}' for m, p in f['moves'].items()))
