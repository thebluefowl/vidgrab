import AppKit
import SwiftUI

/// Per-download controls (SettingsPanels.vue), grouped Files / Content / Scope / Live / Site.
struct OptionsView: View {
    @Environment(Store.self) private var store

    var body: some View {
        @Bindable var store = store
        let s = $store.download
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                head("Files")
                SettingRow(title: "Save to") {
                    HStack(spacing: 4) {
                        Field(label: "Save to", prompt: shortenHome(store.settings.resolved_out_dir), text: s.out_dir, width: 170)
                        Button("Choose…") { if let p = chooseFolder(s.out_dir.wrappedValue) { s.out_dir.wrappedValue = p } }.buttonStyle(QuietStyle())
                    }
                }
                SettingRow(title: "Folders") {
                    PickMenu(title: "Folders", selection: s.layout,
                             options: [("flat", "All in one folder"), ("uploader", "A folder per channel"), ("plex", "Show / season folders")])
                }
                SettingRow(title: "File type") {
                    PickMenu(title: "File type", selection: s.remux,
                             options: [("", "Leave as is"), ("mp4", "mp4"), ("mkv", "mkv"), ("webm", "webm")])
                }
                SettingRow(title: "Filename pattern") {
                    Field(label: "Filename pattern", prompt: "%(title)s [%(id)s].%(ext)s", text: s.template, width: 220)
                }

                head("Content")
                ToggleRow(title: "Audio only", note: "Saves an MP3 instead of video.", isOn: s.audio_only)
                ToggleRow(title: "Subtitles", note: "Saved as a separate file.", isOn: s.subtitles)
                ToggleRow(title: "Subtitles inside the video", note: "Embedded in the video file.", isOn: s.embed_subs)
                ToggleRow(title: "Cover image", note: "Uses the thumbnail as artwork.", isOn: s.thumbnail)
                ToggleRow(title: "Skip sponsor segments", note: "Cuts sponsor reads out of the file.", isOn: s.sponsorblock)

                head("Scope")
                ToggleRow(title: "Whole playlist", note: "Every video, not just this one.", isOn: s.playlist)
                ToggleRow(title: "One file per chapter", note: "Splits at chapter marks.", isOn: s.split_chapters)
                SettingRow(title: "Only this part") { Field(label: "Only this part", prompt: "1:30-4:00", text: s.section, width: 120) }

                head("Live streams")
                ToggleRow(title: "Start from the beginning", note: "Rewinds to where the stream started.", isOn: s.live_from_start)
                SettingRow(title: "Stop after") { Field(label: "Stop after", prompt: "5:00", text: s.live_duration, width: 120) }

                head("Site")
                SettingRow(title: "Referer", note: "The page the video is embedded on.") {
                    Field(label: "Referer", prompt: "https://site.example/", text: s.referer, width: 220)
                }
            }
            .padding(16)
        }
        .frame(width: 400, height: 520)
        .onAppear { DispatchQueue.main.async { NSApp.keyWindow?.makeFirstResponder(nil) } }  // no field starts focused
    }

    private func head(_ t: String) -> some View {
        Eyebrow(text: t).fontWeight(.semibold).padding(.top, 14)
    }
}

@MainActor func chooseFolder(_ current: String) -> String? {
    let p = NSOpenPanel()
    p.canChooseFiles = false; p.canChooseDirectories = true; p.canCreateDirectories = true
    if !current.isEmpty { p.directoryURL = URL(fileURLWithPath: (current as NSString).expandingTildeInPath) }
    return p.runModal() == .OK ? p.url?.path : nil
}
