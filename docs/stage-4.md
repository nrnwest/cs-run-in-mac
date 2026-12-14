# Етап 4. Counter-Strike 1.6 на Wine 11.0

14 грудня 2026 року. Використано steam-dev-11 і wine-dev-11 з патчем 0001. Залишкові WebHelper старого steam-prefix закрито окремо. Клієнт Windows Steam перезапущено. Офіційні файли гри вручну не змінювалися.

- PASS — Steam завантажив AppID 10, build 12934623. Для `steam://validate/10` журнал content_log.txt о 09:50:27 показав Verifying Installed, а о 09:50:31 — Fully Installed і No Error.
- FAIL — кнопка запуску передала `hl.exe -steam -game cstrike`. Під час спостереження hl.exe займав одне ядро, GameOverlayRenderer.dll був завантажений, hw.dll ще не було. Коди виходу після зупинки процесу не доводять самостійне падіння.
- Частковий результат — в оточенні Steam з `WINEDLLOVERRIDES='mscoree,mshtml,gameoverlayrenderer='` і параметрами `-applaunch 10 -windowed -w 1024 -h 768 -gl` з’явилося вікно гри. Завантажені hw.dll, SDL2.dll та opengl32.dll. Одночасно змінено кілька умов, тому вплив оверлею окремо не встановлено.
- RED — у вікні 1024×800 видно заголовок, меню немає. Темні 76 857 із 77 000 точок. Додавання `-nofbo -nomsaa -novid` не допомогло.
- FAIL — для запуску з додатковим `-nobreakpad` і повтору з `-nojoy -nosound -novid -noip -nobreakpad` після завантаження chromehtml.dll у головному потоці Wine двічі зафіксовано `err:virtual:virtual_setup_exception nested exception on signal stack addr 0x7ff81814e254`. Послідовність подій не доводить причетності chromehtml.dll.
- Гіпотеза — [WineHQ 60494](https://bugs.winehq.org/show_bug.cgi?id=60494) та [60034](https://bugs.winehq.org/show_bug.cgi?id=60034) описують збої WoW64 під Rosetta. Збіг адреси з wow64cpu.dll+0x1139 локально не підтверджено. Вкладення 81767 не перевірено і не застосовано.
- NOT TESTED — локальна карта, керування, звук, тривала гра, онлайн і VAC. Етап залишається відкритим.

## Перевірка виправлення Rosetta 2

Джерело — [CodeWeavers CrossOver 26.3.0](https://www.codeweavers.com/crossover/source), файл `sources/wine/dlls/wow64cpu/cpu.c`, CW 20760. Перевірено заголовок і LICENSE (LGPL-2.1-or-later), порівняно повний diff з Wine 11.0. Зміна визначає VirtualApple і коригує перехід між 32- та 64-бітним режимами під Rosetta. Код і наявні коментарі CodeWeavers перенесено без змін. Вкладення WineHQ 81767 не використовувалося. SHA-256 архіву, файлу і патча зафіксовано у sources.lock. Окремий підпис архіву CrossOver не перевірено.

Збірка — копія wine-dev-11-r2, той самий steam-dev-11. Змінено один файл, локальний коміт Wine cd68a2488cdf0fb46e5ac55c526a1d5f9afc869f. Команда з каталогу wine-dev-11-r2/build

```sh
env PATH=/opt/homebrew/opt/bison/bin:/opt/homebrew/opt/mingw-w64/bin:/usr/bin:/bin LC_ALL=C DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer /usr/bin/arch -x86_64 /usr/bin/make -j4 dlls/wow64cpu/x86_64-windows/wow64cpu.dll
```

Перевірка — [команда запуску](../README.md) з однаковими параметрами гри до і після зміни. Для видимого вікна 1024×768 запустити з кореня проєкту `/usr/bin/swift tests/check_cs_menu.swift <PID>`, підставивши PID процесу hl.exe. Потрібен доступ до зображення вікна. Тест перевіряє щонайменше два англійські або російські пункти меню без запису зображення. Код 2 означає помилку передумов або засобу перевірки.

- RED — wine-dev-11, PID 86294. Вікно існувало, розпізнано 0 пунктів, код 1.
- GREEN — wine-dev-11-r2, PID 86538. Розпізнано NEW GAME, FIND SERVERS, OPTIONS, QUIT, код 0. lsof підтвердив завантаження wow64cpu.dll з wine-dev-11-r2. SHA-256 DLL — b1e6ea666bd39560f49b5db7be88eb229ece038cd76e07d9aeff53d75282446b.
- Маніфест — `python3 -B -m unittest discover -s tests -k test_manifest_wow64cpu` спочатку повернув KeyError для wow64cpu.dll. Після додавання DLL до маніфесту цільовий тест і всі 40 тестів пройшли.
- Чистий підписаний архів Wine + серія 0001 і 0002 — обидва змінені файли побайтово збігаються з гілкою Wine та деревом інкрементальної збірки. Повна повторна компіляція не виконувалася.

PASS для відкриття меню. Перевірка стабільності, карти, керування, звуку й онлайн-гри залишається відкритою.

## Повноекранний режим і затримка, 14 грудня 2026 року

Власник підтвердив роботу клавіатури, миші й звуку та повідомив про невелику затримку. Початковий режим — вікно 1024×768. Дисплей macOS має логічний розмір 1920×1080, фізичний режим 3840×2160 на 120 Гц. Перед тестом у грі були gl_vsync 1, m_rawinput 0, fps_override 0 і fps_max 100.

Для вимірювання запущено Steam з WINEDEBUG=-all,trace+fps. Зчитано вибірки wglSwapBuffers після завантаження локальної карти. Параметри тесту після режиму відео — `-noip +sv_lan 1 +maxplayers 1 +map de_dust2 +gl_vsync 0 +m_rawinput 1 +cl_showfps 1 +fps_override 1 +fps_max 120`. У контрольному запуску використано fps_override 0 і fps_max 100. Діагностику, примусовий запуск карти й -noip у звичайній команді прибрано.

| Умови | Вибірки FPS після запуску |
| --- | --- |
| 1920×1080 без рамок, ліміт 100 | 97,61–100,86 |
| 1920×1080 без рамок, 120 лише через командний рядок | близько 100 |
| 1920×1080 без рамок, профіль користувача | 117,45–120,61 |
| 3840×2160 у налаштуваннях гри, fullscreen, профіль користувача | 117,61–120,59 |

Лічильник гри показав 120 і 119 FPS відповідно. Збережені змінні у config.cfg збігаються з [профілем](../config/cstrike/userconfig.cfg), який додано як новий userconfig.cfg. Вимірювання характеризують виклики обміну буферів OpenGL на одній карті. Фактична роздільність внутрішнього буфера, час від руху миші до зображення та стабільність під навантаженням не вимірювалися.

RED — тест профілю не знайшов userconfig.cfg у проєкті. Тест команди не знайшов scripts/cs16.sh. GREEN — `python3 -B -m unittest discover -s tests -p test_cs_settings.py` і всі 42 тести пройшли. Команда `sh scripts/cs16.sh` відкрила повноекранне меню. Реєстр Wine містить DisplayWidth 3840, DisplayHeight 2160, ScreenWindowed 0. Повторно розпізнано чотири пункти меню.

Під час зупинки локальної карти через Wine taskkill без /F (WM_CLOSE) Steam кілька разів записав код 0xC0000409. До вимірювань звичайний вихід користувача повернув 0. Перевірку коректного виходу з нового режиму через Quit ще не завершено. Онлайн та VAC не тестувалися.

## Вибір роздільної здатності у грі

Власник вибрав 1920×1080 і повідомив, що затримка перестала відчуватися. У реєстрі тестового префікса підтверджено DisplayWidth 1920, DisplayHeight 1080 та ScreenWindowed 0. Скрипт тепер передає Steam тільки `-cef-disable-gpu -applaunch 10`. Гра використовує власні параметри відео. Встановлений userconfig.cfg збігається з профілем на 120 FPS.

RED — `python3 -B -m unittest discover -s tests -p test_cs_settings.py -k test_launch_command` виявив примусові параметри 4K. GREEN — після вилучення параметрів відео пройшли обидва тести профілю й команди, а також усі 42 тести. Перевірено синтаксис через `sh -n scripts/cs16.sh`. Активну гру не перезапускали.
