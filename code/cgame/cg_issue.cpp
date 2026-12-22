/*
Issue reports: F12 ("reportissue") takes a screenshot and records the game state, then shows an
overlay on which the player marks areas with red rectangles (drag with the left mouse button, right
button removes the last one) and types what is wrong. Enter saves, Escape cancels. Until then the
screen stays as it was when F12 was pressed: the engine keeps that frame as an image (command
screenshotImage), which is drawn over the game, whose own picture goes on below it.

Saving writes game/issues/<stamp>.json and takes a second screenshot of the frozen frame with the red
rectangles. The screenshots are screenshots/unvanquished-issue-<stamp>.png and
...-issue-<stamp>-marked.png. The engine's command "issueReport" then packs these with daemon.log and a
description of the computer into issues/issue-<stamp>.zip and uploads it (cl_issue.cpp); after a
cancel it removes them.

The key works everywhere the cgame gets keys: in the game, in the menus (also without a map, as in the
main menu and the quit credits), in the scoreboard and intermission. The engine runs no binds in the
menus and none without a connection, so CG_IssueKey catches the key before the menus get it. The
overlay is drawn after the menus (CG_IssueFrame from CG_ROCKET_FRAME), so it is on top of everything.
*/

#include "cg_local.h"

namespace {

enum class Phase { Off, FirstShot, Edit, MarkedShot };

struct Mark { float x0, y0, x1, y1; };  // corners in the 640x480 screen space

struct {
	Phase phase = Phase::Off;
	int frames = 0;              // frames since the phase began
	std::string stamp;
	std::string state;           // JSON of the game state when F12 was pressed
	std::vector<Mark> marks;
	bool dragging = false;
	float cursorX = 320, cursorY = 240;
	std::string text;
	qhandle_t frozen = 0;        // the frame of the first screenshot
	int oldCatcher = 0;
	connstate_t connState = connstate_t::CA_DISCONNECTED;  // of the last frame
} issue;

bool InGame() {
	return issue.connState == connstate_t::CA_ACTIVE && cg.snap;
}

const char* ConnStateName( connstate_t s ) {
	switch ( s ) {
	case connstate_t::CA_UNINITIALIZED: return "uninitialized";
	case connstate_t::CA_DISCONNECTED: return "disconnected";
	case connstate_t::CA_CONNECTING: return "connecting";
	case connstate_t::CA_CHALLENGING: return "challenging";
	case connstate_t::CA_CONNECTED: return "connected";
	case connstate_t::CA_DOWNLOADING: return "downloading";
	case connstate_t::CA_LOADING: return "loading";
	case connstate_t::CA_PRIMED: return "primed";
	case connstate_t::CA_ACTIVE: return "active";
	}
	return "unknown";
}

// what the player sees: a menu, the intermission, the duel intro, the scoreboard or the game
std::string Screen() {
	if ( !InGame() ) {
		return "menu";
	}
	if ( CG_Key_GetCatcher() & KEYCATCH_UI ) {
		return "ingame_menu";
	}
	if ( cg.snap->ps.pm_type == PM_INTERMISSION ) {
		return "intermission";
	}
	if ( cg.introstart ) {
		return "duel_intro";
	}
	if ( cg.showScores ) {
		return "scoreboard";
	}
	return "game";
}

// Without a map CG_Init has not run: take the screen size and the shaders that the drawing needs
void SetUpScreen() {
	if ( InGame() ) {
		return;
	}
	const WindowConfig& wc = UI_WindowConfig();
	cgs.glconfig = wc;
	cgs.screenXScale = wc.vidWidth / 640.0;
	cgs.screenYScale = wc.vidHeight / 480.0;
	cgs.media.charsetShader = trap_R_RegisterShader( "gfx/2d/bigchars", RSF_2D );
	cgs.media.whiteShader = trap_R_RegisterShader( "white", RSF_2D );
}

// frames to wait after asking for a screenshot: the engine runs the command at the start of the next
// frame and saves the picture at the end of it
const int SHOT_FRAMES = 3;

std::string JsonString( const std::string& s ) {
	std::string out = "\"";
	for ( unsigned char c : s ) {
		if ( c == '"' || c == '\\' ) { out += '\\'; out += c; }
		else if ( c == '\n' ) out += "\\n";
		else if ( c < 0x20 ) out += Str::Format( "\\u%04x", c );
		else out += c;
	}
	return out + "\"";
}

std::string JsonVec( const vec3_t v ) {
	return Str::Format( "[%.2f, %.2f, %.2f]", v[0], v[1], v[2] );
}

std::string CvarJson( const char* name ) {
	char buf[MAX_CVAR_VALUE_STRING];
	trap_Cvar_VariableStringBuffer( name, buf, sizeof( buf ) );
	return JsonString( buf );
}

std::string GameplayState();

// everything that helps to find or reproduce the problem, taken when F12 was pressed
std::string GameState() {
	std::string s = "{\n";
	s += "    \"screen\": " + JsonString( Screen() ) + ",\n";
	s += "    \"connection\": " + JsonString( ConnStateName( issue.connState ) ) + ",\n";
	s += "    \"menus\": [";
	bool first = true;
	for ( const std::string& name : UI_OpenMenus() ) {
		s += ( first ? "" : ", " ) + JsonString( name );
		first = false;
	}
	s += "],\n";
	if ( InGame() ) {
		s += GameplayState();
	}
	s += Str::Format( "    \"video\": {\"width\": %d, \"height\": %d},\n", cgs.glconfig.vidWidth, cgs.glconfig.vidHeight );
	s += "    \"cvars\": {";
	const char* cvars[] = { "version", "fs_extrapaks", "fs_basepak", "sv_cheats", "timescale", "com_maxfps", "cg_fov",
		"r_mode", "r_fullscreen", "r_customwidth", "r_customheight", "r_picmip", "r_gamma",
		"r_ext_texture_filter_anisotropic", "vm.cgame.type", "vm.sgame.type", "g_gametype" };
	for ( size_t i = 0; i < ARRAY_LEN( cvars ); i++ ) {
		s += Str::Format( "%s\"%s\": ", i ? ", " : "", cvars[i] ) + CvarJson( cvars[i] );
	}
	s += "}\n}";
	return s;
}

// map, camera, crosshair, player and time: only with a map
std::string GameplayState() {
	const playerState_t& ps = cg.predictedPlayerState;
	const char* info = CG_ConfigString( CS_SERVERINFO );

	vec3_t forward, end;
	AngleVectors( cg.refdefViewAngles, forward, nullptr, nullptr );
	VectorMA( cg.refdef.vieworg, 8192, forward, end );
	trace_t tr;
	CG_Trace( &tr, cg.refdef.vieworg, nullptr, nullptr, end, ps.clientNum, MASK_SHOT );

	std::string s;
	s += "    \"map\": " + JsonString( Info_ValueForKey( info, "mapname" ) ) + ",\n";
	s += "    \"gametype\": " + std::to_string( cgs.gametype ) + ",\n";
	s += "    \"server_info\": " + JsonString( info ) + ",\n";
	s += "    \"camera\": {\"origin\": " + JsonVec( cg.refdef.vieworg ) + ", \"angles\": "
		+ JsonVec( cg.refdefViewAngles ) + ", \"fov\": [" + Str::Format( "%.1f, %.1f", cg.refdef.fov_x, cg.refdef.fov_y )
		+ "], \"setviewpos\": " + JsonString( Str::Format( "setviewpos %.0f %.0f %.0f %.0f", ps.origin[0], ps.origin[1],
			ps.origin[2], ps.viewangles[YAW] ) ) + "},\n";
	s += "    \"crosshair\": {\"end\": " + JsonVec( tr.endpos ) + Str::Format( ", \"fraction\": %.4f", tr.fraction )
		+ ", \"entity\": " + std::to_string( tr.entityNum ) + ", \"surface_flags\": " + std::to_string( tr.surfaceFlags )
		+ ", \"contents\": " + std::to_string( tr.contents ) + "},\n";
	s += "    \"player\": {\"client\": " + std::to_string( ps.clientNum ) + ", \"name\": "
		+ JsonString( cgs.clientinfo[ps.clientNum].name ) + ", \"origin\": " + JsonVec( ps.origin )
		+ ", \"view_angles\": " + JsonVec( ps.viewangles ) + ", \"velocity\": " + JsonVec( ps.velocity )
		+ ", \"pm_type\": " + std::to_string( ps.pm_type ) + ", \"team\": " + std::to_string( ps.persistant[PERS_TEAM] )
		+ ", \"health\": " + std::to_string( ps.stats[STAT_HEALTH] ) + ", \"weapon\": " + std::to_string( ps.weapon )
		+ "},\n";
	s += "    \"time\": {\"cg_time\": " + std::to_string( cg.time ) + ", \"server_time\": "
		+ std::to_string( cg.snap ? cg.snap->serverTime : 0 ) + ", \"level_start\": " + std::to_string( cgs.levelStartTime )
		+ ", \"frame_ms\": " + std::to_string( cg.frametime ) + "},\n";
	return s;
}

void Screenshot( const std::string& name ) {
	trap_SendConsoleCommand( ( "screenshotPNG " + name + "\n" ).c_str() );
}

void WriteFile( const std::string& path, const std::string& data ) {
	fileHandle_t f;
	if ( trap_FS_FOpenFile( path.c_str(), &f, fsMode_t::FS_WRITE ) < 0 ) {
		CG_Printf( "^1Could not write %s\n", path.c_str() );
		return;
	}
	trap_FS_Write( data.data(), data.size(), f );
	trap_FS_FCloseFile( f );
}

// the engine packs the report (or removes a cancelled one) and uploads it
void SendReport() {
	trap_SendConsoleCommand( ( "issueReport " + issue.stamp + "\n" ).c_str() );
}

void DrawFrozen() {
	if ( issue.frozen ) {
		trap_R_SetColor( nullptr );
		trap_R_DrawStretchPic( 0, 0, cgs.glconfig.vidWidth, cgs.glconfig.vidHeight, 0, 0, 1, 1, issue.frozen );
	}
}

void WriteReport( bool cancelled ) {
	std::string s = "{\n";
	s += "  \"stamp\": " + JsonString( issue.stamp ) + ",\n";
	s += std::string( "  \"cancelled\": " ) + ( cancelled ? "true" : "false" ) + ",\n";
	s += "  \"description\": " + JsonString( issue.text ) + ",\n";
	s += "  \"marks\": [";
	for ( size_t i = 0; i < issue.marks.size(); i++ ) {
		const Mark& m = issue.marks[i];
		// as fractions of the screenshot's width and height
		s += Str::Format( "%s{\"x\": %.4f, \"y\": %.4f, \"w\": %.4f, \"h\": %.4f}", i ? ", " : "",
			std::min( m.x0, m.x1 ) / 640, std::min( m.y0, m.y1 ) / 480, fabsf( m.x1 - m.x0 ) / 640, fabsf( m.y1 - m.y0 ) / 480 );
	}
	s += "],\n";
	s += "  \"screenshot\": \"unvanquished-issue-" + issue.stamp + ".png\",\n";
	s += "  \"screenshot_marked\": \"unvanquished-issue-" + issue.stamp + "-marked.png\",\n";
	s += "  \"state\": " + issue.state + "\n}\n";
	WriteFile( "issues/" + issue.stamp + ".json", s );
}

void Finish() {
	issue.phase = Phase::Off;
	CG_Key_SetCatcher( issue.oldCatcher );
}

void DrawMarks() {
	const float red[4] = { 1, 0, 0, 1 };
	for ( const Mark& m : issue.marks ) {
		CG_DrawRect( std::min( m.x0, m.x1 ), std::min( m.y0, m.y1 ), fabsf( m.x1 - m.x0 ), fabsf( m.y1 - m.y0 ), 1.5f, red );
	}
}

void Start() {
	if ( issue.phase != Phase::Off ) {
		return;
	}
	SetUpScreen();
	qtime_t t;
	Com_RealTime( &t );
	issue.stamp = Str::Format( "%04d%02d%02d-%02d%02d%02d", t.tm_year + 1900, t.tm_mon + 1, t.tm_mday, t.tm_hour, t.tm_min, t.tm_sec );
	issue.state = GameState();
	issue.marks.clear();
	issue.text.clear();
	issue.dragging = false;
	issue.oldCatcher = CG_Key_GetCatcher();
	CG_Key_SetCatcher( issue.oldCatcher | KEYCATCH_CGAME );
	issue.frozen = 0;
	// in one frame: the image is the same picture as the screenshot
	trap_SendConsoleCommand( ( "screenshotPNG issue-" + issue.stamp + "; screenshotImage _issue/" + issue.stamp
		+ "\n" ).c_str() );
	issue.phase = Phase::FirstShot;
	issue.frames = 0;
}

class ReportIssueCmd : public Cmd::StaticCmd {
public:
	ReportIssueCmd() : StaticCmd( "reportissue", "mark a problem on the screen and send a report" ) {}

