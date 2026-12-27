import AppKit
import Darwin

struct WineSession {
    let prefix: URL
    let wine: URL

    private var lock: URL? {
        var info = stat()
        guard stat(prefix.path, &info) == 0, info.st_uid == getuid() else { return nil }
        // Wine 11 формує ім’я каталогу за пристроєм та inode профілю.
        let key = String(format: "%llx-%llx", UInt64(UInt32(bitPattern: info.st_dev)), info.st_ino)
        return URL(fileURLWithPath: "/tmp/.wine-\(getuid())/server-\(key)/lock")
    }

    static func owner(lock: URL) -> pid_t? {
        let fd = open(lock.path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW)
        guard fd >= 0 else { return nil }
        defer { close(fd) }
        var info = stat()
        guard fstat(fd, &info) == 0, info.st_uid == getuid(), (info.st_mode & S_IFMT) == S_IFREG else { return nil }
        var query = flock()
        query.l_type = Int16(F_WRLCK)
        query.l_whence = Int16(SEEK_SET)
        query.l_len = 1
        guard fcntl(fd, F_GETLK, &query) == 0 else { return nil }
        if query.l_type == F_UNLCK { return 0 }
        return query.l_pid > 1 ? query.l_pid : nil
    }

    static func observe(lock: URL, finished: @escaping () -> Void) -> DispatchSourceProcess? {
        guard let pid = owner(lock: lock), pid > 1 else { return nil }
        let source = DispatchSource.makeProcessSource(identifier: pid, eventMask: .exit, queue: .global(qos: .utility))
        source.setEventHandler(handler: finished)
        source.activate()
        guard owner(lock: lock) == pid else {
            source.cancel()
            return nil
        }
        return source
    }

    func matches(_ data: Data) -> Bool {
        guard data.count > 4 else { return false }
        let argc = data.withUnsafeBytes { $0.loadUnaligned(as: Int32.self) }
        guard argc > 0 else { return false }
        let parts = data.dropFirst(4).split(separator: 0, omittingEmptySubsequences: false)
        let runtime = wine.deletingLastPathComponent().deletingLastPathComponent()
            .appendingPathComponent("lib/wine/x86_64-unix/wine").resolvingSymlinksInPath()
        guard let exe = parts.first, !exe.isEmpty,
              exe.elementsEqual(runtime.path.utf8) || exe.elementsEqual(wine.path.utf8)
        else { return false }
        let args = parts.dropFirst().drop(while: { $0.isEmpty })
        let env = args.dropFirst(Int(argc)).drop(while: { $0.isEmpty }).prefix(while: { !$0.isEmpty })
        let key = "WINEPREFIX=".utf8
        guard let entry = env.first(where: { $0.starts(with: key) }),
              let path = String(bytes: entry.dropFirst(key.count), encoding: .utf8), path.hasPrefix("/")
        else { return false }
        var expected = stat(), actual = stat()
        guard stat(prefix.path, &expected) == 0, expected.st_uid == getuid(),
              (expected.st_mode & S_IFMT) == S_IFDIR, stat(path, &actual) == 0 else { return false }
        return actual.st_dev == expected.st_dev && actual.st_ino == expected.st_ino
    }

    private func identity(_ pid: pid_t) -> UInt64? {
        var info = proc_bsdinfo()
        let size = Int32(MemoryLayout<proc_bsdinfo>.size)
        guard proc_pidinfo(pid, PROC_PIDTBSDINFO, 0, &info, size) == size,
              info.pbi_uid == getuid() else { return nil }
        var mib: [Int32] = [CTL_KERN, KERN_PROCARGS2, pid]
        var length = Int(sysconf(_SC_ARG_MAX))
        guard length > 0 else { return nil }
        var bytes = Data(count: length)
        let result = bytes.withUnsafeMutableBytes { sysctl(&mib, 3, $0.baseAddress, &length, nil, 0) }
        guard result == 0, length <= bytes.count, matches(bytes.prefix(length)) else { return nil }
        return info.pbi_start_tvsec * 1_000_000 + info.pbi_start_tvusec
    }

    private static let helpers: Set<String> = [
        #"c:\windows\system32\explorer.exe"#, #"c:\windows\system32\winedevice.exe"#,
        #"c:\windows\system32\services.exe"#, #"c:\windows\system32\plugplay.exe"#,
        #"c:\windows\system32\svchost.exe"#, #"c:\windows\system32\rpcss.exe"#
    ]

    func clean(rows: String, owner: () -> pid_t?, identity: (pid_t) -> UInt64?, send: (pid_t) -> Void) {
        guard owner() == 0 else { return }
        for row in rows.split(separator: "\n") {
            let fields = row.split(maxSplits: 2, whereSeparator: { $0.isWhitespace })
            guard fields.count == 3, uid_t(fields[0]) == getuid(),
                  let pid = pid_t(fields[1]), pid > 1 else { continue }
            let name = fields[2].lowercased()
            guard Self.helpers.contains(name),
                  let start = identity(pid), owner() == 0, identity(pid) == start else { continue }
            send(pid)
        }
    }

    func hasGame(rows: String, belongs: (pid_t) -> Bool) -> Bool {
        rows.split(separator: "\n").contains { row in
            let fields = row.split(maxSplits: 2, whereSeparator: { $0.isWhitespace })
            guard fields.count == 3, uid_t(fields[0]) == getuid(),
                  let pid = pid_t(fields[1]), pid > 1 else { return false }
            let name = fields[2].lowercased().split(whereSeparator: { $0 == "/" || $0 == "\\" }).last
            return (name == "hl.exe" || name == "cs2.exe") && belongs(pid)
        }
    }

    func gameRunning() -> Bool {
        guard let rows = processRows() else { return true }
        return hasGame(rows: rows, belongs: { identity($0) != nil })
    }

    private func processRows() -> String? {
        let ps = Process(), pipe = Pipe()
        ps.executableURL = URL(fileURLWithPath: "/bin/ps")
        ps.arguments = ["-axww", "-o", "uid=,pid=,comm="]
        ps.standardOutput = pipe
        guard (try? ps.run()) != nil else { return nil }
        let rows = pipe.fileHandleForReading.readDataToEndOfFile()
        ps.waitUntilExit()
        guard ps.terminationStatus == 0 else { return nil }
        return String(decoding: rows, as: UTF8.self)
    }

    func cleanup() {
        guard let lock, Self.owner(lock: lock) == 0 else { return }
        guard let rows = processRows() else { return }
        clean(rows: rows, owner: { Self.owner(lock: lock) },
              identity: identity, send: { _ = kill($0, SIGTERM) })
    }

    func watch(finished: @escaping () -> Void = {}) -> DispatchSourceProcess? {
        guard let lock else { return nil }
        let source = Self.observe(lock: lock) {
            cleanup()
            finished()
        }
        if source == nil { cleanup() }
        return source
    }
}

@MainActor final class SessionDelegate: NSObject, NSApplicationDelegate {
    private let reopen: () -> Void

    init(reopen: @escaping () -> Void) {
        self.reopen = reopen
    }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        if !flag { reopen() }
        return false
    }
}
