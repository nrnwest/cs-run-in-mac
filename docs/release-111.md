# CS Mac 1.1.1 для Apple Silicon

У DXMT v0.81 функції виведення статистики завершують роботу одразу, якщо збірка не визначає `DXMT_DEBUG`. Проте D3D11 обчислював аргументи викликів, зокрема чотири форматовані рядки на кадр без масштабування. [Патч 0002](../patches/dxmt/0002-skip-release-hud.patch) прибирає цю роботу в релізній збірці. Заголовок HUD та діагностичний режим DXMT збережено. Ліміт CS2 залишається 120 FPS. Зміни не стосуються 32-бітного OpenGL.

Ми не вимірювали приріст FPS у матчі й не встановили причину найтриваліших пауз. VAC не перевіряли. Підпис ad hoc, без Developer ID і нотаризації.

## Відтворення

Використано macOS 27.2.1, Xcode 27.3 (27C47), SDK macOS 27.3, Homebrew Clang 23.1.6, MinGW GCC 16.2.0, Python 3.9.6. Лаунчер і перевірка підпису працюють на arm64. Wine 11.0 працює через Rosetta на x86_64 з модулями i386 та x86_64 Windows. DXMT зібрано з `--buildtype release` і типовим `dxmt_debug=false`.

[Джерела, ліцензії та SHA-256](../sources.lock) · [Wine](../patches/wine/series) · [драйвер macOS](../patches/wine/cs2/series) · [DXMT](../patches/dxmt/series) · [прапорці Wine](../scripts/wine.py) · [LLVM і Ninja](../scripts/cs2/build-tools.sh) · [кроскомпіляція](../scripts/cs2/win64.ini) · [пакування](../scripts/release.py)

Виконайте у чистому клоні на тегу v1.1.1. Потрібні інструменти з README та компонент Metal Toolchain у Xcode. Під час підготовки першої збірки незалежні етапи Wine, LLVM і перевірки підпису виконано паралельно. Для обох збірок архіви OpenSSL і osslsigncode взято локально з перевіркою SHA-256. Без цих архівів скрипт завантажить їх самостійно.

```sh
export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
WORK=$(mktemp -d "$HOME/cs-release.XXXXXXXX")
./install.sh --verify
python3 -B -m unittest discover -s tests
xcrun swift test --package-path launcher --scratch-path "$WORK/swift"
mkdir "$WORK/A" "$WORK/B"
python3 -B scripts/release.py build "$WORK/A"
python3 -B scripts/release.py build "$WORK/B"
python3 -B scripts/compare.py "$WORK"/A/wine-build-* "$WORK"/B/wine-build-*
diff -rq "$WORK/A/graphics/stage" "$WORK/B/graphics/stage"
```

Перегляньте розбіжності до пакування. Код 1 означає, що файли різні. Після пакування порівняйте поле `files` у маніфестах та SHA-256 образів.

```sh
for run in "$WORK/A" "$WORK/B"; do
    python3 -B scripts/release.py package "$run" || exit 1
    python3 -B scripts/release.py image "$run"/package-* || exit 1
    (cd "$run"/package-*/dist && shasum -a 256 -c SHA256SUMS) || exit 1
done
```

## Перевірки

Тест `test_dxmt_hud.py` застосовує перевірену серію патчів до архіву DXMT та перевіряє обидва режими препроцесора. До патча тіло функції містило форматування у релізі. Після патча воно порожнє, діагностична збірка зберігає виведення. Усі 122 тести Python і 17 тестів Swift пройшли.

У кожній із двох готових d3d11.dll немає чотирьох базових шаблонів форматування, присутніх у версії 1.1.0. Для пакета A тест `tests/d3d11-present.c` із прапорцями `-Wall -Werror -O2 -ld3d11 -ldxguid` показав 60 із 60 кадрів на рівні 11_0. Тест `tests/test-gl-batch.sh` підтвердив правильний колір без помилок OpenGL. Використано окремі тимчасові профілі. Ігри не запускали.

## Порівняння збірок

На одному Mac у двох чистих каталогах порівняно 1674 пари файлів Wine. У 1475 парах PE виявлено різні час COFF і шляхи. Після нормалізації часу, контрольної суми PE та шляхів інших розбіжностей у цих парах немає. До пакування winemetal.so збігся побайтово. Чотири DLL DXMT і їхні імпортні бібліотеки відрізняються.

У підписаних застосунках із 1824 пар файлів відрізняється 1551. У 1538 парах розбіжності зникають після нормалізації часу COFF і контрольної суми PE. Решта охоплює CSMac, osslsigncode, runtime.json, CodeResources, п’ять бібліотек і чотири DLL DXMT. Архіви джерел однакові. Обидва образи перевірено через hdiutil, codesign і маніфест після монтування лише для читання. Бітової відтворюваності DMG не досягнуто.

| DMG | SHA-256 |
|---|---|
| [A, опубліковано](https://github.com/nrnwest/cs-run-in-mac/releases/tag/v1.1.1) | `80b1054d67379ce15fc0cbe214e3aa62df0f4df717d10f4bdd0eb632ce877b8a` |
| B | `ae03c3015a5c9acd327c97f53221b302f6a17ac5888cee7314abbd45032ed06a` |
