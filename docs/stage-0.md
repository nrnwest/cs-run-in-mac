# Етап 0. Перевірка середовища 2026-12-13

У звіті `$WORK` позначає тимчасовий каталог відповідного тесту.

**PASS.** Rosetta працює. Власник створив стандартний обліковий запис і підтвердив межі доступу до контрольних файлів. Для експериментів використовувати цей обліковий запис без iCloud, SSH-ключів, робочих репозиторіїв і токенів.

## Початкова перевірка

| Статус | Команда | Спостереження |
|---|---|---|
| PASS | `sw_vers`, `uname -m`, `sysctl -n machdep.cpu.brand_string hw.model` | macOS 27.2.1 (26B131), arm64, Apple M4 Pro, Mac16,11 |
| PASS | `xcode-select -p`, `pkgutil --pkg-info com.apple.pkg.CLTools_Executables` | Активні /Library/Developer/CommandLineTools, 27.2.0.0.1792721180 |
| PASS | `clang --version`, `swift --version`, `xcrun --sdk macosx --show-sdk-version` | Apple clang 21.0.0, Swift 6.4.2, SDK 27.2 |
| PASS | `DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer xcodebuild -version`, `DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer xcrun --sdk macosx --show-sdk-version` | Xcode 27.2 (27B52), SDK 27.2. З активними CLT команда `xcodebuild -version` вимагає Xcode. |
| PASS | `csrutil status`, `spctl --status` | SIP та Gatekeeper увімкнені. |
| FAIL | `id`, `dscl . -list /Users UniqueID \| awk '$2>=500 && $2<65000'` | Єдиний знайдений користувач у цьому діапазоні належить до admin. |
| FAIL | `pkgutil --pkg-info com.apple.pkg.RosettaUpdateAuto`, `file /usr/bin/uname /usr/bin/true`, `arch -x86_64 /usr/bin/uname -m`, `arch -x86_64 /usr/bin/true` | Квитанцію Rosetta не знайдено. Обидва файли містять x86_64. Обидва запуски дали Bad CPU type in executable. Повторний запуск uname поза sandbox дав ту саму помилку. |

## Повторна перевірка

1. PASS. Після [встановлення Rosetta](https://support.apple.com/en-us/102527) команда `pkgutil --pkg-info com.apple.pkg.RosettaUpdateAuto` показала версію 1.0.0.0.1793943009. Команда `arch -x86_64 /usr/bin/uname -m` повернула `x86_64`. Обидва запуски, включно з `arch -x86_64 /usr/bin/true`, завершилися з кодом 0. Wine має статус NOT TESTED.
2. PASS для перевірки груп. `id steamtest` показала UID 502 без членства в admin. Поточна сесія належить іншому користувачу. Перевірка доступу має статус PASS за результатом власника. У каталозі `$WORK` (0755) підготовлено два синтетичні файли поточного користувача. Команда для перевірки власником `sudo -u steamtest /bin/cat $WORK/{allowed,private}`. Власник отримав `control` для `allowed` (0644) і `Permission denied` для `private` (0600).
3. [Apple описує успадкування App Sandbox](https://developer.apple.com/library/archive/documentation/Miscellaneous/Reference/EntitlementKeyReference/Chapters/EnablingAppSandbox.html) через `com.apple.security.app-sandbox` і `com.apple.security.inherit` для дочірньої цілі. Успадковуються статичні права. Коли буде доступний runtime, повторити контрольні перевірки з дочірніх процесів Wine. Статус NOT TESTED. Wine prefix сам по собі не ізолює процеси.
