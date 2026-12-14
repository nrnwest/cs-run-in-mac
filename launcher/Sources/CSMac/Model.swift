import Foundation

typealias Report = @MainActor (String, Double?) -> Void

@MainActor final class LauncherModel {
    private let installed: () -> Bool
    private let check: () async throws -> Void
    private let prepare: (@escaping Report) async throws -> Void
    private let handoff: (Bool) async throws -> Void
    private(set) var busy = false
    var report: Report = { _, _ in }

    init(installed: @escaping () -> Bool, check: @escaping () async throws -> Void,
         prepare: @escaping (@escaping Report) async throws -> Void,
         handoff: @escaping (Bool) async throws -> Void) {
        self.installed = installed
        self.check = check
        self.prepare = prepare
        self.handoff = handoff
    }

    func start(hide: () -> Void) async throws {
        guard !busy else { return }
        busy = true
        defer { busy = false }
        try await check()
        if !installed() {
            try await prepare(report)
            hide()
            try await handoff(true)
            guard installed() else { throw Failure("Встановлення Steam не завершено. Залиште типовий шлях.") }
        } else {
            hide()
        }
        try await handoff(false)
    }
}
