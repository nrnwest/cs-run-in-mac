#!/bin/sh
set -eu
wine=$1
case "$wine" in /*) ;; *) exit 2 ;; esac
[ -x "$wine" ] && [ "$(id -u)" != 0 ] && [ -z "${SUDO_USER:-}" ] || exit 2
src=$(cd "$(dirname "$0")" && pwd)
export WINEDEBUG=-all WINEDLLOVERRIDES='mscoree,mshtml,gameoverlayrenderer='
work=$(mktemp -d)
echo "$work"
for mode in manual autostart; do
    export WINEPREFIX="$work/test $mode"
    mkdir -p "$WINEPREFIX/drive_c"
    cd "$WINEPREFIX/drive_c"
    touch fixture-only
    if [ "$mode" = autostart ]; then touch autostart; fi
    x86_64-w64-mingw32-gcc -Wall -Werror -municode -mwindows -O2 -s "$src/../launcher/bridge/steam.c" -o bridge.exe
    i686-w64-mingw32-gcc -Wall -Werror -municode -mwindows -O2 -s "$src/handoff.c" -o bridge.setup.exe
    i686-w64-mingw32-gcc -Wall -Werror "$src/glyph-test.c" -lgdi32 -o glyph-test.exe
    "$wine" wineboot -i
    "$wine" 'C:\bridge.exe' fonts
    "$wine" 'C:\bridge.exe' fonts
    "$wine" 'C:\glyph-test.exe'
    "$wine" 'C:\bridge.exe' install
    "$wine" 'C:\bridge.exe' open
    sleep 3
    "$wine" 'C:\bridge.exe' open
    sleep 1
    tr -d '\r' < handoff.txt > actual
    printf '%s\n' setup 'setup front' client 'client front' 'client front' > expected
    diff -u expected actual
    echo "PASS $mode"
done
