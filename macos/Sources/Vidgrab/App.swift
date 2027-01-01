import AppKit
import SwiftUI

final class AppDelegate: NSObject, NSApplicationDelegate {
    func applicationShouldTerminateAfterLastWindowClosed(_ app: NSApplication) -> Bool { true }
    func applicationWillTerminate(_ n: Notification) { EngineHost.shared.stop() }
}

@main
struct VidgrabApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) private var delegate
    @State private var store = Store()
    @State private var monitor: Any?

    init() {
        // Always open the window. macOS keeps saved state for Developer ID signed apps, and
        // after a kill or crash it can restore "no windows"; then nothing starts the engine.
        UserDefaults.standard.register(defaults: ["ApplePersistenceIgnoreState": true])
    }

    var body: some Scene {
        Window("VidGrab", id: "main") {
            RootView()
                .environment(store)
                .task { await store.boot() }
                .onAppear { installKeys() }
        }
        .windowStyle(.hiddenTitleBar)
        .windowResizability(.contentMinSize)
        .defaultSize(width: 1040, height: 720)
        .commands {
            CommandGroup(replacing: .newItem) {
                Button("Save") { store.submit() }.keyboardShortcut("s")
                Button("Options") { if !store.showSettings { store.showOptions.toggle() } }.keyboardShortcut("e")
                Button("Try Again") { if let j = store.selected, j.isBad { store.retry(j) } }.keyboardShortcut("r").disabled(store.selected?.isBad != true)
                Button("Fix") { if let j = store.selected, j.status == "error" { store.fix(j) } }.keyboardShortcut("k").disabled(store.selected?.status != "error")
                Button("Back") { store.back() }.keyboardShortcut("[").disabled(!store.showSettings)
            }
            CommandGroup(replacing: .appSettings) {
                Button("Settings…") { store.openSettings() }.keyboardShortcut(",")
            }
        }
    }

    /// ↑ ↓ ⌫ Esc, but only when no text field is being edited.
    private func installKeys() {
        guard monitor == nil else { return }
        let store = self.store
        monitor = NSEvent.addLocalMonitorForEvents(matching: .keyDown) { e in
            let editing = NSApp.keyWindow?.firstResponder is NSTextView
            guard e.modifierFlags.intersection([.command, .control, .option]).isEmpty else { return e }
            switch e.keyCode {
            case 53 where store.showSettings: store.back(); return nil  // Esc
            case 53 where !editing && !store.showOptions: store.selectedId = ""; return nil
            case 126 where !editing && !store.showSettings && !store.showOptions: store.move(-1); return nil
            case 125 where !editing && !store.showSettings && !store.showOptions: store.move(1); return nil
            case 51 where !editing && !store.showSettings && !store.showOptions && store.selected != nil,
                 117 where !editing && !store.showSettings && !store.showOptions && store.selected != nil:
                store.deleteSelected(); return nil
            default: return e
            }
        }
    }
}
