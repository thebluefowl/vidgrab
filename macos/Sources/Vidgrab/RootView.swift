import SwiftUI
import UniformTypeIdentifiers

struct RootView: View {
    @Environment(Store.self) private var store
    @State private var dropping = false

    var body: some View {
        ZStack(alignment: .top) {
            Theme.bg
            Grain()
            if store.needsSetup { SetupView() } else { VStack(spacing: 0) {
                BarView()
                Hairline()
                if !store.alert.isEmpty { AlertBar() }
                if !store.tools.missing.isEmpty && !store.showSettings { ToolsBar() }
                if store.showSettings { SettingsView() } else { MainView() }
            } }
            if dropping { DropOverlay() }
        }
        .ignoresSafeArea()
        .frame(minWidth: 640, minHeight: 520)
        .background(WindowConfigurator())
        .preferredColorScheme(store.settings.theme == "light" ? .light : store.settings.theme == "dark" ? .dark : nil)
        .onDrop(of: [.url, .plainText], isTargeted: $dropping) { providers in
            for p in providers {
                if p.canLoadObject(ofClass: URL.self) {
                    _ = p.loadObject(ofClass: URL.self) { u, _ in if let u { Task { @MainActor in store.drop(u.absoluteString) } } }
                } else {
                    _ = p.loadObject(ofClass: NSString.self) { s, _ in if let s = s as? String { Task { @MainActor in store.drop(s) } } }
                }
            }
            return true
        }
        .monospacedDigit()
    }
}

struct AlertBar: View {
    @Environment(Store.self) private var store
    var body: some View {
        HStack(alignment: .top) {
            Text(store.alert).font(Theme.body).textSelection(.enabled).padding(.top, 7).frame(maxWidth: .infinity, alignment: .leading)
            Button { store.alert = "" } label: { Image(systemName: "xmark").font(.system(size: 11, weight: .semibold)) }
                .buttonStyle(IconStyle()).accessibilityLabel("Dismiss").help("Dismiss")
        }
        .padding(.leading, 16).padding(.trailing, 6).padding(.vertical, 4)
        .card(fill: Theme.badBg, stroke: Theme.bad.opacity(0.4))
        .padding(.horizontal, Theme.gutter).padding(.top, 8)
    }
}

/// Offers to fetch ffmpeg/deno when this Mac has none, so nobody needs Homebrew.
struct ToolsBar: View {
    @Environment(Store.self) private var store
    private var t: ToolsStatus { store.tools }
    private var what: String {
        let ff = t.missing.contains("ffmpeg"), js = t.missing.contains("deno")
        return ff && js ? "Full quality and YouTube need ffmpeg and deno."
            : ff ? "Full quality needs ffmpeg to join video and audio." : "YouTube needs deno."
    }
    var body: some View {
        HStack(spacing: 12) {
            VStack(alignment: .leading, spacing: 2) {
                Text(t.installing ? "Downloading… \(t.total > 0 ? t.done * 100 / t.total : 0)%" : what).font(Theme.body)
                Text(t.error.isEmpty ? "One-time download, \(ByteCountFormatter.string(fromByteCount: Int64(t.total > 0 ? t.total : t.bytes), countStyle: .file))." : "Download failed: \(t.error)")
                    .font(Theme.caption).foregroundStyle(t.error.isEmpty ? Theme.faint : Theme.bad)
            }.frame(maxWidth: .infinity, alignment: .leading)
            if t.installing {
                ProgressLine(value: Double(t.done) / Double(max(t.total, 1))).frame(width: 120)
            } else {
                Button(t.error.isEmpty ? "Download" : "Try again") { store.installTools() }.buttonStyle(PillStyle())
            }
        }
        .padding(.horizontal, 16).padding(.vertical, 10)
        .card()
        .padding(.horizontal, Theme.gutter).padding(.top, 8)
    }
}

