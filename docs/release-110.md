# CS Mac 1.1.0 для Apple Silicon

Один запуск Windows Steam підтримує CS 1.6 і Condition Zero через 32-бітний OpenGL та CS2 через 64-бітний DXMT. Ліміт 120 FPS діє тільки для cs2.exe. Застосунок не змінює відеоналаштування гри. [Заміри прототипу](steam-unified.md) та [навантаження CS2](cs2-power.md) стосуються локальних карт на M4 Pro.

## Джерела й збирання

Використано macOS 27.2.1, Xcode 27.3, SDK 27.3, Metal Toolchain 27.3, Rosetta 2, Homebrew Clang 23.1.6 і MinGW GCC 16.2.0. Застосунок і перевірка підпису працюють на arm64. Wine 11.0 працює на x86_64 з модулями i386 та x86_64 Windows. Для збирання потрібні інструменти з README і встановлений компонент Metal Toolchain.

[Фіксація джерел](../sources.lock) містить SHA-256, походження і ліцензії. Порядок патчів визначають [Wine](../patches/wine/series), [драйвер macOS](../patches/wine/cs2/series) та [DXMT](../patches/dxmt/series). Перевірка підписаних архівів виконується через gpgv. У тегу DXMT v0.81 немає підпису. Архіви DXMT, заголовків DirectX, LLVM 15.0.7, Meson 1.10.0 і Ninja 1.12.1 отримано через git archive з указаних комітів. Для LLVM включено cmake, llvm і third-party. Перевірено коміти архівів і SHA-256. Перевірка хешу не замінює підпис.

[Параметри Wine](../scripts/wine.py), [LLVM та Ninja](../scripts/cs2/build-tools.sh), [кроскомпіляція](../scripts/cs2/win64.ini), [DXMT і пакування](../scripts/release.py), [перевірка Steam](../scripts/build-verifier.sh). Під час підготовки релізу етапи Wine та LLVM виконувалися паралельно в окремих каталогах. Для OpenSSL і osslsigncode використано локальні копії вихідних архівів із перевіркою SHA-256. Команди нижче запускають етапи послідовно з чистого клону на тегу v1.1.0 без sudo.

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

Перегляньте розбіжності до пакування. Код 1 означає, що файли різні. На одному Mac у двох чистих каталогах порівняно 1674 пари артефактів Wine. У 1475 парах PE відрізняються час COFF і шляхи. Після нормалізації часу, контрольної суми PE та шляхів інших розбіжностей у цих парах не виявлено. Бітову відтворюваність не заявляємо.

```sh
for run in "$WORK/A" "$WORK/B"; do
    python3 -B scripts/release.py package "$run" || exit 1
    python3 -B scripts/release.py image "$run"/package-* || exit 1
    (cd "$run"/package-*/dist && shasum -a 256 -c SHA256SUMS) || exit 1
done
```

Порівняйте поле files у manifest.json з опублікованим маніфестом і SHA-256 образів. Підпис ad hoc, без Developer ID й нотаризації. DMG не містить клієнта Steam, ігор чи даних гравця. Інсталятор Valve перевіряється за SHA-256 та Authenticode.

## Регресії та обмеження

- RED. Перевірка джерел пропускала архіви DXMT. У пакуванні бракувало об’єднаної серії Wine, графічних модулів і записів SBOM. Інсталятор не приймав --unified. Тести версії повертали 1.0.8.
- RED. У тестовому префіксі 1.0.8 залишалися три старі DLL і бракувало winemetal.dll. Тест Swift спочатку не знаходив updateGraphics. Окремий тест із посиланням на файл syswow64 зафіксував його перезапис підставним Wine.
- GREEN. Пройдено 107 тестів Python і 17 Swift. Лаунчер перевіряє всі чотири DLL перед оновленням, відхиляє символічні посилання і викликає wineboot -u лише за розбіжності. У тестовому префіксі перевірено відновлення чотирьох модулів system32. Повторний запуск із тотожними файлами пропускає оновлення.
- Для виходу з CS 1.6 і Condition Zero використовуйте меню гри або команду quit. У локальних перевірках quit давав код 0. Закриття вікна через WM_CLOSE після завершення карти давало код -1073740791. У журналі Steam зафіксовано помилку CFileWriterThread. Причину не встановлено.
- Звук і ручне керування в цій версії не підтверджено. Онлайн та VAC не перевіряли.

## Перевірка опублікованого пакета

[Реліз v1.1.0](https://github.com/nrnwest/cs-run-in-mac/releases/tag/v1.1.0) з коміту `47887fb281604a2e060e8f55e163bc525b1c2854`. Обидва DMG пройшли hdiutil verify. Застосунки змонтовано лише для читання, звірено файли за маніфестами і перевірено підписи codesign. SHA-256 усіх семи файлів на GitHub збіглися з локальними.

| Збірка | SHA-256 образу |
|---|---|
| A, опублікована | `1950e3d81523f45e5f2c565671040333eee1cee82cdc1612fee932285f3be964` |
| B, контрольна | `ea2e8ef67c536d41f8fcedecbecdf51d398ab6edb1cfb040142f436ea3b4ece0` |

До пакування winemetal.so збігся побайтово. Чотири DLL DXMT і їхні імпортні бібліотеки відрізнялися. У підписаних застосунках із 1824 файлів різні 1550. У 1538 парах відмінності зникають після нормалізації часу COFF і контрольної суми PE. Решта охоплює чотири DLL DXMT, п’ять бібліотек, CSMac, runtime.json та CodeResources. Архіви джерел однакові. Підписаний пакет побайтово не відтворено.

У пакеті A тест d3d11-present.c відобразив 60 із 60 кадрів на рівні 11_0. Тест test-gl-batch.sh для i386 підтвердив правильний колір без помилок OpenGL. Медіана часу 260 тисяч викликів із групуванням становила 19,35 мс, без нього 111,35 мс. Це синтетичний тест.

Побайтове порівняння i386 із 1.0.8 та окремим повтором make install-lib не пройшло. У кожному випадку 796 із 813 файлів відрізнялися лише часом COFF та контрольною сумою. Підписаний opengl32.so ідентичний версії 1.0.8. На копії одного результату make install-lib до та після stage_graphics тест check-unified.py підтвердив побайтовий збіг i386 і OpenGL. Для локального оновлення без автозапуску Steam перевірено wineboot -i -u на копіях обох профілів.
