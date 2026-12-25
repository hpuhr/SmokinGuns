/*
===========================================================================
Copyright (C) 1999-2005 Id Software, Inc.
Copyright (C) 2000-2003 Iron Claw Interactive
Copyright (C) 2005-2012 Smokin' Guns

This file is part of Smokin' Guns.

Smokin' Guns is free software; you can redistribute it
and/or modify it under the terms of the GNU General Public License as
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

/*****************************************************************************
 * name:		ai_dmq3.c
 *
 * desc:		Quake3 bot AI
 *
 * $Archive: /MissionPack/code/game/ai_dmq3.c $
 *
 *****************************************************************************/


#include "g_local.h"

#include <algorithm>
#include <sstream>
#include <string>
#include <vector>

#include "../botlib/botlib.h"
#include "../botlib/be_aas.h"
#include "../botlib/aasfile.h"		//area flags and contents, for the sniper spots
#include "../botlib/be_ea.h"
#include "../botlib/be_ai_char.h"
#include "../botlib/be_ai_chat.h"
#include "../botlib/be_ai_gen.h"
#include "../botlib/be_ai_goal.h"
#include "../botlib/be_ai_move.h"
#include "../botlib/be_ai_weap.h"
//
#include "bg_local.h"			//JUMP_VELOCITY, for jumps to an escape
#include "ai_main.h"
#include "ai_dmq3.h"
#include "ai_chat.h"
#include "ai_cmd.h"
#include "ai_dmnet.h"
#include "ai_team.h"
//
#include "chars.h"				//characteristics
#include "inv.h"				//indexes into the inventory
#include "syn.h"				//synonyms
#include "match.h"				//string matching types and vars

// for the voice chats
#include "../../pkg/smokinguns/sgpx_src.dpkdir/ui/menudef.h" // sos001205 - for q3_ui also

// from aasfile.h
#define AREACONTENTS_MOVER				1024
#define AREACONTENTS_MODELNUMSHIFT		24
#define AREACONTENTS_MAXMODELNUM		0xFF
#define AREACONTENTS_MODELNUM			(AREACONTENTS_MAXMODELNUM << AREACONTENTS_MODELNUMSHIFT)

// how far a bot notices and shoots at enemies, about 100 m: a player there is about 19 pixels
// tall on a 1080p screen with a 90 degree field of view, about as far as humans fight
#define BOT_SIGHT_RANGE				2900
// a bot reloads a gun that still has rounds, or buys in deathmatch, only with no enemy nearer than
// this, about 17 m, and none in sight within BOT_SIGHT_RANGE
#define BOT_SAFE_RANGE				500
// an out-of-rounds bot draws the knife on an enemy nearer than this, about 2.5 m, else runs for
// cover no further than BOT_COVER_TIME of travel (1/100 s) to reload there
#define BOT_KNIFE_RANGE				72
#define BOT_THROW_MAX 480		// about 16.5 m: dynamite and molotovs reach a bit further
#define BOT_DYNAMITE_MIN 320		// about 11 m: outside the blast
#define BOT_MOLOTOV_MIN 200		// about 7 m: outside the fire
#define BOT_BLAST_RADIUS 300		// dynamite blasts up to 250 units (8.6 m) around
#define BOT_FIRE_RADIUS 100		// a burning molotov pool burns whoever touches it
#define BOT_ESCAPE_TIME 250		// hundredths of a second: how far a bot runs from dynamite at most
#define BOT_SHOTGUN_KEEPOFF 400	// about 14 m: pistols and rifles keep this far from a shotgun
#define BOT_SHOTGUN_FIRE 2		// a shotgun fires up to this many times its weapons.cfg range
#define BOT_ANCHOR_TIME 200		// hundredths of a second: the cover a bot fights near is at most 2 s away
#define BOT_ANCHOR_LEASH 160	// about 5.5 m: how far from that cover it strays while fighting
#define BOT_COVER_TIME				300
// a single pistol is fanned (alt fire) only nearer than this, about 8 m; beyond it is aimed
#define BOT_FAN_RANGE				230
// ms a fanning bot of attack skill 0 waits after the pistol is ready; less the higher the skill
// (skill 1 bots 200 ms, skill 4 100 ms, skill 5 50 ms)
#define BOT_FAN_DELAY				250

#define MAX_WAYPOINTS		128
//
bot_waypoint_t botai_waypoints[MAX_WAYPOINTS];
bot_waypoint_t *botai_freewaypoints;

//NOTE: not using a cvars which can be updated because the game should be reloaded anyway
int gametype;		//game type
int maxclients;		//maximum number of clients

vmCvar_t bot_grapple;
// fight near cover (BotFightNearCover): 1 all bots, 2 even client numbers only (a test), 0 none.
// Off: in bot tests it won no more fights (50.2% against a 50.2% control) and cut kills by a quarter.
vmCvar_t bot_tactics;
// the weapon by the enemy's distance (BotRangeWeapon): 1 all bots, 2 even client numbers only
// (a test), 0 the highest weapon as in 1.1
vmCvar_t bot_rangeweapon;
// what bots decide, to the game log (BotLogDecisions): 1 on, 0 off
vmCvar_t bot_decisionlog;
// a bot skill file of the server's own (BotLoadSkillConfig)
vmCvar_t g_botSkillConfig;
// pistols and rifles keep out of a shotgun's reach (BotKeepsOffShotgun): 1 all bots, 2 even
// client numbers only (a test), 0 none
vmCvar_t bot_keepoff;
// wounded bots fall back to cover (BotRetreatGoal): 1 all bots, 2 even client numbers only (a test), 0 none
vmCvar_t bot_retreat;
vmCvar_t bot_rocketjump;
vmCvar_t bot_fastchat;
vmCvar_t bot_nochat;
vmCvar_t bot_testrchat;
vmCvar_t bot_challenge;
vmCvar_t bot_predictobstacles;
vmCvar_t g_spSkill;

extern vmCvar_t bot_developer;

vec3_t lastteleport_origin;		//last teleport event origin
float lastteleport_time;		//last teleport event time
int max_bspmodelindex;			//maximum BSP model index

//CTF flag goals

// ai nodes
vec3_t	ai_nodes[MAX_AINODES];
int		ai_nodecount;

#define MAX_ALTROUTEGOALS		32

int altroutegoals_setup;
aas_altroutegoal_t red_altroutegoals[MAX_ALTROUTEGOALS];
int red_numaltroutegoals;
aas_altroutegoal_t blue_altroutegoals[MAX_ALTROUTEGOALS];
int blue_numaltroutegoals;


/*
==================
BotSetUserInfo
==================
*/
void BotSetUserInfo(bot_state_t *bs, char *key, char *value) {
	char userinfo[MAX_INFO_STRING];

	trap_GetUserinfo(bs->client, userinfo, sizeof(userinfo));
	Info_SetValueForKey(userinfo, key, value);
	trap_SetUserinfo(bs->client, userinfo);
	ClientUserinfoChanged( bs->client );
}

/*
==================
BotCTFCarryingFlag
==================
*/

/*
==================
BotTeam
==================
*/
int BotTeam(bot_state_t *bs) {

	if (bs->client < 0 || bs->client >= MAX_CLIENTS) {
		return qfalse;
	}

	if(level.clients[bs->client].sess.sessionTeam == TEAM_RED ||
		level.clients[bs->client].sess.sessionTeam == TEAM_RED_SPECTATOR)
		return TEAM_RED;
	if(level.clients[bs->client].sess.sessionTeam == TEAM_BLUE ||
		level.clients[bs->client].sess.sessionTeam == TEAM_BLUE_SPECTATOR)
		return TEAM_BLUE;

	return TEAM_FREE;
}

/*
==================
BotOppositeTeam
==================
*/
int BotOppositeTeam(bot_state_t *bs) {
	switch(BotTeam(bs)) {
		case TEAM_RED: return TEAM_BLUE;
		case TEAM_BLUE: return TEAM_RED;
		default: return TEAM_FREE;
	}
}

/*
==================
BotEnemyFlag
==================
*/

/*
==================
BotTeamFlag
==================
*/


/*
==================
EntityIsDead
==================
*/
qboolean EntityIsDead(aas_entityinfo_t *entinfo) {
	playerState_t ps;

	if (entinfo->number >= 0 && entinfo->number < MAX_CLIENTS) {
		//retrieve the current client state
		BotAI_GetClientState( entinfo->number, &ps );
		if (ps.pm_type != PM_NORMAL) return qtrue;
	}
	return qfalse;
}

/*
==================
EntityCarriesFlag
==================
*/

/*
==================
EntityIsInvisible
==================
*/
qboolean EntityIsInvisible(aas_entityinfo_t *entinfo) {
	// the flag is always visible
	return qfalse;
}

/*
==================
EntityIsShooting
==================
*/
qboolean EntityIsShooting(aas_entityinfo_t *entinfo) {
	if (entinfo->flags & EF_FIRING) {
		return qtrue;
	}
	return qfalse;
}

/*
==================
EntityIsChatting
==================
*/
qboolean EntityIsChatting(aas_entityinfo_t *entinfo) {
	if (entinfo->flags & EF_TALK) {
		return qtrue;
	}
	return qfalse;
}

/*
==================
EntityHasQuad
==================
*/
/*
==================
BotBRCarryingMoneyBag
==================
*/
int BotBRCarryingMoneyBag(bot_state_t *bs) {
	if (gametype != GT_BR) return qfalse;

	if (bs->inventory[INVENTORY_MONEY] > 0) return qtrue;
	return qfalse;
}

/*
==================
BotBankRobberyGoal

Bank robbery goals, which 1.1 commented out (with the waypoints they used):
- a robber without a bag goes for the nearest bag he can reach. A bag in a safe has no AAS area of
  its own: he goes to the nearest reachable area with a line to it, past breakables only
  (BotBRTarget), and from there straight at the bag, out of the AAS if need be
  (BotBRFinalApproach). What stands in that line he breaks (BotBRBreak): a safe's door with the
  dynamite every robber gets at spawn and keeps for it (BotInThrowingRange), boards with his gun.
  A bag stays where it lies when taken (Pickup_Powerup), so every robber can take one.
- a robber with a bag goes to the nearest escape, also when he retreats from a fight; he fights
  on the way there (AINode_Battle_Fight sends him to Battle_Retreat) and doesn't stop for items
  or chat.
- a lawman guards a bag (with two, by client number), and once a robber has one, the escape. Near
  his post he stands and looks around.
- anyone near a lit dynamite first runs out of its blast.
Everyone else, and a robber without a bag who retreats, keeps the normal goals. With
bot_decisionlog: "BotBR: <client> <goal> <distance> <what is in the line> ..." at each change and
every 5 s, and once a map "BotBRMap: ..." where bots go for each bag and escape.
==================
*/
int BotFuncBreakableGoal(bot_state_t *bs, int entitynum, bot_activategoal_t *activategoal);
int BotGoForActivateGoal(bot_state_t *bs, bot_activategoal_t *activategoal);

enum { BRGOAL_NONE, BRGOAL_BAG, BRGOAL_ESCAPE, BRGOAL_GUARDBAG, BRGOAL_GUARDESCAPE, BRGOAL_FLEE };
static const char *brGoalNames[] = { "none", "bag", "escape", "guard-bag", "guard-escape", "flee" };

static float BotBRClamp(float lo, float hi, float v) { return v < lo ? lo : v > hi ? hi : v; }

// travel time from the bot to a goal, -1 if it cannot get there
static int BotBRTravelTime(bot_state_t *bs, bot_goal_t *goal) {
	int t = bx.aas.AAS_AreaTravelTimeToGoalArea(bs->areanum, bs->origin, goal->areanum, bs->tfl);
	if (!t && bs->areanum != goal->areanum)
		return -1;
	return t;
}

// whether nothing but a breakable stands between two points
static qboolean BotBRLineOpen(const vec3_t from, const vec3_t to) {
	trace_t tr;
	trap_Trace(&tr, from, NULL, NULL, to, ENTITYNUM_NONE, MASK_SOLID);
	if (tr.fraction >= 1.0f)
		return qtrue;
	if (tr.startsolid || tr.entityNum < MAX_CLIENTS || tr.entityNum >= ENTITYNUM_MAX_NORMAL)
		return qfalse;
	return !Q_stricmp(g_entities[tr.entityNum].classname, "func_breakable") &&
		g_entities[tr.entityNum].takedamage ? qtrue : qfalse;
}

// The area a bot goes to for a target, and the point of it nearest the target: the target's own
// area if it has a reachable one, else the nearest reachable area within range with a line to it
// past breakables only. A bag in a safe has none (the AAS is sealed around it), and the nearest
// area may lie behind the safe's wall. Kept per entity while the target stays where it is.
static struct { int time; vec3_t target; int area; vec3_t point; } brTargets[MAX_GENTITIES];

static int BotBRTarget(int entnum, const vec3_t target, float range, vec3_t point) {
	// AAS_BBoxAreas stops at the size of the list: with 128, br_hangemhigh's areas in front of a
	// safe weren't in it, and robbers went to one 305 units away that saw the bag past two walls
	int areas[2048], n, i, area = 0;
	float d, bestdist = 0;
	vec3_t mins, maxs, p, eye;
	aas_areainfo_t info;

	if (brTargets[entnum].time == level.startTime && VectorCompare(brTargets[entnum].target, target)) {
		VectorCopy(brTargets[entnum].point, point);
		return brTargets[entnum].area;
	}
	// items and triggers sit on the ground, areas start a bit above it
	VectorCopy(target, p);
	for (i = 0; i < 4 && !area; i++, p[2] += 16) {
		area = BotPointAreaNum(p);
		if (area && !bx.aas.AAS_AreaReachability(area))
			area = 0;
	}
	VectorCopy(target, point);
	if (!area) {
		VectorSet(mins, -range, -range, -range * 0.5f);
		VectorSet(maxs, range, range, range * 0.5f);
		VectorAdd(target, mins, mins);
		VectorAdd(target, maxs, maxs);
		n = bx.aas.AAS_BBoxAreas(mins, maxs, areas, ARRAY_LEN(areas));
		for (i = 0; i < n; i++) {
			if (!bx.aas.AAS_AreaReachability(areas[i]) || !bx.aas.AAS_AreaInfo(areas[i], &info))
				continue;
			p[0] = BotBRClamp(info.mins[0], info.maxs[0], target[0]);
			p[1] = BotBRClamp(info.mins[1], info.maxs[1], target[1]);
			p[2] = BotBRClamp(info.mins[2], info.maxs[2], target[2]);
			d = Distance(p, target);
			if (area && d >= bestdist)
				continue;
			VectorCopy(p, eye);
			eye[2] += 16;
			if (!BotBRLineOpen(eye, target)) {
				// bot_decisionlog: the areas within 128 units passed over, and what is in the line
				if (bot_decisionlog.integer && d < 128) {
					trace_t tr;
					trap_Trace(&tr, eye, NULL, NULL, target, ENTITYNUM_NONE, MASK_SOLID);
					G_LogPrintf("BotBRTargetSkip: %i area %i at %s %.0f away: hit %i %s at %s solid %i\n", entnum,
						areas[i], vtos(eye), d, tr.entityNum, tr.entityNum < ENTITYNUM_MAX_NORMAL &&
						g_entities[tr.entityNum].classname ? g_entities[tr.entityNum].classname : "-",
						vtos(tr.endpos), tr.startsolid + 2 * tr.allsolid);
				}
				continue;
			}
			area = areas[i];
			bestdist = d;
			VectorCopy(p, point);
		}
	}
	brTargets[entnum].time = level.startTime;
	VectorCopy(target, brTargets[entnum].target);
	brTargets[entnum].area = area;
	VectorCopy(point, brTargets[entnum].point);
	return area;
}

// A goal at a bag: in its area, at the bag itself. Botlib routes the bot into the area and, once
// there, walks straight at the goal's origin.
static qboolean BotBRBagGoal(bot_state_t *bs, gentity_t *bag, bot_goal_t *goal) {
	vec3_t point;
	const int area = BotBRTarget(bag->s.number, bag->r.currentOrigin, 256, point);
	if (!area)
		return qfalse;
	memset(goal, 0, sizeof(*goal));
	VectorCopy(bag->r.currentOrigin, goal->origin);
	goal->areanum = area;
	goal->entitynum = bag->s.number;
	VectorSet(goal->mins, -16, -16, -16);
	VectorSet(goal->maxs, 16, 16, 16);
	return BotBRTravelTime(bs, goal) >= 0;
}

// An escape a player touches in the air, off a ledge: br_train's is a wall of trigger 100 units out
// from the train's side, over ground that kills (a trigger_hurt). The AAS has no area by it a bot
// can get to, only the air and the killing ground. The bot goes to a spot on an edge from which a
// running jump goes through the trigger (BotBREscapeJumps), and runs and jumps from there
// (BotBREscapeJump). A goal at such a spot has GFL_BRJUMP; botlib doesn't look at the flag.
#define GFL_BRJUMP		0x100
// A run-up from standing got a bot (br_train, BotBRJump lines) to 144 units/s in 24 units, 186 in 41;
// bots think 10 times a second, 20 units at a run, and jumping on the spot they were over the edge
// (br_train's walkways outside the cars are 48 units deep: a run-up at an angle to the edge. With 40
// units straight at it, a bot that came along the walkway turned there and jumped at 87, and fell.)
#define BR_JUMPSPEED	150		// the speed a jump is tried with
#define BR_JUMPAT		16		// where the jump starts, before the spot
#define BR_RUNUP		64		// the run-up's length, from where the bot sets off

typedef struct { int time, entnum, n; int area[256]; vec3_t point[256], dir[256]; } brjumps_t;
static brjumps_t brJumps[4];

// A trace through the world alone: the spots are found once, and movers (br_train's rocks, which
// pass by, stood where the run-ups are when they were looked for) are taken as being elsewhere.
static void BotBRWorldTrace(trace_t *tr, const vec3_t start, const vec3_t mins, const vec3_t maxs, const vec3_t end) {
	trap_CM_BoxTrace(tr, start, end, mins, maxs, 0, MASK_PLAYERSOLID);
}

// the horizontal direction from a point to the nearest point of a box, and how far that is
static float BotBRDirToBox(const vec3_t p, const vec3_t mins, const vec3_t maxs, vec3_t dir) {
	dir[0] = BotBRClamp(mins[0], maxs[0], p[0]) - p[0];
	dir[1] = BotBRClamp(mins[1], maxs[1], p[1]) - p[1];
	dir[2] = 0;
	return VectorNormalize(dir);
}

// whether a running jump from a point toward the escape touches it before it lands or hits a wall
static qboolean BotBRJumpTouches(gentity_t *ent, const vec3_t point, const vec3_t dir) {
	const vec3_t mins = {-15, -15, -24}, maxs = {15, 15, MAXS_Z};
	const float dt = 0.02f;
	vec3_t pos, next, vel;
	trace_t tr;
	int i, k;

	VectorCopy(point, pos);
	VectorScale(dir, BR_JUMPSPEED, vel);
	vel[2] = JUMP_VELOCITY;
	for (i = 0; i < 75; i++) {
		for (k = 0; k < 3; k++)
			next[k] = pos[k] + vel[k] * dt;
		next[2] -= 0.5f * g_gravity.value * dt * dt;
		vel[2] -= g_gravity.value * dt;
		BotBRWorldTrace(&tr, pos, mins, maxs, next);
		if (tr.fraction < 1.0f || tr.startsolid)
			return qfalse;
		VectorCopy(next, pos);
		for (k = 0; k < 3; k++)
			if (pos[k] + mins[k] > ent->r.absmax[k] || pos[k] + maxs[k] < ent->r.absmin[k])
				break;
		if (k == 3)
			return qtrue;
	}
	return qfalse;
}

// The spots a running jump from which goes through an escape: the point of each area with ground
// within 160 units of it nearest it, with room for the run-up behind, and the way to run: straight
// at the trigger or up to 60 degrees off it (br_train: at an angle across a walkway outside the
// cars, where the wall leaves no room straight behind). Kept per escape.
static brjumps_t *BotBREscapeJumps(gentity_t *ent) {
	const vec3_t pmins = {-15, -15, -24}, pmaxs = {15, 15, MAXS_Z};
	brjumps_t *j = &brJumps[ent->s.number % ARRAY_LEN(brJumps)];
	int areas[4096], n, i, k;
	vec3_t mins, maxs, p, dir, q, down, at;
	aas_areainfo_t info;
	trace_t tr;

	if (j->time == level.startTime && j->entnum == ent->s.number)
		return j;
	j->time = level.startTime;
	j->entnum = ent->s.number;
	j->n = 0;
	VectorSet(mins, -160, -160, -64);
	VectorSet(maxs, 160, 160, 128);
	VectorAdd(ent->r.absmin, mins, mins);
	VectorAdd(ent->r.absmax, maxs, maxs);
	n = bx.aas.AAS_BBoxAreas(mins, maxs, areas, ARRAY_LEN(areas));
	for (i = 0; i < n && j->n < (int)ARRAY_LEN(j->area); i++) {
		if (!bx.aas.AAS_AreaReachability(areas[i]) || !bx.aas.AAS_AreaInfo(areas[i], &info))
			continue;
		if (!(info.flags & AREA_GROUNDED) ||
			(info.contents & (AREACONTENTS_LAVA | AREACONTENTS_SLIME | AREACONTENTS_DONOTENTER)))
			continue;
		// a grounded area's bottom is where a player's origin is on the ground
		for (k = 0; k < 2; k++)
			p[k] = BotBRClamp(info.mins[k], info.maxs[k], BotBRClamp(ent->r.absmin[k], ent->r.absmax[k], info.center[k]));
		p[2] = info.mins[2] + 1;
		if (bx.aas.AAS_PointAreaNum(p) != areas[i])
			continue;
		const float d = BotBRDirToBox(p, ent->r.absmin, ent->r.absmax, at);
		if (d < 1 || d > 200)
			continue;
		static const float turns[] = {0, 30, -30, 45, -45, 60, -60};
		char why[ARRAY_LEN(turns) + 1] = "";
		int t;
		for (t = 0; t < (int)ARRAY_LEN(turns); t++) {
			const float c = cos(DEG2RAD(turns[t])), sn = sin(DEG2RAD(turns[t]));
			VectorSet(dir, at[0] * c - at[1] * sn, at[0] * sn + at[1] * c, 0);
			// the run-up: room for the player, and ground under its start and where he jumps
			VectorMA(p, -BR_RUNUP, dir, q);
			BotBRWorldTrace(&tr, p, pmins, pmaxs, q);
			why[t] = 'r';	// no room for the run-up
			if (tr.fraction < 1.0f || tr.startsolid)
				continue;
			why[t] = 'g';	// no ground under it
			for (k = 0; k < 2; k++) {
				VectorMA(p, k ? -BR_RUNUP : -BR_JUMPAT, dir, q);
				VectorCopy(q, down);
				down[2] -= 32;
				BotBRWorldTrace(&tr, q, pmins, pmaxs, down);
				if (tr.fraction >= 1.0f)
					break;
			}
			VectorMA(p, -BR_JUMPAT, dir, q);
			if (k < 2)
				continue;
			why[t] = 'j';	// the jump doesn't touch the trigger
			if (BotBRJumpTouches(ent, q, dir))
				break;
		}
		// bot_decisionlog: each area tried, and why each way to run didn't do
		if (bot_decisionlog.integer)
			G_LogPrintf("BotBRJumpSpot: %i area %i at %s %.0f away: %s\n", ent->s.number, areas[i], vtos(p), d,
				t < (int)ARRAY_LEN(turns) ? va("turn %.0f", turns[t]) : why);
		if (t == (int)ARRAY_LEN(turns))
			continue;
		j->area[j->n] = areas[i];
		VectorCopy(p, j->point[j->n]);
		VectorCopy(dir, j->dir[j->n]);
		j->n++;
	}
	return j;
}

// The run-up and the jump to an escape off a ledge: within 160 units of the spot, with room for
// him on the way, the bot goes to the start of the run-up, then runs toward the trigger and jumps
// BR_JUMPAT before the spot, and keeps running in the air. Farther off, or with something in the
// way (br_train: a door between the bot and the run-up, which a line passed), botlib takes him to
// the spot. Straight at the spot from wherever he was, he jumped with hardly any speed, and fell.
static qboolean BotBREscapeJump(bot_state_t *bs, bot_goal_t *goal) {
	const vec3_t pmins = {-15, -15, -24}, pmaxs = {15, 15, MAXS_Z};
	gentity_t *ent = &g_entities[goal->entitynum];
	vec3_t dir, rel, side, q, move;
	trace_t tr;

	if (!(goal->flags & GFL_BRJUMP))
		return qfalse;
	// the way to run, kept with the spot (BotBREscapeGoal: the goal's number)
	VectorCopy(BotBREscapeJumps(ent)->dir[goal->number], dir);
	VectorSubtract(bs->origin, goal->origin, rel);
	if (bs->cur_ps.groundEntityNum == ENTITYNUM_NONE) {
		// in the air after the jump
		if (DotProduct(rel, dir) < -8 || Square(rel[0]) + Square(rel[1]) > Square(200))
			return qfalse;
		VectorCopy(dir, move);
	} else {
		if (fabs(rel[2]) > 32 || Square(rel[0]) + Square(rel[1]) > Square(160))
			return qfalse;
		const float s = DotProduct(rel, dir);
		VectorMA(rel, -s, dir, side);
		side[2] = 0;
		VectorMA(goal->origin, -BR_RUNUP, dir, q);
		if (Square(q[0] - bs->origin[0]) + Square(q[1] - bs->origin[1]) < Square(16))
			bs->brjump_time = FloatTime();
		if (FloatTime() < bs->brjump_time + 2 && VectorLength(side) < 24 && s < 16) {
			// on the run-up: along it, back onto the line, and the jump
			VectorMA(dir, -1.0f / 16, side, move);
			if (s > -BR_JUMPAT - 4)
				bx.ea.EA_Jump(bs->client);
		} else {
			trap_Trace(&tr, bs->origin, pmins, pmaxs, q, bs->entitynum, MASK_PLAYERSOLID);
			if (tr.fraction < 1.0f)
				return qfalse;
			VectorSubtract(q, bs->origin, move);
			move[2] = 0;
		}
	}
	VectorNormalize(move);
	vectoangles(move, bs->ideal_viewangles);
	bx.ea.EA_Move(bs->client, move, 400);
	if (bot_decisionlog.integer)
		G_LogPrintf("BotBRJump: %i at %s spot %s %s speed %.0f\n", bs->client, vtos(bs->origin), vtos(goal->origin),
			bs->cur_ps.groundEntityNum == ENTITYNUM_NONE ? "air" : "ground", VectorLength(bs->cur_ps.velocity));
	return qtrue;
}

// A goal at an escape: the reachable area in it the bot gets to first. A player touches the
// trigger with his box, so the areas of the trigger grown by the player's box count; some are thin
// plates on the floor, or long thin walls. One with no area in it: the nearest one by it. The
// goal's box is the trigger's: botlib grows it by the player's box itself (BotTouchingGoal), and
// with the grown one the bot stopped up to 15 units short of the trigger (br_comanchecanyon).
static qboolean BotBREscapeGoal(bot_state_t *bs, gentity_t *ent, bot_goal_t *goal) {
	int areas[512], n, i, t, best = -1, bestedge = -1;
	vec3_t mins, maxs, p;
	aas_areainfo_t info;
	bot_goal_t g, edge;

	VectorSet(mins, -15, -15, -32);
	VectorSet(maxs, 15, 15, 24);
	VectorAdd(ent->r.absmin, mins, mins);
	VectorAdd(ent->r.absmax, maxs, maxs);
	n = bx.aas.AAS_BBoxAreas(mins, maxs, areas, ARRAY_LEN(areas));
	for (i = 0; i < n; i++) {
		if (!bx.aas.AAS_AreaReachability(areas[i]) || !bx.aas.AAS_AreaInfo(areas[i], &info))
			continue;
		memset(&g, 0, sizeof(g));
		// In the goal's area botlib walks straight at its origin, so the origin is in the area as
		// well as in the box: AAS_BBoxAreas also gives areas that only share a BSP leaf with the
		// box, and br_elpaso's carriers walked into walls at an origin outside one. 16 units into
		// the box where the area has room: botlib walks to the goal the slower the closer it gets,
		// and from the box's edge the bot stood 3 units short on a slope (br_durango).
		// An area without that room only meets the box at its edge (the box is widened by the
		// player's box), and its origin there leaves the player's box just touching the zone or
		// short of it: br_mexico's area 1374, 8 units wide beside the escape, was nearer than
		// the one inside it, and the carriers stood in it 15 units east of the zone, not
		// escaping. Such an area is a goal only if no area with room can be reached.
		int k;
		qboolean room = qtrue;
		for (k = 0; k < 3; k++) {
			const float lo = std::max(info.mins[k], mins[k]), hi = std::min(info.maxs[k], maxs[k]);
			if (lo > hi)
				break;
			const float inlo = std::max(lo, mins[k] + 16), inhi = std::min(hi, maxs[k] - 16);
			if (k < 2 && inlo > inhi)
				room = qfalse;
			g.origin[k] = k < 2 && inlo <= inhi ? BotBRClamp(inlo, inhi, info.center[k]) : BotBRClamp(lo, hi, info.center[k]);
		}
		if (k < 3 || bx.aas.AAS_PointAreaNum(g.origin) != areas[i])
			continue;
		g.areanum = areas[i];
		g.entitynum = ent->s.number;
		VectorSubtract(ent->r.absmin, g.origin, g.mins);
		VectorSubtract(ent->r.absmax, g.origin, g.maxs);
		t = BotBRTravelTime(bs, &g);
		if (t < 0)
			continue;
		if (room && (best < 0 || t < best)) {
			best = t;
			*goal = g;
		} else if (!room && (bestedge < 0 || t < bestedge)) {
			bestedge = t;
			edge = g;
		}
	}
	if (best >= 0)
		return qtrue;
	if (bestedge >= 0) {
		*goal = edge;
		return qtrue;
	}
	// one off a ledge: the jumping spot the bot gets to first
	brjumps_t *j = BotBREscapeJumps(ent);
	for (i = 0; i < j->n; i++) {
		memset(&g, 0, sizeof(g));
		VectorCopy(j->point[i], g.origin);
		g.areanum = j->area[i];
		g.entitynum = ent->s.number;
		g.flags = GFL_BRJUMP;
		g.number = i;
		VectorSet(g.mins, -8, -8, -8);
		VectorSet(g.maxs, 8, 8, 8);
		t = BotBRTravelTime(bs, &g);
		if (t >= 0 && (best < 0 || t < best)) {
			best = t;
			*goal = g;
		}
	}
	if (best >= 0)
		return qtrue;
	VectorAdd(ent->r.absmin, ent->r.absmax, p);
	VectorScale(p, 0.5f, p);
	memset(goal, 0, sizeof(*goal));
	goal->areanum = BotBRTarget(ent->s.number, p, 512, goal->origin);
	if (!goal->areanum)
		return qfalse;
	VectorCopy(p, goal->origin);
	goal->entitynum = ent->s.number;
	VectorSubtract(ent->r.absmin, p, goal->mins);
	VectorSubtract(ent->r.absmax, p, goal->maxs);
	return BotBRTravelTime(bs, goal) >= 0;
}

// the bags lying in the map (in the safes and dropped ones), at most max
static int BotBRBags(gentity_t **bags, int max) {
	int i, n = 0;
	for (i = MAX_CLIENTS; i < level.num_entities && n < max; i++) {
		gentity_t *ent = &g_entities[i];
		if (!ent->inuse || !ent->item || ent->item->giType != IT_POWERUP || ent->item->giTag != PW_GOLD)
			continue;
		if ((ent->r.svFlags & SVF_NOCLIENT) || !ent->r.linked)
			continue;
		bags[n++] = ent;
	}
	return n;
}

// the goal the bot gets to first among the bags or the escapes
static qboolean BotBRNearest(bot_state_t *bs, qboolean escapes, bot_goal_t *goal) {
	gentity_t *ents[64];
	bot_goal_t g;
	int i, n = 0, t, best = -1;

	if (escapes) {
		for (i = MAX_CLIENTS; i < level.num_entities && n < 64; i++)
			if (g_entities[i].inuse && g_entities[i].s.eType == ET_ESCAPE)
				ents[n++] = &g_entities[i];
	} else {
		n = BotBRBags(ents, 64);
	}
	for (i = 0; i < n; i++) {
		if (!(escapes ? BotBREscapeGoal(bs, ents[i], &g) : BotBRBagGoal(bs, ents[i], &g)))
			continue;
		t = BotBRTravelTime(bs, &g);
		if (best < 0 || t < best) {
			best = t;
			*goal = g;
		}
	}
	return best >= 0;
}

// whether a robber carries a bag
static qboolean BotBRBagTaken(void) {
	int i;
	for (i = 0; i < level.maxclients; i++) {
		gclient_t *cl = &level.clients[i];
		if (cl->pers.connected == CON_CONNECTED && cl->ps.powerups[PW_GOLD] &&
			cl->ps.stats[STAT_HEALTH] > 0 && cl->ps.persistant[PERS_ROBBER])
			return qtrue;
	}
	return qfalse;
}

// the nearest lit dynamite within range of a point, NULL if none
static gentity_t *BotBRLitDynamite(const vec3_t point, float range) {
	gentity_t *best = NULL;
	float bestdist = range;
	int i;
	for (i = MAX_CLIENTS; i < level.num_entities; i++) {
		gentity_t *ent = &g_entities[i];
		if (!ent->inuse || ent->s.eType != ET_MISSILE || ent->s.weapon != WP_DYNAMITE || !ent->s.apos.trDelta[0])
			continue;
		const float d = Distance(ent->r.currentOrigin, point);
		if (d < bestdist) {
			bestdist = d;
			best = ent;
		}
	}
	return best;
}

/*
==================
BotBRBreakableLinks

The links of the bots' file through a func_breakable that stands: mbspc builds the file without
entities, so ways led through them. br_comanchecanyon's safe is a rock 96 units high, and robbers
who threw dynamite at it ran from it into the rock and died in the blast. While one stands, only a
robber's way to a bag takes them (AAS_SetBreakableReachability, TFL_BREAKABLE: BotBankRobberyGoal):
a bag in a safe lies past one, and he breaks it when he comes to it (BotBRBreak). Once it breaks
they're links like any other. Links, not areas: the rock's face is uneven, and an area in front of
it has room at its front but its link on goes through the rock. Every frame in bank robbery.
==================
*/
static struct { bool computed, set; std::vector<int> links; } brBreakLinks[MAX_GENTITIES];

// restart: the same bots' file, whose links are cleared again; else a new one, with none set
void BotBRResetBreakableLinks(int restart) {
	for (auto &b : brBreakLinks) {
		for (int num : b.links)
			if (restart && b.set)
				bx.aas.AAS_SetBreakableReachability(num, qfalse);
		b.computed = b.set = false;
		b.links.clear();
	}
}

// whether a crouching player's box touches the breakable on the way from start to end, every 4 units
static qboolean BotLinkInBreakable(gentity_t *ent, const aas_reachability_t *reach) {
	vec3_t dir, p, mins, maxs, bmaxs;
	int i, n;

	VectorCopy(playerMaxs, bmaxs);
	bmaxs[2] = MAXS_Z - 16;
	VectorSubtract(reach->end, reach->start, dir);
	n = 1 + (int)(VectorLength(dir) / 4);
	for (i = 0; i <= n; i++) {
		VectorMA(reach->start, (float)i / n, dir, p);
		VectorAdd(p, playerMins, mins);
		VectorAdd(p, bmaxs, maxs);
		if (trap_EntityContact(mins, maxs, ent))
			return qtrue;
	}
	return qfalse;
}

