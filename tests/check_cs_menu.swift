import AppKit
import ScreenCaptureKit
import Vision

guard CommandLine.arguments.count == 2, let pid = Int32(CommandLine.arguments[1]), pid > 0 else {
    print("Вкажіть PID hl.exe")
    exit(2)
}
let process = Process()
process.executableURL = URL(fileURLWithPath: "/bin/ps")
process.arguments = ["-p", String(pid), "-o", "comm="]
let output = Pipe()
process.standardOutput = output
try process.run()
let name = String(decoding: output.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self)
process.waitUntilExit()
guard process.terminationStatus == 0,
      name.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        .hasSuffix(#"\steamapps\common\half-life\hl.exe"#) else {
    print("PID не належить hl.exe із бібліотеки Steam")
    exit(2)
}

_ = NSApplication.shared
_ = CGMainDisplayID()
Task {
    do {
        let content = try await SCShareableContent.excludingDesktopWindows(true, onScreenWindowsOnly: true)
        guard let window = content.windows.first(where: {
            $0.owningApplication?.processID == pid && $0.frame.width == 1024 && $0.frame.height >= 768
        }) else {
            print("Вікна гри 1024×768 немає")
            exit(1)
        }
        let config = SCStreamConfiguration()
        config.width = Int(window.frame.width)
        config.height = Int(window.frame.height)
        config.showsCursor = false
        let image = try await SCScreenshotManager.captureImage(
            contentFilter: SCContentFilter(desktopIndependentWindow: window), configuration: config)
        let request = VNRecognizeTextRequest()
        request.recognitionLanguages = ["ru-RU", "en-US"]
        try VNImageRequestHandler(cgImage: image).perform([request])
        let texts = (request.results ?? []).compactMap { $0.topCandidates(1).first?.string.uppercased() }
        let labels = ["NEW GAME", "FIND SERVERS", "OPTIONS", "QUIT",
                      "НОВАЯ ИГРА", "НАЙТИ СЕРВЕРЫ", "НАСТРОЙКИ", "ВЫХОД"]
        let visible = labels.filter { label in texts.contains { $0.contains(label) } }
        print("Пункти меню:", visible.joined(separator: ", "))
        exit(visible.count >= 2 ? 0 : 1)
    } catch {
        print(error.localizedDescription)
        exit(2)
    }
}
RunLoop.main.run()