	void Run( const Cmd::Args& ) const override {
		Start();
	}
};
ReportIssueCmd reportIssueRegistration;

}  // namespace

// The key of "reportissue" (F12 when nothing is bound to it) starts a report on any screen
bool CG_IssueKey( Keyboard::Key key ) {
	if ( issue.phase != Phase::Off ) {
		return false;
	}
	auto keys = trap_Key_GetKeysForBinds( 0, { "reportissue" } );
	bool bound = !keys.empty() && !keys[0].empty();
	bool match = bound ? std::find( keys[0].begin(), keys[0].end(), key ) != keys[0].end()
		: key == Keyboard::Key( K_F12 );
	if ( !match ) {
		return false;
	}
	Start();
	return true;
}

bool CG_IssueActive() {
	return issue.phase != Phase::Off;
}

void CG_IssueKeyEvent( int key, bool down ) {
	if ( issue.phase != Phase::Edit ) {
		return;
	}
	if ( key == K_MOUSE1 ) {
		if ( down ) {
			issue.marks.push_back( { issue.cursorX, issue.cursorY, issue.cursorX, issue.cursorY } );
			issue.dragging = true;
		} else if ( issue.dragging ) {
			issue.dragging = false;
			const Mark& m = issue.marks.back();
			if ( fabsf( m.x1 - m.x0 ) < 2 && fabsf( m.y1 - m.y0 ) < 2 ) {
				issue.marks.pop_back();  // a click, not a drag
			}
		}
		return;
	}
	if ( !down ) {
		return;
	}
	if ( key & K_CHAR_FLAG ) {
		int c = key & ~K_CHAR_FLAG;
		if ( c >= 32 && c < 127 && issue.text.size() < 500 ) {
			issue.text.push_back( c );
		}
	} else if ( key == K_MOUSE2 ) {
		if ( !issue.marks.empty() && !issue.dragging ) {
			issue.marks.pop_back();
		}
	} else if ( key == K_BACKSPACE ) {
		if ( !issue.text.empty() ) {
			issue.text.pop_back();
		}
	} else if ( key == K_ENTER || key == K_KP_ENTER ) {
		issue.dragging = false;
		WriteReport( false );
		issue.phase = Phase::MarkedShot;  // the screenshot is asked for once a frame without the panel is drawn
		issue.frames = 0;
	} else if ( key == K_ESCAPE ) {
		WriteReport( true );
		SendReport();
		Finish();
		CG_Printf( "Issue report cancelled\n" );
	}
}

