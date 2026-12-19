import AppKit
import SwiftUI

/// Per-download controls (SettingsPanels.vue), grouped Files / Content / Scope / Live / Site.
struct OptionsView: View {
    @Environment(Store.self) private var store

    var body: some View {
        @Bindable var store = store
        let s = $store.download
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                head("Files")
                field("Save to", help: "Choose…") {
                    HStack {
                        TextField(store.settings.resolved_out_dir, text: s.out_dir).textFieldStyle(.roundedBorder)
                        Button("Choose…") { if let p = chooseFolder(s.out_dir.wrappedValue) { s.out_dir.wrappedValue = p } }
                    }
                }
                field("Organize into folders") {
                    Picker("", selection: s.layout) {
                        Text("All in one folder").tag("flat"); Text("A folder per channel").tag("uploader")
                        Text("Show / season folders").tag("plex")
                    }.labelsHidden()
                }
                field("File container") {
                    Picker("", selection: s.remux) {
                        Text("Leave as-is").tag(""); Text("mp4").tag("mp4"); Text("mkv").tag("mkv"); Text("webm").tag("webm")
                    }.labelsHidden()
                }
                field("Filename pattern") { TextField("%(title)s [%(id)s].%(ext)s", text: s.template).textFieldStyle(.roundedBorder) }

                head("Content")
                toggle("Audio only", "Save an MP3 instead of video", s.audio_only)
                toggle("Subtitles", "Save as a separate file", s.subtitles)
                toggle("Subtitles inside the video", "Built into the file", s.embed_subs)
                toggle("Cover image", "Use the thumbnail as artwork", s.thumbnail)
                toggle("Skip sponsor segments", "Cuts sponsor reads out", s.sponsorblock)

                head("Scope")
                toggle("Whole playlist", "Every video, not just this one", s.playlist)
                toggle("One file per chapter", "Splits at chapter marks", s.split_chapters)
                field("Save only part of it") { TextField("1:30-4:00", text: s.section).textFieldStyle(.roundedBorder) }

                head("Live")
                toggle("Live: start from the beginning", "Rewinds to the stream start", s.live_from_start)
                field("Stop a live stream after") { TextField("5:00", text: s.live_duration).textFieldStyle(.roundedBorder) }

                head("Site")
                field("Referer") { TextField("https://site.example/", text: s.referer).textFieldStyle(.roundedBorder) }
            }
            .padding(16)
        }
        .frame(width: 400, height: 520)
        .onAppear { DispatchQueue.main.async { NSApp.keyWindow?.makeFirstResponder(nil) } }  // no field starts focused
    }

    private func head(_ t: String) -> some View {
        Text(t).font(.system(size: 11.5, weight: .semibold)).foregroundStyle(Theme.faint).padding(.top, 4)
    }
    private func field<C: View>(_ label: String, help: String = "", @ViewBuilder _ c: () -> C) -> some View {
        VStack(alignment: .leading, spacing: 5) {
            Text(label).font(.system(size: 12.5)).foregroundStyle(Theme.dim)
            c()
        }
    }
    private func toggle(_ t: String, _ d: String, _ b: Binding<Bool>) -> some View {
        Toggle(isOn: b) {
            VStack(alignment: .leading, spacing: 0) {
                Text(t).font(.system(size: 14))
                Text(d).font(.system(size: 12)).foregroundStyle(Theme.faint)
            }
        }.toggleStyle(.checkbox)
    }
}

@MainActor func chooseFolder(_ current: String) -> String? {
    let p = NSOpenPanel()
    p.canChooseFiles = false; p.canChooseDirectories = true; p.canCreateDirectories = true
    if !current.isEmpty { p.directoryURL = URL(fileURLWithPath: (current as NSString).expandingTildeInPath) }
    return p.runModal() == .OK ? p.url?.path : nil
}
