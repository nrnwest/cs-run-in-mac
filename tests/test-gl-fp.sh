#!/bin/sh
set -eu
wine=$1
case "$wine" in /*) ;; *) exit 2 ;; esac
[ -x "$wine" ] && [ "$(id -u)" != 0 ] || exit 2
src=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
echo "$work"
cd "$work"
export WINEPREFIX="$work/prefix" WINEDEBUG=-all WINEDLLOVERRIDES='mscoree,mshtml,gameoverlayrenderer='
export WINE_CS_FRAMES=1 WINE_CS_GL_BATCH=1 WINE_CS_GL_STREAM=1 WINE_CS_GL_INDEXED=1 WINE_CS_GL_STATE=1
for math in 387 sse; do
    i686-w64-mingw32-gcc -Wall -Werror -O2 -msse2 "-mfpmath=$math" "$src/gl-batch.c" \
        -DTEST_GEOMETRY -lopengl32 -lgdi32 -o "$math.exe"
done
i=0
for math in 387 sse sse 387; do
    cp "$math.exe" hl.exe
    "$wine" "$work/hl.exe" > "$i.times"
    mv "$WINEPREFIX"/drive_c/CSMac-frames-*.csv "$i.csv"
    mv "$WINEPREFIX/drive_c/geometry.rgba" "$i.rgba"
    cmp 0.rgba "$i.rgba"
    i=$((i+1))
done
python3 -I -B - <<'PY'
import csv
from pathlib import Path
from statistics import median

samples = []
for i in range(4):
    with open(f'{i}.csv') as stream:
        rows = list(csv.DictReader(stream))
    times = list(map(float, Path(f'{i}.times').read_text().split()))
    if len(rows) != 13 or len(times) != 13 or Path(f'{i}.rgba').stat().st_size != 13*32*32*4:
        raise SystemExit('Неповна вибірка')
    samples.append((rows, times))
for scene in (5, 8, 12):
    counts = {rows[scene]['calls'] for rows, _ in samples}
    if len(counts) != 1 or int(next(iter(counts))) < 100000:
        raise SystemExit('Кількість команд змінилася')
    for name, pair in [('x87', (0, 3)), ('SSE2', (1, 2))]:
        times = [samples[i][1][scene] for i in pair]
        print(scene, name, 'час до glFinish включно, мс', times, 'медіана', round(median(times), 3))
PY
