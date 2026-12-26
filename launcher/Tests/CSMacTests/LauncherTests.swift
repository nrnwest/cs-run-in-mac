import XCTest
@testable import CSMac

final class LauncherTests: XCTestCase {
    let root = FileManager.default.temporaryDirectory.appendingPathComponent("CS test " + UUID().uuidString)
    let fm = FileManager.default

    override func setUpWithError() throws {
        try fm.createDirectory(at: root, withIntermediateDirectories: false)
    }

    override func tearDownWithError() throws {
        try fm.removeItem(at: root)
    }

    func testLocator() throws {
        let locator = RuntimeLocator(resources: root)
        XCTAssertThrowsError(try locator.check())
        try fm.createDirectory(at: locator.binary.deletingLastPathComponent(), withIntermediateDirectories: true)
        try Data("abc".utf8).write(to: locator.binary)
        try fm.setAttributes([.posixPermissions: 0o700], ofItemAtPath: locator.binary.path)
        let manifest = root.appendingPathComponent("runtime.json")
        try Data("{}".utf8).write(to: manifest)
        XCTAssertThrowsError(try locator.check())
        let digest = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        try JSONEncoder().encode(["runtime/bin/wine": digest, "osslsigncode": digest]).write(to: manifest)
        try fm.copyItem(at: locator.binary, to: root.appendingPathComponent("osslsigncode"))
        XCTAssertThrowsError(try locator.check())
        try fm.copyItem(at: locator.binary, to: root.appendingPathComponent("steam-bridge.exe"))
        try JSONEncoder().encode(["runtime/bin/wine": digest, "osslsigncode": digest,
                                  "steam-bridge.exe": digest]).write(to: manifest)
        XCTAssertNoThrow(try locator.check())
        try Data("tampered".utf8).write(to: locator.binary)
        XCTAssertThrowsError(try locator.check())
    }
}
extension LauncherTests {
    func testCommands() {
        let builder = CommandBuilder(runtime: RuntimeLocator(resources: root), prefix: root)
        let command = builder.wine([#"C:\bridge.exe"#, "open"])
        XCTAssertEqual(command.executable, root.appendingPathComponent("runtime/bin/wine"))
        XCTAssertEqual(command.args, [#"C:\bridge.exe"#, "open"])
        XCTAssertEqual(command.env["WINEPREFIX"], root.path)
        XCTAssertEqual(command.env["WINE_CS_STEAM_GPU"], "1")
        XCTAssertEqual(command.env["WINE_CS_GL_BATCH"], "1")
        XCTAssertEqual(command.env["WINE_CS_GL_STREAM"], "1")
        XCTAssertEqual(command.env["WINE_CS_GL_INDEXED"], "1")
        XCTAssertEqual(command.env["WINE_CS_GL_STATE"], "1")
        XCTAssertEqual(command.env["WINE_CS_GL_THREAD"], "1")
        XCTAssertEqual(command.env["WINE_CS_SPACE"], "1")
        XCTAssertNil(command.env["WINE_CS_FRAMES"])
        XCTAssertEqual(command.env["WINEDEBUG"], "-all")
        XCTAssertNil(command.env["SSH_AUTH_SOCK"])
        XCTAssertFalse(command.args.contains("-applaunch"))
    }

    func testUnifiedSteam() throws {
        let builder = CommandBuilder(runtime: RuntimeLocator(resources: root), prefix: root)
        XCTAssertNil(builder.wine([]).env["DXMT_CONFIG"])
        let driver = root.appendingPathComponent("runtime/lib/wine/x86_64-unix/winemetal.so")
        try fm.createDirectory(at: driver.deletingLastPathComponent(), withIntermediateDirectories: true)
        try Data("test".utf8).write(to: driver)
        let command = builder.wine([#"C:\bridge.exe"#, "open"])
        XCTAssertEqual(command.env["DXMT_CONFIG"], "[cs2.exe];d3d11.preferredMaxFrameRate = 120")
        XCTAssertEqual(command.env["WINE_CS_GL_STREAM"], "1")
        XCTAssertFalse(command.args.contains("-applaunch"))
    }
}
extension LauncherTests {
    func testRunner() async throws {
        let runner = ProcessRunner()
        let result = try await runner.run(Command(executable: URL(fileURLWithPath: "/bin/sh"),
            args: ["-c", "echo test; echo err >&2; exit 7"], env: [:]), capture: true)
        XCTAssertEqual(result.status, 7)
        XCTAssertEqual(result.output, "test\n")
        XCTAssertEqual(result.errors, "err\n")
        let task = Task {
            try await runner.run(Command(executable: URL(fileURLWithPath: "/bin/sleep"),
                                         args: ["15"], env: [:]))
        }
        try await Task.sleep(nanoseconds: 100_000_000)
        task.cancel()
        do { _ = try await task.value; XCTFail() } catch is CancellationError {}
    }
}
extension LauncherTests {
    @MainActor func testSteamService() async throws {
        var calls = 0
        var installed = false
        let model = LauncherModel(installed: { installed }, check: {}, prepare: { _ in
            calls += 1
            if calls == 1 { throw Failure("failed") }
        }, handoff: { installing in
            if installing { installed = true }
        })
        XCTAssertEqual(calls, 0)
        do { try await model.start {}; XCTFail() } catch { XCTAssertEqual(error.localizedDescription,"failed") }
        XCTAssertFalse(model.busy)
        try await model.start {}
        XCTAssertTrue(installed)
        try await model.start {}
        XCTAssertEqual(calls, 2)
    }

    @MainActor func testMissingWine() async {
        let model = LauncherModel(installed: { false }, check: { throw Failure("Wine") },
            prepare: { _ in XCTFail() }, handoff: { _ in XCTFail() })
        do { try await model.start {}; XCTFail() } catch { XCTAssertEqual(error.localizedDescription,"Wine") }
        XCTAssertFalse(model.busy)
    }

    @MainActor func testNoGameOrClientBeforeSetup() async {
        let model = LauncherModel(installed: { false }, check: {}, prepare: { _ in throw CancellationError() },
                                  handoff: { _ in XCTFail() })
        do { try await model.start {}; XCTFail() } catch { XCTAssertTrue(error is CancellationError) }
        XCTAssertFalse(model.busy)
    }

    @MainActor func testDoubleClick() async throws {
        var calls = 0
        let model = LauncherModel(installed: { true }, check: {}, prepare: { _ in XCTFail() }, handoff: { _ in
            calls += 1
            try await Task.sleep(nanoseconds: 80_000_000)
        })
        async let first: Void = model.start {}
        await Task.yield()
        try await model.start {}
        try await first
        XCTAssertEqual(calls, 1)
        XCTAssertFalse(model.busy)
    }
}
extension LauncherTests {
    func testPrefix() throws {
        let drives = root.appendingPathComponent("dosdevices")
        let disk = root.appendingPathComponent("drive_c")
        let user = disk.appendingPathComponent("users/person")
        try fm.createDirectory(at: drives, withIntermediateDirectories: false)
        try fm.createDirectory(at: user, withIntermediateDirectories: true)
        let docs = user.appendingPathComponent("Documents")
        try fm.createSymbolicLink(at: docs, withDestinationURL: root)
        try fm.createSymbolicLink(at: drives.appendingPathComponent("z:"), withDestinationURL: root)
        XCTAssertThrowsError(try SteamService.limit(root))
        try fm.createSymbolicLink(at: drives.appendingPathComponent("c:"), withDestinationURL: disk)
        try SteamService.limit(root)
        XCTAssertEqual(try fm.contentsOfDirectory(atPath: drives.path), ["c:"])
        XCTAssertTrue(fm.fileExists(atPath: docs.path))
        XCTAssertThrowsError(try fm.destinationOfSymbolicLink(atPath: docs.path))
    }

    func testBadDownload() async {
        let data = root.appendingPathComponent("SteamSetup.exe")
        do {
            try Data("untrusted".utf8).write(to: data)
            try await SteamService.verify(data, hash: String(repeating: "0", count: 64), tool: root)
            XCTFail()
        } catch { XCTAssertTrue(error.localizedDescription.contains("SHA-256")) }
    }
}
extension LauncherTests {
    @MainActor func testDownloadProgressBeforeHandoff() async {
        var amount: Double?
        let model = LauncherModel(installed: { false }, check: {}, prepare: { report in
            report("download", 0.4)
            throw Failure("network")
        }, handoff: { _ in XCTFail() })
        model.report = { _, value in amount = value }
        do { try await model.start { XCTFail() }; XCTFail() }
        catch { XCTAssertEqual(error.localizedDescription,"network") }
        XCTAssertEqual(amount, 0.4)
        XCTAssertFalse(model.busy)
    }
}
extension LauncherTests {
    func testProgress() {
        let half = Download.progress(total: 12345, size: 24690)
        XCTAssertEqual(half.fraction, 0.5)
        XCTAssertTrue(half.label.contains("50%"))
        XCTAssertTrue(Download.progress(total: 9001, size: 10000).label.contains("90%"))
        XCTAssertNil(Download.progress(total: 68, size: -1).fraction)
    }
}

extension LauncherTests {
    @MainActor func testAutomaticHandoff() async throws {
        for alreadyInstalled in [true, false] {
            var installed = alreadyInstalled
            var events = [String]()
            let model = LauncherModel(installed: { installed }, check: { events.append("check") },
                prepare: { _ in events.append("prepare") },
                handoff: { installing in
                    events.append(installing ? "setup" : "steam")
                    installed = true
                })
            try await model.start { events.append("hide") }
            XCTAssertEqual(events, alreadyInstalled ? ["check","hide","steam"] :
                ["check","prepare","hide","setup","steam"])
            XCTAssertFalse(model.busy)
        }
    }

    @MainActor func testCancelledSetupDoesNotLaunchSteam() async {
        var calls = 0
        let model = LauncherModel(installed: { false }, check: {}, prepare: { _ in },
            handoff: { installing in XCTAssertTrue(installing); calls += 1 })
        do { try await model.start {}; XCTFail() } catch {}
        XCTAssertEqual(calls, 1)
        XCTAssertFalse(model.busy)
    }
}

extension LauncherTests {
    @MainActor func testShutdown() async throws {
        let builder = CommandBuilder(runtime: RuntimeLocator(resources: root), prefix: root)
        for (answers, allow, expected, finished) in [
            ([20], false, ["shutdown"], false),
            ([20,0,0], true, ["shutdown","shutdown-confirmed","-w"], true),
            ([0,0], false, ["shutdown","-w"], true),
            ([0,15,20], false, ["shutdown","-w","game-status"], false),
            ([21,15,0,0,15,0,0], false, ["shutdown","-w","game-status","-s","-w","-k","-w"], true)
        ] {
            var calls = [String]()
            var prompts = 0
            let session = Shutdown(builder: builder, bridge: "test.exe") { cmd, _ in
                XCTAssertEqual(cmd.env["WINEPREFIX"],self.root.path)
                XCTAssertEqual(cmd.executable.deletingLastPathComponent().path,
                               self.root.appendingPathComponent("runtime/bin").path)
                calls.append(cmd.args.last!)
                return Int32(answers[calls.count - 1])
            }
            let done = try await session.stop { _ in prompts += 1; return allow }
            XCTAssertEqual(done, finished)
            XCTAssertEqual(calls, expected)
            XCTAssertEqual(prompts, answers.contains(20) ? 1 : 0)
        }
    }

    func testBoundedWait() async throws {
        let command = Command(executable: URL(fileURLWithPath: "/bin/sleep"), args: ["12"], env: [:])
        let start = Date()
        let result = try await ProcessRunner().run(command, timeout: 0.1)
        XCTAssertNotEqual(result.status, 0)
        XCTAssertLessThan(Date().timeIntervalSince(start), 3)
    }
}

extension LauncherTests {
    func testGraphicsUpdate() async throws {
        let runtime = RuntimeLocator(resources: root)
        let prefix = root.appendingPathComponent("prefix")
        let service = SteamService(builder: CommandBuilder(runtime: runtime, prefix: prefix))
        let source = root.appendingPathComponent("runtime/lib/wine/x86_64-windows")
        let target = prefix.appendingPathComponent("drive_c/windows/system32")
        let old = prefix.appendingPathComponent("drive_c/windows/syswow64/d3d11.dll")
        for dir in [source, target, old.deletingLastPathComponent(), runtime.binary.deletingLastPathComponent(),
                    prefix.appendingPathComponent("dosdevices"), prefix.appendingPathComponent("drive_c/users")] {
            try fm.createDirectory(at: dir, withIntermediateDirectories: true)
        }
        try fm.createSymbolicLink(atPath: prefix.appendingPathComponent("dosdevices/c:").path,
                                  withDestinationPath: "../drive_c")
        try Data("i386".utf8).write(to: old)
        let names = ["d3d11.dll", "dxgi.dll", "d3d10core.dll", "winemetal.dll"]
        for name in names {
            try Data(name.utf8).write(to: source.appendingPathComponent(name))
        }
        let stub = """
        #!/bin/sh
        set -eu
        test "$1 $2" = "wineboot -u"
        echo update >> "$WINEPREFIX/calls"
        cp "$(dirname "$0")"/../lib/wine/x86_64-windows/*.dll "$WINEPREFIX/drive_c/windows/system32/"
        """
        try Data(stub.utf8).write(to: runtime.binary)
        try fm.setAttributes([.posixPermissions: 0o700], ofItemAtPath: runtime.binary.path)
        try await service.updateGraphics()
        try await service.updateGraphics()
        XCTAssertEqual(try String(contentsOf: prefix.appendingPathComponent("calls")), "update\n")
        XCTAssertEqual(try String(contentsOf: old), "i386")
        for name in names {
            XCTAssertEqual(try String(contentsOf: target.appendingPathComponent(name)), name)
        }
        try Data("old".utf8).write(to: target.appendingPathComponent("dxgi.dll"))
        try await service.updateGraphics()
        XCTAssertEqual(try String(contentsOf: prefix.appendingPathComponent("calls")), "update\nupdate\n")
        let link = target.appendingPathComponent("winemetal.dll")
        try fm.removeItem(at: link)
        try fm.createSymbolicLink(at: link, withDestinationURL: old)
        try Data("old".utf8).write(to: target.appendingPathComponent("dxgi.dll"))
        do {
            try await service.updateGraphics()
            XCTFail("Не можна оновлювати DLL через посилання")
        } catch is Failure {}
        XCTAssertEqual(try String(contentsOf: old), "i386")
        XCTAssertEqual(try String(contentsOf: prefix.appendingPathComponent("calls")), "update\nupdate\n")
    }
}

extension LauncherTests {
    func testFastProcessExit() async {
        let completed = expectation(description: "Швидке завершення без блокування")
        let task = Task {
            for _ in 0..<20 {
                let cmd = Command(executable: URL(fileURLWithPath: "/usr/bin/true"), args: [], env: [:])
                let result = try await ProcessRunner().run(cmd)
                XCTAssertEqual(result.status, 0)
            }
            completed.fulfill()
        }
        await fulfillment(of: [completed], timeout: 5)
        task.cancel()
    }
}