/// First launch: fetch ffmpeg/deno before the app proper, so downloads work right away.
struct SetupView: View {
    @Environment(Store.self) private var store
    private var t: ToolsStatus { store.tools }
    private func mb(_ n: Int) -> String { ByteCountFormatter.string(fromByteCount: Int64(n), countStyle: .file) }
    private var size: String { mb(t.total > 0 ? t.total : t.bytes) }
    var body: some View {
        VStack(spacing: 0) {
            Image(nsImage: NSApp.applicationIconImage).resizable().frame(width: 72, height: 72)
            Text("One more step").font(Theme.headline.weight(.semibold)).padding(.top, 14)
            Text("vidgrab needs ffmpeg and deno to download most videos.")
                .font(Theme.body).foregroundStyle(Theme.dim).padding(.top, 6)

            VStack(spacing: 0) {
                if t.missing.contains("ffmpeg") { row("film", "ffmpeg", "Merges video and audio into one file") }
                if t.missing.contains("ffmpeg") && t.missing.contains("deno") { Hairline().padding(.leading, 52) }
                if t.missing.contains("deno") { row("play.rectangle", "deno", "Needed for YouTube") }
            }
            .card()
            .padding(.top, 24)

            Group {
                if t.installing {
                    VStack(spacing: 8) {
                        ProgressLine(value: Double(t.done) / Double(max(t.total, 1)))
                        Text("Downloading \(mb(t.done)) of \(size)").font(Theme.caption).foregroundStyle(Theme.faint)
                    }
                } else {
                    VStack(spacing: 10) {
                        if !t.error.isEmpty {
                            Label("Download failed: \(t.error)", systemImage: "exclamationmark.triangle.fill")
                                .font(Theme.caption).foregroundStyle(Theme.bad).multilineTextAlignment(.center)
                        }
                        Button { store.installTools() } label: {
                            Text(t.error.isEmpty ? "Download (\(size))" : "Try again").frame(maxWidth: .infinity)
                        }.buttonStyle(PillStyle(filled: true)).keyboardShortcut(.defaultAction)
                        Button("Skip for now") { store.skipSetup() }.buttonStyle(TextBtn(dim: true))
                            .help("You can download them later from the banner in the main window")
                    }
                }
            }
            .frame(height: 96, alignment: .top).padding(.top, 20)

        }
        .frame(width: 400)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .animation(.easeOut(duration: 0.2), value: t.installing)
    }
    private func row(_ icon: String, _ name: String, _ why: String) -> some View {
        HStack(spacing: 14) {
            Image(systemName: icon).font(Theme.lead).foregroundStyle(Theme.dim)
                .frame(width: 26, height: 26).background(RoundedRectangle(cornerRadius: Theme.rChip, style: .continuous).fill(Theme.wash))
                .accessibilityHidden(true)
            RowText(title: name, note: why)
            Spacer()
        }
        .padding(.horizontal, 13).padding(.vertical, 11)
    }
}

struct DropOverlay: View {
    var body: some View {
        ZStack {
            Color.black.opacity(0.6)
            VStack(spacing: 6) {
                Text("Drop to save").font(Theme.title.weight(.medium))
                Text("A link, or text with links in it").font(Theme.body).foregroundStyle(Theme.faint)
            }
            .padding(.horizontal, 44).padding(.vertical, 32)
            .panel()
            .overlay(RoundedRectangle(cornerRadius: Theme.rPanel, style: .continuous).strokeBorder(Theme.ink.opacity(0.55), lineWidth: 2))
        }
        .allowsHitTesting(false)
    }
}

// MARK: bar

struct BarView: View {
    @Environment(Store.self) private var store

    var body: some View {
        HStack(spacing: 18) {
            Color.clear.frame(width: 70, height: 1)  // the traffic lights float here
            if store.showSettings { settingsBar } else { mainBar }
        }
        .padding(.trailing, 16)
        .frame(height: WindowConfigurator.barHeight)
        .background(Color.clear.contentShape(Rectangle()).gesture(WindowDragGesture()))
    }

    private var settingsBar: some View {
        HStack(spacing: 18) {
            Button { store.back() } label: {
                HStack(spacing: 0) { Text("‹ Downloads"); Kbd(s: "⌘[") }
            }.buttonStyle(TextBtn())
            Spacer()
            Text("Settings").font(Theme.body.weight(.medium))
            Spacer()
        }
    }

