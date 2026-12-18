# Guns

How aiming accuracy and damage work in Smokin' Guns, with every gun's
numbers, as a basis for judging rebalancing options.

The balance values (prices, damage, range, spread, pellets, magazines, fire
intervals, ammo, and the spread, hit-zone and boiler plate factors) are in the
weapons file,
[configs/weapons.cfg](pkg/smokinguns/sgpx_src.dpkdir/configs/weapons.cfg).
The rules that use them are in the code: spread and damage in
[code/game/g_weapon.cpp](code/game/g_weapon.cpp) and
[code/game/g_combat.cpp](code/game/g_combat.cpp), firing and reloading in
[code/game/bg_pmove.cpp](code/game/bg_pmove.cpp). Reload times still come from
the weapon animations in `bg_weaponlist[]`
([code/game/bg_misc.cpp](code/game/bg_misc.cpp)), and the per-mode spread
factors are still in `FireWeapon()`.

A server changes values without editing that file: `g_weaponConfig` names a
file in the game folder of its home path that holds only the changed keys,
and `weaponconfig` prints the values in use.
[tools/weapon_stats.py](tools/weapon_stats.py) prints the tables below from
the weapons file. Given such an override file, it prints them for that
candidate balance: `tools/weapon_stats.py mybalance.cfg`.

Distances are in game units (u). The player box is 52 u tall, so if a player
is taken as 1.8 m, 1 u is about 3.5 cm: 500 u is about 17 m and 1000 u about
35 m.

## How aiming accuracy works

### There is no aim drift or recoil, only a random cone

A shot always leaves from the eye along the crosshair. The server then moves
the end point, 131 072 u away, by a random offset of up to `spread × 16` u.
So **the largest angle a bullet can stray from the crosshair is
atan(spread / 8192)**. The `spread` here is the weapon's value after the
modifiers below.

Bullets, `Bullet_Fire()`: a random direction θ and two independent random
factors a, b in [-1, 1] give the offset `(cos θ · a, sin θ · b) × spread × 16`.
Small deviations are the most likely, and no shot leaves the cone.

Shotguns, `ShotgunPattern()` (with `g_newShotgunPattern 1`, the default):
the pellets are laid out in rings, and each pellet's radius is random within
its ring. The outer edge sits at `1.45 × spread × 16`, so **a shotgun cone is
45% wider than its spread value says**. The Remington and the 1897 fire 1
centre pellet plus a ring of 5. The sawed-off fires 2 rings of 7. Firing
both barrels doubles the count and adds rings.

There is no accuracy build-up and no first-shot bonus: every shot rolls the
same cone, however fast you fire.

### Modifiers on bullet guns (`FireWeapon()`)

The weapon's spread value is multiplied by:

| Condition | Factor | Note |
|---|---:|---|
| Any movement key held | × 1.4 | Holding the key counts, even into a wall |
| Crouch key held | × 0.65 | Crouch-walking gives 1.4 × 0.65 = 0.91 |
| In the air (not swimming or on a ladder) | × 5 | Until 2026 it hardly ever applied, see below |
| Every mode except duel | × 0.8 × 0.55 = 0.44 | Bullet guns only |
| Duel, every pistol except the Peacemaker | × 0.8 | The Peacemaker keeps 1.0 and loses 10% damage |
| Pistol alt-fire (fanning) | × 3 | Single pistol only |
| Sharps, scope fitted, zoomed | × 0.5 | |
| Sharps, scope fitted, not zoomed | × 2 | |
| Duel, right after the draw | + 2000 | Full until 1.5 s after the draw, down to + 667 at 4.5 s, then 0 |

Two side effects of this code matter for balance, and a third one is fixed:

- **Shotguns skip every modifier above.** `weapon_supershotgun_fire()` reads
  the table's spread value directly. Movement and crouching have no effect,
  and neither does the game mode: bullet guns are made 2.3× tighter
  (× 0.44) in all non-duel modes, shotguns are not.
- **The ×5 jump penalty almost never reached a shot in 1.1.** It needed
  `weaponstate == WEAPON_JUMPING`, but `PM_WeaponAction()` sets the state to
  `WEAPON_FIRING` in the same frame as the shot, before `g_active.cpp`
  computes the movement state. The one exception was the left gun of a dual
  pair, because it changes only `weapon2state`. Now every shot fired in the
  air gets the penalty, from either gun. Shotguns still skip it.

