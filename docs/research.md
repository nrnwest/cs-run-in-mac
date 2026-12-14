# Етап 1. Джерела й інструменти, 2026-12-13

У звіті `$WORK` позначає тимчасовий каталог відповідного тесту.

**PASS.** Власник погодив та встановив інструменти Homebrew. [Середовище Mac](stage-0.md) пройшло початкову перевірку.

## Wine

Перший кандидат — [Wine 11.0 з WineHQ](https://dl.winehq.org/wine/source/11.0/). У підписаному архіві `ANNOUNCE.md` описує завершення нового WoW64 та зміни для macOS. У `dlls/winemac.drv/` є реалізація OpenGL. Перевіримо x86_64 host через [Rosetta](https://support.apple.com/en-us/102527) та PE i386 і x86_64. У `configure.ac` передбачено `--enable-archs=i386,x86_64`. Фактичні параметри збірки ще невідомі. GitLab WineHQ показав перевірку браузера, тому вимоги звірено з файлами релізу.

**PASS для архіву.** Тимчасовий каталог поза Git — `$WORK`. Ключ отримано з [Ubuntu Keyserver](https://keyserver.ubuntu.com/pks/lookup?op=get&search=0xDA23579A74D4AD9AF9D3F945CEFAC8EAAF17519D). Відбиток із [sources.lock](../sources.lock) збігається з [незалежним записом Debian](https://lists.debian.org/debian-wine/2017/03/msg00007.html). Обидві перевірки дали VALIDSIG для Alexandre Julliard. SHA-512 архіву збігся з підписаним списком. Ліцензія в `LICENSE` — LGPL-2.1-or-later.

```sh
shasum -a 256 wine-11.0.tar.xz
shasum -a 512 wine-11.0.tar.xz
rg ' wine-11.0.tar.xz$' sha512sums.asc
gpg --no-options --homedir . --dearmor -o wine-key.gpg wine-key.asc
gpgv --keyring ./wine-key.gpg --status-fd 1 wine-11.0.tar.xz.sign wine-11.0.tar.xz
gpgv --keyring ./wine-key.gpg --status-fd 1 sha512sums.asc
```

## Інструменти

- PASS. Системний Bison 2.3 не відповідає мінімуму 3.0 з `configure.ac:256`. Команда `/opt/homebrew/opt/bison/bin/bison --version` підтвердила [Bison 3.8.2](https://formulae.brew.sh/formula/bison). Для збірки поставити його каталог першим у PATH.
- PASS. [mingw-w64 14.0.0_3](https://formulae.brew.sh/formula/mingw-w64) обрано за `README.md:68–72` і `configure.ac:425–435`. Команди `i686-w64-mingw32-gcc --version` та `x86_64-w64-mingw32-gcc --version` показали GCC 16.2.0. Перевірку створених PE виконати на етапі 2.
- `flex --version` показала 2.6.4, `make --version` — GNU Make 3.81.
- Для всіх дев’яти пакетів у lock-файлі перевірено `INSTALL_RECEIPT.json` (homebrew/core, bottle), URL власного пакета в `sbom.spdx.json` та SHA-256 відповідного архіву через Python hashlib. Винятки з початкового списку Homebrew API — xz 5.8.4 із кешу та GMP 6.3.0 з попередньої macOS. Архів GMP отримано за URL із SBOM через `curl -fsSL`, сума збігається. Перевірялися архіви, цілісність кожного встановленого файла після переміщення Homebrew окремо не оцінювали. Для готових пакетів власні build flags не застосовувалися.
- Наступний крок — локальні RED → GREEN для скриптів, аудит джерел і збірка в окремому обліковому записі.

## Steam та гра

**NOT TESTED.** [Valve](https://store.steampowered.com/about/) посилається на [інсталятор Windows](https://cdn.akamai.steamstatic.com/client/installer/SteamSetup.exe). На етапі 3 повторно перевірити посилання, Authenticode та SHA-256. Окремо перевірити CEF, зв’язок клієнта зі Steam WebHelper, Library й оновлення. [Повідомлення на форумі CodeWeavers](https://www.codeweavers.com/support/forums/general/?t=27%3Bmhl%3D363622%3Bmsg%3D363622) описує збій зв’язку на іншій версії macOS. Для цільового Mac потрібне власне відтворення.

Для [Counter-Strike, AppID 10](https://store.steampowered.com/app/10/CounterStrike/) перевірити GoldSrc/OpenGL спочатку на локальній карті після проходження етапів Wine і Steam. Сумісність і VAC залишаються неперевіреними. [CodeWeavers](https://www.codeweavers.com/crossover/source) публікує вихідні файли CrossOver 26.3.0. Перший експеримент використовує Wine без патчів.
