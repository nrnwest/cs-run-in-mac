#!/bin/sh
set -eu

if [ "$(id -u)" = 0 ] || [ -n "${SUDO_USER:-}" ]; then
    echo 'Запустіть гру без sudo.' >&2
    exit 1
fi

wine="$HOME/.cs-run-in-mac/current/build/wine"
export WINEPREFIX="$HOME/.cs-run-in-mac/prefix"
if [ ! -x "$wine" ]; then
    wine="$HOME/wine-work/wine-dev-11-r2/build/wine"
    export WINEPREFIX="$HOME/wine-work/steam-dev-11"
fi
export WINE_CS_STEAM_GPU=1
export WINEDEBUG=-all
export WINEDLLOVERRIDES='mscoree,mshtml,gameoverlayrenderer='
exec "$wine" \
    'C:\Program Files (x86)\Steam\steam.exe' -cef-disable-gpu \
    -applaunch 10
