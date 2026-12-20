import Foundation

/// Finds or starts the Python engine. If something already answers on the port
/// (the old window, a terminal `vidgrab serve`), we use it and never stop it.
final class EngineHost: @unchecked Sendable {
    static let shared = EngineHost()
    private var child: Process?

    static var port: Int { Int(ProcessInfo.processInfo.environment["VIDGRAB_PORT"] ?? "") ?? 8719 }

    static func repoDir() -> String? {
        let env = ProcessInfo.processInfo.environment
        if let r = env["VIDGRAB_REPO"], !r.isEmpty { return r }
        if let r = Bundle.main.object(forInfoDictionaryKey: "VidgrabRepo") as? String, !r.isEmpty { return r }
        // `swift run` from macos/: walk up from the executable looking for a venv.
        var url = URL(fileURLWithPath: CommandLine.arguments[0]).resolvingSymlinksInPath()
        for _ in 0..<8 {
            url.deleteLastPathComponent()
            if FileManager.default.fileExists(atPath: url.appendingPathComponent(".venv/bin/python").path) { return url.path }
        }
        return nil
    }

    static func pythonPath() -> String? {
        let env = ProcessInfo.processInfo.environment
        if let p = env["VIDGRAB_PYTHON"], !p.isEmpty { return p }
        // A release carries its own Python with the engine installed (macos/release.sh).
        if let res = Bundle.main.resourcePath, FileManager.default.isExecutableFile(atPath: res + "/python/bin/python3") {
            return res + "/python/bin/python3"
        }
        if let r = repoDir() { return r + "/.venv/bin/python" }
        return nil
    }

    /// Returns nil on success, otherwise a sentence for the user.
    func start() async -> String? {
        let api = API(port: Self.port)
        if await api.ping() { return nil }
        guard let py = Self.pythonPath(), FileManager.default.isExecutableFile(atPath: py) else {
            return "Can't find the engine. Reinstall vidgrab, or set VIDGRAB_PYTHON or VIDGRAB_REPO."
        }
        let p = Process()
        p.executableURL = URL(fileURLWithPath: py)
        p.arguments = ["-m", "vidgrab", "serve", "--port", String(Self.port)]
        p.currentDirectoryURL = URL(fileURLWithPath: Self.repoDir() ?? NSHomeDirectory())
        let log = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Logs/vidgrab-engine.log")
        FileManager.default.createFile(atPath: log.path, contents: nil)
        if let h = try? FileHandle(forWritingTo: log) { p.standardOutput = h; p.standardError = h }
        do { try p.run() } catch { return "Could not start the engine: \(error.localizedDescription)" }
        child = p
        for _ in 0..<60 {
            if await api.ping() { return nil }
            if !p.isRunning { return "The engine exited at launch. See ~/Library/Logs/vidgrab-engine.log." }
            try? await Task.sleep(for: .milliseconds(250))
        }
        return "The engine did not answer on port \(Self.port)."
    }

    func stop() {
        guard let p = child, p.isRunning else { return }
        kill(p.processIdentifier, SIGINT)  // Python turns this into a clean shutdown
        let end = Date().addingTimeInterval(3)
        while p.isRunning && Date() < end { Thread.sleep(forTimeInterval: 0.05) }
        if p.isRunning { p.terminate() }
    }
}
