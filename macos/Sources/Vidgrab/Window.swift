import AppKit
import SwiftUI

/// Makes the window chrome disappear: content runs to the top edge, the traffic
/// lights float over our own 52pt bar, and the window colour matches the ground.
struct WindowConfigurator: NSViewRepresentable {
    static let barHeight: CGFloat = 52
    func makeNSView(context: Context) -> NSView { Probe() }
    func updateNSView(_ v: NSView, context: Context) {}

    final class Probe: NSView {
        override func viewDidMoveToWindow() {
            guard let w = window else { return }
            w.styleMask.insert(.fullSizeContentView)
            w.titlebarAppearsTransparent = true
            w.titleVisibility = .hidden
            w.titlebarSeparatorStyle = .none
            w.backgroundColor = Theme.bgNS
            w.isMovableByWindowBackground = false
            w.isRestorable = false
            w.minSize = NSSize(width: 640, height: 520)
            place(w)
            for n in [NSWindow.didResizeNotification, NSWindow.didEndLiveResizeNotification,
                      NSWindow.didExitFullScreenNotification, NSWindow.didBecomeKeyNotification,
                      NSWindow.didUpdateNotification] {  // appearance changes re-lay the titlebar out
                NotificationCenter.default.addObserver(forName: n, object: w, queue: .main) { [weak w] _ in
                    if let w { Probe.place(w) }
                }
            }
        }
        func place(_ w: NSWindow) { Probe.place(w) }

        /// Centre the traffic lights in our 52pt bar by growing the titlebar container.
        static func place(_ w: NSWindow) {
            guard let close = w.standardWindowButton(.closeButton), let c = close.superview?.superview,
                  let top = c.superview else { return }
            let h = WindowConfigurator.barHeight
            let want = NSRect(x: 0, y: top.bounds.height - h, width: top.bounds.width, height: h)
            if c.frame == want, abs(close.frame.minY - (h - close.frame.height) / 2) < 0.5 { return }
            c.frame = NSRect(x: 0, y: top.bounds.height - h, width: top.bounds.width, height: h)
            let x0: CGFloat = 20
            for (i, t) in [NSWindow.ButtonType.closeButton, .miniaturizeButton, .zoomButton].enumerated() {
                guard let b = w.standardWindowButton(t) else { continue }
                b.setFrameOrigin(NSPoint(x: x0 + CGFloat(i) * 20, y: (h - b.frame.height) / 2))
            }
        }
    }
}
