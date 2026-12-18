#!/bin/sh
set -eu

fail() {
    printf '%s\n' "$1" >&2
    exit 1
}

if [ "$(id -u)" = 0 ] || [ -n "${SUDO_USER:-}" ]; then
    fail 'Запустіть інсталятор без sudo.'
fi
case $# in
    0) wine="$HOME/wine-work/wine-dev-11-r2/build/wine"
       prefix="$HOME/wine-work/steam-dev-11" ;;
    2) wine=$1
       prefix=$2 ;;
    3) [ "$3" = "--unified" ] || fail 'Невідомий режим запуску.'
       wine=$1
       prefix=$2 ;;
    *) fail 'Вкажіть обидва абсолютні шляхи до wine та префікса або запустіть без аргументів.' ;;
esac
case "$wine" in /*) ;; *) fail 'Потрібен абсолютний шлях до wine.' ;; esac
case "$prefix" in /*) ;; *) fail 'Потрібен абсолютний шлях до префікса.' ;; esac
[ -f "$wine" ] && [ -x "$wine" ] || fail "Не знайдено виконуваний файл $wine"
[ -f "$prefix/drive_c/Program Files (x86)/Steam/steam.exe" ] || fail "Не знайдено Windows Steam у $prefix"

app="$HOME/Applications/Steam Wine.app"
shortcut="$HOME/Desktop/Steam Wine.app"
for path in "$app" "$shortcut"; do
    if [ -e "$path" ] || [ -L "$path" ]; then
        fail "Шлях уже зайнятий: $path"
    fi
done
[ -d "$HOME/Desktop" ] || fail 'Не знайдено робочий стіл.'
mkdir -p "$HOME/Applications"
stage=$(mktemp -d "$HOME/Applications/.steam-wine.XXXXXXXX")
sh "$(dirname "$0")/build-steam-app.sh" "$stage/Steam Wine.app" "$@"
mv -n "$stage/Steam Wine.app" "$app"
rmdir "$stage"
ln -s "$app" "$shortcut"
printf 'Встановлено %s\nЯрлик %s\n' "$app" "$shortcut"
