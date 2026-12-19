import SwiftUI
import UniformTypeIdentifiers

struct RootView: View {
    @Environment(Store.self) private var store
    @State private var dropping = false

    var body: some View {
        ZStack(alignment: .top) {
            Theme.bg
            Grain()
            VStack(spacing: 0) {
                BarView()
                Rectangle().fill(Theme.line).frame(height: 1)
                if !store.alert.isEmpty { AlertBar() }
                if store.showSettings { SettingsView() } else { MainView() }
            }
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
            Text(store.alert).font(.system(size: 14)).padding(.top, 3).frame(maxWidth: .infinity, alignment: .leading)
            Button { store.alert = "" } label: { Image(systemName: "xmark").font(.system(size: 11, weight: .semibold)) }
                .buttonStyle(.plain).frame(width: 28, height: 28).foregroundStyle(Theme.dim)
        }
        .padding(.leading, 16).padding(.trailing, 10).padding(.vertical, 8)
        .background(RoundedRectangle(cornerRadius: 16, style: .continuous).fill(Theme.badBg))
        .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous).strokeBorder(Theme.bad.opacity(0.4)))
        .padding(.horizontal, 12).padding(.top, 8)
    }
}

struct DropOverlay: View {
    var body: some View {
        ZStack {
            Color.black.opacity(0.6)
            VStack(spacing: 6) {
                Text("Drop to save").font(.system(size: 20, weight: .medium))
                Text("Links and text with links").font(.system(size: 14)).foregroundStyle(Theme.faint)
            }
            .padding(.horizontal, 44).padding(.vertical, 32)
            .background(RoundedRectangle(cornerRadius: 28, style: .continuous).fill(Theme.panel))
            .overlay(RoundedRectangle(cornerRadius: 28, style: .continuous).strokeBorder(Theme.ink.opacity(0.6), lineWidth: 2))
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
                HStack(spacing: 0) { Text("‹ Downloads"); Kbd(s: "⌘[") }.font(.system(size: 14.5))
            }.buttonStyle(TextBtn())
            Spacer()
            Text("Settings").font(.system(size: 15, weight: .medium))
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
                    .textFieldStyle(.plain).font(.system(size: 14.5))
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
                        Text(qualityMenuLabel(store.download.fmt)).font(.system(size: 13.5)).foregroundStyle(Theme.fg.opacity(0.8))
                        Image(systemName: "chevron.down").font(.system(size: 9.5, weight: .semibold)).foregroundStyle(Theme.dim)
                    }
                    .padding(.horizontal, 12).frame(height: 34).contentShape(Rectangle())
                }
                .menuStyle(.button).buttonStyle(.plain).menuIndicator(.hidden).fixedSize()
                .help("Quality for this download")
                Rectangle().fill(Theme.lineStrong).frame(width: 1, height: 18)
                Button { store.showOptions.toggle() } label: {
                    Image(systemName: "slider.horizontal.3").font(.system(size: 13, weight: .medium))
                        .foregroundStyle(store.showOptions ? Theme.fg : Theme.dim)
                        .overlay(alignment: .topTrailing) {
                            // Something non-default is set: visible before pressing Save.
                            if store.download.optionsChanged {
                                Circle().fill(Theme.fg).frame(width: 6, height: 6).offset(x: 4, y: -3)
                            }
                        }
                        .frame(width: 40, height: 34).contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .help(store.download.optionsChanged ? "Options for this download (some are on) ⌘E" : "Options for this download ⌘E")
                .popover(isPresented: $store.showOptions, arrowEdge: .bottom) { OptionsView() }
                .padding(.trailing, 4)
            }
            .frame(height: 34).frame(maxWidth: 560)
            .overlay(Capsule().strokeBorder(Theme.lineStrong, lineWidth: 1))
            .contentShape(Capsule())

            Button { store.submit() } label: {
                HStack(spacing: 0) { Text("Save").fontWeight(.semibold); Text("⌘S").foregroundStyle(Theme.faintest).padding(.leading, 6) }
                    .font(.system(size: 14.5))
            }
            .buttonStyle(PillStyle(filled: true))
            .opacity(store.linkText.isEmpty || store.saving ? 0.5 : 1)
            Spacer(minLength: 0)
            // App-wide Settings sits alone, so it can't be mistaken for per-download Options.

            Button { store.openSettings() } label: {
                Image(systemName: "gearshape").font(.system(size: 15)).foregroundStyle(Theme.dim)
                    .frame(width: 34, height: 34).contentShape(Circle())
            }.buttonStyle(.plain).help("Settings (⌘,)")
        }
    }
}

