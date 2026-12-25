/*
===========================================================================
Copyright (C) 2026 Smokin' Guns

This file is part of Smokin' Guns.

Smokin' Guns is free software; you can redistribute it and/or
modify it under the terms of the GNU General Public License as
published by the Free Software Foundation; either version 2 of the License,
or (at your option) any later version.

Smokin' Guns is distributed in the hope that it will be
useful, but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with Smokin' Guns; if not, write to the Free Software
Foundation, Inc., 51 Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
===========================================================================
*/
//
// bg_weaponcfg.cpp -- the weapons file: balance values that can change without a recompile
//
// The server reads configs/weapons.cfg from the game package, then the file that g_weaponConfig
// names in its home folder, which only needs the values it changes. It applies the result to
// bg_weaponlist, bg_itemlist and bg_balance and sends it to the clients in the config strings
// CS_WEAPONCONFIG.., one section each. The client applies those, never a file of its own, so
// both sides predict the same fire rates and ammo.
//
// Syntax: sections of "key value" pairs, // and /* */ comments.
//   global { walkSpread 1.4 ... }
//   weapon peacemaker { price 22 damage 38 ... }
//   ammo bullets { price 5 pickup 12 reserve 24 }

#include "engine/qcommon/q_shared.h"
#include "bg_public.h"

bgBalance_t bg_balance = {
	1.4f,	// walkSpread
	0.65f,	// crouchSpread
	5.0f,	// jumpSpread
	3.0f,	// fanSpread
	0.5f,	// scopeSpread
	2.0f,	// scopeUnzoomedSpread
	1.45f,	// shotgunPattern
	BOILER_PLATE,	// plate
	4.0f,	// plateWear
	5.5f,	// headDamage
	2.8f,	// neckDamage
	2.0f,	// shoulderDamage
	1.0f,	// armDamage
	2.6f,	// chestDamage
	2.0f,	// stomachDamage
	2.0f,	// pelvisDamage
	1.5f,	// legDamage
	1.2f,	// footDamage
	0.8f,	// zoneScale
	0.75f,	// legHitSpeed
	0,	// falloff
	2.0f,	// falloffMidRange
	0.66f,	// falloffMidLoss
	0.5f,	// falloffMinimum
};

