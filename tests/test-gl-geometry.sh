#!/bin/sh
set -eu
wine=$1
case "$wine" in /*) ;; *) exit 2 ;; esac
[ -x "$wine" ] && [ "$(id -u)" != 0 ] || exit 2
src=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
echo "$work"
export WINEPREFIX="$work/prefix" WINEDEBUG=-all WINEDLLOVERRIDES='mscoree,mshtml,gameoverlayrenderer='
export WINE_CS_FRAMES=1 WINE_CS_GL_BATCH=1 WINE_CS_GL_STREAM=1
export WINE_CS_GL_INDEXED=1 WINE_CS_GL_STATE=1
cd "$work"
i686-w64-mingw32-gcc -Wall -Werror -O2 "$src/gl-batch.c" -DTEST_GEOMETRY -lopengl32 -lgdi32 -o hl.exe
WINE_CS_GL_INDEXED=0 WINE_CS_GL_STATE=0 WINE_CS_FRAMES=0 "$wine" "$work/hl.exe" > control
mv "$WINEPREFIX/drive_c/geometry.rgba" control.rgba
"$wine" "$work/hl.exe" > times
cmp control.rgba "$WINEPREFIX/drive_c/geometry.rgba"
# The same picture with the drawing on a second thread.
mkdir second
mv "$WINEPREFIX"/drive_c/CSMac-frames-*.csv "$WINEPREFIX/drive_c/geometry.rgba" second
WINE_CS_GL_THREAD=1 WINE_CS_FRAMES=0 "$wine" "$work/hl.exe" >/dev/null
cmp control.rgba "$WINEPREFIX/drive_c/geometry.rgba"
mv second/CSMac-frames-*.csv "$WINEPREFIX/drive_c/"
python3 -I -B - <<'PY'
import csv
from pathlib import Path
from statistics import median

with next(Path('prefix/drive_c').glob('CSMac-frames-*.csv')).open() as f:
    rows = list(csv.DictReader(f))
assert len(rows) == 13
assert 0 < int(rows[12]["indexed_draws"]) <= 26, rows[12]
assert int(rows[11]["batches"]) <= 4, rows[11]
assert int(rows[11].get("array_draws", -1)) in (0, 1), rows[11]  # a small array is sent as vertices
assert int(rows[10]["batches"]) <= 4, rows[10]
print('Медіана, мс', median(list(map(float, Path('times').read_text().split()))[2:9]))
assert int(rows[9]['indexed_draws']) == 0, rows[9]
assert int(rows[0]['batches']) == 8, rows[0]
assert int(rows[0].get("direct_attrs", 0)) == 2400, rows[0]
assert int(rows[0].get("indexed_draws", -1)) == 0, rows[0]
assert all(0 < int(r["indexed_draws"]) < 300 for r in rows[1:9]), rows[1]
assert max(int(r["indexed_draws"]) for r in rows[1:9]) <= 26, rows[1]
PY
python3 -I -B "$src/check-gl-counters.py" "$WINEPREFIX"/drive_c/CSMac-frames-*.csv
