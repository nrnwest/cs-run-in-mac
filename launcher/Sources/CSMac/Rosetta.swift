import AppKit

@MainActor enum Rosetta {
    static func ensure(probe: () async throws -> Bool, confirm: () -> Bool,
                       install: () async throws -> Int32) async throws {
        if try await probe() { return }
        try Task.checkCancellation()
        guard confirm() else { throw CancellationError() }
        try Task.checkCancellation()
        let status = try await install()
        try Task.checkCancellation()
        guard try await probe() else {
            throw Failure(status == 0
                ? "Rosetta поки не працює. Перезапустіть CS Mac. Якщо помилка повториться, перевірте сумісність версії macOS із Rosetta."
                : "Не вдалося встановити Rosetta (код \(status)). Перевірте інтернет і знову відкрийте CS Mac. Якщо Mac керується організацією, зверніться до адміністратора.")
        }
    }

    static func prepare(report: Report) async throws {
        let runner = ProcessRunner()
        try await ensure(probe: {
            let check = Command(executable: URL(fileURLWithPath: "/usr/bin/arch"),
                                args: ["-x86_64", "/usr/bin/true"], env: [:])
            return try await runner.run(check, timeout: 15).status == 0
        }, confirm: confirmInstall, install: {
            report("Встановлюємо Rosetta від Apple…", nil)
            let command = Command(executable: URL(fileURLWithPath: "/usr/sbin/softwareupdate"),
                                  args: ["--install-rosetta"], env: ["PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "LC_ALL": "C"])
            return try await runner.run(command, timeout: 600, input: .licenseAccepted).status
        })
    }

    static func dialog(language: String) -> NSAlert {
        let uk = language.hasPrefix("uk")
        let alert = NSAlert()
        alert.messageText = uk ? "Встановити Rosetta для запуску Steam?" : "Install Rosetta to start Steam?"
        alert.informativeText = uk
            ? "Wine потребує Rosetta на Mac із чипом Apple. macOS завантажить її з Apple через інтернет. Натискаючи «Погоджуюсь і встановлюю», ви підтверджуєте, що прочитали й приймаєте умови ліцензії Apple на Rosetta."
            : "Wine needs Rosetta on Apple silicon. macOS will download it from Apple. By choosing Agree and Install, you confirm that you have read and agree to the Apple software license terms for Rosetta."
        let accept = alert.addButton(withTitle: uk ? "Погоджуюсь і встановлюю" : "Agree and Install")
        accept.keyEquivalent = ""
        alert.addButton(withTitle: uk ? "Скасувати" : "Cancel").keyEquivalent = "\u{1b}"
        alert.addButton(withTitle: uk ? "Умови ліцензії Apple" : "Apple License Terms")
        return alert
    }

    static func confirmInstall() -> Bool {
        let alert = dialog(language: Locale.preferredLanguages.first ?? "en")
        NSApp.activate(ignoringOtherApps: true)
        while !Task.isCancelled {
            switch alert.runModal() {
            case .alertFirstButtonReturn: return true
            case .alertThirdButtonReturn:
                NSWorkspace.shared.open(URL(string: "https://www.apple.com/legal/sla/")!)
            default: return false
            }
        }
        return false
    }
}