    private var mainBar: some View {
        @Bindable var store = store
        return HStack(spacing: 10) {
            Spacer(minLength: 0)
            // Paste → pick quality → Save, left to right; quality sits inside the field it applies to.
            HStack(spacing: 0) {
                TextField("Paste a link", text: $store.linkText)
                    .textFieldStyle(.plain).font(Theme.body)
                    .onSubmit { store.submit() }
                    .padding(.leading, 16)
                Rectangle().fill(Theme.lineStrong).frame(width: 1, height: 18).padding(.horizontal, 4)
                Menu {
                    Picker("Quality", selection: $store.download.fmt) {
                        Section("Video") {
                            Text("Best available").tag("best"); Text("Full HD (1080p)").tag("1080p")
                            Text("HD (720p)").tag("720p"); Text("Standard (480p)").tag("480p")
                            Text("Smallest file").tag("smallest")
                        }
                        Section("Audio") { Text("Audio only (MP3)").tag("audio") }
                    }.pickerStyle(.inline).labelsHidden()
                } label: {
                    HStack(spacing: 6) {
                        Text(qualityMenuLabel(store.download.fmt)).font(Theme.label).foregroundStyle(Theme.fg2)
                        Image(systemName: "chevron.down").font(.system(size: 9, weight: .semibold)).foregroundStyle(Theme.dim)
                    }
                    .padding(.horizontal, 12).frame(height: Theme.controlH).contentShape(Rectangle())
                }
                .menuStyle(.button).buttonStyle(.plain).menuIndicator(.hidden).fixedSize()
                .help("Quality for this download").accessibilityLabel("Quality")
                Rectangle().fill(Theme.lineStrong).frame(width: 1, height: 18)
                Button { store.showOptions.toggle() } label: {
                    Image(systemName: "slider.horizontal.3").font(Theme.label.weight(.medium))
                        .overlay(alignment: .topTrailing) {
                            // Something non-default is set: visible before pressing Save.
                            if store.download.optionsChanged {
                                Circle().fill(Theme.fg).frame(width: 6, height: 6).offset(x: 4, y: -3)
                            }
                        }
                }
                .buttonStyle(IconStyle(on: store.showOptions, width: 40))
                .accessibilityLabel(store.download.optionsChanged ? "Options, some are on" : "Options")
                .help(store.download.optionsChanged ? "Options for this download (some are on) ⌘E" : "Options for this download ⌘E")
                .popover(isPresented: $store.showOptions, arrowEdge: .bottom) { OptionsView() }
                .padding(.trailing, 4)
            }
            .frame(height: Theme.controlH).frame(maxWidth: 560)
            .overlay(Capsule().strokeBorder(Theme.lineStrong, lineWidth: 1))
            .contentShape(Capsule())

            Button { store.submit() } label: {
                HStack(spacing: 0) { Text("Save"); Kbd(s: "⌘S", onFill: true) }
            }
            .buttonStyle(PillStyle(filled: true))
            .opacity(store.linkText.isEmpty && !store.saving ? 0.5 : 1)  // still clickable: it says what's missing
            .disabled(store.saving)
            Spacer(minLength: 0)
            // App-wide Settings sits alone, so it can't be mistaken for per-download Options.

            Button { store.openSettings() } label: {
                Image(systemName: "gearshape").font(Theme.lead)
            }.buttonStyle(IconStyle()).accessibilityLabel("Settings").help("Settings ⌘,")
        }
    }
}

// MARK: main

struct MainView: View {
    @Environment(Store.self) private var store
    var body: some View {
        // Two equal columns whatever the content says, so selecting a long title can't shove the divider.
        GeometryReader { g in
            let w = (g.size.width - Theme.gutter) / 2
            HStack(spacing: Theme.gutter) {
                Group {
                    if let j = store.showJob { DetailView(job: j) } else { SpeedView() }
                }
                .padding(.horizontal, Theme.pad).padding(.top, Theme.pad).padding(.bottom, 18)
                .frame(width: w, height: g.size.height, alignment: .topLeading)
                .panel()

                ListPane()
                    .frame(width: w, height: g.size.height)
                    .panel()
            }
        }
        .padding(Theme.gutter)
    }
}

