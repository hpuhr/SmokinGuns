# Guns

How aiming accuracy and damage work in Smokin' Guns, with every gun's
numbers, as a basis for judging rebalancing options.

The balance values (prices, damage, range, spread, pellets, magazines, fire
intervals, ammo, the duel factors, and the spread, hit-zone and boiler plate
factors) are in the weapons file,
[configs/weapons.cfg](pkg/smokinguns/sgpx_src.dpkdir/configs/weapons.cfg).
The rules that use them are in the code: spread and damage in
[code/game/g_weapon.cpp](code/game/g_weapon.cpp) and
[code/game/g_combat.cpp](code/game/g_combat.cpp), firing and reloading in
[code/game/bg_pmove.cpp](code/game/bg_pmove.cpp). Reload times are in the
weapons file too (`reloadTime`, `reloadRound`); without them they come from the
weapon animations in `bg_weaponlist[]`
([code/game/bg_misc.cpp](code/game/bg_misc.cpp)).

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
| Duel | × `duelSpread` | 1.82; the Peacemaker and Van Cleef Special 2.27 and × 0.9 damage (`duelDamage`) |
| Pistol alt-fire (fanning) | × 2 (`fanSpread`) | Single pistol only; 3 in 1.1 |
| Two pistols | × `akimboSpread` | 1.25 for the Van Cleef Special, 1 for the others |
| Sharps, scope fitted, zoomed | × 0.5 | |
| Sharps, scope fitted, not zoomed | × 2 | |
| Duel, right after the draw | + 2000 | Full until 1.5 s after the draw, down to + 667 at 4.5 s, then 0 |

All other game modes use the spread values as they are. In 1.1 the code
scaled bullet guns by 0.8 × 0.55 = 0.44 outside duel and by 0.8 in duel (the
Peacemaker by 1, with 0.9 damage). The weapons file has the first factor built
into `spread`, and its duel factors give duel the same cones as before. So
the file's spread values compare directly between bullet guns and shotguns.

Two side effects of this code matter for balance, and a third one is fixed:

- **Shotguns skip every modifier above.** `weapon_supershotgun_fire()` reads
  the weapon's spread value directly. Movement and crouching have no effect,
  and neither does duel.
- **The ×5 jump penalty almost never reached a shot in 1.1.** It needed
  `weaponstate == WEAPON_JUMPING`, but `PM_WeaponAction()` sets the state to
  `WEAPON_FIRING` in the same frame as the shot, before `g_active.cpp`
  computes the movement state. The one exception was the left gun of a dual
  pair, because it changes only `weapon2state`. Now every shot fired in the
  air gets the penalty, from either gun. Shotguns still skip it.

### Distance: damage falls off past `range`

`range` is the distance up to which a bullet does full damage. Beyond it,
`Modify_BulletDamage()` subtracts damage:

- `falloff 1`, the default (`AdvancedLinearDamageReduction`): linear, −33%
  of the damage at 2 × range and −50% from 10 × range on (keys
  `falloffMidRange`, `falloffMidLoss`, `falloffMinimum`). These were the
  cvars `g_bulletDamageMode` and `g_bulletDamageALDR*` in 1.1.
- `falloff 0`, the 1.1 default (`LegacyDamageReduction`):
  **−2·√(distance / range) HP**. A Peacemaker bullet (38) at 2 × range still
  does 35.2, and at 4 × range 34. The reduction starts with a step: just past
  `range` it is already 2 HP (2·√1). `weapons-11.cfg` uses it.

Shotgun pellets average the reduced and the full damage, so they lose only
half of that.

### There is no maximum range

Bullets and pellets are traced 131 072 u (8192 × 16) from the muzzle, far
longer than any map, and they hit whatever they meet on the way. The
`range` field is used for nothing but the reduction above. With `falloff 1`
damage never drops below 50% (`falloffMinimum`), a pellet below 75%. With
`falloff 0` it reaches 0 only at range × (damage / 2)², past the end of the
trace for nearly every gun.

