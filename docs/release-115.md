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
