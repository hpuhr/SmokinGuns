// cg_reverb.cpp -- reverb from the surroundings of the listener
//
// The maps say nothing about their acoustics, so the game measures them: a few times a second it
// traces rays from the view to the sides and upwards. Whether they end at the sky, how far away
// the walls are, and what the walls are made of select one of Daemon's reverb presets. A room of a
// house sounds short and wooden, a mine long and hard, a canyon echoes, and the prairie is nearly dry.

#include "cg_local.h"

#define	REVERB_INTERVAL		200		// msec between two measurements
#define	REVERB_FADE			500		// msec of a crossfade between two presets
#define	REVERB_RANGE		4096	// walls farther away do not reflect

#define	REVERB_SIDES		8		// rays to the sides, and as many at 45 degrees upwards

// Daemon has three slots, but by default OpenAL plays only two effects per sound. A preset can only
// change in a silent slot, so one plays and the other one fades.
#define	REVERB_SLOTS		2
#define	REVERB_UNUSED_SLOT	2

typedef enum {
	RM_WOOD,		// and all that has no material, mostly plaster and boards of houses
	RM_STONE,
	RM_EARTH,
	RM_NUM_MATERIALS
} reverbMaterial_t;

typedef struct {
	const char	*preset;
	float		level;
} reverbChoice_t;

typedef struct {
	const char	*preset;
	float		ratio;
} reverbSlot_t;

static reverbSlot_t		reverbSlots[REVERB_SLOTS];
static reverbChoice_t	reverbChoice, reverbMeasured;
static int				reverbMeasureTime, reverbFadeTime;

/*
=================
CG_ReverbRay

Traces to the first wall. Returns qfalse if the ray ends at the sky or nowhere.
=================
*/
static qboolean CG_ReverbRay( const vec3_t origin, const vec3_t dir, float *dist, int *materials ) {
	trace_t	trace;
	vec3_t	end;

	VectorMA( origin, REVERB_RANGE, dir, end );
	trap_CM_BoxTrace_New( &trace, origin, end, NULL, NULL, 0, CONTENTS_SOLID );
	*dist = trace.fraction * REVERB_RANGE;
	if ( trace.fraction >= 1.0f || ( trace.surfaceFlags & SURF_SKY ) ) {
		return qfalse;
	}

	if ( trace.surfaceFlags & SURF_STONE ) {
		materials[RM_STONE]++;
	} else if ( trace.surfaceFlags & ( SURF_DIRT | SURF_SAND | SURF_DUST | SURF_GRASS | SURF_SNOW ) ) {
		materials[RM_EARTH]++;
	} else {
		materials[RM_WOOD]++;
	}
	return qtrue;
}

static int CG_CompareDistances( const void *a, const void *b ) {
	const float	d = *(const float *)a - *(const float *)b;

	return ( d > 0 ) - ( d < 0 );
}

/*
=================
CG_MeasureReverb
=================
*/
static reverbChoice_t CG_MeasureReverb( const vec3_t origin ) {
	int			materials[RM_NUM_MATERIALS] = { 0 };
	int			i, roof = 0, nearWalls = 0, walls = 0, rock;
	float		dists[REVERB_SIDES], height, dist, size;
	qboolean	covered, rockAbove;
	vec3_t		dir;

	VectorSet( dir, 0, 0, 1 );
	covered = CG_ReverbRay( origin, dir, &height, materials );
	rockAbove = ( covered && !materials[RM_WOOD] ) ? qtrue : qfalse;

	for ( i = 0; i < REVERB_SIDES; i++ ) {
		const float	yaw = i * 2 * M_PI / REVERB_SIDES;

		VectorSet( dir, cos( yaw ), sin( yaw ), 0 );
		if ( CG_ReverbRay( origin, dir, &dists[i], materials ) ) {
			walls++;
			if ( dists[i] < 700 ) {
				nearWalls++;
			}
		}

		VectorSet( dir, cos( yaw ) * M_SQRT1_2, sin( yaw ) * M_SQRT1_2, M_SQRT1_2 );
		if ( CG_ReverbRay( origin, dir, &dist, materials ) ) {
			roof++;
		}
	}

	// the median, as an open door or a pillar says little about the size of a room
	qsort( dists, REVERB_SIDES, sizeof( dists[0] ), CG_CompareDistances );
	size = ( dists[REVERB_SIDES / 2 - 1] + dists[REVERB_SIDES / 2] ) / 2;

	if ( cg_debugReverb.integer > 1 ) {
		CG_Printf( "reverb: %s, %d of %d slanted rays hit, %d walls, %d near, size %.0f, height %.0f, wood %d stone %d earth %d\n",
			covered ? "covered" : "open", roof, REVERB_SIDES, walls, nearWalls, size, height,
			materials[RM_WOOD], materials[RM_STONE], materials[RM_EARTH] );
	}

	rock = materials[RM_STONE] + materials[RM_EARTH];

	// a porch is covered too, but the sky shows below its roof
	if ( covered && roof >= REVERB_SIDES - 2 ) {
		if ( rock >= 14 || ( rock >= 11 && rockAbove ) ) {
			// rock on most sides and above: a mine or a cave. A stone house has a wooden ceiling.
			return { size < 150 ? "stonecorridor" : "cave", 1 };
		}
		if ( rock > materials[RM_WOOD] ) {
			return { size < 130 ? "castle_smallroom" : "castle_mediumroom", 1 };
		}
		if ( height >= 200 && size >= 110 ) {
			return { "wooden_hall", 1 };
		}
		return { size < 110 ? "wooden_smallroom" : size < 260 ? "wooden_mediumroom" : "wooden_largeroom", 1 };
	}

	if ( nearWalls >= 7 && size < 200 ) {
		return { "outdoors_backyard", 0.8f };
	}
	if ( rock > materials[RM_WOOD] ) {
		if ( nearWalls >= 5 ) {
			return { "outdoors_deepcanyon", 1 };
		}
		if ( walls >= 6 ) {
			return { "outdoors_valley", 1 };
		}
	} else if ( nearWalls >= 3 && size < 1200 ) {
		return { "city_streets", 0.8f };
	}
	return { "outdoors_rollingplains", 0.5f };
}