| Weapon | Range | Damage | At 1000 u | At 2000 u | At 5000 u | Reaches 0 at |
|---|---:|---:|---:|---:|---:|---:|
| Remington58 | 600 | 23 | 17.9 | 14.8 | 12.3 | never |
| Smith&Wesson Schofield | 600 | 30 | 23.4 | 19.2 | 16.1 | never |
| Colt Peacemaker | 750 | 38 | 33.8 | 24.9 | 21.7 | never |
| Van Cleef Special | 1000 | 40 | 40.0 | 26.8 | 24.2 | never |
| Winchester 1866 | 1050 | 44 | 44.0 | 30.9 | 26.9 | never |
| Colt Lightning | 1050 | 44 | 44.0 | 30.9 | 26.9 | never |
| Spencer Carbine | 1250 | 57 | 57.0 | 45.7 | 35.8 | never |
| Sharps Rifle | 1500 | 65 | 65.0 | 57.9 | 41.7 | never |
| Remington 12 Gauge pellet | 350 | 13.6 | 11.2 | 10.8 | 10.2 | never |
| Sawed Off Shotgun pellet | 600 | 13.5 | 12.0 | 11.1 | 10.4 | never |
| Winchester 1897 pellet | 350 | 9.15 | 7.6 | 7.3 | 6.9 | never |
| Gatling Gun | 1350 | 44 | 44.0 | 37.0 | 27.9 | never |

Damage after the reduction (`falloff 1`), before the hit-zone factor.
Shotguns are per pellet.

So **a weapon's effective range comes mostly from its cone**, and from
`range` only as far as the falloff takes away. What limits distance in play
is the cone (see the hit-chance tables) and walls, which cut the damage of a
shot through them.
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
it lasts. Each hit costs it 4 × the raw damage, so every bullet over 15
damage breaks it in one hit. Shotgun pellets (9.15 to 13.6) need two.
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
- Both guns shoot with **the full accuracy of a single pistol**, except two
  Van Cleef Specials: their stocks can't both be on the shoulder, so their
  cone is 1.25 × as wide (`akimboSpread`). The second gun fires as a normal
  shot (`FireWeapon(ent, qfalse, weapon2)`), with no other dual penalty to
  spread, damage or rate.
- There is no fanning: alt-attack is the left gun.
- Reload: reload + attack reloads the right gun, reload + alt-attack the
  left. The other gun is holstered meanwhile, which takes 360 ms to put away
  and 720 ms to draw again.
- In the air both guns get the jump penalty. In 1.1 only the left one did.

Everyone starts with a Remington58 and $20 (duel: Remington58 and $20 too).
So dual Remington58s are one $15 purchase away from the start, dual
Peacemakers cost $44 in total, about as much as a Sharps, and dual Van Cleef
Specials $60, the dearest loadout.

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
- **Reload**: from empty to full. The Peacemaker, Van Cleef Special,
  Winchester 1866, Lightning and 1897 load one round per step: the time
  assumes reload is held, which cuts the tail of every step, and "/round" is
  the time each further round takes. The Spencer takes
  3800 ms for one round, opening and closing its butt tube included, and always
  loads all missing rounds; they are in the magazine only at the end. The Gatling must also be set up first, which takes
  2750 ms. Loading a single shell into the Remington or the sawed-off is
  shorter (`reloadRound`): 2870 instead of 3255 ms, and 2170 instead of
  2310 ms.

