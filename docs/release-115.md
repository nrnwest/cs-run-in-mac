# CS Mac 1.1.5 для Apple Silicon

Версія 1.1.5, номер 15. Wine 11.0 та DXMT v0.81. Підпис ad hoc, без нотаризації.

## Іконка Steam

У 1.1.4 macOS реєструвала і steam.exe, і steamwebhelper.exe як Foreground. Обидва процеси отримували іконки в Dock. [Патч 0026](../patches/wine/cs2/0026-steam-dock.patch) визначає назву виконуваного файлу без урахування регістру. Лише для steamwebhelper.exe драйвер вікон Wine обирає режим Accessory. Допоміжний процес продовжує обслуговувати вікна Steam. Іконки окремих ігор і лаунчера CS Mac не змінено.

Для оновлення повністю закрийте Steam і лаунчер. Замініть застосунок і відкрийте його знову. Збережіть наявний префікс.

## Перевірка

Запустіть `./install.sh --verify`, `python3 -B -m unittest discover -s tests` та `xcrun swift test --package-path launcher`. Тест test_dock.py застосовує патчі драйвера до вихідного архіву Wine і перевіряє вибір режиму та збереження виклику активації. Для перевірки в macOS порівняйте PID процесів Steam з `lsappinfo list` після завантаження інтерфейсу. Очікується один Foreground серед процесів Steam. Перевірте фокус, згортання, відновлення вікна й завершення клієнта.

## Відтворення

Використайте тег v1.1.5. Перед [чистими збірками й порівнянням](release-111.md#відтворення) виберіть [компілятор Metal](release-114.md#компілятор-metal). Залежності, інструменти LLVM та засоби перевірки підписів можна збирати паралельно в окремих каталогах. Для Wine використано x86_64 через Rosetta, модулі Windows для i386 і x86_64, параметри `--enable-archs=i386,x86_64 --without-x --with-freetype --disable-tests --prefix=/usr/local` та `-O2 -g0`. Для DXMT використано режим release, для застосунку arm64.

[Джерела, ліцензії, параметри та SHA-256](../sources.lock) · [Патчі Wine](../patches/wine/series) · [Продовження серії](../patches/wine/cs2/series) · [Патчі DXMT](../patches/dxmt/series) · [Збірка](../scripts/wine.py) · [Пакування](../scripts/release.py)

Середовище збірки на цьому Mac — macOS 27.2.1, Xcode 27.3 (27C47), SDK macOS 27.3, Apple Clang 21.0.0, Apple Metal 32023.928, MinGW GCC 16.2.0 та Python 3.9.6. Перевірка джерел, 138 тестів Python і 30 тестів Swift пройшли. Ігри й VAC у цьому релізі не перевіряли.

## Результати двох збірок

[Коміт](https://github.com/nrnwest/cs-run-in-mac/commit/ee0e6881d84acdffac6412caa80cfa8ce1da49f2) · [Реліз](https://github.com/nrnwest/cs-run-in-mac/releases/tag/v1.1.5) · [Маніфест](https://github.com/nrnwest/cs-run-in-mac/releases/download/v1.1.5/manifest.json) · [SBOM](https://github.com/nrnwest/cs-run-in-mac/releases/download/v1.1.5/sbom.cdx.json) · [SHA256SUMS](https://github.com/nrnwest/cs-run-in-mac/releases/download/v1.1.5/SHA256SUMS)

Збірки A і B виконано в окремих чистих каталогах одного Mac. До пакування обидва winemac.so мали SHA-256 `610f1202ca732087e1390ea1463f14031fc1dcf4813d2d685ab65ce0cfcbaec3`. З 1674 пар файлів Wine у 1475 відрізняються шляхи, у 130 з них також час COFF. Після нормалізації часу, контрольної суми PE та шляхів інших розбіжностей не виявлено. Для DXMT відрізнявся лише winemetal.dll через шлях і контрольну суму PE.

Архіви вихідного коду ідентичні. У підписаних застосунках відрізняються 1551 з 1824 файлів. Обидва образи перевірено через hdiutil, змонтовано лише для читання та звірено з маніфестами й підписами. Бітової відтворюваності DMG не досягнуто.

| DMG | SHA-256 |
|---|---|
| A, опублікований | `e20909a1a4cee626f1f210efd904957f9b7762a165c47c1909cc3131c937b21e` |
| B, контрольний | `c8251036419031d5b6b0f6f154ebc9a37e2abd679692cc78db6d7d405362042d` |

Усі сім файлів із GitHub збіглися побайтово з локальними копіями A. Завантажений DMG пройшов hdiutil verify.