namespace {

// keys a weapon section accepts
enum : unsigned {
	K_DAMAGE   = 1 << 0,
	K_GUN      = 1 << 1,	// range, spread
	K_PELLETS  = 1 << 2,
	K_MAGAZINE = 1 << 3,
	K_ALT      = 1 << 4,	// altInterval
	K_DUEL     = 1 << 5,	// duelSpread, duelDamage; shotguns ignore all spread factors
	K_AKIMBO   = 1 << 6,	// akimboSpread
	K_ROUNDS   = 1 << 7,	// reloadRound: loaded round by round, or a double-barrel
};

struct WeaponSection {
	weapon_t	weapon;
	const char	*name;
	unsigned	keys;
};

const WeaponSection weaponSections[] = {
	{ WP_KNIFE,           "knife",        K_DAMAGE | K_ALT },
	{ WP_REM58,           "remington58",  K_DAMAGE | K_GUN | K_DUEL | K_MAGAZINE | K_ALT },
	{ WP_SCHOFIELD,       "schofield",    K_DAMAGE | K_GUN | K_DUEL | K_MAGAZINE | K_ALT },
	{ WP_PEACEMAKER,      "peacemaker",   K_DAMAGE | K_GUN | K_DUEL | K_MAGAZINE | K_ALT | K_ROUNDS },
	{ WP_VANCLEEF,        "vancleef",     K_DAMAGE | K_GUN | K_DUEL | K_AKIMBO | K_MAGAZINE | K_ALT | K_ROUNDS },
	{ WP_WINCHESTER66,    "winchester66", K_DAMAGE | K_GUN | K_DUEL | K_MAGAZINE | K_ROUNDS },
	{ WP_LIGHTNING,       "lightning",    K_DAMAGE | K_GUN | K_DUEL | K_MAGAZINE | K_ROUNDS },
	{ WP_SPENCER,         "spencer",      K_DAMAGE | K_GUN | K_DUEL | K_MAGAZINE | K_ROUNDS },
	{ WP_SHARPS,          "sharps",       K_DAMAGE | K_GUN | K_DUEL | K_MAGAZINE },
	{ WP_REMINGTON_GAUGE, "remington12",  K_DAMAGE | K_GUN | K_PELLETS | K_MAGAZINE | K_ALT | K_ROUNDS },
	{ WP_SAWEDOFF,        "sawedoff",     K_DAMAGE | K_GUN | K_PELLETS | K_MAGAZINE | K_ALT | K_ROUNDS },
	{ WP_WINCH97,         "winchester97", K_DAMAGE | K_GUN | K_PELLETS | K_MAGAZINE | K_ROUNDS },
	{ WP_GATLING,         "gatling",      K_DAMAGE | K_GUN | K_DUEL | K_MAGAZINE },
	{ WP_DYNAMITE,        "dynamite",     0 },
	{ WP_MOLOTOV,         "molotov",      0 },
};

// An ammo section sets the item with this giTag. Its reserve is the maxAmmo of every weapon
// that uses the ammo; the file value is kept in the first of them.
struct AmmoSection {
	weapon_t	tag;
	const char	*name;
	weapon_t	reserveOf;
};

const AmmoSection ammoSections[] = {
	{ WP_BULLETS_CLIP, "bullets",    WP_REM58 },
	{ WP_CART_CLIP,    "cartridges", WP_WINCHESTER66 },
	{ WP_SHARPS_CLIP,  "sharps",     WP_SHARPS },
	{ WP_SHELLS_CLIP,  "shells",     WP_REMINGTON_GAUGE },
	{ WP_GATLING_CLIP, "gatling",    WP_GATLING },
	{ WP_KNIFE,        "knives",     WP_KNIFE },
	{ WP_DYNAMITE,     "dynamite",   WP_DYNAMITE },
	{ WP_MOLOTOV,      "molotov",    WP_MOLOTOV },
};

struct Value {
	const char	*key;
	int		*i;
	float	*f;
};

struct Section {
	const char	*type;
	const char	*name;
	std::vector<Value> values;
};

gitem_t *FindItem( itemType_t type, int tag ) {
	for ( gitem_t *it = bg_itemlist + 1; it->classname; it++ ) {
		if ( it->giType == type && it->giTag == tag ) {
			return it;
		}
	}
	return nullptr;
}

gitem_t *ArmorItem() {
	for ( gitem_t *it = bg_itemlist + 1; it->classname; it++ ) {
		if ( it->giType == IT_ARMOR ) {
			return it;
		}
	}
	return nullptr;
}

// Every value of the file, in file order, pointing into the live tables
std::vector<Section> Sections() {
	std::vector<Section> sections;
	bgBalance_t &b = bg_balance;

	sections.push_back( { "global", nullptr, {
		{ "walkSpread", nullptr, &b.walkSpread },
		{ "crouchSpread", nullptr, &b.crouchSpread },
		{ "jumpSpread", nullptr, &b.jumpSpread },
		{ "fanSpread", nullptr, &b.fanSpread },
		{ "scopeSpread", nullptr, &b.scopeSpread },
		{ "scopeUnzoomedSpread", nullptr, &b.scopeUnzoomedSpread },
		{ "shotgunPattern", nullptr, &b.shotgunPattern },
		{ "plate", &b.plate, nullptr },
		{ "plateWear", nullptr, &b.plateWear },
		{ "headDamage", nullptr, &b.headDamage },
		{ "neckDamage", nullptr, &b.neckDamage },
		{ "shoulderDamage", nullptr, &b.shoulderDamage },
		{ "armDamage", nullptr, &b.armDamage },
		{ "chestDamage", nullptr, &b.chestDamage },
		{ "stomachDamage", nullptr, &b.stomachDamage },
		{ "pelvisDamage", nullptr, &b.pelvisDamage },
		{ "legDamage", nullptr, &b.legDamage },
		{ "footDamage", nullptr, &b.footDamage },
		{ "zoneScale", nullptr, &b.zoneScale },
		{ "legHitSpeed", nullptr, &b.legHitSpeed },
		{ "falloff", &b.falloff, nullptr },
		{ "falloffMidRange", nullptr, &b.falloffMidRange },
		{ "falloffMidLoss", nullptr, &b.falloffMidLoss },
		{ "falloffMinimum", nullptr, &b.falloffMinimum },
	} } );

	for ( const WeaponSection &ws : weaponSections ) {
		wpinfo_t &w = bg_weaponlist[ws.weapon];
		Section s = { "weapon", ws.name, {} };
		gitem_t *item = FindItem( IT_WEAPON, ws.weapon );
		if ( item ) {
			s.values.push_back( { "price", &item->prize, nullptr } );
		}
		if ( ws.keys & K_DAMAGE ) {
			s.values.push_back( { "damage", nullptr, &w.damage } );
		}
		if ( ws.keys & K_GUN ) {
			s.values.push_back( { "range", &w.range, nullptr } );
			s.values.push_back( { "spread", nullptr, &w.spread } );
		}
		if ( ws.keys & K_DUEL ) {
			s.values.push_back( { "duelSpread", nullptr, &w.duelSpread } );
			s.values.push_back( { "duelDamage", nullptr, &w.duelDamage } );
		}
		if ( ws.keys & K_AKIMBO ) {
			s.values.push_back( { "akimboSpread", nullptr, &w.akimboSpread } );
		}
		if ( ws.keys & K_PELLETS ) {
			s.values.push_back( { "pellets", &w.count, nullptr } );
		}
		if ( ws.keys & K_MAGAZINE ) {
			s.values.push_back( { "magazine", &w.clipAmmo, nullptr } );
			s.values.push_back( { "reloadTime", &w.reloadTime, nullptr } );
		}
		if ( ws.keys & K_ROUNDS ) {
			s.values.push_back( { "reloadRound", &w.reloadRound, nullptr } );
		}
		s.values.push_back( { "fireInterval", &w.fireInterval, nullptr } );
		if ( ws.keys & K_ALT ) {
			s.values.push_back( { "altInterval", &w.altInterval, nullptr } );
		}
		sections.push_back( s );
	}

	for ( const AmmoSection &as : ammoSections ) {
		Section s = { "ammo", as.name, {} };
		gitem_t *item = FindItem( IT_AMMO, as.tag );
		if ( item ) {
			s.values.push_back( { "price", &item->prize, nullptr } );
			s.values.push_back( { "pickup", &item->quantity, nullptr } );
		}
		s.values.push_back( { "reserve", &bg_weaponlist[as.reserveOf].maxAmmo, nullptr } );
		sections.push_back( s );
	}

	return sections;
}

// Copy the values that are kept in one place to the places that read them
void Sync() {
	for ( const AmmoSection &as : ammoSections ) {
		int reserve = bg_weaponlist[as.reserveOf].maxAmmo;
		for ( int w = WP_NONE + 1; w < WP_NUM_WEAPONS; w++ ) {
			if ( bg_weaponlist[w].clip && bg_weaponlist[w].clip == as.tag ) {
				bg_weaponlist[w].maxAmmo = reserve;
			}
		}
	}

	// a weapon comes with a full magazine
	for ( const WeaponSection &ws : weaponSections ) {
		gitem_t *item = FindItem( IT_WEAPON, ws.weapon );
		if ( item && bg_weaponlist[ws.weapon].clip ) {
			item->quantity = bg_weaponlist[ws.weapon].clipAmmo;
		}
	}

	gitem_t *plate = ArmorItem();
	if ( plate ) {
		plate->quantity = bg_balance.plate;
	}
}

int AnimLength( const animation_t &a ) {
	// as PM_AnimLength
	int length = ( a.numFrames - 1 ) * a.frameLerp + a.initialLerp;
	if ( a.flipflop ) {
		length = length * 2 - a.initialLerp;
	}
	return length;
}

bool initialized;
std::vector<double> builtin;	// the values compiled in, in Sections() order

std::string FormatFloat( float f ) {
	// the shortest text that reads back as the same float
	char buf[32];
	for ( int digits = 6; digits <= 9; digits++ ) {
		Com_sprintf( buf, sizeof( buf ), "%.*g", digits, f );
		if ( strtof( buf, nullptr ) == f ) {
			break;
		}
	}
	return buf;
}

} // namespace

