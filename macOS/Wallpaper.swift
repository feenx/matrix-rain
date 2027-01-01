import Cocoa
import ServiceManagement

@main
@MainActor
final class Wallpaper: NSObject, NSApplicationDelegate, NSWindowDelegate {
    private var config = Settings.read(.wallpaper)
    private var desktops: [(NSWindow, RainView)] = []
    private var icon: NSStatusItem?
    private var preferences: NSWindow?
    private let playback = Playback()
    private var paused: Bool { playback.paused }
    private var asleep = false
    private var timer: Timer?

    static func main() {
        let app = NSApplication.shared
        let delegate = Wallpaper()
        app.delegate = delegate
        app.setActivationPolicy(.accessory)
        withExtendedLifetime(delegate) { app.run() }
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        guard Renderer.shared != nil else {
            let alert = NSAlert()
            alert.messageText = "Matrix Rain could not start Metal."
            alert.informativeText = "Check Console for the renderer error."
            alert.runModal()
            NSApp.terminate(nil)
            return
        }
        rebuild()
        updateMenu()
        let events = NSWorkspace.shared.notificationCenter
        events.addObserver(self, selector: #selector(sleepDisplays), name: NSWorkspace.screensDidSleepNotification, object: nil)
        events.addObserver(self, selector: #selector(wakeDisplays), name: NSWorkspace.screensDidWakeNotification, object: nil)
        events.addObserver(self, selector: #selector(updateCoverage), name: NSWorkspace.activeSpaceDidChangeNotification, object: nil)
        let check = Timer(timeInterval: 0.55, target: self, selector: #selector(updateCoverage), userInfo: nil, repeats: true)
        check.tolerance = 0.08
        RunLoop.main.add(check, forMode: .common)
        timer = check
    }

    func applicationDidChangeScreenParameters(_ notification: Notification) { rebuild() }

    private func rebuild() {
        for (window, view) in desktops {
            view.freeze(true)
            window.close()
        }
        desktops.removeAll()
        for (index, screen) in NSScreen.screens.enumerated() {
            let window = NSWindow(contentRect: screen.frame, styleMask: .borderless, backing: .buffered, defer: false)
            window.isReleasedWhenClosed = false
            window.level = NSWindow.Level(rawValue: Int(CGWindowLevelForKey(.desktopWindow)) + 1)
            window.collectionBehavior = [.canJoinAllSpaces, .stationary, .ignoresCycle]
            window.ignoresMouseEvents = true
            window.hasShadow = false
            window.backgroundColor = .black
            window.setFrame(screen.frame, display: false)
            let view = RainView(frame: CGRect(origin: .zero, size: screen.frame.size), settings: config,
                                seed: 781 + Float(index) * 7919)
            window.contentView = view
            window.orderFrontRegardless()
            desktops.append((window, view))
        }
        updateCoverage()
    }

    @objc private func sleepDisplays() { asleep = true; updateCoverage() }
    @objc private func wakeDisplays() { asleep = false; rebuild() }

    @objc private func updateCoverage() {
        guard let primary = NSScreen.screens.first else { return }
        let windows = config.pauseCovered && !paused && !asleep ? Coverage.windows() : []
        for (window, view) in desktops {
            guard let screen = window.screen else { view.freeze(true); continue }
            let hidden = !window.occlusionState.contains(.visible) ||
                Coverage.covered(screen.visibleFrame, primaryHeight: primary.frame.height,
                                 scale: screen.backingScaleFactor, by: windows)
            view.freeze(paused || asleep || (config.pauseCovered && hidden))
        }
    }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        showSettings()
        return false
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { false }

    @objc private func showSettings() {
        if preferences == nil {
            preferences = settingsWindow(.wallpaper, playback: playback, togglePause: { [weak self] in
                self?.togglePause()
            }, quit: { NSApp.terminate(nil) }) { [weak self] settings in
                guard let self else { return }
                config = settings
                for (_, view) in desktops { view.settings = settings }
                updateCoverage()
                updateMenu()
            }
            preferences?.delegate = self
        }
        NSApp.activate()
        preferences?.makeKeyAndOrderFront(nil)
    }

    func windowWillClose(_ notification: Notification) { preferences = nil }

    @objc private func togglePause() {
        playback.paused.toggle()
        updateCoverage()
        updateMenu()
    }

    @objc private func toggleLogin() {
        do {
            let service = SMAppService.mainApp
            if service.status == .enabled { try service.unregister() }
            else if service.status != .requiresApproval { try service.register() }
            if service.status == .requiresApproval { SMAppService.openSystemSettingsLoginItems() }
        } catch {
            NSAlert(error: error).runModal()
        }
        updateMenu()
    }

    private func updateMenu() {
        guard config.showIcon else {
            if let icon { NSStatusBar.system.removeStatusItem(icon) }
            icon = nil
            return
        }
        if icon == nil {
            icon = NSStatusBar.system.statusItem(withLength: NSStatusItem.squareLength)
            icon?.button?.image = NSImage(systemSymbolName: "cloud.rain", accessibilityDescription: "Matrix Rain")
            icon?.button?.toolTip = "Matrix Rain"
        }
        let menu = NSMenu()
        menu.addItem(withTitle: "Settings…", action: #selector(showSettings), keyEquivalent: ",").target = self
        menu.addItem(withTitle: paused ? "Resume" : "Pause", action: #selector(togglePause), keyEquivalent: "").target = self
        let login = menu.addItem(withTitle: "Launch at Login", action: #selector(toggleLogin), keyEquivalent: "")
        login.target = self
        login.state = SMAppService.mainApp.status == .enabled ? .on : .off
        menu.addItem(.separator())
        menu.addItem(withTitle: "Quit Matrix Rain", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        icon?.menu = menu
    }
}
