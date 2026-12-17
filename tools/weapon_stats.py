#!/usr/bin/env python3
"""Print the weapon tables of guns.md from the game code.

Reads bg_weaponlist[] and bg_itemlist[] from code/game/bg_misc.cpp and
applies the rules of FireWeapon(), ShotgunPattern(), PM_WeaponAction(),
PM_ReloadStart() and G_LocationDamage(); those rules are copied below as
constants, so a change there has to be copied here too.

Usage: tools/weapon_stats.py [path/to/bg_misc.cpp]
"""
import math
import random
import re
import sys
from pathlib import Path

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else \
    Path(__file__).resolve().parent.parent / 'code/game/bg_misc.cpp'

ANIMS = ['CHANGE', 'DROP', 'IDLE', 'FIRE', 'ALT_FIRE', 'RELOAD', 'SPECIAL', 'SPECIAL2']
CLIPS = {'WP_BULLETS_CLIP': 'Bullets', 'WP_SHELLS_CLIP': 'Shells',
         'WP_CART_CLIP': 'Cartridges', 'WP_SHARPS_CLIP': 'Sharps ammo',
         'WP_GATLING_CLIP': 'Gatling belts'}
GUNS = ['WP_REM58', 'WP_SCHOFIELD', 'WP_PEACEMAKER', 'WP_WINCHESTER66',
        'WP_LIGHTNING', 'WP_SHARPS', 'WP_REMINGTON_GAUGE', 'WP_SAWEDOFF',
        'WP_WINCH97', 'WP_GATLING']
PISTOLS = GUNS[:3]
SHOTGUNS = ['WP_REMINGTON_GAUGE', 'WP_SAWEDOFF', 'WP_WINCH97']
# PM_WeaponAction: these load one round per animation; holding reload cuts
# the last N frames of every animation.
ROUND_LOADERS = {'WP_WINCHESTER66': 6, 'WP_LIGHTNING': 6, 'WP_WINCH97': 7,
                 'WP_PEACEMAKER': 16}
# G_LocationDamage multipliers, times the final 0.8
LOC = {'head': 5.5 * .8, 'chest': 2.6 * .8, 'stomach': 2.0 * .8, 'legs': 1.5 * .8}
HEALTH = 100
TARGET_R = 14.0          # radius of the target disc, game units
DISTANCES = [250, 500, 1000, 1500, 2000]


def num(text):
    return eval(text.split('//')[0].strip().rstrip(','))


def parse():
    src = SRC.read_text()
    a = src.index('wpinfo_t bg_weaponlist[] =')
    body = src[a:src.index('\n};', a)]
    parts = re.split(r'/\*\s*=+\s*(WP_[A-Z0-9_]+)\s*=+\s*\*/', body)
    weapons = {}
    for name, blk in zip(parts[1::2], parts[2::2]):
        anims = {}
        for an, b in zip(ANIMS, re.findall(r'\{([^{}]*?flipflop[^{}]*?)\}', blk)):
            first, n, loop, lerp, init, rev, ff = [num(l) for l in b.splitlines() if num_line(l)]
            length = (n - 1) * lerp + init
            if ff:
                length = length * 2 - init
            anims[an] = {'len': length, 'lerp': lerp}
        f = {}
        for key in ['spread', 'damage', 'range', 'addTime', 'count', 'clipAmmo', 'clip', 'maxAmmo']:
            v = re.search(r'\n\s*([^\n]*?),?\s*//' + key + r'\b', blk).group(1).rstrip(',')
            f[key] = v if key == 'clip' else eval(v.replace('f', ''))
        m = re.search(r'"([^"]+)",\s*(//name)?\s*\n\s*"models/', blk)
        f['name'] = m.group(1) if m else name
        f['anims'] = anims
        weapons[name] = f
    # prices: pickup name, quantity, type, tag, prize
    for m in re.finditer(r'/\* pickup \*/\s*"([^"]+)",\s*(\S+),\s*IT_WEAPON,\s*(WP_\w+),\s*(\d+),', src):
        if m.group(3) in weapons:
            weapons[m.group(3)]['price'] = int(m.group(4))
            weapons[m.group(3)]['item'] = m.group(1)
    return weapons


def num_line(line):
    s = line.split('//')[0].strip().rstrip(',')
    return bool(s)


