Smokin' Guns Remastered on the Daemon engine
============================================

Runs on 64-bit Linux from 2021 on (Debian 11, Ubuntu 21.04, Fedora 34, RHEL 9 or newer). Nothing
needs to be installed: unpack the folder anywhere and start the game from it.

Play
    ./smokinguns.sh

Every player needs this same archive: the server lets only players in whose game data matches
its own.

Join a game on another PC: open the console with the key left of 1 and type
    /connect 192.168.1.10
(the IP address of the server PC), or find it in the server list on the LAN tab. Or start
directly with
    ./smokinguns.sh +connect 192.168.1.10

Host a game
    ./server.sh                 dedicated server on map dm_fort, UDP port 27960
    ./server.sh dm_train        another map
    BOTS=4 ./server.sh          with bots up to 4 players
The server PC's firewall must let UDP port 27960 in. You can also host from the game's menu, but
then the game window is the server and the game ends when it is closed.

Your player name is your Linux user name until you choose another one in the settings
(Player); other players see it.

Report a problem: press F12 in the game or in a menu. The picture stops; drag boxes around what
is wrong, type what happened, and press Enter (Escape cancels). The report (both pictures, the
game's log, and the computer's system, processor, memory, graphics card and driver) is sent to
the developers in a folder of your player name. A copy stays in home/issues/; a report that
could not be sent goes with the next one or the next time the game starts. To send nothing,
start the game with  +set issue.uploadURL ""

Settings, screenshots and logs are kept in home/ (the game) and home-server/ (the server) in this
folder.

Needs a graphics driver with OpenGL 3.2 (any current Mesa, NVIDIA or AMD driver) and X11 or
XWayland.
