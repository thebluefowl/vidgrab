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

// MARK: tokens

extension Theme {
    // Type scale. The hero numerals (46, 88) stay with the two views that own them.
    static let caption = Font.system(size: 12)   // notes, eyebrows, meta keys
    static let label = Font.system(size: 13)     // small controls, list columns
    static let body = Font.system(size: 14)      // copy, row titles, buttons
    static let lead = Font.system(size: 15)      // list titles, meta values
    static let title = Font.system(size: 19)     // pane and section headings
    static let headline = Font.system(size: 24)

    static let rChip: CGFloat = 6, rRow: CGFloat = 10, rCard: CGFloat = 14, rPanel: CGFloat = 22
    static let gutter: CGFloat = 12              // window edge, and between panels
    static let pad: CGFloat = 22                 // inside a panel
    static let controlH: CGFloat = 32, smallH: CGFloat = 28

    static let wash = ink.opacity(0.06)          // quiet fills: fields, chips, code boxes
    static let selected = ink.opacity(0.1)       // selected list row, sidebar item
}

extension View {
    /// The large rounded surface every screen sits its content on.
    func panel() -> some View {
        background(RoundedRectangle(cornerRadius: Theme.rPanel, style: .continuous).fill(Theme.panel))
    }
    /// A smaller surface: banners, grouped rows, boxes inside a panel.
    func card(fill: Color = Theme.panel, stroke: Color = Theme.line) -> some View {
        background(RoundedRectangle(cornerRadius: Theme.rCard, style: .continuous).fill(fill))
            .overlay(RoundedRectangle(cornerRadius: Theme.rCard, style: .continuous).strokeBorder(stroke))
    }
}

/// Custom button styles don't dim themselves when disabled.
private struct Dimmed: ViewModifier {
    @Environment(\.isEnabled) private var enabled
    func body(content: Content) -> some View { content.opacity(enabled ? 1 : 0.4) }
}

struct Hairline: View {
    var body: some View { Rectangle().fill(Theme.line).frame(height: 1) }
}

// MARK: buttons

/// Primary (filled) and secondary (outline) actions.
struct PillStyle: ButtonStyle {
    var filled = false
    func makeBody(configuration c: Configuration) -> some View {
        c.label.font(Theme.body.weight(.medium)).padding(.horizontal, 14).frame(height: Theme.controlH)
            .foregroundStyle(filled ? Theme.bg : Theme.fg)
            .background(Capsule().fill(filled ? Theme.fg : (c.isPressed ? Theme.ink.opacity(0.1) : .clear)))
            .overlay(Capsule().strokeBorder(filled ? .clear : Theme.ink.opacity(0.55), lineWidth: 1))
            .opacity(c.isPressed && filled ? 0.85 : 1)
            .contentShape(Capsule()).modifier(Dimmed())
    }
}
/// Tertiary action: bare text beside a pill.
struct TextBtn: ButtonStyle {
    var dim = false
    func makeBody(configuration c: Configuration) -> some View {
        c.label.font(Theme.body).foregroundStyle(dim ? Theme.dim : Theme.fg).opacity(c.isPressed ? 0.6 : 1)
            .frame(minHeight: Theme.smallH).contentShape(Rectangle()).modifier(Dimmed())
    }
}
/// A link inside a sentence; takes the sentence's size.
struct LinkBtn: ButtonStyle {
    func makeBody(configuration c: Configuration) -> some View {
        c.label.underline().foregroundStyle(Theme.fg2).opacity(c.isPressed ? 0.6 : 1)
    }
}
/// Small control inside a row; `on` marks the chosen one of a set.
struct QuietStyle: ButtonStyle {
    var on = false
    func makeBody(configuration c: Configuration) -> some View {
        c.label.font(Theme.label.weight(.medium)).padding(.horizontal, 12).frame(height: Theme.smallH)
            .foregroundStyle(on ? Theme.bg : Theme.fg)
            .background(Capsule().fill(on ? Theme.fg : Theme.ink.opacity(c.isPressed ? 0.16 : 0.08)))
            .contentShape(Capsule()).modifier(Dimmed())
    }
}
/// Icon-only button; the whole square is the target. Callers add an accessibilityLabel.
struct IconStyle: ButtonStyle {
    var on = false
    var width = Theme.controlH
    func makeBody(configuration c: Configuration) -> some View {
        c.label.foregroundStyle(on || c.isPressed ? Theme.fg : Theme.dim)
            .frame(width: width, height: Theme.controlH).contentShape(Rectangle())
    }
}
/// Shortcut hint after a button title. `onFill` is for filled pills, where the ground is inverted.
struct Kbd: View {
    let s: String
    var onFill = false
    var body: some View {
        Text(s).foregroundStyle(onFill ? Theme.faintest : Theme.faint).padding(.leading, 6).accessibilityHidden(true)
    }
}

// MARK: controls

