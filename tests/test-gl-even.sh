#!/bin/sh
# Перевіряє показ кадрів з окремого потоку (WINE_CS_GL_EVEN=1). Використання: test-gl-even.sh /шлях/до/bin/wine
set -eu
wine=$1
case "$wine" in /*) ;; *) exit 2 ;; esac
[ -x "$wine" ] && [ "$(id -u)" != 0 ] || exit 2
src=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
export WINEPREFIX="$work/prefix" WINEDEBUG=-all WINEDLLOVERRIDES='mscoree,mshtml,gameoverlayrenderer='
trap '"$(dirname "$wine")/wineserver" -k 2>/dev/null || :; rm -rf "$work"' EXIT
export WINE_CS_FRAMES=1 WINE_CS_GL_BATCH=1 WINE_CS_GL_STREAM=1 WINE_CS_GL_INDEXED=1 WINE_CS_GL_STATE=1
cd "$work"
i686-w64-mingw32-gcc -Wall -Werror -O2 "$src/gl-even.c" -lopengl32 -lgdi32 -lwinmm -o hl.exe
"$wine" cmd /c exit >/dev/null 2>&1
for even in 0 1; do
    WINE_CS_GL_EVEN=$even "$wine" "$work/hl.exe" 1200 > "$even.txt"      # код помилки зупиняє тест
    mkdir "$even"
    mv "$WINEPREFIX"/drive_c/CSMac-frames-*.csv "$even/"
done
python3 -I -B - <<'PY'
from pathlib import Path
import csv
rate = {}
for even in '01':
    words = Path(even + '.txt').read_text().split()
    hz, pace, rate[even] = int(words[1]), float(words[3]), float(words[5])
    file, = Path(even).glob('*.csv')
    with file.open() as stream:
        rows = list(csv.DictReader(stream))[200:]
    assert len(rows) > 900, len(rows)
    waits = sorted(int(row['turn_wait_us']) / 1000 for row in rows)
    phases = [int(row['turn_phase_us']) / 1000 for row in rows]
    middle, longest = waits[len(waits) // 2], waits[-1]
    print(f'EVEN={even}: {rate[even]:.2f} FPS, показ чекав: медіана {middle:.2f} мс, найдовше {longest:.2f} мс')
    if even == '0':
        assert not any(waits) and not any(phases), 'Без змінної показ не має змінюватися'
        continue
    assert 1 < middle < 3, 'Кадри не чекають на свою чергу'
    known = [x for x in phases if x]
    assert len(known) > .95 * len(phases), 'Час оновлення екрана невідомий'
    period = 1000 / hz
    danger = sum(x > period - 1 or x < .5 for x in known)
    print(f'Екран {hz} Гц, кадрів у небезпечний момент {danger} з {len(known)}')
    assert danger <= len(known) // 200, 'Кадри потрапляють у небезпечний момент'
assert rate['1'] > .998 * rate['0'], 'Гра сповільнилася'
print('GREEN')
PY