### Distance: range barely matters for damage

`range` is the distance up to which a bullet does full damage. Beyond it,
`Modify_BulletDamage()` subtracts damage:

- `g_bulletDamageMode 0`, the default (`LegacyDamageReduction`):
  **−2·√(distance / range) HP**. A Peacemaker bullet (38) at 2 × range still
  does 35.2, and at 4 × range 34. Shotgun pellets average the reduced and the
  full damage, so they lose only half of that.
- `g_bulletDamageMode 1` (`AdvancedLinearDamageReduction`): linear, −33% of
  the damage at 2 × range and −50% from 10 × range on (cvars
  `g_bulletDamageALDR*`).

The reduction starts with a step: just past `range` it is already 2 HP
(2·√1), so a Remington58 bullet does 23 at 600 u and 21 at 601 u.

### There is no maximum range

Bullets and pellets are traced 131 072 u (8192 × 16) from the muzzle, far
longer than any map, and they hit whatever they meet on the way. The
`range` field is used for nothing but the reduction above. With the default
mode, damage reaches 0 only at range × (damage / 2)²: past the end of the
trace for every bullet gun except the Remington58, and for the pellets at
25 000 u or more, still about 10 times a long sightline. Until then, a
pellet keeps at least half its damage because of the averaging. In mode 1,
damage never drops below 50%.

| Weapon | Range | Damage | At 1000 u | At 2000 u | At 5000 u | Reaches 0 at |
|---|---:|---:|---:|---:|---:|---:|
| Remington58 | 600 | 23 | 20.4 | 19.3 | 17.2 | 79 350 u |
| Smith&Wesson Schofield | 600 | 30 | 27.4 | 26.3 | 24.2 | 135 000 u (past the trace) |
| Colt Peacemaker | 750 | 38 | 35.7 | 34.7 | 32.8 | 270 750 u (past the trace) |
| Winchester 1866 | 1050 | 44 | 44.0 | 41.2 | 39.6 | 508 200 u (past the trace) |
| Colt Lightning | 1050 | 44 | 44.0 | 41.2 | 39.6 | 508 200 u (past the trace) |
| Sharps Rifle | 1500 | 65 | 65.0 | 62.7 | 61.3 | 1 584 375 u (past the trace) |
| Remington 12 Gauge pellet | 800 | 17 | 15.9 | 15.4 | 14.5 | 57 800 u |
| Sawed Off Shotgun pellet | 600 | 15.3 | 14.0 | 13.5 | 12.4 | 35 114 u |
| Winchester 1897 pellet | 800 | 11.25 | 10.1 | 9.7 | 8.8 | 25 312 u |
| Gatling Gun | 1350 | 44 | 44.0 | 41.6 | 40.2 | 653 400 u (past the trace) |

Damage after the reduction, before the hit-zone factor. Shotguns are per
pellet.

So with the default settings, **a weapon's effective range comes from its
cone, not from `range`**. What limits distance in play is the cone (see the
hit-chance tables) and walls, which cut the damage of a shot through them.
The knife reaches only about 10 u past the muzzle. For a real damage cutoff,
`Modify_BulletDamage()` in [code/game/g_weapon.cpp](code/game/g_weapon.cpp)
is the place: it already stops a shot whose reduced damage is 0.

### Where the shot lands decides most of the damage

`G_LocationDamage()` multiplies bullet and pellet damage by the hit zone,
and then everything by 0.8 more. The knife, dynamite and molotov are not
affected. Players have 100 HP. Health drops by the damage rounded to the
nearest whole number.

| Zone | Factor × 0.8 | Effective |
|---|---:|---:|
| Head | 5.5 | 4.40 |
| Neck | 2.8 | 2.24 |
| Chest | 2.6 | 2.08 |
| Shoulder, stomach, pelvis | 2.0 | 1.60 |
| Upper/lower leg | 1.5 | 1.20 (and slows the target to 75%) |
| Foot | 1.2 | 0.96 |
| Arm, hand | 1.0 | 0.80 |

