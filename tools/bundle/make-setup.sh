#!/bin/bash
# Make the player guide build/bundle/setup.pdf from setup.html:
#   tools/bundle/make-setup.sh [server_info.txt]
# The server's password is not in the repo: it comes from the server_info.txt of the LAN folder.
set -eu
REPO=$(cd "$(dirname "$0")/../.." && pwd)
INFO=${1:-$HOME/Nextcloud/share/privat/LAN/server_info.txt}
export PASSWORD=$(sed -nE 's/^passwor[td]: *"?([^" ]+)"?.*/\1/p' "$INFO" | head -n 1)
[ -n "$PASSWORD" ] || { echo "no password in $INFO" >&2; exit 1; }
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
cp -r "$REPO/tools/bundle/setup" "$WORK/"
python3 -c 'import os,sys,html; sys.stdout.write(sys.stdin.read().replace("@PASSWORD@", html.escape(os.environ["PASSWORD"])))' \
	< "$REPO/tools/bundle/setup.html" > "$WORK/setup.html"
google-chrome --headless --disable-gpu --user-data-dir="$WORK/chrome" --no-pdf-header-footer --allow-file-access-from-files \
	--print-to-pdf="$REPO/build/bundle/setup.pdf" "file://$WORK/setup.html" 2> /dev/null
pdfinfo "$REPO/build/bundle/setup.pdf" | grep Pages
