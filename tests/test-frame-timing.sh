#!/bin/sh
set -eu
wine=$1
case "$wine" in /*) ;; *) exit 2 ;; esac
[ -x "$wine" ] && [ "$(id -u)" != 0 ] || exit 2
src=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
echo "$work"
export WINEPREFIX="$work/prefix" WINEDEBUG=-all WINEDLLOVERRIDES='mscoree,mshtml,gameoverlayrenderer='
cd "$work"
i686-w64-mingw32-gcc -Wall -Werror -O2 "$src/gl-batch.c" -DTEST_FRAMES -lopengl32 -lgdi32 -o hl.exe
WINE_CS_FRAMES=0 "$wine" "$work/hl.exe" >/dev/null
test -z "$(find "$WINEPREFIX/drive_c" -name 'CSMac-frames-*.csv')"
WINE_CS_FRAMES=1 WINE_CS_GL_BATCH=1 "$wine" "$work/hl.exe" >/dev/null
python3 -I -B - <<'PY'
from pathlib import Path
import csv
files = list(Path('prefix/drive_c').glob('CSMac-frames-*.csv'))
assert len(files) == 1, 'Немає єдиного журналу кадрів'
with files[0].open() as stream:
    rows = list(csv.DictReader(stream))
assert len(rows) == 4, len(rows)
for row in rows:
    assert int(row['frame_us']) >= int(row['swap_us']) + int(row['sync_us'])
    assert int(row['frame_us']) >= 20000
    assert int(row['calls']) >= 260000
    assert int(row['batches']) == 10000
    assert int(row['batch_enabled']) == 1
print('OK', len(rows))
PY
