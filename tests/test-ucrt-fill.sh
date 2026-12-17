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
cd "$work"
i686-w64-mingw32-gcc -Wall -Werror -O2 -msse2 -mfpmath=sse "$src/ucrt-fill.c" -o hl.exe
cp hl.exe control.exe
export WINEDLLOVERRIDES='mscoree,mshtml=' WINEDEBUG=-all
for key in a0 b0 a1 b1 b2 a2; do
    case "$key" in a*) wine="$1";; b*) wine="$2";; esac
    case "$key" in *0) exe=control;; *) exe=hl;; esac
    export WINEPREFIX="$work/p${key%?}"
    "$wine" "$work/$exe.exe" > "$key"
    cmp "$(dirname "$wine")/../lib/wine/i386-windows/ucrtbase.dll" "$WINEPREFIX/drive_c/windows/syswow64/ucrtbase.dll"
done
python3 -I -B - <<'PY'
import math
from pathlib import Path
import statistics


def load(name):
    data = list(map(float, Path(name).read_text().split()))
    if len(data) != 39 or not all(0 < x < math.inf for x in data):
        raise ValueError('Некоректна вибірка часу')
    return [statistics.median(data[i+2:i+13]) for i in (0, 13, 26)]


passed = True
for pair in '012':
    a, b = load('a'+pair), load('b'+pair)
    print(pair, a, b, [round(100*(1-y/x), 2) for x, y in zip(a, b)])
    if pair != '0':
        passed &= b[0] <= 1.05*a[0] and b[1] <= .8*a[1] and b[2] <= .8*a[2]
if not passed:
    raise SystemExit('RED — не досягнуто порогів memset')
print('GREEN — перевірено межі, вміст та час memset')
PY