| Weapon | Price $ | Damage | Range | Spread value | Cone, team modes ° | Cone, duel ° | Magazine | Reserve (belt) | Shot interval ms | Reload ms |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| Remington58 | 15 | 23 | 600 | 132 | 0.92 | 1.68 | 6 | 24 (48) bullets | 570 (fan 266) | 3570 |
| Smith&Wesson Schofield | 18 | 30 | 600 | 154 | 1.08 | 1.96 | 6 | 24 (48) bullets | 540 (fan 266) | 3650 |
| Colt Peacemaker | 22 | 38 | 750 | 150 | 1.05 | 2.10 | 6 | 24 (48) bullets | 570 (fan 280) | 7301 full, 980/round |
| 2 × Colt Peacemaker | 44 | 38 | 750 | 150 | 1.05 | 2.10 | 2 × 6 | 24 (48) bullets | 570 each, 0 between guns | 7301 per gun + 1080 swap |
| Van Cleef Special | 30 | 40 | 1000 | 100 | 0.70 | 1.59 | 6 | 24 (48) bullets | 570 (fan 280) | 7301 full, 980/round |
| 2 × Van Cleef Special | 60 | 40 | 1000 | 100 | 0.87 | 1.99 | 2 × 6 | 24 (48) bullets | 570 each, 0 between guns | 7301 per gun + 1080 swap |
| Winchester 1866 | 25 | 44 | 1050 | 110 | 0.77 | 1.40 | 12 | 12 (24) cartridges | 880 | 10480 full, 840/round |
| Colt Lightning | 30 | 44 | 1050 | 121 | 0.85 | 1.54 | 12 | 12 (24) cartridges | 675 | 10480 full, 840/round |
| Spencer Carbine | 35 | 57 | 1250 | 90 | 0.63 | 1.14 | 7 | 12 (24) cartridges | 900 | 7400 full, 600/round |
| Sharps Rifle | 40 | 65 | 1500 | 44 | 0.31 | 0.56 | 1 | 12 (24) sharps ammo | 440 + reload = 2600 | 2160 |
| Remington 12 Gauge | 24 | 6 × 13.6 | 350 | 350 | 3.54 | 3.54 | 2 | 12 (24) shells | 585 (both barrels: alt) | 3255 |
| Sawed Off Shotgun | 27 | 14 × 13.5 | 600 | 1300 | 12.96 | 12.96 | 2 | 12 (24) shells | 455 (both barrels: alt) | 2310 |
| Winchester 1897 | 33 | 6 × 9.15 | 350 | 270 | 2.74 | 2.74 | 5 | 12 (24) shells | 746 | 4950 full, 850/round |
| Gatling Gun | 53 | 44 | 1350 | 55 | 0.38 | 0.70 | 25 | 2 (4) belts of 25 | 200 | 2720 |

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
| Van Cleef Special | 1 | 2 | 2 | 3 | 570 | 70 |
| 2 × Van Cleef Special | 1 | 2 | 2 | 3 | 0 | 140 |
| Winchester 1866 | 1 | 2 | 2 | 2 | 880 | 50 |
| Colt Lightning | 1 | 2 | 2 | 2 | 675 | 65 |
| Spencer Carbine | 1 | 1 | 2 | 2 | 0 | 63 |
| Sharps Rifle | 1 | 1 | 1 | 2 | 0 | 25 |
| Remington 12 Gauge | 2 pellets | 4 pellets | 5 pellets | 7 pellets | one shot, if 4 of 6 pellets hit | 139 |
| Sawed Off Shotgun | 2 pellets | 4 pellets | 5 pellets | 7 pellets | one shot, if 4 of 14 pellets hit | 415 |
| Winchester 1897 | 3 pellets | 6 pellets | 7 pellets | 10 pellets | one shot, if 6 of 6 pellets hit | 74 |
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
| Colt Peacemaker | still | 100% | 100% | 81% | 47% | 31% |
| Colt Peacemaker | walking | 100% | 100% | 52% | 29% | 19% |
| Colt Peacemaker | crouched | 100% | 100% | 100% | 83% | 58% |
| Van Cleef Special | still | 100% | 100% | 100% | 80% | 56% |
| Van Cleef Special | walking | 100% | 100% | 87% | 52% | 35% |
| Van Cleef Special | crouched | 100% | 100% | 100% | 100% | 93% |
| Winchester 1866 | still | 100% | 100% | 100% | 72% | 49% |
| Winchester 1866 | walking | 100% | 100% | 78% | 46% | 30% |
| Winchester 1866 | crouched | 100% | 100% | 100% | 100% | 85% |
| Colt Lightning | still | 100% | 100% | 98% | 64% | 43% |
| Colt Lightning | walking | 100% | 100% | 70% | 41% | 26% |
| Colt Lightning | crouched | 100% | 100% | 100% | 99% | 76% |
| Spencer Carbine | still | 100% | 100% | 100% | 90% | 64% |
| Spencer Carbine | walking | 100% | 100% | 95% | 60% | 40% |
| Spencer Carbine | crouched | 100% | 100% | 100% | 100% | 99% |
| Sharps Rifle | still | 100% | 100% | 100% | 100% | 100% |
| Sharps Rifle | walking | 100% | 100% | 100% | 100% | 97% |
| Sharps Rifle | crouched | 100% | 100% | 100% | 100% | 100% |
| Remington 12 Gauge | any | 90% (74) | 38% (28) | 10% (7) | 3% (2) | 2% (1) |
| Sawed Off Shotgun | any | 24% (45) | 12% (22) | 6% (10) | 4% (6) | 3% (5) |
| Winchester 1897 | any | 100% (55) | 54% (28) | 18% (8) | 7% (3) | 3% (1) |
| Gatling Gun | still | 100% | 100% | 100% | 100% | 100% |
| Gatling Gun | walking | 100% | 100% | 100% | 100% | 78% |
| Gatling Gun | crouched | 100% | 100% | 100% | 100% | 100% |

