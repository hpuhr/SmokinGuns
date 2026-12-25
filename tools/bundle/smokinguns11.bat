@echo off
rem Start Smokin' Guns 1.1 in the resolution of the screen. Engine arguments may follow, for example
rem   smokinguns.bat +connect 192.168.1.10
rem Settings go to the folder home, so those of an older install do not get in the way.
setlocal
cd /d "%~dp0"
set W=1920
set H=1080
for /f "tokens=1,2" %%a in ('powershell -NoProfile -Command "Get-CimInstance Win32_VideoController | Where-Object CurrentHorizontalResolution | Select-Object -First 1 | ForEach-Object { [string]$_.CurrentHorizontalResolution + [char]32 + $_.CurrentVerticalResolution }" 2^>nul') do (
	set W=%%a
	set H=%%b
)
start "" smokinguns.exe +set fs_homepath "%CD%\home" +set r_mode -1 +set r_customwidth %W% +set r_customheight %H% %*
