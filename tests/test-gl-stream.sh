#!/bin/sh
set -eu
wine=$1
case "$wine" in /*) ;; *) exit 2 ;; esac
[ -x "$wine" ] && [ "$(id -u)" != 0 ] || exit 2
src=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
echo "$work"
export WINEPREFIX="$work/prefix" WINEDEBUG=-all WINEDLLOVERRIDES='mscoree,mshtml,gameoverlayrenderer='
export WINE_CS_FRAMES=1 WINE_CS_GL_BATCH=1
cd "$work"
i686-w64-mingw32-gcc -Wall -Werror -O2 "$src/gl-batch.c" -DTEST_FRAMES -DTEST_STREAM -lopengl32 -lgdi32 -o hl.exe
for mode in 0 1; do
    WINE_CS_GL_STREAM=$mode "$wine" "$work/hl.exe" > "run$mode"
    cat "run$mode"
    mv "$WINEPREFIX"/drive_c/CSMac-frames-*.csv "frames$mode.csv"
done
python3 -I -B - <<'PY'
from pathlib import Path
from statistics import median
import csv


def result(mode):
    rows = Path('run' + mode).read_text().splitlines()[1:]
    assert len(rows) == 4 and all('red=255 err=0' in row for row in rows)
    with open('frames' + mode + '.csv') as stream:
        samples = list(csv.DictReader(stream))
    assert len(samples) == 4
    assert all(int(s['calls']) >= 260000 for s in samples)
    return median(float(row.split()[2]) for row in rows[1:]), int(samples[-1]['batches'])


before, after = result('0'), result('1')
print('Час у мс і кількість груп', before, after)
assert after[1] < before[1] / 3, 'Забагато переходів між WoW64 та OpenGL'
# 0028 makes the run without grouping faster too, about 57 to 43 ms on an M1 Pro, so the difference is smaller.
assert after[0] < 0.9 * before[0], 'Виграш часу менший за 10%'
PY