Duel, standing still:

| Weapon | 250 u | 500 u | 1000 u | 1500 u | 2000 u |
|---|---:|---:|---:|---:|---:|
| Remington58 | 100% | 98% | 44% | 23% | 15% |
| Smith&Wesson Schofield | 100% | 86% | 34% | 19% | 12% |
| Colt Peacemaker | 100% | 80% | 31% | 17% | 10% |
| Van Cleef Special | 100% | 100% | 47% | 26% | 16% |

### Fanning

Fanning is alt-fire with a single pistol: the shot goes out with 2 × the
spread (`fanSpread`; 3 in 1.1), on top of the stance and duel factors, so the
cone is twice as wide. In return the pistol fires about twice as fast,
and its damage per second doubles. Each fanned shot still needs its own
press of the alt-fire button. With dual pistols there is no fanning:
alt-fire shoots the left gun.

| Pistol | Interval ms aimed / fanned | Cone, team modes ° aimed / fanned | Cone, duel ° aimed / fanned | Raw damage/s aimed / fanned |
|---|---:|---:|---:|---:|
| Remington58 | 570 / 266 | 0.92 / 1.85 | 1.68 / 3.35 | 40 / 86 |
| Smith&Wesson Schofield | 540 / 266 | 1.08 / 2.15 | 1.96 / 3.91 | 56 / 113 |
| Colt Peacemaker | 570 / 280 | 1.05 / 2.10 | 2.10 / 4.19 | 67 / 136 |
| Van Cleef Special | 570 / 280 | 0.70 / 1.40 | 1.59 / 3.18 | 70 / 143 |

Hit share against the 28 u disc, standing still:

| Pistol | Mode | Fire | 250 u | 500 u | 750 u | 1000 u |
|---|---|---|---:|---:|---:|---:|
| Remington58 | team | aimed | 100% | 100% | 100% | 92% |
| Remington58 | team | fanned | 100% | 91% | 57% | 37% |
| Remington58 | duel | aimed | 100% | 98% | 64% | 43% |
| Remington58 | duel | fanned | 98% | 43% | 23% | 15% |
| Smith&Wesson Schofield | team | aimed | 100% | 100% | 100% | 78% |
| Smith&Wesson Schofield | team | fanned | 100% | 78% | 46% | 30% |
| Smith&Wesson Schofield | duel | aimed | 100% | 86% | 52% | 35% |
| Smith&Wesson Schofield | duel | fanned | 87% | 34% | 19% | 12% |
| Colt Peacemaker | team | aimed | 100% | 100% | 100% | 80% |
| Colt Peacemaker | team | fanned | 100% | 81% | 48% | 31% |
| Colt Peacemaker | duel | aimed | 100% | 80% | 48% | 31% |
| Colt Peacemaker | duel | fanned | 80% | 31% | 17% | 10% |
| Van Cleef Special | team | aimed | 100% | 100% | 100% | 100% |
| Van Cleef Special | team | fanned | 100% | 100% | 80% | 56% |
| Van Cleef Special | duel | aimed | 100% | 100% | 69% | 47% |
| Van Cleef Special | duel | fanned | 100% | 47% | 26% | 16% |

In team modes, fanning loses nothing up to about 400 u: a fanned Peacemaker
then does as much damage per second as dual Peacemakers (136 against 133),
though with 6 shots before reloading instead of 12. Past about 750 u most
fanned shots miss. In duel, where pistols are about 2× less accurate to begin
with, fanning only pays off below about 300 u.

## Balance in bot matches