void BotBRBreakableLinks(void) {
	int i, k, n, num, areas[512];
	aas_reachability_t reach;
	vec3_t mins, maxs, grow;
	std::string list;

	if (gametype != GT_BR)
		return;
	for (i = MAX_CLIENTS; i < level.num_entities; i++) {
		gentity_t *ent = &g_entities[i];
		if (!ent->inuse || Q_stricmp(ent->classname, "func_breakable"))
			continue;
		const bool standing = ent->takedamage && ent->r.linked;
		if (!brBreakLinks[i].computed) {
			if (!standing)
				continue;
			brBreakLinks[i].computed = true;
			list.clear();
			// the areas links through it start in: within a player's box, and a jump's length
			VectorSet(grow, 128, 128, 128);
			VectorSubtract(ent->r.absmin, playerMaxs, mins);
			VectorSubtract(ent->r.absmax, playerMins, maxs);
			VectorSubtract(mins, grow, mins);
			VectorAdd(maxs, grow, maxs);
			n = bx.aas.AAS_BBoxAreas(mins, maxs, areas, ARRAY_LEN(areas));
			for (k = 0; k < n; k++) {
				for (num = bx.aas.AAS_NextAreaReachability(areas[k], 0); num;
					num = bx.aas.AAS_NextAreaReachability(areas[k], num)) {
					bx.aas.AAS_ReachabilityFromNum(num, &reach);
					if (!BotLinkInBreakable(ent, &reach))
						continue;
					brBreakLinks[i].links.push_back(num);
					list += va(" %i->%i", areas[k], reach.areanum);
				}
			}
			// bot_decisionlog: a line, and the links, "<from area>-><to area>" each, in lines of 80
			if (bot_decisionlog.integer) {
				G_LogPrintf("BotBRBreakable: %i %s-%s: %i links through it (%i areas)\n", i, vtos(ent->r.absmin),
					vtos(ent->r.absmax), (int)brBreakLinks[i].links.size(), n);
				std::istringstream words(list);
				std::string word, line;
				for (k = 1; words >> word; k++) {
					line += " " + word;
					if (k % 80 == 0 || words.peek() == EOF) {
						G_LogPrintf("BotBRBreakable: %i links:%s\n", i, line.c_str());
						line.clear();
					}
				}
			}
		}
		if (brBreakLinks[i].set == standing)
			continue;
		for (int link : brBreakLinks[i].links)
			bx.aas.AAS_SetBreakableReachability(link, standing);
		brBreakLinks[i].set = standing;
	}
}

// whether the bot's way to goal keeps out of a blast at from: it comes no nearer to it than the bot
// is (less 32 units), once 250 units away (a dynamite's largest blast, fire_dynamite) it stays that
// far, at the end of every link on the way: 0, else why not (r no route, n nearer, o back into the
// blast, l still in it after 64 areas). (No way leads through a breakable that stands:
// BotBRBreakableLinks.)
static char BotFleeRouteClear(bot_state_t *bs, const vec3_t from, const bot_goal_t *goal) {
	aas_predictroute_t route;
	vec3_t origin;
	int areanum = bs->areanum, i;
	const float start = Distance(bs->origin, from);
	qboolean out = start >= 250;

	VectorCopy(bs->origin, origin);
	for (i = 0; i < 64 && areanum != goal->areanum; i++) {
		// (false also when it stops after the one area asked for)
		bx.aas.AAS_PredictRoute(&route, areanum, origin, goal->areanum, bs->tfl, 1, 0, RSE_NONE, 0, 0, 0);
		if (route.stopevent == RSE_NOROUTE)
			return 'r';
		const float d = Distance(route.endpos, from);
		if (out ? d < 250 : d < start - 32)
			return out ? 'o' : 'n';
		if (d >= 250)
			out = qtrue;
		areanum = route.endarea;
		VectorCopy(route.endpos, origin);
	}
	return areanum == goal->areanum || out ? 0 : 'l';
}

/*
==================
BotFleeGoal

A goal out of the blast of a dynamite at from (up to 250 units): of the reachable areas at least
380 units from it, the one the bot gets to first by a way that keeps out of the blast
(BotFleeRouteClear); the quickest if no way does. br_comanchecanyon: the quickest area's way led
through the safe the robber had thrown at, and 38 of 47 robbers who threw at it in a run died by
their own dynamite. Also BotClearPath's escape point in bank robbery.
==================
*/
qboolean BotFleeGoal(bot_state_t *bs, const vec3_t from, bot_goal_t *goal, char *why, int whysize) {
	int areas[256], n, i, t, num = 0;
	vec3_t mins, maxs;
	aas_areainfo_t info;

	// out by no way through a breakable, the bag's safe included (BotBRBreakableLinks)
	bs->tfl &= ~TFL_BREAKABLE;
	struct { int time; bot_goal_t goal; } cand[256];

	VectorSet(mins, -640, -640, -128);
	VectorSet(maxs, 640, 640, 128);
	VectorAdd(bs->origin, mins, mins);
	VectorAdd(bs->origin, maxs, maxs);
	n = bx.aas.AAS_BBoxAreas(mins, maxs, areas, ARRAY_LEN(areas));
	for (i = 0; i < n; i++) {
		if (!bx.aas.AAS_AreaReachability(areas[i]) || !bx.aas.AAS_AreaInfo(areas[i], &info))
			continue;
		if (Distance(info.center, from) < 380)
			continue;
		bot_goal_t *g = &cand[num].goal;
		memset(g, 0, sizeof(*g));
		VectorCopy(info.center, g->origin);
		g->areanum = areas[i];
		g->entitynum = -1;
		VectorSet(g->mins, -16, -16, -16);
		VectorSet(g->maxs, 16, 16, 16);
		t = BotBRTravelTime(bs, g);
		if (t < 0)
			continue;
		cand[num++].time = t;
	}
	if (!num)
		return qfalse;
	std::sort(cand, cand + num, [](const auto &a, const auto &b) { return a.time < b.time; });
	// the ways of the quickest 16; why: "<area>:<why not>" for each tried
	if (why && whysize > 0)
		why[0] = 0;
	for (i = 0; i < num && i < 16; i++) {
		const char c = BotFleeRouteClear(bs, from, &cand[i].goal);
		if (why && whysize > 0)
			Q_strcat(why, whysize, va(" %i:%c", cand[i].goal.areanum, c ? c : 'k'));
		if (!c) {
			*goal = cand[i].goal;
			return qtrue;
		}
	}
	*goal = cand[0].goal;
	return qtrue;
}

/*
==================
BotBreakBreakable

Break a func_breakable at point (where the bot sees or touches it): Seek_ActivateEntity throws the
dynamite at one only dynamite breaks, and shoots at others; everyone then runs from the
dynamite. qtrue when the bot goes for it.
==================
*/
qboolean BotBreakBreakable(bot_state_t *bs, int entitynum, const vec3_t point) {
	bot_activategoal_t activategoal;
	gentity_t *ent = &g_entities[entitynum];

	if (bs->activatestack || entitynum < MAX_CLIENTS || entitynum >= ENTITYNUM_MAX_NORMAL ||
		Q_stricmp(ent->classname, "func_breakable") || !ent->takedamage)
		return qfalse;
	if (ent->s.weapon == WP_DYNAMITE && BotBRLitDynamite(point, 400))
		return qfalse;	// already lit, it only has to go off
	memset(&activategoal, 0, sizeof(activategoal));
	if (!BotFuncBreakableGoal(bs, entitynum, &activategoal))
		return qfalse;	// no dynamite left
	// any gun breaks the others: Seek_ActivateEntity takes the best (BotSelectActivateWeapon)
	if (!ent->s.weapon)
		activategoal.weapon = 0;
	if (bot_decisionlog.integer)
		G_LogPrintf("BotBR: %i break %i\n", bs->client, entitynum);
	activategoal.time = FloatTime() + 10;
	return BotGoForActivateGoal(bs, &activategoal);
}

/*
==================
BotBRBreakNear

A breakable only dynamite breaks within 64 units of the bot's box: break it (BotBRStuck). qtrue
when the bot goes for one.
==================
*/
qboolean BotBRBreakNear(bot_state_t *bs) {
	int i, k;
	vec3_t p;

	for (i = MAX_CLIENTS; i < level.num_entities; i++) {
		gentity_t *ent = &g_entities[i];
		if (!ent->inuse || !ent->r.linked || !ent->takedamage || ent->s.weapon != WP_DYNAMITE ||
			Q_stricmp(ent->classname, "func_breakable"))
			continue;
		for (k = 0; k < 3; k++)
			p[k] = bs->origin[k] < ent->r.absmin[k] ? ent->r.absmin[k] :
				bs->origin[k] > ent->r.absmax[k] ? ent->r.absmax[k] : bs->origin[k];
		// the player's box is 15 units to the side, 24 down, 32 up
		if (fabs(p[0] - bs->origin[0]) > 15 + 64 || fabs(p[1] - bs->origin[1]) > 15 + 64 ||
			p[2] - bs->origin[2] > 32 + 64 || bs->origin[2] - p[2] > 24 + 64)
			continue;
		if (BotBreakBreakable(bs, i, p))
			return qtrue;
	}
	return qfalse;
}

// A robber near his bag: break what stands in the line to it (a safe's door).
static qboolean BotBRBreak(bot_state_t *bs, bot_goal_t *goal) {
	trace_t tr;

	if (bs->activatestack || DistanceSquared(bs->origin, goal->origin) > Square(300))
		return qfalse;
	trap_Trace(&tr, bs->eye, NULL, NULL, goal->origin, bs->entitynum, MASK_SHOT);
	if (tr.fraction >= 1.0f)
		return qfalse;
	return BotBreakBreakable(bs, tr.entityNum, tr.endpos);
}

// The last bit to a bag or an escape where the AAS ends short of it (a bag in a safe, an escape off
// a ledge): botlib, in the goal's area, walks straight at its origin, but not out of the AAS, so
// bots stood in front of the open safe. Within 200 units, with nothing in the line, the bot walks
// straight there itself (BotMoveInDir: as far as a player's box gets). Not to a goal in its area,
// wherever the bot is: botlib's way gets there, and the straight line may not (br_hangemhigh: the
// line into a safe 44 units wide ran past its opening, and robbers walked into its side wall).
int BotMoveInDir(bot_moveresult_t *moveresult, bot_state_t *bs, vec3_t direction, int distance, int movetype, int tfl);

static qboolean BotBRFinalApproach(bot_state_t *bs, bot_goal_t *goal) {
	bot_moveresult_t moveresult;
	trace_t tr;
	vec3_t dir;

	VectorSubtract(goal->origin, bs->origin, dir);
	if (VectorLengthSquared(dir) > Square(200) || fabs(dir[2]) > 64 || BotPointAreaNum(goal->origin) == goal->areanum)
		return qfalse;	// botlib gets there
	trap_Trace(&tr, bs->eye, NULL, NULL, goal->origin, bs->entitynum, MASK_SHOT);
	if (tr.fraction < 1.0f)
		return qfalse;
	vectoangles(dir, bs->ideal_viewangles);
	bs->ideal_viewangles[PITCH] = 0;
	return BotMoveInDir(&moveresult, bs, dir, (int)VectorLength(dir), MOVE_WALK, bs->tfl);
}

// bot_decisionlog, once a map: where bots go for each bag and escape ("BotBRMap: ..."), for maps
// whose bags or escapes bots don't get to
static void BotBRLogMap(void) {
	static int logged = -1;
	gentity_t *bags[16];
	vec3_t point, p;
	int i, n, area, areas[512], na, k, reachable;

	if (logged == level.startTime)
		return;
	logged = level.startTime;
	n = BotBRBags(bags, 16);
	for (i = 0; i < n; i++) {
		area = BotBRTarget(bags[i]->s.number, bags[i]->r.currentOrigin, 256, point);
		G_LogPrintf("BotBRMap: bag %i at %s area %i at %s, %.0f away\n", bags[i]->s.number,
			vtos(bags[i]->r.currentOrigin), area, vtos(point), Distance(point, bags[i]->r.currentOrigin));
	}
	for (i = MAX_CLIENTS; i < level.num_entities; i++) {
		gentity_t *ent = &g_entities[i];
		vec3_t mins, maxs;
		if (!ent->inuse || ent->s.eType != ET_ESCAPE)
			continue;
		VectorSet(mins, -15, -15, -32);
		VectorSet(maxs, 15, 15, 24);
		VectorAdd(ent->r.absmin, mins, mins);
		VectorAdd(ent->r.absmax, maxs, maxs);
		na = bx.aas.AAS_BBoxAreas(mins, maxs, areas, ARRAY_LEN(areas));
		for (k = reachable = 0; k < na; k++)
			reachable += bx.aas.AAS_AreaReachability(areas[k]) ? 1 : 0;
		VectorAdd(ent->r.absmin, ent->r.absmax, p);
		VectorScale(p, 0.5f, p);
		area = reachable ? 0 : BotBRTarget(i, p, 512, point);
		G_LogPrintf("BotBRMap: escape %i %s-%s: %i areas, %i reachable%s, %i jumping spots\n", i, vtos(ent->r.absmin),
			vtos(ent->r.absmax), na, reachable, reachable ? "" : va(", else area %i at %s", area, vtos(point)),
			BotBREscapeJumps(ent)->n);
	}
}

int BotBankRobberyGoal(bot_state_t *bs, int retreat, bot_goal_t *goal) {
	gentity_t *bags[16], *dynamite;
	int kind = BRGOAL_NONE, n;
	vec3_t dir;

	bs->tfl &= ~TFL_BREAKABLE;
	if (gametype != GT_BR || bs->cur_ps.pm_type != PM_NORMAL) {
		bs->brgoal = BRGOAL_NONE;
		return qfalse;
	}
	dynamite = BotBRLitDynamite(bs->origin, 320);
	if (dynamite && BotFleeGoal(bs, dynamite->r.currentOrigin, goal)) {
		kind = BRGOAL_FLEE;
	} else if (bs->cur_ps.persistant[PERS_ROBBER]) {
		if (bs->cur_ps.powerups[PW_GOLD]) {
			if (BotBRNearest(bs, qtrue, goal))
				kind = BRGOAL_ESCAPE;
		} else if (!retreat) {
			// to a bag in a safe: past the safe (BotBRBreakableLinks)
			bs->tfl |= TFL_BREAKABLE;
			if (BotBRNearest(bs, qfalse, goal))
				kind = BRGOAL_BAG;
			else
				bs->tfl &= ~TFL_BREAKABLE;
		}
	} else if (!retreat) {
		if (BotBRBagTaken()) {
			if (BotBRNearest(bs, qtrue, goal))
				kind = BRGOAL_GUARDESCAPE;
		} else {
			// a lawman's bag by his client number, the nearest if he cannot get to it. Toward a
			// bag in a safe, as a robber goes: he stops 400 units from it, short of the safe.
			n = BotBRBags(bags, 16);
			bs->tfl |= TFL_BREAKABLE;
			if ((n && BotBRBagGoal(bs, bags[bs->client % n], goal)) || BotBRNearest(bs, qfalse, goal))
				kind = BRGOAL_GUARDBAG;
			else
				bs->tfl &= ~TFL_BREAKABLE;
		}
	}

	if (bot_decisionlog.integer) {
		BotBRLogMap();
		// the goal at each change, and every 5 s how far it is
		if (kind != bs->brgoal || (kind && FloatTime() > bs->brlog_time)) {
			// and what stands in the line to it: "open", "world" or an entity
			const char *line = va(" in area %i at %s", bs->areanum, vtos(bs->origin));
			if (kind) {
				trace_t tr;
				trap_Trace(&tr, bs->eye, NULL, NULL, goal->origin, bs->entitynum, MASK_SHOT);
				line = va(" %.0f %s area %i/%i at %s", Distance(bs->origin, goal->origin),
					tr.fraction >= 1.0f ? "open" : tr.entityNum == ENTITYNUM_WORLD ? "world" :
					va("%s %i", g_entities[tr.entityNum].classname, tr.entityNum),
					bs->areanum, goal->areanum, vtos(bs->origin));
			}
			G_LogPrintf("BotBR: %i %s%s\n", bs->client, brGoalNames[kind], line);
			bs->brlog_time = FloatTime() + 5;
		}
	}
	bs->brgoal = kind;
	if (kind == BRGOAL_NONE)
		return qfalse;
	if (kind == BRGOAL_BAG && BotBRBreak(bs, goal))
		return -1;
	// not in a retreat: there "no goal" means no way out (Battle_Retreat)
	if (!retreat && kind == BRGOAL_ESCAPE && BotBREscapeJump(bs, goal))
		return -1;
	if (!retreat && (kind == BRGOAL_BAG || kind == BRGOAL_ESCAPE) && BotBRFinalApproach(bs, goal))
		return -1;
	if (kind == BRGOAL_GUARDBAG || kind == BRGOAL_GUARDESCAPE) {
		// near the post: stand and look around, as a camping bot does. A lawman can't open a
		// safe, so he stays out of its way and doesn't walk up to the bag itself.
		VectorSubtract(goal->origin, bs->origin, dir);
		if (VectorLengthSquared(dir) < Square(kind == BRGOAL_GUARDBAG ? 400 : 250)) {
			if (random() < bs->thinktime * 0.8) {
				vec3_t target;
				BotRoamGoal(bs, target);
				VectorSubtract(target, bs->origin, dir);
				vectoangles(dir, bs->ideal_viewangles);
				bs->ideal_viewangles[2] *= 0.5;
			}
			bx.ai.BotResetAvoidReach(bs->ms);
			return -1;
		}
	}
	return qtrue;
}

/*
==================
BotRememberLastOrderedTask
==================
*/
void BotRememberLastOrderedTask(bot_state_t *bs) {
	if (!bs->ordered) {
		return;
	}
	bs->lastgoal_decisionmaker = bs->decisionmaker;
	bs->lastgoal_ltgtype = bs->ltgtype;
	memcpy(&bs->lastgoal_teamgoal, &bs->teamgoal, sizeof(bot_goal_t));
	bs->lastgoal_teammate = bs->teammate;
}

/*
==================
BotSetTeamStatus
==================
*/
void BotSetTeamStatus(bot_state_t *bs) {
}

/*
==================
BotSetLastOrderedTask
==================
*/
int BotSetLastOrderedTask(bot_state_t *bs) {

	if ( bs->lastgoal_ltgtype ) {
		bs->decisionmaker = bs->lastgoal_decisionmaker;
		bs->ordered = qtrue;
		bs->ltgtype = bs->lastgoal_ltgtype;
		memcpy(&bs->teamgoal, &bs->lastgoal_teamgoal, sizeof(bot_goal_t));
		bs->teammate = bs->lastgoal_teammate;
		bs->teamgoal_time = FloatTime() + 300;
		BotSetTeamStatus(bs);
		//
		return qtrue;
	}
	return qfalse;
}

/*
==================
BotRefuseOrder
==================
*/
void BotRefuseOrder(bot_state_t *bs) {
	if (!bs->ordered)
		return;
	// if the bot was ordered to do something
	if ( bs->order_time && bs->order_time > FloatTime() - 10 ) {
		bx.ea.EA_Action(bs->client, ACTION_NEGATIVE);
		BotVoiceChat(bs, bs->decisionmaker, VOICECHAT_NO);
		bs->order_time = 0;
	}
}

/*
==================
BotCTFSeekGoals
==================
*/

/*
==================
BotCTFRetreatGoals
==================
*/

/*
==================
BotTeamGoals
==================
*/
void BotTeamGoals(bot_state_t *bs, int retreat) {

	// reset the order time which is used to see if
	// we decided to refuse an order
	bs->order_time = 0;
}

/*
==================
BotPointAreaNum

The area with reachabilities of a point, or of the point 10 units up. A bot pressed to a wall can
stand in a seam between areas (br_cobber: a strip 4 units wide by a wall, mbspc's area ends a unit
short), or in an area without reachabilities (on top of a low wall in br_durango's vault door, on
another's head): then the nearest area with reachabilities that a player's box there touches, as
botlib's movement finds one (BotFuzzyPointReachabilityArea). Without, the bot had no route to any
goal and stood there for good. Failing that, the point's area.
==================
*/
int BotPointAreaNum(vec3_t origin) {
	int areanum, pointarea, numareas, areas[16], i;
	vec3_t end, mins, maxs, center;
	float d, bestdist = 0;
	aas_areainfo_t info;

	pointarea = bx.aas.AAS_PointAreaNum(origin);
	if (pointarea && bx.aas.AAS_AreaReachability(pointarea)) return pointarea;
	VectorCopy(origin, end);
	end[2] += 10;
	numareas = bx.aas.AAS_TraceAreas(origin, end, areas, NULL, 10);
	for (i = 0; i < numareas; i++) {
		if (bx.aas.AAS_AreaReachability(areas[i])) return areas[i];
		if (!pointarea) pointarea = areas[i];
	}
	areanum = 0;
	VectorSet(mins, -16, -16, -24);
	VectorSet(maxs, 16, 16, 32);
	VectorAdd(origin, mins, mins);
	VectorAdd(origin, maxs, maxs);
	numareas = bx.aas.AAS_BBoxAreas(mins, maxs, areas, 16);
	for (i = 0; i < numareas; i++) {
		if (!bx.aas.AAS_AreaReachability(areas[i]) || !bx.aas.AAS_AreaInfo(areas[i], &info))
			continue;
		// the nearest point of the area's box
		center[0] = origin[0] < info.mins[0] ? info.mins[0] : origin[0] > info.maxs[0] ? info.maxs[0] : origin[0];
		center[1] = origin[1] < info.mins[1] ? info.mins[1] : origin[1] > info.maxs[1] ? info.maxs[1] : origin[1];
		center[2] = origin[2] < info.mins[2] ? info.mins[2] : origin[2] > info.maxs[2] ? info.maxs[2] : origin[2];
		d = DistanceSquared(center, origin);
		if (!areanum || d < bestdist) {
			areanum = areas[i];
			bestdist = d;
		}
	}
	return areanum ? areanum : pointarea;
}

/*
==================
ClientName
==================
*/
const char *ClientName(int client, char *name, int size) {
	char buf[MAX_INFO_STRING];

	if (client < 0 || client >= MAX_CLIENTS) {
		BotAI_Print(PRT_ERROR, "ClientName: client out of range\n");
		return "[client out of range]";
	}
	trap_GetConfigstring(CS_PLAYERS+client, buf, sizeof(buf));
	strncpy(name, Info_ValueForKey(buf, "n"), size-1);
	name[size-1] = '\0';
	Q_CleanStr( name );
	return name;
}

/*
==================
ClientSkin
==================
*/
const char *ClientSkin(int client, char *skin, int size) {
	char buf[MAX_INFO_STRING];

	if (client < 0 || client >= MAX_CLIENTS) {
		BotAI_Print(PRT_ERROR, "ClientSkin: client out of range\n");
		return "[client out of range]";
	}
	trap_GetConfigstring(CS_PLAYERS+client, buf, sizeof(buf));
	strncpy(skin, Info_ValueForKey(buf, "model"), size-1);
	skin[size-1] = '\0';
	return skin;
}

/*
==================
ClientFromName
==================
*/
int ClientFromName(char *name) {
	int i;
	char buf[MAX_INFO_STRING];
	static int maxclients;

	if (!maxclients)
		maxclients = trap_Cvar_VariableIntegerValue("sv_maxclients");
	for (i = 0; i < maxclients && i < MAX_CLIENTS; i++) {
		trap_GetConfigstring(CS_PLAYERS+i, buf, sizeof(buf));
		Q_CleanStr( buf );
		if (!Q_stricmp(Info_ValueForKey(buf, "n"), name)) return i;
	}
	return -1;
}

/*
==================
ClientOnSameTeamFromName
==================
*/
int ClientOnSameTeamFromName(bot_state_t *bs, char *name) {
	int i;
	char buf[MAX_INFO_STRING];
	static int maxclients;

	if (!maxclients)
		maxclients = trap_Cvar_VariableIntegerValue("sv_maxclients");
	for (i = 0; i < maxclients && i < MAX_CLIENTS; i++) {
		if (!BotSameTeam(bs, i))
			continue;
		trap_GetConfigstring(CS_PLAYERS+i, buf, sizeof(buf));
		Q_CleanStr( buf );
		if (!Q_stricmp(Info_ValueForKey(buf, "n"), name)) return i;
	}
	return -1;
}

/*
==================
stristr
==================
*/
char *stristr(char *str, char *charset) {
	int i;

	while(*str) {
		for (i = 0; charset[i] && str[i]; i++) {
			if (toupper(charset[i]) != toupper(str[i])) break;
		}
		if (!charset[i]) return str;
		str++;
	}
	return NULL;
}

/*
==================
EasyClientName
==================
*/
char *EasyClientName(int client, char *buf, int size) {
	int i;
	char *str1, *str2, *ptr, c;
	char name[128];

	ClientName(client, name, sizeof(name));
	
	for (i = 0; name[i]; i++) name[i] &= 127;
	//remove all spaces
	for (ptr = strstr(name, " "); ptr; ptr = strstr(name, " ")) {
		memmove(ptr, ptr+1, strlen(ptr+1)+1);
	}
	//check for [x] and ]x[ clan names
	str1 = strstr(name, "[");
	str2 = strstr(name, "]");
	if (str1 && str2) {
		if (str2 > str1) memmove(str1, str2+1, strlen(str2+1)+1);
		else memmove(str2, str1+1, strlen(str1+1)+1);
	}
	//remove Mr prefix
	if ((name[0] == 'm' || name[0] == 'M') &&
			(name[1] == 'r' || name[1] == 'R')) {
		memmove(name, name+2, strlen(name+2)+1);
	}
	//only allow lower case alphabet characters
	ptr = name;
	while(*ptr) {
		c = *ptr;
		if ((c >= 'a' && c <= 'z') ||
				(c >= '0' && c <= '9') || c == '_') {
			ptr++;
		}
		else if (c >= 'A' && c <= 'Z') {
			*ptr += 'a' - 'A';
			ptr++;
		}
		else {
			memmove(ptr, ptr+1, strlen(ptr + 1)+1);
		}
	}
	strncpy(buf, name, size-1);
	buf[size-1] = '\0';
	return buf;
}

/*
==================
BotSynonymContext
==================
*/
int BotSynonymContext(bot_state_t *bs) {
	int context;

	context = CONTEXT_NORMAL|CONTEXT_NEARBYITEM|CONTEXT_NAMES;
	//
	return context;
}

// TheDoctor: adding molotov, dynamite and gatling
static qboolean BotInSafeSpot(bot_state_t *bs);
static qboolean BotFightNearCover(bot_state_t *bs, const aas_entityinfo_t *entinfo,
	bot_moveresult_t *moveresult, int tfl);
static qboolean BotStraysFromCover(bot_state_t *bs, const vec3_t dir);

static float Distance2D(const vec3_t a, const vec3_t b) {
	return sqrtf(Square(a[0] - b[0]) + Square(a[1] - b[1]));
}

/*
==================
BotOtherLoadedGun

Another pistol or gun than the one in hand with rounds in it, the best first; 0 if there is none
==================
*/
static int BotOtherLoadedGun(const playerState_t *ps) {
	for (int i = WP_MOLOTOV; i > 0; i--) {
		if (!(ps->stats[STAT_WEAPONS] & (1 << i)) || ps->ammo[i] <= 0 || i == ps->weapon)
			continue;
		if (bg_weaponlist[i].wp_sort == WPS_PISTOL || bg_weaponlist[i].wp_sort == WPS_GUN)
			return i;
	}
	return 0;
}

/*
==================
BotInThrowingRange

Whether the bot's enemy is where a throw reaches it without the blast reaching the bot: thrown at
700 units/s, dynamite and molotovs fly about 540 units (19 m) on level ground, and dynamite blasts
up to 250 units (8.6 m) around. Without this, bots held them first whenever they had any, and threw
them at enemies far out of reach.
==================
*/
static qboolean BotInThrowingRange(bot_state_t *bs) {
	aas_entityinfo_t entinfo;
	const int held = bs->cur_ps.weapon;
	const int throwable = held == WP_DYNAMITE || held == WP_MOLOTOV ? held :
		bs->cur_ps.stats[STAT_WEAPONS] & (1 << WP_DYNAMITE) && bs->cur_ps.ammo[WP_DYNAMITE] ? WP_DYNAMITE : WP_MOLOTOV;

	if (bs->enemy < 0)
		return qfalse;
	// bank robbery: a robber without the bag keeps his dynamite for the safe
	if (throwable == WP_DYNAMITE && held != WP_DYNAMITE && gametype == GT_BR &&
		bs->cur_ps.persistant[PERS_ROBBER] && !bs->cur_ps.powerups[PW_GOLD])
		return qfalse;
	BotEntityInfo(bs->enemy, &entinfo);
	if (!entinfo.valid)
		return qfalse;
	const float dist = Distance(entinfo.origin, bs->origin);
	return dist <= BOT_THROW_MAX && dist >= (throwable == WP_DYNAMITE ? BOT_DYNAMITE_MIN : BOT_MOLOTOV_MIN)
		? qtrue : qfalse;
}

/*
==================
BotChooseBestWeapon

The highest weapon with rounds in it or spare rounds, two pistols as one. Dynamite and molotovs
count only with throwables set: BotChooseWeapon takes them only for an enemy in throwing range.
==================
*/
static int BotChooseBestWeapon(playerState_t *ps, int oldweapon, qboolean throwables){
	int i;

	// first look for weapons which already have ammo in it
	// TheDoctor: allow bots to use all weapons
	for(i = throwables ? WP_MOLOTOV : WP_DYNAMITE - 1; i>0; i--){

		if(ps->stats[STAT_WEAPONS] & (1 << i) &&
			(ps->ammo[i] || ps->ammo[bg_weaponlist[i].clip])){

			if(bg_weaponlist[i].wp_sort == WPS_PISTOL &&
				(ps->stats[STAT_FLAGS] & SF_SEC_PISTOL ||
				BG_CountTypeWeapons(WPS_PISTOL, ps->stats[STAT_WEAPONS]) >= 2)){
				return WP_AKIMBO;
			}
			return i;
		}
	}
	return oldweapon;
}

/*
==================
BotLoadSkillConfig, BotSkillFloat

The bot skill file: the characteristics that make a bot fight better or worse, per skill level,
in place of those of its character file (all bots share bots/male1_c.c). The server reads
configs/bots.cfg of the game package at every map start, then the file g_botSkillConfig names, in
the game folder of the home path or else in configs/ of the package; a later file changes only
the values it gives. A skill between two sections that give a key is interpolated; a key no
section of a skill gives comes from the character file. Format, comments with //:
	skill 1
	{
		aimAccuracy 0.65
	}
==================
*/
struct botSkillKey_t { const char *name; int characteristic; };
static const botSkillKey_t botSkillKeys[] = {
	{"attackSkill", CHARACTERISTIC_ATTACK_SKILL},
	{"aimSkill", CHARACTERISTIC_AIM_SKILL},
	{"aimAccuracy", CHARACTERISTIC_AIM_ACCURACY},
	{"reactionTime", CHARACTERISTIC_REACTIONTIME},
	{"fireThrottle", CHARACTERISTIC_FIRETHROTTLE},
	{"alertness", CHARACTERISTIC_ALERTNESS},
	{"viewFactor", CHARACTERISTIC_VIEW_FACTOR},
	{"viewMaxChange", CHARACTERISTIC_VIEW_MAXCHANGE},
};
#define BOT_SKILL_KEYS (int)(sizeof(botSkillKeys) / sizeof(botSkillKeys[0]))
static float botSkillValues[6][BOT_SKILL_KEYS];
static bool botSkillGiven[6][BOT_SKILL_KEYS];

static void BotParseSkillConfig(const char *text, const char *name) {
	std::string clean;
	for (const char *p = text; *p; p++) {
		if (p[0] == '/' && p[1] == '/') {
			while (*p && *p != '\n')
				p++;
			if (!*p)
				break;
		}
		clean += *p;
	}
	std::istringstream in(clean);
	std::string word;
	int skill = 0;
	bool inside = false;
	while (in >> word) {
		if (word == "skill" && !inside) {
			if (!(in >> skill) || skill < 1 || skill > 5) {
				Log::Warn("%s: skill must be 1 to 5", name);
				return;
			}
		} else if (word == "{" && skill) {
			inside = true;
		} else if (word == "}" && inside) {
			inside = false;
			skill = 0;
		} else if (inside) {
			float value;
			if (!(in >> value)) {
				Log::Warn("%s: skill %d: %s needs a number", name, skill, word);
				return;
			}
			int k = 0;
			while (k < BOT_SKILL_KEYS && Q_stricmp(botSkillKeys[k].name, word.c_str()))
				k++;
			if (k == BOT_SKILL_KEYS) {
				Log::Warn("%s: skill %d: unknown key %s", name, skill, word);
				continue;
			}
			botSkillValues[skill][k] = value;
			botSkillGiven[skill][k] = true;
		} else {
			Log::Warn("%s: unexpected %s", name, word);
			return;
		}
	}
}

static qboolean BotReadSkillFile(const char *name, qboolean pak) {
	fileHandle_t f;
	const int len = pak ? myOpenPakFile(name, f) : trap_FS_FOpenFile(name, &f, fsMode_t::FS_READ);
	if (len < 0)
		return qfalse;
	std::string text(len, '\0');
	trap_FS_Read(&text[0], len, f);
	trap_FS_FCloseFile(f);
	BotParseSkillConfig(text.c_str(), name);
	return qtrue;
}

#define BOT_SKILL_FILE "configs/bots.cfg"

void BotLoadSkillConfig(void) {
	memset(botSkillGiven, 0, sizeof(botSkillGiven));
	if (!BotReadSkillFile(BOT_SKILL_FILE, qtrue))
		Log::Warn("%s is missing from the game package: bots fight as their character file says",
			BOT_SKILL_FILE);
	if (g_botSkillConfig.string[0]) {
		const std::string shipped = std::string("configs/") + g_botSkillConfig.string;
		if (BotReadSkillFile(g_botSkillConfig.string, qfalse))
			Log::Notice("Bot skills changed by %s", g_botSkillConfig.string);
		else if (BotReadSkillFile(shipped.c_str(), qtrue))
			Log::Notice("Bot skills changed by %s", shipped);
		else
			Log::Warn("g_botSkillConfig: can't read %s in the game folder of the home path, nor %s "
				"in the game package", g_botSkillConfig.string, shipped);
	}
}

float BotSkillFloat(bot_state_t *bs, int characteristic, float min, float max) {
	int k = 0;
	while (k < BOT_SKILL_KEYS && botSkillKeys[k].characteristic != characteristic)
		k++;
	const float skill = Math::Clamp(bs->settings.skill, 1.0f, 5.0f);
	float value;
	if (k == BOT_SKILL_KEYS) {
		value = bx.ai.Characteristic_BFloat(bs->character, characteristic, min, max);
	} else {
		// the nearest skills at or below and at or above that give the key
		int lo = (int)skill, hi = (int)ceilf(skill);
		while (lo >= 1 && !botSkillGiven[lo][k])
			lo--;
		while (hi <= 5 && !botSkillGiven[hi][k])
			hi++;
		if (lo < 1 && hi > 5)
			return bx.ai.Characteristic_BFloat(bs->character, characteristic, min, max);
		if (lo < 1)
			value = botSkillValues[hi][k];
		else if (hi > 5 || hi == lo)
			value = botSkillValues[lo][k];
		else
			value = botSkillValues[lo][k] + (skill - lo) / (hi - lo) * (botSkillValues[hi][k] - botSkillValues[lo][k]);
	}
	return Math::Clamp(value, min, max);
}

