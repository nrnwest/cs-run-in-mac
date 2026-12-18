import XCTest
@testable import CSMac

final class RosettaTests: XCTestCase {
    @MainActor func testInstalled() async throws {
        try await Rosetta.ensure(probe: { true }, confirm: { XCTFail(); return false },
                                 install: { XCTFail(); return 1 })
    }

    @MainActor func testDeclineStopsBeforeSteam() async throws {
        let model = LauncherModel(installed: { XCTFail(); return false }, check: {
            try await Rosetta.ensure(probe: { false }, confirm: { false },
                                     install: { XCTFail(); return 0 })
        }, prepare: { _ in XCTFail() }, handoff: { _ in XCTFail() })
        do { try await model.start { XCTFail() }; XCTFail() }
        catch is CancellationError {}
    }

    @MainActor func testInstallAndRecheck() async throws {
        var events = [String]()
        let model = LauncherModel(installed: { true }, check: {
            try await Rosetta.ensure(probe: { events.append("probe"); return events.count == 4 },
                confirm: { events.append("consent"); return true },
                install: { events.append("install"); return 0 })
        }, prepare: { _ in XCTFail() }, handoff: { _ in events.append("steam") })
        try await model.start {}
        XCTAssertEqual(events, ["probe", "consent", "install", "probe", "steam"])
    }

    @MainActor func testFailedInstallAndFalseSuccess() async throws {
        for status: Int32 in [1, 0] {
            var installs = 0
            do {
                try await Rosetta.ensure(probe: { false }, confirm: { true },
                    install: { installs += 1; return status })
                XCTFail()
            } catch is Failure {}
            XCTAssertEqual(installs, 1)
        }
    }

    @MainActor func testProbeError() async throws {
        do {
            try await Rosetta.ensure(probe: { throw Failure("arch") },
                confirm: { XCTFail(); return false }, install: { XCTFail(); return 0 })
            XCTFail()
        } catch is Failure {}
    }
}

extension RosettaTests {
    func testInstallerInputIsExplicitAndSingleUse() async throws {
        let cat = Command(executable: URL(fileURLWithPath: "/bin/cat"), args: [], env: [:])
        let runner = ProcessRunner()
        let accepted = try await runner.run(cat, capture: true, timeout: 3, input: .licenseAccepted)
        XCTAssertEqual(accepted.output, "A\n")
        let normal = try await runner.run(cat, capture: true, timeout: 3)
        XCTAssertEqual(normal.output, "")
    }
}

extension RosettaTests {
    @MainActor func testConsentRequiresExplicitAction() {
        for (language, button) in [("uk-UA", "Погоджуюсь і встановлюю"), ("en-US", "Agree and Install")] {
            let alert = Rosetta.dialog(language: language)
            XCTAssertEqual(alert.buttons.count, 3)
            XCTAssertEqual(alert.buttons[0].title, button)
            XCTAssertEqual(alert.buttons[0].keyEquivalent, "")
            XCTAssertEqual(alert.buttons[1].keyEquivalent, "\u{1b}")
            XCTAssertTrue(alert.informativeText.contains("Apple"))
        }
    }
}
