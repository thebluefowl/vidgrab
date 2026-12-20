import Foundation

struct APIError: LocalizedError {
    var message: String
    var errorDescription: String? { message }
}

/// Client for the engine's local HTTP API (vidgrab/server.py). No Origin header
/// is sent, which the server's guard accepts.
struct API: Sendable {
    var port: Int
    private var base: URL { URL(string: "http://127.0.0.1:\(port)")! }
    private static let session: URLSession = {
        let c = URLSessionConfiguration.ephemeral
        c.timeoutIntervalForRequest = 30
        c.httpMaximumConnectionsPerHost = 6
        return URLSession(configuration: c)
    }()

    private func data(_ path: String, _ body: [String: Any]?, timeout: TimeInterval? = nil) async throws -> Data {
        var req = URLRequest(url: base.appendingPathComponent(path))
        if let timeout { req.timeoutInterval = timeout }
        if let body {
            req.httpMethod = "POST"
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            req.httpBody = try JSONSerialization.data(withJSONObject: body)
        }
        let (d, r): (Data, URLResponse)
        do { (d, r) = try await Self.session.data(for: req) }
        catch { throw APIError(message: "Lost the connection to vidgrab. Restart the app and try again.") }
        let code = (r as? HTTPURLResponse)?.statusCode ?? 0
        if !(200..<300).contains(code) {
            let msg = (try? JSONSerialization.jsonObject(with: d) as? [String: Any])?["error"] as? String
            throw APIError(message: msg ?? "HTTP \(code)")
        }
        return d
    }

    private func decode<T: Decodable>(_ t: T.Type, _ path: String, _ body: [String: Any]? = nil, timeout: TimeInterval? = nil) async throws -> T {
        do { return try JSONDecoder().decode(T.self, from: try await data(path, body, timeout: timeout)) }
        catch let e as APIError { throw e }
        catch { throw APIError(message: "vidgrab sent something unreadable.") }
    }
    @discardableResult
    private func fire(_ path: String, _ body: [String: Any] = [:]) async throws -> [String: Any] {
        (try? JSONSerialization.jsonObject(with: try await data(path, body)) as? [String: Any]) ?? [:]
    }

    struct Leftovers: Decodable { var count = 0; var bytes = 0 }
    func leftovers() async throws -> Leftovers { try await decode(Leftovers.self, "api/leftovers") }
    func cleanup() async throws { try await fire("api/cleanup") }

    func jobs() async throws -> [Job] { try await decode(JobsResponse.self, "api/jobs").jobs }
    func settings() async throws -> AppSettings { try await decode(AppSettings.self, "api/settings") }
    func saveSettings(_ s: AppSettings) async throws -> AppSettings {
        let d = try JSONEncoder().encode(s)
        let obj = try JSONSerialization.jsonObject(with: d) as! [String: Any]
        return try await decode(AppSettings.self, "api/settings", obj)
    }
    func engine() async throws -> EngineInfo { try await decode(EngineInfo.self, "api/engine") }
    func tools() async throws -> ToolsStatus { try await decode(ToolsStatus.self, "api/tools") }
    func installTools() async throws -> ToolsStatus { try await decode(ToolsStatus.self, "api/install-tools", [:]) }
    func download(_ o: DownloadOptions, urls: [String]) async throws { try await fire("api/download", o.payload(urls: urls)) }
    func cancel(_ id: String) async throws { try await fire("api/cancel", ["id": id]) }
    func retry(_ id: String, browser: String, proxy: String) async throws {
        var b: [String: Any] = ["id": id]
        if !browser.isEmpty { b["cookies_from_browser"] = browser }
        if !proxy.isEmpty { b["proxy"] = proxy }
        try await fire("api/retry", b)
    }
    func remove(_ id: String) async throws { try await fire("api/remove", ["id": id]) }
    func clear() async throws { try await fire("api/clear", [:]) }
    func open(_ id: String) async throws { try await fire("api/open", ["id": id]) }
    func reveal(_ id: String) async throws { try await fire("api/reveal", ["id": id]) }
    /// Returns the browser the engine used (cookies_from_browser name).
    func openPage(_ id: String, browser: String) async throws -> String {
        try await fire("api/open-page", ["id": id, "browser": browser])["browser"] as? String ?? ""
    }
    func pairStart(browser: String) async throws { try await fire("api/pair-start", ["browser": browser]) }
    func extensionToken() async throws -> (token: String, seen: Double, dir: String) {
        let j = try await fire("api/extension-token")
        return (j["token"] as? String ?? "", j["seen"] as? Double ?? 0, j["extension_dir"] as? String ?? "")
    }
    func updateEngine() async throws -> String {
        try await fire("api/update-engine")["message"] as? String ?? "Done."  // reaches PyPI; slow
    }
    func ping() async -> Bool { (try? await data("api/jobs", nil, timeout: 1.5)) != nil }
}