/*
==================
BotRangeWeapon

With bot_rangeweapon, always a gun made for the enemy's distance if the bot has one with rounds
(BotWeaponTier): under 12 m a shotgun, 12 to 40 m a pistol or a rifle, beyond 40 m the Sharps or a
rifle; else one that will do: a pistol or a rifle, never a shotgun beyond 12 m or the Sharps under
40 m. The gun in hand keeps its tier BOT_RANGE_SLACK further, so the bot does not switch back and
forth at a band's edge: with a shotgun out it takes its pistol or rifle beyond 15 m, and the
shotgun again under 12 m. A better tier is taken at once, even while reloading. Within a tier, the
gun that wins most there (botRangeScores), but only for a clear gain (BOT_RANGE_GAIN), not while
reloading, and not within BOT_RANGE_HOLD of the last change. Without an enemy, the gun for
BOT_RANGE_IDLE. Dynamite, molotovs and the gatling stay as they were chosen. Before, bots always
took the highest slot: a shotgun at 60 m, a Sharps at 3 m; and with the scores alone a shotgun
stayed out at 12 to 40 m against one pistol.
==================
*/
#define BOT_RANGE_SHORT 347		// 12 m
#define BOT_RANGE_LONG 1156		// 40 m
#define BOT_RANGE_GAIN 1.15f	// change for a 15% better weapon only
#define BOT_RANGE_HOLD 1.5f		// seconds after a change
#define BOT_RANGE_SLACK 87		// 3 m: how much further the gun in hand keeps its tier
#define BOT_RANGE_IDLE 578		// 20 m: no enemy, the gun for this distance

// kills per death by band (below 12 m, 12 to 40 m, beyond), one pistol aimed and two pistols:
// bot matches with one weapon each (round j0 of tests/server/balance-matrix.sh, 130000 kills)
struct botRangeScore_t { int weapon; float one[3]; float two[3]; };
static const botRangeScore_t botRangeScores[] = {
	{WP_REM58,			{0.68f, 0.60f, 0.48f}, {0.97f, 1.01f, 0.78f}},
	{WP_SCHOFIELD,		{0.87f, 0.81f, 0.56f}, {1.06f, 1.24f, 0.83f}},
	{WP_PEACEMAKER,		{0.82f, 0.91f, 0.72f}, {0.95f, 1.35f, 1.38f}},
	{WP_VANCLEEF,		{0.84f, 0.99f, 1.16f}, {1.05f, 1.44f, 1.46f}},
	{WP_WINCHESTER66,	{1.16f, 1.14f, 1.33f}, {}},
	{WP_LIGHTNING,		{1.26f, 1.24f, 1.33f}, {}},
	{WP_SPENCER,		{1.17f, 1.27f, 1.77f}, {}},
	{WP_SHARPS,			{0.71f, 1.19f, 2.41f}, {}},
	{WP_REMINGTON_GAUGE,{1.42f, 0.98f, 0.68f}, {}},
	{WP_SAWEDOFF,		{1.59f, 0.61f, 0.43f}, {}},
	{WP_WINCH97,		{1.58f, 1.00f, 0.50f}, {}},
};
static_assert(sizeof(botRangeScores) / sizeof(botRangeScores[0]) == WP_WINCH97 - WP_REM58 + 1,
	"botRangeScores: one entry per weapon from WP_REM58 to WP_WINCH97, in that order");

static qboolean BotUsesRangeWeapons(bot_state_t *bs) {
	return bot_rangeweapon.integer == 1 || (bot_rangeweapon.integer == 2 && !(bs->client & 1)) ?
		qtrue : qfalse;
}

static qboolean BotHasRounds(const playerState_t *ps, int weapon) {
	return ps->stats[STAT_WEAPONS] & (1 << weapon) && (ps->ammo[weapon] || ps->ammo[bg_weaponlist[weapon].clip]) ?
		qtrue : qfalse;
}

// the score of a weapon choice at a band, WP_AKIMBO for two pistols (scored as the highest
// pistol, the one BotChooseBestWeapon takes); 0 for one without rounds or not in the table
static float BotRangeScore(const playerState_t *ps, int weapon, int band) {
	if (weapon == WP_AKIMBO) {
		for (int i = WP_VANCLEEF; i >= WP_REM58; i--)
			if (BotHasRounds(ps, i))
				return BotRangeScore(ps, i, band) / botRangeScores[i - WP_REM58].one[band] *
					botRangeScores[i - WP_REM58].two[band];
		return 0;
	}
	if (weapon < WP_REM58 || weapon > WP_WINCH97 || !BotHasRounds(ps, weapon))
		return 0;
	// a gun with an empty magazine has to be reloaded first
	const float loaded = ps->ammo[weapon] ? 1.0f : 0.5f;
	return botRangeScores[weapon - WP_REM58].one[band] * loaded;
}

static qboolean IsShotgun(int weapon);

// how well a gun (WP_AKIMBO for two pistols) fits a distance: 2 made for it, 1 will do, 0 never.
// Under 12 m a shotgun, then a pistol or a rifle; 12 to 40 m a pistol or a rifle; beyond 40 m the
// Sharps or a rifle, then a pistol. A shotgun never beyond 12 m, the Sharps never under 40 m
static int BotWeaponTier(int weapon, float dist) {
	const int band = dist < BOT_RANGE_SHORT ? 0 : dist < BOT_RANGE_LONG ? 1 : 2;
	if (IsShotgun(weapon))
		return band == 0 ? 2 : 0;
	if (weapon == WP_SHARPS)
		return band == 2 ? 2 : 0;
	if (weapon == WP_AKIMBO || bg_weaponlist[weapon].wp_sort == WPS_PISTOL)
		return band == 1 ? 2 : 1;
	return band == 0 ? 1 : 2;	// rifles
}

// the gun in hand keeps its tier BOT_RANGE_SLACK past a band's edge
static int BotWeaponTierInHand(int weapon, float dist) {
	return std::max(BotWeaponTier(weapon, std::max(dist - BOT_RANGE_SLACK, 0.0f)),
		BotWeaponTier(weapon, dist + BOT_RANGE_SLACK));
}

static int BotRangeWeapon(bot_state_t *bs, int choice, float *enemydist) {
	const playerState_t *ps = &bs->cur_ps;
	aas_entityinfo_t entinfo;

	if (!BotUsesRangeWeapons(bs) || choice == WP_GATLING || choice == WP_DYNAMITE ||
			choice == WP_MOLOTOV || choice == WP_KNIFE) {
		bs->weapon_why = BotUsesRangeWeapons(bs) ? "special" : "range_off";
		return choice;
	}
	float dist = BOT_RANGE_IDLE;	// no enemy: the gun for the middle distance
	if (bs->enemy >= 0) {
		BotEntityInfo(bs->enemy, &entinfo);
		if (!entinfo.valid) {
			bs->weapon_why = "enemy_invalid";
			return choice;
		}
		dist = Distance(entinfo.origin, bs->origin);
		*enemydist = dist;
	}
	const int band = dist < BOT_RANGE_SHORT ? 0 : dist < BOT_RANGE_LONG ? 1 : 2;
	const int current = bs->weaponnum;
	const float currentscore = BotRangeScore(ps, current, band);
	const int currenttier = currentscore > 0 ? BotWeaponTierInHand(current, dist) : 0;
	const qboolean akimbo = ps->stats[STAT_FLAGS] & SF_SEC_PISTOL ||
		BG_CountTypeWeapons(WPS_PISTOL, ps->stats[STAT_WEAPONS]) >= 2 ? qtrue : qfalse;
	// the gun of the best tier with rounds, the most winning one there
	int best = currenttier ? current : 0, besttier = currenttier;
	float bestscore = currenttier ? currentscore : 0;
	for (int i = WP_REM58; i <= WP_WINCH97; i++) {
		const int w = akimbo && bg_weaponlist[i].wp_sort == WPS_PISTOL ? WP_AKIMBO : i;
		const float score = BotRangeScore(ps, w, band);
		if (score <= 0 || w == current)
			continue;
		const int tier = BotWeaponTier(w, dist);
		if (tier > besttier || (tier == besttier && tier && score > bestscore)) {
			best = w;
			besttier = tier;
			bestscore = score;
		}
	}
	if (!best) {
		bs->weapon_why = "none_fits";
		return choice;
	}
	// a gun of the same tier as the one in hand: not while reloading or just after a change, and
	// only for a clear gain. A better tier always
	if (best != current && besttier == currenttier && (BotIsReloading(bs) ||
			FloatTime() - bs->weaponchange_time < BOT_RANGE_HOLD || bestscore < currentscore * BOT_RANGE_GAIN)) {
		bs->weapon_why = "same_tier_keep";
		return current;
	}
	bs->weapon_why = best == current ? "best_in_hand" : besttier > currenttier ? "better_tier" : "same_tier_gain";
	return best;
}

/*
==================
BotChooseWeapon
==================
*/
static std::string BotWeaponLogName(int weapon) {
	if (weapon == WP_AKIMBO) {
		return "2x";
	}
	const char *name = weapon > WP_NONE && weapon < WP_NUM_WEAPONS ? BG_WeaponConfigName(weapon) : nullptr;
	return name ? name : va("%d", weapon);
}

void BotChooseWeapon(bot_state_t *bs) {
	int newweaponnum;

	if (bs->cur_ps.weaponstate == WEAPON_RAISING ||
			bs->cur_ps.weaponstate == WEAPON_DROPPING) {
		bs->weapon_why = "changing";
		bs->cmdweapon = bs->weaponnum;
	} else {
		bs->weapon_why = "best";
		// an empty gun (both empty, with two pistols) is not reloaded in the open while another
		// gun has rounds in it: the bot switches to that one
		const playerState_t *ps = &bs->cur_ps;
		const qboolean empty = !ps->ammo[ps->weapon] && !(ps->weapon2 && ps->ammo[ps->weapon2]);
		const int loaded = empty ? BotOtherLoadedGun(ps) : 0;
		newweaponnum = loaded && !BotInSafeSpot(bs) ? loaded :
			BotChooseBestWeapon(&bs->cur_ps, bs->weaponnum, BotInThrowingRange(bs));
		float enemydist = -1;	// set where BotRangeWeapon chose
		if (newweaponnum != loaded)
			newweaponnum = BotRangeWeapon(bs, newweaponnum, &enemydist);
		else
			bs->weapon_why = "empty_other_loaded";
		const int ranged = enemydist >= 0 ? newweaponnum : -1;
		// a lit dynamite or molotov can't be put away (PM_BeginWeaponChange): keep it until thrown,
		// or its fuse runs out in the hand and it flies off at random
		if ((ps->weapon == WP_DYNAMITE || ps->weapon == WP_MOLOTOV) && ps->stats[STAT_WP_MODE] < 0) {
			newweaponnum = ps->weapon;
			bs->weapon_why = "lit";
		}
		// nothing to shoot with and the enemy at arm's length: the knife
		if (empty && !loaded && bs->enemy >= 0 && (ps->stats[STAT_WEAPONS] & (1 << WP_KNIFE))) {
			aas_entityinfo_t entinfo;
			BotEntityInfo(bs->enemy, &entinfo);
			if (entinfo.valid && Distance(entinfo.origin, bs->origin) < BOT_KNIFE_RANGE) {
				newweaponnum = WP_KNIFE;
				bs->weapon_why = "knife";
			}
		}
		// g_botLog or bot_decisionlog: "BotWeapon: <client> <from> <to> <enemy distance in m>" for
		// each change that BotRangeWeapon chose, weapons by their weapons file names, 2x for two pistols
		if (bs->weaponnum != newweaponnum && newweaponnum == ranged &&
				(g_botLog.integer || bot_decisionlog.integer))
			G_LogPrintf("BotWeapon: %d %s %s %.1f\n", bs->client, BotWeaponLogName(bs->weaponnum).c_str(),
				BotWeaponLogName(newweaponnum).c_str(), enemydist * 0.0346f);
		if (bs->weaponnum != newweaponnum) bs->weaponchange_time = FloatTime();
		bs->weaponnum = newweaponnum;
		//BotAI_Print(PRT_MESSAGE, "bs->weaponnum = %d\n", bs->weaponnum);
		bs->cmdweapon = bs->weaponnum;
	}
}

/*
==================
BotSetupForMovement
==================
*/
qboolean BotAI_FindNearestNode(qboolean valid, bot_state_t *bs, vec3_t org, vec3_t node, float mindist, vec3_t avoid);
void BotSetupForMovement(bot_state_t *bs) {
	bot_initmove_t initmove;

	bot_activategoal_t activategoal;
	vec3_t forward;
	int entitynum,i,dist,lastdist;
	entitynum=0;
	lastdist=1000000;

#ifdef DEBUG
	// DEBUG by TheDoctor: treat gatling as activatable entity => no bsp entity
	for(i=0; i<MAX_GENTITIES; i++){
		if(!Q_stricmp("gatling", g_entities[i].classname)){
			VectorSubtract(g_entities[i].r.currentOrigin, bs->origin, forward);
			//the distance towards the gatling
			dist = VectorNormalize(forward);
			if (dist<1000 && (entitynum==0 || lastdist>dist)) {
				entitynum = i;
				lastdist = dist;
				BotAI_Print(PRT_MESSAGE, "picked a gatling %d", i);
			}
		}
	}
	if (entitynum>0) {
		if (BotGetActivateGoal(bs, entitynum, &activategoal)) {
			//memset(activategoal, 0, sizeof(bot_activategoal_t));
			//activategoal. = g_entities[i].

			if (bs->activatestack && !bs->activatestack->inuse)
				bs->activatestack = NULL;
			// if not already trying to activate this entity
			if (!BotIsGoingToActivateEntity(bs, activategoal.goal.entitynum)) {
				BotAI_Print(PRT_MESSAGE, "go for gatling %d",entitynum);
				BotGoForActivateGoal(bs, &activategoal);
			}
		}
	}
#endif
	// the first goal for the bot in br, if he has the goldbag is the escape area
	/*if(g_gametype.integer == GT_BR &&
		bs->cur_ps.powerups[PW_GOLD] &
		!(bs->flags & BFL_ESCAPE)){
		int i;

		for(i=0; i<MAX_GENTITIES; i++){
			if(!Q_stricmp("trigger_escape", g_entities[i].classname)){
				vec3_t origin;

				VectorAdd(g_entities[i].r.absmax, g_entities[i].r.absmin, origin);
				VectorScale(origin, 0.5f, origin);
				BotAI_FindNearestNode(qfalse, bs, origin, bs->escape_point, 0, NULL);
			}
		}
		bs->flags |= BFL_ESCAPE;
		bs->flags &= ~BFL_MONEY;
		Com_Printf("escaping: %f %f %f\n", bs->escape_point[0],
			bs->escape_point[1], bs->escape_point[2]);

		bx.ai.BotResetLastAvoidReach(bs->ms);
		bx.ai.BotEmptyGoalStack(bs->gs);
		BotClearActivateGoalStack(bs);
	} else if(!bs->cur_ps.powerups[PW_GOLD])*/
		bs->flags &= ~BFL_ESCAPE;

	memset(&initmove, 0, sizeof(bot_initmove_t));
	VectorCopy(bs->cur_ps.origin, initmove.origin);
	VectorCopy(bs->cur_ps.velocity, initmove.velocity);
	VectorClear(initmove.viewoffset);
	initmove.viewoffset[2] += bs->cur_ps.viewheight;
	initmove.entitynum = bs->entitynum;
	initmove.client = bs->client;
	initmove.thinktime = bs->thinktime;
	//set the onground flag
	if (bs->cur_ps.groundEntityNum != ENTITYNUM_NONE) initmove.or_moveflags |= MFL_ONGROUND;
	//set the teleported flag
	if ((bs->cur_ps.pm_flags & PMF_TIME_KNOCKBACK) && (bs->cur_ps.pm_time > 0)) {
		initmove.or_moveflags |= MFL_TELEPORTED;
	}
	//set the waterjump flag
	if ((bs->cur_ps.pm_flags & PMF_TIME_WATERJUMP) && (bs->cur_ps.pm_time > 0)) {
		initmove.or_moveflags |= MFL_WATERJUMP;
	}
	// Blame TheDoctor ;)
	if ((bs->cur_ps.torsoAnim==BOTH_LADDER || bs->cur_ps.torsoAnim==BOTH_LADDER_STAND) && (bs->cur_ps.pm_time > 0)) {
		initmove.or_moveflags |= MFL_AGAINSTLADDER;
	}
	//set presence type
	if (bs->cur_ps.pm_flags & PMF_DUCKED) initmove.presencetype = PRESENCE_CROUCH;
	else initmove.presencetype = PRESENCE_NORMAL;
	//
	if (bs->walker > 0.5) initmove.or_moveflags |= MFL_WALK;
	//
	VectorCopy(bs->viewangles, initmove.viewangles);
	//
	bx.ai.BotInitMoveState(bs->ms, &initmove);
}

/*
==================
BotCheckItemPickup
==================
*/
void BotCheckItemPickup(bot_state_t *bs, int *oldinventory) {
}

/*
==================
BotUpdateInventory
==================
*/
void BotUpdateInventory(bot_state_t *bs) {
	int oldinventory[MAX_ITEMS];

	memcpy(oldinventory, bs->inventory, sizeof(oldinventory));
	//armor
	bs->inventory[INVENTORY_ARMOR] = bs->cur_ps.stats[STAT_ARMOR];
	//weapons
	bs->inventory[INVENTORY_KNIFE] = (bs->cur_ps.stats[STAT_WEAPONS] & (1 << WP_KNIFE))*bs->cur_ps.ammo[WP_KNIFE];
	bs->inventory[INVENTORY_PEACEMAKER] = (bs->cur_ps.stats[STAT_WEAPONS] & (1 << WP_PEACEMAKER))*bs->cur_ps.ammo[WP_PEACEMAKER];
	bs->inventory[INVENTORY_REM58] = (bs->cur_ps.stats[STAT_WEAPONS] & (1 << WP_REM58))*bs->cur_ps.ammo[WP_REM58];
	bs->inventory[INVENTORY_SCHOFIELD] = (bs->cur_ps.stats[STAT_WEAPONS] & (1 << WP_SCHOFIELD))*bs->cur_ps.ammo[WP_SCHOFIELD];
	bs->inventory[INVENTORY_WINCHESTER66] = (bs->cur_ps.stats[STAT_WEAPONS] & (1 << WP_WINCHESTER66))*bs->cur_ps.ammo[WP_WINCHESTER66];
	bs->inventory[INVENTORY_LIGHTNING] = (bs->cur_ps.stats[STAT_WEAPONS] & (1 << WP_LIGHTNING))*bs->cur_ps.ammo[WP_LIGHTNING];
	bs->inventory[INVENTORY_VANCLEEF] = (bs->cur_ps.stats[STAT_WEAPONS] & (1 << WP_VANCLEEF))*bs->cur_ps.ammo[WP_VANCLEEF];
	bs->inventory[INVENTORY_SPENCER] = (bs->cur_ps.stats[STAT_WEAPONS] & (1 << WP_SPENCER))*bs->cur_ps.ammo[WP_SPENCER];
	bs->inventory[INVENTORY_WINCH97] = (bs->cur_ps.stats[STAT_WEAPONS] & (1 << WP_WINCH97))*bs->cur_ps.ammo[WP_LIGHTNING];
	bs->inventory[INVENTORY_SHARPS] = (bs->cur_ps.stats[STAT_WEAPONS] & (1 << WP_SHARPS))*bs->cur_ps.ammo[WP_SHARPS];
	bs->inventory[INVENTORY_REMGAUGE] = (bs->cur_ps.stats[STAT_WEAPONS] & (1 << WP_REMINGTON_GAUGE))*bs->cur_ps.ammo[WP_REMINGTON_GAUGE];
	bs->inventory[INVENTORY_SAWEDOFF] = (bs->cur_ps.stats[STAT_WEAPONS] & (1 << WP_KNIFE))*bs->cur_ps.ammo[WP_SAWEDOFF];
	bs->inventory[INVENTORY_GATLING] = (bs->cur_ps.stats[STAT_WEAPONS] & (1 << WP_GATLING))*bs->cur_ps.ammo[WP_GATLING];
	bs->inventory[INVENTORY_DYNAMITE] = (bs->cur_ps.stats[STAT_WEAPONS] & (1 << WP_DYNAMITE))*bs->cur_ps.ammo[WP_DYNAMITE];
	bs->inventory[INVENTORY_MOLOTOV] = (bs->cur_ps.stats[STAT_WEAPONS] & (1 << WP_MOLOTOV))*bs->cur_ps.ammo[WP_MOLOTOV];

	//ammo
	bs->inventory[INVENTORY_BULLETS] = bs->cur_ps.ammo[WP_BULLETS_CLIP];
	bs->inventory[INVENTORY_SHELLS] = bs->cur_ps.ammo[WP_SHELLS_CLIP];
	bs->inventory[INVENTORY_SHARPS_AMMO] = bs->cur_ps.ammo[WP_SHARPS_CLIP];
	bs->inventory[INVENTORY_GATLING_AMMO] = bs->cur_ps.ammo[WP_GATLING_CLIP];
	bs->inventory[INVENTORY_CART] = bs->cur_ps.ammo[WP_CART_CLIP];

	//powerups
	bs->inventory[INVENTORY_HEALTH] = bs->cur_ps.stats[STAT_HEALTH];
	bs->inventory[INVENTORY_BELT] = bs->cur_ps.powerups[PW_BELT];
	bs->inventory[INVENTORY_MONEY] = bs->cur_ps.powerups[PW_GOLD];
	bs->inventory[INVENTORY_SCOPE] = bs->cur_ps.powerups[PW_SCOPE];
	BotCheckItemPickup(bs, oldinventory);
}

/*
==================
BotUpdateBattleInventory
==================
*/
void BotUpdateBattleInventory(bot_state_t *bs, int enemy) {
	vec3_t dir;
	aas_entityinfo_t entinfo;

	BotEntityInfo(enemy, &entinfo);
	VectorSubtract(entinfo.origin, bs->origin, dir);
	bs->inventory[ENEMY_HEIGHT] = (int) dir[2];
	dir[2] = 0;
	bs->inventory[ENEMY_HORIZONTAL_DIST] = (int) VectorLength(dir);
	//FIXME: add num visible enemies and num visible team mates to the inventory
}

/*
==================
BotBattleUseItems
==================
*/
void BotBattleUseItems(bot_state_t *bs) {
}

/*
==================
BotSetTeleportTime
==================
*/
void BotSetTeleportTime(bot_state_t *bs) {
	if ((bs->cur_ps.eFlags ^ bs->last_eFlags) & EF_TELEPORT_BIT) {
		bs->teleport_time = FloatTime();
	}
	bs->last_eFlags = bs->cur_ps.eFlags;
}

/*
==================
BotIsDead
==================
*/
qboolean BotIsDead(bot_state_t *bs) {
	return (bs->cur_ps.pm_type == PM_DEAD);
}

/*
==================
BotIsObserver
==================
*/
qboolean BotIsObserver(bot_state_t *bs) {
	char buf[MAX_INFO_STRING];
	if (bs->cur_ps.pm_type == PM_SPECTATOR) return qtrue;
	trap_GetConfigstring(CS_PLAYERS+bs->client, buf, sizeof(buf));
	if (atoi(Info_ValueForKey(buf, "t")) == TEAM_SPECTATOR) return qtrue;
	return qfalse;
}

/*
==================
BotIntermission
==================
*/
qboolean BotIntermission(bot_state_t *bs) {
	//NOTE: we shouldn't be looking at the game code...
	if (level.intermissiontime) return qtrue;
	return (bs->cur_ps.pm_type == PM_FREEZE || bs->cur_ps.pm_type == PM_INTERMISSION);
}

/*
==================
BotInLavaOrSlime
==================
*/
qboolean BotInLavaOrSlime(bot_state_t *bs) {
	vec3_t feet;

	VectorCopy(bs->origin, feet);
	feet[2] -= 23;
	return (bx.aas.AAS_PointContents(feet) & (CONTENTS_LAVA|CONTENTS_SLIME));
}

/*
==================
BotCreateWayPoint
==================
*/
bot_waypoint_t *BotCreateWayPoint(char *name, vec3_t origin, int areanum) {
	bot_waypoint_t *wp;
	vec3_t waypointmins = {-8, -8, -8}, waypointmaxs = {8, 8, 8};

	wp = botai_freewaypoints;
	if ( !wp ) {
		BotAI_Print( PRT_WARNING, "BotCreateWayPoint: Out of waypoints\n" );
		return NULL;
	}
	botai_freewaypoints = botai_freewaypoints->next;

	Q_strncpyz( wp->name, name, sizeof(wp->name) );
	VectorCopy(origin, wp->goal.origin);
	VectorCopy(waypointmins, wp->goal.mins);
	VectorCopy(waypointmaxs, wp->goal.maxs);
	wp->goal.areanum = areanum;
	wp->next = NULL;
	wp->prev = NULL;
	return wp;
}

/*
==================
BotFindWayPoint
==================
*/
bot_waypoint_t *BotFindWayPoint(bot_waypoint_t *waypoints, char *name) {
	bot_waypoint_t *wp;

	for (wp = waypoints; wp; wp = wp->next) {
		if (!Q_stricmp(wp->name, name)) return wp;
	}
	return NULL;
}

/*
==================
BotFreeWaypoints
==================
*/
void BotFreeWaypoints(bot_waypoint_t *wp) {
	bot_waypoint_t *nextwp;

	for (; wp; wp = nextwp) {
		nextwp = wp->next;
		wp->next = botai_freewaypoints;
		botai_freewaypoints = wp;
	}
}

/*
==================
BotInitWaypoints
==================
*/
void BotInitWaypoints(void) {
	int i;

	botai_freewaypoints = NULL;
	for (i = 0; i < MAX_WAYPOINTS; i++) {
		botai_waypoints[i].next = botai_freewaypoints;
		botai_freewaypoints = &botai_waypoints[i];
	}
}

/*
==================
TeamPlayIsOn
==================
*/
int TeamPlayIsOn(void) {
	return ( gametype >= GT_TEAM );
}

/*
==================
BotAggression
==================
*/
float BotAggression(bot_state_t *bs) {
	//if the bot has quad
	if (bs->inventory[INVENTORY_ARMOR]) {
		//if the bot is not holding the gauntlet or the enemy is really nearby
		if (bs->weaponnum != WP_KNIFE ||
			bs->inventory[ENEMY_HORIZONTAL_DIST] < 80) {
			return 70;
		}
	}
	//if the enemy is located way higher than the bot
	if (bs->inventory[ENEMY_HEIGHT] > 200) return 0;
	//if the bot is very low on health
	if (bs->inventory[INVENTORY_HEALTH] < 60) return 0;
	//if the bot is low on health
	if (bs->inventory[INVENTORY_HEALTH] < 80) {
		//if the bot has insufficient armor
		if (bs->inventory[INVENTORY_ARMOR] < 40) return 0;
	}
	//if the bot can use the sharps
	if (bs->inventory[INVENTORY_SHARPS] > 0) return 100;

	//if the bot can use the lightning
	if (bs->inventory[INVENTORY_LIGHTNING] > 0) return 95;

	//if the bot can use the peacemaker
	if (bs->inventory[INVENTORY_PEACEMAKER] > 0) return 90;

	//if the bot can use the shotgun
	if (bs->inventory[INVENTORY_REMGAUGE] > 0) return 90;

	//if the bot can use the sawedoff
	if (bs->inventory[INVENTORY_SAWEDOFF] > 0) return 85;

	//if the bot can use the gatling
	if (bs->inventory[INVENTORY_GATLING] > 0) return 80;

	//if the bot can use the winchester 66
	if (bs->inventory[INVENTORY_WINCHESTER66] > 0) return 60;

	//if the bot can use the schofield
	if (bs->inventory[INVENTORY_SCHOFIELD] > 0) return 45;

	//if the bot can use the rem58
	if (bs->inventory[INVENTORY_REM58] > 0) return 40;

	//if the bot can use the dynamite
	if (bs->inventory[INVENTORY_DYNAMITE] > 0) return 45;

	if (bs->inventory[INVENTORY_MOLOTOV] > 0) return 40;

	//if the bot can use the dynamite
	if (bs->inventory[INVENTORY_KNIFE] > 1) return 45;

	//otherwise the bot is not feeling too good
	return 0;
}

/*
==================
BotFeelingBad
==================
*/
float BotFeelingBad(bot_state_t *bs) {
	if (bs->weaponnum == WP_KNIFE) {
		return 100;
	}
	if (bs->inventory[INVENTORY_HEALTH] < 40) {
		return 100;
	}
	if (bs->inventory[INVENTORY_HEALTH] < 60) {
		return 80;
	}
	return 0;
}

/*
==================
BotWantsToRetreat
==================
*/
int BotWantsToRetreat(bot_state_t *bs) {
	aas_entityinfo_t entinfo;
	// Tequila: Bot should retreat when it has the money bag in BR mode
	if (gametype == GT_BR) {
		if (BotBRCarryingMoneyBag(bs)) return qtrue;
	}
	if (BotAggression(bs) < 50)
		return qtrue;
	return qfalse;
}

/*
==================
BotWantsToChase
==================
*/
int BotWantsToChase(bot_state_t *bs) {
	// a sniper stays on its spot
	if (bs->sniper_spot) return qfalse;
	// Tequila: Bot should not chase when it has the money bag in BR mode
	if (gametype == GT_BR) {
		if (BotBRCarryingMoneyBag(bs)) return qfalse;
	}
	// an enemy out of sight is chased: before, only with BotAggression above 50 (not below 60
	// health, nor with a Schofield or Remington 58 only), and the others went back to their long
	// term goal, so most fights ended after about 2 s and began anew with the reaction time.
	// Wounded and reloading bots take cover before this is asked (AINode_Battle_Fight)
	return qtrue;
}

/*
==================
BotWantsToHelp
==================
*/
int BotWantsToHelp(bot_state_t *bs) {
	return qtrue;
}

/*
==================
BotCanAndWantsToRocketJump
==================
*/

/*
==================
BotHasPersistantPowerupAndWeapon
==================
*/

/*
==================
BotGoCamp
==================
*/
void BotGoCamp(bot_state_t *bs, bot_goal_t *goal) {
	float camper;

	bs->decisionmaker = bs->client;
	//set message time to zero so bot will NOT show any message
	bs->teammessage_time = 0;
	//set the ltg type
	bs->ltgtype = LTG_CAMP;
	//set the team goal
	memcpy(&bs->teamgoal, goal, sizeof(bot_goal_t));
	//get the team goal time
	camper = bx.ai.Characteristic_BFloat(bs->character, CHARACTERISTIC_CAMPER, 0, 1);
	if (camper > 0.99) bs->teamgoal_time = FloatTime() + 99999;
	else bs->teamgoal_time = FloatTime() + 120 + 180 * camper + random() * 15;
	//set the last time the bot started camping
	bs->camp_time = FloatTime();
	//the teammate that requested the camping
	bs->teammate = 0;
	//do NOT type arrive message
	bs->arrive_time = 1;
}

/*
==================
Sniper spots

Bots with a rifle or the Sharps hold a spot with a long view and wait there for enemies, as
human riflemen do, and move on to another spot when no enemy has shown up for
SNIPER_HOLD_TIME seconds. The maps have no camp spots, so the spots come from the navigation
areas the first time a bot needs one: the areas from which a standing player sees furthest, at
least SNIPER_SPOT_GAP apart. Raised spots (roofs, balconies, reached by ladder too) and spots with
cover a step away count for more.
==================
*/
#define MAX_SNIPERSPOTS		24
#define SNIPER_SPOT_GAP		430		// about 15 m
#define SNIPER_MIN_VIEW		580		// about 20 m of mean view
#define SNIPER_HOLD_TIME	30		// seconds without an enemy in sight before moving on
#define SNIPER_TRAVEL_TIME	60		// seconds to reach a spot before giving it up

typedef struct {
	vec3_t	origin;		// where a player standing on the spot has its origin
	int		areanum;
	float	view;		// the mean distance a standing player sees from the spot
	float	score;		// view, more for height over the ground around and for cover a step away
} sniperspot_t;

static sniperspot_t sniperspots[MAX_SNIPERSPOTS];
static int numsniperspots = -1;		// -1 until searched

extern bot_state_t *botstates[MAX_CLIENTS];

static qboolean BotIsSniper(bot_state_t *bs) {
	int weapon = bs->cur_ps.weapon;
	return (weapon == WP_WINCHESTER66 || weapon == WP_LIGHTNING || weapon == WP_SPENCER ||
		weapon == WP_SHARPS) ? qtrue : qfalse;
}

// the mean distance a player standing at origin sees in 16 directions, up to BOT_SIGHT_RANGE
static float BotSpotView(const vec3_t origin) {
	vec3_t eye, end;
	trace_t tr;
	float sum = 0;

	VectorCopy(origin, eye);
	eye[2] += DEFAULT_VIEWHEIGHT;
	for (int i = 0; i < 16; i++) {
		float angle = i * M_PI / 8;
		VectorSet(end, eye[0] + cos(angle) * BOT_SIGHT_RANGE, eye[1] + sin(angle) * BOT_SIGHT_RANGE, eye[2]);
		trap_Trace(&tr, eye, nullptr, nullptr, end, ENTITYNUM_NONE, CONTENTS_SOLID);
		sum += tr.fraction * BOT_SIGHT_RANGE;
	}
	return sum / 16;
}

// how far a spot is above the ground around it: the mean drop, up to 384 units, 384 units out in
// 8 directions, as on a roof or a balcony
static float BotSpotHeight(const vec3_t origin) {
	float sum = 0;

	for (int i = 0; i < 8; i++) {
		vec3_t start, end;
		trace_t tr;

		VectorSet(start, origin[0] + cos(i * M_PI / 4) * 384, origin[1] + sin(i * M_PI / 4) * 384, origin[2]);
		VectorCopy(start, end);
		end[2] -= 1024;
		trap_Trace(&tr, start, nullptr, nullptr, end, ENTITYNUM_NONE, CONTENTS_SOLID);
		if (tr.startsolid || tr.fraction >= 1.0f)
			continue;
		sum += std::min(origin[2] + MINS_Z - tr.endpos[2], 384.0f);
	}
	return sum / 8;
}

// whether a player can step from the spot, 48 or 96 units, to where it sees less than half as far:
// behind a wall, a parapet or a window frame, to duck into
static qboolean BotSpotHasCover(const sniperspot_t &spot) {
	vec3_t mins = {-15, -15, MINS_Z}, maxs = {15, 15, 32};

	for (int r = 48; r <= 96; r += 48) {
		for (int i = 0; i < 8; i++) {
			vec3_t end, down;
			trace_t tr;

			VectorSet(end, spot.origin[0] + cos(i * M_PI / 4) * r, spot.origin[1] + sin(i * M_PI / 4) * r,
				spot.origin[2]);
			trap_Trace(&tr, spot.origin, mins, maxs, end, ENTITYNUM_NONE, MASK_PLAYERSOLID);
			if (tr.startsolid || tr.fraction < 1.0f)
				continue;
			VectorCopy(end, down);
			down[2] -= 64;
			trap_Trace(&tr, end, mins, maxs, down, ENTITYNUM_NONE, MASK_PLAYERSOLID);
			if (tr.startsolid || tr.fraction >= 1.0f)
				continue;		// no floor: a drop
			if (BotSpotView(tr.endpos) < spot.view / 2)
				return qtrue;
		}
	}
	return qfalse;
}

static void BotFindSniperSpots(void) {
	std::vector<sniperspot_t> candidates;
	aas_areainfo_t info;
	sniperspot_t spot;
	vec3_t down;
	trace_t tr;

	numsniperspots = 0;
	for (int area = 1; area < bx.aas.AAS_NumAreas(); area++) {
		if (!bx.aas.AAS_AreaInfo(area, &info)) continue;
		if (!(info.flags & AREA_GROUNDED) || !(info.presencetype & PRESENCE_NORMAL)) continue;
		if (info.contents & (AREACONTENTS_WATER | AREACONTENTS_LAVA | AREACONTENTS_SLIME |
				AREACONTENTS_DONOTENTER | AREACONTENTS_MOVER)) continue;
		if (!bx.aas.AAS_AreaReachability(area)) continue;
		// stand on the floor below the middle of the area
		VectorCopy(info.center, down);
		down[2] -= 512;
		trap_Trace(&tr, info.center, nullptr, nullptr, down, ENTITYNUM_NONE, CONTENTS_SOLID);
		if (tr.fraction == 1.0f || tr.startsolid) continue;
		VectorCopy(tr.endpos, spot.origin);
		spot.origin[2] -= MINS_Z - 1;
		spot.areanum = bx.aas.AAS_PointAreaNum(spot.origin);
		if (!spot.areanum) continue;
		spot.view = BotSpotView(spot.origin);
		if (spot.view < SNIPER_MIN_VIEW) continue;
		spot.score = spot.view * (1 + BotSpotHeight(spot.origin) / 384);
		if (BotSpotHasCover(spot)) spot.score *= 1.5f;
		candidates.push_back(spot);
	}
	std::sort(candidates.begin(), candidates.end(),
		[](const sniperspot_t &a, const sniperspot_t &b) { return a.score > b.score; });
	for (const sniperspot_t &candidate : candidates) {
		int i;
		for (i = 0; i < numsniperspots; i++) {
			if (DistanceSquared(candidate.origin, sniperspots[i].origin) < Square(SNIPER_SPOT_GAP)) break;
		}
		if (i < numsniperspots) continue;
		sniperspots[numsniperspots++] = candidate;
		if (numsniperspots == MAX_SNIPERSPOTS) break;
	}
	int high = 0, covered = 0;
	for (int i = 0; i < numsniperspots; i++) {
		if (BotSpotHeight(sniperspots[i].origin) > 64) high++;
		if (BotSpotHasCover(sniperspots[i])) covered++;
	}
	G_Printf("%d sniper spots, %d raised, %d with cover a step away\n", numsniperspots, high, covered);
}

