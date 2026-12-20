import AppKit
import Observation

struct SpeedSample: Equatable { var t: Double; var bps: Double }

@MainActor @Observable
final class Store {
    // Data
    var jobs: [Job] = []
    var speed: [SpeedSample] = []
    var settings = AppSettings()
    var download = DownloadOptions()
    var engineLine = ""
    var engineVersion = ""
    var connected = true
    var starting = true
    var alert = ""
    var tools = ToolsStatus()
    var setupSkipped = UserDefaults.standard.bool(forKey: "setupSkipped")
    var needsSetup: Bool { !tools.missing.isEmpty && !setupSkipped }
    func skipSetup() { setupSkipped = true; UserDefaults.standard.set(true, forKey: "setupSkipped") }
    var opened: Set<String> = []  // failed jobs whose page we opened in the browser
    // UI state
    var selectedId = ""
    var showSettings = false
    var settingsSection = "appearance"
    var showOptions = false
    var linkText = ""
    var saving = false

    @ObservationIgnored private var held: Set<String> = []
    @ObservationIgnored private var lastBytes: [String: Double] = [:]
    @ObservationIgnored private var lastT = 0.0
    @ObservationIgnored private var total = 0.0
    @ObservationIgnored private var win: [(t: Double, total: Double)] = []
    @ObservationIgnored private var pollTask: Task<Void, Never>?
    @ObservationIgnored private var api = API(port: EngineHost.port)

    static let historyMs = 90_000.0
    static let holdSeconds = 3.0

    // MARK: list
    /// Saving first, then what needs attention, then saved; newest first within the last two.
    var list: [Job] {
        let live = jobs.filter { $0.isLive || held.contains($0.id) }
        let bad = jobs.filter { $0.isBad && !held.contains($0.id) }.reversed()
        let done = jobs.filter { $0.status == "done" && !held.contains($0.id) }.reversed()
        return live + bad + done
    }
    var selected: Job? { list.first { $0.id == selectedId } }
    var liveJobs: [Job] { jobs.filter(\.isLive) }
    var showJob: Job? { selected.flatMap { $0.isLive ? nil : $0 } }
    var progress: Double? {
        let d = jobs.filter { $0.status == "downloading" }
        guard !d.isEmpty else { return nil }
        return d.map { min(100, max(0, $0.percent)) }.reduce(0, +) / Double(d.count) / 100
    }

    // MARK: lifecycle
    func boot() async {
        if let err = await EngineHost.shared.start() { alert = err; starting = false; connected = false; return }
        starting = false
        await loadSettings()
        if let e = try? await api.engine() { engineLine = e.line; engineVersion = e.engine?.version ?? e.yt_dlp ?? "" }
        if let t = try? await api.tools() { tools = t }
        startPolling()
    }

    /// Fetch ffmpeg/deno, then follow progress until the engine is done.
    func installTools() {
        Task {
            do { tools = try await api.installTools() } catch { alert = error.localizedDescription; return }
            while tools.installing {
                try? await Task.sleep(for: .milliseconds(400))
                if let t = try? await api.tools() { tools = t }
            }
            if let e = try? await api.engine() { engineLine = e.line }
        }
    }

    private func startPolling() {
        pollTask?.cancel()
        let api = self.api
        pollTask = Task { [weak self] in
            while !Task.isCancelled {
                // Network and decoding stay off the main actor; only the diff lands here.
                let r = await Task.detached { try? await api.jobs() }.value
                await self?.apply(r)
                try? await Task.sleep(for: .milliseconds(700))
            }
        }
    }

    private func apply(_ new: [Job]?) {
        guard let new else { connected = false; return }
        connected = true
        for j in jobs where j.isLive && !held.contains(j.id) {
            // A job that just ended stays put for a few seconds, showing its result in place.
            if let n = new.first(where: { $0.id == j.id }), !n.isLive { hold(j.id) }
        }
        if new != jobs { jobs = new }
        record(new)
        if selectedId.isEmpty == false, selected == nil { selectedId = "" }
        DockProgress.update(progress)
    }

