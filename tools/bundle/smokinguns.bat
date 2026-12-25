@echo off
rem Start Smokin' Guns Remastered. Engine arguments may follow, for example
rem   smokinguns.bat +connect 192.168.1.10
setlocal EnableDelayedExpansion
set "DIR=%~dp0"
set "DIR=%DIR:~0,-1%"
rem The HD packages load before the 1.1 data, so their files replace those of 1.1
rem hd\extrapaks.txt lists them in the order of the Linux bundle's launcher
if not exist "%DIR%\hd\extrapaks.txt" (
	echo The HD packages are missing (hd folder^). Unpack the whole Smokin' Guns Remastered archive again.
	pause
	exit /b 1
)
set /p HD=<"%DIR%\hd\extrapaks.txt"
set HDARGS=-pakpath "%DIR%\hd" -set fs_extrapaks "!HD!"
endlocal & set "DIR=%DIR%" & set "HDARGS=%HDARGS%"
rem sv_networkScope 2: a game hosted from the menu lets players in from the internet too
start "" "%DIR%\daemon.exe" -libpath "%DIR%" -homepath "%DIR%\home" -set fs_legacypaks 1 -set fs_basepak smokinguns/sgpx -set sv_networkScope 2 %HDARGS% %*