/*
================
BG_WeaponConfigName

The section name of a weapon in the weapons file, or nullptr
================
*/
const char *BG_WeaponConfigName( int weapon ) {
	for ( const WeaponSection &ws : weaponSections ) {
		if ( ws.weapon == weapon ) {
			return ws.name;
		}
	}
	return nullptr;
}

/*
================
BG_InitWeaponConfig

Remembers the compiled-in values, once
================
*/
void BG_InitWeaponConfig( void ) {
	if ( initialized ) {
		return;
	}
	initialized = true;

	for ( int w = WP_NONE + 1; w < WP_NUM_WEAPONS; w++ ) {
		wpinfo_t &wp = bg_weaponlist[w];
		// as PM_WeaponAction did before the weapons file
		wp.fireInterval = AnimLength( wp.animations[WP_ANIM_FIRE] ) + wp.addTime;
		if ( !wp.fireInterval ) {
			wp.fireInterval = 800;
		}
		wp.altInterval = AnimLength( wp.animations[WP_ANIM_ALT_FIRE] );
		// as PM_ReloadStart did before the weapons file
		wp.reloadTime = AnimLength( wp.animations[WP_ANIM_RELOAD] );
		wp.reloadRound = AnimLength( wp.animations[WP_ANIM_SPECIAL2] );
		if ( w == WP_SPENCER ) {
			wp.reloadTime += AnimLength( wp.animations[WP_ANIM_SPECIAL] );	// closing the tube
		}
	}

	// 1.1 scaled the spread of bullet guns by 0.8 * 0.55 in every mode but duel, and by 0.8 in
	// duel, except the Peacemaker: full spread and 0.9 damage. The built-in spread has the first
	// factor applied; these give duel the same values as before.
	for ( int w = WP_NONE; w < WP_NUM_WEAPONS; w++ ) {
		bg_weaponlist[w].duelSpread = 1.0f;
		bg_weaponlist[w].duelDamage = 1.0f;
		bg_weaponlist[w].akimboSpread = 1.0f;
	}
	for ( const WeaponSection &ws : weaponSections ) {
		if ( ws.keys & K_DUEL ) {
			bg_weaponlist[ws.weapon].duelSpread = 1.8181818f;	// 0.8 / ( 0.8 * 0.55 ) = 20 / 11
		}
	}
	bg_weaponlist[WP_PEACEMAKER].duelSpread = 2.2727273f;	// 1 / ( 0.8 * 0.55 ) = 25 / 11
	bg_weaponlist[WP_PEACEMAKER].duelDamage = 0.9f;
	// the Van Cleef Special: as the Peacemaker in duel; with two, neither is on the shoulder
	bg_weaponlist[WP_VANCLEEF].duelSpread = 2.2727273f;
	bg_weaponlist[WP_VANCLEEF].duelDamage = 0.9f;
	bg_weaponlist[WP_VANCLEEF].akimboSpread = 1.5f;

	for ( const Section &s : Sections() ) {
		for ( const Value &v : s.values ) {
			builtin.push_back( v.i ? *v.i : *v.f );
		}
	}
}