The boiler plate ($15, 60 points) fully absorbs chest and stomach hits while
it lasts. Each hit costs it 4 × the raw damage, so nearly every bullet or
pellet over 15 damage breaks it in one hit. A 1897 pellet (11.25) needs two.
The Sharps goes straight through.

Damage only matters where it crosses a kill breakpoint. This is the lowest
raw damage that kills in n hits, with rounding (also printed by the
generator):

| Zone | 1 hit | 2 hits | 3 hits | 4 hits |
|---|---:|---:|---:|---:|
| Head | 22.7 | 11.3 | 7.7 | 5.6 |
| Chest | 47.9 | 23.8 | 16.2 | 11.8 |
| Stomach | 62.2 | 31.0 | 21.0 | 15.4 |
| Legs | 83.0 | 41.3 | 28.0 | 20.5 |

### Dual pistols (akimbo)

Any two pistols make a dual pair: two of the same model, or two different
ones. You can carry two pistols at most. The second one costs its normal
price. The second copy of the same model keeps its 6 rounds in a separate
counter (`WP_AKIMBO`), and both guns draw on the shared 24 (48) Bullets
reserve.

- Attack fires the right gun and alt-attack fires the left. Each gun has its
  own 570 ms cooldown and needs its own button press. **Nothing limits the
  time between the two guns**: both can fire in the same frame.
- Both guns shoot with **the full accuracy of a single pistol**. The second
  gun fires as a normal shot (`FireWeapon(ent, qfalse, weapon2)`), with no
  dual penalty to spread, damage or rate.
- There is no fanning: alt-attack is the left gun.
- Reload: reload + attack reloads the right gun, reload + alt-attack the
  left. The other gun is holstered meanwhile, which takes 360 ms to put away
  and 720 ms to draw again.
- In the air both guns get the jump penalty. In 1.1 only the left one did.

Everyone starts with a Remington58 and $20 (duel: Remington58 and $20 too).
So dual Remington58s are one $15 purchase away from the start, and dual
Peacemakers cost $44 in total, about as much as a Sharps.

## Tables

Generated by [tools/weapon_stats.py](tools/weapon_stats.py).

### Stats

- **Damage**: per bullet, or pellets × damage per pellet, before the
  hit-zone factor.
- **Cone**: the largest angle from the crosshair, standing still, for team
  modes (FFA, team deathmatch, round teamplay, bank robbery) and for duel.
  Duel only lets you buy pistols, so its rifle and shotgun values are for
  comparison only.
- **Reserve**: spare ammo after buying the gun. The ammunition belt ($10)
  doubles it, shown in brackets. Guns of the same class share one reserve.
- **Shot interval**: the shortest time between two shots. Pistols need a new
  button press per shot. Fanning is alt-fire with a single pistol. The
  Remington and the sawed-off fire both barrels at once with alt-fire.
- **Reload**: from empty to full. The Peacemaker, Winchester 1866, Lightning
  and 1897 load one round per animation: the time assumes reload is held,
  which cuts the tail of every animation, and "/round" is the time each
  further round takes. The Gatling must also be set up first, which takes
  2750 ms. Loading a single shell into the Remington or the sawed-off plays a
  shorter animation, and since 2026 the reload is that much shorter too: 2870
  instead of 3255 ms, and 2170 instead of 2310 ms.

