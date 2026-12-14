import Foundation
import Combine

enum Action { case install, open, game }
enum State: Equatable { case notInstalled, installing, ready, requesting, error(String) }
typealias Report = @MainActor (String, Double?) -> Void

@MainActor final class LauncherModel: ObservableObject {
    @Published private(set) var state: State
    @Published private(set) var status = ""
    @Published private(set) var progress: Double?
    @Published var confirm = false
    @Published private(set) var busy = false
    private let installed: () -> Bool
    private let check: () async throws -> Void
    private let perform: (Action, @escaping Report) async throws -> Void

    init(installed: @escaping () -> Bool, check: @escaping () async throws -> Void,
         perform: @escaping (Action, @escaping Report) async throws -> Void) {
        self.installed = installed
        self.check = check
        self.perform = perform
        state = installed() ? .ready : .notInstalled
    }

    var hasSteam: Bool { installed() }

    func start(_ action: Action, approved: Bool = false) async {
        guard !busy else { return }
        if action == .install && (!approved || installed()) { return }
        if action != .install && !installed() {
            state = .notInstalled
            status = "Спочатку встановіть Steam."
            return
        }
        busy = true
        state = action == .install ? .installing : .requesting
        status = "Перевіряю Wine…"
        defer { busy = false; progress = nil }
        do {
            try await check()
            try await perform(action) { [weak self] label, fraction in
                self?.status = label
                self?.progress = fraction
            }
            guard installed() else { throw Failure("Steam не встановлено за типовим шляхом.") }
            state = .ready
            status = action == .install ? "Steam готовий до запуску." : "Команду передано Steam."
        } catch {
            status = error.localizedDescription
            state = .error(status)
        }
    }
}

extension LauncherModel {
    var canInstall: Bool { !busy && !hasSteam }
    var canLaunch: Bool { !busy && hasSteam }
}
