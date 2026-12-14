import SwiftUI

@main
struct Launcher: App {
    @StateObject private var model: LauncherModel

    init() {
        let home = FileManager.default.homeDirectoryForCurrentUser
        let runtime = RuntimeLocator(resources: Bundle.main.resourceURL ?? Bundle.main.bundleURL)
        let prefix = home.appendingPathComponent("Library/Application Support/CS Mac/prefix")
        let service = SteamService(builder: CommandBuilder(runtime: runtime, prefix: prefix))
        _model = StateObject(wrappedValue: LauncherModel(installed: { service.installed }, check: {
            guard getuid() != 0, getuid() == geteuid(), ProcessInfo.processInfo.environment["SUDO_USER"] == nil
            else { throw Failure("Запустіть застосунок без sudo.") }
            try await Task.detached { try runtime.check() }.value
            let check = try await ProcessRunner().run(Command(executable: URL(fileURLWithPath: "/usr/bin/arch"),
                                                              args: ["-x86_64", "/usr/bin/true"], env: [:]))
            guard check.status == 0 else { throw Failure("Для запуску Wine потрібна Rosetta.") }
        }, perform: { action, report in try await service.run(action, report: report) }))
    }

    var body: some Scene {
        Window("CS Mac", id: "main") {
            VStack(alignment: .leading, spacing: 18) {
                HStack(spacing: 10) {
                    Image(systemName: "gamecontroller.fill").font(.largeTitle).foregroundStyle(.orange)
                    Text("Counter-Strike 1.6").font(.title.bold())
                    Spacer()
                    Text("Wine 11.0").foregroundStyle(.secondary)
                }
                Divider()
                Text(model.status.isEmpty ?
                    (model.hasSteam ? "Виберіть Steam або запустіть гру з бібліотеки." :
                        "Установіть Windows Steam. Потім увійдіть у свій акаунт і завантажте гру.") :
                    model.status)
                    .frame(height: 48, alignment: .leading).textSelection(.enabled)
                if model.busy {
                    if let progress = model.progress { ProgressView(value: progress) }
                    else { ProgressView().progressViewStyle(.linear) }
                }
                HStack {
                    if model.hasSteam {
                        Button("Open Steam") { start(.open) }.disabled(!model.canLaunch)
                        Spacer()
                        Button("Play CS 1.6") { start(.game) }
                            .disabled(!model.canLaunch).keyboardShortcut(.defaultAction)
                    } else {
                        Spacer()
                        Button("Установити Steam") { model.confirm = true }
                            .disabled(!model.canInstall).keyboardShortcut(.defaultAction)
                    }
                }
            }
            .padding(26).frame(width: 470)
            .alert("Завантажити Windows Steam з сервера Valve?", isPresented: $model.confirm) {
                Button("Скасувати", role: .cancel) {}
                Button("Завантажити") { start(.install) }
            } message: {
                Text("CS Mac перевірить підпис і відкриє інсталятор. Залиште типовий шлях. Wine має права вашого користувача.")
            }
        }
        .windowResizability(.contentSize)
    }

    private func start(_ action: Action) {
        Task { await model.start(action, approved: action == .install) }
    }
}