// The search takes about a second on dm_fort: done at the map's first bot frame, while players
// still load, not when the first rifleman wants a spot mid-game
void BotInitSniperSpots(void) {
	if (numsniperspots < 0) BotFindSniperSpots();
}

// A rifleman who wants a spot asks for the ways to all of them, and the route planner builds a table
// for each it does not have: on dm_fort the first one stalled the server for 0.2 s. So every bot
// frame one spot's table is built, or kept from being the oldest and freed.
void BotKeepSniperRoutes(void) {
	static int next;

	if (numsniperspots < 2) return;
	next = (next + 1) % numsniperspots;
	const sniperspot_t &spot = sniperspots[next], &from = sniperspots[(next + 1) % numsniperspots];
	bx.aas.AAS_AreaTravelTimeToGoalArea(from.areanum, (float *)from.origin, spot.areanum, TFL_DEFAULT);
}

// the best spot, 1 + index, that no other bot holds: a long view, and not too far to walk
static int BotChooseSniperSpot(bot_state_t *bs) {
	int best = 0;
	float bestscore = 0;

	BotInitSniperSpots();
	for (int i = 0; i < numsniperspots; i++) {
		int j, traveltime;
		float score;

		if (i + 1 == bs->sniper_lastspot) continue;
		for (j = 0; j < MAX_CLIENTS; j++) {
			if (botstates[j] && botstates[j]->inuse && botstates[j] != bs &&
					botstates[j]->sniper_spot == i + 1) break;
		}
		if (j < MAX_CLIENTS) continue;
		traveltime = bx.aas.AAS_AreaTravelTimeToGoalArea(bs->areanum, bs->origin, sniperspots[i].areanum, bs->tfl);
		if (!traveltime) continue;
		// travel times are in hundredths of a second: a spot 10 s away counts half
		score = sniperspots[i].score / (1 + traveltime / 1000.0f);
		if (score > bestscore) {
			bestscore = score;
			best = i + 1;
		}
	}
	return best;
}

static int BotWantsToSnipe(bot_state_t *bs) {
	bot_goal_t goal = {};
	int spot;

	if (bs->ltgtype) return qfalse;
	spot = BotChooseSniperSpot(bs);
	if (!spot) return qfalse;
	VectorCopy(sniperspots[spot - 1].origin, goal.origin);
	goal.areanum = sniperspots[spot - 1].areanum;
	VectorSet(goal.mins, -8, -8, -8);
	VectorSet(goal.maxs, 8, 8, 8);
	BotGoCamp(bs, &goal);
	bs->ordered = qfalse;
	bs->teamgoal_time = FloatTime() + SNIPER_TRAVEL_TIME;
	bs->sniper_spot = spot;
	bs->sniper_arrive_time = 0;
	return qtrue;
}

/*
==================
BotSniperUpdate

Every frame: a sniper holds its spot until it has seen no enemy for SNIPER_HOLD_TIME seconds
since it arrived, and gives the spot up when it dies or changes to another weapon.
==================
*/
static void BotSniperUpdate(bot_state_t *bs) {
	if (!bs->sniper_spot) return;
	if (bs->ltgtype != LTG_CAMP || !BotIsSniper(bs) || BotIsDead(bs)) {
		if (bs->ltgtype == LTG_CAMP) bs->ltgtype = 0;
		bs->sniper_lastspot = bs->sniper_spot;
		bs->sniper_spot = 0;
		return;
	}
	if (bs->enemy >= 0 && bs->enemyvisible_time > FloatTime() - 1) {
		bs->sniper_contact_time = FloatTime();
	}
	if (!bs->sniper_arrive_time) {
		if (DistanceSquared(bs->origin, sniperspots[bs->sniper_spot - 1].origin) < Square(60)) {
			bs->sniper_arrive_time = FloatTime();
		}
		return;
	}
	bs->teamgoal_time = std::max(bs->sniper_arrive_time, bs->sniper_contact_time) + SNIPER_HOLD_TIME;
}

/*
==================
BotWantsToCamp
==================
*/
int BotWantsToCamp(bot_state_t *bs) {
	float camper;
	int cs, traveltime, besttraveltime;
	bot_goal_t goal, bestgoal;

	if (BotIsSniper(bs)) return BotWantsToSnipe(bs);

	camper = bx.ai.Characteristic_BFloat(bs->character, CHARACTERISTIC_CAMPER, 0, 1);
	if (camper < 0.1) return qfalse;
	//if the bot has a team goal
	if (bs->ltgtype == LTG_TEAMHELP ||
			bs->ltgtype == LTG_TEAMACCOMPANY ||
			bs->ltgtype == LTG_DEFENDKEYAREA ||
			bs->ltgtype == LTG_GETFLAG ||
			bs->ltgtype == LTG_RUSHBASE ||
			bs->ltgtype == LTG_CAMP ||
			bs->ltgtype == LTG_CAMPORDER ||
			bs->ltgtype == LTG_PATROL) {
		return qfalse;
	}
	//if camped recently
	if (bs->camp_time > FloatTime() - 60 + 300 * (1-camper)) return qfalse;
	//
	if (random() > camper) {
		bs->camp_time = FloatTime();
		return qfalse;
	}
	//if the bot isn't healthy enough
	if (BotAggression(bs) < 50) return qfalse;
	if ((!bs->inventory[INVENTORY_SHARPS] || bs->inventory[INVENTORY_SHARPS_AMMO] < 5) &&
		(bs->inventory[INVENTORY_LIGHTNING] < 8) &&
		(bs->inventory[INVENTORY_WINCHESTER66] < 8) &&
		(bs->inventory[INVENTORY_GATLING] <= 0 || !bs->inventory[INVENTORY_GATLING_AMMO])){
		return qfalse;
	}
	//find the closest camp spot
	besttraveltime = 99999;
	for (cs = bx.ai.BotGetNextCampSpotGoal(0, &goal); cs; cs = bx.ai.BotGetNextCampSpotGoal(cs, &goal)) {
		traveltime = bx.aas.AAS_AreaTravelTimeToGoalArea(bs->areanum, bs->origin, goal.areanum, TFL_DEFAULT);
		if (traveltime && traveltime < besttraveltime) {
			besttraveltime = traveltime;
			memcpy(&bestgoal, &goal, sizeof(bot_goal_t));
		}
	}
	if (besttraveltime > 150) return qfalse;
	//ok found a camp spot, go camp there
	BotGoCamp(bs, &bestgoal);
	bs->ordered = qfalse;
	//
	return qtrue;
}

/*
==================
BotDontAvoid
==================
*/
void BotDontAvoid(bot_state_t *bs, char *itemname) {
	bot_goal_t goal;
	int num;

	num = bx.ai.BotGetLevelItemGoal(-1, itemname, &goal);
	while(num >= 0) {
		bx.ai.BotRemoveFromAvoidGoals(bs->gs, goal.number);
		num = bx.ai.BotGetLevelItemGoal(num, itemname, &goal);
	}
}

/*
==================
BotGoForPowerups
==================
*/

/*
==================
BotRoamGoal
==================
*/
void BotRoamGoal(bot_state_t *bs, vec3_t goal) {
	int pc, i;
	float len, rnd;
	vec3_t dir, bestorg, belowbestorg;
	bsp_trace_t trace;

	for (i = 0; i < 10; i++) {
		//start at the bot origin
		VectorCopy(bs->origin, bestorg);
		rnd = random();
		if (rnd > 0.25) {
			//add a random value to the x-coordinate
			if (random() < 0.5) bestorg[0] -= 800 * random() + 100;
			else bestorg[0] += 800 * random() + 100;
		}
		if (rnd < 0.75) {
			//add a random value to the y-coordinate
			if (random() < 0.5) bestorg[1] -= 800 * random() + 100;
			else bestorg[1] += 800 * random() + 100;
		}
		//add a random value to the z-coordinate (NOTE: 48 = maxjump?)
		bestorg[2] += 2 * 48 * crandom();
		//trace a line from the origin to the roam target
		BotAI_Trace(&trace, bs->origin, NULL, NULL, bestorg, bs->entitynum, MASK_SOLID);
		//direction and length towards the roam target
		VectorSubtract(trace.endpos, bs->origin, dir);
		len = VectorNormalize(dir);
		//if the roam target is far away enough
		if (len > 200) {
			//the roam target is in the given direction before walls
			VectorScale(dir, len * trace.fraction - 40, dir);
			VectorAdd(bs->origin, dir, bestorg);
			//get the coordinates of the floor below the roam target
			belowbestorg[0] = bestorg[0];
			belowbestorg[1] = bestorg[1];
			belowbestorg[2] = bestorg[2] - 800;
			BotAI_Trace(&trace, bestorg, NULL, NULL, belowbestorg, bs->entitynum, MASK_SOLID);
			//
			if (!trace.startsolid) {
				trace.endpos[2]++;
				pc = trap_PointContents(trace.endpos, bs->entitynum);
				if (!(pc & (CONTENTS_LAVA | CONTENTS_SLIME))) {
					VectorCopy(bestorg, goal);
					return;
				}
			}
		}
	}
	VectorCopy(bestorg, goal);
}

/*
==================
BotMoveInDir

Moves the bot towards the point distance away in direction, as far as a player can walk there in a
straight line (a trace with a crouching player's box, its bottom 18 units up for steps; players
are not in the way). Returns false, blocked, when that is less than BOT_DIR_MIN. The goal carries the area of that point: botlib routes to the goal's area and heads
for the point itself only inside it, so with the enemy's area, as before, every fight move (backing
off, strafing, keeping off a shotgun) walked the bot towards its enemy unless both stood in one area.
Where the point has no area, botlib's BotMoveInDirection walks the direction.
==================
*/
#define BOT_DIR_MIN 40

int BotMoveInDir(bot_moveresult_t *moveresult, bot_state_t *bs, vec3_t direction, int distance, int movetype, int tfl) {
	vec3_t end, mins = {-15, -15, -24 + 18}, maxs = {15, 15, 16};
	bsp_trace_t trace;
	bot_goal_t goal;

	*moveresult = {};
	direction[2] = 0;
	if (VectorNormalize(direction) < 0.01f)
		return qfalse;
	VectorCopy(direction, bs->move_wish);
	bs->move_wish_time = level.time;
	VectorMA(bs->origin, distance, direction, end);
	BotAI_Trace(&trace, bs->origin, mins, maxs, end, bs->entitynum, MASK_SOLID | CONTENTS_PLAYERCLIP);
	if (trace.startsolid || trace.fraction * distance < BOT_DIR_MIN) {
		moveresult->blocked = qtrue;
		return qfalse;
	}
	//initialize the movement state
	BotSetupForMovement(bs);
	const int areanum = BotPointAreaNum(trace.endpos);
	if (!areanum) {
		if (!bx.ai.BotMoveInDirection(bs->ms, direction, 400, movetype)) {
			moveresult->blocked = qtrue;
			return qfalse;
		}
		return qtrue;
	}
	goal = {};
	goal.entitynum = bs->enemy;
	goal.areanum = areanum;
	VectorCopy(trace.endpos, goal.origin);
	VectorSet(goal.mins, -8, -8, -8);
	VectorSet(goal.maxs, 8, 8, 8);
	//move towards the goal
	bx.ai.BotMoveToGoal(moveresult, bs->ms, &goal, tfl);
	return !moveresult->blocked;
}

static qboolean IsShotgun(int weapon) {
	return weapon == WP_SAWEDOFF || weapon == WP_REMINGTON_GAUGE || weapon == WP_WINCH97 ? qtrue : qfalse;
}

// whether the bot, with a pistol or a rifle, keeps out of the reach of an enemy's shotgun
static qboolean BotKeepsOffShotgun(bot_state_t *bs, int enemyweapon) {
	const int weapon = bs->cur_ps.weapon;

	if (!(bot_keepoff.integer == 1 || (bot_keepoff.integer == 2 && !(bs->client & 1))))
		return qfalse;
	return enemyweapon && IsShotgun(enemyweapon) && (bg_weaponlist[weapon].wp_sort == WPS_PISTOL ||
		bg_weaponlist[weapon].wp_sort == WPS_GUN) && !IsShotgun(weapon) && weapon != WP_GATLING ?
		qtrue : qfalse;
}

/*
==================
BotFightingBand

The distances a bot keeps to its enemy with a weapon, in units (about 29 a metre): it moves
in when further away than *maxdist and backs off when nearer than *mindist. They follow the real
effective ranges of the guns, so riflemen hold whatever distance the map gives them.
Against an enemy with a shotgun, pistols and rifles keep at least BOT_SHOTGUN_KEEPOFF and back off
mostly straight (BotAttackMove): before, a dual-pistol bot backed off diagonally while it strafed,
and the shotgun walked straight in. A bot that fans its pistol in g_balanceTest moves in to fanning
distance instead.
==================
*/
static void BotFightingBand(bot_state_t *bs, int enemyweapon, float *mindist, float *maxdist) {
	const int weapon = bs->cur_ps.weapon;

	if (g_balanceTest.integer && g_entities[bs->client].client->balanceFan &&
		bg_weaponlist[weapon].wp_sort == WPS_PISTOL && !bs->cur_ps.weapon2) {
		*mindist = 60;			// about 2 to 7 m
		*maxdist = 200;
		return;
	}
	switch (weapon) {
	case WP_KNIFE:
		*mindist = *maxdist = 30;
		break;
	case WP_SAWEDOFF:			// in to about 5 m
		*mindist = 100;
		*maxdist = 145;
		break;
	case WP_REMINGTON_GAUGE:	// in to about 10 m
	case WP_WINCH97:
		*mindist = 200;
		*maxdist = 290;
		break;
	case WP_REM58:				// 10 to 25 m, one pistol or two
	case WP_SCHOFIELD:
	case WP_PEACEMAKER:
	case WP_VANCLEEF:
		*mindist = 290;
		*maxdist = 720;
		break;
	case WP_WINCHESTER66:		// back off below 30 m, never move in
	case WP_LIGHTNING:
	case WP_SPENCER:
	case WP_GATLING:
		*mindist = 870;
		*maxdist = 1e9f;
		break;
	case WP_SHARPS:				// back off below 50 m, never move in
		*mindist = 1450;
		*maxdist = 1e9f;
		break;
	case WP_DYNAMITE:			// outside the blast, within a throw: about 11 to 16.5 m
		*mindist = BOT_DYNAMITE_MIN;
		*maxdist = BOT_THROW_MAX;
		break;
	default:					// molotov: about 7 to 16.5 m
		*mindist = BOT_MOLOTOV_MIN;
		*maxdist = BOT_THROW_MAX;
		break;
	}
	// a pistol or a rifle against a shotgun: out of its reach (full pellet damage up to about
	// 12 m), never in. A single pistol that fans in g_balanceTest moves in, above
	if (BotKeepsOffShotgun(bs, enemyweapon)) {
		*mindist = std::max(*mindist, (float)BOT_SHOTGUN_KEEPOFF);
		*maxdist = std::max(*maxdist, *mindist + 150);
	}
}

/*
==================
BotLoadoutName, BotLogDecisions

bot_decisionlog 1 (default 0) writes what bots decide to the game log, for tools/bot_decisions.py:
BotNode: <client> <node> <reason>  each change of AI node (BotRecordNodeSwitch)
BotEnemy: <client> <enemy> <distance m> <weapon> <enemy's weapon> <visible 0|1>  each new enemy
BotState: <client> <node> <weapon> <health> <rounds loaded> <reloading 0|1> <enemy or -1>
	<enemy's weapon> <distance m> <visible 0|1> <bot_keepoff applies 0|1> <band from m> <band to m>
	<movement> <speed away from the enemy u/s> <speed u/s> <goal>  once a second
BotFight: <client> <enemy> <weapon> <enemy's weapon> <band from m> <band to m> <distance at the start m>
	<at the end m> <seconds> <% of the time nearer than the band> <% in it> <% beyond it>
	<mean speed towards the enemy u/s, - away> <% in other AI nodes than battle fight> <outcome: died,
	enemy_died (by anyone), switched (to another enemy), lost (no enemy)> <movement:% of the time>...  each fight,
	from taking on an enemy to the end; band and weapons as at the start, the times by the band of
	each frame
bot_decisionlog 2 adds, for short test rounds, one line per bot and frame:
BotTrace: <client> <node> <weapon held> <weapon wanted> <why: BotChooseWeapon, BotRangeWeapon>
	<weapon state> <rounds loaded> <guns carried name:loaded/reserve,...> <enemy or -1> <distance m>
	<band from m> <band to m> <movement> <moved: BotMoveInDir this frame, or -> <that direction
	towards the enemy, -1 to 1> <speed towards the enemy u/s> <speed u/s> <fire: fire, or what
	stopped BotCheckAttack (reload, reaction, throttle, fov, wall, shotgun_range ...), - not checked>
	<the last command: forward, right, up -127..127> <walking 0|1> <ducked 0|1> <on the ground 0|1>
A weapon is its weapons file name, "2x" first for two pistols, "fan-" first for a pistol fanned in
g_balanceTest. The band is the distance BotFightingBand keeps to the enemy. The movement is what
battle fight did in the bot's last frame there: keepoff (backing off by bot_keepoff), back, in, hold
(strafing in its band), strays (turned back to cover), blocked (first direction failed), stuck,
knife, air, chase, nearcover, ladder, gatling, cover (out of rounds, to cover), retreat (wounded, to
cover, BotRetreatGoal), danger (away from dynamite), avoid; "-" in other nodes. Spaces in nodes and goals become underscores.
==================
*/
static std::string BotLoadoutName(int client) {
	const gclient_t *cl = g_entities[client].client;
	const char *name = BG_WeaponConfigName(cl->ps.weapon);
	std::string label = name ? name : "none";
	if (cl->ps.weapon2)
		return "2x" + label;
	if (cl->balanceFan && bg_weaponlist[cl->ps.weapon].wp_sort == WPS_PISTOL)
		return "fan-" + label;
	return label;
}

static std::string BotLogWord(const char *s) {
	std::string w = s && *s ? s : "-";
	for (char &c : w)
		if (c == ' ')
			c = '_';
	return w;
}

static void BotEndFight(bot_state_t *bs, const char *outcome) {
	const int ms = bs->fight_last - bs->fight_start;
	bs->fight_start = 0;
	if (ms <= 0)
		return;
	const float m = 0.0346f;
	std::string moves;
	for (int i = 0; i < 8 && bs->fight_move[i]; i++)
		moves += va(" %s:%d", bs->fight_move[i], bs->fight_move_ms[i] * 100 / ms);
	G_LogPrintf("BotFight: %d %d %s %s %.1f %.1f %.1f %.1f %.1f %d %d %d %.0f %d %s%s\n", bs->client,
		bs->log_enemy, bs->fight_weapon, bs->fight_eweapon, bs->fight_band0 * m,
		std::min(bs->fight_band1, 99999.0f) * m, bs->fight_dist0 * m, bs->fight_dist1 * m, ms / 1000.0f,
		bs->fight_near * 100 / ms, bs->fight_in * 100 / ms, bs->fight_far * 100 / ms,
		bs->fight_closing / ms, bs->fight_other_ms * 100 / ms, outcome, moves.c_str());
}

// the fight against the current enemy, every frame: see BotFight in BotLogDecisions
static void BotLogFight(bot_state_t *bs, const gentity_t *enemy) {
	const bool dead = bs->cur_ps.stats[STAT_HEALTH] <= 0;
	if (bs->fight_start) {
		const gentity_t *old = bs->log_enemy >= 0 ? &g_entities[bs->log_enemy] : nullptr;
		const bool olddead = old && old->client && old->client->ps.stats[STAT_HEALTH] <= 0;
		if (dead)
			BotEndFight(bs, "died");
		else if (olddead)
			BotEndFight(bs, "enemy_died");
		else if (!enemy)
			BotEndFight(bs, "lost");
		else if (bs->enemy != bs->log_enemy)
			BotEndFight(bs, "switched");
	}
	if (!enemy || dead || enemy->client->ps.stats[STAT_HEALTH] <= 0)
		return;
	aas_entityinfo_t entinfo;
	BotEntityInfo(bs->enemy, &entinfo);
	float mindist, maxdist;
	BotFightingBand(bs, entinfo.weapon, &mindist, &maxdist);
	const float dist = Distance(bs->origin, enemy->r.currentOrigin);
	if (!bs->fight_start) {
		bs->fight_start = bs->fight_last = level.time;
		bs->fight_dist0 = dist;
		bs->fight_band0 = mindist;
		bs->fight_band1 = maxdist;
		Q_strncpyz(bs->fight_weapon, BotLoadoutName(bs->client).c_str(), sizeof(bs->fight_weapon));
		Q_strncpyz(bs->fight_eweapon, BotLoadoutName(bs->enemy).c_str(), sizeof(bs->fight_eweapon));
		bs->fight_near = bs->fight_in = bs->fight_far = bs->fight_other_ms = 0;
		bs->fight_closing = 0;
		memset(bs->fight_move, 0, sizeof(bs->fight_move));
		memset(bs->fight_move_ms, 0, sizeof(bs->fight_move_ms));
	}
	const int dt = level.time - bs->fight_last;
	bs->fight_last = level.time;
	bs->fight_dist1 = dist;
	if (dt <= 0)
		return;
	(dist < mindist ? bs->fight_near : dist > maxdist ? bs->fight_far : bs->fight_in) += dt;
	vec3_t dir;
	VectorSubtract(enemy->r.currentOrigin, bs->origin, dir);
	dir[2] = 0;
	VectorNormalize(dir);
	bs->fight_closing += DotProduct(bs->cur_ps.velocity, dir) * dt;
	if (!bs->ainodename || Q_stricmp(bs->ainodename, "battle fight") || !bs->move_path) {
		bs->fight_other_ms += dt;
		return;
	}
	for (int i = 0; i < 8; i++) {
		if (!bs->fight_move[i] || !strcmp(bs->fight_move[i], bs->move_path)) {
			bs->fight_move[i] = bs->move_path;
			bs->fight_move_ms[i] += dt;
			break;
		}
	}
}

// bot_decisionlog 2: one BotTrace line per bot and frame, see BotLogDecisions
static void BotLogTrace(bot_state_t *bs, const gentity_t *enemy) {
	static const char *const states[] = {"ready", "raising", "dropping", "firing", "reloading", "jumping"};
	const playerState_t *ps = &bs->cur_ps;
	std::string guns;
	for (int w = WP_KNIFE + 1; w < WP_NUM_WEAPONS; w++) {
		if (!(ps->stats[STAT_WEAPONS] & (1 << w)))
			continue;
		const char *name = BG_WeaponConfigName(w);
		const int clip = bg_weaponlist[w].clip;
		guns += va("%s%s:%d/%d", guns.empty() ? "" : ",", name ? name : va("%d", w), ps->ammo[w],
			clip > 0 && clip < MAX_WEAPONS ? ps->ammo[clip] : 0);
	}
	float dist = -1, mindist = -1, maxdist = -1, wish = 0, toward = 0;
	if (enemy) {
		aas_entityinfo_t entinfo;
		BotEntityInfo(bs->enemy, &entinfo);
		BotFightingBand(bs, entinfo.weapon, &mindist, &maxdist);
		dist = Distance(bs->origin, enemy->r.currentOrigin);
		vec3_t dir;
		VectorSubtract(enemy->r.currentOrigin, bs->origin, dir);
		dir[2] = 0;
		VectorNormalize(dir);
		toward = DotProduct(ps->velocity, dir);
		if (bs->move_wish_time == level.time)
			wish = DotProduct(bs->move_wish, dir);
	}
	const float m = 0.0346f;
	const usercmd_t *cmd = &g_entities[bs->client].client->pers.cmd;
	G_LogPrintf("BotTrace: %d %s %s %s %s %s %d %s %d %.1f %.1f %.1f %s %s %.2f %.0f %.0f %s %d %d %d %d %d %d\n", bs->client,
		BotLogWord(bs->ainodename).c_str(), BotLoadoutName(bs->client).c_str(),
		BotWeaponLogName(bs->weaponnum).c_str(), bs->weapon_why ? bs->weapon_why : "-",
		ps->weaponstate >= 0 && ps->weaponstate <= WEAPON_JUMPING ? states[ps->weaponstate] : "?",
		ps->ammo[ps->weapon] + (ps->weapon2 ? ps->ammo[ps->weapon2] : 0), guns.empty() ? "-" : guns.c_str(),
		enemy ? bs->enemy : -1, dist * m, mindist * m, std::min(maxdist, 99999.0f) * m,
		BotLogWord(bs->ainodename && !Q_stricmp(bs->ainodename, "battle fight") ? bs->move_path : nullptr).c_str(),
		bs->move_wish_time == level.time ? "moved" : "-", wish, toward, VectorLength(ps->velocity),
		bs->fire_why ? bs->fire_why : "-", cmd->forwardmove, cmd->rightmove, cmd->upmove,
		usercmdButtonPressed(cmd->buttons, BTN_WALKING) ? 1 : 0, ps->pm_flags & PMF_DUCKED ? 1 : 0,
		ps->groundEntityNum == ENTITYNUM_NONE ? 0 : 1);
}

static void BotLogDecisions(bot_state_t *bs) {
	if (!bot_decisionlog.integer) {
		bs->fight_start = 0;
		return;
	}
	const gentity_t *enemy = bs->enemy >= 0 && bs->enemy < MAX_CLIENTS && g_entities[bs->enemy].inuse &&
		g_entities[bs->enemy].client ? &g_entities[bs->enemy] : nullptr;
	BotLogFight(bs, enemy);
	if (bot_decisionlog.integer >= 2)
		BotLogTrace(bs, enemy);
	const bool newenemy = enemy && bs->enemy != bs->log_enemy;
	bs->log_enemy = enemy ? bs->enemy : -1;
	if (!newenemy && level.time - bs->log_state_time < 1000)
		return;
	const float dist = enemy ? Distance(bs->origin, enemy->r.currentOrigin) : -1;
	const int visible = enemy && BotEntityVisible(bs->entitynum, bs->eye, bs->viewangles, 360, bs->enemy) > 0;
	if (newenemy)
		G_LogPrintf("BotEnemy: %d %d %.1f %s %s %d\n", bs->client, bs->enemy, dist * 0.0346f,
			BotLoadoutName(bs->client).c_str(), BotLoadoutName(bs->enemy).c_str(), visible);
	if (level.time - bs->log_state_time < 1000)
		return;
	bs->log_state_time = level.time;
	const playerState_t *ps = &bs->cur_ps;
	int keepoff = 0;
	float mindist = -1, maxdist = -1, away = 0;
	if (enemy) {
		aas_entityinfo_t entinfo;
		BotEntityInfo(bs->enemy, &entinfo);
		keepoff = BotKeepsOffShotgun(bs, entinfo.weapon);
		BotFightingBand(bs, entinfo.weapon, &mindist, &maxdist);
		vec3_t dir;
		VectorSubtract(bs->origin, enemy->r.currentOrigin, dir);
		dir[2] = 0;
		VectorNormalize(dir);
		away = DotProduct(ps->velocity, dir);
	}
	bot_goal_t goal;
	char goalname[64] = "";
	if (bx.ai.BotGetTopGoal(bs->gs, &goal))
		bx.ai.BotGoalName(goal.number, goalname, sizeof(goalname));
	const bool reloading = ps->weaponstate == WEAPON_RELOADING ||
		(ps->weapon2 && ps->weapon2state == WEAPON_RELOADING);
	const bool fighting = bs->ainodename && !Q_stricmp(bs->ainodename, "battle fight");
	// after the goal: what the bot stands on (a client: on a player's head) and where it is
	G_LogPrintf("BotState: %d %s %s %d %d %d %d %s %.1f %d %d %.1f %.1f %s %.0f %.0f %s %d %s\n", bs->client,
		BotLogWord(bs->ainodename).c_str(), BotLoadoutName(bs->client).c_str(), ps->stats[STAT_HEALTH],
		ps->ammo[ps->weapon] + (ps->weapon2 ? ps->ammo[ps->weapon2] : 0), reloading ? 1 : 0,
		enemy ? bs->enemy : -1, enemy ? BotLoadoutName(bs->enemy).c_str() : "-", dist * 0.0346f, visible,
		keepoff, mindist * 0.0346f, std::min(maxdist, 99999.0f) * 0.0346f,
		fighting && bs->move_path ? bs->move_path : "-", away, VectorLength(ps->velocity),
		BotLogWord(goalname).c_str(), ps->groundEntityNum, vtos(bs->origin));
}

/*
==================
BotAttackMove
==================
*/
bot_moveresult_t BotAttackMove(bot_state_t *bs, int tfl) {
	int movetype, i, attackentity;
	float attack_skill, jumper, croucher, dist, strafechange_time;
	float mindist, maxdist;
	vec3_t forward, backward, sideward, hordir, up = {0, 0, 1};
	aas_entityinfo_t entinfo;
	bot_moveresult_t moveresult = {};
	bot_goal_t goal;
    qboolean goback = qtrue;

	attackentity = bs->enemy;
	//get the enemy entity info
	BotEntityInfo(attackentity, &entinfo);
	//direction towards the enemy
	VectorSubtract(entinfo.origin, bs->origin, forward);
	//the distance towards the enemy
	dist = VectorNormalize(forward);

	bs->move_path = "gatling";
	//if the bot uses a gatling
	if(dist>60 && bs->weaponnum == WP_GATLING && g_entities[bs->client].client->ps.stats[STAT_GATLING_MODE]) {
		return moveresult;
	}

	//
	if (bs->attackchase_time > FloatTime()) {
		bs->move_path = "chase";
		//create the chase goal
		goal.entitynum = attackentity;
		goal.areanum = bs->lastenemyareanum;
		VectorCopy(bs->lastenemyorigin, goal.origin);
		VectorSet(goal.mins, -8, -8, -8);
		VectorSet(goal.maxs, 8, 8, 8);
		//initialize the movement state
		BotSetupForMovement(bs);
		//move towards the goal
		bx.ai.BotMoveToGoal(&moveresult, bs->ms, &goal, tfl);
		return moveresult;
	}
	//
	memset(&moveresult, 0, sizeof(bot_moveresult_t));
	//
	attack_skill = BotSkillFloat(bs, CHARACTERISTIC_ATTACK_SKILL, 0, 1);
	jumper = bx.ai.Characteristic_BFloat(bs->character, CHARACTERISTIC_JUMPER, 0, 1);
	jumper = 0.1f;
	croucher = bx.ai.Characteristic_BFloat(bs->character, CHARACTERISTIC_CROUCHER, 0, 1);
	// TheDoctor: run!!!
	if (bs->enemy && entinfo.weapon==WP_KNIFE) {
	    croucher = 0.0f;
	    jumper = 0.0f;
	} else {
		// TheDoctor: knife = run
		if (bs->cur_ps.weapon == WP_KNIFE) {
			croucher = 0.04f;
			jumper = 0.01f;
		}
		// TheDoctor: reload = jump'n'run
		else if ((bs->flags & BFL_RELOAD) || (bs->flags & BFL_RELOAD2)) {
			croucher = 0.05f;
			jumper = 0.95f;
		}
		// TheDoctor: fall = crouch
		if (bs->cur_ps.groundEntityNum == ENTITYNUM_NONE) {
			bs->move_path = "air";
			croucher = 1.0f;
			moveresult.type = MOVE_CROUCH;
			return moveresult;
		}
	}


//	//if the bot is really stupid
//	if (attack_skill < 0.2) return moveresult;
	//initialize the movement state
	BotSetupForMovement(bs);

	VectorNegate(forward, backward);
	//walk, crouch or jump
	movetype = MOVE_WALK;
	//
	if (bs->attackcrouch_time < FloatTime() - 1) {
		if (random() < jumper) {
			movetype = MOVE_JUMP;
		}
		//wait at least one second before crouching again
		else if (bs->attackcrouch_time < FloatTime() - 1 && random() < croucher) {
			bs->attackcrouch_time = FloatTime() + croucher * 5;
		}
	}
	if (bs->attackcrouch_time > FloatTime()) movetype = MOVE_CROUCH;
	//if the bot should jump
	if (movetype == MOVE_JUMP) {
		//if jumped last frame
		if (bs->attackjump_time > FloatTime()) {
			movetype = MOVE_WALK;
		}
		else {
			bs->attackjump_time = FloatTime() + 1;
		}
	}

	if (bs->weaponnum == WP_KNIFE || (entinfo.weapon==WP_KNIFE && dist<200)
		|| ((entinfo.flags & BFL_RELOAD || bs->flags & BFL_RELOAD2) && dist<140) || dist<70) {
		// TheDoctor: attack!
		bs->move_path = "knife";
		movetype = MOVE_WALK;
		bs->weaponnum=WP_KNIFE;
		if (dist<60 || (g_entities[bs->client].client->ps.ammo[WP_KNIFE]>1 && dist<1500)) {
			if (dist<20) {
				g_entities[bs->client].client->ps.stats[STAT_WP_MODE]=0;
			}
			bx.ea.EA_Attack(bs->client);
		}
		if (dist>40 || random() > 0.66) {
			goback = qfalse;
			if (BotMoveInDir(&moveresult, bs, forward, 400, movetype, tfl)) {
				return moveresult;
			}
//			if (bx.ai.BotMoveInDirection(bs->ms, forward, 400, movetype)) {
//				return moveresult;
//			}
		} else {
			if (BotMoveInDir(&moveresult, bs, backward, 400, movetype, tfl)) {
		return moveresult;
	}
//			if (bx.ai.BotMoveInDirection(bs->ms, backward, 400, movetype)) {
//				return moveresult;
//			}
		}
	}



	bs->move_path = "nearcover";
	if (BotFightNearCover(bs, &entinfo, &moveresult, tfl)) {
		return moveresult;
	}

	BotFightingBand(bs, entinfo.weapon, &mindist, &maxdist);
	//increase the strafe time
	bs->attackstrafe_time += bs->thinktime;
	//get the strafe change time
	// TheDoctor: Factor lowered
	strafechange_time = 0.4 + (1 - attack_skill) * 0.3;
	if (attack_skill > 0.7) strafechange_time += crandom() * 0.3;
	//if the strafe direction should be changed
	if (bs->attackstrafe_time > strafechange_time) {
		//some magic number :)
		if (random() > 0.935) {
			//flip the strafe direction
			bs->flags ^= BFL_STRAFERIGHT;
			bs->attackstrafe_time = 0;
		}
	}

	hordir[0] = forward[0];
	hordir[1] = forward[1];
	hordir[2] = 0;
	VectorNormalize(hordir);
	//get the sideward vector
	CrossProduct(hordir, up, sideward);
	//reverse the vector depending on the strafe direction
	if (bs->flags & BFL_STRAFERIGHT) VectorNegate(sideward, sideward);
	//walk forward or backward to get at the ideal attack distance
	bs->move_path = "hold";
	if (bs->cur_ps.torsoAnim==BOTH_LADDER || bs->cur_ps.torsoAnim==BOTH_LADDER_STAND) {
		bs->move_path = "ladder";
		// TheDoctor: does not work?
		VectorMA(sideward, 1, backward, sideward);
		VectorNormalize(sideward);
	} else {
		// in and back mostly straight, with a little strafe: half strafing (45 degrees) a shotgun
		// closed in at about 30 u/s and never reached its band, and a Sharps kept too near
		if (dist > maxdist || !goback) {
			bs->move_path = "in";
			VectorMA(forward, 0.35f, sideward, sideward);
		} else if (dist < mindist && BotKeepsOffShotgun(bs, entinfo.weapon)) {
			bs->move_path = "keepoff";
			VectorMA(backward, 0.35f, sideward, sideward);
		} else if (dist < mindist) {
			bs->move_path = "back";
			VectorMA(backward, 0.35f, sideward, sideward);
		}
		// near cover: strafe the other way rather than out into the open, or just sideways
		if (BotStraysFromCover(bs, sideward)) {
			bs->move_path = "strays";
			bs->flags ^= BFL_STRAFERIGHT;
			bs->attackstrafe_time = 0;
			CrossProduct(hordir, up, sideward);
			if (bs->flags & BFL_STRAFERIGHT) VectorNegate(sideward, sideward);
			if (BotStraysFromCover(bs, sideward)) {
				VectorSubtract(bs->anchor_point, bs->origin, sideward);
				sideward[2] = 0;
				VectorNormalize(sideward);
			}
		}
	}
	//perform the movement
	if (BotMoveInDir(&moveresult, bs, sideward, 400, movetype, tfl)) {
		return moveresult;
	} else {
		bs->move_path = "blocked";
		//movement failed, flip the strafe direction
		bs->flags ^= BFL_STRAFERIGHT;
		bs->attackstrafe_time = - bs->thinktime*10;
		CrossProduct(hordir, up, sideward);
		//reverse the vector depending on the strafe direction
		if (bs->flags & BFL_STRAFERIGHT) VectorNegate(sideward, sideward);
		if (dist > maxdist || !goback) {
			VectorAdd(sideward, forward, sideward);
		} else if (dist < mindist) {
			VectorAdd(sideward, backward, sideward);
		}
		if (BotMoveInDir(&moveresult, bs, sideward, 400, movetype, tfl)) {
			return moveresult;
		} else if (BotMoveInDir(&moveresult, bs, forward, 400, movetype, tfl)) {
			return moveresult;
		}
	}
//	if (bx.ai.BotMoveInDirection(bs->ms, sideward, 400, movetype)) {
//		return moveresult;
//	} else {
//		//movement failed, flip the strafe direction
//		bs->flags ^= BFL_STRAFERIGHT;
//		bs->attackstrafe_time = - bs->thinktime*10;
//		CrossProduct(hordir, up, sideward);
//		//reverse the vector depending on the strafe direction
//		if (bs->flags & BFL_STRAFERIGHT) VectorNegate(sideward, sideward);
//		if (dist > attack_dist + attack_range || !goback) {
//			VectorAdd(sideward, forward, sideward);
//		}
//		else if (dist < attack_dist - attack_range) {
//			VectorAdd(sideward, backward, sideward);
//		}
//		if (bx.ai.BotMoveInDirection(bs->ms, sideward, 400, movetype)) {
//			return moveresult;
//		} else if (bx.ai.BotMoveInDirection(bs->ms, forward, 400, movetype)) {
//			return moveresult;
//		}
//	}

	//bot couldn't do any usefull movement
	bs->move_path = "stuck";
	bs->attackchase_time = FloatTime() + 6;
	return moveresult;
}

