Smokin' Guns Remastered on the Daemon engine, for Windows
=========================================================

Runs on 64-bit Windows 10 and 11. Nothing needs to be installed: unpack the zip anywhere (a path
you can write to, not Program Files) and start the game from the folder.

Play
    double-click smokinguns.bat

Windows may warn about an unknown program ("Windows protected your PC"): choose "More info" and
"Run anyway". Every player needs this same game data (the Windows and the Linux bundle of one
version have the same): the server lets only players in whose game data matches its own.

Join a game on another PC: open the console with the key left of 1 and type
    /connect 192.168.1.10
(the IP address of the server PC), or find it in the server list on the LAN tab. Or start
directly from a command prompt in this folder with
    smokinguns.bat +connect 192.168.1.10

Host a game, from a command prompt in this folder
    server.bat                  dedicated server on map dm_fort, UDP port 27960
    server.bat dm_train         another map
    set BOTS=4
    server.bat                  with bots up to 4 players
Allow the program through the Windows firewall when Windows asks (private networks), so that
UDP port 27960 is let in. You can also host from the game's menu, but then the game window is the
server and the game ends when it is closed.

Your player name is your Windows user name until you choose another one in the settings
(Player); other players see it.

Report a problem: press F12 in the game or in a menu. The picture stops; drag boxes around what
is wrong, type what happened, and press Enter (Escape cancels). The report (both pictures, the
game's log, and the computer's system, processor, memory, graphics card and driver) is sent to
the developers in a folder of your player name. A copy stays in home\issues\; a report that
could not be sent goes with the next one or the next time the game starts. To send nothing,
start the game with  +set issue.uploadURL ""

Settings, screenshots and logs are kept in home\ (the game) and home-server\ (the server) in this
folder.

Needs a graphics driver with OpenGL 3.2 (any current NVIDIA, AMD or Intel driver).
