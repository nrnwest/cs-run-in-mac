#!/bin/sh
set -eu
[ "$#" -eq 2 ] && [ "$(id -u)" != 0 ] || exit 2
for wine in "$@"; do
    case "$wine" in /*) ;; *) exit 2 ;; esac
    [ -x "$wine" ] || exit 2
done
src=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
echo "$work"
export WINEDEBUG=-all WINEDLLOVERRIDES='mscoree,mshtml='
i686-w64-mingw32-gcc -O2 -Wall -Werror -msse2 -mfpmath=sse "$src/ucrt-trig.c" -o "$work/hl.exe"
cp "$work/hl.exe" "$work/control.exe"
run_sample() (
    dir="$work/$1"
    mkdir "$dir"
    cd "$dir"
    export WINEPREFIX="$work/prefix-$2"
    "$3" "$work/$4.exe" > times
    cmp "$(dirname "$3")/../lib/wine/i386-windows/ucrtbase.dll" "$WINEPREFIX/drive_c/windows/syswow64/ucrtbase.dll"
)
run_sample base a "$1" hl
run_sample other b "$2" control
cmp "$work/base/trig.bin" "$work/other/trig.bin"
run_sample candidate b "$2" hl
python3 -I -B "$src/check-ucrt-trig.py" "$work/base" "$work/candidate"
