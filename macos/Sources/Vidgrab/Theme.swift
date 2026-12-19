import AppKit
import SwiftUI

/// Design tokens from frontend/src/styles.css, dark and light.
enum Theme {
    static func dyn(_ dark: UInt32, _ light: UInt32) -> NSColor {
        func c(_ h: UInt32) -> NSColor {
            NSColor(srgbRed: CGFloat((h >> 16) & 255) / 255, green: CGFloat((h >> 8) & 255) / 255, blue: CGFloat(h & 255) / 255, alpha: 1)
        }
        return NSColor(name: nil) { a in a.bestMatch(from: [.darkAqua, .aqua]) == .darkAqua ? c(dark) : c(light) }
    }
    static let bgNS = dyn(0x0b0b0b, 0xf3f3f1)
    static let bg = Color(nsColor: bgNS)
    static let panel = Color(nsColor: dyn(0x151515, 0xffffff))
    static let raised = Color(nsColor: dyn(0x1b1b1b, 0xffffff))
    static let fg = Color(nsColor: dyn(0xf2f2f2, 0x111111))
    static let fg2 = Color(nsColor: dyn(0xcfcfcf, 0x333333))
    static let dim = Color(nsColor: dyn(0xa8a8a8, 0x555555))
    static let faint = Color(nsColor: dyn(0x8a8a8a, 0x76767a))
    static let faintest = Color(nsColor: dyn(0x6a6a6a, 0x9a9a9e))
    static let ink = Color(nsColor: dyn(0xffffff, 0x000000))
    static let bad = Color(nsColor: dyn(0xff453a, 0xd70015))
    static let badBg = Color(nsColor: dyn(0x2a1513, 0xfdecea))
    static let warn = Color(nsColor: dyn(0xff9f0a, 0xb25e00))
    static let ok = Color(nsColor: dyn(0x30d158, 0x1f8a3b))
    static let line = ink.opacity(0.08)
    static let lineStrong = ink.opacity(0.22)

    static func grain(dark: Bool) -> NSImage { dark ? grainDark : grainLight }
    private static let grainDark = makeGrain(white: 1, alpha: 0.05)
    private static let grainLight = makeGrain(white: 0, alpha: 0.04)

    /// Rendered once into a tile; never drawn per frame.
    private static func makeGrain(white: CGFloat, alpha: CGFloat) -> NSImage {
        let n = 180
        var px = [UInt8](repeating: 0, count: n * n * 4)
        var rng = SystemRandomNumberGenerator()
        for i in 0..<(n * n) {
            let a = Double.random(in: 0...1, using: &rng) * Double(alpha)  // premultiplied
            let v = UInt8(a * 255 * Double(white))
            px[i * 4] = v; px[i * 4 + 1] = v; px[i * 4 + 2] = v; px[i * 4 + 3] = UInt8(a * 255)
        }
        let provider = CGDataProvider(data: Data(px) as CFData)!
        let cg = CGImage(width: n, height: n, bitsPerComponent: 8, bitsPerPixel: 32, bytesPerRow: n * 4,
                         space: CGColorSpaceCreateDeviceRGB(),
                         bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.premultipliedLast.rawValue),
                         provider: provider, decode: nil, shouldInterpolate: false, intent: .defaultIntent)!
        return NSImage(cgImage: cg, size: NSSize(width: n, height: n))
    }
}

struct Grain: View {
    @Environment(\.colorScheme) private var scheme
    var body: some View {
        Image(nsImage: Theme.grain(dark: scheme == .dark)).resizable(resizingMode: .tile)
            .allowsHitTesting(false)
    }
}

/// Thin outline pill used for the detail fix button.
struct PillStyle: ButtonStyle {
    var filled = false
    func makeBody(configuration c: Configuration) -> some View {
        c.label.padding(.horizontal, 14).frame(height: filled ? 36 : 32)
            .foregroundStyle(filled ? Theme.bg : Theme.fg)
            .background(Capsule().fill(filled ? Theme.fg : (c.isPressed ? Theme.ink.opacity(0.1) : .clear)))
            .overlay(Capsule().strokeBorder(filled ? .clear : Theme.ink.opacity(0.55), lineWidth: 1))
            .opacity(c.isPressed && filled ? 0.85 : 1)
    }
}
struct TextBtn: ButtonStyle {
    func makeBody(configuration c: Configuration) -> some View {
        c.label.foregroundStyle(Theme.fg).opacity(c.isPressed ? 0.6 : 1)
    }
}
struct QuietStyle: ButtonStyle {
    var on = false
    func makeBody(configuration c: Configuration) -> some View {
        c.label.font(.system(size: 13, weight: .medium)).padding(.horizontal, 12).frame(height: 28)
            .foregroundStyle(on ? Theme.bg : Theme.fg)
            .background(Capsule().fill(on ? Theme.fg : Theme.ink.opacity(c.isPressed ? 0.16 : 0.08)))
    }
}
struct Kbd: View {
    let s: String
    var body: some View { Text(s).foregroundStyle(Theme.faintest).padding(.leading, 6) }
}
