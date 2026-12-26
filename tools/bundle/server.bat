@echo off
rem Start a dedicated Smokin' Guns Remastered server on UDP port 27960:
rem   server.bat [map] [engine arguments]       for example  server.bat dm_fort +set g_gametype 3
rem "set BOTS=4" before it keeps the server filled up to 4 players with bots.
setlocal
set "DIR=%~dp0"
set "DIR=%DIR:~0,-1%"
set "MAP=%~1"
if "%MAP%"=="" set "MAP=dm_fort"
if not defined BOTS set "BOTS=0"
rem The HD packages, as for the game: the server runs the rebuilt maps' BSP files from them
rem hd\extrapaks.txt lists them in the order of the Linux bundle's launcher
if not exist "%DIR%\hd\extrapaks.txt" (
	echo The HD packages are missing (hd folder^). Unpack the whole Smokin' Guns Remastered archive again.
	exit /b 1
)
rem for /f, not set /p: that reads only the first 1021 characters of the line
for /f "usebackq delims=" %%a in ("%DIR%\hd\extrapaks.txt") do set "HD=%%a"
set HDARGS=-pakpath "%DIR%\hd" -set fs_extrapaks "%HD%"
rem the engine arguments after the map
set "REST="
if not "%~1"=="" shift
:args
if "%~1"=="" goto run
set REST=%REST% %1
shift
goto args
:run
rem server.private 1: not listed on the internet, but found by the LAN list of the game
rem vm.timeout: a map may load for longer than the 2 seconds after which the engine gives up on the game code
"%DIR%\daemonded.exe" -libpath "%DIR%" -homepath "%DIR%\home-server" -set vm.timeout 30 -set fs_legacypaks 1 -set fs_basepak smokinguns/sgpx -set server.private 1 -set bot_minplayers %BOTS% %HDARGS% %REST% +map %MAP%
