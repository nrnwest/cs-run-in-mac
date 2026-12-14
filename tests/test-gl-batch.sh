#!/bin/sh
set -eu
wine=$1
case "$wine" in /*) ;; *) exit 2 ;; esac
[ -x "$wine" ] && [ "$(id -u)" != 0 ] || exit 2
src=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
export WINEPREFIX="$work/prefix" WINEDEBUG=-all WINEDLLOVERRIDES='mscoree,mshtml='
echo "$work"
cd "$work"
i686-w64-mingw32-gcc -Wall -Werror -O2 "$src/gl-batch.c" -lopengl32 -lgdi32 -o hl.exe
for mode in 0 1; do
    WINE_CS_GL_BATCH=$mode "$wine" "$work/hl.exe" > "run$mode"
    cat "run$mode"
done
python3 -I -B - <<'PY'
from pathlib import Path
from statistics import median


def measure(mode):
    rows = Path('run' + mode).read_text().splitlines()[1:]
    if len(rows) != 4 or any('red=255 err=0' not in row for row in rows):
        raise SystemExit('Помилка відтворення OpenGL')
    return median(float(row.split()[2]) for row in rows[1:])


before, after = measure('0'), measure('1')
print(f'Медіана без оптимізації {before} мс, з оптимізацією {after} мс')
if after >= 0.8 * before:
    raise SystemExit('Час викликів не зменшився на 20%')
PY
