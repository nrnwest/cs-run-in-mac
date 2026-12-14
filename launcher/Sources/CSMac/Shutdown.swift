import AppKit

@MainActor
struct Shutdown {
    let builder: CommandBuilder
    let bridge: String
    let run: (Command, TimeInterval) async throws -> Int32

    static func confirmQuit(_ game: Bool) -> Bool {
        let alert = NSAlert()
        alert.messageText = game ? "Гра ще працює" : "Не вдалося перевірити, чи гра працює"
        alert.informativeText = "Вихід закриє гру й Steam. Незбережений прогрес можна втратити."
        alert.addButton(withTitle: "Скасувати")
        alert.addButton(withTitle: "Завершити гру й Steam")
        NSApp.activate(ignoringOtherApps: true)
        return alert.runModal() == .alertSecondButtonReturn
    }

    private func request(_ action: String) async throws -> Int32 {
        try await run(builder.wine(["C:\\" + bridge, action]), action == "game-status" ? 5 : 24)
    }

    private func server(_ option: String, _ timeout: TimeInterval) async throws -> Int32 {
        let path = builder.runtime.binary.deletingLastPathComponent().appendingPathComponent("wineserver")
        return try await run(Command(executable: path, args: [option], env: builder.wine([]).env), timeout)
    }

    func stop(confirm: (Bool) -> Bool) async throws -> Bool {
        var approved = false
        let status = try await request("shutdown")
        if status != 0 && status != 21 {
            guard confirm(status == 20) else { return false }
            approved = true
            _ = try await request("shutdown-confirmed")
        }
        if try await server("-w", 6) == 0 { return true }
        if !approved {
            let game = try await request("game-status")
            if game != 0 && !confirm(game == 20) { return false }
        }
        _ = try await run(builder.wine(["wineboot", "-k", "-s"]), 6)
        if try await server("-w", 4) == 0 { return true }
        _ = try await server("-k", 14)
        guard try await server("-w", 5) == 0 else {
            throw Failure("Wine ще працює. Повторіть вихід із CS Mac.")
        }
        return true
    }
}