struct SwitchStyle: ToggleStyle {
    func makeBody(configuration c: Configuration) -> some View {
        Button { c.isOn.toggle() } label: {
            HStack(spacing: 16) {
                c.label.frame(maxWidth: .infinity, alignment: .leading)
                Capsule().fill(c.isOn ? Theme.fg : Theme.ink.opacity(0.18)).frame(width: 34, height: 20)
                    .overlay(alignment: c.isOn ? .trailing : .leading) { Circle().fill(c.isOn ? Theme.bg : Theme.fg).padding(2) }
            }.contentShape(Rectangle())
        }
        .buttonStyle(.plain).modifier(Dimmed())
        .accessibilityAddTraits(.isToggle).accessibilityValue(c.isOn ? "On" : "Off")
        .animation(.easeOut(duration: 0.12), value: c.isOn)
    }
}

/// Pop-up menu drawn like a QuietStyle button.
struct PickMenu<V: Hashable>: View {
    let title: String  // read by VoiceOver; not drawn
    @Binding var selection: V
    let options: [(V, String)]
    var body: some View {
        Menu {
            Picker(title, selection: $selection) {
                ForEach(options, id: \.0) { Text($0.1).tag($0.0) }
            }.pickerStyle(.inline).labelsHidden()
        } label: {
            HStack(spacing: 6) {
                Text(options.first { $0.0 == selection }?.1 ?? "").font(Theme.label.weight(.medium)).foregroundStyle(Theme.fg)
                Image(systemName: "chevron.down").font(.system(size: 9, weight: .semibold)).foregroundStyle(Theme.dim)
            }
            .padding(.horizontal, 12).frame(height: Theme.smallH).contentShape(Rectangle())
        }
        .menuStyle(.button).buttonStyle(.plain).menuIndicator(.hidden).fixedSize()
        .background(Capsule().fill(Theme.ink.opacity(0.08)))
        .accessibilityLabel(title)
    }
}

/// Single-line text field in the same capsule as the link field in the bar.
struct Field: View {
    let label: String  // read by VoiceOver; not drawn
    let prompt: String
    @Binding var text: String
    var width: CGFloat = 200
    @FocusState private var focused: Bool
    var body: some View {
        TextField(prompt, text: $text).textFieldStyle(.plain).font(Theme.label).focused($focused)
            .padding(.horizontal, 12).frame(width: width, height: Theme.smallH)
            .background(Capsule().fill(Theme.wash))
            .overlay(Capsule().strokeBorder(focused ? Theme.ink.opacity(0.55) : Theme.lineStrong))
            .accessibilityLabel(label)
    }
}

struct ProgressLine: View {
    let value: Double  // 0...1
    var height: CGFloat = 3
    var body: some View {
        GeometryReader { g in Capsule().fill(Theme.fg).frame(width: g.size.width * min(1, max(0, value))) }
            .frame(height: height).background(Capsule().fill(Theme.ink.opacity(0.1)))
            .accessibilityElement().accessibilityLabel("Progress")
            .accessibilityValue("\(Int(min(1, max(0, value)) * 100)) percent")
    }
}

// MARK: rows and labels

struct RowText: View {
    let title: String, note: String
    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(title).font(Theme.body.weight(.medium)).foregroundStyle(Theme.fg)
            if !note.isEmpty {
                Text(note).font(Theme.caption).foregroundStyle(Theme.faint).fixedSize(horizontal: false, vertical: true)
            }
        }
    }
}
/// Title and note on the left, one control on the right. Settings and Options are built from these.
struct SettingRow<C: View>: View {
    let title: String
    var note = ""
    @ViewBuilder var control: () -> C
    var body: some View {
        HStack(spacing: 16) {
            RowText(title: title, note: note)
            Spacer(minLength: 8)
            control()
        }
        .padding(.vertical, 10).overlay(alignment: .bottom) { Hairline() }
    }
}
struct ToggleRow: View {
    let title: String
    var note = ""
    @Binding var isOn: Bool
    var body: some View {
        Toggle(isOn: $isOn) { RowText(title: title, note: note) }.toggleStyle(SwitchStyle())
            .padding(.vertical, 10).overlay(alignment: .bottom) { Hairline() }
    }
}
/// Small line above a heading or a group: "Saved", "Files".
struct Eyebrow: View {
    let text: String
    var dot: Color? = nil
    var body: some View {
        HStack(spacing: 6) {
            if let dot { Circle().fill(dot).frame(width: 6, height: 6) }
            Text(text)
        }.font(Theme.caption).foregroundStyle(Theme.faint)
    }
}
/// One key/value cell in the row of facts under a heading.
struct Meta: View {
    let k: String, v: String
    var first = false
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(k).font(Theme.caption).foregroundStyle(Theme.faint)
            Text(v).font(Theme.lead).lineLimit(1).truncationMode(.middle)
        }
        .padding(.leading, first ? 0 : Theme.pad).padding(.trailing, Theme.pad).layoutPriority(first ? 0 : 1)
        .overlay(alignment: .leading) { if !first { Rectangle().fill(Theme.line).frame(width: 1) } }
        .accessibilityElement(children: .combine)
    }
}
