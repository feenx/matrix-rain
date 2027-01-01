import ScreenSaver
import MetalKit

@main
@MainActor
enum Tests {
    static func main() throws {
        _ = NSApplication.shared
        checkSettings()
        checkDisplays()
        try checkMetal()
        checkBundle()
        print("All Mac checks passed.")
    }

    static func checkSettings() {
        let name = "MatrixRainTest-" + UUID().uuidString
        let desktop = UserDefaults(suiteName: name)!
        let saver = UserDefaults(suiteName: name + "-saver")!
        defer {
            desktop.removePersistentDomain(forName: name)
            saver.removePersistentDomain(forName: name + "-saver")
        }
        var config = Settings()
        for key in Control.allCases {
            config[key] = .nan
            precondition(config[key] == key.spec.initial)
            config[key] = -100
            precondition(config[key] == key.spec.range.lowerBound)
            config[key] = 1000
            precondition(config[key] == key.spec.range.upperBound)
        }
        config.showIcon = false
        config.pauseCovered = false
        config.save(.wallpaper, store: desktop)
        precondition(Settings.read(.wallpaper, store: desktop) == config)
        var copy = Settings.read(.saver, store: saver)
        precondition(copy[.speed] == 1)
        copy.copyAppearance(from: config)
        copy.save(.saver, store: saver)
        config[.speed] = 0.6
        config.save(.wallpaper, store: desktop)
        precondition(Settings.read(.saver, store: saver)[.speed] == 2.5)
        precondition(saver.object(forKey: "showIcon") == nil && copy.pauseCovered)
        print("Settings limits, isolation and copy passed")
    }

    static func checkDisplays() {
        let area = CGRect(x: -1920, y: 100, width: 1920, height: 1000)
        let window = CGRect(x: -1920, y: 340, width: 1920, height: 1000)
        precondition(Coverage.covered(area, primaryHeight: 1440, scale: 2, by: [window]))
        precondition(!Coverage.covered(area, primaryHeight: 1440, scale: 2, by: [window.offsetBy(dx: 8, dy: 0)]))
        precondition(!Coverage.covered(area.offsetBy(dx: 1920, dy: 0), primaryHeight: 1440, scale: 2, by: [window]))
        var clock = RainClock()
        _ = clock.tick(10)
        let previous = clock.tick(10.1)
        clock.pause()
        precondition(clock.tick(200) == previous)
        precondition(clock.tick(200.1) > previous)
        print("Window coverage and pause timing passed")
    }

    static func checkMetal() throws {
        let url = URL(fileURLWithPath: "dist/macOS/Matrix Rain.app/Contents/Resources/Rain.metal")
        let renderer = try Renderer(shaderURL: url)
        precondition(MemoryLayout<Scene>.stride == 64)
        for japanese in [true, false] {
            let raster = Glyphs.raster(japanese: japanese)
            for tile in 0..<128 {
                let base = tile / 16 * 64 * Glyphs.width + tile % 16 * 64
                precondition((0..<64).contains { y in
                    let start = base + y * Glyphs.width
                    return raster[start..<(start+64)].contains { $0 > 0 }
                })
            }
        }
        for (w,h,profile) in [(1920,1080,Profile.standard),(2560,1440,.large),(3440,1440,.large),(3840,2160,.ultra)] {
            precondition(Profile.select(w,h) == profile && Profile.select(h,w) == profile)
            let desc = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba16Float, width: w, height: h, mipmapped: false)
            desc.usage = [.renderTarget]
            desc.storageMode = .shared
            let target = renderer.device.makeTexture(descriptor: desc)!
            let pass = MTLRenderPassDescriptor()
            pass.colorAttachments[0].texture = target
            pass.colorAttachments[0].loadAction = .clear
            pass.colorAttachments[0].storeAction = .store
            func render(_ time: Float, _ headroom: Float) -> [Float16] {
                let layers = Scene.layers(width: w, height: h, time: time, seed: 781,
                                          settings: Settings(), headroom: headroom)
                precondition(layers.count == 4 && layers[2].headroom == headroom)
                let command = renderer.encode(pass, scenes: layers)!
                command.commit()
                command.waitUntilCompleted()
                precondition(command.status == .completed)
                var pixels = [Float16](repeating: 0, count: w*h*4)
                target.getBytes(&pixels, bytesPerRow: w*8, from: MTLRegionMake2D(0,0,w,h), mipmapLevel: 0)
                return pixels
            }
            let a = render(1,1)
            if w == 1920 {
                let image = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: w, pixelsHigh: h,
                    bitsPerSample: 8, samplesPerPixel: 3, hasAlpha: false, isPlanar: false,
                    colorSpaceName: .deviceRGB, bytesPerRow: w * 3, bitsPerPixel: 24)!
                let bytes = image.bitmapData!
                for i in 0..<(w*h) {
                    for channel in 0..<3 {
                        let value = min(1, max(0, Float(a[i * 4 + channel])))
                        let srgb = value < 0.0031308 ? 12.92 * value : 1.055 * pow(value, 1/2.4) - 0.055
                        bytes[i * 3 + channel] = UInt8((255 * srgb).rounded())
                    }
                }
                try image.representation(using: .png, properties: [:])!.write(to:
                    URL(fileURLWithPath: "build/macOS/preview.png"))
            }
            precondition(a != render(2,1))
            let hdr = render(1,3)
            var peak: Float16 = 0, extended: Float16 = 0
            for i in stride(from: 1, to: a.count, by: 4) {
                peak = max(peak, a[i])
                extended = max(extended, hdr[i])
            }
            print(w,h,"green peaks",peak,extended)
            precondition(peak > 0 && extended > max(1, peak))
        }
    }

    static func checkBundle() {
        let bundle = Bundle(url: URL(fileURLWithPath: "dist/macOS/Matrix Rain.saver"))!
        let type = bundle.principalClass as! ScreenSaverView.Type
        for preview in [true, false] {
            let frame = CGRect(x: 0, y: 0, width: 640, height: 360)
            let saver = type.init(frame: frame, isPreview: preview)!
            let window = NSWindow(contentRect: frame, styleMask: .borderless, backing: .buffered, defer: false)
            window.contentView = saver
            saver.startAnimation()
            precondition(saver.isAnimating && saver.hasConfigureSheet)
            precondition(saver.configureSheet!.frame.height > 300)
            saver.animateOneFrame()
            precondition((saver.subviews.first as? MTKView)?.device != nil)
            saver.stopAnimation()
            precondition(!saver.isAnimating && saver.subviews.isEmpty)
        }
        print("Screen saver principal class, sheet and both lifecycles passed")
    }
}
