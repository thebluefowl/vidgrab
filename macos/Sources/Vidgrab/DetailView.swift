import SwiftUI

struct DetailView: View {
    @Environment(Store.self) private var store
    let job: Job

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            if job.isBad { failed } else { saved }
        }
    }

    private var failed: some View {
        let f: Failure = job.status == "error" ? failure(job.error)
            : Failure(text: "Try again picks up where it stopped.", head: "Stopped", tag: "Stopped")
        let browser = store.browserName.capitalized
        let opened = store.opened.contains(job.id)
        return VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 6) {
                Circle().fill(job.status == "cancelled" ? Theme.faint : f.warn ? Theme.warn : Theme.bad).frame(width: 6, height: 6)
                Text(job.status == "cancelled" ? "Stopped" : "Couldn’t save")
            }.font(.system(size: 12.5)).foregroundStyle(Theme.faint)
            (Text(f.head) + Text(".").foregroundStyle(Theme.faintest))
                .font(.system(size: 46, weight: .light)).tracking(-1.4).lineLimit(2).minimumScaleFactor(0.6)
                .padding(.top, 14)
            Text(opened ? "Watching \(browser) for the video… pass any check there; vidgrab will pick it up. No extension? Sign in on the page, then press Try again to use \(browser)’s cookies." : f.text)
                .font(.system(size: 15)).foregroundStyle(Theme.dim).frame(maxWidth: 420, alignment: .leading).padding(.top, 16)
            if f.fix == .cookies && !opened {
                HStack(spacing: 4) {
                    Text("Opens the page in your browser so you can pass the check yourself.")
                    Button("Choose a different browser…") { store.openSettings("network") }.buttonStyle(TextBtn()).underline()
                }.font(.system(size: 12.5)).foregroundStyle(Theme.faint).padding(.top, 8)
            }
            HStack(spacing: 0) {
                meta("Site", site(job.url).isEmpty ? "—" : site(job.url), first: true)
                meta("Tries", "\(job.tries)")
                meta("Last try", whenText(job.finished > 0 ? job.finished : job.started, time: true))
            }.padding(.top, 22)
            if !job.error.isEmpty {
                ScrollView {
                    Text(job.error).font(.system(size: 12.5, design: .monospaced)).foregroundStyle(Theme.faint)
                        .textSelection(.enabled).frame(maxWidth: .infinity, alignment: .leading)
                }
                .padding(12).frame(maxHeight: 120)
                .background(RoundedRectangle(cornerRadius: 12, style: .continuous).fill(Theme.ink.opacity(0.04)))
                .padding(.top, 22)
            }
            Spacer(minLength: 12)
            HStack(spacing: 16) {
                if f.fix != .none {
                    Button { store.fix(job) } label: {
                        HStack(spacing: 0) {
                            Text(f.fix == .cookies ? "Open in \(browser)" : "Add a proxy…")
                            if f.fix == .cookies { Kbd(s: "⌘K") }
                        }
                    }.buttonStyle(PillStyle())
                }
                if f.retry { Button { store.retry(job) } label: { HStack(spacing: 0) { Text("Try again"); Kbd(s: "⌘R") } }.buttonStyle(TextBtn()) }
                Spacer()
                Button { store.remove(job) } label: { HStack(spacing: 0) { Text("Delete"); Kbd(s: "⌫") } }.buttonStyle(TextBtn())
            }.font(.system(size: 15))
        }
    }

    private var saved: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 6) { Circle().fill(Theme.ok).frame(width: 6, height: 6); Text("Saved") }
                .font(.system(size: 12.5)).foregroundStyle(Theme.faint)
            Thumb(url: job.url, src: job.thumbnail, radius: 14).aspectRatio(16 / 9, contentMode: .fit).padding(.top, 14)
                .frame(maxHeight: 260)
            Text(cleanTitle(job.title)).font(.system(size: 24)).tracking(-0.2).lineLimit(3).padding(.top, 14)
            HStack(spacing: 0) {
                meta("Size", sizeText(job.total > 0 ? job.total : job.downloaded), first: true)
                meta("Quality", qualityLabel(job.format))
                meta("Site", site(job.url).isEmpty ? "—" : site(job.url))
                meta("Saved", whenText(job.finished, time: true))
            }.padding(.top, 22)
            Spacer(minLength: 12)
            HStack(spacing: 16) {
                Button("Open") { store.open(job) }.buttonStyle(PillStyle())
                Button("Show in Finder") { store.reveal(job) }.buttonStyle(TextBtn())
                Spacer()
                Button { store.remove(job) } label: { HStack(spacing: 0) { Text("Delete"); Kbd(s: "⌫") } }.buttonStyle(TextBtn())
            }.font(.system(size: 15))
        }
    }

    private func meta(_ k: String, _ v: String, first: Bool = false) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(k).font(.system(size: 12.5)).foregroundStyle(Theme.faint)
            Text(v).font(.system(size: 15.5)).lineLimit(1).truncationMode(.middle)
        }
        .padding(.leading, first ? 0 : 22).padding(.trailing, 22).layoutPriority(first ? 0 : 1)
        .overlay(alignment: .leading) { if !first { Rectangle().fill(Theme.ink.opacity(0.12)).frame(width: 1) } }
    }
}
