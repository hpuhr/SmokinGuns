
cmake_minimum_required(VERSION 3.12)
project(smokinguns C CXX)

# Default to Saigo since the sgame miscompiles with PNaCl. An option and not a plain variable:
# Daemon declares the same option with OFF, and under this cmake_minimum_required that clears a
# plain variable (policy CMP0077), but leaves an existing cache entry alone.
option(USE_NACL_SAIGO "Use the Saigo toolchain to build NaCl executables" ON)

set(DAEMON_DIR "" CACHE STRING "Daemon engine source dir")

# The window title, and the app id by which Linux desktops find the window's name and icon
# (else they show an installed Unvanquished); the homepath and the rest keep Daemon's names
add_compile_definitions(CLIENT_WINDOW_TITLE="Smokin' Guns" PRODUCT_APPID="org.smokin_guns.SmokinGuns")
# F12 issue reports go to this WebDAV folder (a public Nextcloud share), in a folder of the player's
# name; the cvar issue.uploadURL changes it, "" uploads none
add_compile_definitions(ISSUE_UPLOAD_URL="https://cloud.openats.at/public.php/dav/files/5zim7NMiTjxQwRQ/issues")

set(Daemon_OUT ${CMAKE_CURRENT_BINARY_DIR})
add_subdirectory("${DAEMON_DIR}" daemon_build)
include(DaemonGame)

option(BUILD_CGAME "Build client-side gamelogic" 1)
option(BUILD_SGAME "Build server-side gamelogic" 1)

if (MSVC)
    set(WARNINGS
        /wd4127 # conditional expression is constant
        /wd4201 # nameless struct
        /wd4244 # loss of precision conversion
        /wd4267 # more loss of precision
        /wd4100 # unreferenced argument
        /we4700 # use of definitely uninitialized var
    )
else()
    set(WARNINGS
        -Wno-deprecated-declarations
    )
    if (CMAKE_CXX_COMPILER_ID STREQUAL "GNU")
        list(APPEND WARNINGS -Werror=class-memaccess) # the NaCl compiler, clang, does not know it
    endif()
endif()

#####################
# Gamelogic modules #
#####################

set(BGLIST
    code/botlib/l_memory.cpp
    code/botlib/l_memory.h
    code/botlib/l_precomp.cpp
    code/botlib/l_precomp.h
    code/botlib/l_script.cpp
    code/botlib/l_script.h
    code/game/bg_lib.h
    code/game/bg_local.h
    code/game/bg_misc.cpp
    code/game/bg_pmove.cpp
    code/game/bg_public.h
    code/game/bg_qsharedcompat.h
    code/game/bg_slidemove.cpp
    code/game/bg_weaponcfg.cpp
    code/game/vmcvar.cpp
)

set(BGDEFS
    SMOKINGUNS
    Q3_VM # do we really want it?
    BOTLIB
    ENGINE_QCOMMON_SURFACEFLAGS_H_ # disable Daemon's surface flag definitions
    CONTENTS_SOLID=0x1 # surface flag needed by CM
    CONTENTS_BODY=0x2000000 # surface flag needed by CM
)

if (BUILD_SGAME)
    set(SGAMELIST
        code/botlib/aasfile.h
        code/botlib/be_aas.h
        code/botlib/be_aas_bsp.h
        code/botlib/be_aas_bspq3.cpp
        code/botlib/be_aas_cluster.cpp
        code/botlib/be_aas_cluster.h
        code/botlib/be_aas_debug.cpp
        code/botlib/be_aas_debug.h
        code/botlib/be_aas_def.h
        code/botlib/be_aas_entity.cpp
        code/botlib/be_aas_entity.h
        code/botlib/be_aas_file.cpp
        code/botlib/be_aas_file.h
        code/botlib/be_aas_funcs.h
        code/botlib/be_aas_main.cpp
        code/botlib/be_aas_main.h
        code/botlib/be_aas_move.cpp
        code/botlib/be_aas_move.h
        code/botlib/be_aas_optimize.cpp
        code/botlib/be_aas_optimize.h
        code/botlib/be_aas_reach.cpp
        code/botlib/be_aas_reach.h
        code/botlib/be_aas_route.cpp
        code/botlib/be_aas_route.h
        code/botlib/be_aas_routealt.cpp
        code/botlib/be_aas_routealt.h
        code/botlib/be_aas_sample.cpp
        code/botlib/be_aas_sample.h
        code/botlib/be_ai_char.cpp
        code/botlib/be_ai_char.h
        code/botlib/be_ai_chat.cpp
        code/botlib/be_ai_chat.h
        code/botlib/be_ai_gen.cpp
        code/botlib/be_ai_gen.h
        code/botlib/be_ai_goal.cpp
        code/botlib/be_ai_goal.h
        code/botlib/be_ai_move.cpp
        code/botlib/be_ai_move.h
        code/botlib/be_ai_weap.cpp
        code/botlib/be_ai_weap.h
        code/botlib/be_ai_weight.cpp
        code/botlib/be_ai_weight.h
        code/botlib/be_ea.cpp
        code/botlib/be_ea.h
        code/botlib/be_interface.cpp
        code/botlib/be_interface.h
        code/botlib/botlib.h
        code/botlib/l_crc.cpp
        code/botlib/l_crc.h
        code/botlib/l_libvar.cpp
        code/botlib/l_libvar.h
        code/botlib/l_log.cpp
        code/botlib/l_log.h
        code/botlib/l_struct.cpp
        code/botlib/l_struct.h
        code/botlib/l_utils.h
        code/game/ai_chat.cpp
        code/game/ai_chat.h
        code/game/ai_cmd.cpp
        code/game/ai_cmd.h
        code/game/ai_dmnet.cpp
        code/game/ai_dmnet.h
        code/game/ai_dmq3.cpp
        code/game/ai_dmq3.h
        code/game/ai_main.cpp
        code/game/ai_main.h
        code/game/ai_team.cpp
        code/game/ai_team.h
        code/game/ai_vcmd.cpp
        code/game/ai_vcmd.h
        code/game/chars.h
        code/game/g_active.cpp
        code/game/g_bot.cpp
        code/game/g_client.cpp
        code/game/g_cmds.cpp
        code/game/g_combat.cpp
        code/game/g_hit.cpp
        code/game/g_items.cpp
        code/game/g_local.h
        code/game/g_main.cpp
        code/game/g_mem.cpp
        code/game/g_misc.cpp
        code/game/g_missile.cpp
        code/game/g_mover.cpp
        code/game/g_session.cpp
        code/game/g_sg_utils.cpp
        code/game/g_spawn.cpp
        code/game/g_svcmds.cpp
        # code/game/g_syscalls.asm
        # code/game/g_syscalls.cpp
        code/game/g_target.cpp
        code/game/g_team.cpp
        code/game/g_team.h
        code/game/g_trigger.cpp
        code/game/g_unlagged.cpp
        code/game/g_utils.cpp
        code/game/g_weapon.cpp
        code/game/inv.h
        code/game/match.h
        code/game/sv_world.cpp
        code/game/syn.h
    )

    GAMEMODULE(NAME sgame
        DEFINITIONS
            ${BGDEFS}
            QAGAME
        FLAGS
            ${WARNINGS}
        FILES
            ${BGLIST}
            ${SGAMELIST}
    )

