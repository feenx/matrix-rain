import SwiftUI

private struct Preview: NSViewRepresentable {
    let settings: Settings
    let profile: Profile

    func makeNSView(context: Context) -> RainView {
        let view = RainView(frame: .zero, settings: settings, profile: profile)
        view.freeze(false)
        return view
    }

    func updateNSView(_ view: RainView, context: Context) {
        view.settings = settings
        view.profile = profile
    }

    static func dismantleNSView(_ view: RainView, coordinator: ()) { view.freeze(true) }
}

final class Playback: ObservableObject {
    @Published var paused = false
}

struct Preferences: View {
    let mode: Mode
    @State var draft: Settings
    @State var profile: Profile
    @ObservedObject var playback: Playback
    let finish: (Settings?) -> Void
    var togglePause: (() -> Void)?
    var quit: (() -> Void)?

    private func slider(_ key: Control) -> some View {
        let value = Binding(get: { draft[key] }, set: { draft[key] = $0 })
        return HStack {
            Text(key.spec.label).frame(width: 106, alignment: .leading)
            Slider(value: value, in: key.spec.range, step: key == .fps || key == .highlights ? 1 : 0.01)
                .accessibilityLabel(key.spec.label)
            Text(label(key)).monospacedDigit().frame(width: 68, alignment: .trailing)
        }
    }

    private func label(_ key: Control) -> String {
        switch key {
        case .fps: return "\(Int(draft[key])) fps"
        case .highlights: return "\(Int(draft[key])) nits"
        case .speed: return String(format: "%.2f×", draft[key])
        default: return "\(Int((draft[key] * 100).rounded()))%"
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text(mode.title).font(.title2.bold())
                Spacer()
                Button("Copy from \(mode.other.title)") {
                    draft.copyAppearance(from: .read(mode.other))
                }
            }
            Preview(settings: draft, profile: profile)
                .frame(height: 166).clipShape(RoundedRectangle(cornerRadius: 10))
            slider(.speed)
            slider(.brightness)
            slider(.fps)
            slider(.highlights)
            Divider()
            Picker("Resolution profile", selection: $profile) {
                ForEach(Profile.allCases, id: \.self) { Text($0.rawValue).tag($0) }
            }.pickerStyle(.segmented)
            slider(profile.size)
            slider(profile.density)
            if mode == .wallpaper {
                Divider()
                Toggle("Pause on each covered display", isOn: $draft.pauseCovered)
                Toggle("Show menu bar icon", isOn: $draft.showIcon)
                Text("Reopen Matrix Rain to access these controls when the icon is hidden.")
                    .font(.caption).foregroundStyle(.secondary)
            }
            Divider()
            HStack {
                if let togglePause, let quit {
                    Button(playback.paused ? "Resume" : "Pause", action: togglePause)
                    Button("Quit", action: quit)
                }
                Button("Reset") { draft = Settings() }
                Spacer()
                Button("Cancel") { finish(nil) }.keyboardShortcut(.cancelAction)
                Button("Save") { finish(draft) }.keyboardShortcut(.defaultAction)
            }
        }
        .padding(22).frame(width: 510)
    }
}

@MainActor
func settingsWindow(_ mode: Mode, playback: Playback = Playback(), togglePause: (() -> Void)? = nil,
                    quit: (() -> Void)? = nil, apply: @escaping (Settings) -> Void) -> NSWindow {
    let window = NSWindow(contentRect: .zero, styleMask: [.titled, .closable], backing: .buffered, defer: false)
    window.title = "Matrix Rain · " + mode.title
    window.isReleasedWhenClosed = false
    let screen = NSScreen.main
    let size = screen?.frame.size ?? .zero
    let scale = screen?.backingScaleFactor ?? 1
    let profile = Profile.select(Int(size.width * scale), Int(size.height * scale))
    let content = Preferences(mode: mode, draft: .read(mode), profile: profile, playback: playback,
                              finish: { [weak window] result in
        if let result {
            result.save(mode)
            apply(result)
        }
        guard let window else { return }
        if let parent = window.sheetParent { parent.endSheet(window) }
        else { window.close() }
    }, togglePause: togglePause, quit: quit)
    let host = NSHostingController(rootView: content)
    window.contentViewController = host
    window.setContentSize(host.view.fittingSize)
    window.center()
    return window
}
