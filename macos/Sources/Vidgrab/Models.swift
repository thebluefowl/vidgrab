import Foundation

/// Mirrors of what vidgrab/server.py returns. Decoding is lenient: a missing
/// field takes a default rather than failing the whole poll.
struct Job: Codable, Identifiable, Equatable, Sendable {
    var id = "", url = "", title = "", thumbnail = "", status = "queued"
    var percent = 0.0, speed = 0.0, eta = 0.0
    var downloaded = 0.0, total = 0.0
    var filename = "", error = ""
    var started = 0.0, finished = 0.0
    var tries = 1
    var format = "best"

    enum CodingKeys: String, CodingKey {
        case id, url, title, thumbnail, status, percent, speed, eta, downloaded, total
        case filename, error, started, finished, tries, format
    }
    init() {}
    init(from d: Decoder) throws {
        let c = try d.container(keyedBy: CodingKeys.self)
        func s(_ k: CodingKeys, _ def: String) -> String { (try? c.decodeIfPresent(String.self, forKey: k)) ?? def }
        func n(_ k: CodingKeys) -> Double { (try? c.decodeIfPresent(Double.self, forKey: k)) ?? 0 }
        id = s(.id, ""); url = s(.url, ""); title = s(.title, ""); thumbnail = s(.thumbnail, "")
        status = s(.status, "queued"); percent = n(.percent); speed = n(.speed); eta = n(.eta)
        downloaded = n(.downloaded); total = n(.total); filename = s(.filename, ""); error = s(.error, "")
        started = n(.started); finished = n(.finished); tries = Int(n(.tries)); format = s(.format, "best")
        if tries < 1 { tries = 1 }
    }

    var isLive: Bool { ["queued", "probing", "downloading", "processing"].contains(status) }
    var isBad: Bool { status == "error" || status == "cancelled" }
}

struct JobsResponse: Decodable { var jobs: [Job] }

/// App-level preferences, persisted by the engine in settings.json.
struct AppSettings: Codable, Equatable {
    var theme = "auto"
    var out_dir = ""
    var quality = "best"
    var notify = true
    var watch_clipboard = false
    var workers = 3
    var resume_on_launch = true
    var resolved_out_dir = ""
    var clipboard = false
    var browsers: [String] = []

    init() {}
    init(from d: Decoder) throws {
        let c = try d.container(keyedBy: CodingKeys.self)
        theme = (try? c.decode(String.self, forKey: .theme)) ?? "auto"
        out_dir = (try? c.decode(String.self, forKey: .out_dir)) ?? ""
        quality = (try? c.decode(String.self, forKey: .quality)) ?? "best"
        notify = (try? c.decode(Bool.self, forKey: .notify)) ?? true
        watch_clipboard = (try? c.decode(Bool.self, forKey: .watch_clipboard)) ?? false
        workers = (try? c.decode(Int.self, forKey: .workers)) ?? 3
        resume_on_launch = (try? c.decode(Bool.self, forKey: .resume_on_launch)) ?? true
        resolved_out_dir = (try? c.decode(String.self, forKey: .resolved_out_dir)) ?? ""
        clipboard = (try? c.decode(Bool.self, forKey: .clipboard)) ?? false
        browsers = (try? c.decode([String].self, forKey: .browsers)) ?? []
    }
}

/// ffmpeg/deno the engine can fetch itself (vidgrab/tools.py).
struct ToolsStatus: Decodable {
    var missing: [String] = []
    var bytes = 0
    var installing = false
    var done = 0
    var total = 0
    var error = ""
}

struct EngineStatus: Decodable {
    var version: String?
    var source: String?
}
struct EngineInfo: Decodable {
    var yt_dlp: String?
    var python: String?
    var ffmpeg: String?
    var aria2c: String?
    var engine: EngineStatus?
    private static func short(_ s: String?) -> String {
        guard let s, !s.isEmpty else { return "missing" }
        let first = s.split(separator: "\n").first.map(String.init) ?? s
        return first.contains("ERROR") ? "found" : String(first.prefix(24))
    }
    var line: String {
        ["yt-dlp \(yt_dlp ?? "?")", "python \(python ?? "?")",
         "ffmpeg \(Self.short(ffmpeg))",
         "aria2c \((aria2c ?? "").isEmpty ? "not installed" : aria2c!)"].joined(separator: " · ")
    }
}

/// The per-download form: sent as-is, with empty strings dropped (the engine
/// reads a missing key as "leave at the default").
struct DownloadOptions: Equatable {
    var fmt = "best"
    var out_dir = "", template = "", layout = "flat", section = "", remux = ""
    var audio_only = false, subtitles = false, embed_subs = false, thumbnail = false
    var sponsorblock = false, playlist = false, split_chapters = false, live_from_start = false
    var live_duration = "", cookies_from_browser = "", referer = "", proxy = ""
    var rate_limit = "", connections = "", downloader = "auto"

    /// True when anything in the Options panel differs from its default.
    var optionsChanged: Bool {
        let d = DownloadOptions()
        return out_dir != d.out_dir || template != d.template || layout != d.layout || section != d.section
            || remux != d.remux || audio_only || subtitles || embed_subs || thumbnail || sponsorblock
            || playlist || split_chapters || live_from_start || live_duration != d.live_duration || referer != d.referer
    }

    func payload(urls: [String]) -> [String: Any] {
        var o: [String: Any] = [
            "fmt": fmt, "out_dir": out_dir, "template": template, "layout": layout, "section": section,
            "remux": remux, "audio_only": audio_only, "subtitles": subtitles, "embed_subs": embed_subs,
            "thumbnail": thumbnail, "sponsorblock": sponsorblock, "playlist": playlist,
            "split_chapters": split_chapters, "live_from_start": live_from_start,
            "live_duration": live_duration, "cookies_from_browser": cookies_from_browser,
            "referer": referer, "proxy": proxy, "rate_limit": rate_limit, "connections": connections,
            "downloader": downloader,
        ]
        for (k, v) in o { if let s = v as? String, s.isEmpty { o[k] = nil } }
        o["urls"] = urls
        return o
    }
}