endif()

if (BUILD_CGAME)
    set(CGAMELIST
        code/cgame/cg_consolecmds.cpp
        code/cgame/cg_draw.cpp
        code/cgame/cg_drawtools.cpp
        code/cgame/cg_effects.cpp
        code/cgame/cg_fx.cpp
        code/cgame/cg_ents.cpp
        code/cgame/cg_event.cpp
        code/cgame/cg_info.cpp
        code/cgame/cg_issue.cpp
        code/cgame/cg_local.h
        code/cgame/cg_localents.cpp
        code/cgame/cg_main.cpp
        code/cgame/cg_marks.cpp
        code/cgame/cg_newdraw.cpp
        code/cgame/cg_players.cpp
        code/cgame/cg_playerstate.cpp
        code/cgame/cg_predict.cpp
        # code/cgame/cg_public.h
        code/cgame/cg_reverb.cpp
        code/cgame/cg_servercmds.cpp
        code/cgame/cg_sg_utils.cpp
        code/cgame/cg_snapshot.cpp
        # code/cgame/cg_syscalls.asm
        # code/cgame/cg_syscalls.cpp
        code/cgame/cg_unlagged.cpp
        code/cgame/cg_ui_shared.cpp
        code/cgame/cg_view.cpp
        code/cgame/cg_weapons.cpp
        code/ui/ui_atoms.cpp
        code/ui/ui_gameinfo.cpp
        code/ui/ui_local.h
        code/ui/ui_main.cpp
        code/ui/ui_players.cpp
        code/ui/ui_public.h
        #code/ui/ui_shared.cpp
        code/ui/ui_shared.h
        code/ui/ui_ui_shared.cpp
        # code/ui/ui_syscalls.asm
        # code/ui/ui_syscalls.c

    )
    GAMEMODULE(NAME cgame
        DEFINITIONS
            ${BGDEFS}
            CGAME=CGAME # avoid conflict in Daemon
        FLAGS
            ${WARNINGS}
        FILES
            ${BGLIST}
            ${CGAMELIST}
    )
endif()

#######################
# NaCl modules, too   #
#######################

# A client loads the NaCl cgame on every server without cheats, also on a local "map", so NaCl
# modules older than the native ones crash it. A build without NaCl modules of its own therefore
# also brings SGPX_NACL_BUILD_DIR up to date, the NaCl build that package-sgpx.sh configures and
# run-sgpx.sh links into the package. Nothing happens while that directory is not configured;
# set SGPX_NACL_BUILD_DIR empty to switch this off.
if (NOT BUILD_GAME_NACL)
    set(SGPX_NACL_BUILD_DIR "${CMAKE_CURRENT_SOURCE_DIR}/build/nacl" CACHE PATH
        "NaCl build to bring up to date with every build, empty for none")
    if (SGPX_NACL_BUILD_DIR AND NOT SGPX_NACL_BUILD_DIR STREQUAL CMAKE_CURRENT_BINARY_DIR)
        include(ProcessorCount)
        ProcessorCount(SGPX_NPROC)
        if (NOT SGPX_NPROC)
            set(SGPX_NPROC 4)
        endif()
        # no $(...) in the command: Ninja would take it for its own variable
        add_custom_target(sgpx-nacl-modules ALL
            COMMAND sh -c "if [ -f \"$0/CMakeCache.txt\" ]; then \"$1\" --build \"$0\" -j$2; fi"
                "${SGPX_NACL_BUILD_DIR}" "${CMAKE_COMMAND}" "${SGPX_NPROC}"
            COMMENT "Bringing the NaCl modules in ${SGPX_NACL_BUILD_DIR} up to date"
            VERBATIM)
    endif()
endif()