/*
==================
BotSameTeam
==================
*/
int BotSameTeam(bot_state_t *bs, int entnum) {

	if (bs->client < 0 || bs->client >= MAX_CLIENTS) {
		return qfalse;
	}

	if (entnum < 0 || entnum >= MAX_CLIENTS) {
		return qfalse;
	}

	if (gametype >= GT_TEAM) {
		if (level.clients[bs->client].sess.sessionTeam == level.clients[entnum].sess.sessionTeam) return qtrue;
	}

	return qfalse;
}

/*
==================
InFieldOfVision
==================
*/
qboolean InFieldOfVision(vec3_t viewangles, float fov, vec3_t angles, int client)
{
	int i;
	float diff, angle;
	int event = g_entities[client].s.event & ~EV_EVENT_BITS;

	switch(event){
	case EV_FOOTSTEP:
	case EV_FOOTSTEP_METAL:
	case EV_FOOTSTEP_CLOTH:
	case EV_FOOTSTEP_GRASS:
	case EV_FOOTSTEP_SNOW:
	case EV_FOOTSTEP_SAND:
	case EV_FOOTSPLASH:
	case EV_FOOTWADE:
	case EV_SWIM:
	case EV_FALL_SHORT:
	case EV_FALL_MEDIUM:
	case EV_FALL_FAR:
	case EV_STEP_4:
	case EV_STEP_8:
	case EV_STEP_12:
	case EV_STEP_16:
	case EV_JUMP_PAD:
	case EV_JUMP:
	case EV_TAUNT:
	case EV_WATER_TOUCH:
	case EV_WATER_LEAVE:
	case EV_WATER_UNDER:
	case EV_WATER_CLEAR:
	case EV_ITEM_PICKUP:
//	case EV_GLOBAL_ITEM_PICKUP:
	case EV_NOAMMO:
	case EV_NOAMMO_CLIP:
	case EV_CHANGE_WEAPON:
	case EV_FIRE_WEAPON:
	case EV_FIRE_WEAPON_DELAY:
	case EV_FIRE_WEAPON2:
	case EV_ALT_FIRE_WEAPON:
	case EV_BUILD_TURRET:
		return qtrue;
		break;
	}

	for (i = 0; i < 2; i++) {
		angle = AngleMod(viewangles[i]);
		angles[i] = AngleMod(angles[i]);
		diff = angles[i] - angle;
		if (angles[i] > angle) {
			if (diff > 180.0) diff -= 360.0;
		}
		else {
			if (diff < -180.0) diff += 360.0;
		}
		if (diff > 0) {
			if (diff > fov * 1.1f) return qfalse;
		}
		else {
			if (diff < -fov * 1.1f) return qfalse;
		}
	}
	return qtrue;
}

qboolean BotIsARealEnemy(int client, int other){
	int c_team = level.clients[client].sess.sessionTeam;
	int	o_team = level.clients[other].sess.sessionTeam;

	if(g_gametype.integer >= GT_TEAM){

		if((c_team == TEAM_RED || c_team == TEAM_BLUE) &&
			c_team == o_team){
			return qfalse;
		}
	} else {
		if(o_team >= TEAM_SPECTATOR)
			return qfalse;
	}
	return qtrue;
}

/*
==================
BotEntityVisible

returns visibility in the range [0, 1] taking fog and water surfaces into account
==================
*/
float BotEntityVisible(int viewer, vec3_t eye, vec3_t viewangles, float fov, int ent) {
	int i, j, contents_mask, passent, hitent, infog, inwater, otherinfog, pc;
	float squaredfogdist, waterfactor, glassfactor, vis, bestvis;
	bsp_trace_t trace;
	aas_entityinfo_t entinfo;
	vec3_t dir, entangles, start, end, middle, tmpstart;

	//calculate middle of bounding box
	BotEntityInfo(ent, &entinfo);
	VectorAdd(entinfo.mins, entinfo.maxs, middle);
	VectorScale(middle, 0.5, middle);
	VectorAdd(entinfo.origin, middle, middle);
	//check if entity is within field of vision
	VectorSubtract(middle, eye, dir);
	vectoangles(dir, entangles);
	if (!InFieldOfVision(viewangles, fov, entangles, ent)) return 0;
	//
	pc = bx.aas.AAS_PointContents(eye);
	infog = (pc & CONTENTS_FOG);
	inwater = (pc & (CONTENTS_LAVA|CONTENTS_SLIME|CONTENTS_WATER));
	//
	bestvis = 0;
	for (i = 0; i < 3; i++) {
		//if the point is not in potential visible sight
		//if (!AAS_inPVS(eye, middle)) continue;
		//
		contents_mask = CONTENTS_SOLID|CONTENTS_PLAYERCLIP;
		passent = viewer;
		hitent = ent;
		VectorCopy(eye, start);
		VectorCopy(middle, end);
		//if the entity is in water, lava or slime
		if (bx.aas.AAS_PointContents(middle) & (CONTENTS_LAVA|CONTENTS_SLIME|CONTENTS_WATER)) {
			contents_mask |= (CONTENTS_LAVA|CONTENTS_SLIME|CONTENTS_WATER);
		}
		//if eye is in water, lava or slime
		if (inwater) {
			if (!(contents_mask & (CONTENTS_LAVA|CONTENTS_SLIME|CONTENTS_WATER))) {
				passent = ent;
				hitent = viewer;
				VectorCopy(middle, start);
				VectorCopy(eye, end);
			}
			contents_mask ^= (CONTENTS_LAVA|CONTENTS_SLIME|CONTENTS_WATER);
		}
		//trace from start to end
		BotAI_Trace(&trace, start, NULL, NULL, end, passent, contents_mask);
		//if water was hit
		waterfactor = 1.0;
		if (trace.contents & (CONTENTS_LAVA|CONTENTS_SLIME|CONTENTS_WATER)) {
			//if the water surface is translucent
			if (1) {
				//trace through the water
				contents_mask &= ~(CONTENTS_LAVA|CONTENTS_SLIME|CONTENTS_WATER);
				BotAI_Trace(&trace, trace.endpos, NULL, NULL, end, passent, contents_mask);
				waterfactor = 0.5;
			}
		}
		//if a full trace or the hitent was hit
		if (trace.fraction >= 1 || trace.ent == hitent) {
			// Check if we would have hit a door or window (BODY)
			BotAI_Trace(&trace, start, NULL, NULL, end, passent, (contents_mask|CONTENTS_BODY));
			glassfactor=1.0;
			// Propagate from each BODY to the next until we hit
			// the target (at most 10 levels to catch infinite loops)
			for (j=0; j<10 && trace.fraction < 1 && trace.ent != hitent; j++) {
				// Only keep going if we hit glass (water is here only for completeness, looking
				// into lakes is something completely different !)
				if (trace.surface.value & (SURF_GLASS|SURF_WATER)) {
					glassfactor *= 0.9f;
					// The following math forwards the trace vector through
					// the glass surface, assuming the glass has a
					// perpendicular thickness of 1.0, otherwise the
					// thickness needs to be multiplied to the fabs() exprssion
					// OTOH, eventually, the glass is passed anyways.
					VectorSubtract(trace.endpos, start, tmpstart);
					VectorNormalize(tmpstart);
					VectorMA(trace.endpos, fabs(1.0/DotProduct(tmpstart,trace.plane.normal)), tmpstart, tmpstart);
					// After we propageted through the glass, we try again
					BotAI_Trace(&trace, tmpstart, NULL, NULL, end, passent, (contents_mask|CONTENTS_BODY));
				} else {
					// all other surfaces are assumed to be opaque
					//Com_Printf("Blocked from the bot after %d layers. ",j+1);
					return 0;
				}
			}
			//Com_Printf("Bot can see you through %d layers. ",j);
			//check for fog, assuming there's only one fog brush where
			//either the viewer or the entity is in or both are in
			//TODO: Test the fog treatment.
			// Compare to ID's Q3A: there, all the "middle"
			// vectors are replaced with "trace.endpos" which is buggy IMO:
			// It does not take into account the reversal of start and end
			// some lines above where the water test is perfromed.
			// For Smokin' Guns this could not be tested since there are no maps
			// with fog (and water)
			// Note also, that the current glass detection logic
			// also overwrites trace.
			otherinfog = (bx.aas.AAS_PointContents(middle) & CONTENTS_FOG);
			if (infog && otherinfog) {
				VectorSubtract(middle, eye, dir);
				squaredfogdist = VectorLengthSquared(dir);
			}
			else if (infog) {
				VectorCopy(middle, start);
				BotAI_Trace(&trace, start, NULL, NULL, eye, viewer, CONTENTS_FOG);
				VectorSubtract(eye, trace.endpos, dir);
				squaredfogdist = VectorLengthSquared(dir);
			}
			else if (otherinfog) {
				VectorCopy(middle, end);
				BotAI_Trace(&trace, eye, NULL, NULL, end, viewer, CONTENTS_FOG);
				VectorSubtract(end, trace.endpos, dir);
				squaredfogdist = VectorLengthSquared(dir);
			}
			else {
				//if the entity and the viewer are not in fog assume there's no fog in between
				squaredfogdist = 0;
			}
			//decrease visibility with the view distance through fog
			vis = 1 / ((squaredfogdist * 0.001) < 1 ? 1 : (squaredfogdist * 0.001));
			//if entering water or looking through glass, visibility is reduced
			vis *= waterfactor;
			vis *= glassfactor;
			//
			if (vis > bestvis) bestvis = vis;
			//if pretty much no fog
			if (bestvis >= 0.95) return bestvis;
		}
		//check bottom and top of bounding box as well
		if (i == 0) middle[2] += entinfo.mins[2];
		else if (i == 1) middle[2] += entinfo.maxs[2] - entinfo.mins[2];
	}
	return bestvis;
}

/*
==================
BotFindEnemy
==================
*/
int BotFindEnemy(bot_state_t *bs, int curenemy) {
	int i, healthdecrease;
	float f, alertness, easyfragger, vis;
	float squaredist, cursquaredist;
	aas_entityinfo_t entinfo, curenemyinfo;
	vec3_t dir, angles;
	vec3_t forward;
	int entitynum,dist,lastdist;
	entitynum=0;
	lastdist=1000000;

	alertness = BotSkillFloat(bs, CHARACTERISTIC_ALERTNESS, 0, 1);
	easyfragger = bx.ai.Characteristic_BFloat(bs->character, CHARACTERISTIC_EASY_FRAGGER, 0, 1);
	//check if the health decreased
	healthdecrease = bs->lasthealth > bs->inventory[INVENTORY_HEALTH];
	//remember the current health value
	bs->lasthealth = bs->inventory[INVENTORY_HEALTH];
	//
	if (curenemy >= 0) {
		BotEntityInfo(curenemy, &curenemyinfo);
		VectorSubtract(curenemyinfo.origin, bs->origin, dir);
		cursquaredist = VectorLengthSquared(dir);
	}
	else {
		cursquaredist = 0;
	}
	//
	for (i = 0; i < maxclients && i < MAX_CLIENTS; i++) {

		if (i == bs->client) continue;
		//if it's the current enemy
		if (i == curenemy) continue;
		//
		BotEntityInfo(i, &entinfo);
		//
		if (!entinfo.valid) continue;
		//if the enemy isn't dead and the enemy isn't the bot self
		if (EntityIsDead(&entinfo) || entinfo.number == bs->entitynum) continue;
		//if the enemy is invisible and not shooting
		if (EntityIsInvisible(&entinfo) && !EntityIsShooting(&entinfo)) {
			continue;
		}
//unlagged - misc
		// this has nothing to do with lag compensation, but it's great for testing
		if ( g_entities[i].flags & FL_NOTARGET ) continue;
//unlagged - misc
		//if not an easy fragger don't shoot at chatting players
		if (easyfragger < 0.5 && EntityIsChatting(&entinfo)) continue;
		//
		if (lastteleport_time > FloatTime() - 3) {
			VectorSubtract(entinfo.origin, lastteleport_origin, dir);
			if (VectorLengthSquared(dir) < Square(70)) continue;
		}
		//calculate the distance towards the enemy
		VectorSubtract(entinfo.origin, bs->origin, dir);
		squaredist = VectorLengthSquared(dir);
		//if this enemy is further away than the current one
		if (curenemy >= 0 && squaredist > cursquaredist) continue;
		//if the bot has no
		if (squaredist > Square(900.0 + alertness * 4000.0)) continue;
		if (squaredist > Square(BOT_SIGHT_RANGE)) continue;
		//if on the same team
		if (BotSameTeam(bs, i)) continue;
		//if the bot's health decreased or the enemy is shooting
		if (curenemy < 0 && (healthdecrease || EntityIsShooting(&entinfo)))
			f = 360;
		else
			f = 90 + 90 - (90 - (squaredist > Square(810) ? Square(810) : squaredist) / (810 * 9));
		//check if the enemy is visible
		vis = BotEntityVisible(bs->entitynum, bs->eye, bs->viewangles, f, i);
		if (vis <= 0) continue;
		//if the enemy is quite far away, not shooting and the bot is not damaged
		if (curenemy < 0 && squaredist > Square(100) && !healthdecrease && !EntityIsShooting(&entinfo))
		{
			//check if we can avoid this enemy
			VectorSubtract(bs->origin, entinfo.origin, dir);
			vectoangles(dir, angles);
			//if the bot isn't in the fov of the enemy
			if (!InFieldOfVision(entinfo.angles, 90, angles, bs->client)) {
				//update some stuff for this enemy
				BotUpdateBattleInventory(bs, i);
				//if the bot doesn't really want to fight
				if (BotWantsToRetreat(bs)) continue;
			}
		}
		//found an enemy
		bs->enemy = entinfo.number;
		//bs->flags &= ~BFL_SEEK;
		AIEnter_Battle_Chase(bs, "found enemy: enter chase");
		if (curenemy >= 0) bs->enemysight_time = FloatTime() - 2;
		else bs->enemysight_time = FloatTime();
		bs->enemysuicide = qfalse;
		bs->enemydeath_time = 0;
		bs->enemyvisible_time = FloatTime();
		return qtrue;
	}

#ifdef DEBUG
	// DEBUG by TheDoctor: treat gatling as enemy => SEGFAULT
	for(i=0; i<MAX_GENTITIES; i++){
		if(!Q_stricmp("gatling", g_entities[i].classname)){
			VectorSubtract(g_entities[i].r.currentOrigin, bs->origin, forward);
			//the distance towards the gatling
			dist = VectorNormalize(forward);
			if (dist<1000 && (entitynum==0 || lastdist>dist)) {
				entitynum = i;
				lastdist = dist;
				BotAI_Print(PRT_MESSAGE, "picked a gatling %d", i);
			}
		}
	}
	if (entitynum>0) {
		bs->enemy = entinfo.number;
		//bs->flags &= ~BFL_SEEK;
		AIEnter_Battle_Chase(bs, "found enemy: enter chase");
		if (curenemy >= 0) bs->enemysight_time = FloatTime() - 2;
		else bs->enemysight_time = FloatTime();
		bs->enemysuicide = qfalse;
		bs->enemydeath_time = 0;
		bs->enemyvisible_time = FloatTime();
		return qtrue;
	}
#endif
	return qfalse;
}

/*
==================
BotTeamFlagCarrierVisible
==================
*/

/*
==================
BotAimAtEnemy
==================
*/
void BotAimAtEnemy(bot_state_t *bs) {
	int i;
	float enemyvisible;
	float dist, f, aim_skill, aim_accuracy, speed, reactiontime, angle;
	vec3_t dir, bestorigin, end, start, groundtarget, cmdmove, enemyvelocity, forward;
	vec3_t mins = {-4,-4,-4}, maxs = {4, 4, 4};
	weaponinfo_t wi;
	aas_entityinfo_t entinfo;
	bot_goal_t goal;
	bsp_trace_t trace;
	vec3_t target;
	int height;

	//if the bot has no enemy
	if (bs->enemy < 0) {
		return;
	}
	//get the enemy entity information
	BotEntityInfo(bs->enemy, &entinfo);
	//if this is not a player (should be an obelisk)
	if (bs->enemy >= MAX_CLIENTS) {
		//if the obelisk is visible
		VectorCopy(entinfo.origin, target);
		//aim at the obelisk
		VectorSubtract(target, bs->eye, dir);
		vectoangles(dir, bs->ideal_viewangles);
		//set the aim target before trying to attack
		VectorCopy(target, bs->aimtarget);
		return;
	}
	//
	//BotAI_Print(PRT_MESSAGE, "client %d: aiming at client %d\n", bs->entitynum, bs->enemy);
	//
	aim_skill = BotSkillFloat(bs, CHARACTERISTIC_AIM_SKILL, 0, 1);
	aim_accuracy = BotSkillFloat(bs, CHARACTERISTIC_AIM_ACCURACY, 0, 1);
	//
	if (aim_skill > 0.95) {
		//don't aim too early
		reactiontime = 0.5 * BotSkillFloat(bs, CHARACTERISTIC_REACTIONTIME, 0, 5);
		if (bs->enemysight_time > FloatTime() - reactiontime) return;
		if (bs->teleport_time > FloatTime() - reactiontime) return;
	}

	//get the weapon information
	bx.ai.BotGetWeaponInfo(bs->ws, bs->weaponnum, &wi);
	//get the weapon specific aim accuracy and or aim skill
	if (aim_accuracy <= 0) aim_accuracy = 0.2f;
	//get the enemy entity information
	BotEntityInfo(bs->enemy, &entinfo);
	//if the enemy is invisible then shoot crappy most of the time
	if (EntityIsInvisible(&entinfo)) {
		if (random() > 0.1) aim_accuracy *= 0.4f;
	}
	//
	VectorSubtract(entinfo.origin, entinfo.lastvisorigin, enemyvelocity);
	VectorScale(enemyvelocity, 1 / entinfo.update_time, enemyvelocity);
	//enemy origin and velocity is remembered every 0.5 seconds
	if (bs->enemyposition_time < FloatTime()) {
		//
		bs->enemyposition_time = FloatTime() + 0.5;
		VectorCopy(enemyvelocity, bs->enemyvelocity);
		VectorCopy(entinfo.origin, bs->enemyorigin);
	}
	//if not extremely skilled
	if (aim_skill < 0.9) {
		VectorSubtract(entinfo.origin, bs->enemyorigin, dir);
		//if the enemy moved a bit
		if (VectorLengthSquared(dir) > Square(48)) {
			//if the enemy changed direction
			if (DotProduct(bs->enemyvelocity, enemyvelocity) < 0) {
				//aim accuracy should be worse now
				aim_accuracy *= 0.7f;
			}
		}
	}
	//check visibility of enemy
	enemyvisible = BotEntityVisible(bs->entitynum, bs->eye, bs->viewangles, 360, bs->enemy);
	//if the enemy is visible
	if (enemyvisible >  (1.0-aim_skill)) {
		//Com_Printf("Bot is aiming at you. ");
		//
		VectorCopy(entinfo.origin, bestorigin);
		bestorigin[2] += 8;
		//get the start point shooting from
		//NOTE: the x and y projectile start offsets are ignored
		VectorCopy(bs->origin, start);
		start[2] += bs->cur_ps.viewheight;
		start[2] += wi.offset[2];
		//
		BotAI_Trace(&trace, start, mins, maxs, bestorigin, bs->entitynum, MASK_SHOT);
		//if the enemy is NOT hit
		if (trace.fraction <= 1 && trace.ent != entinfo.number) {
			bestorigin[2] += 16;
		}
		//if it is not an instant hit weapon the bot might want to predict the enemy
		if (wi.speed) {
			//
			VectorSubtract(bestorigin, bs->origin, dir);
			dist = VectorLength(dir);
			VectorSubtract(entinfo.origin, bs->enemyorigin, dir);
			//if the enemy is NOT pretty far away and strafing just small steps left and right
			if (!(dist > 100 && VectorLengthSquared(dir) < Square(32))) {
				//if skilled enough do exact prediction
				if (aim_skill > 0.8 &&
						//if the weapon is ready to fire
						bs->cur_ps.weaponstate == WEAPON_READY) {
					aas_clientmove_t move;
					vec3_t origin;

					VectorSubtract(entinfo.origin, bs->origin, dir);
					//distance towards the enemy
					dist = VectorLength(dir);
					//direction the enemy is moving in
					VectorSubtract(entinfo.origin, entinfo.lastvisorigin, dir);
					//
					VectorScale(dir, 1 / entinfo.update_time, dir);
					//
					VectorCopy(entinfo.origin, origin);
					origin[2] += 1;
					//
					VectorClear(cmdmove);
					//AAS_ClearShownDebugLines();
					bx.aas.AAS_PredictClientMovement(&move, bs->enemy, origin,
														PRESENCE_CROUCH, qfalse,
														dir, cmdmove, 0,
														dist * 10 / wi.speed, 0.1f, 0, 0, qfalse);
					VectorCopy(move.endpos, bestorigin);
					//BotAI_Print(PRT_MESSAGE, "%1.1f predicted speed = %f, frames = %f\n", FloatTime(), VectorLength(dir), dist * 10 / wi.speed);
				}
				//if not that skilled do linear prediction
				else if (aim_skill > 0.4) {
					VectorSubtract(entinfo.origin, bs->origin, dir);
					//distance towards the enemy
					dist = VectorLength(dir);
					//direction the enemy is moving in
					VectorSubtract(entinfo.origin, entinfo.lastvisorigin, dir);
					dir[2] = 0;
					//
					speed = VectorNormalize(dir) / entinfo.update_time;
					//botimport.Print(PRT_MESSAGE, "speed = %f, wi->speed = %f\n", speed, wi->speed);
					//best spot to aim at
					VectorMA(entinfo.origin, (dist / wi.speed) * speed, dir, bestorigin);
				}
			}
		}
		//if the projectile does radial damage
		if (aim_skill > 0.6 && wi.proj.damagetype & DAMAGETYPE_RADIAL) {
			//if the enemy isn't standing significantly higher than the bot
			if (entinfo.origin[2] < bs->origin[2] + 16) {
				//try to aim at the ground in front of the enemy
				VectorCopy(entinfo.origin, end);
				end[2] -= 64;
				BotAI_Trace(&trace, entinfo.origin, NULL, NULL, end, entinfo.number, MASK_SHOT);
				//
				VectorCopy(bestorigin, groundtarget);
				if (trace.startsolid) groundtarget[2] = entinfo.origin[2] - 16;
				else groundtarget[2] = trace.endpos[2] - 8;
				//trace a line from projectile start to ground target
				BotAI_Trace(&trace, start, NULL, NULL, groundtarget, bs->entitynum, MASK_SHOT);
				//if hitpoint is not vertically too far from the ground target
				if (fabs(trace.endpos[2] - groundtarget[2]) < 50) {
					VectorSubtract(trace.endpos, groundtarget, dir);
					//if the hitpoint is near enough the ground target
					if (VectorLengthSquared(dir) < Square(60)) {
						VectorSubtract(trace.endpos, start, dir);
						//if the hitpoint is far enough from the bot
						if (VectorLengthSquared(dir) > Square(100)) {
							//check if the bot is visible from the ground target
							trace.endpos[2] += 1;
							BotAI_Trace(&trace, trace.endpos, NULL, NULL, entinfo.origin, entinfo.number, MASK_SHOT);
							if (trace.fraction >= 1) {
								//botimport.Print(PRT_MESSAGE, "%1.1f aiming at ground\n", AAS_Time());
								VectorCopy(groundtarget, bestorigin);
							}
						}
					}
				}
			}
		}
		bestorigin[0] += 20 * crandom() * (1 - aim_accuracy);
		bestorigin[1] += 20 * crandom() * (1 - aim_accuracy);
		bestorigin[2] += 10 * crandom() * (1 - aim_accuracy);
	}
	else {
		//
		VectorCopy(bs->lastenemyorigin, bestorigin);
		bestorigin[2] += 8;
		//if the bot is skilled enough
		if (aim_skill > 0.5) {
			//do prediction shots around corners
			if (wi.number == WP_SAWEDOFF||
				wi.number == WP_WINCH97 ||
				wi.number == WP_DYNAMITE ||
				wi.number == WP_MOLOTOV) {
				//create the chase goal
				goal.entitynum = bs->client;
				goal.areanum = bs->areanum;
				VectorCopy(bs->eye, goal.origin);
				VectorSet(goal.mins, -8, -8, -8);
				VectorSet(goal.maxs, 8, 8, 8);
				//
				if (bx.ai.BotPredictVisiblePosition(bs->lastenemyorigin, bs->lastenemyareanum, &goal, TFL_DEFAULT, target)) {
					VectorSubtract(target, bs->eye, dir);
					if (VectorLengthSquared(dir) > Square(80)) {
						VectorCopy(target, bestorigin);
						bestorigin[2] -= 20;
					}
				}
				aim_accuracy = 1;
			}
		}
	}
	//
	if (enemyvisible > (1.0-aim_skill)) {
		BotAI_Trace(&trace, bs->eye, NULL, NULL, bestorigin, bs->entitynum, MASK_SHOT);
		VectorCopy(trace.endpos, bs->aimtarget);
	}
	else {
		VectorCopy(bestorigin, bs->aimtarget);
	}
	//get aim direction
	VectorSubtract(bestorigin, bs->eye, dir);
	//
	if (wi.number == WP_SHARPS ||
		wi.number == WP_WINCHESTER66 ||
		wi.number == WP_LIGHTNING ||
		wi.number == WP_SPENCER ||
		wi.number == WP_PEACEMAKER ||
		wi.number == WP_VANCLEEF) {
		//distance towards the enemy
		dist = VectorLength(dir);
		if (dist > 150) dist = 150;
		f = 0.6 + dist / 150 * 0.4;
		aim_accuracy *= f;
	}
	//add some random stuff to the aim direction depending on the aim accuracy; Quake 3 added none
	//from 0.8 on, so skill 5 (0.8) aimed far better than skill 4 (0.75)
	VectorNormalize(dir);
	for (i = 0; i < 3; i++) dir[i] += 0.3 * crandom() * (1 - aim_accuracy);
	//set the ideal view angles
	vectoangles(dir, bs->ideal_viewangles);
	//take the weapon spread into account for lower skilled bots
	bs->ideal_viewangles[PITCH] += 6 * wi.vspread * crandom() * (1 - aim_accuracy);
	bs->ideal_viewangles[PITCH] = AngleMod(bs->ideal_viewangles[PITCH]);
	bs->ideal_viewangles[YAW] += 6 * wi.hspread * crandom() * (1 - aim_accuracy);
	bs->ideal_viewangles[YAW] = AngleMod(bs->ideal_viewangles[YAW]);
	//if the bots should be really challenging
	if (bot_challenge.integer) {
		//if the bot is really accurate and has the enemy in view for some time
		if (aim_accuracy > 0.9 && bs->enemysight_time < FloatTime() - 1) {
			//set the view angles directly
			if (bs->ideal_viewangles[PITCH] > 180) bs->ideal_viewangles[PITCH] -= 360;
			VectorCopy(bs->ideal_viewangles, bs->viewangles);
			bx.ea.EA_View(bs->client, bs->viewangles);
		}
	}
	VectorSubtract(entinfo.origin, bs->origin, forward);
	// TheDoctor: the distance towards the enemy
	// arctan arcsin
	//
	//
	//       o
	// 180  /|\   0=360
	//  135 /_\  45
	//      90
	dist = VectorNormalize(forward);
	if (bs->weaponnum == WP_KNIFE) {// throw knife
		angle = 0.5*atan2( (dist*DEFAULT_GRAVITY),(1200*1200) );
		angle = angle*50;
		////height = 0;
		////angle = 3.14159388/2-asin(((DEFAULT_GRAVITY*dist)/1200)*sqrt(2/((1200*1200-2*height*DEFAULT_GRAVITY)+sqrt((1200*1200-2*height*DEFAULT_GRAVITY)*(1200*1200-2*height*DEFAULT_GRAVITY) - (4*DEFAULT_GRAVITY*DEFAULT_GRAVITY)*(dist*dist+height*height)))));
		//BotAI_Print(PRT_MESSAGE, "dist=%f, angle=%f, viewangle=%f\n",dist,angle,bs->viewangles[0]);
		bs->viewangles[0]=360-angle;
		bs->ideal_viewangles[PITCH]=bs->viewangles[0];
		if (g_entities[bs->client].client->ps.ammo[WP_KNIFE]>1) {
			g_entities[bs->client].client->ps.stats[STAT_WP_MODE]=1;
		}
		bx.ea.EA_View(bs->client, bs->viewangles);
	}
	if (bs->weaponnum == WP_DYNAMITE) {// throw dynamite
		angle = 0.5*atan2( (dist*DEFAULT_GRAVITY),140000 );
		//BotAI_Print(PRT_MESSAGE, "dist=%f, angle=%f, viewangle=%f\n",dist,angle,bs->viewangles[0]);
		angle = angle*25;
		bs->viewangles[0]=360-angle;
		bs->ideal_viewangles[PITCH]=bs->viewangles[0];
		g_entities[bs->client].client->ps.stats[STAT_WP_MODE]=-5;
		bx.ea.EA_View(bs->client, bs->viewangles);
	}
	if (bs->weaponnum == WP_MOLOTOV) {// throw molotov
		angle = 0.5*atan2( (dist*DEFAULT_GRAVITY),70000 );
		//BotAI_Print(PRT_MESSAGE, "dist=%f, angle=%f, viewangle=%f\n",dist,angle,bs->viewangles[0]);
		bs->viewangles[0]=360-angle;
		bs->ideal_viewangles[PITCH]=bs->viewangles[0];
		g_entities[bs->client].client->ps.stats[STAT_WP_MODE]=-1;
		bx.ea.EA_View(bs->client, bs->viewangles);
	}
//	if (bot_rocketjump.integer>0) {
//		bs->viewangles[0]=ANGLE2SHORT(bot_rocketjump.integer);
//		bs->ideal_viewangles[PITCH]=bs->viewangles[0];
//	}
}

/*
==================
BotInSafeSpot

Whether a bot can reload a gun that still has rounds, or buy, without being caught: no enemy
being fought, none nearer than BOT_SAFE_RANGE, and none within BOT_SIGHT_RANGE with a clear line
to the bot, whichever way it looks. A bot in the open with an enemy far across it is not safe.
==================
*/
static qboolean BotInSafeSpot(bot_state_t *bs) {
	if (bs->enemy >= 0)
		return qfalse;
	for (int i = 0; i < level.maxclients; i++) {
		aas_entityinfo_t entinfo;
		vec3_t eye;
		bsp_trace_t trace;

		if (i == bs->client)
			continue;
		BotEntityInfo(i, &entinfo);
		if (!entinfo.valid || EntityIsDead(&entinfo) || !BotIsARealEnemy(bs->client, i))
			continue;
		const float dist = Distance(entinfo.origin, bs->eye);
		if (dist < BOT_SAFE_RANGE)
			return qfalse;
		if (dist > BOT_SIGHT_RANGE)
			continue;
		VectorCopy(entinfo.origin, eye);
		eye[2] += DEFAULT_VIEWHEIGHT;
		BotAI_Trace(&trace, bs->eye, NULL, NULL, eye, bs->client, MASK_SOLID);
		if (trace.fraction >= 1.0f)
			return qfalse;
	}
	return qtrue;
}

/*
==================
BotTrackActivity

Notes what the bot is doing, for the line g_botLog writes when it dies (BotRecentActivity)
==================
*/
static void BotTrackActivity(bot_state_t *bs) {
	const playerState_t *ps = &bs->cur_ps;
	const int rounds = ps->ammo[ps->weapon] + (ps->weapon2 ? ps->ammo[ps->weapon2] : 0);

	if (ps->weaponstate == WEAPON_RELOADING || (ps->weapon2 && ps->weapon2state == WEAPON_RELOADING))
		bs->act_reload_time = level.time;
	else if (rounds < bs->act_rounds)
		bs->act_fire_time = level.time;
	bs->act_rounds = rounds;
	// g_botLog: "BotLadder: <client> <height gained>" each time a bot gets off a ladder
	const int anim = ps->torsoAnim & ~ANIM_TOGGLEBIT;
	const qboolean ladder = anim == BOTH_LADDER || anim == BOTH_LADDER_STAND ? qtrue : qfalse;
	if (ladder && !bs->on_ladder)
		bs->ladder_z = ps->origin[2];
	else if (!ladder && bs->on_ladder && g_botLog.integer)
		G_LogPrintf("BotLadder: %d %.0f\n", bs->client, ps->origin[2] - bs->ladder_z);
	bs->on_ladder = ladder;
	if (VectorLength(ps->velocity) > 40)
		bs->act_move_time = level.time;
	if (bs->enemy >= 0)
		bs->act_enemy_time = level.time;
	if (ps->stats[STAT_HEALTH] < bs->act_health)
		bs->act_hurt_time = level.time;
	bs->act_health = ps->stats[STAT_HEALTH];
}

