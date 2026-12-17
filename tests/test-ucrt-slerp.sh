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
i686-w64-mingw32-gcc -O2 -Wall -Werror -msse2 -mfpmath=sse "$src/ucrt-slerp.c" -o "$work/hl.exe"
cp "$work/hl.exe" "$work/control.exe"
mode=--weights
file=sample.bin
if [ "${CS_MIXED:-0}" = 1 ]; then
    mode=--mixed
    file=mixed.bin
fi
run_sample() (
    mkdir "$work/$1"
    cd "$work/$1"
    export WINEPREFIX="$work/prefix-$2"
    "$3" "$work/$4.exe" "$mode" > times
    cmp "$(dirname "$3")/../lib/wine/i386-windows/ucrtbase.dll" "$WINEPREFIX/drive_c/windows/syswow64/ucrtbase.dll"
)
run_sample ca a "$1" control
run_sample cb b "$2" control
cmp "$work/ca/$file" "$work/cb/$file"
run_sample a1 a "$1" hl
run_sample b1 b "$2" hl
run_sample b2 b "$2" hl
run_sample a2 a "$1" hl
python3 -I -B "$src/check-slerp.py" "$work" "$mode"
if [ "${CS_SCAN_FLOAT:-0}" = 1 ]; then
    (cd "$work/a1" && WINEPREFIX="$work/prefix-a" "$1" "$work/hl.exe" --scan)
    (cd "$work/b1" && WINEPREFIX="$work/prefix-b" "$2" "$work/hl.exe" --scan)
    [ "$(wc -c < "$work/a1/angles.bin")" -eq 872415232 ]
    cmp "$work/a1/angles.bin" "$work/b1/angles.bin"
    echo "Збіг для всіх 218103808 входів float"
fi
