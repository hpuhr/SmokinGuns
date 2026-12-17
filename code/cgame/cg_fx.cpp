/*
Explosion effects built from several sprites (LE_FX): the dynamite explosion is a fireball with a few
smaller ones around it, embers that fly out and fall, smoke that billows out, rises and thins out, and
a flash of light. With the HD package (sghdfx) the fireball and the smoke are its flipbooks (the fireball is
Unvanquished's flamethrower flame, the smoke a Mantaflow render of tools/hdfx); without
it they are 1.1's, so the game looks right with 1.1's data alone.

"fxtest dynamite|molotov [msec [distance]]" (cheats) sets one off on the ground distance units (250)
ahead of the view, as if it had gone off msec ago: with "timescale 0.001" it stays at that moment for screenshots.
"fxtest fuse [0 [distance]]" shows a molotov flame and dynamite sparks in the air ahead (at most 60 units).
*/

#include "cg_local.h"

void CG_RegisterFx( void ) {
	cgs.media.fxFireball = trap_R_RegisterShader( "wqfx/dynexp_hd" );
	cgs.media.fxFireballHD = cgs.media.fxFireball != 0;
	if ( !cgs.media.fxFireballHD ) {
		cgs.media.fxFireball = trap_R_RegisterShader( "wqfx/dynexp_soft" );
	}
	cgs.media.fxSmoke = trap_R_RegisterShader( "wqfx/smokeexp_hd" );
	cgs.media.fxSmokeHD = cgs.media.fxSmoke != 0;
	if ( !cgs.media.fxSmokeHD ) {
		cgs.media.fxSmoke = trap_R_RegisterShader( "smokePuff" );
	}
	cgs.media.fxEmber = trap_R_RegisterShader( "sgfx/ember" );
}

/*
An LE_FX sprite: it grows from fxRadius[0] to fxRadius[1], fast at first, and fades in and out. It
moves with pos.trDelta, slowed by fxDrag, and rises or falls with fxRise and fxGravity. It is not
drawn before its startTime, so a part of an effect can start later.
*/
static localEntity_t *CG_FxSprite( const vec3_t origin, const vec3_t velocity, qhandle_t shader,
		int startTime, int life, float radius0, float radius1, float alpha ) {
	localEntity_t *le = CG_AllocLocalEntity();
	refEntity_t *re = &le->refEntity;

	le->leType = LE_FX;
	le->startTime = startTime;
	le->endTime = startTime + life;
	le->fxRadius[0] = radius0;
	le->fxRadius[1] = radius1;
	le->fxAlpha = alpha;
	le->color[0] = le->color[1] = le->color[2] = 1.0f;

	le->pos.trType = trType_t::TR_LINEAR;
	le->pos.trTime = startTime;
	VectorCopy( origin, le->pos.trBase );
	VectorCopy( velocity, le->pos.trDelta );

	re->reType = refEntityType_t::RT_SPRITE;
	re->customShader = shader;
	re->radius = radius0;
	re->rotation = rand() % 360;
	re->shaderTime = startTime / 1000.0f;	// the flipbook starts with the sprite
	VectorCopy( origin, re->origin );
	VectorCopy( origin, re->oldorigin );
	return le;
}