def fire_interval(w, alt=False):
    a = w['anims']
    if alt:
        return a['ALT_FIRE']['len']
    t = a['FIRE']['len'] + w['addTime']
    return t if t else 800


def reload_full(key, w, rounds=None):
    """Time to load `rounds` (default: a full magazine) with reload held."""
    a = w['anims']
    r = a['RELOAD']['len']
    if key not in ROUND_LOADERS:
        return r
    n = rounds or w['clipAmmo']
    cut = ROUND_LOADERS[key] * a['RELOAD']['lerp']
    s2 = a['SPECIAL2']['len']
    if n == 1:
        return r
    return (r - cut) + (n - 2) * (s2 - cut) + s2


def per_round(key, w):
    a = w['anims']
    return a['SPECIAL2']['len'] - ROUND_LOADERS[key] * a['RELOAD']['lerp']


def mode_factor(key, duel):
    """FireWeapon: factor on spread by game mode. Shotguns ignore it."""
    if key in SHOTGUNS:
        return 1.0
    if duel:
        return 1.0 if key == 'WP_PEACEMAKER' else 0.8
    return 0.8 * 0.55


def cone_deg(spread_eff, shotgun=False):
    # end point = muzzle + 131072*forward + offset, offset up to spread*16
    k = 1.45 if shotgun else 1.0
    return math.degrees(math.atan(k * spread_eff / 8192))


def bullet_offsets(spread_eff, n, rng):
    out = []
    for _ in range(n):
        r = rng.random() * 2 * math.pi
        u = math.sin(r) * (2 * rng.random() - 1)
        v = math.cos(r) * (2 * rng.random() - 1)
        out.append(math.hypot(u, v) * spread_eff / 8192)   # radians
    return out


