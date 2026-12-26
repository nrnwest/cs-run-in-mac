import Foundation
import CryptoKit

struct Failure: LocalizedError {
    let errorDescription: String?
    init(_ text: String) { errorDescription = text }
}

func digest(_ url: URL) throws -> String {
    let bytes = try Data(contentsOf: url, options: .mappedIfSafe)
    return SHA256.hash(data: bytes).map { String(format: "%02x", $0) }.joined()
}

struct RuntimeLocator {
    let resources: URL
    var binary: URL { resources.appendingPathComponent("runtime/bin/wine") }
    var verifier: URL { resources.appendingPathComponent("osslsigncode") }

    func check() throws {
        let issue = Failure("Wine відсутній або пошкоджений. Перевстановіть CS Mac.")
        let manifest = resources.appendingPathComponent("runtime.json")
        let hashes = try JSONDecoder().decode([String:String].self, from: Data(contentsOf: manifest))
        guard hashes["runtime/bin/wine"] != nil, hashes["osslsigncode"] != nil,
              hashes["steam-bridge.exe"] != nil,
              FileManager.default.isExecutableFile(atPath: binary.path),
              FileManager.default.isExecutableFile(atPath: verifier.path) else { throw issue }
        let base = resources.resolvingSymlinksInPath().path + "/"
        for (name, hash) in hashes {
            let item = resources.appendingPathComponent(name)
            guard item.resolvingSymlinksInPath().path.hasPrefix(base), try digest(item) == hash
            else { throw issue }
        }
    }
}

struct Command {
    let executable: URL
    let args: [String]
    let env: [String:String]
}

struct CommandBuilder {
    let runtime: RuntimeLocator
    let prefix: URL

    func wine(_ args: [String]) -> Command {
        var env = ProcessInfo.processInfo.environment.filter {
            ["HOME", "USER", "LOGNAME", "TMPDIR", "LANG", "LC_CTYPE"].contains($0.key)
        }
        env["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin"
        env["WINEPREFIX"] = prefix.path
        env["WINEDEBUG"] = "-all"
        env["WINE_CS_STEAM_GPU"] = "1"
        env["WINE_CS_GL_BATCH"] = "1"
        env["WINE_CS_GL_STREAM"] = "1"
        env["WINE_CS_GL_INDEXED"] = "1"
        env["WINE_CS_GL_STATE"] = "1"
        env["WINE_CS_GL_THREAD"] = "1"
        env["WINE_CS_SPACE"] = "1"
        let metal = runtime.resources.appendingPathComponent("runtime/lib/wine/x86_64-unix/winemetal.so")
        if FileManager.default.isReadableFile(atPath: metal.path) {
            env["DXMT_CONFIG"] = "[cs2.exe];d3d11.preferredMaxFrameRate = 120"
        }
        env["WINEDLLOVERRIDES"] = "mscoree,mshtml,gameoverlayrenderer="
        return Command(executable: runtime.binary, args: args, env: env)
    }
}

struct ResultData {
    let status: Int32
    let output: String
    let errors: String
}

struct ProcessRunner {
    enum Input { case none, licenseAccepted }

    func run(_ command: Command, capture: Bool = false, timeout: TimeInterval? = nil,
             input: Input = .none) async throws -> ResultData {
        try Task.checkCancellation()
        let child = Process()
        child.executableURL = command.executable
        child.arguments = command.args
        child.environment = command.env
        child.currentDirectoryURL = FileManager.default.homeDirectoryForCurrentUser
        let out = Pipe(), err = Pipe()
        switch input {
        case .none:
            child.standardInput = FileHandle.nullDevice
        case .licenseAccepted:
            let pipe = Pipe()
            try pipe.fileHandleForWriting.write(contentsOf: Data("A\n".utf8))
            try pipe.fileHandleForWriting.close()
            child.standardInput = pipe.fileHandleForReading
        }
        child.standardOutput = capture ? out : FileHandle.nullDevice
        child.standardError = capture ? err : FileHandle.nullDevice
        let completion = AsyncStream<Int32> { continuation in
            child.terminationHandler = { process in
                continuation.yield(process.terminationStatus)
                continuation.finish()
            }
        }
        try child.run()
        let deadline = DispatchWorkItem {
            if child.isRunning { child.terminate() }
        }
        if let timeout {
            DispatchQueue.global().asyncAfter(deadline: .now() + timeout, execute: deadline)
        }
        defer { deadline.cancel() }
        return try await withTaskCancellationHandler {
            let result = await Task.detached {
                let reader = Task.detached {
                    capture ? err.fileHandleForReading.readDataToEndOfFile() : Data()
                }
                let data = capture ? out.fileHandleForReading.readDataToEndOfFile() : Data()
                var events = completion.makeAsyncIterator()
                let status = await events.next() ?? -1
                return ResultData(status: status, output: String(decoding: data, as: UTF8.self),
                                  errors: String(decoding: await reader.value, as: UTF8.self))
            }.value
            try Task.checkCancellation()
            return result
        } onCancel: {
            if child.isRunning { child.terminate() }
        }
    }
}