void CG_IssueMouseEvent( int x, int y ) {
	issue.cursorX = Math::Clamp( (float) x, 0.0f, 640.0f );
	issue.cursorY = Math::Clamp( (float) y, 0.0f, 480.0f );
	if ( issue.dragging && !issue.marks.empty() ) {
		issue.marks.back().x1 = issue.cursorX;
		issue.marks.back().y1 = issue.cursorY;
	}
}

void CG_IssueFrame( connstate_t connState ) {
	issue.connState = connState;
	switch ( issue.phase ) {
	case Phase::Off:
		return;
	case Phase::FirstShot:  // nothing on top of the scene until the clean screenshot is taken
		if ( ++issue.frames >= SHOT_FRAMES ) {
			issue.phase = Phase::Edit;
			issue.frozen = trap_R_RegisterShader( ( "_issue/" + issue.stamp ).c_str(), RSF_2D | RSF_NOMIP );
		}
		return;
	case Phase::MarkedShot:  // only the frozen frame and the marks in the second screenshot
		DrawFrozen();
		DrawMarks();
		if ( ++issue.frames == 2 ) {
			Screenshot( "issue-" + issue.stamp + "-marked" );
		} else if ( issue.frames >= 2 + SHOT_FRAMES ) {
			Finish();
			SendReport();
		}
		return;
	case Phase::Edit:
		break;
	}
	// other code may drop the catcher (for example when the scoreboard closes): keep the mouse and keys
	CG_Key_SetCatcher( CG_Key_GetCatcher() | KEYCATCH_CGAME );
	DrawFrozen();
	DrawMarks();

	const float panel[4] = { 0, 0, 0, 0.75f };
	const float white[4] = { 1, 1, 1, 1 };
	const float grey[4] = { 0.75f, 0.75f, 0.75f, 1 };
	const float red[4] = { 1, 0, 0, 1 };
	const int cw = 6, ch = 10;
	CG_FillRect( 0, 0, 640, 44, panel );
	CG_DrawStringExt( 6, 4, "REPORT AN ISSUE: drag to mark an area, right click removes the last mark", grey, true, false, cw, ch, 0 );
	CG_DrawStringExt( 6, 16, "Type what is wrong, ENTER saves and sends the report, ESC cancels", grey, true, false, cw, ch, 0 );
	// the end of the text if it is longer than the line, and a blinking caret
	const size_t room = ( 640 - 12 ) / cw - 1;
	std::string line = issue.text.size() > room ? issue.text.substr( issue.text.size() - room ) : issue.text;
	if ( ( trap_Milliseconds() / 400 ) & 1 ) {
		line += "_";
	}
	CG_DrawStringExt( 6, 30, line.c_str(), white, true, false, cw, ch, 0 );

	// cursor: a small red cross
	CG_FillRect( issue.cursorX - 6, issue.cursorY - 0.5f, 12, 1, red );
	CG_FillRect( issue.cursorX - 0.5f, issue.cursorY - 6, 1, 12, red );
}