void CG_AddFx( localEntity_t *le ) {
	refEntity_t re = le->refEntity;
	int age = cg.time - le->startTime;
	int life = le->endTime - le->startTime;

	if ( age < 0 ) {
		return;	// starts later
	}

	float t = age * 0.001f;
	float f = (float)age / life;

	// position: the speed falls off with the drag
	float travel = le->fxDrag > 0 ? le->fxDrag * ( 1.0f - expf( -t / le->fxDrag ) ) : t;
	vec3_t origin;
	VectorMA( le->pos.trBase, travel, le->pos.trDelta, origin );
	origin[2] += le->fxRise * t - 0.5f * le->fxGravity * t * t;

	if ( le->fxCollide ) {
		trace_t trace;
		CG_Trace( &trace, le->refEntity.origin, NULL, NULL, origin, -1, CONTENTS_SOLID );
		if ( trace.fraction < 1.0f ) {
			// stop where it hit and go out soon
			VectorCopy( trace.endpos, le->pos.trBase );
			VectorClear( le->pos.trDelta );
			le->fxRise = le->fxGravity = 0;
			le->fxCollide = qfalse;
			le->endTime = std::min( le->endTime, cg.time + 150 );
			le->fxFadeOut = 150;
			VectorCopy( trace.endpos, origin );
		}
	}
	VectorCopy( origin, le->refEntity.origin );
	VectorCopy( origin, re.origin );
	VectorCopy( origin, re.oldorigin );

	// size: quick at first, then slower
	float grow = 1.0f - ( 1.0f - f ) * ( 1.0f - f );
	re.radius = le->fxRadius[0] + ( le->fxRadius[1] - le->fxRadius[0] ) * grow;

	// fades
	float alpha = le->fxAlpha;
	if ( le->fxFadeIn > 0 && age < le->fxFadeIn ) {
		alpha *= (float)age / le->fxFadeIn;
	}
	int left = le->endTime - cg.time;
	if ( le->fxFadeOut > 0 && left < le->fxFadeOut ) {
		alpha *= (float)left / le->fxFadeOut;
	}
	alpha = Math::Clamp( alpha, 0.0f, 1.0f );

	float shade = le->fxAdditive ? alpha : 1.0f;
	re.shaderRGBA.ToArray()[0] = 255 * Math::Clamp( le->color[0] * shade, 0.0f, 1.0f );
	re.shaderRGBA.ToArray()[1] = 255 * Math::Clamp( le->color[1] * shade, 0.0f, 1.0f );
	re.shaderRGBA.ToArray()[2] = 255 * Math::Clamp( le->color[2] * shade, 0.0f, 1.0f );
	re.shaderRGBA.ToArray()[3] = 255 * alpha;
	trap_R_AddRefEntityToScene( &re );

	// flash: bright at once, then dying away, with a flicker
	if ( le->light > 0 ) {
		float light = le->light * expf( -t / 0.28f ) * ( 0.9f + 0.1f * sinf( age * 0.09f ) );
		if ( light > 4 ) {
			trap_R_AddLightToScene( origin, light, le->lightColor[0], le->lightColor[1], le->lightColor[2] );
		}
	}
}

// a random direction in the half space around normal
static void CG_FxDirection( const vec3_t normal, float up, vec3_t out ) {
	do {
		out[0] = crandom();
		out[1] = crandom();
		out[2] = crandom();
	} while ( VectorLengthSquared( out ) > 1.0f || VectorLengthSquared( out ) < 0.01f );
	VectorNormalize( out );
	if ( DotProduct( out, normal ) < 0 ) {
		VectorMA( out, -2 * DotProduct( out, normal ), normal, out );
	}
	VectorMA( out, up, normal, out );
	VectorNormalize( out );
}