    private func hold(_ id: String) {
        held.insert(id)
        Task { try? await Task.sleep(for: .seconds(Self.holdSeconds)); held.remove(id); jobs = jobs }
    }

    /// Speed graph samples: bytes that landed between polls, averaged over ~3 s
    /// (yt-dlp's own speed spikes on fast fragments).
    private func record(_ list: [Job]) {
        let now = Date().timeIntervalSince1970 * 1000
        var bytes: [String: Double] = [:], moved = 0.0
        for j in list where j.status == "downloading" {
            bytes[j.id] = j.downloaded
            if let b = lastBytes[j.id] { moved += max(0, j.downloaded - b) }
        }
        let gap = lastT > 0 && now - lastT > 5000
        total = gap ? 0 : total + moved
        win = (gap ? [] : win.filter { now - $0.t <= 3000 }) + [(now, total)]
        let span = (now - win[0].t) / 1000
        let bps = span >= 1 ? (total - win[0].total) / span
            : list.filter { $0.status == "downloading" }.reduce(0) { $0 + $1.speed }
        lastT = now; lastBytes = bytes
        let kept = speed.filter { now - $0.t <= Self.historyMs }
        let next = (bps > 0 || kept.contains { $0.bps > 0 }) ? kept + [SpeedSample(t: now, bps: bps)] : []
        if !(next.isEmpty && speed.isEmpty) { speed = next }
    }

    // MARK: settings
    func loadSettings() async {
        if let s = try? await api.settings() { settings = s; download.fmt = s.quality }
    }
    func save(_ patch: (inout AppSettings) -> Void) {
        var s = settings; patch(&s); settings = s
        Task {
            do { settings = try await api.saveSettings(s); alert = "" }
            catch { alert = error.localizedDescription; await loadSettings() }
        }
    }

    // MARK: actions
    private func run(_ work: @escaping () async throws -> Void) {
        Task { do { try await work(); alert = "" } catch { alert = error.localizedDescription } }
    }

    func submit(_ text: String? = nil) {
        let urls = (text ?? linkText).split(whereSeparator: \.isWhitespace).map(String.init)
            .filter { $0.hasPrefix("http://") || $0.hasPrefix("https://") }
        guard !urls.isEmpty else { alert = "Paste a link that starts with http:// or https://"; return }
        saving = true
        let opts = download
        Task {
            do { try await api.download(opts, urls: urls); alert = ""; if text == nil { linkText = "" }; selectedId = "" }
            catch { alert = error.localizedDescription }
            saving = false
        }
    }
    func drop(_ text: String) {
        guard text.contains("http") else { return }
        submit(text)
    }

    func cancel(_ j: Job) { run { try await self.api.cancel(j.id) } }
    func clearFinished() { run { try await self.api.clear() } }
    func stopAll() { for j in liveJobs { cancel(j) } }
    func remove(_ j: Job) {
        let i = list.firstIndex { $0.id == j.id }
        run { try await self.api.remove(j.id) }
        // Move the selection to a neighbour so ⌫ can be repeated.
        let rest = list.filter { $0.id != j.id }
        selectedId = i.flatMap { rest.indices.contains($0) ? rest[$0].id : rest.last?.id } ?? ""
    }
    func open(_ j: Job) { run { try await self.api.open(j.id) } }
    func reveal(_ j: Job) { run { try await self.api.reveal(j.id) } }
    func openFolder() {
        let p = settings.resolved_out_dir
        if !p.isEmpty { NSWorkspace.shared.open(URL(fileURLWithPath: p)) }
    }
    func retry(_ j: Job) {
        run { try await self.api.retry(j.id, browser: self.download.cookies_from_browser, proxy: self.download.proxy) }
        selectedId = ""
    }
    var browserName: String { download.cookies_from_browser.isEmpty ? (settings.browsers.first ?? "chrome") : download.cookies_from_browser }
    func fix(_ j: Job) {
        let f = failure(j.error)
        guard f.fix != .none else { return }  // ⌘K reaches here for any failed job
        if f.fix == .cookies {
            run {
                let used = try await self.api.openPage(j.id, browser: self.browserName)
                if !used.isEmpty { self.download.cookies_from_browser = used }
                self.opened.insert(j.id)
            }
        } else { openSettings("network") }
    }
    func openSettings(_ section: String = "appearance") {
        showOptions = false; settingsSection = section; showSettings = true
    }
    func back() { showSettings = false }

