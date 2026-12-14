#!/bin/sh
set -eu

export PATH=/opt/homebrew/opt/mingw-w64/bin:/usr/bin:/bin
fixture="$(cd "$(dirname "$0")" && pwd)/wine-smoke.c"
compile() {
    "$1-w64-mingw32-gcc" -std=c11 -O2 -Wall -Wextra -Werror \
        -Wl,--no-insert-timestamp "$fixture" -o "$2" -lopengl32 -lgdi32 -luser32
    file "$2"
    shasum -a 256 "$2"
}

if [ "${1:-}" = --compile-only ]; then
    work=$(mktemp -d)
else
    user=$(id -un)
    if [ "$(id -u)" = 0 ] || [ "$(id -u)" != "$(id -ru)" ] || [ "${SUDO_USER+x}" = x ]; then
        echo 'Запустіть тест без sudo та підвищення привілеїв.' >&2
        exit 1
    fi
    if [ "$(stat -f %Su /dev/console)" != "$user" ]; then
        echo "Для перевірки вікон увійдіть у графічний сеанс $user." >&2
        exit 1
    fi
    cd "${1:?Вкажіть каталог build}"
    work=$(mktemp -d "${TMPDIR:-/tmp}/smoke.XXXXXXXX")
fi
echo "$work"
compile i686 "$work/test32.exe"
compile x86_64 "$work/test64.exe"
if [ "${1:-}" = --compile-only ]; then
    exit 0
fi

./wine --version
file loader/wine server/wineserver
otool -L loader/wine server/wineserver
codesign -dv loader/wine 2>&1 || echo 'Перевірте статус підпису loader/wine.'
find . -type f \( -name ntdll.dll -o -name winemac.so -o -name winemac.drv \) -exec file {} +
export WINEPREFIX="$work/prefix"
for bits in 64 32; do
    echo "Тест $bits біт. Клацніть синє вікно. Коли воно стане зеленим, натисніть Enter."
    ./wine "$work/test$bits.exe" || {
        status=$?
        echo "FAIL $bits, код $status" >&2
        exit "$status"
    }
    echo "PASS $bits"
done
