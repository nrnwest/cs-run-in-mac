import AppKit
import XCTest
@testable import CSMac

final class WineSessionTests: XCTestCase {
    let root = FileManager.default.temporaryDirectory.appendingPathComponent("Session " + UUID().uuidString)
    var prefix: URL { root.appendingPathComponent("Steam profile") }
    var wine: URL { root.appendingPathComponent("bin/wine") }
    var session: WineSession { WineSession(prefix: prefix, wine: wine) }

    override func setUpWithError() throws {
        try FileManager.default.createDirectory(at: prefix, withIntermediateDirectories: true)
    }

    override func tearDownWithError() throws {
        try FileManager.default.removeItem(at: root)
    }

    func testActiveGame() {
        let session = WineSession(prefix: root, wine: root)
        let rows = "\(getuid()) 20 C:\\Games\\Half-Life\\hl.exe\n\(getuid()) 21 C:\\Steam\\steam.exe"
        XCTAssertTrue(session.hasGame(rows: rows, belongs: { $0 == 20 }))
        XCTAssertFalse(session.hasGame(rows: rows, belongs: { $0 == 21 }))
    }

    func testExactProfileAndRuntime() {
        let path = root.appendingPathComponent("lib/wine/x86_64-unix/wine").path
        let env = "WINEPREFIX=" + prefix.path
        func matches(_ exe: String, _ arg: String, _ variable: String) -> Bool {
            var bytes = Data()
            withUnsafeBytes(of: Int32(1)) { bytes.append(contentsOf: $0) }
            bytes.append(Data("\(exe)\0\0\(arg)\0\(variable)\0".utf8))
            return session.matches(bytes)
        }
        XCTAssertTrue(matches(path, "wine", env))
        XCTAssertTrue(matches(path, "wine" + String(repeating: "\0", count: 100), env))
        XCTAssertFalse(matches(path, "wine" + String(repeating: "\0", count: 100), env + "-other"))
        XCTAssertFalse(matches(path, "wine", env + "-other"))
        XCTAssertFalse(matches(path, env, "HOME=/tmp"))
        XCTAssertFalse(matches("/tmp/wine", "wine", env))
        XCTAssertFalse(session.matches(Data()))
        let alias = root.appendingPathComponent("alias")
        XCTAssertNoThrow(try FileManager.default.createSymbolicLink(at: alias, withDestinationURL: prefix))
        XCTAssertTrue(matches(path, "wine", "WINEPREFIX=" + alias.path))
        XCTAssertFalse(matches(path, "wine", "WINEPREFIX=" + root.path))
        XCTAssertFalse(matches(path, "wine", "WINEPREFIX=alias"))
    }

    func testSelectiveCleanup() {
        var signals = [pid_t]()
        let rows = """
        \(getuid()) 81 C:\\windows\\system32\\explorer.exe
        \(getuid()) 82 C:\\windows\\system32\\winedevice.exe
        \(getuid()) 83 C:\\windows\\system32\\explorer.exe
        \(getuid()) 84 C:\\windows\\system32\\explorer.exe
        \(getuid()) 85 C:\\games\\cs2.exe
        \(getuid()) 86 C:\\games\\hl.exe
        \(getuid()+1) 87 C:\\windows\\system32\\explorer.exe
        \(getuid()) 88 /tmp/explorer.exe
        \(getuid()) 89 C:\\windows\\system32\\services.exe
        \(getuid()) 90 C:\\windows\\system32\\plugplay.exe
        \(getuid()) 91 C:\\windows\\system32\\svchost.exe
        \(getuid()) 92 C:\\windows\\system32\\rpcss.exe
        """
        for owner: pid_t? in [nil, 23, 0] {
            signals.removeAll()
            session.clean(rows: rows, owner: { owner }, identity: { pid in
                pid == 83 ? nil : UInt64(pid)
            }, send: { signals.append($0) })
            XCTAssertEqual(signals, owner == 0 ? [81,82,84,89,90,91,92] : [])
        }
        signals.removeAll()
        var token: UInt64 = 0
        session.clean(rows: rows, owner: { 0 }, identity: { _ in token += 1; return token },
                      send: { signals.append($0) })
        XCTAssertTrue(signals.isEmpty)
    }

    func testServerExit() throws {
        let lock = root.appendingPathComponent("lock")
        XCTAssertNil(WineSession.owner(lock: lock))
        let child = Process()
        child.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
        child.arguments = ["-I", "-B", "-c", """
        import fcntl,sys
        f=open(sys.argv[1],"w")
        fcntl.lockf(f,fcntl.LOCK_EX,1)
        print("1", flush=True)
        sys.stdin.read()
        """, lock.path]
        let input = Pipe(), output = Pipe()
        child.standardInput = input
        child.standardOutput = output
        try child.run()
        defer { if child.isRunning { child.terminate() } }
        XCTAssertEqual(output.fileHandleForReading.readData(ofLength: 2), Data("1\n".utf8))
        XCTAssertEqual(WineSession.owner(lock: lock), child.processIdentifier)
        let done = expectation(description: "Сервер завершився")
        let watcher = WineSession.observe(lock: lock) { done.fulfill() }
        XCTAssertNotNil(watcher)
        try input.fileHandleForWriting.close()
        wait(for: [done], timeout: 4)
        watcher?.cancel()
        XCTAssertEqual(WineSession.owner(lock: lock), 0)
    }
}

extension WineSessionTests {
    @MainActor func testReopenWhileWaiting() {
        var count = 0
        let delegate = SessionDelegate { count += 1 }
        XCTAssertFalse(delegate.applicationShouldHandleReopen(.shared, hasVisibleWindows: false))
        XCTAssertEqual(count, 1)
        XCTAssertFalse(delegate.applicationShouldHandleReopen(.shared, hasVisibleWindows: true))
        XCTAssertEqual(count, 1)
    }
}