/*
The dynamite explosion, at origin on a surface with the normal dir. Its size and its flash match
1.1's sprite of about 180 units and its light of 150, but the light is bright for a moment only.
*/
void CG_DynamiteExplosion( const vec3_t origin, const vec3_t dir ) {
	const bool hd = cgs.media.fxFireballHD;
	const float size = 160 + rand() % 30;
	vec3_t center, d, p, v;

	// the fireball, centred a little above the surface
	VectorMA( origin, size * 0.3f, dir, center );
	// (the HD flipbook lasts 25 frames at 24 a second: shorter lives, or it starts over)
	localEntity_t *le = CG_FxSprite( center, vec3_origin, cgs.media.fxFireball, cg.time, hd ? 1000 : 1100,
		size * 0.75f, size * 1.1f, hd ? 1.0f : 0.33f );
	le->fxFadeOut = hd ? 300 : 1100;	// 1.1 faded its sprite over its whole life
	le->fxAdditive = qtrue;
	le->light = 400;
	VectorSet( le->lightColor, 1.0f, 0.75f, 0.45f );

	// smaller fireballs that burst out around it a moment later
	for ( int i = 0; i < 4; i++ ) {
		CG_FxDirection( dir, 0.6f, d );
		VectorMA( center, size * ( 0.2f + 0.15f * random() ), d, p );
		VectorScale( d, 120 + 80 * random(), v );
		le = CG_FxSprite( p, v, cgs.media.fxFireball, cg.time + 40 + rand() % 120, 900,
			size * 0.3f, size * 0.55f, hd ? 0.9f : 0.3f );
		le->fxDrag = 0.35f;
		le->fxRise = 30;
		le->fxFadeOut = hd ? 300 : 900;
		le->fxAdditive = qtrue;
	}

	// embers: thrown out, falling, going out where they land
	for ( int i = 0; i < 28; i++ ) {
		CG_FxDirection( dir, 0.5f, d );
		VectorScale( d, 250 + 350 * random(), v );
		le = CG_FxSprite( center, v, cgs.media.fxEmber, cg.time + rand() % 60, 500 + rand() % 900,
			1.6f + random(), 0.8f, 1.0f );
		le->fxDrag = 0.8f;
		le->fxGravity = 420;
		le->fxCollide = qtrue;
		le->fxFadeOut = 400;
		le->fxAdditive = qtrue;
		VectorSet( le->color, 1.0f, 0.55f + 0.35f * random(), 0.25f * random() );
	}

	// smoke and dust: billowing out, rising, thinning out within about 3 to 4 seconds
	if ( cgs.media.fxSmokeHD ) {
		/* The HD flipbook is an upright half dome that billows up and thins out over 3 seconds, its
		ground line a third up from the bottom of the frame: the sprite stays upright, its centre
		0.34 radius above the ground, and a smaller one off to the side breaks the symmetry. The flipbook starts with the sprite, so a later start
		does not skip its first frames */
		const float radius[ 2 ] = { size * 1.1f, size * 0.75f };
		for ( int i = 0; i < 2; i++ ) {
			VectorMA( origin, 8, dir, p );
			if ( i ) {
				CG_FxDirection( dir, 0.0f, d );
				VectorMA( d, -DotProduct( d, dir ), dir, d );	// along the surface
				VectorNormalize( d );
				VectorMA( p, size * 0.45f, d, p );
			}
			p[2] += 0.34f * radius[ i ];
			// it fades in behind the fireball rather than covering it
			le = CG_FxSprite( p, vec3_origin, cgs.media.fxSmoke, cg.time + 150 + 200 * i, 3000,
				radius[ i ], radius[ i ], 0.9f );
			le->refEntity.rotation = 0;
			le->fxFadeIn = 400;
			le->fxFadeOut = 700;
		}
	} else {
		for ( int i = 0; i < 9; i++ ) {
			CG_FxDirection( dir, 0.9f, d );
			VectorMA( center, size * 0.25f * random(), d, p );
			VectorScale( d, 90 + 90 * random(), v );
			le = CG_FxSprite( p, v, cgs.media.fxSmoke, cg.time + 120 + rand() % 250, 2800 + rand() % 1200,
				size * 0.35f, size * ( 0.8f + 0.3f * random() ), 0.5f );
			le->fxDrag = 0.6f;
			le->fxRise = 22 + 18 * random();
			le->fxFadeIn = 350;
			le->fxFadeOut = 1800;
			// 1.1's puff is white: tint it as sooty dust
			float grey = 0.32f + 0.12f * random();
			VectorSet( le->color, grey * 1.1f, grey, grey * 0.88f );
		}
	}
}

/*
The flame of a lit molotov, a sprite placed on its tag_fire. 1.1's flame is a square sprite; the HD
flame is twice as high as wide, with the wick near its bottom edge, so it goes on an upright quad that
stands on the tag and turns about the vertical to face the view.
*/
void CG_AddMatchFire( refEntity_t *fire ) {
	if ( !cgs.media.matchfireHD ) {
		trap_R_AddRefEntityToScene( fire );
		return;
	}

	const float height = fire->radius * 3.5f, width = height * 0.5f;
	vec3_t up = { 0, 0, 1 }, toView, right, base;
	VectorSubtract( cg.refdef.vieworg, fire->origin, toView );
	CrossProduct( up, toView, right );
	if ( VectorNormalize( right ) < 0.001f ) {
		VectorCopy( cg.refdef.viewaxis[ 1 ], right );	// seen from right above
	}
	VectorMA( fire->origin, -0.1f * height, up, base );	// the wick is 10% up from the bottom edge

	polyVert_t verts[ 4 ] = {};
	const float corner[ 4 ][ 2 ] = { { -1, 0 }, { 1, 0 }, { 1, 1 }, { -1, 1 } };	// side, height
	for ( int i = 0; i < 4; i++ ) {
		VectorMA( base, corner[ i ][ 0 ] * 0.5f * width, right, verts[ i ].xyz );
		VectorMA( verts[ i ].xyz, corner[ i ][ 1 ] * height, up, verts[ i ].xyz );
		verts[ i ].st[ 0 ] = corner[ i ][ 0 ] < 0 ? 0 : 1;
		verts[ i ].st[ 1 ] = 1 - corner[ i ][ 1 ];
		verts[ i ].modulate[ 0 ] = verts[ i ].modulate[ 1 ] = verts[ i ].modulate[ 2 ] = verts[ i ].modulate[ 3 ] = 255;
	}
	trap_R_AddPolyToScene( fire->customShader, 4, verts );
}

