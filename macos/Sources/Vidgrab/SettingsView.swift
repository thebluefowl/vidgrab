import SwiftUI

struct SettingsView: View {
    @Environment(Store.self) private var store
    private static let sections: [(String, String)] = [
        ("appearance", "Appearance & app"), ("downloads", "Downloads"), ("network", "Network & sign-in"),
        ("extension", "Browser extension"), ("engine", "Engine"),
    ]

    var body: some View {
        HStack(spacing: 12) {
            VStack(alignment: .leading, spacing: 2) {
                ForEach(Self.sections, id: \.0) { id, name in
                    Button { store.settingsSection = id } label: {
                        Text(name).font(.system(size: 14, weight: store.settingsSection == id ? .semibold : .regular))
                            .foregroundStyle(store.settingsSection == id ? Theme.fg : Theme.dim)
                            .padding(.horizontal, 12).padding(.vertical, 8).frame(maxWidth: .infinity, alignment: .leading)
                            .background(RoundedRectangle(cornerRadius: 11, style: .continuous)
                                .fill(store.settingsSection == id ? Theme.ink.opacity(0.1) : .clear))
                            .contentShape(Rectangle())
                    }.buttonStyle(.plain)
                }
                Spacer()
            }.padding(8).frame(width: 220)

            // One section at a time: no scrolling machinery to keep in sync with the sidebar.
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    switch store.settingsSection {
                    case "downloads": Downloads()
                    case "network": Network()
                    case "extension": Extension()
                    case "engine": EngineSection()
                    default: Appearance()
                    }
                }
                .frame(maxWidth: 640, alignment: .leading).padding(.horizontal, 32).padding(.vertical, 24)
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            .background(RoundedRectangle(cornerRadius: 22, style: .continuous).fill(Theme.panel))
        }
        .padding(12)
    }
}

private struct Row<C: View>: View {
    let title: String, note: String
    @ViewBuilder var control: () -> C
    var body: some View {
        HStack(spacing: 16) {
            VStack(alignment: .leading, spacing: 2) {
                Text(title).font(.system(size: 14, weight: .semibold))
                if !note.isEmpty { Text(note).font(.system(size: 12.5)).foregroundStyle(Theme.faint) }
            }
            Spacer(minLength: 8)
            control()
        }
        .padding(.vertical, 10)
        .overlay(alignment: .bottom) { Rectangle().fill(Theme.line).frame(height: 1) }
    }
}
private func h3(_ t: String) -> some View { Text(t).font(.system(size: 17, weight: .medium)).padding(.bottom, 4) }

private struct Appearance: View {
    @Environment(Store.self) private var store
    var body: some View {
        h3("Appearance & app")
        Row(title: "Appearance", note: "Auto follows your system.") {
            HStack(spacing: 4) {
                ForEach(["auto", "light", "dark"], id: \.self) { t in
                    Button(t.capitalized) { store.save { $0.theme = t } }.buttonStyle(QuietStyle(on: store.settings.theme == t))
                }
            }
        }
        check("Watch my clipboard", "Copy any video link and it saves itself", store.settings.watch_clipboard, enabled: store.settings.clipboard) { v in store.save { $0.watch_clipboard = v } }
        check("Notify me when a download finishes", "Notification with a sound", store.settings.notify) { v in store.save { $0.notify = v } }
        check("Pick up unfinished downloads on launch", "Continues from the partial file", store.settings.resume_on_launch) { v in store.save { $0.resume_on_launch = v } }
    }
    private func check(_ t: String, _ d: String, _ on: Bool, enabled: Bool = true, _ set: @escaping (Bool) -> Void) -> some View {
        Toggle(isOn: Binding(get: { on }, set: set)) {
            VStack(alignment: .leading, spacing: 0) {
                Text(t).font(.system(size: 14)); Text(d).font(.system(size: 12)).foregroundStyle(Theme.faint)
            }
        }.toggleStyle(.checkbox).disabled(!enabled).padding(.vertical, 4)
    }
}

