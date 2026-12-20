import SwiftUI

struct SettingsView: View {
    @Environment(Store.self) private var store
    private static let sections: [(String, String)] = [
        ("appearance", "General"), ("downloads", "Downloads"), ("network", "Network & sign-in"),
        ("extension", "Browser extension"), ("engine", "Engine"),
    ]

    var body: some View {
        let title = Self.sections.first { $0.0 == store.settingsSection }?.1 ?? "General"
        HStack(spacing: Theme.gutter) {
            VStack(alignment: .leading, spacing: 2) {
                ForEach(Self.sections, id: \.0) { id, name in
                    let on = store.settingsSection == id
                    Button { store.settingsSection = id } label: {
                        Text(name).font(Theme.body.weight(on ? .medium : .regular))
                            .foregroundStyle(on ? Theme.fg : Theme.dim)
                            .padding(.horizontal, 10).frame(maxWidth: .infinity, minHeight: Theme.controlH, alignment: .leading)
                            .background(RoundedRectangle(cornerRadius: Theme.rRow, style: .continuous).fill(on ? Theme.selected : .clear))
                            .contentShape(Rectangle())
                    }.buttonStyle(.plain).accessibilityAddTraits(on ? .isSelected : [])
                }
                Spacer()
            }.padding(Theme.gutter).frame(width: 220).panel()

            // One section at a time: no scrolling machinery to keep in sync with the sidebar.
            ScrollView {
                VStack(alignment: .leading, spacing: 0) {
                    Text(title).font(Theme.title).padding(.bottom, 10)
                    switch store.settingsSection {
                    case "downloads": Downloads()
                    case "network": Network()
                    case "extension": Extension()
                    case "engine": EngineSection()
                    default: General()
                    }
                }
                .frame(maxWidth: 640, alignment: .leading).padding(Theme.pad)
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            .panel()
        }
        .padding(Theme.gutter)
    }
}

private func note(_ t: String) -> some View {
    Text(t).font(Theme.caption).foregroundStyle(Theme.faint).fixedSize(horizontal: false, vertical: true).padding(.vertical, 10)
}

private struct General: View {
    @Environment(Store.self) private var store
    var body: some View {
        let s = store.settings
        SettingRow(title: "Theme", note: "Auto matches macOS.") {
            HStack(spacing: 4) {
                ForEach(["auto", "light", "dark"], id: \.self) { t in
                    Button(t.capitalized) { store.save { $0.theme = t } }.buttonStyle(QuietStyle(on: s.theme == t))
                        .accessibilityAddTraits(s.theme == t ? .isSelected : [])
                }
            }
        }
        ToggleRow(title: "Save copied links",
                  note: s.clipboard ? "Copy a video link anywhere and vidgrab saves it." : "vidgrab can’t read the clipboard on this Mac.",
                  isOn: Binding(get: { s.watch_clipboard }, set: { v in store.save { $0.watch_clipboard = v } }))
            .disabled(!s.clipboard)
        ToggleRow(title: "Notify when a download finishes", note: "Shows a notification and plays a sound.",
                  isOn: Binding(get: { s.notify }, set: { v in store.save { $0.notify = v } }))
        ToggleRow(title: "Resume unfinished downloads on launch", note: "Continues from the part already saved.",
                  isOn: Binding(get: { s.resume_on_launch }, set: { v in store.save { $0.resume_on_launch = v } }))
    }
}

private struct Downloads: View {
    @Environment(Store.self) private var store
    var body: some View {
        SettingRow(title: "Default quality", note: "The quality menu starts here each launch.") {
            PickMenu(title: "Default quality", selection: Binding(get: { store.settings.quality }, set: { v in store.save { $0.quality = v } }),
                     options: [("best", "Best available"), ("1080p", "Full HD (1080p)"), ("720p", "HD (720p)"),
                               ("480p", "Standard (480p)"), ("smallest", "Smallest file"), ("audio", "Audio only (MP3)")])
        }
        SettingRow(title: "Downloads at once", note: "More is rarely faster. Your connection is usually the limit.") {
            PickMenu(title: "Downloads at once", selection: Binding(get: { store.settings.workers }, set: { v in store.save { $0.workers = v } }),
                     options: (1...8).map { ($0, "\($0)") })
        }
        SettingRow(title: "Save videos to", note: shortenHome(store.settings.resolved_out_dir)) {
            HStack(spacing: 4) {
                Button("Choose…") { if let p = chooseFolder(store.settings.resolved_out_dir) { store.save { $0.out_dir = p } } }.buttonStyle(QuietStyle())
                if !store.settings.out_dir.isEmpty { Button("Reset") { store.save { $0.out_dir = "" } }.buttonStyle(QuietStyle()) }
            }
        }
        Leftovers()
    }
}

private struct Network: View {
    @Environment(Store.self) private var store
    var body: some View {
        @Bindable var store = store
        note("These apply to new downloads and reset when you quit vidgrab.")
        SettingRow(title: "Use cookies from", note: "Lets vidgrab download what your account can watch.") {
            PickMenu(title: "Use cookies from", selection: $store.download.cookies_from_browser,
                     options: [("", "No browser")] + ["chrome", "safari", "firefox", "edge", "brave", "chromium", "vivaldi", "opera"].map { ($0, $0.capitalized) })
        }
        SettingRow(title: "Proxy") { Field(label: "Proxy", prompt: "socks5://127.0.0.1:1080", text: $store.download.proxy) }
        SettingRow(title: "Speed limit", note: "Per second. Empty means no limit.") {
            Field(label: "Speed limit", prompt: "2M", text: $store.download.rate_limit)
        }
        SettingRow(title: "Connections per download") {
            Field(label: "Connections per download", prompt: "16", text: $store.download.connections)
        }
        SettingRow(title: "Downloader") {
            PickMenu(title: "Downloader", selection: $store.download.downloader,
                     options: [("auto", "Automatic (fastest)"), ("native", "Built-in (exact progress)"), ("aria2c", "aria2c (estimated progress)")])
        }
        note("DRM-protected videos can’t be saved, with or without cookies.")
    }
}

private struct Extension: View {
    @Environment(Store.self) private var store
    var body: some View {
        note("The extension sends videos from your browser, signed in as you. Use it for sites that block direct downloads.")
        SettingRow(title: store.paired ? "Connected" : store.pairing ? "Waiting for the extension…" : "Not connected", note: help) {
            HStack(spacing: 4) {
                Button("Connect") { store.connectExtension() }.buttonStyle(QuietStyle()).disabled(store.pairing)
                Button(store.copied ? "Copied" : "Copy token") { store.copyToken() }.buttonStyle(QuietStyle())
            }
        }
        .onAppear { store.loadExtDir() }
    }
    private var help: String {
        if store.paired { return "" }
        let dir = store.extDir.isEmpty ? "the extension folder" : shortenHome(store.extDir)
        return "Load \(dir) in your browser as an unpacked extension, then press Connect."
    }
}

private struct EngineSection: View {
    @Environment(Store.self) private var store
    var body: some View {
        SettingRow(title: "yt-dlp \(store.engineVersion)", note: store.engineNote.isEmpty ? "Sites change often. An update fixes most failed downloads." : store.engineNote) {
            Button(store.checking ? "Checking…" : "Check for updates") { store.checkEngine() }.buttonStyle(QuietStyle()).disabled(store.checking)
        }
        note(store.engineLine).textSelection(.enabled)
    }
}


/// Pieces of stopped or failed downloads in the save folder; moved to the Trash, so recoverable.
private struct Leftovers: View {
    @State private var found = API.Leftovers()
    @State private var busy = false
    var body: some View {
        SettingRow(title: "Leftover files",
            note: found.count == 0 ? "None. Stopped and failed downloads leave partial files in the save folder."
                : "\(found.count) partial file\(found.count == 1 ? "" : "s"), \(ByteCountFormatter.string(fromByteCount: Int64(found.bytes), countStyle: .file)), from downloads no longer in your list. Files you can still resume are kept.") {
            Button(busy ? "Moving…" : "Move to Trash") {
                busy = true
                Task { try? await API(port: EngineHost.port).cleanup(); await load(); busy = false }
            }.buttonStyle(QuietStyle()).disabled(found.count == 0 || busy)
        }
        .task { await load() }
    }
    private func load() async { if let f = try? await API(port: EngineHost.port).leftovers() { found = f } }
}