// "fxtest fuse": a molotov flame and dynamite sparks in the air ahead of the view for 10 seconds
static vec3_t fxTestFuseOrigin;
static int fxTestFuseUntil;

void CG_AddFxTest( void ) {
	if ( cg.time > fxTestFuseUntil ) {
		return;
	}
	refEntity_t fire{};
	fire.reType = refEntityType_t::RT_SPRITE;
	fire.customShader = cgs.media.wqfx_matchfire;
	fire.radius = 2;
	VectorCopy( fxTestFuseOrigin, fire.origin );
	CG_AddMatchFire( &fire );

	refEntity_t sparks{};
	sparks.reType = refEntityType_t::RT_SPRITE;
	sparks.customShader = cgs.media.wqfx_sparks;
	sparks.radius = 10;
	VectorMA( fxTestFuseOrigin, 24, cg.refdef.viewaxis[ 1 ], sparks.origin );
	trap_R_AddRefEntityToScene( &sparks );
}

// "fxtest dynamite|molotov|fuse [msec [distance]]": see the comment at the top
void CG_FxTest_f( void ) {
	if ( !cg_cheats ) {
		CG_Printf( "fxtest needs cheats\n" );
		return;
	}
	std::string name = CG_Argv( 1 );	// CG_Argv reuses its buffer
	int msec = atoi( CG_Argv( 2 ) );
	float distance = trap_Argc() > 3 ? atof( CG_Argv( 3 ) ) : 250;

	// on the ground ahead of the view
	vec3_t forward, start, end, ground, up = { 0, 0, 1 };
	trace_t trace;
	AngleVectors( cg.refdefViewAngles, forward, NULL, NULL );
	forward[2] = 0;
	VectorNormalize( forward );
	// not into a wall or a hill: stop short of what is in the way
	VectorMA( cg.refdef.vieworg, distance, forward, end );
	CG_Trace( &trace, cg.refdef.vieworg, NULL, NULL, end, -1, CONTENTS_SOLID );
	VectorMA( trace.endpos, -16, forward, start );
	VectorCopy( start, end );
	end[2] -= 1000;
	CG_Trace( &trace, start, NULL, NULL, end, -1, CONTENTS_SOLID );
	VectorCopy( trace.endpos, ground );
	CG_Printf( "fxtest %s at %.0f %.0f %.0f, %i msec ago\n", name.c_str(), ground[0], ground[1], ground[2], msec );

	// set it off msec ago
	int now = cg.time;
	cg.time -= msec;
	if ( !Q_stricmp( name.c_str(), "dynamite" ) ) {
		CG_MissileHitWall( WP_DYNAMITE, 0, ground, up, IMPACTSOUND_DEFAULT, -1, -1, qfalse, NULL, -1 );
	} else if ( !Q_stricmp( name.c_str(), "molotov" ) ) {
		vec3_t dirs[ ALC_COUNT ];
		for ( int i = 0; i < ALC_COUNT; i++ ) {
			CG_FxDirection( up, 0.3f, dirs[ i ] );
		}
		ground[2] += 4;
		CG_MissileHitWall( WP_MOLOTOV, 0, ground, up, IMPACTSOUND_DEFAULT, -1, -1, qtrue, dirs, -1 );
	} else if ( !Q_stricmp( name.c_str(), "fuse" ) ) {
		VectorMA( cg.refdef.vieworg, std::min( distance, 60.0f ), forward, fxTestFuseOrigin );
		fxTestFuseUntil = now + 10000;
	} else {
		CG_Printf( "usage: fxtest dynamite|molotov|fuse [msec ago [distance]]\n" );
	}
	cg.time = now;
}
