#!/bin/sh
set -eu
src=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
echo "$work"
[ "$(id -u)" != 0 ] && [ "$#" -ge 2 ] || exit 2
cd "$work"
export WINEDEBUG=-all WINEDLLOVERRIDES='mscoree,mshtml,gameoverlayrenderer='
export WINE_CS_GL_BATCH=1 WINE_CS_GL_STREAM=1 WINE_CS_GL_INDEXED=1 WINE_CS_GL_STATE=1 WINE_CS_FRAMES=0
i686-w64-mingw32-gcc -Wall -Werror -O2 -msse2 -mfpmath=sse "$src/gl-batch.c" -DTEST_HEAVY -lopengl32 -lgdi32 -o hl.exe
n=0
for wine in "$@"; do
    case "$wine" in /*) ;; *) exit 2 ;; esac
    export WINEPREFIX="$work/p$n"
    "$wine" "$work/hl.exe" > "times$n"
    cmp p0/drive_c/heavy.rgba "$WINEPREFIX/drive_c/heavy.rgba"
    python3 -I -B - "times$n" <<'PY'
import statistics, sys
from pathlib import Path
pixels = (Path('p'+sys.argv[1][5:])/'drive_c/heavy.rgba').read_bytes()
assert len(pixels) == 6*4096, 'Відсутній змішаний кадр'
assert pixels[4*4096:5*4096] == pixels[3*4096:4*4096], 'Знімки масивів не збігаються'
assert sum(pixels[4*4096:5*4096:4]) == 500*255, 'Очікуємо 500 червоних пікселів'
rows = [line.split() for line in open(sys.argv[1])]
for i, name in enumerate(('408k', '544k', 'pairs', 'arrays', 'snapshot', 'mixed')):
    sent, total = [sorted(float(r[k]) for r in rows if r[0] == str(i)) for k in (1, 2)]
    assert len(total) == 30
    print(name, statistics.median(sent), statistics.median(total), total[28])
PY
    n=$((n+1))
done
