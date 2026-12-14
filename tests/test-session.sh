#!/bin/sh
set -eu
wine=$1
case "$wine" in /*) ;; *) exit 2 ;; esac
[ -x "$wine" ] && [ "$(id -u)" != 0 ] || exit 2
src=$(cd "$(dirname "$0")" && pwd)
export WINEDEBUG=-all WINEDLLOVERRIDES='mscoree,mshtml,gameoverlayrenderer='
work=$(mktemp -d)
export WINEPREFIX="$work/test session"
echo "$work"
mkdir -p "$WINEPREFIX/drive_c/Program Files (x86)/Steam"
cd "$WINEPREFIX/drive_c"
trap '"$(dirname "$wine")/wineserver" -k || true' EXIT
touch fixture-only
x86_64-w64-mingw32-gcc -Wall -Werror -municode -mwindows -O2 -s "$src/../launcher/bridge/steam.c" -o bridge.exe
i686-w64-mingw32-gcc -Wall -Werror -municode -mwindows -O2 -s "$src/session.c" -o hl.exe
cp hl.exe 'Program Files (x86)/Steam/steam.exe'
"$wine" wineboot -i
"$wine" 'C:\bridge.exe' open
"$wine" 'C:\hl.exe' &
game=$!
sleep 1
rc=0
"$wine" 'C:\bridge.exe' shutdown || rc=$?
echo "game check $rc"
[ "$rc" = 20 ]
! grep -q shutdown session.txt
"$wine" 'C:\bridge.exe' shutdown-confirmed
wait "$game"
grep -q saved session.txt
grep -q closed session.txt
"$wine" 'C:\bridge.exe' shutdown
[ "$(grep -c shutdown session.txt)" = 1 ]
[ "$(grep -c client session.txt)" = 1 ]
cat session.txt