/*
================
BG_RestoreWeaponConfig

Goes back to the compiled-in values
================
*/
void BG_RestoreWeaponConfig( void ) {
	BG_InitWeaponConfig();

	size_t n = 0;
	for ( const Section &s : Sections() ) {
		for ( const Value &v : s.values ) {
			if ( v.i ) {
				*v.i = (int)builtin[n];
			} else {
				*v.f = (float)builtin[n];
			}
			n++;
		}
	}
	Sync();
}

/*
================
BG_ParseWeaponConfig

Applies the sections of text on top of the current values. Warns about anything it does not
understand, naming source, and returns qfalse then.
================
*/
qboolean BG_ParseWeaponConfig( const char *text, const char *source ) {
	BG_InitWeaponConfig();

	std::vector<Section> sections = Sections();
	const char *p = text;
	bool ok = true;

	while ( true ) {
		std::string type = COM_ParseExt( &p, true );
		if ( type.empty() ) {
			break;
		}

		std::string name;
		if ( Q_stricmp( type.c_str(), "global" ) ) {
			name = COM_ParseExt( &p, true );
		}

		Section *section = nullptr;
		for ( Section &s : sections ) {
			if ( !Q_stricmp( s.type, type.c_str() ) &&
				( s.name ? !Q_stricmp( s.name, name.c_str() ) : name.empty() ) ) {
				section = &s;
			}
		}
		if ( !section ) {
			Log::Warn( "%s: unknown section \"%s %s\"", source, type, name );
			ok = false;
		}

		if ( strcmp( COM_ParseExt( &p, true ), "{" ) ) {
			Log::Warn( "%s: missing { after \"%s %s\"", source, type, name );
			return qfalse;
		}

		while ( true ) {
			std::string key = COM_ParseExt( &p, true );
			if ( key == "}" ) {
				break;
			}
			if ( key.empty() ) {
				Log::Warn( "%s: missing } in \"%s %s\"", source, type, name );
				return qfalse;
			}
			std::string value = COM_ParseExt( &p, false );

			if ( !section ) {
				continue;
			}
			Value *v = nullptr;
			for ( Value &candidate : section->values ) {
				if ( !Q_stricmp( candidate.key, key.c_str() ) ) {
					v = &candidate;
				}
			}
			if ( !v ) {
				Log::Warn( "%s: \"%s %s\" has no key \"%s\"", source, type, name, key );
				ok = false;
				continue;
			}

			char *end;
			const char *start = value.c_str();
			if ( v->i ) {
				long n = strtol( start, &end, 10 );
				if ( end == start || *end ) {
					Log::Warn( "%s: %s of \"%s %s\" must be a whole number, not \"%s\"",
						source, key, type, name, value );
					ok = false;
					continue;
				}
				*v->i = (int)n;
			} else {
				float f = strtof( start, &end );
				if ( end == start || *end ) {
					Log::Warn( "%s: %s of \"%s %s\" must be a number, not \"%s\"",
						source, key, type, name, value );
					ok = false;
					continue;
				}
				*v->f = f;
			}
		}
	}

	Sync();
	return ok ? qtrue : qfalse;
}