/*
==================
BotRecentActivity

For g_botLog, when a bot is killed: "<AI node> <what it did in the last 3 s>", the node with
underscores for spaces, the rest comma-separated words or "-": reload, buy, buywait (stood with no
goal after buying), cover (went for cover to reload), fire, still (did not move), enemy (had one),
target (the killer was its enemy at death), seen (the killer had a clear line to it)
==================
*/
std::string BotRecentActivity(int client, gentity_t *attacker) {
	bot_state_t *bs = botstates[client];
	if (!bs || !bs->inuse)
		return "none -";
	std::string node = bs->ainodename ? bs->ainodename : "none";
	for (char &c : node)
		if (c == ' ')
			c = '_';
	const auto recent = [](int t) { return t && level.time - t <= 3000; };
	std::string what;
	const auto add = [&what](const char *word) { what += what.empty() ? word : std::string(",") + word; };
	if (recent(bs->act_reload_time)) add("reload");
	if (recent(bs->act_buy_time)) add("buy");
	if (recent(bs->act_buywait_time)) add("buywait");
	if (recent(bs->act_cover_time)) add("cover");
	if (recent(bs->act_retreat_time)) add("retreat");
	if (recent(bs->act_fire_time)) add("fire");
	if (!recent(bs->act_move_time)) add("still");
	if (recent(bs->act_enemy_time)) add("enemy");
	if (attacker && attacker->client) {
		if (bs->enemy == attacker->s.number)
			add("target");
		vec3_t eye;
		bsp_trace_t trace;
		VectorCopy(attacker->r.currentOrigin, eye);
		eye[2] += attacker->client->ps.viewheight;
		BotAI_Trace(&trace, bs->eye, NULL, NULL, eye, bs->client, MASK_SOLID);
		if (trace.fraction >= 1.0f)
			add("seen");
	}
	return node + " " + (what.empty() ? "-" : what);
}

/*
==================
BotIsReloading

Reloading, or about to: BotCheckReload asked for it this think
==================
*/
qboolean BotIsReloading(bot_state_t *bs) {
	const playerState_t *ps = &bs->cur_ps;
	return ps->weaponstate == WEAPON_RELOADING || (ps->weapon2 && ps->weapon2state == WEAPON_RELOADING) ||
		(bs->flags & (BFL_RELOAD | BFL_RELOAD2)) ? qtrue : qfalse;
}

/*
==================
BotFindHiddenSpot

The spot nearest by travel time, within maxtime (hundredths of a second), where a standing
player cannot be seen from enemyeye, or is further from it than farenough if that is given.
Searched on rings of 16 points, step apart out to maxradius, around the bot. Returns qfalse if
there is none.

The route planner builds a table over the whole map for every new goal area, some milliseconds
each, so travel times are taken from the hidden points back to the bot's area (one table, kept
while the bot stays in that area), and only the nearest few are checked the way the bot will run.
Asking the way there for every point stalled the server frame 150-500 ms (8 bots, dm_fort).
==================
*/
static const int HIDDEN_SPOT_CHECKS = 3;

static qboolean BotFindHiddenSpot(bot_state_t *bs, const vec3_t enemyeye, int step, int maxradius,
	int maxtime, vec3_t spot, float farenough = 0) {
	struct hidden_t { int time, area; vec3_t origin; };
	std::vector<hidden_t> hidden;
	vec3_t mins = {-15, -15, MINS_Z}, maxs = {15, 15, 32};

	for (int r = step; r <= maxradius; r += step) {
		for (int a = 0; a < 16; a++) {
			vec3_t point, down, eye;
			trace_t tr;
			bsp_trace_t vis;

			point[0] = bs->origin[0] + r * cos(a * M_PI / 8);
			point[1] = bs->origin[1] + r * sin(a * M_PI / 8);
			point[2] = bs->origin[2] + 32;
			VectorCopy(point, down);
			down[2] -= 256;
			trap_Trace(&tr, point, mins, maxs, down, bs->client, MASK_PLAYERSOLID);
			if (tr.startsolid || tr.allsolid || tr.fraction >= 1.0f)
				continue;
			const int area = BotPointAreaNum(tr.endpos);
			if (!area || !bx.aas.AAS_AreaReachability(area))
				continue;
			VectorCopy(tr.endpos, eye);
			eye[2] += DEFAULT_VIEWHEIGHT;
			BotAI_Trace(&vis, (float *)enemyeye, NULL, NULL, eye, ENTITYNUM_NONE, MASK_SOLID);
			if (vis.fraction >= 1.0f && !(farenough > 0 && Distance(enemyeye, tr.endpos) > farenough))
				continue;		// the enemy would see it there
			hidden_t h;
			h.time = bx.aas.AAS_AreaTravelTimeToGoalArea(area, tr.endpos, bs->areanum, bs->tfl);
			if (!h.time || h.time > maxtime)
				continue;
			h.area = area;
			VectorCopy(tr.endpos, h.origin);
			hidden.push_back(h);
		}
	}
	std::sort(hidden.begin(), hidden.end(), [](const hidden_t &a, const hidden_t &b) { return a.time < b.time; });
	for (int i = 0; i < (int)hidden.size() && i < HIDDEN_SPOT_CHECKS; i++) {
		const int t = bx.aas.AAS_AreaTravelTimeToGoalArea(bs->areanum, bs->origin, hidden[i].area, bs->tfl);
		if (t && t <= maxtime) {
			VectorCopy(hidden[i].origin, spot);
			return qtrue;
		}
	}
	return qfalse;
}

static void BotGoalAt(const vec3_t origin, bot_goal_t *goal) {
	memset(goal, 0, sizeof(*goal));
	VectorCopy(origin, goal->origin);
	VectorSet(goal->mins, -8, -8, -8);
	VectorSet(goal->maxs, 8, 8, 8);
	goal->areanum = BotPointAreaNum(goal->origin);
	goal->entitynum = -1;
}

/*
==================
BotCoverGoal

A bot whose gun (both, with two pistols) is out of rounds, with spare rounds and no other loaded
gun, and the enemy beyond knife reach, runs for cover to reload: the spot nearest by travel time,
within BOT_COVER_TIME, that the enemy cannot see. The spot is kept for 2 s. Returns qfalse to fight
on as usual.
==================
*/
qboolean BotCoverGoal(bot_state_t *bs, const vec3_t enemyorigin, bot_goal_t *goal) {
	const playerState_t *ps = &bs->cur_ps;
	const int weapon = ps->weapon;
	vec3_t enemyeye;

	if (bg_weaponlist[weapon].clip <= 0 || ps->ammo[weapon] || (ps->weapon2 && ps->ammo[ps->weapon2]))
		return qfalse;
	if (!ps->ammo[bg_weaponlist[weapon].clip] && !BotIsReloading(bs))
		return qfalse;		// nothing left to load
	if (BotOtherLoadedGun(ps) || Distance(enemyorigin, bs->origin) < BOT_KNIFE_RANGE)
		return qfalse;

	VectorCopy(enemyorigin, enemyeye);
	enemyeye[2] += DEFAULT_VIEWHEIGHT;
	if (bs->cover_time < level.time) {
		if (!BotFindHiddenSpot(bs, enemyeye, 96, 640, BOT_COVER_TIME, bs->cover_point))
			VectorClear(bs->cover_point);
		bs->cover_time = level.time + 2000;
	}
	if (VectorCompare(bs->cover_point, vec3_origin))
		return qfalse;
	BotGoalAt(bs->cover_point, goal);
	bs->act_cover_time = level.time;
	return qtrue;
}

/*
==================
BotRetreatGoal, BotRetreating

With bot_retreat, a wounded bot falls back to cover: below BOT_RETREAT_HEALTH, hit in the last
BOT_RETREAT_HIT ms, skilled enough to aim on the run, and up against an enemy with
BOT_RETREAT_ENEMY_HEALTH or more (its enemy, or another one with a clear line to it that faces or
hears it), it runs for the nearest spot its enemy cannot see (as BotCoverGoal), for at most
BOT_RETREAT_RUN s, while battle fight keeps aiming and firing. Out of sight it waits in battle cover
for BOT_RETREAT_WAIT s (AINode_Battle_Fight) and fights whoever shows up. An enemy nearer than
BOT_RETREAT_STAND, or no such spot: it fights on. It starts only on a hit, so a wounded bot still
takes on new enemies, and against wounded enemies it fights on. Before, bots fought on whatever
their health (1.1 had Quake 3's retreat compiled out; it ran for items such as health).
==================
*/
#define BOT_RETREAT_HEALTH 40
#define BOT_RETREAT_ENEMY_HEALTH 70
#define BOT_RETREAT_HIT 2000
#define BOT_RETREAT_RUN 4
#define BOT_RETREAT_STAND 250		// about 8.7 m

static qboolean BotRetreats(bot_state_t *bs) {
	if (!(bot_retreat.integer == 1 || (bot_retreat.integer == 2 && !(bs->client & 1))))
		return qfalse;
	if (bs->cur_ps.stats[STAT_HEALTH] >= BOT_RETREAT_HEALTH || bs->cur_ps.weapon == WP_KNIFE)
		return qfalse;
	if (BotSkillFloat(bs, CHARACTERISTIC_ATTACK_SKILL, 0, 1) <= 0.3f)
		return qfalse;
	// up against a healthy enemy: its own, or another that can see it
	for (int i = 0; i < level.maxclients; i++) {
		const gentity_t *ent = &g_entities[i];
		if (i == bs->client || !ent->inuse || !ent->client || ent->client->ps.stats[STAT_HEALTH] <= 0 ||
				ent->client->ps.stats[STAT_HEALTH] < BOT_RETREAT_ENEMY_HEALTH ||
				ent->client->sess.sessionTeam == TEAM_SPECTATOR || BotSameTeam(bs, i))
			continue;
		if (i == bs->enemy)
			return qtrue;
		vec3_t eye, angles, dir;
		VectorCopy(ent->client->ps.origin, eye);
		eye[2] += ent->client->ps.viewheight;
		VectorSubtract(bs->origin, eye, dir);
		vectoangles(dir, angles);
		if (!InFieldOfVision(ent->client->ps.viewangles, 90, angles, bs->client))
			continue;
		bsp_trace_t trace;
		BotAI_Trace(&trace, eye, NULL, NULL, bs->eye, i, MASK_SOLID);
		if (trace.fraction >= 1.0f)
			return qtrue;
	}
	return qfalse;
}

qboolean BotRetreating(bot_state_t *bs) {
	return bs->retreat_until > FloatTime() && BotRetreats(bs) ? qtrue : qfalse;
}

qboolean BotRetreatGoal(bot_state_t *bs, const vec3_t enemyorigin, bot_goal_t *goal) {
	vec3_t enemyeye;

	if (!BotRetreats(bs) || Distance(enemyorigin, bs->origin) < BOT_RETREAT_STAND) {
		bs->retreat_until = 0;
		return qfalse;
	}
	if (bs->retreat_until <= FloatTime()) {
		if (!bs->act_hurt_time || level.time - bs->act_hurt_time > BOT_RETREAT_HIT)
			return qfalse;
		bs->retreat_until = FloatTime() + BOT_RETREAT_RUN;
		bs->cover_time = 0;
	}
	VectorCopy(enemyorigin, enemyeye);
	enemyeye[2] += DEFAULT_VIEWHEIGHT;
	if (bs->cover_time < level.time) {
		if (!BotFindHiddenSpot(bs, enemyeye, 96, 640, BOT_COVER_TIME, bs->cover_point))
			VectorClear(bs->cover_point);
		bs->cover_time = level.time + 2000;
	}
	if (VectorCompare(bs->cover_point, vec3_origin)) {
		bs->retreat_until = 0;
		return qfalse;
	}
	BotGoalAt(bs->cover_point, goal);
	bs->act_retreat_time = level.time;
	return qtrue;
}

/*
==================
BotUsesTactics

Whether the bot fights near cover (bot_tactics): all bots, or in a test only those with an even
client number, so that both kinds meet in the same games
==================
*/
qboolean BotUsesTactics(bot_state_t *bs) {
	return bot_tactics.integer == 1 || (bot_tactics.integer == 2 && !(bs->client & 1)) ? qtrue : qfalse;
}

// whether the bot's enemy has no clear line from its eye to the bot's
static qboolean BotHiddenFromEnemy(bot_state_t *bs) {
	aas_entityinfo_t entinfo;
	bsp_trace_t trace;
	vec3_t eye;

	if (bs->enemy < 0)
		return qfalse;
	BotEntityInfo(bs->enemy, &entinfo);
	VectorCopy(entinfo.origin, eye);
	eye[2] += DEFAULT_VIEWHEIGHT;
	BotAI_Trace(&trace, eye, NULL, NULL, bs->eye, ENTITYNUM_NONE, MASK_SOLID);
	return trace.fraction < 1.0f ? qtrue : qfalse;
}

// whether a third or less of the gun's rounds (both pistols' together) are loaded, with spares left
static qboolean BotLowOnRounds(bot_state_t *bs) {
	const playerState_t *ps = &bs->cur_ps;
	const int weapon = ps->weapon;
	const int clip = bg_weaponlist[weapon].clip;

	if (clip <= 0 || bg_weaponlist[weapon].clipAmmo <= 1 || !ps->ammo[clip])
		return qfalse;
	const int loaded = ps->ammo[weapon] + (ps->weapon2 ? ps->ammo[ps->weapon2] : 0);
	const int full = bg_weaponlist[weapon].clipAmmo * (ps->weapon2 ? 2 : 1);
	return loaded * 3 <= full ? qtrue : qfalse;
}

/*
==================
BotFightNearCover

With bot_tactics, a bot fights near cover: the spot nearest by travel time, at most
BOT_ANCHOR_TIME away, that its enemy cannot see, searched again every second. A bot further than
BOT_ANCHOR_LEASH from it moves back into reach while it shoots; one that is reloading or low on
rounds goes into it, where BotCheckReload lets it top up. Returns qfalse to move as usual, and
BotStraysFromCover keeps that movement near the spot.
==================
*/
static qboolean BotFightNearCover(bot_state_t *bs, const aas_entityinfo_t *entinfo,
	bot_moveresult_t *moveresult, int tfl) {
	bot_goal_t goal;
	vec3_t enemyeye;

	if (!BotUsesTactics(bs))
		return qfalse;
	if (bs->anchor_time < level.time || bs->anchor_enemy != bs->enemy) {
		VectorCopy(entinfo->origin, enemyeye);
		enemyeye[2] += DEFAULT_VIEWHEIGHT;
		if (!BotFindHiddenSpot(bs, enemyeye, 48, 384, BOT_ANCHOR_TIME, bs->anchor_point))
			VectorClear(bs->anchor_point);
		bs->anchor_time = level.time + 1000;
		bs->anchor_enemy = bs->enemy;
	}
	if (VectorCompare(bs->anchor_point, vec3_origin))
		return qfalse;
	const qboolean hide = BotIsReloading(bs) || BotLowOnRounds(bs);
	if (!hide && Distance2D(bs->origin, bs->anchor_point) <= BOT_ANCHOR_LEASH)
		return qfalse;
	BotGoalAt(bs->anchor_point, &goal);
	bx.ai.BotMoveToGoal(moveresult, bs->ms, &goal, tfl);
	if (hide)
		bs->act_cover_time = level.time;
	return qtrue;
}

// whether a step in dir takes the bot further than BOT_ANCHOR_LEASH from its cover, and further
// from it than it is now
static qboolean BotStraysFromCover(bot_state_t *bs, const vec3_t dir) {
	vec3_t step;

	if (!BotUsesTactics(bs) || bs->anchor_enemy != bs->enemy || VectorCompare(bs->anchor_point, vec3_origin))
		return qfalse;
	VectorSet(step, dir[0], dir[1], 0);
	if (VectorNormalize(step) == 0)
		return qfalse;
	VectorMA(bs->origin, 64, step, step);
	const float after = Distance2D(step, bs->anchor_point);
	return after > BOT_ANCHOR_LEASH && after > Distance2D(bs->origin, bs->anchor_point) ? qtrue : qfalse;
}

/*
==================
BotEscapeDanger

A lit dynamite, the bot's own or another's, within BOT_BLAST_RADIUS with a clear line to the bot,
or a burning molotov pool within BOT_FIRE_RADIUS: the bot runs to the nearest spot out of reach
(out of the dynamite's line, or further away), and fights on from there. The fight nodes never
looked: bots stood beside their own dynamite. Returns qfalse if there is none.
==================
*/
qboolean BotEscapeDanger(bot_state_t *bs, bot_moveresult_t *moveresult) {
	int touch[MAX_GENTITIES];
	vec3_t mins, maxs, danger = {0, 0, 0};
	int found = -1;
	float nearest = 1, farenough = 0;

	VectorSet(mins, bs->origin[0] - BOT_BLAST_RADIUS, bs->origin[1] - BOT_BLAST_RADIUS, bs->origin[2] - BOT_BLAST_RADIUS);
	VectorSet(maxs, bs->origin[0] + BOT_BLAST_RADIUS, bs->origin[1] + BOT_BLAST_RADIUS, bs->origin[2] + BOT_BLAST_RADIUS);
	const int num = trap_EntitiesInBox(mins, maxs, touch, MAX_GENTITIES);
	for (int i = 0; i < num; i++) {
		const gentity_t *e = &g_entities[touch[i]];
		vec3_t pos;
		bsp_trace_t trace;

		const qboolean dynamite = e->s.eType == ET_MISSILE && e->s.weapon == WP_DYNAMITE && e->s.apos.trDelta[0];
		const qboolean fire = e->classname && !Q_stricmp(e->classname, "whiskey_pool") && e->s.apos.trDelta[0] == 1;
		if (!dynamite && !fire)
			continue;		// not lit, not burning
		BG_EvaluateTrajectory(&e->s.pos, level.time, pos);
		pos[2] += 8;
		const float reach = dynamite ? BOT_BLAST_RADIUS : BOT_FIRE_RADIUS;
		// how close it is, as a share of its reach: the most dangerous first
		const float dist = Distance(pos, bs->origin) / reach;
		if (dist >= nearest)
			continue;
		if (dynamite) {
			BotAI_Trace(&trace, pos, NULL, NULL, bs->eye, ENTITYNUM_NONE, MASK_SOLID);
			if (trace.fraction < 1.0f) {
				BotAI_Trace(&trace, pos, NULL, NULL, bs->origin, ENTITYNUM_NONE, MASK_SOLID);
				if (trace.fraction < 1.0f)
					continue;	// a wall between: the blast won't reach
			}
		}
		nearest = dist;
		found = touch[i];
		farenough = reach;
		VectorCopy(pos, danger);
	}
	if (found < 0)
		return qfalse;

	BotSetupForMovement(bs);
	if (bs->escape_danger != found || bs->escape_time < level.time) {
		if (!BotFindHiddenSpot(bs, danger, 64, 640, BOT_ESCAPE_TIME, bs->escape_spot, farenough))
			VectorClear(bs->escape_spot);
		bs->escape_danger = found;
		bs->escape_time = level.time + 500;
	}
	if (!VectorCompare(bs->escape_spot, vec3_origin)) {
		bot_goal_t goal;
		BotGoalAt(bs->escape_spot, &goal);
		bx.ai.BotMoveToGoal(moveresult, bs->ms, &goal, bs->tfl);
		if (!moveresult->failure)
			return qtrue;
	}
	// no spot, or no way there: straight away from it
	vec3_t away;
	VectorSubtract(bs->origin, danger, away);
	away[2] = 0;
	if (VectorNormalize(away) == 0)
		VectorSet(away, 1, 0, 0);
	BotMoveInDir(moveresult, bs, away, 400, MOVE_WALK, bs->tfl);
	return qtrue;
}

/*
==================
BotHasLoadedGun

Whether a bot has a pistol or gun with rounds in it or spare rounds for it
==================
*/
static qboolean BotHasLoadedGun(bot_state_t *bs) {
	for (int w = WP_KNIFE + 1; w < WP_NUM_WEAPONS; w++) {
		if (!(bs->cur_ps.stats[STAT_WEAPONS] & (1 << w)))
			continue;
		if (bg_weaponlist[w].wp_sort != WPS_PISTOL && bg_weaponlist[w].wp_sort != WPS_GUN)
			continue;
		if (bs->cur_ps.ammo[w] > 0 ||
			(bg_weaponlist[w].clip > 0 && bs->cur_ps.ammo[bg_weaponlist[w].clip] > 0))
			return qtrue;
	}
	return qfalse;
}

/*
==================
BotBuyItem

Asks to buy an item; the server may refuse, see BotBoughtItem
==================
*/
static void BotBuyItem(bot_state_t *bs, const gitem_t *item) {
	bx.ea.EA_Command(bs->client, va("cg_buy %s", item->classname));
}

/*
==================
BotBoughtItem

Called by the buy command when a bot has bought an item. With g_botLog it writes
"BotBuy: <client> <item> <safe 0|1>", see tools/bot_buys.py
==================
*/
void BotBoughtItem(int client, const gitem_t *item) {
	bot_state_t *bs = botstates[client];
	if (!bs || !bs->inuse)
		return;
	bs->act_buy_time = level.time;
	// The bot stays a while where it shops (BotGetItemLongTermGoal). 1.1 set this for every request,
	// also those the shop refused. A bot in a safe spot asks every frame, so without an item to go
	// for it never left.
	bs->buytime = level.time + 3000 + rand() % 4000;
	if (g_botLog.integer)
		G_LogPrintf("BotBuy: %d %s %d\n", client, item->classname, BotInSafeSpot(bs) ? 1 : 0);
}

/*
==================
BotCheckBuy
==================
*/
void BotCheckBuy(bot_state_t *bs){
	int money, i, mark, mark2;
	gitem_t *item;

	// the balance test hands out the weapons
	if(g_balanceTest.integer)
		return;

	if(g_gametype.integer >= GT_RTP){
		if(!(bs->cur_ps.stats[STAT_FLAGS] & SF_CANBUY))
			return;

		if(level.time - g_roundstarttime > BUY_TIME)
			return;

		// if already bought something this round
		// wenn flag gesetzt -> runde muss gerade sein
		// wenn nich -> runde muss ungerade sein
		if( ((bs->flags & BFL_BOUGHT) && g_round%2) ||
			(!(bs->flags & BFL_BOUGHT) && !(g_round%2)) )
			return;
	}

	// bots try to buy things at anytime in dm, and stand still a while after: only in a safe
	// spot, unless they have no gun left to fight with
	if (g_gametype.integer < GT_RTP && !BotInSafeSpot(bs) && BotHasLoadedGun(bs))
		return;

	money = bs->cur_ps.stats[STAT_MONEY];
	bs->flags &= ~BFL_ESCAPE;
	bs->flags &= ~BFL_AVOID;

	// first try to buy a weapon
	for(i=1, mark = -1, mark2 = -1; ; i++){
		gitem_t *temp;
		int j;
		qboolean qcontinue = qfalse;

		item = bg_itemlist+i;

		if(!item->classname)
			break;

		// if the item has no price
		if(item->prize == 0 || item->weapon_sort == WS_MISC ||
			item->giType != IT_WEAPON)
			continue;

		// if too expensive
		if(item->prize > money)
			continue;

		// don't buy if he already has that weapon
		if( ((bs->cur_ps.stats[STAT_WEAPONS] & (1 << item->giTag) )
			&& bg_itemlist[item->giTag].weapon_sort != WPS_PISTOL)
			||
			(bg_itemlist[item->giTag].weapon_sort != WPS_PISTOL &&
			(bs->cur_ps.stats[STAT_FLAGS] & SF_SEC_PISTOL)) )
			continue;

		// if the bot already has a better weapon
		j = WP_KNIFE;
		while(BG_FindPlayerWeapon(j, WP_MOLOTOV+1, &bs->cur_ps)){
			j = BG_FindPlayerWeapon(j, WP_MOLOTOV+1, &bs->cur_ps);

			temp = BG_FindItemForWeapon((weapon_t)j);

			// if it's a WPS_GUN
			if(bg_itemlist[j].weapon_sort == WPS_GUN &&
				temp->prize > item->prize){
				i++;
				qcontinue = qtrue;
			}
			j++;
		}

		if(qcontinue) continue;

		if (mark == -1 || item->prize > (bg_itemlist+mark)->prize) {
			mark2 = mark;
			mark = i;
		} else if (mark2 == -1 || item->prize > (bg_itemlist+mark2)->prize) {
			mark2 = i;
		}
	}

	// now buy the weapon from the top 2
	if(rand()%2 || mark2 == -1)
		item = bg_itemlist+mark;
	else
		item = bg_itemlist+mark2;

	if(mark != -1){
		BotBuyItem(bs, item);
		money -= item->prize;
	}

	// now look if we have enough money to buy some ammo
	if(money >= 5){
		item = BG_FindItemForAmmo(WP_CART_CLIP);
		BotBuyItem(bs, item);
		money -= item->prize;
	}

	// if still some money, buy a misc item
	for(i=1, mark = -1, mark2 = -1; ; i++){

		item = bg_itemlist+i;

		if(!item->classname)
			break;

		// if the item has no price
		if(item->prize == 0 || item->weapon_sort != WS_MISC)
			continue;

		// don't buy WP_MOLOTOV, WP_DYNAMITE, WP_KNIFE
		//if(random()>0.90 && item->giTag == WP_MOLOTOV)
		//	continue;

		if (random()>0.50 && item->giTag == WP_DYNAMITE) continue;

		//if(item->giTag == WP_KNIFE) continue;

		if(item->giType == IT_ARMOR && bs->cur_ps.stats[STAT_ARMOR])
			continue;

		if(item->giType == IT_POWERUP && bs->cur_ps.powerups[item->giTag])
			continue;

		if (item->giTag==PW_SCOPE) continue;

		if(mark == -1){
			mark = i;
			continue;
		}

		if(item->prize <= money){
			mark2 = mark;
			mark = i;
		}
	}

	// now buy the item
	if(rand()%2 || mark2 == -1)
		item = bg_itemlist+mark;
	else
		item = bg_itemlist+mark2;

	if(mark != -1 || mark2 != -1){
		BotBuyItem(bs, item);
		money -= item->prize;
	}

	// if we have got some more money now, buy pistol ammo
	if(money >= 5){
		item = BG_FindItemForAmmo(WP_BULLETS_CLIP);
		BotBuyItem(bs, item);
		money -= item->prize;
	}
	bs->flags ^= BFL_BOUGHT;
	BotChooseWeapon(bs);
}

/*
==================
BotCheckReload
==================
*/
void BotCheckReload(bot_state_t *bs, int weapon, int reloadbit) {

	bs->flags &= ~reloadbit;

	if(bg_weaponlist[weapon].clip == -1)
		return;

	//if out of ammo, do reload
	if(!bs->cur_ps.ammo[weapon] && bs->cur_ps.ammo[bg_weaponlist[weapon].clip]){

		// if we have akimbos and one is loaded, fight on with that one; reload the empty one
		// below when safe
		const qboolean otherPistolLoaded = bs->cur_ps.weapon2 && (bs->cur_ps.ammo[bs->cur_ps.weapon] ||
			bs->cur_ps.ammo[bs->cur_ps.weapon2]) ? qtrue : qfalse;
		// not in a fight when another gun has rounds in it: BotChooseWeapon switches to it
		if(!otherPistolLoaded && (!BotOtherLoadedGun(&bs->cur_ps) || BotInSafeSpot(bs))) {
			bs->flags |= reloadbit;
			return;
		}
	}

	// a gun with rounds left (or one of two pistols) is reloaded only in a safe spot
	// (or, fighting near cover, where the enemy cannot see it when low on rounds)
	if(bs->cur_ps.ammo[bg_weaponlist[weapon].clip] &&
		bs->cur_ps.ammo[weapon] != bg_weaponlist[weapon].clipAmmo &&
		(BotInSafeSpot(bs) || (BotUsesTactics(bs) && BotLowOnRounds(bs) && BotHiddenFromEnemy(bs)))){
		bs->flags |= reloadbit;
	}
}

/*
==================
BotCheckAttack
==================
*/
void BotCheckAttack(bot_state_t *bs) {
	float points, reactiontime, fov, firethrottle;
	int attackentity;
	bsp_trace_t bsptrace;
	//float selfpreservation;
	vec3_t forward, right, start, end, dir, angles;
	weaponinfo_t wi;
	bsp_trace_t trace;
	aas_entityinfo_t entinfo;
	vec3_t mins = {-8, -8, -8}, maxs = {8, 8, 8};

	if((bs->flags & BFL_RELOAD) || (bs->flags & BFL_RELOAD2))
		{ bs->fire_why = "reload"; return; }

	attackentity = bs->enemy;
	//
	BotEntityInfo(attackentity, &entinfo);
	//
	reactiontime = BotSkillFloat(bs, CHARACTERISTIC_REACTIONTIME, 0, 5);
	if (bs->enemysight_time > FloatTime() - reactiontime) { bs->fire_why = "reaction"; return; }
	if (bs->teleport_time > FloatTime() - reactiontime) { bs->fire_why = "teleport"; return; }
	//if changing weapons
	if (bs->weaponchange_time > FloatTime() - 0.1) { bs->fire_why = "weaponchange"; return; }
	//check fire throttle characteristic
	if (bs->firethrottlewait_time > FloatTime()) { bs->fire_why = "throttle"; return; }
	firethrottle = BotSkillFloat(bs, CHARACTERISTIC_FIRETHROTTLE, 0, 1);
	if (bs->firethrottleshoot_time < FloatTime()) {
		if (random() > firethrottle) {
			bs->firethrottlewait_time = FloatTime() + firethrottle;
			bs->firethrottleshoot_time = 0;
		}
		else {
			bs->firethrottleshoot_time = FloatTime() + 1 - firethrottle;
			bs->firethrottlewait_time = 0;
		}
	}
	//
	//
	VectorSubtract(bs->aimtarget, bs->eye, dir);
	if (VectorLengthSquared(dir) > Square(BOT_SIGHT_RANGE))
		{ bs->fire_why = "sightrange"; return; }
	//
	if (bs->weaponnum == WP_KNIFE) {
		if (VectorLengthSquared(dir) > Square(60)) {
			{ bs->fire_why = "knife_range"; return; }
		}
	}
	// not at an enemy too near (the blast or fire would reach the bot) or out of reach: the
	// fighting band moves the bot to throwing range first
	if ((bs->weaponnum == WP_DYNAMITE || bs->weaponnum == WP_MOLOTOV) && !BotInThrowingRange(bs))
		{ bs->fire_why = "throw_range"; return; }
	// a shotgun holds its fire beyond twice its range, where most pellet damage is lost, and moves
	// in: fired from 30 m, it ran dry and went to cover to reload, and its fights ended out of reach
	if (IsShotgun(bs->cur_ps.weapon) &&
		VectorLengthSquared(dir) > Square(BOT_SHOTGUN_FIRE * bg_weaponlist[bs->cur_ps.weapon].range))
		{ bs->fire_why = "shotgun_range"; return; }
	if (VectorLengthSquared(dir) < Square(100))
		fov = 120;
	else
		fov = 50;
	//
	vectoangles(dir, angles);
	if (!InFieldOfVision(bs->viewangles, fov, angles, attackentity))
		{ bs->fire_why = "fov"; return; }
	BotAI_Trace(&bsptrace, bs->eye, NULL, NULL, bs->aimtarget, bs->client, CONTENTS_SOLID|CONTENTS_PLAYERCLIP);
	if (bsptrace.fraction < 1 && bsptrace.ent != attackentity)
		{ bs->fire_why = "wall"; return; }

	//get the weapon info
	bx.ai.BotGetWeaponInfo(bs->ws, bs->weaponnum, &wi);
	//get the start point shooting from
	VectorCopy(bs->origin, start);
	start[2] += bs->cur_ps.viewheight;
	AngleVectors(bs->viewangles, forward, right, NULL);
	start[0] += forward[0] * wi.offset[0] + right[0] * wi.offset[1];
	start[1] += forward[1] * wi.offset[0] + right[1] * wi.offset[1];
	start[2] += forward[2] * wi.offset[0] + right[2] * wi.offset[1] + wi.offset[2];
	//end point aiming at
	VectorMA(start, 1000, forward, end);
	//a little back to make sure not inside a very close enemy
	VectorMA(start, -12, forward, start);
	BotAI_Trace(&trace, start, mins, maxs, end, bs->entitynum, MASK_SHOT);
	//if the entity is a client
	if (trace.ent >= 0 && trace.ent < MAX_CLIENTS) {
		if (trace.ent != attackentity) {
			//if a teammate is hit
			if (BotSameTeam(bs, trace.ent))
				{ bs->fire_why = "teammate"; return; }
		}
	}
	//if won't hit the enemy or not attacking a player (obelisk)
	if (trace.ent != attackentity || attackentity >= MAX_CLIENTS) {
		//if the projectile does radial damage
		if (wi.proj.damagetype & DAMAGETYPE_RADIAL) {
			if (trace.fraction * 1000 < wi.proj.radius) {
				points = (wi.proj.damage - 0.5 * trace.fraction * 1000) * 0.5;
				if (points > 0) {
					{ bs->fire_why = "splash"; return; }
				}
			}
			//FIXME: check if a teammate gets radial damage
		}
	}
	//if fire has to be release to activate weapon
	{
		int bit = BFL_ATTACK;
		// a single pistol is fanned (alt fire) at close range; in g_balanceTest only by the
		// loadouts that fan
		qboolean fan = Distance(bs->eye, bs->aimtarget) < BOT_FAN_RANGE ? qtrue : qfalse;

		if (g_balanceTest.integer && !g_entities[bs->client].client->balanceFan)
			fan = qfalse;
		// pistols fire once per press: BotPistolTrigger presses and releases frame by frame
		if (bg_weaponlist[bs->cur_ps.weapon].wp_sort == WPS_PISTOL) {
			const float attack_skill = BotSkillFloat(bs,
				CHARACTERISTIC_ATTACK_SKILL, 0, 1);

			bs->pistol_trigger = (fan && !bs->cur_ps.weapon2) ? 2 : 1;
			bs->pistol_fan_delay = (int) (BOT_FAN_DELAY * (1 - attack_skill));
			{ bs->fire_why = "fire"; return; }
		}
		if((bg_weaponlist[bs->cur_ps.weapon].wp_sort == WPS_PISTOL &&
			!bs->cur_ps.weapon2 && fan)
			|| (bs->cur_ps.weapon2 && bs->cur_ps.weaponTime > 0)
			|| (bs->cur_ps.weapon2 && !bs->cur_ps.ammo[bs->cur_ps.weapon]))
			bit = BFL_ATTACK2;

		if (bs->flags & BFL_ATTACKED)
			bs->flags &= ~bit;
		else
			bs->flags |= bit;

		bs->flags ^= BFL_ATTACKED;
	}
	bs->fire_why = "fire";
}

