# Етап 3. Windows Steam

У звіті `$WORK` позначає тимчасовий каталог відповідного тесту.

## Перевірка інсталятора

13 грудня 2026 року [сторінка Valve](https://store.steampowered.com/about/) вказувала на [SteamSetup.exe](https://cdn.akamai.steamstatic.com/client/installer/SteamSetup.exe). Отримано HTTP 200 та 2 380 800 байтів. SHA-256 закріплено в [sources.lock](../sources.lock). Повторна перевірка після копіювання на C: пройшла.

Команда `osslsigncode verify -CAfile /opt/homebrew/etc/ca-certificates/cert.pem -in $WORK/SteamSetup.exe` спочатку не отримала CRL у sandbox. Із доступом до DigiCert перевірка завершилася кодом 0. Підпис Valve Corp., позначка часу 2024-05-20 21:59:32 UTC в межах строку дії сертифіката. Підпис і CRL — PASS. Використано osslsigncode 2.16 та OpenSSL 4.1.0.

## Середовище

Власник погодив локальний запуск під основним обліковим записом. Wine 11.0 з каталогу `~/wine-work/wine-build-vr9sl8l7/build`. Окремий WINEPREFIX — `~/wine-work/steam-prefix`. Для ініціалізації wineboot -i та запуску інсталятора застосовано `WINEDLLOVERRIDES=mscoree,mshtml=` через попереднє блокування встановлення Mono.

Після створення prefix посилання на Z:, D: та шість особистих папок переміщено за межі prefix. Для особистих папок створено локальні каталоги. Після перевірки через cmd на C: видно SteamSetup.exe. Посилання на особисті папки й корінь macOS відсутні. Wine автоматично відновив D: для змонтованого тому GeForce NOW через Disk Arbitration. Том залишився змонтованим. Обмеження прив’язок не забезпечує ізоляції ОС.

## Діалог інсталятора

Видиме вікно SteamSetup.exe мало розмір 1 × 33 пікселі навіть після активації. Запит штатного закриття не завершив процес. Після SIGTERM для PID інсталятора команда завершилася з кодом 143 та повідомленням про збій wineserver. Інсталяція не завершена.

RED у тестовому prefix smoke.xbgjl2Y3. Зібрано `i686-w64-mingw32-gcc -Wall -Wextra -Werror -Wl,--no-insert-timestamp tests/wine-dialog.c -o $WORK/dialog.exe -lgdi32 -luser32`. Команда `WINEPREFIX=~/wine-work/smoke.xbgjl2Y3/prefix WINEDLLOVERRIDES='mscoree,mshtml=' ~/wine-work/wine-build-vr9sl8l7/build/wine $WORK/dialog.exe` повернула код 1. GetDialogBaseUnits дав 0 × 0, GetTextMetricsA не вдалося отримати розміри тексту. Wine 11.0 у dlls/user32/dialog.c:518 використовує ці одиниці для розрахунку розміру діалогу.

Перевірити гіпотезу про відсутність FreeType. Локальна бібліотека має лише arm64, а Wine зібрано з --without-freetype. Критерії GREEN — ненульові розміри, код 0 та доступний для взаємодії діалог Steam Setup.

## Підготовка FreeType x86_64

Архів FreeType 2.14.3 із SourceForge збігся за SHA-256 з формулою Homebrew. Після локальної збірки додатково перевірено відокремлений підпис через gpgv, отримано VALIDSIG Werner Lemberg. Відбиток, параметри та хеш бібліотеки записано в sources.lock. CMake 4.4.3 і AppleClang 21.0.0. У каталозі $WORK виконано `cmake -S freetype-2.14.3 -B build` з усіма прапорцями freetype.build_flags, `cmake --build build --parallel 4` і `cmake --install build`.

PASS для окремої програми x86_64 з FT_Init_FreeType та FT_Library_Version. Отримано FreeType 2.14.3. Перевірка otool показала залежність від libSystem.B.dylib. Пробний configure Wine із --with-freetype знайшов ft2build.h. Шлях до бібліотеки задано явно через ac_cv_lib_soname_freetype для dlopen. У include/config.h підтверджено абсолютний SONAME_LIBFREETYPE. Попередження gettext і GnuTLS залишилися.

RED у тестах скрипту — TypeError для нового параметра freetype та порожній stderr для тесту прогресу. GREEN — обидва тести FreeType й тест прогресу пройшли, повний набір 31/31. Команда повторної збірки наведена в README. Перевірка діалогів нової збірки очікує виконання.
## Відновлення генерації шрифтів

У wine-build-8xnbuopa чотири цілі fonts/coure.fon і fonts/coue1255.fon–coue1257.fon зупинилися через відсутність LC_RPATH в tools/sfnt2fon/sfnt2fon. RED — `python3 -B -m unittest discover -s tests -p test_wine.py -k font_tool` відтворив помилку dyld на тестовій бібліотеці з іменем @rpath/libfreetype.6.dylib. Після додавання `-Wl,-rpath,@loader_path/../../../freetype/lib` до FREETYPE_LIBS тест пройшов. Повний набір — 32/32. Пробний configure включив прапорець у правило sfnt2fon.

Для чинної збірки в каталозі build виконано `DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer arch -x86_64 make -W tools/sfnt2fon/sfnt2fon.o LDFLAGS=-Wl,-rpath,@loader_path/../../../freetype/lib tools/sfnt2fon/sfnt2fon`. Команда otool -l підтвердила LC_RPATH. Усі чотири цілі шрифтів зібралися з кодом 0.

## Повторний запуск із FreeType

Журнал wine-build-8xnbuopa завершився рядком Wine build complete. Зібрано 50 файлів .fon. GREEN для метрик — `WINEPREFIX=~/wine-work/smoke.xbgjl2Y3/prefix WINEDLLOVERRIDES='mscoree,mshtml=' ~/wine-work/wine-build-8xnbuopa/build/wine $WORK/dialog.exe` повернула 0. Одиниці діалогу 8 × 16, середня ширина символу 7, висота 16.

SHA-256 SteamSetup.exe повторно звірено із sources.lock. Після оновлення prefix перевірено відсутність Z: і посилань на особисті папки. Прив’язка D: збереглася. Команда `WINEPREFIX=~/wine-work/steam-prefix WINEDLLOVERRIDES='mscoree,mshtml=' ~/wine-work/wine-build-8xnbuopa/build/wine 'C:\SteamSetup.exe'` відкрила видиме вікно Wine розміром 497 × 393 замість 1 × 33 за даними CGWindowListCopyWindowInfo.
## Клієнт Steam — BLOCKED

Інсталяція й оновлення завершилися. У bootstrap_log.txt встановлена та доступна версії 1794536281 збігаються. Steam.exe і Steam WebHelper запускаються, вікно входу чорне. У cef_log.txt є помилка запиту GLES 3.0 за підтримки 2.0. Запуск із `-cef-disable-gpu -cef-disable-gpu-compositing` увімкнув SwiftShader за webhelper_gpu.txt. Власник підтвердив чорне вікно також після запуску через `explorer /desktop=Steam,1024x768`.

У console_log.txt з’являється помилка Crypto API 0x00000008 для серверів Steam. Окремий тест у smoke.xbgjl2Y3 через CryptVerifyCertificateSignatureEx перевірив підпис DigiCert Trusted Root G4, але для DigiCert Global Root G3 повернув 0x00000001 і `bcrypt:key_asymmetric_create no encryption support`. OpenSSL перевірив обидва підписи з -check_ss_sig. У цій збірці HAVE_GNUTLS_CIPHER_INIT та SONAME_LIBGNUTLS не визначені. Зв’язок з чорним вікном ще не встановлено.

## Підготовка чистої збірки з GnuTLS

RED — `python3 -B -m unittest discover -s tests -p test_wine.py -k gnutls` виявив, що build не приймав аргумент gnutls (TypeError). GREEN — після додавання параметра й перевірки include/config.h пройшли 3 цільові тести та всі 35 тестів через `python3 -B -m unittest discover -s tests`.

Перевірено підписи й SHA-256 архівів GMP, Nettle, libtasn1 і GnuTLS. Версії, параметри й суми бібліотек записано у sources.lock. Збірка під Rosetta використовувала Xcode та make -j6. Для libtasn1 та GnuTLS вказано lt_cv_sys_max_cmd_len=131072, бо sysctl не повернув ліміт у sandbox. Усі п’ять dylib мають архітектуру x86_64. Тест GnuTLS 3.8.14 завантажив 123 довірені сертифікати.

Пробний configure Wine 11.0 завершився успішно. У include/config.h є HAVE_GNUTLS_CIPHER_INIT 1 та абсолютні шляхи SONAME_LIBGNUTLS і SONAME_LIBFREETYPE. Vulkan і переклади відсутні. Після повної збірки за командою з README потрібно повторити перевірку ECDSA через Wine та перевірити вікно входу Steam.

## Перевірка 14 грудня 2026 року

Збірка wine-build-gbq3fhyj завершилась. У include/config.h підтверджено GnuTLS і FreeType. У тестовому префіксі smoke.xbgjl2Y3 обидва тести CryptVerifyCertificateSignatureEx (ECDSA та RSA) повернули `Signature valid=1 error=0x00000000`. Попередня помилка ECDSA не повторилася.

Steam 1794536281 запущено в наявному steam-prefix із `-cef-disable-gpu -cef-disable-gpu-compositing`. Журнали показали WaitingForCredentials, відповіді PingWebSocketCM і ConnectionCompleted. Відображення форми входу потребує підтвердження користувача.

Власник підтвердив чорне вікно після виправлення ECDSA. WebHelper зафіксував DesktopLoginWindow 700×440 і вимкнене GPU-компонування. Steam завершився через -shutdown з кодом 0. Повторний запуск з тими самими параметрами та додатковим -system-composer потребує візуальної перевірки.

Власник підтвердив чорне вікно з `-system-composer` і з `-opengl` замість нього. В обох випадках лишалися `-cef-disable-gpu -cef-disable-gpu-compositing`. WebHelper використовував CBrowserComposerSystem. Читання через StretchBlt не спрацювало, а PrintWindow не змінив жодної з 6000 контрольних точок у кожному з чотирьох вікон. Обидві перевірки непридатні для оцінки зображення.

Повторення без графічних параметрів з Wine gbq3fhyj у steam-prefix виявило `GL_INVALID_FRAMEBUFFER_OPERATION (0x506) from glClear` у wined3d/context_gl.c:2245. CEF не створив контекст GLES 3.0. WebHelper зафіксував SwiftShader і disabled_software для gpu_compositing. Причинний зв’язок із чорним вікном не доведено. macOS не надала доступу до захоплення вікна. Візуальний результат стандартного запуску не перевірено.

## Виправлення чорного вікна Steam, 14 грудня

Після надання доступу до вікна ScreenCaptureKit підтвердив чорне зображення. Усі 77 000 точок зменшеного вікна мали максимальну складову RGB менше 10. У журналі WebHelper був окремий процес GPU. Передача `-cef-in-process-gpu` самому Steam не додала `--in-process-gpu` до командного рядка WebHelper.

Перевірено [обговорення проблеми](https://github.com/ByMedion/macos-wine-steam/issues/7) і [опис аналогічного рішення](https://github.com/Zonatto-Luiz/cellar). Написано власний [патч](../patches/wine/0001-steam-webhelper.patch) до Wine, без сторонніх бінарників, заміни WebHelper, вимкнення sandbox або перевірок Steam. Підпис тегу wine-11.0 і підпис архіву підтверджено ключем WineHQ із sources.lock. Базовий process.c збігся в обох джерелах. Перша спроба в CreateProcessInternalW залишила вікно чорним. Зміна в init_startup_info вмикається через WINE_CS_STEAM_GPU=1 для steamwebhelper.exe без --type= і без наявного --in-process-gpu.

Для перевірки створено локальні копії wine-dev-11 і steam-dev-11 з оригіналів wine-build-gbq3fhyj та steam-prefix. У копії дерева збірки оновлено процесний модуль із локального клону, а в тестовому префіксі оновлено лише копії DLL Wine для system32 і syswow64. Інкрементальна команда з wine-dev-11/build

```sh
env PATH=/opt/homebrew/opt/bison/bin:/opt/homebrew/opt/mingw-w64/bin:/usr/bin:/bin LC_ALL=C DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer /usr/bin/arch -x86_64 /usr/bin/make -j4 dlls/kernelbase/x86_64-windows/kernelbase.dll dlls/kernelbase/i386-windows/kernelbase.dll
```

- RED — `tests/check_webhelper.py` на останньому запуску в steam-prefix повідомив про відсутність --in-process-gpu. Вікно чорне.
- GREEN — запуск у steam-dev-11 за [README](../README.md) пройшов перевірку. WebHelper отримав параметр один раз, запустив renderer без окремого GPU-процесу. З 77 000 точок 251 темна і 9653 світлі. Власник підтвердив поля входу. Зображення й дані входу не зберігалися.
- RED для автоматизації — `python3 -B -m unittest discover -s tests -k test_patch` дав три помилки відсутнього patch_dir та один провал через відсутність перевірки підпису.
- GREEN — пройшли 4 цільові тести і всі 39 тестів через `python3 -B -m unittest discover -s tests`. Після розпакування підписаного архіву й застосування серії файл process.c побайтово збігся з локальним комітом 623d652 та джерелом інкрементальної збірки.

Повну збірку з патчем, повторний запуск після входу, бібліотеку та гру ще треба перевірити. Попередній префікс залишається окремим. Не переносити файли сесії між префіксами.

## Повторний запуск після входу

Власник підтвердив вхід. У steam-dev-11 клієнт завершився штатно через `steam.exe -shutdown` з кодом 0. Повторний запуск за командою README відкрив головне вікно 1280×800. У журналах є LibraryUIStore, LibraryEventStore і оновлення кешу бібліотеки. WebHelper отримав --in-process-gpu без окремого GPU-процесу. Етап 3 пройдено для локальної інкрементальної збірки. Перед переходом до етапу 4 у стандартній бібліотеці не було appmanifest_10.acf.
