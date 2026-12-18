#!/usr/bin/env python3
"""Weapon statistics from balance-test bot matches (tests/server/balance-test.sh).

    tools/balance_stats.py build/sgpx/balancetest/old build/sgpx/balancetest/new

Reads the "BalanceKill:" lines of every games.log below each directory and prints, per
weapon and per directory: kills per death, kill distance, and the same split by indoors and
outdoors; then who wins between each pair of weapons. A kill counts as indoors when both
players stand under a roof, outdoors when both see the sky, and mixed otherwise.
"""
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

M_PER_U = 0.0346          # a 52 u player taken as 1.8 m
PISTOLS = {'remington58': 'Remington58', 'schofield': 'Schofield', 'peacemaker': 'Peacemaker'}
OTHERS = {'winchester66': 'Winchester 1866', 'lightning': 'Lightning', 'spencer': 'Spencer',
          'sharps': 'Sharps',
          'remington12': 'Remington 12', 'sawedoff': 'Sawed-off', 'winchester97': 'Winchester 1897'}
# a pistol aimed, fanned ("fan-") and two of them ("2x"); logs from before fanning have no "fan-"
NAMES = {}
for key, name in PISTOLS.items():
    NAMES.update({key: name, 'fan-' + key: name + ' fanned', '2x' + key: '2 × ' + name})
# the Van Cleef Special is never fanned
NAMES.update({'vancleef': 'Van Cleef Special', '2xvancleef': '2 × Van Cleef Special'})
NAMES.update(OTHERS)
ORDER = list(NAMES)


def read(directory):
    kills = []
    for log in sorted(Path(directory).rglob('games.log')):
        for line in log.read_text(errors='replace').splitlines():
            parts = line.split()
            if 'BalanceKill:' not in parts:
                continue
            fields = parts[parts.index('BalanceKill:') + 1:][:6]
            if len(fields) < 6:   # a log still being written
                continue
            k, v, dist, kin, vin, mapname = fields
            where = 'indoors' if kin == vin == 'in' else 'outdoors' if kin == vin == 'out' else 'mixed'
            kills.append({'killer': k, 'victim': v, 'm': float(dist) * M_PER_U,
                          'where': where, 'map': mapname})
    return kills


def ratio(k, d):
    return f'{k / d:.2f}' if d else '-'


def weapon_table(runs):
    labels = list(runs)
    print('## Kills per death\n')
    print('A weapon\'s kills divided by the deaths of players holding it. 1.00 is average;')
    print('every bot gets a random weapon, so each weapon fights every other one.\n')
    head = ['Weapon'] + [f'{l}: all' for l in labels] + \
        [f'{l}: {w}' for l in labels for w in ('indoors', 'outdoors')]
    print('| ' + ' | '.join(head) + ' |')
    print('|---|' + '---:|' * (len(head) - 1))
    for w in ORDER:
        cells = [NAMES[w]]
        for l in labels:
            ks = runs[l]
            cells.append(ratio(sum(x['killer'] == w for x in ks), sum(x['victim'] == w for x in ks)))
        for l in labels:
            ks = runs[l]
            for where in ('indoors', 'outdoors'):
                sub = [x for x in ks if x['where'] == where]
                cells.append(ratio(sum(x['killer'] == w for x in sub),
                                   sum(x['victim'] == w for x in sub)))
        print('| ' + ' | '.join(cells) + ' |')
    print()
    for l in labels:
        c = Counter(x['where'] for x in runs[l])
        n = len(runs[l])
        print(f'{l}: {n} kills, ' + ', '.join(f'{c[k] / n * 100:.0f}% {k}'
                                             for k in ('indoors', 'outdoors', 'mixed')) + '.')
    print()


BANDS = [('up to 8 m', 0, 8), ('8-20 m', 8, 20), ('over 20 m', 20, 1e9)]


def band_table(runs):
    labels = list(runs)
    print('## Kills per death by distance\n')
    print('As above, counting only the kills at that distance between the two players.\n')
    head = ['Weapon'] + [f'{l}: {b[0]}' for l in labels for b in BANDS]
    print('| ' + ' | '.join(head) + ' |')
    print('|---|' + '---:|' * (len(head) - 1))
    for w in ORDER:
        cells = [NAMES[w]]
        for l in labels:
            for _, lo, hi in BANDS:
                sub = [x for x in runs[l] if lo <= x['m'] < hi]
                cells.append(ratio(sum(x['killer'] == w for x in sub),
                                   sum(x['victim'] == w for x in sub)))
        print('| ' + ' | '.join(cells) + ' |')
    print()
    for l in labels:
        n = len(runs[l])
        print(f'{l}: ' + ', '.join(
            f"{sum(lo <= x['m'] < hi for x in runs[l]) / n * 100:.0f}% {name}"
            for name, lo, hi in BANDS) + '.')
    print()


def distance_table(runs):
    labels = list(runs)
    print('## Kill distance in metres: median (middle half)\n')
    print('| Weapon | ' + ' | '.join(labels) + ' |')
    print('|---|' + '---:|' * len(labels))
    for w in ORDER:
        cells = [NAMES[w]]
        for l in labels:
            d = sorted(x['m'] for x in runs[l] if x['killer'] == w)
            if len(d) < 4:
                cells.append('-')
                continue
            q = statistics.quantiles(d, n=4)
            cells.append(f'{q[1]:.0f} ({q[0]:.0f}–{q[2]:.0f})')
        print('| ' + ' | '.join(cells) + ' |')
    print()


def matchup_table(label, kills):
    print(f'## {label}: who wins between two weapons\n')
    print('Share of the kills between the row weapon and the column weapon that the row')
    print('weapon made. 50% is even; fewer than 20 kills between the two are left out.\n')
    pair = defaultdict(int)
    for x in kills:
        pair[x['killer'], x['victim']] += 1
    print('| | ' + ' | '.join(NAMES[w] for w in ORDER) + ' |')
    print('|---|' + '---:|' * len(ORDER))
    for a in ORDER:
        cells = [NAMES[a]]
        for b in ORDER:
            won, lost = pair[a, b], pair[b, a]
            if a == b or won + lost < 20:
                cells.append('')
            else:
                cells.append(f'{won / (won + lost) * 100:.0f}%')
        print('| ' + ' | '.join(cells) + ' |')
    print()


def main():
    dirs = sys.argv[1:]
    if not dirs:
        sys.exit(__doc__)
    runs = {Path(d).name: read(d) for d in dirs}
    weapon_table(runs)
    band_table(runs)
    distance_table(runs)
    for label, kills in runs.items():
        matchup_table(label, kills)


if __name__ == '__main__':
    main()