/*
==================
BotMapScripts
==================
*/
void BotMapScripts(bot_state_t *bs) {
	// Tequila comment: This function seems to fix some q3tourney cases
	// and we don't care about in any STANDALONE game
#ifndef STANDALONE
	char info[1024];
	char mapname[128];
	int i, shootbutton;
	float aim_accuracy;
	aas_entityinfo_t entinfo;
	vec3_t dir;

	trap_GetServerinfo(info, sizeof(info));

	strncpy(mapname, Info_ValueForKey( info, "mapname" ), sizeof(mapname)-1);
	mapname[sizeof(mapname)-1] = '\0';

	if (!Q_stricmp(mapname, "q3tourney6")) {
		vec3_t mins = {700, 204, 672}, maxs = {964, 468, 680};
		vec3_t buttonorg = {304, 352, 920};
		//NOTE: NEVER use the func_bobbing in q3tourney6
		bs->tfl &= ~TFL_FUNCBOB;
		//if the bot is below the bounding box
		if (bs->origin[0] > mins[0] && bs->origin[0] < maxs[0]) {
			if (bs->origin[1] > mins[1] && bs->origin[1] < maxs[1]) {
				if (bs->origin[2] < mins[2]) {
					return;
				}
			}
		}
		shootbutton = qfalse;
		//if an enemy is below this bounding box then shoot the button
		for (i = 0; i < maxclients && i < MAX_CLIENTS; i++) {

			if (i == bs->client) continue;
			//
			BotEntityInfo(i, &entinfo);
			//
			if (!entinfo.valid) continue;
			//if the enemy isn't dead and the enemy isn't the bot self
			if (EntityIsDead(&entinfo) || entinfo.number == bs->entitynum) continue;
			//
			if (entinfo.origin[0] > mins[0] && entinfo.origin[0] < maxs[0]) {
				if (entinfo.origin[1] > mins[1] && entinfo.origin[1] < maxs[1]) {
					if (entinfo.origin[2] < mins[2]) {
						//if there's a team mate below the crusher
						if (BotSameTeam(bs, i)) {
							shootbutton = qfalse;
							break;
						}
						else {
							shootbutton = qtrue;
						}
					}
				}
			}
		}
		if (shootbutton) {
			bs->flags |= BFL_IDEALVIEWSET;
			VectorSubtract(buttonorg, bs->eye, dir);
			vectoangles(dir, bs->ideal_viewangles);
			aim_accuracy = BotSkillFloat(bs, CHARACTERISTIC_AIM_ACCURACY, 0, 1);
			bs->ideal_viewangles[PITCH] += 8 * crandom() * (1 - aim_accuracy);
			bs->ideal_viewangles[PITCH] = AngleMod(bs->ideal_viewangles[PITCH]);
			bs->ideal_viewangles[YAW] += 8 * crandom() * (1 - aim_accuracy);
			bs->ideal_viewangles[YAW] = AngleMod(bs->ideal_viewangles[YAW]);
			//
			if (InFieldOfVision(bs->viewangles, 20, bs->ideal_viewangles)) {
				bx.ea.EA_Attack(bs->client);
			}
		}
	}
	else if (!Q_stricmp(mapname, "mpq3tourney6")) {
		//NOTE: NEVER use the func_bobbing in mpq3tourney6
		bs->tfl &= ~TFL_FUNCBOB;
	}
#endif
}

/*
==================
BotSetMovedir
==================
*/
static vec3_t VEC_UP		= {0, -1,  0};
static vec3_t MOVEDIR_UP	= {0,  0,  1};
static vec3_t VEC_DOWN		= {0, -2,  0};
static vec3_t MOVEDIR_DOWN	= {0,  0, -1};

void BotSetMovedir(vec3_t angles, vec3_t movedir) {
	if (VectorCompare(angles, VEC_UP)) {
		VectorCopy(MOVEDIR_UP, movedir);
	}
	else if (VectorCompare(angles, VEC_DOWN)) {
		VectorCopy(MOVEDIR_DOWN, movedir);
	}
	else {
		AngleVectors(angles, movedir, NULL, NULL);
	}
}

/*
==================
BotModelMinsMaxs

this is ugly
==================
*/
int BotModelMinsMaxs(int modelindex, int eType, int contents, vec3_t mins, vec3_t maxs) {
	gentity_t *ent;
	int i;

	ent = &g_entities[0];
	for (i = 0; i < level.num_entities; i++, ent++) {
		if ( !ent->inuse ) {
			continue;
		}
		if ( eType && ent->s.eType != eType) {
			continue;
		}
		if ( contents && ent->r.contents != contents) {
			continue;
		}
		if (ent->s.modelindex == modelindex) {
			if (mins)
				VectorAdd(ent->r.currentOrigin, ent->r.mins, mins);
			if (maxs)
				VectorAdd(ent->r.currentOrigin, ent->r.maxs, maxs);
			return i;
		}
	}
	if (mins)
		VectorClear(mins);
	if (maxs)
		VectorClear(maxs);
	return 0;
}

/*
==================
BotFuncButtonGoal
==================
*/
int BotFuncButtonActivateGoal(bot_state_t *bs, int bspent, bot_activategoal_t *activategoal) {
	int i, areas[10], numareas, modelindex, entitynum;
	char model[128];
	float lip, dist, health, angle;
	vec3_t size, start, end, mins, maxs, angles, points[10];
	vec3_t movedir, origin, goalorigin, bboxmins, bboxmaxs;
	vec3_t extramins = {1, 1, 1}, extramaxs = {-1, -1, -1};
	bsp_trace_t bsptrace;

	activategoal->shoot = qfalse;
	VectorClear(activategoal->target);
	//create a bot goal towards the button
	bx.aas.AAS_ValueForBSPEpairKey(bspent, "model", model, sizeof(model));
	if (!*model)
		return qfalse;
	modelindex = atoi(model+1);
	if (!modelindex)
		return qfalse;
	VectorClear(angles);
	entitynum = BotModelMinsMaxs(modelindex, ET_MOVER, 0, mins, maxs);
	//get the lip of the button
	bx.aas.AAS_FloatForBSPEpairKey(bspent, "lip", &lip);
	if (!lip) lip = 4;
	//get the move direction from the angle
	bx.aas.AAS_FloatForBSPEpairKey(bspent, "angle", &angle);
	VectorSet(angles, 0, angle, 0);
	BotSetMovedir(angles, movedir);
	//button size
	VectorSubtract(maxs, mins, size);
	//button origin
	VectorAdd(mins, maxs, origin);
	VectorScale(origin, 0.5, origin);
	//touch distance of the button
	dist = fabs(movedir[0]) * size[0] + fabs(movedir[1]) * size[1] + fabs(movedir[2]) * size[2];
	dist *= 0.5;
	//
	bx.aas.AAS_FloatForBSPEpairKey(bspent, "health", &health);
	//if the button is shootable
	if (health) {
		//calculate the shoot target
		VectorMA(origin, -dist, movedir, goalorigin);
		//
		VectorCopy(goalorigin, activategoal->target);
		activategoal->shoot = qtrue;
		//
		BotAI_Trace(&bsptrace, bs->eye, NULL, NULL, goalorigin, bs->entitynum, MASK_SHOT);
		// if the button is visible from the current position
		if (bsptrace.fraction >= 1.0 || bsptrace.ent == entitynum) {
			//
			activategoal->goal.entitynum = entitynum; //NOTE: this is the entity number of the shootable button
			activategoal->goal.number = 0;
			activategoal->goal.flags = 0;
			VectorCopy(bs->origin, activategoal->goal.origin);
			activategoal->goal.areanum = bs->areanum;
			VectorSet(activategoal->goal.mins, -8, -8, -8);
			VectorSet(activategoal->goal.maxs, 8, 8, 8);
			//
			return qtrue;
		}
		else {
			//create a goal from where the button is visible and shoot at the button from there
			//add bounding box size to the dist
			bx.aas.AAS_PresenceTypeBoundingBox(PRESENCE_CROUCH, bboxmins, bboxmaxs);
			for (i = 0; i < 3; i++) {
				if (movedir[i] < 0) dist += fabs(movedir[i]) * fabs(bboxmaxs[i]);
				else dist += fabs(movedir[i]) * fabs(bboxmins[i]);
			}
			//calculate the goal origin
			VectorMA(origin, -dist, movedir, goalorigin);
			//
			VectorCopy(goalorigin, start);
			start[2] += 24;
			VectorCopy(start, end);
			end[2] -= 512;
			numareas = bx.aas.AAS_TraceAreas(start, end, areas, points, 10);
			//
			for (i = numareas-1; i >= 0; i--) {
				if (bx.aas.AAS_AreaReachability(areas[i])) {
					break;
				}
			}
			if (i < 0) {
				// FIXME: trace forward and maybe in other directions to find a valid area
			}
			if (i >= 0) {
				//
				VectorCopy(points[i], activategoal->goal.origin);
				activategoal->goal.areanum = areas[i];
				VectorSet(activategoal->goal.mins, 8, 8, 8);
				VectorSet(activategoal->goal.maxs, -8, -8, -8);
				//
				for (i = 0; i < 3; i++)
				{
					if (movedir[i] < 0) activategoal->goal.maxs[i] += fabs(movedir[i]) * fabs(extramaxs[i]);
					else activategoal->goal.mins[i] += fabs(movedir[i]) * fabs(extramins[i]);
				} //end for
				//
				activategoal->goal.entitynum = entitynum;
				activategoal->goal.number = 0;
				activategoal->goal.flags = 0;
				return qtrue;
			}
		}
		return qfalse;
	}
	else {
		//add bounding box size to the dist
		bx.aas.AAS_PresenceTypeBoundingBox(PRESENCE_CROUCH, bboxmins, bboxmaxs);
		for (i = 0; i < 3; i++) {
			if (movedir[i] < 0) dist += fabs(movedir[i]) * fabs(bboxmaxs[i]);
			else dist += fabs(movedir[i]) * fabs(bboxmins[i]);
		}
		//calculate the goal origin
		VectorMA(origin, -dist, movedir, goalorigin);
		//
		VectorCopy(goalorigin, start);
		start[2] += 24;
		VectorCopy(start, end);
		end[2] -= 100;
		numareas = bx.aas.AAS_TraceAreas(start, end, areas, NULL, 10);
		//
		for (i = 0; i < numareas; i++) {
			if (bx.aas.AAS_AreaReachability(areas[i])) {
				break;
			}
		}
		if (i < numareas) {
			//
			VectorCopy(origin, activategoal->goal.origin);
			activategoal->goal.areanum = areas[i];
			VectorSubtract(mins, origin, activategoal->goal.mins);
			VectorSubtract(maxs, origin, activategoal->goal.maxs);
			//
			for (i = 0; i < 3; i++)
			{
				if (movedir[i] < 0) activategoal->goal.maxs[i] += fabs(movedir[i]) * fabs(extramaxs[i]);
				else activategoal->goal.mins[i] += fabs(movedir[i]) * fabs(extramins[i]);
			} //end for
			//
			activategoal->goal.entitynum = entitynum;
			activategoal->goal.number = 0;
			activategoal->goal.flags = 0;
			return qtrue;
		}
	}
	return qfalse;
}

/*
==================
BotFuncBreakableGoal
==================
*/
int BotFuncBreakableGoal(bot_state_t *bs, int entitynum, bot_activategoal_t *activategoal) {
	int weapon;
	vec3_t origin;
	gentity_t *ent = &g_entities[entitynum];

	//shoot at the breakable
	VectorAdd(ent->r.absmin, ent->r.absmax, origin);
	VectorScale(origin, 0.5, origin);
	VectorCopy(origin, activategoal->target);
	activategoal->shoot = qtrue;
	//
	activategoal->goal.entitynum = entitynum; //NOTE: this is the entity number of the breakable
	activategoal->goal.number = 0;
	activategoal->goal.flags = 0;
	VectorCopy(bs->origin, activategoal->goal.origin);
	activategoal->goal.areanum = bs->areanum;
	VectorSet(activategoal->goal.mins, -8, -8, -8);
	VectorSet(activategoal->goal.maxs, 8, 8, 8);

	// if the breakable can only be destroyed with a certain weapon
	if(g_entities[entitynum].s.weapon){
		weapon = g_entities[entitynum].s.weapon;
		activategoal->weapon = weapon;

		if(!(bs->cur_ps.stats[STAT_WEAPONS] & (1 << weapon)) ||
			(!bs->cur_ps.ammo[weapon] &&
			(!bg_weaponlist[weapon].clip || !bs->cur_ps.ammo[bg_weaponlist[weapon].clip]))){
			return qfalse;
		}
	} else {
		activategoal->weapon = WP_KNIFE;
	}
	return qtrue;
}

/*
==================
BotFuncDoorGoal
==================
*/
int BotFuncDoorActivateGoal(bot_state_t *bs, int bspent, bot_activategoal_t *activategoal) {
	int modelindex, entitynum;
	char model[MAX_INFO_STRING];
	vec3_t mins, maxs, origin, angles;

	//shoot at the shootable door
	bx.aas.AAS_ValueForBSPEpairKey(bspent, "model", model, sizeof(model));
	if (!*model)
		return qfalse;
	modelindex = atoi(model+1);
	if (!modelindex)
		return qfalse;
	VectorClear(angles);
	entitynum = BotModelMinsMaxs(modelindex, ET_MOVER, 0, mins, maxs);
	//door origin
	VectorAdd(mins, maxs, origin);
	VectorScale(origin, 0.5, origin);
	VectorCopy(origin, activategoal->target);
	activategoal->shoot = qtrue;
	//
	activategoal->goal.entitynum = entitynum; //NOTE: this is the entity number of the shootable door
	activategoal->goal.number = 0;
	activategoal->goal.flags = 0;
	VectorCopy(bs->origin, activategoal->goal.origin);
	activategoal->goal.areanum = bs->areanum;
	VectorSet(activategoal->goal.mins, -8, -8, -8);
	VectorSet(activategoal->goal.maxs, 8, 8, 8);
	activategoal->weapon = WP_KNIFE;
	return qtrue;
}

/*
==================
BotTriggerMultipleGoal
==================
*/
int BotTriggerMultipleActivateGoal(bot_state_t *bs, int bspent, bot_activategoal_t *activategoal) {
	int i, areas[10], numareas, modelindex, entitynum;
	char model[128];
	vec3_t start, end, mins, maxs, angles;
	vec3_t origin, goalorigin;

	activategoal->shoot = qfalse;
	VectorClear(activategoal->target);
	//create a bot goal towards the trigger
	bx.aas.AAS_ValueForBSPEpairKey(bspent, "model", model, sizeof(model));
	if (!*model)
		return qfalse;
	modelindex = atoi(model+1);
	if (!modelindex)
		return qfalse;
	VectorClear(angles);
	entitynum = BotModelMinsMaxs(modelindex, 0, CONTENTS_TRIGGER, mins, maxs);
	//trigger origin
	VectorAdd(mins, maxs, origin);
	VectorScale(origin, 0.5, origin);
	VectorCopy(origin, goalorigin);
	//
	VectorCopy(goalorigin, start);
	start[2] += 24;
	VectorCopy(start, end);
	end[2] -= 100;
	numareas = bx.aas.AAS_TraceAreas(start, end, areas, NULL, 10);
	//
	for (i = 0; i < numareas; i++) {
		if (bx.aas.AAS_AreaReachability(areas[i])) {
			break;
		}
	}
	if (i < numareas) {
		VectorCopy(origin, activategoal->goal.origin);
		activategoal->goal.areanum = areas[i];
		VectorSubtract(mins, origin, activategoal->goal.mins);
		VectorSubtract(maxs, origin, activategoal->goal.maxs);
		//
		activategoal->goal.entitynum = entitynum;
		activategoal->goal.number = 0;
		activategoal->goal.flags = 0;
		return qtrue;
	}
	return qfalse;
}

/*
==================
BotPopFromActivateGoalStack
==================
*/
int BotPopFromActivateGoalStack(bot_state_t *bs) {
	if (!bs->activatestack)
		return qfalse;
	BotEnableActivateGoalAreas(bs->activatestack, qtrue);
	bs->activatestack->inuse = qfalse;
	bs->activatestack->justused_time = FloatTime();
	bs->activatestack = bs->activatestack->next;
	return qtrue;
}

/*
==================
BotPushOntoActivateGoalStack
==================
*/
int BotPushOntoActivateGoalStack(bot_state_t *bs, bot_activategoal_t *activategoal) {
	int i, best;
	float besttime;

	best = -1;
	besttime = FloatTime() + 9999;
	//
	for (i = 0; i < MAX_ACTIVATESTACK; i++) {
		if (!bs->activategoalheap[i].inuse) {
			if (bs->activategoalheap[i].justused_time < besttime) {
				besttime = bs->activategoalheap[i].justused_time;
				best = i;
			}
		}
	}
	if (best != -1) {
		memcpy(&bs->activategoalheap[best], activategoal, sizeof(bot_activategoal_t));
		bs->activategoalheap[best].inuse = qtrue;
		bs->activategoalheap[best].next = bs->activatestack;
		bs->activatestack = &bs->activategoalheap[best];
		return qtrue;
	}
	return qfalse;
}

/*
==================
BotClearActivateGoalStack
==================
*/
void BotClearActivateGoalStack(bot_state_t *bs) {
	while(bs->activatestack)
		BotPopFromActivateGoalStack(bs);
}

/*
==================
BotEnableActivateGoalAreas
==================
*/
void BotEnableActivateGoalAreas(bot_activategoal_t *activategoal, int enable) {
	int i;

	if (activategoal->areasdisabled == !enable)
		return;
	for (i = 0; i < activategoal->numareas; i++)
		bx.aas.AAS_EnableRoutingArea( activategoal->areas[i], enable );
	activategoal->areasdisabled = !enable;
}

/*
==================
BotIsGoingToActivateEntity
==================
*/
int BotIsGoingToActivateEntity(bot_state_t *bs, int entitynum) {
	bot_activategoal_t *a;
	int i;

	for (a = bs->activatestack; a; a = a->next) {
		if (a->time < FloatTime())
			continue;
		if (a->goal.entitynum == entitynum)
			return qtrue;
	}
	for (i = 0; i < MAX_ACTIVATESTACK; i++) {
		if (bs->activategoalheap[i].inuse)
			continue;
		//
		if (bs->activategoalheap[i].goal.entitynum == entitynum) {
			// if the bot went for this goal less than 2 seconds ago
			if (bs->activategoalheap[i].justused_time > FloatTime() - 2)
				return qtrue;
		}
	}
	return qfalse;
}

static void GetAvoidDir(int num, vec3_t origin, vec3_t maxs, vec3_t mins, vec3_t result) {
	vec3_t nvec1, nvec2; // nearest vector from the brush to the player
	int i, mark;
	vec3_t dir[4];
	vec3_t pdir;
	vec3_t maxs2, mins2;
	qboolean sec = qfalse;

	// look for other breakables in near environment
	for(i=0;i<MAX_GENTITIES;i++){
		gentity_t *ent = &g_entities[i];

		if(i != num &&
			!Q_stricmp(ent->classname, "func_breakable") &&
			Distance(origin, ent->r.currentOrigin) < 300){
			VectorAdd(ent->r.mins, ent->r.currentOrigin, maxs2);
			VectorAdd(ent->r.maxs, ent->r.currentOrigin, mins2);
			sec = qtrue;
			//Com_Printf("second\n");
			break;
		}
	}

	// get nearest point
	for(i = 0; i<2; i++){
		if(fabs(origin[i]-maxs[i]) < fabs(origin[i]-mins[i]))
			nvec1[i] = maxs[i];
		else
			nvec1[i] = mins[i];
	}
	nvec1[2] = (maxs[2]+mins[2])*0.5;

	if(sec){
		for(i = 0; i<2; i++){
			if(fabs(origin[i]-maxs2[i]) < fabs(origin[i]-mins2[i]))
				nvec2[i] = maxs2[i];
			else
				nvec2[i] = mins2[i];
		}
		nvec2[2] = (maxs2[2]+mins2[2])*0.5;
	}

	// see if we can see a clear direction to go to
	for(i=0; i<2; i++){
		if( (maxs[i]>origin[i] && mins[i]<origin[i]) ||
			(mins[i]>origin[i] && maxs[i]<origin[i])){

			VectorClear(result);
			result[!i] = 1;

			if(nvec1[!i] > origin[i])
				result[!i] = -1;

			return;
		}
		if(sec && (
			(maxs2[i]>origin[i] && mins2[i]<origin[i]) ||
			(mins2[i]>origin[i] && maxs2[i]<origin[i]) )
					){

			VectorClear(result);
			result[!i] = 1;

			if(nvec2[!i] > origin[i])
				result[!i] = -1;

			//Com_Printf("easy choice\n");
			return;
		}
	}

	// if that didn't show which direction is more likely to be safe
	VectorSet(dir[0], 1, 0, 0);
	VectorSet(dir[1], 0, 1, 0);
	VectorSet(dir[2], -1, 0, 0);
	VectorSet(dir[3], 0, -1, 0);
	if(sec){
		VectorAdd(nvec1, nvec2, nvec1);
		VectorScale(nvec1, 0.5, nvec1);
	}
	VectorSubtract(origin, nvec1, pdir);
	VectorNormalize(pdir);

	for(i=0,mark=0 ; i<4; i++){
		if(Distance(pdir, dir[i]) <
			Distance(pdir, dir[mark]))
			mark = i;
	}

	VectorCopy(dir[mark], result);
}

/*
==================
BotGetActivateGoal

  returns the number of the bsp entity to activate
  goal->entitynum will be set to the game entity to activate
==================
*/
//#define OBSTACLEDEBUG

int BotGetActivateGoal(bot_state_t *bs, int entitynum, bot_activategoal_t *activategoal) {
	int i, ent, cur_entities[10], spawnflags, modelindex, areas[MAX_ACTIVATEAREAS*2], numareas, t;
	char model[MAX_INFO_STRING], tmpmodel[128];
	char target[128], classname[128];
	float health;
	char targetname[10][128];
	aas_entityinfo_t entinfo;
	aas_areainfo_t areainfo;
	vec3_t origin, angles, absmins, absmaxs;

	memset(activategoal, 0, sizeof(bot_activategoal_t));
	BotEntityInfo(entitynum, &entinfo);
	Com_sprintf(model, sizeof( model ), "*%d", entinfo.modelindex);
	for (ent = bx.aas.AAS_NextBSPEntity(0); ent; ent = bx.aas.AAS_NextBSPEntity(ent)) {
		if (!bx.aas.AAS_ValueForBSPEpairKey(ent, "model", tmpmodel, sizeof(tmpmodel))) continue;
		if (!strcmp(model, tmpmodel)) break;
	}
	if (!ent) {
		BotAI_Print(PRT_ERROR, "BotGetActivateGoal: no entity found with model %s\n", model);
		return 0;
	}
	bx.aas.AAS_ValueForBSPEpairKey(ent, "classname", classname, sizeof(classname));
	if (!*classname) {
		BotAI_Print(PRT_ERROR, "BotGetActivateGoal: entity with model %s has no classname\n", model);
		return 0;
	}
	//if it is a door
	if (!Q_stricmp(classname, "func_door") || !Q_stricmp(classname, "func_door_rotating")) {
		if (bx.aas.AAS_FloatForBSPEpairKey(ent, "health", &health)) {
			//if the door has health then the door must be shot to open
			if (health) {
				BotFuncDoorActivateGoal(bs, ent, activategoal);
				return ent;
			}
		}
		//
		bx.aas.AAS_IntForBSPEpairKey(ent, "spawnflags", &spawnflags);
		// if the door starts open then just wait for the door to return
		if ( spawnflags & 1 )
			return 0;
		//get the door origin
		if (!bx.aas.AAS_VectorForBSPEpairKey(ent, "origin", origin)) {
			VectorClear(origin);
		}
		//if the door is open or opening already
		if (!VectorCompare(origin, entinfo.origin))
			return 0;
		// store all the areas the door is in
		bx.aas.AAS_ValueForBSPEpairKey(ent, "model", model, sizeof(model));
		if (*model) {
			modelindex = atoi(model+1);
			if (modelindex) {
				VectorClear(angles);
				BotModelMinsMaxs(modelindex, ET_MOVER, 0, absmins, absmaxs);
				//
				numareas = bx.aas.AAS_BBoxAreas(absmins, absmaxs, areas, MAX_ACTIVATEAREAS*2);
				// store the areas with reachabilities first
				for (i = 0; i < numareas; i++) {
					if (activategoal->numareas >= MAX_ACTIVATEAREAS)
						break;
					if ( !bx.aas.AAS_AreaReachability(areas[i]) ) {
						continue;
					}
					bx.aas.AAS_AreaInfo(areas[i], &areainfo);
					if (areainfo.contents & AREACONTENTS_MOVER) {
						activategoal->areas[activategoal->numareas++] = areas[i];
					}
				}
				// store any remaining areas
				for (i = 0; i < numareas; i++) {
					if (activategoal->numareas >= MAX_ACTIVATEAREAS)
						break;
					if ( bx.aas.AAS_AreaReachability(areas[i]) ) {
						continue;
					}
					bx.aas.AAS_AreaInfo(areas[i], &areainfo);
					if (areainfo.contents & AREACONTENTS_MOVER) {
						activategoal->areas[activategoal->numareas++] = areas[i];
					}
				}
			}
		}
	}

	// if its a breakable->shoot it
	if(!Q_stricmp(classname, "func_breakable")){
		if(!(bs->flags & BFL_AVOID) && BotFuncBreakableGoal(bs, entitynum, activategoal)){
			GetAvoidDir(bs->client, bs->origin, g_entities[entitynum].r.absmax,
				g_entities[entitynum].r.absmin, bs->avoid_point);
			bs->flags |= BFL_ACTIVATE;
			return ent;
		}

		return 0;
	}
	// if the bot is blocked by or standing on top of a button
	if (!strcmp(classname, "func_button")) {
		return 0;
	}
	// get the targetname so we can find an entity with a matching target
	if (!bx.aas.AAS_ValueForBSPEpairKey(ent, "targetname", targetname[0], sizeof(targetname[0]))) {
		if (bot_developer.integer) {
			BotAI_Print(PRT_ERROR, "BotGetActivateGoal: entity with model \"%s\" has no targetname\n", model);
		}
		return 0;
	}
	// allow tree-like activation
	cur_entities[0] = bx.aas.AAS_NextBSPEntity(0);
	for (i = 0; i >= 0 && i < 10;) {
		for (ent = cur_entities[i]; ent; ent = bx.aas.AAS_NextBSPEntity(ent)) {
			if (!bx.aas.AAS_ValueForBSPEpairKey(ent, "target", target, sizeof(target))) continue;
			if (!strcmp(targetname[i], target)) {
				cur_entities[i] = bx.aas.AAS_NextBSPEntity(ent);
				break;
			}
		}
		if (!ent) {
			if (bot_developer.integer) {
				BotAI_Print(PRT_ERROR, "BotGetActivateGoal: no entity with target \"%s\"\n", targetname[i]);
			}
			i--;
			continue;
		}
		if (!bx.aas.AAS_ValueForBSPEpairKey(ent, "classname", classname, sizeof(classname))) {
			if (bot_developer.integer) {
				BotAI_Print(PRT_ERROR, "BotGetActivateGoal: entity with target \"%s\" has no classname\n", targetname[i]);
			}
			continue;
		}
		// BSP button model
		if (!strcmp(classname, "func_button")) {
			//
			if (!BotFuncButtonActivateGoal(bs, ent, activategoal))
				continue;
			// if the bot tries to activate this button already
			if ( bs->activatestack && bs->activatestack->inuse &&
				 bs->activatestack->goal.entitynum == activategoal->goal.entitynum &&
				 bs->activatestack->time > FloatTime() &&
				 bs->activatestack->start_time < FloatTime() - 2)
				continue;
			// if the bot is in a reachability area
			if ( bx.aas.AAS_AreaReachability(bs->areanum) ) {
				// disable all areas the blocking entity is in
				BotEnableActivateGoalAreas( activategoal, qfalse );
				//
				t = bx.aas.AAS_AreaTravelTimeToGoalArea(bs->areanum, bs->origin, activategoal->goal.areanum, bs->tfl);
				// if the button is not reachable
				if (!t) {
					continue;
				}
				activategoal->time = FloatTime() + t * 0.01 + 5;
			}
			return ent;
		}
		// invisible trigger multiple box
		else if (!strcmp(classname, "trigger_multiple")) {
			//
			if (!BotTriggerMultipleActivateGoal(bs, ent, activategoal))
				continue;
			// if the bot tries to activate this trigger already
			if ( bs->activatestack && bs->activatestack->inuse &&
				 bs->activatestack->goal.entitynum == activategoal->goal.entitynum &&
				 bs->activatestack->time > FloatTime() &&
				 bs->activatestack->start_time < FloatTime() - 2)
				continue;
			// if the bot is in a reachability area
			if ( bx.aas.AAS_AreaReachability(bs->areanum) ) {
				// disable all areas the blocking entity is in
				BotEnableActivateGoalAreas( activategoal, qfalse );
				//
				t = bx.aas.AAS_AreaTravelTimeToGoalArea(bs->areanum, bs->origin, activategoal->goal.areanum, bs->tfl);
				// if the trigger is not reachable
				if (!t) {
					continue;
				}
				activategoal->time = FloatTime() + t * 0.01 + 5;
			}
			return ent;
		}
		else if (!strcmp(classname, "func_timer")) {
			// just skip the func_timer
			continue;
		}
		// the actual button or trigger might be linked through a target_relay or target_delay
		else if (!strcmp(classname, "target_relay") || !strcmp(classname, "target_delay")) {
			if (bx.aas.AAS_ValueForBSPEpairKey(ent, "targetname", targetname[i+1], sizeof(targetname[0]))) {
				i++;
				cur_entities[i] = bx.aas.AAS_NextBSPEntity(0);
			}
		}
	}
#ifdef OBSTACLEDEBUG
	BotAI_Print(PRT_ERROR, "BotGetActivateGoal: no valid activator for entity with target \"%s\"\n", targetname[0]);
#endif
	return 0;
}

/*
==================
BotGoForActivateGoal
==================
*/
int BotGoForActivateGoal(bot_state_t *bs, bot_activategoal_t *activategoal) {
	aas_entityinfo_t activateinfo;

	activategoal->inuse = qtrue;
	if (!activategoal->time)
		activategoal->time = FloatTime() + 10;
	activategoal->start_time = FloatTime();
	if (activategoal->weapon > WP_NONE && activategoal->weapon < WP_NUM_WEAPONS)
		activategoal->ammo = bs->cur_ps.ammo[activategoal->weapon];
	BotEntityInfo(activategoal->goal.entitynum, &activateinfo);
	VectorCopy(activateinfo.origin, activategoal->origin);
	//
	if (BotPushOntoActivateGoalStack(bs, activategoal)) {
		// enter the activate entity AI node
		AIEnter_Seek_ActivateEntity(bs, "BotGoForActivateGoal");
		return qtrue;
	}
	else {
		// enable any routing areas that were disabled
		BotEnableActivateGoalAreas(activategoal, qtrue);
		return qfalse;
	}
}

/*
==================
BotPrintActivateGoalInfo
==================
*/
void BotPrintActivateGoalInfo(bot_state_t *bs, bot_activategoal_t *activategoal, int bspent) {
	char netname[MAX_NETNAME];
	char classname[128];
	char buf[128];

	ClientName(bs->client, netname, sizeof(netname));
	bx.aas.AAS_ValueForBSPEpairKey(bspent, "classname", classname, sizeof(classname));
	if (activategoal->shoot) {
		Com_sprintf(buf, sizeof(buf), "%s: I have to shoot at a %s from %1.1f %1.1f %1.1f in area %d\n",
						netname, classname,
						activategoal->goal.origin[0],
						activategoal->goal.origin[1],
						activategoal->goal.origin[2],
						activategoal->goal.areanum);
	}
	else {
		Com_sprintf(buf, sizeof(buf), "%s: I have to activate a %s at %1.1f %1.1f %1.1f in area %d\n",
						netname, classname,
						activategoal->goal.origin[0],
						activategoal->goal.origin[1],
						activategoal->goal.origin[2],
						activategoal->goal.areanum);
	}
	bx.ea.EA_Say(bs->client, buf);
}

/*
==================
BotRandomMove
==================
*/
void BotRandomMove(bot_state_t *bs, bot_moveresult_t *moveresult) {
	vec3_t dir, angles;

	angles[0] = 0;
	angles[1] = random() * 360;
	angles[2] = 0;
	AngleVectors(angles, dir, NULL, NULL);

	bx.ai.BotMoveInDirection(bs->ms, dir, 400, MOVE_WALK);

	moveresult->failure = qfalse;
	VectorCopy(dir, moveresult->movedir);
}

/*
==================
BotDoorHandle

The point of a door nearest the bot that a line hits, a little inside it. Doors open for a player
whose view line hits them within ACTIVATE_RANGE (G_CanEntityBeActivated), on a shot's solid or on
the door's player clip (br_lake's bank gate is bars and clip but for the latch): the lines across
its face that end on it, found once for each door and its state.
==================
*/
static struct {
	int ent, state, time, numpoints;
	vec3_t points[512];
} doorHandles[8];

static qboolean BotDoorHandle(bot_state_t *bs, int entnum, vec3_t handle) {
	static int next;
	gentity_t *door = &g_entities[entnum];
	int i, k, axis, thin;
	float u, z, d, best = 0;
	vec3_t start, end;
	trace_t tr;

	for (k = 0; k < (int)ARRAY_LEN(doorHandles); k++)
		if (doorHandles[k].ent == entnum && doorHandles[k].state == door->moverState && doorHandles[k].time == level.startTime)
			break;
	if (k == (int)ARRAY_LEN(doorHandles)) {
		k = next++ % ARRAY_LEN(doorHandles);
		doorHandles[k].ent = entnum;
		doorHandles[k].state = door->moverState;
		doorHandles[k].time = level.startTime;
		doorHandles[k].numpoints = 0;
		axis = door->r.absmax[0] - door->r.absmin[0] > door->r.absmax[1] - door->r.absmin[1] ? 0 : 1;
		thin = 1 - axis;
		for (u = door->r.absmin[axis] + 2; u < door->r.absmax[axis]; u += 4) {
			for (z = door->r.absmin[2] + 2; z < door->r.absmax[2]; z += 4) {
				start[axis] = end[axis] = u;
				start[2] = end[2] = z;
				start[thin] = door->r.absmin[thin] - 8;
				end[thin] = door->r.absmax[thin] + 8;
				trap_Trace(&tr, start, NULL, NULL, end, ENTITYNUM_NONE, MASK_SHOT | CONTENTS_PLAYERCLIP);
				if (tr.entityNum != entnum || doorHandles[k].numpoints >= (int)ARRAY_LEN(doorHandles[k].points))
					continue;
				// to the middle of the door's thickness, so a line from either side ends on it
				tr.endpos[thin] = (door->r.absmin[thin] + door->r.absmax[thin]) / 2;
				VectorCopy(tr.endpos, doorHandles[k].points[doorHandles[k].numpoints++]);
			}
		}
	}
	for (i = 0; i < doorHandles[k].numpoints; i++) {
		d = DistanceSquared(bs->origin, doorHandles[k].points[i]);
		if (!i || d < best) {
			best = d;
			VectorCopy(doorHandles[k].points[i], handle);
		}
	}
	return doorHandles[k].numpoints > 0;
}

