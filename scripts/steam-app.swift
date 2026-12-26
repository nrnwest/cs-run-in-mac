import AppKit

func fail(_ message: String) -> Never {
    let app = NSApplication.shared
    app.setActivationPolicy(.accessory)
    app.activate(ignoringOtherApps: true)
    let alert = NSAlert()
    alert.messageText = "Не вдалося запустити Steam Wine"
    alert.informativeText = message
    alert.runModal()
    exit(1)
}

let environment = ProcessInfo.processInfo.environment
guard getuid() != 0, geteuid() == getuid(), environment["SUDO_USER"] == nil,
      let home = environment["HOME"], home.hasPrefix("/") else {
    fail("Відкрийте програму у своєму обліковому записі без sudo.")
}
let root = URL(fileURLWithPath: home).appendingPathComponent("wine-work")
func location(_ key: String, _ fallback: String) -> URL {
    if let path = Bundle.main.object(forInfoDictionaryKey: key) as? String {
        return URL(fileURLWithPath: path)
    }
    return root.appendingPathComponent(fallback)
}
let prefix = location("SteamWinePrefix", "steam-dev-11")
let wine = location("SteamWineExecutable", "wine-dev-11-r2/build/wine")
let steam = prefix.appendingPathComponent("drive_c/Program Files (x86)/Steam/steam.exe")
guard FileManager.default.isExecutableFile(atPath: wine.path) else {
    fail("Перевірте наявність збірки Wine у \(wine.path)")
}
guard FileManager.default.isReadableFile(atPath: steam.path) else {
    fail("Не знайдено Windows Steam у \(steam.path)")
}

func launchSteam() {
    let process = Process()
    process.executableURL = wine
    process.currentDirectoryURL = steam.deletingLastPathComponent()
    process.environment = environment.filter { $0.key != "WINE_CS_FRAMES" }.merging([
        "WINE_CS_STEAM_GPU": "1",
        "WINE_CS_GL_BATCH": "1",
        "WINE_CS_GL_STREAM": "1",
        "WINE_CS_GL_INDEXED": "1",
        "WINE_CS_GL_STATE": "1",
        "WINE_CS_GL_THREAD": "1",
        "WINE_CS_SPACE": "1",
        "WINEDEBUG": "-all",
        "WINEPREFIX": prefix.path,
        "WINEDLLOVERRIDES": "mscoree,mshtml,gameoverlayrenderer="
    ]) { _, value in value }
    process.arguments = [#"C:\Program Files (x86)\Steam\steam.exe"#, "-cef-disable-gpu"]
    #if CS_UNIFIED || CS2_TEST
    process.environment?["DXMT_CONFIG"] = "[cs2.exe];d3d11.preferredMaxFrameRate = 120"
    #endif
    #if CS_FPS_TEST
    process.environment?["WINE_CS_FRAMES"] = "1"
    process.arguments?.append(contentsOf: ["-applaunch", "10"])
    #elseif CS2_TEST
    process.arguments?.append(contentsOf: ["-silent", "-applaunch", "730", "-windowed", "-noborder", "-w", "1920", "-h", "1080"])
    #endif
    process.standardInput = FileHandle.nullDevice
    process.standardOutput = FileHandle.nullDevice
    process.standardError = FileHandle.nullDevice
    let finished = DispatchSemaphore(value: 0)
    process.terminationHandler = { _ in finished.signal() }
    do {
        try process.run()
    } catch {
        fail(error.localizedDescription)
    }
    if finished.wait(timeout: .now() + 2) == .success && process.terminationStatus != 0 {
        fail("Wine завершився з кодом \(process.terminationStatus).")
    }
}

launchSteam()
let session = WineSession(prefix: prefix, wine: wine)
if let watcher = session.watch(finished: {
    DispatchQueue.main.async { NSApp.terminate(nil) }
}) {
    let app = NSApplication.shared
    let delegate = MainActor.assumeIsolated {
        SessionDelegate {
            #if CS_FPS_TEST || CS2_TEST
            if session.gameRunning() { return }
            #endif
            launchSteam()
        }
    }
    app.delegate = delegate
    withExtendedLifetime((delegate, watcher)) { app.run() }
    watcher.cancel()
}