// MARK: main

struct MainView: View {
    @Environment(Store.self) private var store
    var body: some View {
        // Two equal columns whatever the content says, so selecting a long title can't shove the divider.
        GeometryReader { g in
            let w = (g.size.width - 12) / 2
            HStack(spacing: 12) {
                Group {
                    if let j = store.showJob { DetailView(job: j) } else { SpeedView() }
                }
                .padding(.horizontal, 22).padding(.top, 22).padding(.bottom, 18)
                .frame(width: w, height: g.size.height, alignment: .topLeading)
                .background(RoundedRectangle(cornerRadius: 22, style: .continuous).fill(Theme.panel))

                ListPane()
                    .frame(width: w, height: g.size.height)
                    .background(RoundedRectangle(cornerRadius: 22, style: .continuous).fill(Theme.panel))
            }
        }
        .padding(12)
    }
}

struct ListPane: View {
    @Environment(Store.self) private var store
    var body: some View {
        let list = store.list
        VStack(alignment: .leading, spacing: 0) {
            HStack(alignment: .firstTextBaseline) {
                Text("Downloads").font(.system(size: 19))
                Spacer()
                Text(store.liveJobs.isEmpty ? (list.isEmpty ? "" : "\(list.count) total") : "\(store.liveJobs.count) saving")
                    .font(.system(size: 12.5)).foregroundStyle(Theme.faint)
            }.padding(.horizontal, 10).padding(.bottom, 10)

            if list.isEmpty {
                VStack(spacing: 8) {
                    Text("Nothing saved yet").font(.system(size: 20))
                    Text("Paste a link above and press Save, or drop one anywhere on this window.")
                        .font(.system(size: 14)).foregroundStyle(Theme.faint).multilineTextAlignment(.center).frame(maxWidth: 280)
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
                            }
                        }
                    }
                    .onChange(of: store.selectedId) { _, id in if !id.isEmpty { proxy.scrollTo(id) } }
                }
                if list.contains(where: { !$0.isLive }) {
                    HStack {
                        Button("Clear finished") { Task { try? await API(port: EngineHost.port).clear() } }
                            .buttonStyle(TextBtn()).foregroundStyle(Theme.dim)
                        Spacer()
                    }.font(.system(size: 12.5)).padding(.horizontal, 10).padding(.top, 12)
                }
            }
        }
        .padding(.horizontal, 12).padding(.top, 22).padding(.bottom, 16)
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
            Text(String(format: "%02d", index)).font(.system(size: 12.5)).foregroundStyle(Theme.faint).frame(width: 24, alignment: .leading)
            Thumb(url: job.url, src: job.thumbnail).frame(width: 44, height: 26)
            VStack(alignment: .leading, spacing: 0) {
                Text(cleanTitle(job.title)).font(.system(size: 15)).lineLimit(1)
                Text(sub).font(.system(size: 12)).foregroundStyle(Theme.faint).lineLimit(1)
            }.frame(maxWidth: .infinity, alignment: .leading)
            Text(job.isBad ? "—" : qualityLabel(job.format)).font(.system(size: 13)).foregroundStyle(Theme.dim).frame(width: 52, alignment: .leading)
            HStack(spacing: 0) {
                if job.isBad { Circle().fill(job.status == "cancelled" ? Theme.faint : (failureInfo?.warn == true ? Theme.warn : Theme.bad)).frame(width: 6, height: 6).padding(.trailing, 6) }
                Text(right).font(.system(size: 13.5)).foregroundStyle(Theme.fg2).lineLimit(1)
            }.frame(width: 76, alignment: .trailing)
        }
        .padding(.horizontal, 10).frame(height: 50)
        .background(RoundedRectangle(cornerRadius: 10, style: .continuous).fill(selected ? Theme.ink.opacity(0.06) : .clear))
        .overlay(alignment: .bottom) {
            if job.isLive {
                ZStack(alignment: .leading) {
                    Rectangle().fill(Theme.ink.opacity(0.08))
                    GeometryReader { g in Rectangle().fill(Theme.fg).frame(width: g.size.width * pct) }
                }.frame(height: 2).padding(.leading, 80).padding(.trailing, 10)
            } else {
                Rectangle().fill(Theme.ink.opacity(0.07)).frame(height: 1)
            }
        }
        .contentShape(Rectangle())
    }
}
