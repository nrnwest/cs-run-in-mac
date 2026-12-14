import AppKit

@main @MainActor
final class Launcher: NSObject, NSApplicationDelegate {
    private let prefix = FileManager.default.homeDirectoryForCurrentUser
        .appendingPathComponent("Library/Application Support/CS Mac/prefix")
    private let runtime = RuntimeLocator(resources: Bundle.main.resourceURL ?? Bundle.main.bundleURL)
    private var panel: NSWindow?
    private var handedOff = false
    private let status = NSTextField(labelWithString: "")
    private let progress = NSProgressIndicator()

    static func main() {
        let app = NSApplication.shared
        let delegate = Launcher()
        app.setActivationPolicy(.accessory)
        app.delegate = delegate
        withExtendedLifetime(delegate) { app.run() }
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        DistributedNotificationCenter.default().addObserver(self, selector: #selector(activateWine(_:)),
            name: Notification.Name("WineAppWillActivateNotification"), object: nil,
            suspensionBehavior: .deliverImmediately)
        Task { await launch() }
    }

    @objc private func activateWine(_ note: Notification) {
        guard handedOff, let info = note.userInfo,
              info["ActivatingAppPrefix"] as? String == prefix.path,
              let pid = info["ActivatingAppPID"] as? NSNumber,
              let app = NSRunningApplication(processIdentifier: pid.int32Value),
              let executable = app.executableURL?.resolvingSymlinksInPath().path,
              executable.hasPrefix(runtime.resources.resolvingSymlinksInPath().path + "/runtime/") else { return }
        if #available(macOS 14, *) { NSApp.yieldActivation(to: app) }
        app.activate(options: [])
    }

    private func update(_ text: String, _ amount: Double?) {
        guard !handedOff else { return }
        if panel == nil {
            let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 400, height: 92),
                                  styleMask: [.titled], backing: .buffered, defer: false)
            window.title = "CS Mac"
            status.frame = NSRect(x: 20, y: 49, width: 360, height: 23)
            progress.frame = NSRect(x: 20, y: 20, width: 360, height: 18)
            progress.maxValue = 1
            window.contentView?.addSubview(status)
            window.contentView?.addSubview(progress)
            window.center()
            window.makeKeyAndOrderFront(nil)
            panel = window
        }
        status.stringValue = text
        progress.isIndeterminate = amount == nil
        if let amount { progress.doubleValue = amount } else { progress.startAnimation(nil) }
    }

    private func launch() async {
        let service = SteamService(builder: CommandBuilder(runtime: runtime, prefix: prefix))
        let model = LauncherModel(installed: { service.installed }, check: { [runtime] in
            guard getuid() != 0, getuid() == geteuid(), ProcessInfo.processInfo.environment["SUDO_USER"] == nil
            else { throw Failure("Запустіть застосунок без sudo.") }
            try await Task.detached { try runtime.check() }.value
            let check = try await ProcessRunner().run(Command(executable: URL(fileURLWithPath: "/usr/bin/arch"),
                                                              args: ["-x86_64", "/usr/bin/true"], env: [:]))
            guard check.status == 0 else { throw Failure("Для запуску Wine потрібна Rosetta.") }
            try service.validatePrefix()
        }, prepare: service.prepare, handoff: service.handoff)
        model.report = { [weak self] label, value in self?.update(label, value) }
        do {
            try await model.start {
                handedOff = true
                panel?.orderOut(nil)
            }
        } catch {
            panel?.orderOut(nil)
            let alert = NSAlert(error: error)
            NSApp.activate(ignoringOtherApps: true)
            alert.runModal()
        }
        service.cleanup()
        NSApp.terminate(nil)
    }
}
