import Foundation

final class Download: NSObject, URLSessionDownloadDelegate, @unchecked Sendable {
    let report: Report
    private var completion: CheckedContinuation<URL, Error>?
    init(_ report: @escaping Report) { self.report = report }

    func fetch(_ url: URL) async throws -> URL {
        let session = URLSession(configuration: .ephemeral, delegate: self, delegateQueue: nil)
        defer { session.invalidateAndCancel() }
        let task = session.downloadTask(with: url)
        return try await withTaskCancellationHandler {
            try await withCheckedThrowingContinuation { continuation in
                completion = continuation
                task.resume()
            }
        } onCancel: { task.cancel() }
    }

    func urlSession(_ session: URLSession, task: URLSessionTask, didCompleteWithError error: Error?) {
        completion?.resume(throwing: error ?? Failure("Помилка завантаження Steam."))
        completion = nil
    }

    func urlSession(_ session: URLSession, task: URLSessionTask,
                    willPerformHTTPRedirection response: HTTPURLResponse,
                    newRequest request: URLRequest, completionHandler: @escaping (URLRequest?) -> Void) {
        completionHandler(request.url?.scheme == "https" ? request : nil)
    }

    func urlSession(_ session: URLSession, downloadTask: URLSessionDownloadTask,
                    didFinishDownloadingTo location: URL) {
        guard let response = downloadTask.response as? HTTPURLResponse,
              response.statusCode == 200, response.url?.scheme == "https",
              downloadTask.countOfBytesReceived <= 64 * 1024 * 1024 else { return }
        let file = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        do {
            try FileManager.default.moveItem(at: location, to: file)
            completion?.resume(returning: file)
        } catch { completion?.resume(throwing: error) }
        completion = nil
    }

    func urlSession(_ session: URLSession, downloadTask: URLSessionDownloadTask, didWriteData bytes: Int64,
                    totalBytesWritten total: Int64, totalBytesExpectedToWrite size: Int64) {
        if total > 64 * 1024 * 1024 { downloadTask.cancel(); return }
        let value = Self.progress(total: total, size: size)
        Task { @MainActor in report(value.label, value.fraction) }
    }

    static func progress(total: Int64, size: Int64) -> (label: String, fraction: Double?) {
        let fraction = size > 0 ? min(1, Double(total) / Double(size)) : nil
        let label = fraction.map { "Завантажую Steam… " + String(Int($0 * 100)) + "%" }
            ?? "Завантажую Steam… " + ByteCountFormatter.string(fromByteCount: total, countStyle: .file)
        return (label, fraction)
    }
}

final class SteamService {
    let builder: CommandBuilder
    let runner = ProcessRunner()
    let identifier = UUID().uuidString
    var bridge: URL { disk.appendingPathComponent(identifier + ".exe") }
    var setup: URL { disk.appendingPathComponent(identifier + ".setup.exe") }
    private var staged = [URL]()
    private var watcher: DispatchSourceProcess?
    private var session: WineSession { WineSession(prefix: prefix, wine: builder.runtime.binary) }
    private(set) var startedWine = false

    init(builder: CommandBuilder) { self.builder = builder }

    func cleanup() {
        watcher?.cancel()
        watcher = nil
        if startedWine { session.cleanup() }
        for url in staged { try? fm.removeItem(at: url) }
        staged.removeAll()
    }
    let fm = FileManager.default
    var prefix: URL { builder.prefix }
    var disk: URL { prefix.appendingPathComponent("drive_c") }
    var installed: Bool {
        fm.isReadableFile(atPath: disk.appendingPathComponent("Program Files (x86)/Steam/steam.exe").path)
    }

    static func limit(_ root: URL) throws {
        let fm = FileManager.default
        let drives = root.appendingPathComponent("dosdevices")
        let disk = root.appendingPathComponent("drive_c")
        let users = disk.appendingPathComponent("users")
        let issue = Failure("Не вдалося перевірити диски Wine.")
        func link(_ url: URL) throws -> Bool {
            try url.resourceValues(forKeys: [.isSymbolicLinkKey]).isSymbolicLink == true
        }
        for folder in [root, drives, disk, users] {
            if try link(folder) { throw issue }
        }
        let c = drives.appendingPathComponent("c:")
        guard try link(c), c.resolvingSymlinksInPath().path == disk.resolvingSymlinksInPath().path
        else { throw issue }
        for item in try fm.contentsOfDirectory(at: drives, includingPropertiesForKeys: nil)
            where item.lastPathComponent != "c:" {
            guard try link(item) else { throw issue }
            if unlink(item.path) != 0 { throw issue }
        }
        for user in try fm.contentsOfDirectory(at: users, includingPropertiesForKeys: nil) {
            if try link(user) { throw issue }
            if !user.hasDirectoryPath { continue }
            for item in try fm.contentsOfDirectory(at: user, includingPropertiesForKeys: nil) {
                if try link(item), !item.resolvingSymlinksInPath().path.hasPrefix(disk.resolvingSymlinksInPath().path + "/") {
                    if unlink(item.path) != 0 { throw issue }
                    try fm.createDirectory(at: item, withIntermediateDirectories: false)
                }
            }
        }
    }