| Weapon | Price $ | Damage | Range | Spread value | Cone, team modes ° | Cone, duel ° | Magazine | Reserve (belt) | Shot interval ms | Reload ms |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| Remington58 | 15 | 23 | 600 | 300 | 0.92 | 1.68 | 6 | 24 (48) bullets | 570 (fan 266) | 3570 |
| Smith&Wesson Schofield | 18 | 30 | 600 | 350 | 1.08 | 1.96 | 6 | 24 (48) bullets | 540 (fan 266) | 3650 |
| Colt Peacemaker | 22 | 38 | 750 | 300 | 0.92 | 2.10 | 6 | 24 (48) bullets | 570 (fan 280) | 7301 full, 980/round |
| 2 × Colt Peacemaker | 44 | 38 | 750 | 300 | 0.92 | 2.10 | 2 × 6 | 24 (48) bullets | 570 each, 0 between guns | 7301 per gun + 1080 swap |
| Winchester 1866 | 25 | 44 | 1050 | 250 | 0.77 | 1.40 | 12 | 12 (24) cartridges | 880 | 10480 full, 840/round |
| Colt Lightning | 30 | 44 | 1050 | 275 | 0.85 | 1.54 | 12 | 12 (24) cartridges | 675 | 10480 full, 840/round |
| Sharps Rifle | 40 | 65 | 1500 | 100 | 0.31 | 0.56 | 1 | 12 (24) sharps ammo | 440 + reload = 2600 | 2160 |
| Remington 12 Gauge | 24 | 6 × 17 | 800 | 450 | 4.55 | 4.55 | 2 | 12 (24) shells | 585 (both barrels: alt) | 3255 |
| Sawed Off Shotgun | 27 | 14 × 15.3 | 600 | 1300 | 12.96 | 12.96 | 2 | 12 (24) shells | 455 (both barrels: alt) | 2310 |
| Winchester 1897 | 33 | 6 × 11.25 | 800 | 300 | 3.04 | 3.04 | 5 | 12 (24) shells | 746 | 4950 full, 850/round |
| Gatling Gun | 53 | 44 | 1350 | 125 | 0.38 | 0.70 | 25 | 2 (4) belts of 25 | 200 | 2720 |

Other buyable items: Bowie knife $8 (50 damage, throwable, 5 knives $17),
dynamite $10 (5 for $16), molotov $10 (5 for $14), scope $15, ammunition belt
$10, boiler plate $15, and a reserve refill of any ammo type for $5.

### Hits to kill and damage per second

At point blank, no falloff, no boiler plate. Chest TTK is the shortest time
from the first to the killing shot when every shot hits the chest. Raw
damage/s means every bullet or pellet hits, at factor 1, without reloads. For
the two-barrel shotguns that rate lasts only two shells.

| Weapon | Head | Chest | Stomach | Legs | Chest TTK ms | Raw damage/s |
|---|---:|---:|---:|---:|---:|---:|
| Remington58 | 1 | 3 | 3 | 4 | 1140 | 40 |
| Smith&Wesson Schofield | 1 | 2 | 3 | 3 | 540 | 56 |
| Colt Peacemaker | 1 | 2 | 2 | 3 | 570 | 67 |
| 2 × Colt Peacemaker | 1 | 2 | 2 | 3 | 0 | 133 |
| Winchester 1866 | 1 | 2 | 2 | 2 | 880 | 50 |
| Colt Lightning | 1 | 2 | 2 | 2 | 675 | 65 |
| Sharps Rifle | 1 | 1 | 1 | 2 | 0 | 25 |
| Remington 12 Gauge | 2 pellets | 3 pellets | 4 pellets | 5 pellets | one shot, if 3 of 6 pellets hit | 174 |
| Sawed Off Shotgun | 2 pellets | 4 pellets | 5 pellets | 6 pellets | one shot, if 4 of 14 pellets hit | 471 |
| Winchester 1897 | 2 pellets | 5 pellets | 6 pellets | 8 pellets | one shot, if 5 of 6 pellets hit | 90 |
| Gatling Gun | 1 | 2 | 2 | 2 | 200 | 220 |

### Hit chance by distance

The share of bullets, or pellets, that land inside a 28 u disc around the
crosshair, from a simulation of the cone code. A 28 u disc is about a torso:
the player box is 28 u wide. The real hit test uses the body model, so treat
these values as a comparison between guns, not as exact hit rates. All modes
except duel. Shotgun cells add the expected raw damage of one shot, after
falloff, before the hit-zone factor.