def pellet_offsets(spread, count, rng):
    """ShotgunPattern with g_newShotgunPattern 1, radius in radians."""
    if count in (14, 28):
        ppc, extra = 7, 0
    elif count == 6:
        ppc, extra = 5, 1
    else:
        ppc, extra = 6, 0
    maxc = float(count // ppc) or 1.0
    extra_c = 0.0
    if extra:
        extra_c = extra / ppc
        maxc += extra_c
    out = []
    for i in range(-extra, count - extra):
        if extra:
            circle = 0.0 if i < 0 else extra_c + i // ppc
        else:
            circle = float(i // ppc)
        d = (circle + rng.random()) / maxc * spread * 1.45
        out.append(d / 8192)
    return out


def hit_share(offsets_fn, dist, trials, rng):
    hits = total = 0
    for _ in range(trials):
        for ang in offsets_fn(rng):
            total += 1
            if dist * math.tan(ang) <= TARGET_R:
                hits += 1
    return hits / total


def falloff(dmg, dist, rng_units):
    # g_bulletDamageMode 0 (default): LegacyDamageReduction
    if dist <= rng_units:
        return dmg
    return max(0.0, dmg - 2 * math.sqrt(dist / rng_units))


def shots_to_kill(dmg, mult):
    hp = HEALTH
    n = 0
    while hp > 0:
        hp -= int(dmg * mult + .5)
        n += 1
    return n


def main():
    W = parse()
    rng = random.Random(1)

    print('## Generated tables\n')
    print('### Stats\n')
    print('| Weapon | Price $ | Damage | Range | Spread value | Cone, team modes ° | Cone, duel ° | Magazine | Reserve (belt) | Shot interval ms | Reload ms |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|')
    rows = [(k, False) for k in GUNS]
    rows.insert(3, ('WP_PEACEMAKER', True))
    for key, dual in rows:
        w = W[key]
        sg = key in SHOTGUNS
        dmg = f"{w['count']} × {w['damage']:g}" if sg else f"{w['damage']:g}"
        cone_t = cone_deg(w['spread'] * mode_factor(key, False), sg)
        cone_d = cone_deg(w['spread'] * mode_factor(key, True), sg)
        clip = w['clipAmmo']
        reserve = w['maxAmmo']
        res = f"{reserve} ({2 * reserve}) {CLIPS[w['clip']].lower()}"
        if key == 'WP_GATLING':
            res = f"{reserve} ({2 * reserve}) belts of {clip}"
        price = w['price'] * (2 if dual else 1)
        name = ('2 × ' if dual else '') + w['name']
        interval = fire_interval(w)
        iv = f"{interval}"
        if key in PISTOLS and not dual:
            iv += f" (fan {fire_interval(w, True)})"
        if dual:
            iv = f"{interval} each, 0 between guns"
        if key in ('WP_REMINGTON_GAUGE', 'WP_SAWEDOFF'):
            iv += ' (both barrels: alt)'
        if key == 'WP_SHARPS':
            iv += f" + reload = {interval + reload_full(key, w)}"
        if key in ROUND_LOADERS:
            rl = f"{reload_full(key, w)} full, {per_round(key, w)}/round"
        else:
            rl = f"{reload_full(key, w)}"
        if dual:
            mag = f"2 × {clip}"
            rl = f"{reload_full(key, w)} per gun + {w['anims']['DROP']['len'] + w['anims']['CHANGE']['len']} swap"
        else:
            mag = f"{clip}"
        print(f"| {name} | {price} | {dmg} | {w['range']} | {w['spread']:g} | {cone_t:.2f} | {cone_d:.2f} | {mag} | {res} | {iv} | {rl} |")

    print('\n### Shots to kill a 100 HP player, and time to kill\n')
    print('| Weapon | Head | Chest | Stomach | Legs | Chest TTK ms | Raw damage/s |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for key, dual in rows:
        w = W[key]
        sg = key in SHOTGUNS
        unit = 'pellets' if sg else ''
        cells = []
        for part in ['head', 'chest', 'stomach', 'legs']:
            cells.append(f"{shots_to_kill(w['damage'], LOC[part])}{(' ' + unit) if unit else ''}")
        n = shots_to_kill(w['damage'], LOC['chest'])
        iv = fire_interval(w)
        if sg:
            ttk_s = f"one shot, if {n} of {w['count']} pellets hit"
        elif key == 'WP_SHARPS':
            ttk_s = f"{(n - 1) * (iv + reload_full(key, w))}"
        elif dual:
            ttk_s = f"{(math.ceil(n / 2) - 1) * iv}"
        else:
            ttk_s = f"{(n - 1) * iv}"
        cycle = iv + (reload_full(key, w) if key == 'WP_SHARPS' else 0)
        dps = w['damage'] * (w['count'] if sg else 1) * (2 if dual else 1) / cycle * 1000
        name = ('2 × ' if dual else '') + w['name']
        print(f"| {name} | " + ' | '.join(cells) + f" | {ttk_s} | {dps:.0f} |")

    print('\n### Kill breakpoints: lowest raw damage that kills in n hits\n')
    print('| Zone | 1 hit | 2 hits | 3 hits | 4 hits |')
    print('|---|---:|---:|---:|---:|')
    for part in ['head', 'chest', 'stomach', 'legs']:
        cells = []
        for n in range(1, 5):
            d = 0.0
            while n * int(d * LOC[part] + .5) < HEALTH:
                d = round(d + 0.1, 1)
            cells.append(f"{d:.1f}")
        print(f"| {part.capitalize()} | " + ' | '.join(cells) + ' |')

    print(f'\n### Hit share against a {2 * TARGET_R:g}-unit disc, aim at its centre\n')
    print('Share of bullets (or pellets) inside the disc. Team modes, standing still,')
    print('then walking; shotguns ignore both, so they have one row.\n')
    print('| Weapon | Stance | ' + ' | '.join(f'{d} u' for d in DISTANCES) + ' |')
    print('|---|---|' + '---:|' * len(DISTANCES))
    for key in GUNS:
        w = W[key]
        if key in SHOTGUNS:
            stances = [('any', 1.0)]
        else:
            stances = [('still', 1.0), ('walking', 1.4), ('crouched', 0.65)]
        for st, f in stances:
            cells = []
            for d in DISTANCES:
                if key in SHOTGUNS:
                    fn = lambda r, w=w: pellet_offsets(w['spread'], w['count'], r)
                    share = hit_share(fn, d, 4000, rng)
                    exp = share * w['count'] * falloff_pellet(w['damage'], d, w['range'])
                    cells.append(f"{share * 100:.0f}% ({exp:.0f})")
                else:
                    s = w['spread'] * mode_factor(key, False) * f
                    fn = lambda r, s=s: bullet_offsets(s, 1, r)
                    share = hit_share(fn, d, 20000, rng)
                    cells.append(f"{share * 100:.0f}%")
            print(f"| {w['name']} | {st} | " + ' | '.join(cells) + ' |')

    print('\nShotgun cells: pellet share (expected raw damage of one shot, before the')
    print('hit-location multiplier).\n')

    print('### Duel mode, standing still\n')
    print('| Weapon | ' + ' | '.join(f'{d} u' for d in DISTANCES) + ' |')
    print('|---|' + '---:|' * len(DISTANCES))
    for key in PISTOLS:
        w = W[key]
        s = w['spread'] * mode_factor(key, True)
        fn = lambda r, s=s: bullet_offsets(s, 1, r)
        cells = [f"{hit_share(fn, d, 20000, rng) * 100:.0f}%" for d in DISTANCES]
        print(f"| {w['name']} | " + ' | '.join(cells) + ' |')

    print_fanning(W)
    print_falloff(W)


TRACE_LENGTH = 8192 * 16   # Bullet_Fire and ShotgunPattern trace this far


def print_falloff(W):
    dists = [1000, 2000, 5000]
    print('\n### Damage over distance (g_bulletDamageMode 0)\n')
    print('| Weapon | Range | Damage | ' + ' | '.join(f'At {d} u' for d in dists) + ' | Reaches 0 at |')
    print('|---|---:|---:|' + '---:|' * len(dists) + '---:|')
    for key in GUNS:
        w = W[key]
        sg = key in SHOTGUNS
        f = falloff_pellet if sg else falloff
        cells = [f"{f(w['damage'], d, w['range']):.1f}" for d in dists]
        # zero when the reduced damage hits 0: dmg = 2*sqrt(d/range)
        zero = w['range'] * (w['damage'] / 2) ** 2
        z = f"{zero:,.0f} u".replace(',', ' ')
        if zero > TRACE_LENGTH:
            z += ' (past the trace)'
        name = w['name'] + (' pellet' if sg else '')
        print(f"| {name} | {w['range']} | {w['damage']:g} | " + ' | '.join(cells) + f" | {z} |")


FAN_SPREAD = 3      # FireWeapon: pistol alt-fire passes spread*3
FAN_DISTANCES = [250, 500, 750, 1000]


def print_fanning(W):
    rng = random.Random(2)   # own stream: keeps the tables above unchanged
    print('\n### Fanning (single pistol alt-fire), standing still\n')
    print('| Pistol | Interval ms aimed / fanned | Cone, team modes ° aimed / fanned '
          '| Cone, duel ° aimed / fanned | Raw damage/s aimed / fanned |')
    print('|---|---:|---:|---:|---:|')
    for key in PISTOLS:
        w = W[key]
        ia, ifan = fire_interval(w), fire_interval(w, True)
        ct = [cone_deg(w['spread'] * mode_factor(key, False) * f) for f in (1, FAN_SPREAD)]
        cd = [cone_deg(w['spread'] * mode_factor(key, True) * f) for f in (1, FAN_SPREAD)]
        dps = [w['damage'] / i * 1000 for i in (ia, ifan)]
        print(f"| {w['name']} | {ia} / {ifan} | {ct[0]:.2f} / {ct[1]:.2f} | "
              f"{cd[0]:.2f} / {cd[1]:.2f} | {dps[0]:.0f} / {dps[1]:.0f} |")

    print(f'\nHit share against the {2 * TARGET_R:g} u disc:\n')
    print('| Pistol | Mode | Fire | ' + ' | '.join(f'{d} u' for d in FAN_DISTANCES) + ' |')
    print('|---|---|---|' + '---:|' * len(FAN_DISTANCES))
    for key in PISTOLS:
        w = W[key]
        for mode, duel in (('team', False), ('duel', True)):
            for fire, f in (('aimed', 1), ('fanned', FAN_SPREAD)):
                s = w['spread'] * mode_factor(key, duel) * f
                fn = lambda r, s=s: bullet_offsets(s, 1, r)
                cells = [f"{hit_share(fn, d, 20000, rng) * 100:.0f}%" for d in FAN_DISTANCES]
                print(f"| {w['name']} | {mode} | {fire} | " + ' | '.join(cells) + ' |')


def falloff_pellet(dmg, dist, rng_units):
    # ShotgunPellet averages the reduced and the full damage
    return (falloff(dmg, dist, rng_units) + dmg) / 2


if __name__ == '__main__':
    main()
