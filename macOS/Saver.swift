import ScreenSaver

@objc(MatrixRainSaver)
final class MatrixRainSaver: ScreenSaverView {
    private var rain: RainView?
    private var sheet: NSWindow?

    override init?(frame: NSRect, isPreview: Bool) {
        super.init(frame: frame, isPreview: isPreview)
    }

    required init?(coder: NSCoder) { super.init(coder: coder) }

    override func startAnimation() {
        guard !isAnimating else { return }
        let config = Settings.read(.saver)
        let view = RainView(frame: bounds, settings: config, profile: isPreview ? .standard : nil)
        rain = view
        addSubview(view)
        animationTimeInterval = 1 / config[.fps]
        super.startAnimation()
    }

    override func animateOneFrame() { rain?.draw() }

    override func stopAnimation() {
        super.stopAnimation()
        rain?.removeFromSuperview()
        rain = nil
    }

    override var hasConfigureSheet: Bool { true }
    override var configureSheet: NSWindow? {
        sheet = settingsWindow(.saver) { [weak self] settings in
            self?.rain?.settings = settings
            self?.animationTimeInterval = 1 / settings[.fps]
        }
        return sheet
    }
}