/*
================
BG_WriteWeaponConfig

The current values, one section per string, in the syntax BG_ParseWeaponConfig reads
================
*/
std::vector<std::string> BG_WriteWeaponConfig( void ) {
	BG_InitWeaponConfig();

	std::vector<std::string> out;
	for ( const Section &s : Sections() ) {
		std::string text = s.type;
		if ( s.name ) {
			text += ' ';
			text += s.name;
		}
		text += " {";
		for ( const Value &v : s.values ) {
			text += ' ';
			text += v.key;
			text += ' ';
			text += v.i ? std::to_string( *v.i ) : FormatFloat( *v.f );
		}
		text += " }";
		out.push_back( text );
	}
	return out;
}

/*
================
BG_PrettyWeaponConfig

A section of BG_WriteWeaponConfig laid out as in the weapons file
================
*/
std::string BG_PrettyWeaponConfig( const std::string &section ) {
	std::string out;
	const char *p = section.c_str();
	bool inside = false;
	bool isKey = true;

	while ( true ) {
		std::string token = COM_ParseExt( &p, true );
		if ( token.empty() ) {
			break;
		}
		if ( token == "{" ) {
			out += "\n{\n";
			inside = true;
		} else if ( token == "}" ) {
			out += "}\n";
			inside = false;
		} else if ( !inside ) {
			out += out.empty() ? token : " " + token;
		} else if ( isKey ) {
			out += "\t" + token;
			out.append( token.size() < 20 ? 20 - token.size() : 1, ' ' );
			isKey = false;
		} else {
			out += token + "\n";
			isKey = true;
		}
	}
	return out;
}
