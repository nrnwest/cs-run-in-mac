# Counter-Strike 1.6 on Apple Silicon Macs

Build Wine 11.0 on your Mac, install the official Windows Steam client, and launch your copy of Counter-Strike 1.6 from Steam. The installer also creates a **Steam Wine.app** desktop shortcut.

[Українською](#uk)

## Install

You need an Apple Silicon Mac, a Steam account that owns Counter-Strike 1.6, and an internet connection for the tools, Steam, and the game. Use your regular macOS account. Your home directory path must have no spaces.

1. Install the full **Xcode** app, open it once, and finish setup. The scripts expect Xcode in `/Applications/Xcode.app`. For another location, set `DEVELOPER_DIR` to its `Contents/Developer` directory.
2. In Terminal, check Rosetta with `/usr/bin/arch -x86_64 /usr/bin/true`. No output means success. If it fails, run `softwareupdate --install-rosetta` and review Apple's license terms.
3. Install [Homebrew](https://brew.sh/) in its default Apple Silicon location (`/opt/homebrew`). Install the build and verification tools. Check that Python is 3.9 or newer.

   ```sh
   brew install bison mingw-w64 cmake pkgconf gnupg osslsigncode ca-certificates
   python3 --version
   ```

4. Copy this repository's HTTPS clone URL. Replace `<repository-url>` below with that URL. If you already have a copy, open its root directory and skip the first two commands.

   ```sh
   git clone "<repository-url>" cs-run-in-mac
   cd cs-run-in-mac
   ./install.sh --verify
   ./install.sh
   ```

5. Run the scripts without `sudo`. Keep Terminal open while the libraries and Wine compile. It shows the dependency log path and Wine build progress.
6. In Steam Setup, keep the default installation folder. Uncheck **Run Steam** before clicking **Finish**.
7. Double-click **Steam Wine.app** on your desktop, sign in, and install **Counter-Strike** from your Steam library. Click **Play**. Set the resolution in the game. 1920 × 1080 worked well on the test Mac.

For future sessions, open the shortcut or run `sh scripts/cs16.sh` from the repository to launch the installed game directly. You only need to build Wine once. Keep `~/.cs-run-in-mac` in place because Wine uses absolute library paths. The installer stops if the app or desktop shortcut already exists.

## Why build from source?

We designed this project so you can **check exactly what goes into your Wine build** and look for unwanted additions yourself. The repository includes the [original source archives](sources/) for Wine, FreeType, GMP, Nettle, libtasn1, and GnuTLS. You can inspect [both Wine patches](patches/wine/), the [installer](scripts/install.py), [build commands](scripts/wine.py), and [launcher](scripts/steam-app.swift) before running them. No prebuilt Wine package, Steam client, game, or login data is bundled.

- [sources.lock](sources.lock) records upstream URLs, versions, SHA-256 hashes, signing fingerprints, and patch order. Compare them with upstream sources independently. [Public keys and signatures](verification/) and [dependency licenses](licenses/) are included.
- `./install.sh --verify` checks the archives, signatures, and patches offline. These checks detect differences from the recorded inputs. They cannot prove that the code is harmless or that the repository itself is authentic.
- To build in stages, run `./install.sh --deps-only`, then `./install.sh --build-only`. Neither downloads Steam. Run `./install.sh` afterwards to reuse the completed build and install Steam. The installer checks Valve's download against the pinned SHA-256 and Authenticode signature. If Valve changes the file, installation stops until the new version is verified.
- The Wine prefix at `~/.cs-run-in-mac/prefix` is **not a security sandbox**. The installer removes external drive mappings before starting Steam Setup. Wine processes still run with your account's permissions.

I tested Counter-Strike 1.6 on my M4 Pro. Steam login, local and online play, sound, keyboard, and mouse all worked. VAC compatibility and bit-for-bit build reproducibility remain unverified. Run `python3 -B -m unittest discover -s tests` to test the project. [Installer test notes in Ukrainian](docs/install-tests.md).

## License

The project's original launcher, scripts, tests, and documentation are available under the [MIT License](LICENSE). You may use, modify, and distribute them, including commercially. Keep the copyright notice for **nrnwest** and the MIT permission notice in all copies or substantial portions.

Wine and its patches remain under LGPL-2.1-or-later. Other dependencies retain their [original licenses](licenses/). See [sources.lock](sources.lock) for details.

## Contact

For questions or suggestions, email me at [nrnwest@gmail.com](mailto:nrnwest@gmail.com).

---

<a id="uk"></a>

# Counter-Strike 1.6 на Mac з Apple Silicon

Зберіть Wine 11.0 на своєму Mac, установіть офіційний Windows Steam і запускайте свою копію Counter-Strike 1.6 через Steam. Інсталятор також створить ярлик **Steam Wine.app** на робочому столі.

## Встановлення

Потрібні Mac з Apple Silicon, обліковий запис Steam із придбаною Counter-Strike 1.6 та інтернет для завантаження інструментів, Steam і гри. Використовуйте свій звичайний обліковий запис macOS. Шлях до домашнього каталогу має бути без пробілів.

1. Установіть повну версію **Xcode**, відкрийте її та завершіть початкове налаштування. Скрипти очікують Xcode у `/Applications/Xcode.app`. Якщо розташування інше, задайте в `DEVELOPER_DIR` шлях до каталогу `Contents/Developer` усередині Xcode.
2. У Terminal перевірте Rosetta командою `/usr/bin/arch -x86_64 /usr/bin/true`. Якщо повідомлень немає, перевірка успішна. У разі помилки виконайте `softwareupdate --install-rosetta` й ознайомтеся з умовами ліцензії Apple.
3. Установіть [Homebrew](https://brew.sh/) у типовий для Apple Silicon каталог `/opt/homebrew`. Установіть інструменти збірки та перевірки. Переконайтеся, що версія Python не нижча за 3.9.

   ```sh
   brew install bison mingw-w64 cmake pkgconf gnupg osslsigncode ca-certificates
   python3 --version
   ```

4. Скопіюйте HTTPS-адресу для клонування цього репозиторію. Підставте її замість `<repository-url>`. Якщо копія вже є, перейдіть у її кореневий каталог і пропустіть перші дві команди.

   ```sh
   git clone "<repository-url>" cs-run-in-mac
   cd cs-run-in-mac
   ./install.sh --verify
   ./install.sh
   ```

5. Запускайте скрипти без `sudo`. Залиште Terminal відкритим до завершення збірки бібліотек і Wine. У ньому буде видно шлях до журналу залежностей і хід компіляції Wine.
6. У вікні встановлення Steam залиште типовий каталог. Зніміть прапорець **Запустити Steam** перед натисканням **Готово**.
7. Двічі клацніть **Steam Wine.app** на робочому столі, увійдіть у Steam і встановіть **Counter-Strike** з бібліотеки. Натисніть **Грати**. Роздільну здатність виберіть у грі. На тестовому Mac добре працювало 1920 × 1080.

Надалі відкривайте ярлик або запускайте встановлену гру командою `sh scripts/cs16.sh` з кореня репозиторію. Wine достатньо зібрати один раз. Залиште `~/.cs-run-in-mac` на місці, бо Wine використовує абсолютні шляхи до бібліотек. Якщо застосунок або ярлик уже існує, інсталятор зупиниться.

## Навіщо збирати з вихідного коду?

Ми спеціально організували проєкт так, щоб кожен міг **перевірити, що саме входить до його збірки Wine**, і самостійно переконатися, що в змінах немає нічого зайвого. У репозиторії є [оригінальні архіви вихідного коду](sources/) Wine, FreeType, GMP, Nettle, libtasn1 та GnuTLS. Перед запуском можна переглянути [обидва патчі Wine](patches/wine/), [інсталятор](scripts/install.py), [команди збірки](scripts/wine.py) й [код застосунку](scripts/steam-app.swift). Готова збірка Wine, клієнт Steam, гра й дані входу до комплекту не входять.

- У [sources.lock](sources.lock) зафіксовано офіційні адреси, версії, SHA-256, відбитки ключів і порядок патчів. Звірте їх незалежно з даними розробників. У комплекті є [відкриті ключі й підписи](verification/) та [ліцензії залежностей](licenses/).
- `./install.sh --verify` перевіряє архіви, підписи й патчі без мережі. Ці перевірки виявляють розбіжності із зафіксованими файлами. Самі по собі вони не гарантують безпечності коду чи автентичності репозиторію.
- Для поетапної збірки виконайте `./install.sh --deps-only`, потім `./install.sh --build-only`. Обидві команди працюють без завантаження Steam. Далі запустіть `./install.sh`, щоб використати готову збірку й установити Steam. Інсталятор перевіряє SHA-256 і підпис Authenticode завантаженого від Valve файлу. Якщо Valve замінить файл, встановлення зупиниться до перевірки нової версії.
- Префікс Wine у `~/.cs-run-in-mac/prefix` **не ізолює програми від файлів користувача**. Перед запуском інсталятора Steam скрипт прибирає прив’язки зовнішніх дисків. Процеси Wine зберігають права вашого облікового запису.

Я перевірив Counter-Strike 1.6 на своєму M4 Pro. Вхід у Steam, локальна й онлайн-гра, звук, клавіатура та миша працювали без проблем. Сумісність із VAC та бітову відтворюваність збірки ще не підтверджено. Для тестування проєкту запустіть `python3 -B -m unittest discover -s tests`. [Результати перевірки інсталятора](docs/install-tests.md).

## Ліцензія

Створені для проєкту застосунок, скрипти, тести й документація доступні за [ліцензією MIT](LICENSE). Їх можна використовувати, змінювати й поширювати, зокрема з комерційною метою. У всіх копіях або суттєвих частинах зберігайте повідомлення про авторські права **nrnwest** та текст дозволу MIT.

Wine і патчі до нього залишаються під LGPL-2.1-or-later. Інші залежності зберігають [оригінальні ліцензії](licenses/). Подробиці наведено в [sources.lock](sources.lock).

## Контакти

Якщо маєте запитання чи пропозиції, пишіть мені на [nrnwest@gmail.com](mailto:nrnwest@gmail.com).