    func move(_ d: Int) {
        let l = list
        guard !l.isEmpty else { return }
        let i = l.firstIndex { $0.id == selectedId }
        selectedId = l[i.map { max(0, min(l.count - 1, $0 + d)) } ?? (d > 0 ? 0 : l.count - 1)].id
    }

    /// ⌫ on the list: stop a live job, delete a finished or failed one.
    func deleteSelected() {
        guard let j = selected else { return }
        j.isLive ? cancel(j) : remove(j)
    }

    // MARK: extension
    var pairing = false
    var paired = false
    var copied = false
    var extDir = ""
    func connectExtension() {
        Task {
            do {
                let before = try await api.extensionToken().seen
                try await api.pairStart(browser: browserName)
                pairing = true; paired = false
                let end = Date().addingTimeInterval(120)
                while pairing && Date() < end {
                    try? await Task.sleep(for: .seconds(1))
                    if let t = try? await api.extensionToken(), t.seen > before { paired = true; break }
                }
                pairing = false
            } catch { pairing = false; alert = error.localizedDescription }
        }
    }
    func copyToken() {
        Task {
            guard let t = try? await api.extensionToken() else { alert = "Could not copy the token."; return }
            extDir = t.dir
            NSPasteboard.general.clearContents(); NSPasteboard.general.setString(t.token, forType: .string)
            copied = true
            try? await Task.sleep(for: .seconds(2)); copied = false
        }
    }
    func loadExtDir() { Task { extDir = (try? await api.extensionToken().dir) ?? "" } }

    var checking = false
    var engineNote = ""
    func checkEngine() {
        checking = true; engineNote = ""
        Task {
            do { engineNote = try await api.updateEngine() } catch { alert = error.localizedDescription }
            checking = false
            if let e = try? await api.engine() { engineLine = e.line; engineVersion = e.engine?.version ?? "" }
        }
    }
}

/// A thin bar on the Dock tile while something is downloading.
@MainActor
enum DockProgress {
    private static var last: Double? = nil
    private static let tile = DockTileView()
    static func update(_ p: Double?) {
        let q = p.map { (($0 * 100).rounded()) / 100 }
        guard q != last else { return }
        last = q
        tile.progress = q ?? 0
        NSApp.dockTile.contentView = q == nil ? nil : tile
        NSApp.dockTile.display()
    }
}
final class DockTileView: NSView {
    var progress = 0.0
    init() { super.init(frame: NSRect(x: 0, y: 0, width: 128, height: 128)) }
    required init?(coder: NSCoder) { fatalError() }
    override func draw(_ r: NSRect) {
        NSApp.applicationIconImage.draw(in: bounds)
        let track = NSRect(x: 14, y: 8, width: bounds.width - 28, height: 7)
        NSColor.black.withAlphaComponent(0.55).setFill()
        NSBezierPath(roundedRect: track, xRadius: 3.5, yRadius: 3.5).fill()
        NSColor.white.setFill()
        NSBezierPath(roundedRect: NSRect(x: track.minX, y: track.minY, width: max(7, track.width * progress), height: 7), xRadius: 3.5, yRadius: 3.5).fill()
    }
}