| Weapon | Stance | 250 u | 500 u | 1000 u | 1500 u | 2000 u |
|---|---|---:|---:|---:|---:|---:|
| Remington58 | still | 100% | 100% | 92% | 57% | 38% |
| Remington58 | walking | 100% | 100% | 62% | 35% | 22% |
| Remington58 | crouched | 100% | 100% | 100% | 93% | 69% |
| Smith&Wesson Schofield | still | 100% | 100% | 78% | 46% | 30% |
| Smith&Wesson Schofield | walking | 100% | 100% | 51% | 28% | 18% |
| Smith&Wesson Schofield | crouched | 100% | 100% | 100% | 80% | 57% |
| Colt Peacemaker | still | 100% | 100% | 91% | 57% | 38% |
| Colt Peacemaker | walking | 100% | 100% | 62% | 35% | 23% |
| Colt Peacemaker | crouched | 100% | 100% | 100% | 93% | 68% |
| Winchester 1866 | still | 100% | 100% | 100% | 72% | 49% |
| Winchester 1866 | walking | 100% | 100% | 78% | 45% | 30% |
| Winchester 1866 | crouched | 100% | 100% | 100% | 100% | 85% |
| Colt Lightning | still | 100% | 100% | 98% | 64% | 43% |
| Colt Lightning | walking | 100% | 100% | 70% | 40% | 26% |
| Colt Lightning | crouched | 100% | 100% | 100% | 99% | 76% |
| Sharps Rifle | still | 100% | 100% | 100% | 100% | 100% |
| Sharps Rifle | walking | 100% | 100% | 100% | 100% | 97% |
| Sharps Rifle | crouched | 100% | 100% | 100% | 100% | 100% |
| Remington 12 Gauge | any | 68% (69) | 25% (26) | 5% (4) | 2% (2) | 2% (2) |
| Sawed Off Shotgun | any | 24% (52) | 12% (26) | 6% (12) | 4% (8) | 3% (6) |
| Winchester 1897 | any | 100% (68) | 47% (32) | 16% (9) | 4% (3) | 3% (2) |
| Gatling Gun | still | 100% | 100% | 100% | 100% | 100% |
| Gatling Gun | walking | 100% | 100% | 100% | 100% | 78% |
| Gatling Gun | crouched | 100% | 100% | 100% | 100% | 100% |

Duel, standing still:

| Weapon | 250 u | 500 u | 1000 u | 1500 u | 2000 u |
|---|---:|---:|---:|---:|---:|
| Remington58 | 100% | 98% | 43% | 23% | 14% |
| Smith&Wesson Schofield | 100% | 86% | 34% | 19% | 12% |
| Colt Peacemaker | 100% | 81% | 31% | 16% | 11% |

### Fanning

Fanning is alt-fire with a single pistol: the shot goes out with 3 × the
spread (`FireWeapon()`), on top of the stance and game-mode factors, so the
cone is three times as wide. In return the pistol fires about twice as fast,
and its damage per second doubles. Each fanned shot still needs its own
press of the alt-fire button. With dual pistols there is no fanning:
alt-fire shoots the left gun.

| Pistol | Interval ms aimed / fanned | Cone, team modes ° aimed / fanned | Cone, duel ° aimed / fanned | Raw damage/s aimed / fanned |
|---|---:|---:|---:|---:|
| Remington58 | 570 / 266 | 0.92 / 2.77 | 1.68 / 5.02 | 40 / 86 |
| Smith&Wesson Schofield | 540 / 266 | 1.08 / 3.23 | 1.96 / 5.85 | 56 / 113 |
| Colt Peacemaker | 570 / 280 | 0.92 / 2.77 | 2.10 / 6.27 | 67 / 136 |

Hit share against the 28 u disc, standing still:

| Pistol | Mode | Fire | 250 u | 500 u | 750 u | 1000 u |
|---|---|---|---:|---:|---:|---:|
| Remington58 | team | aimed | 100% | 100% | 100% | 92% |
| Remington58 | team | fanned | 100% | 57% | 31% | 20% |
| Remington58 | duel | aimed | 100% | 98% | 64% | 43% |
| Remington58 | duel | fanned | 65% | 24% | 12% | 8% |
| Smith&Wesson Schofield | team | aimed | 100% | 100% | 100% | 78% |
| Smith&Wesson Schofield | team | fanned | 100% | 46% | 25% | 16% |
| Smith&Wesson Schofield | duel | aimed | 100% | 86% | 52% | 35% |
| Smith&Wesson Schofield | duel | fanned | 53% | 18% | 10% | 6% |
| Colt Peacemaker | team | aimed | 100% | 100% | 100% | 91% |
| Colt Peacemaker | team | fanned | 100% | 58% | 32% | 20% |
| Colt Peacemaker | duel | aimed | 100% | 80% | 48% | 31% |
| Colt Peacemaker | duel | fanned | 48% | 17% | 9% | 5% |

