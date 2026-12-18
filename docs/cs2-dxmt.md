# Перевірка CS2 на Apple Silicon

17 грудня 2026 року. База 42d28a3, CS Mac 1.0.8, Wine 11.0 WoW64, macOS 27.2.1, Rosetta x86_64. Перевірка джерел і 94 тести пройшли. Обидва ярлики мають чинні локальні підписи. Експеримент використовує приватні копії Wine та prefix у `~/wine-work/cs2-lab`. Не публікуйте вміст цього каталогу. Копія містить локальні дані Steam. Wine автоматично підключив змонтовані томи CS Mac як D: та E:. Z: відсутній. Prefix не ізолює домашній каталог.

## RED

Запустити Steam на тестовій копії з `-applaunch 730 -windowed -w 1024 -h 768`. О 20:45:39 Steam створив процес x64. Діалог CRenderDeviceMgrDx11::Init повідомив про збій створення пристрою DirectX 11. О 20:46:13 Steam записав код виходу 1.

Окремий тест не потребує Steam. Використовуйте копію prefix з диском C:.

```sh
lab="$HOME/wine-work/cs2-lab"
x86_64-w64-mingw32-gcc -Wall -Werror tests/d3d11-device.c -ld3d11 -o "$lab/prefix/drive_c/device.exe"
WINEPREFIX="$lab/prefix" WINEDEBUG=+d3d "$lab/wine/bin/wine" 'C:\device.exe'
```

Отримано `hr=0x80004005 level=0x0000`. У журналі wined3d_select_feature_level відхилив запитаний рівень із поточним графічним модулем. Для GREEN потрібні `hr=0x00000000 level=0xb000` і код 0. Окремо перевірити меню та локальну карту CS2.

## Вибір графічного модуля