    static func verify(_ file: URL, hash: String, tool: URL) async throws {
        guard try digest(file) == hash else { throw Failure("SHA-256 SteamSetup не збігається. Перевірте оновлення CS Mac.") }
        let command = Command(executable: tool, args: ["verify", "-CAfile", "/etc/ssl/cert.pem", "-in", file.path],
                              env: ["PATH": "/usr/bin:/bin", "LC_ALL": "C"])
        let result = try await ProcessRunner().run(command, capture: true)
        guard result.status == 0, result.output.contains("Subject: CN=Valve Corp.,") else {
            throw Failure("Не вдалося перевірити підпис Valve. Перевірте мережу та дату на Mac.")
        }
    }

    func validatePrefix() throws {
        let base = prefix.deletingLastPathComponent()
        try fm.createDirectory(at: base, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700])
        for url in [base, prefix, disk] where (try? fm.destinationOfSymbolicLink(atPath: url.path)) != nil {
            throw Failure("Каталог CS Mac містить неочікуване посилання.")
        }
    }

    func prepare(report: @escaping Report) async throws {
        let runtime = builder.runtime
        let spec = try JSONDecoder().decode([String:String].self, from: Data(contentsOf: runtime.resources.appendingPathComponent("steam.json")))
        guard let hash = spec["sha256"], let url = URL(string: spec["url"] ?? ""),
              url.scheme == "https", url.host == "cdn.akamai.steamstatic.com" else {
            throw Failure("Не вдалося перевірити адресу Steam.")
        }
        await report("Завантажую Steam з сервера Valve…", nil)
        let file = try await Download(report).fetch(url)
        defer { try? fm.removeItem(at: file) }
        await report("Перевіряю SHA-256 і підпис Valve…", nil)
        try await Self.verify(file, hash: hash, tool: runtime.verifier)
        await report("Налаштовую окремий каталог Wine…", nil)
        startedWine = true
        try await execute(builder.wine(["wineboot", "-i"]))
        try Self.limit(prefix)
        try fm.copyItem(at: file, to: setup)
        staged.append(setup)
        guard try digest(setup) == hash else { throw Failure("Пошкоджено копію SteamSetup.") }
    }

    func stageBridge() throws {
        if staged.contains(bridge) == false {
            let resource = builder.runtime.resources.appendingPathComponent("steam-bridge.exe")
            try fm.copyItem(at: resource, to: bridge)
            staged.append(bridge)
        }
        let source = builder.runtime.resources.appendingPathComponent("steam-bridge.exe")
        guard try digest(source) == digest(bridge) else { throw Failure("Пошкоджено компонент запуску.") }
    }

    func updateGraphics() async throws {
        let source = builder.runtime.resources.appendingPathComponent("runtime/lib/wine/x86_64-windows")
        guard fm.fileExists(atPath: source.appendingPathComponent("winemetal.dll").path) else { return }
        let target = disk.appendingPathComponent("windows/system32")
        let issue = Failure("Не вдалося оновити графічні модулі Wine. Закрийте Steam і повторіть запуск.")
        let modules = ["d3d11.dll", "dxgi.dll", "d3d10core.dll", "winemetal.dll"]
        func matches() throws -> Bool {
            let directory = disk.resolvingSymlinksInPath().appendingPathComponent("windows/system32")
            guard target.resolvingSymlinksInPath().path == directory.path else { throw issue }
            var current = true
            for name in modules {
                let file = target.appendingPathComponent(name)
                guard (try? fm.destinationOfSymbolicLink(atPath: file.path)) == nil
                else { throw issue }
                let expected = try digest(source.appendingPathComponent(name))
                if (try? digest(file)) != expected { current = false }
            }
            return current
        }
        if try matches() { return }
        startedWine = true
        try await execute(builder.wine(["wineboot", "-u"]))
        try Self.limit(prefix)
        guard try matches() else { throw issue }
    }

    func handoff(installing: Bool) async throws {
        defer {
            if startedWine {
                watcher?.cancel()
                watcher = session.watch()
            }
        }
        let first = !staged.contains(bridge)
        if first { try await updateGraphics() }
        try stageBridge()
        startedWine = true
        if first {
            try await execute(builder.wine(["C:\\" + bridge.lastPathComponent, "fonts"]))
        }
        try await execute(builder.wine(["C:\\" + bridge.lastPathComponent, installing ? "install" : "open"]))
    }

    private func execute(_ command: Command) async throws {
        let result = try await runner.run(command)
        switch result.status {
        case 0: return
        case 10: throw Failure("Не вдалося налаштувати шрифти Wine.")
        case 13: throw Failure("Встановлення Steam перервано.")
        case 14: throw Failure("Вікно інсталятора Steam не з’явилося.")
        case 15: throw Failure("Steam ще не показав вікно. Перевірте, чи триває оновлення Steam.")
        default: throw Failure("Wine завершився з кодом \(result.status).")
        }
    }
}