In team modes, fanning loses nothing up to about 300 u: a fanned Peacemaker
then does as much damage per second as dual Peacemakers (136 against 133),
though with 6 shots before reloading instead of 12. Past about 400 u most
fanned shots miss. In duel, where pistols are 1.8× less accurate to begin
with, fanning only pays off below about 200 u.

## Notes for rebalancing

### Why dual Peacemakers are strong

- The Peacemaker is the best pistol in every number but reload. It does 38
  damage: 2 chest or 2 stomach hits kill, where the Remington58 needs 3 and
  the Schofield 3 stomach hits. Its cone equals the Remington58's, and it
  costs only $7 more.
- A second gun doubles the damage per second (133, more than any rifle) and
  costs no accuracy. Both guns can fire in the same frame, so **two chest
  hits fired together kill at once**, like a Sharps, but with 12 rounds
  between reloads.
- In all modes except duel, pistols get the × 0.44 accuracy factor, which
  makes them nearly as accurate as the Winchester 1866 (0.92° against
  0.77°). Up to about 870 u standing, no shot can miss a 28 u torso. Pistols
  therefore have no range disadvantage at normal fighting distances.
- Up close, a single fanned Peacemaker already matches the pair's damage
  per second (see Fanning), so a dual nerf alone leaves that option as it is.
- Its weaknesses are small: a long reload (about 7.3 s per gun, during
  which the other gun is holstered) and a shared 24-round reserve.

Possible levers, from the most to the least targeted:

1. A spread penalty while dual, for example `if (ent->client->ps.weapon2)
   spread *= 1.5` in `FireWeapon()`.
2. A shared cooldown, so the second gun cannot fire within N ms of the first
   (`PM_WeaponAction()`, add to the other gun's `weaponTime`).
3. Less damage per gun while dual. Below 31 damage, the stomach takes 3 hits;
   below 23.8, the chest takes 3 as well (see the breakpoints above).
4. Peacemaker damage from 38 to about 30, the Schofield's breakpoints:
   2 chest hits, 3 stomach hits. This also changes the single Peacemaker and
   duel.
5. A higher price for the Peacemaker or for the second pistol.

### Why shotguns have little range

- The pellets do not lose damage over distance. A Remington pellet still
  does 15.6 of its 17 damage at 1600 u. All the range loss comes from the
  cone.
- The cones are wide to begin with (Remington 4.6°, 1897 3.0°, sawed-off
  13°, all including the pattern's 1.45 factor). And shotguns miss the
  × 0.44 bonus that bullet guns get outside duel. So against bullet guns
  they are 2.3× wider than the raw spread values suggest: in team modes a
  Remington cone is 5 times wider than a pistol's.
- Crouching and standing still do not tighten a shotgun's cone, so careful
  play gets no reward either.
- Result: at 500 u a Remington lands a quarter of its pellets on a torso,
  which is 26 raw damage, under one pistol bullet. At 1000 u it lands 5%.

Possible levers:

1. Apply the game-mode factor to shotguns too: pass `spread` into
   `weapon_supershotgun_fire()` and `ShotgunPattern()` in place of
   `bg_weaponlist[].spread`. A shotgun-only factor, for example × 0.8 instead
   of × 0.44, keeps them distinct from bullet guns: the Remington would go
   from 4.55° to 3.65°.
2. Apply the stance factors (crouch × 0.65, walking × 1.4) to shotguns too.
3. Lower the shotguns' `spread` in the weapons file, or `shotgunPattern`,
   which affects every shotgun at once.
4. Keep the cone and add `pellets`. This raises damage at every distance,
   point blank included.

Levers 3 and 4 are values of the weapons file, which the clients get from the
server. Levers 1 and 2 are code changes. The client draws the pellet impacts
itself in `CG_ShotgunPattern()` in
[code/cgame/cg_weapons.cpp](code/cgame/cg_weapons.cpp), from the event's seed
and the shotgun's spread, so a code change to the cone must also go there, or
the marks no longer match the hits. The client knows the game mode, but not
the shooter's stance, so a stance factor (lever 2) also has to travel with
the `EV_SHOTGUN` event.
