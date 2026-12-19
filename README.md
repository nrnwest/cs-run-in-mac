# Play Counter-Strike 1.6 and Counter-Strike 2 on Mac without paid emulators

Play CS 1.6 and CS2 on Apple Silicon Macs through Windows Steam and open-source Wine 11.0. You need an internet connection and a Steam account. CS Mac offers to install Rosetta from Apple if needed. Add each game you want to play to your Steam library and install it through Steam. CS Mac includes neither game.

**One Steam library for CS 1.6, Condition Zero and CS2.** Choose a game in Steam. CS Mac automatically uses 32-bit OpenGL for the classics and DXMT with a 120 FPS cap for CS2.

[Українською](#uk)

## Option 1 · CS Mac app

**[Download CS Mac 1.1.3 for Apple Silicon (DMG)](https://github.com/nrnwest/cs-run-in-mac/releases/download/v1.1.3/CS-Mac-1.1.3.dmg)** · Requires macOS 27.2 or later with Rosetta support. Wine is included. CS Mac can install Rosetta with your consent.

The app is ad hoc signed. It has no Developer ID signature or Apple notarization. macOS may block the first launch.

1. Save the DMG in Downloads. Run this in Terminal and continue only if it prints `CS-Mac-1.1.3.dmg: OK`.

   ```sh
   cd ~/Downloads && printf '%s  %s\n' '9daa8f5b42de2223c15e32d279fb98a1efc7f19f1ae21df99a38a2456997ba71' 'CS-Mac-1.1.3.dmg' | shasum -a 256 -c -
   ```

2. Open the DMG, drag **CS Mac.app** into **Applications**, then open the installed copy.
3. If macOS cannot verify the developer and you trust this build, go to **System Settings → Privacy & Security → Open Anyway** and confirm **Open**. Keep Gatekeeper enabled. Stop if macOS reports malware or a damaged app. [Apple’s instructions](https://support.apple.com/en-us/102445).
4. **If Rosetta is missing**, CS Mac offers to install it from Apple. Connect to the internet, open **Apple License Terms**, then choose **Agree and Install** if you agree. CS Mac checks Rosetta again before continuing. **Cancel** stops this launch. Reopen CS Mac to try again. [Apple’s Rosetta guide](https://support.apple.com/en-us/102527).
5. On first launch, CS Mac downloads Steam from Valve and checks its SHA-256 and Authenticode signature. The progress window disappears when Steam Setup opens. Keep the default installation folder and finish setup.
6. Steam opens automatically. Sign in and choose your game in Steam. Next time, open **CS Mac.app** to start Steam or bring its existing window to the front.

To exit CS 1.6 and Condition Zero, use the in-game menu or `quit`. Closing the window can trigger a Steam error. [Build and test results](docs/release-113.md).

Both launchers enable OpenGL batching for 32-bit `hl.exe`. Frame logging is off by default. VAC NOT TESTED for 1.1.3. In [earlier tests](patches/experimental/README.md), one server stayed connected for 20 minutes without player input. Another disconnected after about 100 seconds with and without the graphics changes. An intermittent `libcef` crash remains unresolved.

[Build commit](https://github.com/nrnwest/cs-run-in-mac/commit/1d3b2f3270250663c00ee2ac4327e5f0e4b53bd9) · [Patches](https://github.com/nrnwest/cs-run-in-mac/tree/1d3b2f3270250663c00ee2ac4327e5f0e4b53bd9/patches) · [sources.lock](https://github.com/nrnwest/cs-run-in-mac/blob/1d3b2f3270250663c00ee2ac4327e5f0e4b53bd9/sources.lock) · [Manifest](https://github.com/nrnwest/cs-run-in-mac/releases/download/v1.1.3/manifest.json) · [SBOM](https://github.com/nrnwest/cs-run-in-mac/releases/download/v1.1.3/sbom.cdx.json) · [Checksums](https://github.com/nrnwest/cs-run-in-mac/releases/download/v1.1.3/SHA256SUMS) · [All assets](https://github.com/nrnwest/cs-run-in-mac/releases/tag/v1.1.3)

CS Mac stays in the Dock. Click its icon to reopen Steam. Choose **Quit** from the CS Mac Dock menu or press **⌘Q** while CS Mac is active to close Steam and its Wine session. If a game is running, you can cancel.

**Updating from an earlier version?** Quit Steam and CS Mac, then replace only **CS Mac.app**. Your Steam installation and games stay in the same folder. The update uses available macOS fonts for Chinese, Japanese and Korean text.

The app keeps its own Steam installation under `~/Library/Application Support/CS Mac/prefix`. It won't reuse a source build's prefix. Wine runs with your account's permissions. [Packaging and test notes in Ukrainian](docs/release-113.md).

## Option 2 · Build from source

[CS Mac 1.1.4 build instructions and Metal compiler selection](docs/release-114.md#компілятор-metal)

This option creates a **Steam Wine.app** desktop shortcut. It can be used independently of the DMG.

You need an Apple Silicon Mac, internet access and the game in your Steam library. For CS2, install Metal Toolchain in Xcode → Settings → Components. The [tested tool versions](docs/steam-unified.md) matter for the DXMT build. Use your regular macOS account. Your home directory path must have no spaces.

1. Install the full **Xcode** app, open it once, and finish setup. The scripts expect Xcode in `/Applications/Xcode.app`. For another location, set `DEVELOPER_DIR` to its `Contents/Developer` directory.
2. In Terminal, check Rosetta with `/usr/bin/arch -x86_64 /usr/bin/true`. No output means success. If it fails, run `softwareupdate --install-rosetta` and review Apple's license terms.
3. Install [Homebrew](https://brew.sh/) in its default Apple Silicon location (`/opt/homebrew`). Install the build and verification tools. Check that Python is 3.9 or newer.

   ```sh
   brew install bison mingw-w64 cmake pkgconf gnupg osslsigncode ca-certificates llvm
   python3 --version
   ```

4. Copy this repository's HTTPS clone URL. Replace `<repository-url>` below with that URL. If you already have a copy, open its root directory and skip the first two commands.

   ```sh
   git clone "<repository-url>" cs-run-in-mac
   cd cs-run-in-mac
   ./install.sh --verify
   ./install.sh --unified
   ```

5. Run the scripts without `sudo`. Keep Terminal open while the libraries and Wine compile. It shows the dependency log path and Wine build progress.
6. In Steam Setup, keep the default installation folder. Uncheck **Run Steam** before clicking **Finish**.
7. Double-click **Steam Wine.app** on your desktop, sign in, and install **Counter-Strike**, **Condition Zero** or **Counter-Strike 2** from your Steam library. Click **Play**. Set the resolution in the game. 1920 × 1080 worked well on the test Mac.

For future sessions, open the shortcut and choose the game in Steam. The original GoldSrc-only installer remains available as `./install.sh`. You only need to build Wine once. Keep `~/.cs-run-in-mac-unified` in place because Wine uses absolute library paths. The installer stops if the app or desktop shortcut already exists.

## Manage Wine processes

Choose **Steam → Exit** to quit the client. Closing its window can leave Steam running. Once the Wine server exits, CS Mac and the Steam Wine shortcuts check for leftover services in that profile and close them.

Run these commands from the repository root without sudo. They cover **all Wine sessions for your macOS user**, including other Wine apps. For a normal exit from CS Mac alone, choose Quit in the Dock.

- `make status` lists matching Wine, Windows Steam, CS 1.6, CS2, CS Mac and Wine background services.
- `make stop` sends SIGTERM to those processes. Check again with `make status`.
- `make kill` sends SIGKILL. Use it only if processes are stuck. Unsaved progress may be lost.
- `make help` lists the commands.

## Why build from source?

We designed this project so you can **check exactly what goes into your Wine build** and look for unwanted additions yourself. The repository includes the [original source archives](sources/) for Wine, FreeType, GMP, Nettle, libtasn1, and GnuTLS. You can inspect [the Wine patches](patches/wine/), the [installer](scripts/install.py), [build commands](scripts/wine.py), and [launcher](scripts/steam-app.swift) before running them. No prebuilt Wine package, Steam client, game, or login data is bundled.

- [sources.lock](sources.lock) records upstream URLs, versions, SHA-256 hashes, signing fingerprints, and patch order. Compare them with upstream sources independently. [Public keys and signatures](verification/) and [dependency licenses](licenses/) are included.
- `./install.sh --verify` checks the archives, signatures, and patches offline. These checks detect differences from the recorded inputs. They cannot prove that the code is harmless or that the repository itself is authentic.
- To build in stages, run `./install.sh --unified --deps-only`, then `./install.sh --unified --build-only`. Neither downloads Steam. Run `./install.sh --unified` afterwards to reuse the completed build and install Steam. The installer checks Valve's download against the pinned SHA-256 and Authenticode signature. If Valve changes the file, installation stops until the new version is verified.
- The Wine prefix at `~/.cs-run-in-mac-unified/prefix` is **not a security sandbox**. The installer removes external drive mappings before starting Steam Setup. Wine processes still run with your account's permissions.

I tested earlier builds of Counter-Strike 1.6 on my M4 Pro. Steam login, local and online play, sound, keyboard, and mouse all worked. Packaging 1.1.3 with two previously built Wine runtimes produced different [DMG files](docs/release-113.md). Run `python3 -B -m unittest discover -s tests` to test the project. [Installer test notes in Ukrainian](docs/install-tests.md).

## License

The project's original launcher, scripts, tests, and documentation are available under the [MIT License](LICENSE). You may use, modify, and distribute them, including commercially. Keep the copyright notice for **nrnwest** and the MIT permission notice in all copies or substantial portions.

Wine and its patches remain under LGPL-2.1-or-later. Other dependencies retain their [original licenses](licenses/). See [sources.lock](sources.lock) for details.

## Contact

For questions or suggestions, email me at [nrnwest@gmail.com](mailto:nrnwest@gmail.com).

---

<a id="uk"></a>

## Як грати в Counter-Strike 1.6 та Counter-Strike 2 на Mac без платних емуляторів

Грайте в CS 1.6 та CS2 на Mac з Apple Silicon через Windows Steam і відкритий Wine 11.0. Потрібні інтернет і обліковий запис Steam. Якщо Rosetta відсутня, CS Mac запропонує встановити її з Apple. Кожну гру, у яку хочете грати, додайте до своєї бібліотеки Steam і встановіть через Steam. Ігри до складу CS Mac не входять.

**Одна бібліотека Steam для CS 1.6, Condition Zero та CS2.** Виберіть гру у Steam. CS Mac автоматично використовує 32-бітний OpenGL для класичних ігор та DXMT із лімітом 120 FPS для CS2.

## Варіант 1 · Застосунок CS Mac

**[Завантажити CS Mac 1.1.3 для Apple Silicon (DMG)](https://github.com/nrnwest/cs-run-in-mac/releases/download/v1.1.3/CS-Mac-1.1.3.dmg)** · Потрібна macOS 27.2 або новіша з підтримкою Rosetta. Wine вже в комплекті. CS Mac може встановити Rosetta за вашою згодою.

Застосунок має локальний підпис ad hoc. Підпису Developer ID та нотаризації Apple немає. macOS може заблокувати перший запуск.

1. Збережіть DMG у «Завантаженнях». Виконайте команду в Терміналі й продовжуйте лише за результату `CS-Mac-1.1.3.dmg: OK`.

   ```sh
   cd ~/Downloads && printf '%s  %s\n' '9daa8f5b42de2223c15e32d279fb98a1efc7f19f1ae21df99a38a2456997ba71' 'CS-Mac-1.1.3.dmg' | shasum -a 256 -c -
   ```

2. Відкрийте DMG, перетягніть **CS Mac.app** у «Програми» й відкрийте встановлену копію.
3. Якщо macOS не може перевірити розробника й ви довіряєте збірці, виберіть **Системні параметри → Приватність і безпека → Все одно відкрити** та підтвердьте **Відкрити**. Залиште Gatekeeper увімкненим. Якщо система повідомляє про шкідливе ПЗ або пошкодження застосунку, зупиніться. [Інструкція Apple](https://support.apple.com/uk-ua/102445).
4. **Якщо Rosetta відсутня**, CS Mac запропонує встановити її з Apple. Підключіться до інтернету, відкрийте **Умови ліцензії Apple** та, якщо погоджуєтесь, натисніть **Погоджуюсь і встановлюю**. CS Mac повторно перевірить Rosetta. Кнопка **Скасувати** зупиняє запуск. Щоб повторити спробу, відкрийте CS Mac знову. [Інструкція Apple](https://support.apple.com/uk-ua/102527).
5. Під час першого запуску CS Mac завантажить Steam із сервера Valve і перевірить SHA-256 та підпис Authenticode. Коли відкриється інсталятор Steam, вікно прогресу зникне. Залиште типовий каталог і завершіть встановлення.
6. Steam відкриється автоматично. Увійдіть і виберіть гру в Steam. Надалі **CS Mac.app** запускатиме Steam або виводитиме його вікно на передній план.

Для виходу з CS 1.6 і Condition Zero використовуйте меню гри або `quit`. Закриття вікна може спричинити помилку Steam. [Збірка та результати перевірок](docs/release-113.md).

Обидва застосунки групують виклики OpenGL для 32-бітного `hl.exe`. Запис часу кадрів типово вимкнений. VAC для 1.1.3 не перевіряли. Під час [попередніх перевірок](patches/experimental/README.md) один сервер утримував з’єднання 20 хвилин без керування гравцем. Інший розривав його приблизно через 100 секунд з оптимізаціями й без них. Періодичний збій `libcef` залишається невирішеним.

[Коміт збірки](https://github.com/nrnwest/cs-run-in-mac/commit/1d3b2f3270250663c00ee2ac4327e5f0e4b53bd9) · [Патчі](https://github.com/nrnwest/cs-run-in-mac/tree/1d3b2f3270250663c00ee2ac4327e5f0e4b53bd9/patches) · [sources.lock](https://github.com/nrnwest/cs-run-in-mac/blob/1d3b2f3270250663c00ee2ac4327e5f0e4b53bd9/sources.lock) · [Маніфест](https://github.com/nrnwest/cs-run-in-mac/releases/download/v1.1.3/manifest.json) · [SBOM](https://github.com/nrnwest/cs-run-in-mac/releases/download/v1.1.3/sbom.cdx.json) · [Контрольні суми](https://github.com/nrnwest/cs-run-in-mac/releases/download/v1.1.3/SHA256SUMS) · [Усі файли](https://github.com/nrnwest/cs-run-in-mac/releases/tag/v1.1.3)

CS Mac залишається в Dock. Натисніть іконку, щоб знову відкрити Steam. Щоб закрити Steam і його сеанс Wine, виберіть **Завершити** в меню іконки CS Mac або натисніть **⌘Q**, коли активний CS Mac. Якщо гра працює, вихід можна скасувати.

**Оновлюєте попередню версію?** Закрийте Steam і CS Mac та замініть тільки **CS Mac.app**. Steam та ігри залишаться в тому самому каталозі. Для китайських, японських і корейських символів застосунок використовує доступні шрифти macOS.

Застосунок має окрему інсталяцію Steam у `~/Library/Application Support/CS Mac/prefix`. Префікс збірки з вихідного коду залишається окремим. Wine працює з правами вашого користувача. [Пакування та перевірки](docs/release-113.md).

## Варіант 2 · Збірка з вихідного коду

[Збірка CS Mac 1.1.4 і вибір компілятора Metal](docs/release-114.md#компілятор-metal)

Цей варіант створює ярлик **Steam Wine.app** на робочому столі й працює незалежно від DMG.

Потрібні Mac з Apple Silicon, інтернет та гра в бібліотеці Steam. Для CS2 встановіть Metal Toolchain у Xcode → Settings → Components. Звірте [версії інструментів для DXMT](docs/steam-unified.md). Використовуйте свій звичайний обліковий запис macOS. Шлях до домашнього каталогу має бути без пробілів.

1. Установіть повну версію **Xcode**, відкрийте її та завершіть початкове налаштування. Скрипти очікують Xcode у `/Applications/Xcode.app`. Якщо розташування інше, задайте в `DEVELOPER_DIR` шлях до каталогу `Contents/Developer` усередині Xcode.
2. У Terminal перевірте Rosetta командою `/usr/bin/arch -x86_64 /usr/bin/true`. Якщо повідомлень немає, перевірка успішна. У разі помилки виконайте `softwareupdate --install-rosetta` й ознайомтеся з умовами ліцензії Apple.
3. Установіть [Homebrew](https://brew.sh/) у типовий для Apple Silicon каталог `/opt/homebrew`. Установіть інструменти збірки та перевірки. Переконайтеся, що версія Python не нижча за 3.9.

   ```sh
   brew install bison mingw-w64 cmake pkgconf gnupg osslsigncode ca-certificates llvm
   python3 --version
   ```

4. Скопіюйте HTTPS-адресу для клонування цього репозиторію. Підставте її замість `<repository-url>`. Якщо копія вже є, перейдіть у її кореневий каталог і пропустіть перші дві команди.

   ```sh
   git clone "<repository-url>" cs-run-in-mac
   cd cs-run-in-mac
   ./install.sh --verify
   ./install.sh --unified
   ```

5. Запускайте скрипти без `sudo`. Залиште Terminal відкритим до завершення збірки бібліотек і Wine. У ньому буде видно шлях до журналу залежностей і хід компіляції Wine.
6. У вікні встановлення Steam залиште типовий каталог. Зніміть прапорець **Запустити Steam** перед натисканням **Готово**.
7. Двічі клацніть **Steam Wine.app** на робочому столі, увійдіть у Steam і встановіть **Counter-Strike**, **Condition Zero** або **Counter-Strike 2** з бібліотеки. Натисніть **Грати**. Роздільну здатність виберіть у грі. На тестовому Mac добре працювало 1920 × 1080.

Надалі відкривайте ярлик і вибирайте гру в Steam. Для попереднього варіанта лише з GoldSrc залишається команда `./install.sh`. Wine достатньо зібрати один раз. Залиште `~/.cs-run-in-mac-unified` на місці, бо Wine використовує абсолютні шляхи до бібліотек. Якщо застосунок або ярлик уже існує, інсталятор зупиниться.

## Керування процесами Wine

Щоб вийти з клієнта, виберіть **Steam → Вийти**. Закриття вікна може залишити Steam активним. Після виходу із сервера Wine застосунок CS Mac та ярлики Steam Wine перевіряють і завершують залишкові служби цього профілю.

Виконуйте команди з кореня репозиторію без sudo. Вони охоплюють **усі сеанси Wine поточного користувача macOS**, зокрема інші програми Wine. Щоб штатно закрити лише CS Mac і його сеанс, виберіть «Завершити» в Dock.

- `make status` показує знайдені процеси Wine, Windows Steam, CS 1.6, CS2, CS Mac та фонові служби Wine.
- `make stop` надсилає цим процесам SIGTERM. Перевірте результат через `make status`.
- `make kill` надсилає SIGKILL. Використовуйте лише для завислих процесів. Незбережений прогрес можна втратити.
- `make help` показує список команд.

## Навіщо збирати з вихідного коду?

Ми спеціально організували проєкт так, щоб кожен міг **перевірити, що саме входить до його збірки Wine**, і самостійно переконатися, що в змінах немає нічого зайвого. У репозиторії є [оригінальні архіви вихідного коду](sources/) Wine, FreeType, GMP, Nettle, libtasn1 та GnuTLS. Перед запуском можна переглянути [патчі Wine](patches/wine/), [інсталятор](scripts/install.py), [команди збірки](scripts/wine.py) й [код застосунку](scripts/steam-app.swift). Готова збірка Wine, клієнт Steam, гра й дані входу до комплекту не входять.

- У [sources.lock](sources.lock) зафіксовано офіційні адреси, версії, SHA-256, відбитки ключів і порядок патчів. Звірте їх незалежно з даними розробників. У комплекті є [відкриті ключі й підписи](verification/) та [ліцензії залежностей](licenses/).
- Для тестової збірки з патчами 0001–0017 запустіть `sh tests/test-gl-geometry.sh /абсолютний/шлях/до/wine`. Потрібен `i686-w64-mingw32-gcc`. Тест використовує окремий тимчасовий prefix. У 1.0.4 об’єднання геометрії працює також у звичайному запуску. [Заміри й обмеження](docs/stage-4.md#оптимізація-opengl-для-моделей).
- Для серії 0012–0017 виконайте `python3 -B tests/check-gl-paths.py ~/wine-work/wine`. Порівняйте дві збірки командою `sh tests/test-gl-heavy.sh /шлях/до/базового/bin/wine /шлях/до/нового/bin/wine`. Скрипт компілює синтетичний тест, перевіряє RGBA та показує медіану передачі, медіану повного часу й p95 у мс. [Методика та обмеження](docs/gl-106.md).
- Для патча 0017 виконайте `sh tests/test-gl-stack.sh /шлях/до/opengl32.so`. Перевірте час кадру за CSV через `python3 -B tests/check-timedemo.py /шлях/до/кадрів.csv --frames 6500`. [Команди, контрольні вибірки та результати](docs/gl-107.md).
- Для діагностичних CSV з таймерами додайте `--profile 108000 110000`, щоб порівняти швидкі та повільні кадри з близькою кількістю викликів. [Два контрольні прогони](docs/gl-107.md#експеримент-i386).
- Відтворіть обидва провали через `python3 -B tests/check-timedemo.py tests/fixtures/timedemo/phase-mansion.csv --mansion`. Порівняйте арифметику x87 і SSE2 на синтетичних сценах через `sh tests/test-gl-fp.sh /шлях/до/bin/wine`. [Результати](docs/gl-107.md#час-між-викликами-wine).
- Перевірте патч 0018 командою `sh tests/test-ucrt-trig.sh /шлях/до/1.0.6/bin/wine /шлях/до/1.0.7/bin/wine`. [Результати UCRT та timedemo](docs/ucrt-107.md).
- [Журнал досліджень FPS у 32-бітному hl.exe](docs/fps-research.md) містить [повторні заміри](docs/fps-research.md#контроль-для-108) та інструкцію для патчів 0019–0021. Варіант E з окремою оптимізацією memset залишається експериментальним. Для порівняння UCRT використайте `sh tests/test-ucrt-slerp.sh "$BASE" "$CANDIDATE"`, лише для варіанта E — `sh tests/test-ucrt-fill.sh "$BASE" "$CANDIDATE"`. Для порівняння релізів укажіть абсолютні шляхи до bin/wine версій 1.0.7 (`BASE`) та 1.1.0 (`CANDIDATE`). Тривалий тест запускається через `python3 -I -B tests/run-ucrt-soak.py "$BASE" "$CANDIDATE"`.
- Для патча 0011 перевірте незачищений модуль x86_64 командою `sh tests/test-gl-copy.sh /шлях/до/opengl32.so`. Потрібні `otool` та символ `_cs_submit`. [Результати тестів після 1.0.4](docs/stage-4.md#перевірка-оптимізацій-після-104).
- Для діагностики створіть окремий застосунок командою `sh scripts/build-steam-app.sh "/шлях/Steam Wine FPS.app" "/шлях/до/bin/wine" "/шлях/до/prefix" --fps-test`. Перед зміною ярлика повністю вийдіть зі Steam. Тестовий ярлик запускає CS 1.6 й записує до 120 000 кадрів у `drive_c/CSMac-frames-*.csv`. Перегляньте результат командою `python3 -B scripts/frame_report.py /шлях/до/файла.csv`. Звичайний ярлик вимикає запис кадрів.
- `./install.sh --verify` перевіряє архіви, підписи й патчі без мережі. Ці перевірки виявляють розбіжності із зафіксованими файлами. Самі по собі вони не гарантують безпечності коду чи автентичності репозиторію.
- Для поетапної збірки виконайте `./install.sh --unified --deps-only`, потім `./install.sh --unified --build-only`. Обидві команди працюють без завантаження Steam. Далі запустіть `./install.sh --unified`, щоб використати готову збірку й установити Steam. Інсталятор перевіряє SHA-256 і підпис Authenticode завантаженого від Valve файлу. Якщо Valve замінить файл, встановлення зупиниться до перевірки нової версії.
- Префікс Wine у `~/.cs-run-in-mac-unified/prefix` **не ізолює програми від файлів користувача**. Перед запуском інсталятора Steam скрипт прибирає прив’язки зовнішніх дисків. Процеси Wine зберігають права вашого облікового запису.

Попередні збірки CS Mac перевірено на M4 Pro. Вхід у Steam, локальна й онлайн-гра, звук, клавіатура та миша працювали без проблем. Пакування 1.1.3 із двома раніше зібраними комплектами Wine дало [різні DMG](docs/release-113.md). Для тестування проєкту запустіть `python3 -B -m unittest discover -s tests`. [Результати перевірки інсталятора](docs/install-tests.md).

Для перевірки плавності CS2 за збереженим журналом Metal HUD виконайте `python3 -B .agents/skills/cs2-mac-research/scripts/analyze.py run.log`. Аналізатор працює без запуску Steam та гри. [Формати журналів, показники й обмеження](.agents/skills/cs2-mac-research/SKILL.md).

Перед тестом окремої копії Steam Wine перевірте її шляхи командою `python3 -B .agents/skills/cs2-mac-research/scripts/isolation.py profiles.json`. [Зразок локального маніфесту](.agents/skills/cs2-mac-research/SKILL.md#перевір-шляхи-steam-wine) охоплює окремі кеші DXMT і Metal.

## Ліцензія

Створені для проєкту застосунок, скрипти, тести й документація доступні за [ліцензією MIT](LICENSE). Їх можна використовувати, змінювати й поширювати, зокрема з комерційною метою. У всіх копіях або суттєвих частинах зберігайте повідомлення про авторські права **nrnwest** та текст дозволу MIT.

Wine і патчі до нього залишаються під LGPL-2.1-or-later. Інші залежності зберігають [оригінальні ліцензії](licenses/). Подробиці наведено в [sources.lock](sources.lock).

## Локальний експеримент CS2

[Результати та обмеження DXMT](docs/cs2-dxmt.md). Для окремої тестової збірки з уже підготовленими Wine і prefix можна створити ярлик командою `sh scripts/build-steam-app.sh "$HOME/Applications/CS2 Wine.app" "$HOME/wine-work/cs2-lab/dxmt/bin/wine" "$HOME/wine-work/cs2-lab/prefix" --cs2`. Ярлик запускає CS2 у вікні без рамки 1920×1080. Steam стартує з `-silent`. DXMT обмежує лише cs2.exe до 120 FPS. [Заміри FPS і навантаження](docs/cs2-power.md). Ця команда не встановлює DXMT. VAC не перевірено.

## Контакти

Якщо маєте запитання чи пропозиції, пишіть мені на [nrnwest@gmail.com](mailto:nrnwest@gmail.com).

## Один Steam для трьох ігор

В об’єднаній локальній збірці відкрийте **Steam Wine.app** та виберіть гру в бібліотеці. CS 1.6 і Condition Zero використовують 32-бітний OpenGL. CS2 використовує DXMT з лімітом 120 FPS. Перед переходом з іншої копії Steam завершіть її через меню Steam. Окремі ярлики для запуску ігор не потрібні.

[Заміри прототипу](docs/steam-unified.md) · [Збірка та обмеження релізу](docs/release-113.md)