[DXMT v0.81](https://github.com/3Shain/dxmt/tree/v0.81) реалізує D3D11 через Metal. [DXVK](https://github.com/doitsujin/dxvk/wiki/Driver-support) потребує Vulkan і низки розширень. [MoltenVK](https://github.com/KhronosGroup/MoltenVK) реалізує підмножину Vulkan через Metal. У win32u.so 1.0.8 є діагностика `Wine was built without Vulkan support.` Для цього варіанта потрібна нова збірка Wine із Vulkan і перевірка розширень. Порівняння FPS між модулями відсутнє.

## Контроль 32-бітних ігор

Порівняння дерев i386-windows (813 файлів) через diff -rq та opengl32.so через cmp не виявило відмінностей. Для обох ігор запустити Steam з WINE_CS_FRAMES=1 і параметрами OpenGL звичайного ярлика. Використати послідовно `-applaunch 10 -windowed -w 1024 -h 768 +map de_dust2` та `-applaunch 80 -windowed -w 1024 -h 768 +map de_dust2_cz`. Дочекатися карти, вийти командою quit з консолі кожної гри. Перевірити через `python3 -B tests/check-goldsrc.py "$HOME/wine-work/cs2-lab/prefix"`.

Перший запуск обох карт дав активні кадри OpenGL. Після WM_CLOSE обидва процеси повернули -1073740791. Перевірка штатного виходу RED. Паралельно компілювався LLVM, тому FPS цього запуску не слід використовувати для оцінки регресій. VAC не перевіряли.

## Експериментальна збірка

Зібрано з Git-дерев за commit у секції cs2 у sources.lock. Локальний toolchain включав macOS SDK 27.2 для LLVM, Xcode 27.3 (27C47), Metal 32023.928, Clang 23.1.6 для MinGW, MinGW-w64 14.0.0, GCC 16.2.0, CMake 4.4.3, Python 3.9.6. Ninja 1.12.1 зібрано із джерел. Meson 1.10.0 запущено з вихідного дерева. DXMT v0.81 має ліцензію LGPL-2.1-or-later. NVAPI, NVNGX та D3D12 вимкнено.

Драйвер Wine 11.0 експортував тільки дві таблиці викликів Wine. Функції для старого способу отримання Metal view відсутні. Формат macdrv_win_data у Wine 11.0 також відрізняється. Патч 0022 надає дві функції для створення та звільнення client surface. Патч DXMT викликає їх без доступу до внутрішніх полів Wine. Обидві зміни потрібні разом. Серія 0001–0021 для звичайної збірки залишилася без змін.

Параметри експерименту для окремого каталогу. Змінна repo вказує на корінь проєкту. Каталог build містить інкрементальну збірку Wine 11.0, де зібрано winemac.so з додатковим патчем 0022 після серії 0001–0021. Каталог dxmt містить v0.81 із підмодулем include/native/directx та патчем 0001 з patches/dxmt. Перевірте SHA-256 патчів і порядок за sources.lock перед застосуванням. Для тесту використано локальну копію попереднього дерева збірки Wine. Чисту релізну збірку ще не перевіряли.

```sh
cmake -B ninja-build -S ninja -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DBUILD_TESTING=OFF -DCMAKE_BUILD_TYPE=Release
cmake --build ninja-build -j4
cmake -B llvm-build -S llvm-project/llvm -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_INSTALL_PREFIX="$PWD/llvm15" -DCMAKE_OSX_ARCHITECTURES=x86_64 -DLLVM_HOST_TRIPLE=x86_64-apple-darwin -DLLVM_ENABLE_ASSERTIONS=On -DLLVM_ENABLE_ZSTD=Off -DLLVM_ENABLE_ZLIB=Off -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS="-D_LIBCPP_KEEP_TRANSITIVE_INCLUDES_LLVM23" -DLLVM_TARGETS_TO_BUILD="" -DLLVM_BUILD_TOOLS=Off -DLLVM_INCLUDE_BENCHMARKS=Off -DLLVM_INCLUDE_TESTS=Off -DLLVM_VERSION_PRINTER_SHOW_HOST_TARGET_INFO=Off
cmake --build llvm-build -j8
cmake --install llvm-build
export PATH="$PWD/ninja-build:$PATH"
export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
export TOOLCHAINS=com.apple.dt.toolchain.Metal.32023.925.10
python3 meson/meson.py setup dx64 dxmt --cross-file "$repo/scripts/cs2/win64.ini" \
    -Dnative_llvm_path="$PWD/llvm15" -Dwine_build_path="$PWD/build" \
    -Dcpp_link_args="['-pthread']" --buildtype release --prefix "$PWD/stage"
ninja -C dx64 -j6
python3 meson/meson.py install --no-rebuild -C dx64
```

У приватну копію runtime перенесено лише чотири DLL x86_64 (d3d11, d3d10core, dxgi, winemetal) та winemac.so і winemetal.so. Для обох .so застосовано локальний підпис codesign -s -. DLL також скопійовано до windows/system32 тестового prefix. Основний prefix і syswow64 не змінювали. Для окремого тесту з чистим prefix без Steam Wine створив типовий Z:. У копії зі Steam його немає.

## Результати

- Тест `sh tests/check-dxmt-driver.sh /шлях/до/winemac.so` спершу не знайшов macdrv_dxmt_create_view. Зі зміною обидва експорти доступні.
- D3D11CreateDevice повернув 0 та 0xb000 на DXMT. Перевірка Present отримала 0 кадрів і 0x80004005 на базовій збірці, потім 60 успішних Present на DXMT у двох prefix. Команда компіляції — `x86_64-w64-mingw32-gcc -Wall -Werror tests/d3d11-present.c -ld3d11 -ldxguid -o present.exe`. Запускати так само, як device.exe.
- Steam запустив CS2 з `-windowed -w 1280 -h 720 -condebug`. О 20:53:33 рушій знайшов Apple M4 Pro та створив DX11 swap chain. О 20:53:39 зафіксовано стан MAINMENU. О 20:55:05 Steam отримав код 0. Журнал містить затримки QueuePresentAndWait, повідомлення про резервний кеш Metal і помилки виділення пам’яті під час старту. Зв’язок із продуктивністю не встановлено.
- Тест параметрів ярлика спершу отримав local.cs16.steam-wine замість local.cs2.steam-wine. Після додавання --cs2 перевірив окремий prefix, AppID 730, розмір вікна й вимкнений журнал кадрів. Перевірка серій патчів спочатку виявила відсутню секцію cs2, потім підтвердила обидва хеші. Усі 96 тестів пройшли.
- Повторний запуск із бібліотеки Steam завершився о 20:56:36 з кодом 0. Процес тестового Steam пізніше завершився з кодом 137. Причина невідома. Під час запуску з ярлика о 20:57:32 Steam передав -windowed -w 1280 -h 720. Через 12 секунд процес повернув код 1. Нового дампа не знайдено. Повторний запуск з бібліотеки без додаткових параметрів зареєстровано о 20:57:47. Для діагностики потрібно повторити запуск із журналом. Причину виходу 1 не встановлено.
- Обидва запуски `sh tests/test-gl-geometry.sh /шлях/до/bin/wine` пройшли. Зображення control.rgba збіглися побайтово між 1.0.8 та DXMT. Медіани одного синтетичного запуску склали 2,790 і 4,448 мс відповідно. Цих вимірів недостатньо для висновку про продуктивність гри. Усі 813 файлів i386-windows і opengl32.so залишилися побайтово однаковими.
- Локальні ярлики Steam Wine та Steam Wine FPS зберегли версію 1.0.8, початкові шляхи й підписи. Окремий CS2 Wine також має версію оболонки 1.0.8. Його runtime розташований у ~/wine-work/cs2-lab/dxmt, prefix у ~/wine-work/cs2-lab/prefix. Випуск заблокований до перевірки стабільності, FPS, штатного завершення обох ігор GoldSrc і чистої збірки.

## Повноекранний режим 17 грудня 2026 року

Ярлик CS2 передавав -windowed. Вікно 1280×720 починалося у точці (320, 180) на дисплеї з логічним розміром 1920×1080 при 120 Гц. Тест test_cs2_app.py з очікуваним -fullscreen спочатку впав на -windowed. Після зміни тільки гілки CS2_TEST тест пройшов. У режимі -fullscreen -w 1280 -h 720 драйвер DXMT зафіксував 1280×720@120, а macOS показала межі (0, 0, 1920, 1080).

На локальній de_dust2 у Steam з -condebug +map de_dust2, MTL_HUD_ENABLED=1 і MTL_HUD_LOG_ENABLED=1 перевірено п’ять запусків. Показники обчислено за останніми 15 повідомленнями metal-HUD кожного процесу після прогріву. У кожній вибірці 1469–1470 додатних інтервалів показу. FPS обчислено як 1000 / середній інтервал у мс. Лічильник відображає темп подання кадрів. Дисплей оновлюється до 120 разів на секунду. Сцени, фокус і тривалість різнилися. Це короткі заміри, не контрольований повтор демо.

| Режим | FPS | p95, мс | Максимум, мс | GPU в середньому, мс |
|---|---:|---:|---:|---:|
| Вікно 720p | 127,8 | 8,48 | 133,33 | 4,48 |
| Повний екран 720p | 178,8 | 8,69 | 14,00 | 4,78 |
| Повний екран 1080p після відновлення | 153,1 | 8,81 | 85,91 | 5,82 |
| Повний екран 720p після відновлення | 169,2 | 9,85 | 15,24 | 3,91 |
| Повний екран 720p без автозгортання | 198,9 | 8,03 | 32,15 | 4,30 |

У 1080p і повторному 720p перевірка Wine показала minimized=1, а macOS не бачила вікно на екрані. Після зміни setting.fullscreen_min_on_focus_loss з 1 на 0 у cs2_video.txt окремої копії CS2 вікно залишилося видимим при втраті фокуса. У фінальному тесті процес займав 455–485% CPU за ps, де 100% відповідає одному ядру. Загальне завантаження GPU за ioreg становило 72–78%. Параметр автозгортання збережений локально. Ярлик не переписує файл налаштувань.

Залишено повноекранний 720p через коротший середній час GPU. Зберігаються довгі кадри під час завантаження та окремі затримки після прогріву. Всі п’ять процесів завершено через WM_CLOSE з кодом 0. Журнал Metal вимкнений у звичайному ярлику. Онлайн та VAC не перевіряли.
