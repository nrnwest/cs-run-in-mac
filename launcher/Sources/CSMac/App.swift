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

    private lazy var service = SteamService(builder: CommandBuilder(runtime: runtime, prefix: prefix))
    private var opening: Task<Void, Never>?
    private var quitting = false

    static func main() {
        let app = NSApplication.shared
        let delegate = Launcher()
        app.setActivationPolicy(.regular)
        app.delegate = delegate
        withExtendedLifetime(delegate) { app.run() }
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        DistributedNotificationCenter.default().addObserver(self, selector: #selector(activateWine(_:)),
            name: Notification.Name("WineAppWillActivateNotification"), object: nil,
            suspensionBehavior: .deliverImmediately)
        let menu = NSMenu()
        let application = NSMenu()
        application.addItem(withTitle: "Quit CS Mac", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        let item = NSMenuItem()
        menu.addItem(item)
        item.submenu = application
        NSApp.mainMenu = menu
        open()
    }

    private func open() {
        guard !quitting, opening == nil else { return }
        opening = Task {
            await launch()
            opening = nil
        }
    }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        if flag { panel?.makeKeyAndOrderFront(nil) } else { open() }
        return false
    }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        guard !quitting else { return .terminateLater }
        quitting = true
        opening?.cancel()
        Task {
            await opening?.value
            var ok = !service.startedWine
            do {
                if !ok {
                    try service.validatePrefix()
                    try service.stageBridge()
                    let runner = service.runner
                    let shutdown = Shutdown(builder: service.builder, bridge: service.bridge.lastPathComponent) {
                        try await runner.run($0, timeout: $1).status
                    }
                    ok = try await shutdown.stop(confirm: Shutdown.confirmQuit)
                }
            } catch {
                NSApp.activate(ignoringOtherApps: true)
                NSAlert(error: error).runModal()
            }
            if ok { service.cleanup() } else { quitting = false }
            sender.reply(toApplicationShouldTerminate: ok)
        }
        return .terminateLater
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
        let service = self.service
        handedOff = false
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
                panel = nil
            }
        } catch {
            panel?.orderOut(nil)
            panel = nil
            guard !quitting else { return }
            let alert = NSAlert(error: error)
            NSApp.activate(ignoringOtherApps: true)
            alert.runModal()
        }
    }
}
