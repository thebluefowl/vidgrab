import SwiftUI

struct SpeedView: View {
    @Environment(Store.self) private var store
    private static let bars = 72

    var body: some View {
        let live = store.liveJobs
        let samples = store.speed
        let current = samples.last?.bps ?? 0
        let peak = samples.map(\.bps).max() ?? 0
        let (whole, dec) = split(current / 1e6)
        let left = live.reduce(0.0) { $0 + ($1.status == "downloading" && $1.total > 0 ? max(0, $1.total - $1.downloaded) : 0) }
        let eta = live.map { $0.status == "downloading" ? $0.eta : 0 }.max() ?? 0
        let sel = store.selected.flatMap { $0.isLive ? $0 : nil }

        VStack(alignment: .leading, spacing: 0) {
            Text(live.isEmpty ? "Idle" : "Saving now").font(.system(size: 12.5)).foregroundStyle(Theme.faint)
            HStack(alignment: .lastTextBaseline, spacing: 0) {
                Group { Text(whole).foregroundStyle(Theme.fg) + Text(dec).foregroundStyle(Theme.faintest) }
                    .font(.system(size: 88, weight: .thin)).tracking(-3.5)
                Text("MB/s").font(.system(size: 20)).foregroundStyle(Theme.faint).padding(.leading, 8)
            }
            .lineLimit(1).minimumScaleFactor(0.4)
            .padding(.top, 10)

            HStack(spacing: 0) {
                meta("Saving", "\(live.count)", first: true)
                meta("Left", left > 0 ? sizeText(left) : "—")
                meta("Time left", eta > 0 ? clockText(eta) : "—")
                meta("Peak", peak > 0 ? "\(sizeText(peak))/s" : "—")
            }.padding(.top, 22)

            SpeedGraph(samples: samples).padding(.top, 26).frame(minHeight: 90)

            HStack(spacing: 16) {
                if let sel { Button { store.cancel(sel) } label: { HStack(spacing: 0) { Text("Stop this one"); Kbd(s: "⌫") } }.buttonStyle(PillStyle()) }
                if live.count > (sel == nil ? 0 : 1) { Button("Stop all") { store.stopAll() }.buttonStyle(TextBtn()) }
                Button("Open folder") { store.openFolder() }.buttonStyle(TextBtn())
                Spacer()
            }.font(.system(size: 15)).padding(.top, 20)
        }
    }

    private func split(_ v: Double) -> (String, String) {
        let p = String(format: "%.1f", v).split(separator: ".")
        return (String(p[0]), "." + p[1])
    }

    private func meta(_ k: String, _ v: String, first: Bool = false) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(k).font(.system(size: 12.5)).foregroundStyle(Theme.faint)
            Text(v).font(.system(size: 15.5)).lineLimit(1)
        }
        .padding(.leading, first ? 0 : 22).padding(.trailing, 22)
        .overlay(alignment: .leading) { if !first { Rectangle().fill(Theme.ink.opacity(0.12)).frame(width: 1) } }
    }
}

/// 72 bars on fixed time buckets so a bar keeps its height until it scrolls off,
/// with a scale that only steps through 1/2/5 x 10^n.
struct SpeedGraph: View {
    let samples: [SpeedSample]
    private static let n = 72

    static func nice(_ v: Double) -> Double {
        let p = pow(10, floor(log10(v)))
        return ([1.0, 2, 5, 10].first { $0 * p >= v } ?? 10) * p
    }

    static func buckets(_ samples: [SpeedSample], window: Double) -> [Double] {
        guard let now = samples.last?.t else { return Array(repeating: 0, count: n) }
        let slice = window / Double(n)
        let last = floor(now / slice)
        var out = Array(repeating: 0.0, count: n)
        for s in samples {
            let i = n - 1 - Int(last - floor(s.t / slice))
            if i >= 0 && i < n { out[i] = max(out[i], s.bps) }
        }
        return out
    }

    var body: some View {
        let out = Self.buckets(samples, window: Store.historyMs)
        let top = Self.nice(max(out.max() ?? 1, 1))
        VStack(spacing: 0) {
            Canvas { ctx, size in
                let gap: CGFloat = 3, w = max(1, min(3, (size.width - gap * CGFloat(Self.n - 1)) / CGFloat(Self.n)))
                let step = (size.width - w) / CGFloat(Self.n - 1)
                for (i, v) in out.enumerated() where v > 0 {
                    let h = max(3, CGFloat(v / top) * size.height)
                    let r = CGRect(x: CGFloat(i) * step, y: size.height - h, width: w, height: h)
                    ctx.fill(Path(r), with: .color(i == Self.n - 1 ? Theme.fg : Theme.ink.opacity(0.55)))
                }
            }
            .overlay(alignment: .bottom) { Rectangle().fill(Theme.ink.opacity(0.12)).frame(height: 1) }
            HStack {
                ForEach([90, 60, 30], id: \.self) { Text("\($0)s"); Spacer() }
                Text("now").foregroundStyle(Theme.fg)
            }.font(.system(size: 11.5)).foregroundStyle(Theme.faintest).padding(.top, 6)
        }
        .accessibilityHidden(true)
    }
}