static void CG_SetReverbSlot( int num, const char *preset, float ratio ) {
	reverbSlot_t	*slot = &reverbSlots[num];

	if ( slot->preset == preset && slot->ratio == ratio ) {
		return;
	}
	slot->preset = preset;
	slot->ratio = ratio;
	trap_S_SetReverb( num, preset, ratio );
}

/*
=================
CG_UpdateReverb

Called each frame with the position of the listener
=================
*/
void CG_UpdateReverb( const vec3_t origin, qboolean inwater ) {
	const qboolean	first = !reverbSlots[0].preset;
	const int		msec = cg.time - reverbFadeTime;
	int				i, target = -1, quietest = 0;
	float			step;

	reverbFadeTime = cg.time;

	if ( first || cg.time < reverbMeasureTime || cg.time >= reverbMeasureTime + REVERB_INTERVAL ) {
		reverbChoice_t	measured;

		reverbMeasureTime = cg.time;
		if ( inwater ) {
			measured = { "underwater", 0.4f };
		} else {
			measured = CG_MeasureReverb( origin );
		}

		// a single odd measurement, such as in a door, changes nothing
		if ( first || !Q_stricmp( measured.preset, reverbMeasured.preset ) ) {
			if ( cg_debugReverb.integer && ( first || Q_stricmp( measured.preset, reverbChoice.preset ) ) ) {
				CG_Printf( "reverb: %s %.1f\n", measured.preset, measured.level );
			}
			reverbChoice = measured;
		}
		reverbMeasured = measured;
	}

	if ( first ) {
		// Daemon starts with the same generic room in all slots
		trap_S_SetReverb( REVERB_UNUSED_SLOT, "none", 0 );
		CG_SetReverbSlot( 0, reverbChoice.preset, reverbChoice.level );
		for ( i = 1; i < REVERB_SLOTS; i++ ) {
			CG_SetReverbSlot( i, "none", 0 );
		}
		return;
	}

	for ( i = 0; i < REVERB_SLOTS; i++ ) {
		if ( !Q_stricmp( reverbSlots[i].preset, reverbChoice.preset ) ) {
			target = i;
		}
		if ( reverbSlots[i].ratio < reverbSlots[quietest].ratio ) {
			quietest = i;
		}
	}
	if ( target < 0 && reverbSlots[quietest].ratio <= 0 ) {
		target = quietest;
	}

	step = Math::Clamp( (float)msec / REVERB_FADE, 0.0f, 1.0f );
	for ( i = 0; i < REVERB_SLOTS; i++ ) {
		if ( i == target ) {
			CG_SetReverbSlot( i, reverbChoice.preset, std::min( reverbSlots[i].ratio + step, reverbChoice.level ) );
		} else {
			CG_SetReverbSlot( i, reverbSlots[i].preset, std::max( reverbSlots[i].ratio - step, 0.0f ) );
		}
	}
}
