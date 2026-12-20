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
            : Failure(text: "Try again picks up where it stopped.", head: "Not finished", tag: "Stopped")
        let browser = store.browserName.capitalized
        let opened = store.opened.contains(job.id)
        return VStack(alignment: .leading, spacing: 0) {
            Eyebrow(text: job.status == "cancelled" ? "Stopped" : "Failed",
                    dot: job.status == "cancelled" ? Theme.faint : f.warn ? Theme.warn : Theme.bad)
            (Text(f.head) + Text(".").foregroundStyle(Theme.faintest))
                .font(.system(size: 46, weight: .light)).tracking(-1.4).lineLimit(2).minimumScaleFactor(0.6)
                .padding(.top, 14)
            Text(opened ? "Waiting on \(browser). Pass any check on the page and vidgrab picks the video up. No extension? Sign in there, then press Try again to use \(browser)’s cookies." : f.text)
                .font(Theme.lead).foregroundStyle(Theme.dim).frame(maxWidth: 420, alignment: .leading).padding(.top, 16)
            if f.fix == .cookies && !opened {
                HStack(spacing: 4) {
                    Text("Opens the page in \(browser) so you can pass the check yourself.")
                    Button("Use another browser…") { store.openSettings("network") }.buttonStyle(LinkBtn())
                }.font(Theme.caption).foregroundStyle(Theme.faint).padding(.top, 8)
            }
            HStack(spacing: 0) {
                Meta(k: "Site", v: site(job.url).isEmpty ? "—" : site(job.url), first: true)
                Meta(k: "Tries", v: "\(job.tries)")
                Meta(k: "Last try", v: whenText(job.finished > 0 ? job.finished : job.started, time: true))
            }.padding(.top, Theme.pad)
            if !job.error.isEmpty {
                ScrollView {
                    Text(job.error).font(.system(size: 12, design: .monospaced)).foregroundStyle(Theme.faint)
                        .textSelection(.enabled).frame(maxWidth: .infinity, alignment: .leading)
                }
                .padding(12).frame(maxHeight: 120)
                .card(fill: Theme.wash, stroke: .clear)
                .padding(.top, Theme.pad)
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
                Button { store.remove(job) } label: { HStack(spacing: 0) { Text("Remove"); Kbd(s: "⌫") } }.buttonStyle(TextBtn())
                    .help("Removes it from this list")
            }
        }
    }

    private var saved: some View {
        VStack(alignment: .leading, spacing: 0) {
            Eyebrow(text: "Saved", dot: Theme.ok)
            Thumb(url: job.url, src: job.thumbnail, radius: Theme.rCard).aspectRatio(16 / 9, contentMode: .fit).padding(.top, 14)
                .frame(maxHeight: 260)
            Text(cleanTitle(job.title)).font(Theme.headline).tracking(-0.2).lineLimit(3).padding(.top, 14)
            HStack(spacing: 0) {
                Meta(k: "Size", v: sizeText(job.total > 0 ? job.total : job.downloaded), first: true)
                Meta(k: "Quality", v: qualityLabel(job.format))
                Meta(k: "Site", v: site(job.url).isEmpty ? "—" : site(job.url))
                Meta(k: "Saved", v: whenText(job.finished, time: true))
            }.padding(.top, Theme.pad)
            Spacer(minLength: 12)
            HStack(spacing: 16) {
                Button("Open") { store.open(job) }.buttonStyle(PillStyle())
                Button("Show in Finder") { store.reveal(job) }.buttonStyle(TextBtn())
                Spacer()
                Button { store.remove(job) } label: { HStack(spacing: 0) { Text("Remove"); Kbd(s: "⌫") } }.buttonStyle(TextBtn())
                    .help("Removes it from this list. The file stays where it is.")
            }
        }
    }
}