struct ListPane: View {
    @Environment(Store.self) private var store
    var body: some View {
        let list = store.list
        VStack(alignment: .leading, spacing: 0) {
            HStack(alignment: .firstTextBaseline) {
                Text("Downloads").font(Theme.title)
                Spacer()
                // A dead engine is otherwise silent: the list just stops moving.
                if !store.connected && !store.starting {
                    Text("Engine not responding").font(Theme.caption).foregroundStyle(Theme.bad)
                } else {
                    Text(store.liveJobs.isEmpty ? (list.isEmpty ? "" : "\(list.count) total") : "\(store.liveJobs.count) saving")
                        .font(Theme.caption).foregroundStyle(Theme.faint)
                }
            }.padding(.horizontal, 10).padding(.bottom, 10)

            if list.isEmpty {
                VStack(spacing: 8) {
                    Text(store.starting ? "Starting…" : "Nothing saved yet").font(Theme.title)
                    Text("Paste a link above and press Save, or drop one anywhere on this window.")
                        .font(Theme.body).foregroundStyle(Theme.faint).multilineTextAlignment(.center).frame(maxWidth: 280)
                        .opacity(store.starting ? 0 : 1)
                }.frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                ScrollViewReader { proxy in
                    ScrollView {
                        LazyVStack(spacing: 0) {
                            ForEach(Array(list.enumerated()), id: \.element.id) { i, j in
                                JobRow(job: j, index: i + 1, selected: j.id == store.selectedId)
                                    .equatable()
                                    .id(j.id)
                                    .onTapGesture { store.selectedId = j.id }
                                    .accessibilityElement(children: .combine)
                                    .accessibilityAddTraits(j.id == store.selectedId ? [.isButton, .isSelected] : .isButton)
                            }
                        }
                    }
                    .onChange(of: store.selectedId) { _, id in if !id.isEmpty { proxy.scrollTo(id) } }
                }
                if list.contains(where: { !$0.isLive }) {
                    HStack {
                        Button("Clear list") { store.clearFinished() }.buttonStyle(TextBtn(dim: true))
                            .help("Removes saved, stopped and failed downloads from this list. Files stay where they are.")
                        Spacer()
                    }.padding(.horizontal, 10).padding(.top, 8)
                }
            }
        }
        .padding(.horizontal, Theme.gutter).padding(.top, Theme.pad).padding(.bottom, 16)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
    }
}

struct JobRow: View, Equatable {
    let job: Job, index: Int, selected: Bool

    private var failureInfo: Failure? { job.status == "error" ? failure(job.error) : nil }
    private var sub: String {
        let s = site(job.url)
        if job.isBad { return [s, job.tries > 1 ? "\(job.tries) tries" : ""].filter { !$0.isEmpty }.joined(separator: " · ") }
        if job.status == "done" { return [s, whenText(job.finished)].filter { !$0.isEmpty }.joined(separator: " · ") }
        return s
    }
    private var right: String {
        switch job.status {
        case "downloading": return job.percent > 0 ? "\(Int(job.percent.rounded()))%" : "Starting"
        case "processing": return "Finishing"
        case "queued": return "Waiting"
        case "probing": return "Reading"
        case "done": let t = sizeText(job.total > 0 ? job.total : job.downloaded); return t == "—" ? "Saved" : t
        case "cancelled": return "Stopped"
        default: return failureInfo?.tag ?? "Failed"
        }
    }
    private var pct: Double { job.status == "processing" ? 1 : min(1, max(0, job.percent / 100)) }

    var body: some View {
        HStack(spacing: 12) {
            Text(String(format: "%02d", index)).font(Theme.caption).foregroundStyle(Theme.faint).frame(width: 24, alignment: .leading)
            Thumb(url: job.url, src: job.thumbnail, radius: Theme.rChip).frame(width: 44, height: 26)
            VStack(alignment: .leading, spacing: 0) {
                Text(cleanTitle(job.title)).font(Theme.lead).lineLimit(1)
                Text(sub).font(Theme.caption).foregroundStyle(Theme.faint).lineLimit(1)
            }.frame(maxWidth: .infinity, alignment: .leading)
            Text(job.isBad ? "—" : qualityLabel(job.format)).font(Theme.label).foregroundStyle(Theme.dim).frame(width: 52, alignment: .leading)
            HStack(spacing: 0) {
                if job.isBad { Circle().fill(job.status == "cancelled" ? Theme.faint : (failureInfo?.warn == true ? Theme.warn : Theme.bad)).frame(width: 6, height: 6).padding(.trailing, 6) }
                Text(right).font(Theme.label).foregroundStyle(Theme.fg2).lineLimit(1)
            }.frame(width: 76, alignment: .trailing)
        }
        .padding(.horizontal, 10).frame(height: 50)
        .background(RoundedRectangle(cornerRadius: Theme.rRow, style: .continuous).fill(selected ? Theme.selected : .clear))
        .overlay(alignment: .bottom) {
            if job.isLive {
                ProgressLine(value: pct, height: 2).padding(.leading, 80).padding(.trailing, 10)
            } else {
                Hairline()
            }
        }
        .contentShape(Rectangle())
    }
}