/*
==================
BotAIBlocked

Very basic handling of bots being blocked by other entities.
Check what kind of entity is blocking the bot and try to activate
it. If that's not an option then try to walk around or over the entity.
Before the bot ends in this part of the AI it should predict which doors to
open, which buttons to activate etc.
==================
*/
extern vec3_t	playerMins;
extern vec3_t	playerMaxs;
void BotAIBlocked(bot_state_t *bs, bot_moveresult_t *moveresult, int activate) {
#ifdef OBSTACLEDEBUG
	char netname[MAX_NETNAME];
#endif
	int movetype, bspent;
	// TheDoctor: Support for evasive maneuvers
	vec3_t hordir, sideward, direction, left, right, angles, forward, backward, up = {0, 0, 1};
	//vec3_t start, end, mins, maxs;
	aas_entityinfo_t entinfo;
	bot_activategoal_t activategoal;
	char classname[128];
	char model[MAX_INFO_STRING], tmpmodel[128];
	vec3_t absmins, absmaxs;
	int i,j;
	gentity_t *ent;

	//BotAI_Print(PRT_MESSAGE, "time: %f\n", (FloatTime()-bs->last_blocked_time));
	// if the bot is not blocked by anything or uses a gatling
	if ((bs->weaponnum == WP_GATLING && g_entities[bs->client].client->ps.stats[STAT_GATLING_MODE]) || !moveresult->blocked && (bs->origin[0]!=bs->myorigin[0] && bs->origin[1]!=bs->myorigin[1])) {
		if(FloatTime()-bs->last_blocked_time>1) {
			bs->non_blocked_time = FloatTime();
			VectorCopy(bs->origin,bs->myorigin);
		return;
	}
	} else {
		bs->last_blocked_time = FloatTime();
	}

	// Two of one team pressing into each other where only one fits (br_cobber's door by the
	// ladder: two robbers for minutes, each blocked by the other): after a second the one with
	// the higher client number gives way, walking away from the other for a second
	// (BotDeathmatchAI).
	if (moveresult->blocked && BotSameTeam(bs, moveresult->blockentity) && bs->client > moveresult->blockentity) {
		if (bs->teamblock_last < FloatTime() - 0.5)
			bs->teamblock_start = FloatTime();
		bs->teamblock_last = FloatTime();
		if (FloatTime() > bs->teamblock_start + 1) {
			VectorSubtract(bs->origin, g_entities[moveresult->blockentity].r.currentOrigin, bs->giveway_dir);
			bs->giveway_dir[2] = 0;
			if (VectorNormalize(bs->giveway_dir) < 1) {
				const float yaw = random() * 2 * M_PI;
				VectorSet(bs->giveway_dir, cos(yaw), sin(yaw), 0);
			}
			bs->giveway_time = FloatTime() + 1;
			bs->teamblock_start = bs->giveway_time;
		}
	}

	// climbing ladders (and possibly walls)
//	if bot is climbing
//     if there's a reachable ledge
//		  //jump (go up) and move forward
//     otherwise
//        // random and crouch

	// if we are blocked, but didn't get an entity, look for entities nearby
	// this happens if he trace hits a wall before an entity, even though, the blocking reason is the entity
	if (moveresult->blockentity==0) {
		for (i=0; i<level.num_entities && moveresult->blockentity==0; i++) {
			ent = &g_entities[i];
			if (!ent) {break;}
			if ((ent->r.contents & CONTENTS_MOVER) && !!Q_stricmp(ent->classname,"func_door_rotate")) {
				VectorSubtract(ent->r.mins, g_entities[bs->entitynum].r.maxs, absmins);
				VectorSubtract(ent->r.maxs, g_entities[bs->entitynum].r.mins, absmaxs);
				VectorAdd(absmins, ent->r.currentOrigin, absmins);
				VectorAdd(absmaxs, ent->r.currentOrigin, absmaxs);

				for (j=0; j<3; j++)	{
					if (bs->origin[j] < absmins[j] || bs->origin[j] > absmaxs[j]) {
						break;
					}
					if (j==3) {
						BotAI_Print(PRT_MESSAGE, "checking for doors nearby - found one\n");
						moveresult->blockentity = i;
						moveresult->blocked = qtrue;
					}
				}
			}
		}
	}

	// if stuck in a solid area
//	if ( moveresult->type == RESULTTYPE_INSOLIDAREA ) {
//		// move in a random direction in the hope to get out
//		BotRandomMove(bs, moveresult);
//		//
//		return;
//	}

	// get info for the entity that is blocking the bot
	BotEntityInfo(moveresult->blockentity, &entinfo);

	// The wing of an open door stands in the way (br_santaclare: robbers walked into it from the doorway
	// for the rest of the round, and it opened again and again as it can't close with them there): go
	// around its free end.
	ent = &g_entities[moveresult->blockentity];
	if (moveresult->blocked && moveresult->blockentity > 0 && moveresult->blockentity < ENTITYNUM_MAX_NORMAL &&
		ent->inuse && ent->s.eType == ET_MOVER && (ent->moverState == MOVER_POS2 || ent->moverState == MOVER_2TO1) &&
		!Q_stricmp(ent->classname, "func_door_rotating") && FloatTime() > bs->giveway_time) {
		vec3_t middle, wing, off, axis[3];
		// from the hinge, the entity's origin, to the middle of the wing as it stands now
		VectorAdd(ent->r.mins, ent->r.maxs, middle);
		AnglesToAxis(ent->r.currentAngles, axis);
		VectorScale(axis[0], middle[0] / 2, wing);
		VectorMA(wing, middle[1] / 2, axis[1], wing);
		wing[2] = 0;
		VectorAdd(ent->r.currentOrigin, wing, middle);
		if (VectorNormalize(wing) > 8) {
			// along the wing, and a little off it
			VectorSubtract(bs->origin, middle, off);
			off[2] = 0;
			VectorMA(off, -DotProduct(off, wing), wing, off);
			VectorNormalize(off);
			VectorMA(wing, 0.3f, off, bs->giveway_dir);
			VectorNormalize(bs->giveway_dir);
			bs->giveway_time = FloatTime() + 0.6f;
			return;
		}
	}

	// A closed door opens for a bot that looks at it from close by (G_TouchTriggers: bots need no
	// activate button, but the view line must hit the door within ACTIVATE_RANGE). br_lake's bank
	// door is player clip but for its handle at one end: robbers pressed into it, looking through
	// it, for whole rounds. A bot blocked by one looks at the nearest point of it a line hits, or
	// walks up to it first (BotDoorHandle).
	ent = &g_entities[moveresult->blockentity];
	if (moveresult->blocked && moveresult->blockentity > 0 && moveresult->blockentity < ENTITYNUM_MAX_NORMAL &&
		ent->inuse && ent->s.eType == ET_MOVER && ent->s.angles2[0] == -1000 && ent->use &&
		(ent->moverState == MOVER_POS1 || ent->moverState == MOVER_POS2)) {
		vec3_t handle;
		if (BotDoorHandle(bs, moveresult->blockentity, handle)) {
			// 24 to 40 units off, horizontally: closer, the view down at a handle grows steep, and
			// G_CanEntityBeActivated's eye moves forward with the pitch (G_ModifyEyeAngles), past it
			vec3_t eye, away;
			VectorSubtract(bs->origin, handle, away);
			away[2] = 0;
			const float dist = VectorNormalize(away);
			if (dist < 24)
				bx.ea.EA_Move(bs->client, away, 200);
			else if (dist > 40) {
				VectorNegate(away, away);
				bx.ea.EA_Move(bs->client, away, 200);
			}
			// aimed from the eye as G_CanEntityBeActivated has it: up and, with the pitch, forward
			VectorSubtract(handle, bs->eye, direction);
			vectoangles(direction, moveresult->ideal_viewangles);
			for (i = 0; i < 2; i++) {
				VectorCopy(bs->cur_ps.origin, eye);
				eye[2] += bs->cur_ps.viewheight;
				G_ModifyEyeAngles(eye, moveresult->ideal_viewangles, qfalse);
				VectorSubtract(handle, eye, direction);
				vectoangles(direction, moveresult->ideal_viewangles);
			}
			moveresult->flags |= MOVERESULT_MOVEMENTVIEWSET;
			VectorCopy(bs->origin, bs->myorigin);
			return;
		}
	}

//	BotAI_Print(PRT_MESSAGE, g_entities[moveresult->blockentity].classname);
	if (!Q_stricmp(g_entities[moveresult->blockentity].classname, "func_breakable")) {
#ifdef DEBUG
		BotAI_Print(PRT_MESSAGE, "BREAKABLE\n");
#endif
		// the knife doesn't break one only dynamite breaks (br_coyotebluff's boards on the way
		// down to the vault, which the bot file doesn't know): throw a stick if the bot has one
		if (g_entities[moveresult->blockentity].s.weapon == WP_DYNAMITE &&
			BotBreakBreakable(bs, moveresult->blockentity, bs->origin))
			return;
		bs->weaponnum = WP_KNIFE;

		// generally, look into the direction of the breakable
		VectorCopy(moveresult->movedir,direction);
		direction[2]=0;
		VectorNormalize(direction);
		vectoangles(direction, bs->viewangles);
		bx.ea.EA_View(bs->client, bs->viewangles);
		bx.ea.EA_Attack(bs->client);

	} else if (bs->origin[0]!=bs->myorigin[0] && bs->origin[1]!=bs->myorigin[1]) {// DEBUG DOCTOR
		// generally, look into the direction of the breakable
		VectorCopy(moveresult->movedir,direction);
		direction[2]=0;
		VectorNormalize(direction);
		vectoangles(direction, bs->ideal_viewangles);
		//bx.ea.EA_View(bs->client, bs->ideal_viewangles);
		BotRandomMove(bs, moveresult);
	}

//	if (activate && entinfo.modelindex > 0 && entinfo.modelindex <= max_bspmodelindex && (FloatTime() - bs->last_blocked_time > 2) ) {
//		// find the bsp entity which should be activated in order to get the blocking entity out of the way
//		bspent = BotGetActivateGoal(bs, entinfo.number, &activategoal);
//		if (bspent) {
//			if (bs->activatestack && !bs->activatestack->inuse)
//				bs->activatestack = NULL;
//			// if not already trying to activate this entity
//			if (!BotIsGoingToActivateEntity(bs, activategoal.goal.entitynum)) {
//				BotAI_Print(PRT_MESSAGE, " and will\n");
//				BotGoForActivateGoal(bs, &activategoal);
//			} else {
//				BotAI_Print(PRT_MESSAGE, " and already going to\n");
//			}
//			// if ontop of an obstacle or
//			// if the bot is not in a reachability area it'll still
//			// need some dynamic obstacle avoidance, otherwise return
//			if (!(moveresult->flags & MOVERESULT_ONTOPOFOBSTACLE) &&
//				bx.aas.AAS_AreaReachability(bs->areanum))
//				return;
//		} else {
//			// enable any routing areas that were disabled
//			BotEnableActivateGoalAreas(&activategoal, qtrue);
//			BotAI_Print(PRT_MESSAGE, " but can't\n");
//		}
//	}

	if (bs->non_blocked_time < FloatTime() - 4) {
		// just reset goals and hope the bot will go into another direction?
		// is this still needed??
		if (bs->ainode == AINode_Seek_NBG) bs->nbg_time = 0;
		else if (bs->ainode == AINode_Seek_LTG) bs->ltg_time = 0;
	}
	VectorCopy(bs->origin,bs->myorigin);
}

/*
==================
BotAIPredictObstacles

Predict the route towards the goal and check if the bot
will be blocked by certain obstacles. When the bot has obstacles
on its path the bot should figure out if they can be removed
by activating certain entities.
==================
*/
int BotAIPredictObstacles(bot_state_t *bs, bot_goal_t *goal) {
	int modelnum, entitynum, bspent;
	bot_activategoal_t activategoal;
	aas_predictroute_t route;

	if (!bot_predictobstacles.integer)
		return qfalse;

	// always predict when the goal change or at regular intervals
	bs->predictobstacles_goalareanum = goal->areanum;
	bs->predictobstacles_time = FloatTime();

	// predict at most 100 areas or 10 seconds ahead
	bx.aas.AAS_PredictRoute(&route, bs->areanum, bs->origin,
							goal->areanum, bs->tfl, 100, 1000,
							RSE_USETRAVELTYPE|RSE_ENTERCONTENTS,
							AREACONTENTS_MOVER, TFL_BRIDGE, 0);
	// if bot has to travel through an area with a mover
	if (route.stopevent & RSE_ENTERCONTENTS) {
		// if the bot will run into a mover
		if (route.endcontents & AREACONTENTS_MOVER) {
			//NOTE: this only works with bspc 2.1 or higher
			modelnum = (route.endcontents & AREACONTENTS_MODELNUM) >> AREACONTENTS_MODELNUMSHIFT;
			if (modelnum) {
				//
				entitynum = BotModelMinsMaxs(modelnum, ET_MOVER, 0, NULL, NULL);
				if (entitynum) {
					//NOTE: BotGetActivateGoal already checks if the door is open or not
					bspent = BotGetActivateGoal(bs, entitynum, &activategoal);
					if (bspent) {
						//
						if (bs->activatestack && !bs->activatestack->inuse)
							bs->activatestack = NULL;
						// if not already trying to activate this entity
						if (!BotIsGoingToActivateEntity(bs, activategoal.goal.entitynum)) {
							//
							//BotAI_Print(PRT_MESSAGE, "blocked by mover model %d, entity %d ?\n", modelnum, entitynum);
							//
							BotGoForActivateGoal(bs, &activategoal);
							return qtrue;
						}
						else {
							// enable any routing areas that were disabled
							BotEnableActivateGoalAreas(&activategoal, qtrue);
						}
					}
				}
			}
		}
	}
	else if (route.stopevent & RSE_USETRAVELTYPE) {
		if (route.endtravelflags & TFL_BRIDGE) {
			//FIXME: check if the bridge is available to travel over
		}
	}
	return qfalse;
}

/*
==================
BotCheckConsoleMessages
==================
*/
void BotCheckConsoleMessages(bot_state_t *bs) {
	char botname[MAX_NETNAME], message[MAX_MESSAGE_SIZE], netname[MAX_NETNAME], *ptr;
	float chat_reply;
	int context, handle;
	bot_consolemessage_t m;
	bot_match_t match;

	//the name of this bot
	ClientName(bs->client, botname, sizeof(botname));
	//
	while((handle = bx.ai.BotNextConsoleMessage(bs->cs, &m)) != 0) {
		//if the chat state is flooded with messages the bot will read them quickly
		if (bx.ai.BotNumConsoleMessages(bs->cs) < 10) {
			//if it is a chat message the bot needs some time to read it
			if (m.type == CMS_CHAT && m.time > FloatTime() - (1 + random())) break;
		}
		//
		ptr = m.message;
		//if it is a chat message then don't unify white spaces and don't
		//replace synonyms in the netname
		if (m.type == CMS_CHAT) {
			//
			if (bx.ai.BotFindMatch(m.message, &match, MTCONTEXT_REPLYCHAT)) {
				ptr = m.message + match.variables[MESSAGE].offset;
			}
		}
		//unify the white spaces in the message
#ifdef DAEMON_TODO4
		trap_UnifyWhiteSpaces(ptr);
#endif
		//replace synonyms in the right context
		context = BotSynonymContext(bs);
		bx.ai.BotReplaceSynonyms(ptr, context);
		//if there's no match
		if (!BotMatchMessage(bs, m.message)) {
			//if it is a chat message
			if (m.type == CMS_CHAT && !bot_nochat.integer) {
				//
				if (!bx.ai.BotFindMatch(m.message, &match, MTCONTEXT_REPLYCHAT)) {
					bx.ai.BotRemoveConsoleMessage(bs->cs, handle);
					continue;
				}
				//don't use eliza chats with team messages
				if (match.subtype & ST_TEAM) {
					bx.ai.BotRemoveConsoleMessage(bs->cs, handle);
					continue;
				}
				//
				bx.ai.BotMatchVariable(&match, NETNAME, netname, sizeof(netname));
				bx.ai.BotMatchVariable(&match, MESSAGE, message, sizeof(message));
				//if this is a message from the bot self
				if (bs->client == ClientFromName(netname)) {
					bx.ai.BotRemoveConsoleMessage(bs->cs, handle);
					continue;
				}
				//unify the message
#ifdef DAEMON_TODO4
				trap_UnifyWhiteSpaces(message);
#endif
				//
				trap_Cvar_Update(&bot_testrchat);
				if (bot_testrchat.integer) {
					//
					bx.BotLibVarSet("bot_testrchat", "1");
					//if bot replies with a chat message
					if (bx.ai.BotReplyChat(bs->cs, message, context, CONTEXT_REPLY,
															NULL, NULL,
															NULL, NULL,
															NULL, NULL,
															botname, netname)) {
						BotAI_Print(PRT_MESSAGE, "------------------------\n");
					}
					else {
						BotAI_Print(PRT_MESSAGE, "**** no valid reply ****\n");
					}
				}
				//if at a valid chat position and not chatting already and not in teamplay
				else if (bs->ainode != AINode_Stand && BotValidChatPosition(bs) && !TeamPlayIsOn()) {
					chat_reply = bx.ai.Characteristic_BFloat(bs->character, CHARACTERISTIC_CHAT_REPLY, 0, 1);
					if (random() < 1.5 / (NumBots()+1) && random() < chat_reply) {
						//if bot replies with a chat message
						if (bx.ai.BotReplyChat(bs->cs, message, context, CONTEXT_REPLY,
																NULL, NULL,
																NULL, NULL,
																NULL, NULL,
																botname, netname)) {
							//remove the console message
							bx.ai.BotRemoveConsoleMessage(bs->cs, handle);
							bs->stand_time = FloatTime() + BotChatTime(bs);
							AIEnter_Stand(bs, "BotCheckConsoleMessages: reply chat");
							//EA_Say(bs->client, bs->cs.chatmessage);
							break;
						}
					}
				}
			}
		}
		//remove the console message
		bx.ai.BotRemoveConsoleMessage(bs->cs, handle);
	}
}

/*
==================
BotCheckEvents
==================
*/
void BotCheckForGrenades(bot_state_t *bs, entityState_t *state) {
	if((bs->flags & BFL_AVOID) || (bs->flags & BFL_ESCAPE))
		return;

	// if this is not a grenade
	if (state->eType == ET_MISSILE && state->weapon == WP_DYNAMITE && state->apos.trDelta[0]){
		bx.ai.BotAddAvoidSpot(bs->ms, state->pos.trBase, 600, AVOID_ALWAYS);
	} else if ((!Q_stricmp(g_entities[state->number].classname, "whiskey_pool")) && state->apos.trDelta[0] == 1) {
		bx.ai.BotAddAvoidSpot(bs->ms, state->pos.trBase, 100, AVOID_ALWAYS);
	} else return;

	// add to list
	/*if (bs->numexplosives >= MAX_EXPLOSIVES)
		return;

	bs->explosives[bs->numexplosives] = state->number;
	bs->numexplosives++;*/
}

/*
==================
BotCheckEvents
==================
*/
void BotCheckEvents(bot_state_t *bs, entityState_t *state) {
	int event;
	char buf[128];

	//NOTE: this sucks, we're accessing the gentity_t directly
	//but there's no other fast way to do it right now
	if (bs->entityeventTime[state->number] == g_entities[state->number].eventTime) {
		return;
	}
	bs->entityeventTime[state->number] = g_entities[state->number].eventTime;
	//if it's an event only entity
	if (state->eType > ET_EVENTS) {
		event = (state->eType - ET_EVENTS) & ~EV_EVENT_BITS;
	}
	else {
		event = state->event & ~EV_EVENT_BITS;
	}
	//
	switch(event) {
		//client obituary event
		case EV_OBITUARY:
		{
			int target, attacker, mod;

			target = state->otherEntityNum;
			attacker = state->otherEntityNum2;
			mod = state->eventParm;
			//
			if (target == bs->client) {
				bs->botdeathtype = mod;
				bs->lastkilledby = attacker;
				//
				if (target == attacker ||
					target == ENTITYNUM_NONE ||
					target == ENTITYNUM_WORLD) bs->botsuicide = qtrue;
				else bs->botsuicide = qfalse;
				//
				bs->num_deaths++;
			}
			//else if this client was killed by the bot
			else if (attacker == bs->client) {
				bs->enemydeathtype = mod;
				bs->lastkilledplayer = target;
				bs->killedenemy_time = FloatTime();
				//
				bs->num_kills++;
			}
			else if (attacker == bs->enemy && target == attacker) {
				bs->enemysuicide = qtrue;
			}
			//
			break;
		}
		case EV_GLOBAL_SOUND:
		{
			if (state->eventParm < 0 || state->eventParm >= MAX_SOUNDS) {
				BotAI_Print(PRT_ERROR, "EV_GLOBAL_SOUND: eventParm (%d) out of range\n", state->eventParm);
				break;
			}
			trap_GetConfigstring(CS_SOUNDS + state->eventParm, buf, sizeof(buf));
			/*
			if (!strcmp(buf, "sound/teamplay/flagret_red.wav")) {
				//red flag is returned
				bs->redflagstatus = 0;
				bs->flagstatuschanged = qtrue;
			}
			else if (!strcmp(buf, "sound/teamplay/flagret_blu.wav")) {
				//blue flag is returned
				bs->blueflagstatus = 0;
				bs->flagstatuschanged = qtrue;
			}
			else*/
			break;
		}
		case EV_GLOBAL_TEAM_SOUND:
		{
			break;
		}
		case EV_PLAYER_TELEPORT_IN:
		{
			VectorCopy(state->origin, lastteleport_origin);
			lastteleport_time = FloatTime();
			break;
		}
		case EV_GENERAL_SOUND:
		{
			//if this sound is played on the bot
			if (state->number == bs->client) {
				if (state->eventParm < 0 || state->eventParm >= MAX_SOUNDS) {
					BotAI_Print(PRT_ERROR, "EV_GENERAL_SOUND: eventParm (%d) out of range\n", state->eventParm);
					break;
				}
				//check out the sound
				trap_GetConfigstring(CS_SOUNDS + state->eventParm, buf, sizeof(buf));
			}
			break;
		}
		case EV_FOOTSTEP:
		case EV_FOOTSTEP_METAL:
		case EV_FOOTSPLASH:
		case EV_FOOTWADE:
		case EV_SWIM:
		case EV_FALL_SHORT:
		case EV_FALL_MEDIUM:
		case EV_FALL_FAR:
		case EV_STEP_4:
		case EV_STEP_8:
		case EV_STEP_12:
		case EV_STEP_16:
		case EV_JUMP_PAD:
		case EV_JUMP:
		case EV_TAUNT:
		case EV_WATER_TOUCH:
		case EV_WATER_LEAVE:
		case EV_WATER_UNDER:
		case EV_WATER_CLEAR:
		case EV_ITEM_PICKUP:
		case EV_NOAMMO:
		case EV_CHANGE_WEAPON:
		case EV_FIRE_WEAPON:
			//FIXME: either add to sound queue or mark player as someone making noise
			break;
		case EV_USE_ITEM0:
		case EV_USE_ITEM1:
		case EV_USE_ITEM2:
		case EV_USE_ITEM3:
		case EV_USE_ITEM4:
		case EV_USE_ITEM5:
		case EV_USE_ITEM6:
		case EV_USE_ITEM7:
		case EV_USE_ITEM8:
		case EV_USE_ITEM9:
		case EV_USE_ITEM10:
		case EV_USE_ITEM11:
		case EV_USE_ITEM12:
		case EV_USE_ITEM13:
		case EV_USE_ITEM14:
			break;
	}
}

/*
==================
BotCheckSnapshot
==================
*/
void BotCheckSnapshot(bot_state_t *bs) {
	int ent;
	entityState_t state;

	//remove all avoid spots
	bx.ai.BotAddAvoidSpot(bs->ms, vec3_origin, 0, AVOID_CLEAR);
	//reset kamikaze body
	bs->kamikazebody = 0;
	bs->flags &= ~BFL_ATTACK;
	bs->flags &= ~BFL_ATTACK2;
	bs->pistol_trigger = 0;
	ent = 0;
	while( ( ent = BotAI_GetSnapshotEntity( bs->client, ent, &state ) ) != -1 ) {
		//check the entity state for events
		BotCheckEvents(bs, &state);
		//check for grenades the bot should avoid
		BotCheckForGrenades(bs, &state);
		//
	}
	//check the player state for events
	BotAI_GetEntityState(bs->client, &state);
	//copy the player state events to the entity state
	state.event = bs->cur_ps.externalEvent;
	state.eventParm = bs->cur_ps.externalEventParm;
	//
	BotCheckEvents(bs, &state);
}

/*
==================
BotCheckAir
==================
*/
void BotCheckAir(bot_state_t *bs) {
	if (bx.aas.AAS_PointContents(bs->eye) & (CONTENTS_WATER|CONTENTS_SLIME|CONTENTS_LAVA)) {
		return;
	}
	bs->lastair_time = FloatTime();
}

/*
==================
BotAlternateRoute
==================
*/
bot_goal_t *BotAlternateRoute(bot_state_t *bs, bot_goal_t *goal) {
	int t;

	// if the bot has an alternative route goal
	if (bs->altroutegoal.areanum) {
		//
		if (bs->reachedaltroutegoal_time)
			return goal;
		// travel time towards alternative route goal
		t = bx.aas.AAS_AreaTravelTimeToGoalArea(bs->areanum, bs->origin, bs->altroutegoal.areanum, bs->tfl);
		if (t && t < 20) {
			//BotAI_Print(PRT_MESSAGE, "reached alternate route goal\n");
			bs->reachedaltroutegoal_time = FloatTime();
		}
		memcpy(goal, &bs->altroutegoal, sizeof(bot_goal_t));
		return &bs->altroutegoal;
	}
	return goal;
}

/*
==================
BotGetAlternateRouteGoal
==================
*/
int BotGetAlternateRouteGoal(bot_state_t *bs, int base) {
	aas_altroutegoal_t *altroutegoals;
	bot_goal_t *goal;
	int numaltroutegoals, rnd;

	if (base == TEAM_RED) {
		altroutegoals = red_altroutegoals;
		numaltroutegoals = red_numaltroutegoals;
	}
	else {
		altroutegoals = blue_altroutegoals;
		numaltroutegoals = blue_numaltroutegoals;
	}
	if (!numaltroutegoals)
		return qfalse;
	rnd = (float) random() * numaltroutegoals;
	if (rnd >= numaltroutegoals)
		rnd = numaltroutegoals-1;
	goal = &bs->altroutegoal;
	goal->areanum = altroutegoals[rnd].areanum;
	VectorCopy(altroutegoals[rnd].origin, goal->origin);
	VectorSet(goal->mins, -8, -8, -8);
	VectorSet(goal->maxs, 8, 8, 8);
	goal->entitynum = 0;
	goal->iteminfo = 0;
	goal->number = 0;
	goal->flags = 0;
	//
	bs->reachedaltroutegoal_time = 0;
	return qtrue;
}

/*
==================
BotSetupAlternateRouteGoals
==================
*/
void BotSetupAlternativeRouteGoals(void) {

	if (altroutegoals_setup)
		return;
	altroutegoals_setup = qtrue;
}

/*
==================
BotDeathmatchAI
==================
*/
void BotDeathmatchAI(bot_state_t *bs, float thinktime) {
	char gender[144], name[144], buf[144];
	char userinfo[MAX_INFO_STRING];
	int i;

	//if the bot has just been setup
	if (bs->setupcount > 0) {
		bs->setupcount--;
		if (bs->setupcount > 0) return;
		//get the gender characteristic
		bx.ai.Characteristic_String(bs->character, CHARACTERISTIC_GENDER, gender, sizeof(gender));
		//set the bot gender
		trap_GetUserinfo(bs->client, userinfo, sizeof(userinfo));
		Info_SetValueForKey(userinfo, "sex", gender);
		trap_SetUserinfo(bs->client, userinfo);
		//set the team
		if ( !bs->map_restart && g_gametype.integer != GT_DUEL ) {
			Com_sprintf(buf, sizeof(buf), "team %s", bs->settings.team);
			bx.ea.EA_Command(bs->client, buf);
		}
		//set the chat gender
		if (gender[0] == 'm') bx.ai.BotSetChatGender(bs->cs, CHAT_GENDERMALE);
		else if (gender[0] == 'f')  bx.ai.BotSetChatGender(bs->cs, CHAT_GENDERFEMALE);
		else  bx.ai.BotSetChatGender(bs->cs, CHAT_GENDERLESS);
		//set the chat name
		ClientName(bs->client, name, sizeof(name));
		bx.ai.BotSetChatName(bs->cs, name, bs->client);
		//
		bs->lastframe_health = bs->inventory[INVENTORY_HEALTH];
		bs->lasthitcount = bs->cur_ps.persistant[PERS_HITS];
		//
		bs->setupcount = 0;
		//
		BotSetupAlternativeRouteGoals();
	}
	//no ideal view set
	bs->flags &= ~BFL_IDEALVIEWSET;
	//
	if (!BotIntermission(bs)) {
		//set the teleport time
		BotSetTeleportTime(bs);
		//update some inventory values
		BotUpdateInventory(bs);
		//check out the snapshot
		BotCheckSnapshot(bs);
		BotSniperUpdate(bs);
		//check for air
		BotCheckAir(bs);
		BotTrackActivity(bs);
		// check if bot should reload
		BotCheckReload(bs, bs->cur_ps.weapon, BFL_RELOAD);
		BotCheckReload(bs, bs->cur_ps.weapon2, BFL_RELOAD2);

		BotCheckBuy(bs);
	}
	//check the console messages
	BotCheckConsoleMessages(bs);
	//if not in the intermission and not in observer mode
	//if the bot has no ai node
	if (!bs->ainode) {
		AIEnter_Seek_LTG(bs, "BotDeathmatchAI: no ai node");
	}
	//if the bot entered the game less than 8 seconds ago
	if (!bs->entergamechat && bs->entergame_time > FloatTime() - 8) {
		if (BotChat_EnterGame(bs)) {
			bs->stand_time = FloatTime() + BotChatTime(bs);
			AIEnter_Stand(bs, "BotDeathmatchAI: chat enter game");
		}
		bs->entergamechat = qtrue;
	}
	//reset the node switches from the previous frame
	BotResetNodeSwitches();
	bs->weapon_why = bs->fire_why = nullptr;
	//execute AI nodes
	for (i = 0; i < MAX_NODESWITCHES; i++) {
		if (bs->ainode(bs)) break;
	}
	//if the bot removed itself :)
	if (!bs->inuse) return;
	//if the bot executed too many AI nodes
	if (i >= MAX_NODESWITCHES) {
		bx.ai.BotDumpGoalStack(bs->gs);
		bx.ai.BotDumpAvoidGoals(bs->gs);
		BotDumpNodeSwitches(bs);
		ClientName(bs->client, name, sizeof(name));
		BotAI_Print(PRT_ERROR, "%s at %1.1f switched more than %d AI nodes\n", name, FloatTime(), MAX_NODESWITCHES);
	}
	// A bot that has stood on another player's head for a second steps off, away from the
	// other's middle. On a ladder the one below can't climb on; and in the air above, a head is
	// in an area without reachabilities, so the bot had no route and stood there for good
	// (br_cobber: robbers on each other's heads on the ladder for minutes).
	if (bs->cur_ps.pm_type == PM_NORMAL && bs->cur_ps.groundEntityNum >= 0 && bs->cur_ps.groundEntityNum < MAX_CLIENTS) {
		if (!bs->onhead_time) {
			bs->onhead_time = FloatTime();
		} else if (FloatTime() > bs->onhead_time + 1) {
			vec3_t dir;
			VectorSubtract(bs->origin, g_entities[bs->cur_ps.groundEntityNum].r.currentOrigin, dir);
			dir[2] = 0;
			if (VectorNormalize(dir) < 1) {
				const float yaw = random() * 2 * M_PI;
				VectorSet(dir, cos(yaw), sin(yaw), 0);
			}
			// not BotMoveInDirection: botlib's ground is the bot file's, and in there the bot
			// is in the air, which it lets fall without a move
			bx.ea.EA_Move(bs->client, dir, 400);
		}
	} else {
		bs->onhead_time = 0;
	}
	// giving way to a teammate (BotAIBlocked)
	if (bs->cur_ps.pm_type == PM_NORMAL && FloatTime() < bs->giveway_time)
		bx.ea.EA_Move(bs->client, bs->giveway_dir, 400);
	BotLogDecisions(bs);
	//
	bs->lastframe_health = bs->inventory[INVENTORY_HEALTH];
	bs->lasthitcount = bs->cur_ps.persistant[PERS_HITS];
}

/*
==================
BotSetEntityNumForGoalWithModel
==================
*/
void BotSetEntityNumForGoalWithModel(bot_goal_t *goal, int eType, char *modelname) {
	gentity_t *ent;
	int i, modelindex;
	vec3_t dir;

	modelindex = G_ModelIndex( modelname );
	ent = &g_entities[0];
	for (i = 0; i < level.num_entities; i++, ent++) {
		if ( !ent->inuse ) {
			continue;
		}
		if ( eType && ent->s.eType != eType) {
			continue;
		}
		if (ent->s.modelindex != modelindex) {
			continue;
		}
		VectorSubtract(goal->origin, ent->s.origin, dir);
		if (VectorLengthSquared(dir) < Square(10)) {
			goal->entitynum = i;
			return;
		}
	}
}

/*
==================
BotSetEntityNumForGoal
==================
*/
void BotSetEntityNumForGoal(bot_goal_t *goal, char *classname) {
	gentity_t *ent;
	int i;
	vec3_t dir;

	ent = &g_entities[0];
	for (i = 0; i < level.num_entities; i++, ent++) {
		if ( !ent->inuse ) {
			continue;
		}
		if ( !Q_stricmp(ent->classname, classname) ) {
			continue;
		}
		VectorSubtract(goal->origin, ent->s.origin, dir);
		if (VectorLengthSquared(dir) < Square(10)) {
			goal->entitynum = i;
			return;
		}
	}
}

/*
==================
BotGoalForBSPEntity
==================
*/
int BotGoalForBSPEntity( char *classname, bot_goal_t *goal ) {
	char value[MAX_INFO_STRING];
	vec3_t origin, start, end;
	int ent, numareas, areas[10];

	memset(goal, 0, sizeof(bot_goal_t));
	for (ent = bx.aas.AAS_NextBSPEntity(0); ent; ent = bx.aas.AAS_NextBSPEntity(ent)) {
		if (!bx.aas.AAS_ValueForBSPEpairKey(ent, "classname", value, sizeof(value)))
			continue;
		if (!strcmp(value, classname)) {
			if (!bx.aas.AAS_VectorForBSPEpairKey(ent, "origin", origin))
				return qfalse;
			VectorCopy(origin, goal->origin);
			VectorCopy(origin, start);
			start[2] -= 32;
			VectorCopy(origin, end);
			end[2] += 32;
			numareas = bx.aas.AAS_TraceAreas(start, end, areas, NULL, 10);
			if (!numareas)
				return qfalse;
			goal->areanum = areas[0];
			return qtrue;
		}
	}
	return qfalse;
}

/*
==================
BotSetupDeathmatchAI
==================
*/
void BotSetupDeathmatchAI(void) {
	int ent, modelnum;
	char model[128];

	gametype = trap_Cvar_VariableIntegerValue("g_gametype");
	maxclients = trap_Cvar_VariableIntegerValue("sv_maxclients");

	trap_Cvar_Register(&bot_rocketjump, "bot_rocketjump", "1", 0);
	trap_Cvar_Register(&bot_grapple, "bot_grapple", "0", 0);
	trap_Cvar_Register(&bot_tactics, "bot_tactics", "0", 0);
	trap_Cvar_Register(&bot_rangeweapon, "bot_rangeweapon", "1", 0);
	trap_Cvar_Register(&bot_decisionlog, "bot_decisionlog", "0", 0);
	trap_Cvar_Register(&g_botSkillConfig, "g_botSkillConfig", "", CVAR_SERVERINFO);
	trap_Cvar_Register(&bot_keepoff, "bot_keepoff", "1", 0);
	trap_Cvar_Register(&bot_retreat, "bot_retreat", "1", 0);
	trap_Cvar_Register(&bot_fastchat, "bot_fastchat", "0", 0);
	trap_Cvar_Register(&bot_nochat, "bot_nochat", "0", 0);
	trap_Cvar_Register(&bot_testrchat, "bot_testrchat", "0", 0);
	trap_Cvar_Register(&bot_challenge, "bot_challenge", "0", 0);
	trap_Cvar_Register(&bot_predictobstacles, "bot_predictobstacles", "1", 0);
	trap_Cvar_Register(&g_spSkill, "g_spSkill", "2", 0);
	//

	max_bspmodelindex = 0;
	for (ent = bx.aas.AAS_NextBSPEntity(0); ent; ent = bx.aas.AAS_NextBSPEntity(ent)) {
		if (!bx.aas.AAS_ValueForBSPEpairKey(ent, "model", model, sizeof(model))) continue;
		if (model[0] == '*') {
			modelnum = atoi(model+1);
			if (modelnum > max_bspmodelindex)
				max_bspmodelindex = modelnum;
		}
	}
	//initialize the waypoint heap
	BotInitWaypoints();
}

/*
==================
BotShutdownDeathmatchAI
==================
*/
void BotShutdownDeathmatchAI(void) {
	altroutegoals_setup = qfalse;
}
