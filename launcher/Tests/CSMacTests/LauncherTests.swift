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
        XCTAssertNoThrow(try locator.check())
        try Data("tampered".utf8).write(to: locator.binary)
        XCTAssertThrowsError(try locator.check())
    }
}
extension LauncherTests {
    func testCommands() {
        let builder = CommandBuilder(runtime: RuntimeLocator(resources: root), prefix: root)
        let command = builder.steam(game: true)
        XCTAssertEqual(command.executable, root.appendingPathComponent("runtime/bin/wine"))
        XCTAssertEqual(command.args, [#"C:\Program Files (x86)\Steam\steam.exe"#, "-cef-disable-gpu", "-applaunch", "10"])
        XCTAssertEqual(command.env["WINEPREFIX"], root.path)
        XCTAssertEqual(command.env["WINE_CS_STEAM_GPU"], "1")
        XCTAssertNil(command.env["SSH_AUTH_SOCK"])
        XCTAssertEqual(builder.steam(game: false).args.count, 2)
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
    @MainActor func testSteamService() async {
        var calls = 0
        var installed = false
        let model = LauncherModel(installed: { installed }, check: {}, perform: { action, _ in
            calls += 1
            if calls == 1 { throw Failure("failed") }
            installed = true
        })
        XCTAssertEqual(model.state, .notInstalled)
        await model.start(.install, approved: false)
        XCTAssertEqual(calls, 0)
        await model.start(.install, approved: true)
        XCTAssertEqual(model.state, .error("failed"))
        await model.start(.install, approved: true)
        XCTAssertEqual(model.state, .ready)
        await model.start(.install, approved: true)
        XCTAssertEqual(calls, 2)
    }

    @MainActor func testMissingWine() async {
        let model = LauncherModel(installed: { false }, check: { throw Failure("Wine") },
                                  perform: { _, _ in XCTFail() })
        await model.start(.install, approved: true)
        XCTAssertEqual(model.state, .error("Wine"))
    }
}
extension LauncherTests {
    @MainActor func testGameRequiresSteam() async {
        let model = LauncherModel(installed: { false }, check: { XCTFail() },
                                  perform: { _, _ in XCTFail() })
        await model.start(.game)
        XCTAssertEqual(model.state, .notInstalled)
        XCTAssertFalse(model.status.isEmpty)
    }

    @MainActor func testDoubleClick() async {
        var calls = 0
        let model = LauncherModel(installed: { true }, check: {}, perform: { _, _ in
            calls += 1
            try await Task.sleep(nanoseconds: 80_000_000)
        })
        async let first: Void = model.start(.game)
        await Task.yield()
        await model.start(.game)
        await first
        XCTAssertEqual(calls, 1)
        XCTAssertEqual(model.state, .ready)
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
    @MainActor func testButtonsAndProgress() async {
        var model: LauncherModel!
        model = LauncherModel(installed: { false }, check: {}, perform: { _, report in
            report("download", 0.4)
            XCTAssertTrue(model.busy)
            XCTAssertFalse(model.canInstall)
            XCTAssertFalse(model.canLaunch)
            XCTAssertEqual(model.progress, 0.4)
            throw Failure("network")
        })
        XCTAssertTrue(model.canInstall)
        XCTAssertFalse(model.canLaunch)
        await model.start(.install, approved: true)
        XCTAssertEqual(model.state, .error("network"))
        XCTAssertTrue(model.canInstall)
        XCTAssertNil(model.progress)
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