private struct Downloads: View {
    @Environment(Store.self) private var store
    var body: some View {
        h3("Downloads")
        Row(title: "Start new downloads at", note: "What the quality menu says when the app opens.") {
            Picker("", selection: Binding(get: { store.settings.quality }, set: { v in store.save { $0.quality = v } })) {
                Text("Best available").tag("best"); Text("Full HD (1080p)").tag("1080p"); Text("HD (720p)").tag("720p")
                Text("Standard (480p)").tag("480p"); Text("Smallest file").tag("smallest"); Text("Audio only").tag("audio")
            }.labelsHidden().frame(width: 190)
        }
        Row(title: "Download at once", note: "More is not always faster; the link is usually the limit.") {
            Picker("", selection: Binding(get: { store.settings.workers }, set: { v in store.save { $0.workers = v } })) {
                ForEach(1...8, id: \.self) { Text("\($0)").tag($0) }
            }.labelsHidden().frame(width: 90)
        }
        Row(title: "Save videos to", note: shortenHome(store.settings.resolved_out_dir)) {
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
        h3("Network & sign-in")
        Text("For new downloads, until you quit vidgrab.").font(.system(size: 12.5)).foregroundStyle(Theme.faint)
        lbl("Sign in as me, using cookies from") {
            Picker("", selection: $store.download.cookies_from_browser) {
                Text("Don't use my cookies").tag("")
                ForEach(["chrome", "safari", "firefox", "edge", "brave", "chromium", "vivaldi", "opera"], id: \.self) { Text($0.capitalized).tag($0) }
            }.labelsHidden()
        }
        lbl("Proxy") { TextField("socks5://127.0.0.1:1080", text: $store.download.proxy).textFieldStyle(.roundedBorder) }
        lbl("Speed limit") { TextField("unlimited, or 2M", text: $store.download.rate_limit).textFieldStyle(.roundedBorder) }
        lbl("Parallel pieces") { TextField("16", text: $store.download.connections).textFieldStyle(.roundedBorder) }
        lbl("Transfer method") {
            Picker("", selection: $store.download.downloader) {
                Text("Automatic (fastest)").tag("auto"); Text("Built-in (exact progress)").tag("native")
                Text("aria2c (estimated progress)").tag("aria2c")
            }.labelsHidden()
        }
        Text("Cookies let vidgrab reach videos your own account can see. Encrypted (DRM) videos are refused either way.")
            .font(.system(size: 12.5)).foregroundStyle(Theme.faint)
    }
    private func lbl<C: View>(_ t: String, @ViewBuilder _ c: () -> C) -> some View {
        VStack(alignment: .leading, spacing: 5) { Text(t).font(.system(size: 12.5)).foregroundStyle(Theme.dim); c() }
    }
}

private struct Extension: View {
    @Environment(Store.self) private var store
    var body: some View {
        h3("Browser extension")
        Row(title: "Browser extension", note: note) {
            HStack(spacing: 4) {
                Button("Connect extension") { store.connectExtension() }.buttonStyle(PillStyle())
                Button(store.copied ? "Copied" : "Copy token") { store.copyToken() }.buttonStyle(QuietStyle())
            }
        }
        .onAppear { store.loadExtDir() }
    }
    private var note: String {
        let lead = "Send videos from your browser with your real session, for sites that block downloads. "
        if store.pairing { return lead + "Waiting for the extension… (load it first as an unpacked extension from \(shortenHome(store.extDir.isEmpty ? "the extension folder" : store.extDir)))" }
        if store.paired { return lead + "Connected ✓" }
        return lead + "Load it once as an unpacked extension, then connect."
    }
}

private struct EngineSection: View {
    @Environment(Store.self) private var store
    var body: some View {
        h3("Engine")
        Row(title: "Download engine", note: store.engineNote.isEmpty ? "yt-dlp \(store.engineVersion). Sites change constantly; updating fixes most failures." : store.engineNote) {
            Button(store.checking ? "Checking…" : "Check for updates") { store.checkEngine() }.buttonStyle(QuietStyle()).disabled(store.checking)
        }
        Text(store.engineLine).font(.system(size: 12)).foregroundStyle(Theme.faint).padding(.top, 8)
    }
}


/// Pieces of stopped or failed downloads in the save folder; moved to the Trash, so recoverable.
private struct Leftovers: View {
    @State private var found = API.Leftovers()
    @State private var busy = false
    var body: some View {
        Row(title: "Leftover pieces",
            note: found.count == 0 ? "None. Unfinished downloads leave .part and fragment files here."
                : "\(found.count) file\(found.count == 1 ? "" : "s"), \(ByteCountFormatter.string(fromByteCount: Int64(found.bytes), countStyle: .file)) from stopped or failed downloads. Removing them means those can't resume.") {
            Button(busy ? "Moving…" : "Move to Trash") {
                busy = true
                Task { try? await API(port: EngineHost.port).cleanup(); await load(); busy = false }
            }.buttonStyle(QuietStyle()).disabled(found.count == 0 || busy)
        }
        .task { await load() }
    }
    private func load() async { if let f = try? await API(port: EngineHost.port).leftovers() { found = f } }
}
