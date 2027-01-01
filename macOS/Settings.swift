import ScreenSaver

enum Mode {
    case wallpaper, saver

    var defaults: UserDefaults {
        let domain = "io.github.feenx.MatrixRain." + (self == .saver ? "Saver" : "Wallpaper")
        return ScreenSaverDefaults(forModuleWithName: domain) ?? UserDefaults(suiteName: domain)!
    }

    var other: Mode { self == .wallpaper ? .saver : .wallpaper }
    var title: String { self == .wallpaper ? "Wallpaper" : "Screen Saver" }
}

enum Profile: String, CaseIterable {
    case standard = "1080p", large = "1440p", ultra = "4K"

    static func select(_ width: Int, _ height: Int) -> Self {
        if min(width, height) >= 2000 && max(width, height) >= 3600 { return .ultra }
        return min(width, height) >= 1400 ? .large : .standard
    }

    var size: Control {
        switch self {
        case .standard: return .size
        case .large: return .largeSize
        case .ultra: return .ultraSize
        }
    }

    var density: Control {
        switch self {
        case .standard: return .density
        case .large: return .largeDensity
        case .ultra: return .ultraDensity
        }
    }
}

enum Control: String, CaseIterable {
    case speed, brightness, fps, highlights, size, largeSize, ultraSize, density, largeDensity, ultraDensity

    var spec: (label: String, range: ClosedRange<Double>, initial: Double) {
        switch self {
        case .speed: return ("Speed", 0.25...2.5, 1)
        case .brightness: return ("Brightness", 0.15...1.35, 1)
        case .fps: return ("Frame rate", 12...60, 30)
        case .highlights: return ("HDR highlights", 100...900, 500)
        case .size: return ("Text size", 0.55...2, 1)
        case .largeSize: return ("Text size", 0.45...2, 0.85)
        case .ultraSize: return ("Text size", 0.35...2, 0.70)
        case .density: return ("Density", 0.5...1.5, 1)
        case .largeDensity: return ("Density", 0.5...1.5, 0.95)
        case .ultraDensity: return ("Density", 0.5...1.5, 0.90)
        }
    }
}

struct Settings: Equatable {
    private var values = [String: Double]()
    var pauseCovered = true
    var showIcon = true

    subscript(key: Control) -> Double {
        get { values[key.rawValue] ?? key.spec.initial }
        set {
            let range = key.spec.range
            let value = newValue.isFinite ? newValue : key.spec.initial
            values[key.rawValue] = min(range.upperBound, max(range.lowerBound, value))
        }
    }

    mutating func copyAppearance(from source: Settings) { values = source.values }

    static func read(_ mode: Mode, store: UserDefaults? = nil) -> Settings {
        let defaults = store ?? mode.defaults
        var result = Settings()
        for key in Control.allCases {
            if let value = defaults.object(forKey: key.rawValue) as? Double { result[key] = value }
        }
        if mode == .wallpaper {
            result.pauseCovered = defaults.object(forKey: "pauseCovered") as? Bool ?? true
            result.showIcon = defaults.object(forKey: "showIcon") as? Bool ?? true
        }
        return result
    }

    func save(_ mode: Mode, store: UserDefaults? = nil) {
        let defaults = store ?? mode.defaults
        for key in Control.allCases { defaults.set(self[key], forKey: key.rawValue) }
        if mode == .wallpaper {
            defaults.set(pauseCovered, forKey: "pauseCovered")
            defaults.set(showIcon, forKey: "showIcon")
        }
        defaults.synchronize()
    }
}
