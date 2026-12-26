#!/bin/sh
# The same pictures with the drawing optimizations off, on, and on with the second thread.
set -eu
wine=$1
case "$wine" in /*) ;; *) exit 2 ;; esac
[ -x "$wine" ] && [ "$(id -u)" != 0 ] || exit 2
src=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap '"$(dirname "$wine")/wineserver" -k 2>/dev/null || true; rm -rf "$work"' EXIT
export WINEPREFIX="$work/prefix" WINEDEBUG=-all WINEDLLOVERRIDES='mscoree,mshtml,gameoverlayrenderer='
cd "$work"
i686-w64-mingw32-gcc -Wall -Werror -O2 "$src/gl-state.c" -lopengl32 -lgdi32 -o hl.exe
for mode in off on thread; do
    [ "$mode" = off ] && on=0 || on=1
    [ "$mode" = thread ] && second=1 || second=0
    WINE_CS_GL_BATCH=$on WINE_CS_GL_STREAM=$on WINE_CS_GL_INDEXED=$on WINE_CS_GL_STATE=$on WINE_CS_GL_THREAD=$second \
        perl -e "alarm 40; exec @ARGV" "$wine" "$work/hl.exe" > "$mode.txt" || echo "$mode: exit $?" >> "$mode.txt"
    mv "$WINEPREFIX/drive_c/state.rgba" "$mode.rgba"
done
python3 -I -B - <<'PY'
from pathlib import Path

size = 32*32*4
expected = [(0, 255, 0), (0, 255, 255), (255, 0, 0), (64, 0, 191), (64, 0, 191), (0, 255, 0), (255, 0, 0), (0, 255, 0), (255, 0, 0)]
data = {mode: Path(mode + '.rgba').read_bytes() for mode in ('off', 'on', 'thread')}
wrong = []
for mode, pictures in data.items():
    if len(pictures) != len(expected)*size:
        wrong.append(f'{mode}: {len(pictures)//size} of {len(expected)} scenes, {Path(mode + ".txt").read_text().splitlines()[-1:]}')
    for i, color in enumerate(expected[:len(pictures)//size]):
        pixel = tuple(pictures[i*size + 4*528:][:3])
        if any(abs(a-b) > 2 for a, b in zip(pixel, color)) or pictures[i*size:][:size] != data['off'][i*size:][:size]:
            wrong.append(f'{mode}: scene {i} is {pixel}, expected {color}')
if wrong:
    raise SystemExit('RED\n' + '\n'.join(wrong))
print('GREEN: the same', len(expected), 'pictures in the three modes')
PY