How the guns do against each other, measured with bots
([tests/server/balance-matrix.sh](tests/server/balance-matrix.sh)): every bot
spawns with one random loadout (`g_balanceTest 1`), and each kill is logged
with both loadouts and the distance. A round plays 4, 6 and 8 bots at skills
2, 4 and 5 on every deathmatch map, the four most open maps three times, and
gives about 100 000 kills. These numbers are for the weapons file as it is,
with the bots of December 2026 (round m), except that the Spencer still
reloaded in 4.2 s whatever was missing; at today's 7.4 s for a full magazine it
should do worse than the table says.

**Target:** in a fight of two loadouts, the dearer one should win 50%, plus 10
points for each doubling of price, at most 70%: $30 against $15 should win
60%. The table gives each loadout's win share minus its target, averaged over
all its opponents and weighted by the number of fights, over all distances.
\+ wins more often than its price says, − less often. About ±1 point is
chance.

| Loadout | Price $ | Points |
|---|---:|---:|
| Sawed Off Shotgun | 27 | −6 |
| 2 × Van Cleef Special | 60 | −6 |
| Winchester 1897 | 33 | −3 |
| 2 × Colt Peacemaker | 44 | −3 |
| Van Cleef Special, aimed / fanned | 30 | −2 / −2 |
| Remington 12 Gauge | 24 | −2 |
| 2 × Remington58 | 30 | −1 |
| Colt Peacemaker, aimed / fanned | 22 | −1 / 0 |
| Sharps Rifle | 40 | −1 |
| Remington58, aimed / fanned | 15 | 0 / +1 |
| 2 × Smith&Wesson Schofield | 36 | +1 |
| Smith&Wesson Schofield, aimed / fanned | 18 | +5 / +5 |
| Winchester 1866 | 25 | +5 |
| Spencer Carbine | 35 | +5 |
| Colt Lightning | 30 | +6 |

So every loadout is within 6 points of its price. On average a pairing misses
its target by 4.7 points. The largest misses are the rifles against the
shotguns: Winchester 1897 against Winchester 1866 37% (target 54%), against
the Lightning 36% (51%), Spencer against the sawed-off 67% (54%).

What to keep in mind when reading such numbers:

- **The distance of a fight is where it ended.** A shotgun kills only up
  close, and a pistol often kills a shotgun player on the way in. Split by
  distance, shotguns therefore look much too strong under 12 m and pistols
  too strong at 12 to 40 m, while over all distances they are about even:
  2 × Van Cleef Special against the Remington wins 30% under 12 m, 59% at 12
  to 40 m, and 51% in all.
- **The map mix weighs the distances.** On the deathmatch maps 25% of the
  kills are under 12 m, 67% at 12 to 40 m and 8% beyond. Maps with more close
  fighting would favour the shotguns.
- **Small value changes hardly show.** 15% less pellet damage for all
  shotguns (round j) moved them a few points. 10% more sawed-off pellet damage
  (12.3 to 13.5) and `akimboSpread` 1.5 to 1.25 for two Van Cleef Specials
  (round m) moved them about 1 point and 0.
- **The bots matter as much as the guns.** Bots that closed in when they
  meant to back off, held fire for a second after every new enemy, or fired
  shotguns from 30 m changed the results more than most value changes did.
  `bot_decisionlog 1` logs what bots decide, and
  [tools/bot_decisions.py](tools/bot_decisions.py) summarises it.

## Code levers

Most balance values are in the weapons file. These are not:

- **Dual pistols:** both guns can fire in the same frame, so two chest hits
  fired together kill at once. A shared cooldown (`PM_WeaponAction()`, add to
  the other gun's `weaponTime`) would limit that. A spread penalty for all
  pairs is `akimboSpread` in the file.
- **Shotgun stance:** crouching and standing still don't tighten a shotgun's
  cone, and moving doesn't widen it. Applying the stance factors to shotguns
  is a code change. The client draws the pellet impacts itself in
  `CG_ShotgunPattern()` in [code/cgame/cg_weapons.cpp](code/cgame/cg_weapons.cpp),
  from the event's seed and the shotgun's spread, so a change to the cone must
  also go there, or the marks no longer match the hits. The client does not
  know the shooter's stance, so a stance factor also has to travel with the
  `EV_SHOTGUN` event. Changing `spread`, `shotgunPattern` or `pellets` in the
  file needs none of this: the clients get the values from the server.
