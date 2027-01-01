import MetalKit

struct Scene {
    let canvas: SIMD2<Float>
    let time, seed, white, headroom, speed, brightness: Float
    let pitch: SIMD2<Float>
    let columns, layer, intensity, softness, spacing, motion: Float

    var count: Int { Int(columns) * (Int(ceil(canvas.y / pitch.y)) + 6) }

    static func layers(width: Int, height: Int, time: Float, seed: Float, settings: Settings,
                       headroom: Float, preview: Profile? = nil) -> [Scene] {
        let levels: [(Float, Float, Float, Float, Float, Float)] = [
            (10, 13, 0.043, 0.86, 1.22, 0.57),
            (14, 18, 0.20, 0.30, 1.53, 0.79),
            (18, 22, 1, 0, 1.12, 0.98),
            (26, 32, 0.42, 0.14, 3.52, 1.11)
        ]
        let profile = preview ?? Profile.select(width, height)
        let w = Float(width), h = Float(height)
        let base = preview == nil ? min(w * 0.85, h) / 1080 : min(0.95, max(0.35, w / 850))
        let scale = base * Float(settings[profile.size])
        // Map nominal 100-nit reference white to 1.0 in extended linear sRGB.
        let ratio = max(1, min(headroom, Float(settings[.highlights]) / 100))
        return levels.enumerated().map { index, level in
            let (x,y,power,blur,spacing,rate) = level
            let pitch = SIMD2(x, y) * scale
            return Scene(canvas: SIMD2(w,h), time: time, seed: seed, white: 1, headroom: ratio,
                         speed: Float(settings[.speed]), brightness: Float(settings[.brightness]),
                         pitch: pitch, columns: ceil(w / pitch.x) + 3, layer: Float(index),
                         intensity: power, softness: blur,
                         spacing: spacing / Float(settings[profile.density]), motion: rate)
        }
    }
}

final class Renderer: NSObject {
    static let shared: Renderer? = {
        do { return try Renderer() }
        catch { NSLog("Matrix Rain renderer failed: %@", String(describing: error)); return nil }
    }()

    let device: MTLDevice
    let queue: MTLCommandQueue
    private let pipeline: MTLRenderPipelineState
    private let atlas: MTLTexture

    enum Failure: Error { case missingResource, unavailable }

    init(shaderURL: URL? = Bundle(for: Renderer.self).url(forResource: "Rain", withExtension: "metal")) throws {
        guard let shaderURL else { throw Failure.missingResource }
        guard let gpu = MTLCreateSystemDefaultDevice(), let commands = gpu.makeCommandQueue() else {
            throw Failure.unavailable
        }
        device = gpu
        queue = commands
        let source = try String(contentsOf: shaderURL, encoding: .utf8)
        let library = try gpu.makeLibrary(source: source, options: nil)
        let descriptor = MTLRenderPipelineDescriptor()
        descriptor.vertexFunction = library.makeFunction(name: "rainVertex")
        descriptor.fragmentFunction = library.makeFunction(name: "rainFragment")
        let color = descriptor.colorAttachments[0]!
        color.pixelFormat = .rgba16Float
        color.isBlendingEnabled = true
        color.sourceRGBBlendFactor = .one
        color.destinationRGBBlendFactor = .one
        color.destinationAlphaBlendFactor = .one
        pipeline = try gpu.makeRenderPipelineState(descriptor: descriptor)
        let texture = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba8Unorm,
            width: Glyphs.width, height: Glyphs.height, mipmapped: false)
        texture.storageMode = .shared
        guard let glyphs = gpu.makeTexture(descriptor: texture) else { throw Failure.unavailable }
        let pixels = Glyphs.pixels()
        glyphs.replace(region: MTLRegionMake2D(0,0,Glyphs.width,Glyphs.height), mipmapLevel: 0,
                       withBytes: pixels, bytesPerRow: Glyphs.width * 4)
        atlas = glyphs
    }

    func encode(_ pass: MTLRenderPassDescriptor, scenes: [Scene]) -> MTLCommandBuffer? {
        guard let command = queue.makeCommandBuffer(),
              let encoder = command.makeRenderCommandEncoder(descriptor: pass) else { return nil }
        encoder.setRenderPipelineState(pipeline)
        encoder.setFragmentTexture(atlas, index: 0)
        for var scene in scenes {
            encoder.setVertexBytes(&scene, length: MemoryLayout<Scene>.stride, index: 0)
            encoder.drawPrimitives(type: .triangleStrip, vertexStart: 0, vertexCount: 4, instanceCount: scene.count)
        }
        encoder.endEncoding()
        return command
    }
}

struct RainClock {
    private var previous: Double?
    private(set) var elapsed: Double = 0

    mutating func pause() { previous = nil }
    mutating func tick(_ now: Double) -> Float {
        if let previous { elapsed += min(0.25, max(0, now - previous)) }
        previous = now
        return Float(elapsed)
    }
}

@MainActor
final class RainView: MTKView, MTKViewDelegate {
    var settings: Settings {
        didSet { preferredFramesPerSecond = Int(settings[.fps]) }
    }
    var profile: Profile?
    let seed: Float
    private var clock = RainClock()

    init(frame: NSRect, settings: Settings, seed: Float = 781, profile: Profile? = nil) {
        self.settings = settings
        self.seed = seed
        self.profile = profile
        super.init(frame: frame, device: Renderer.shared?.device)
        isPaused = true
        colorPixelFormat = .rgba16Float
        clearColor = MTLClearColorMake(0,0,0,1)
        colorspace = CGColorSpace(name: CGColorSpace.extendedLinearSRGB)
        (layer as? CAMetalLayer)?.wantsExtendedDynamicRangeContent = true
        preferredFramesPerSecond = Int(settings[.fps])
        autoresizingMask = [.width, .height]
        delegate = self
    }

    required init(coder: NSCoder) { fatalError("Programmatic view") }

    func freeze(_ frozen: Bool) {
        if frozen { clock.pause() }
        isPaused = frozen
    }

    func mtkView(_ view: MTKView, drawableSizeWillChange size: CGSize) {}

    func draw(in view: MTKView) {
        guard let renderer = Renderer.shared, let pass = currentRenderPassDescriptor,
              let drawable = currentDrawable else { return }
        let headroom = window?.screen?.maximumExtendedDynamicRangeColorComponentValue ?? 1
        let scenes = Scene.layers(width: drawable.texture.width, height: drawable.texture.height,
                                  time: clock.tick(CACurrentMediaTime()), seed: seed, settings: settings,
                                  headroom: Float(headroom), preview: profile)
        guard let command = renderer.encode(pass, scenes: scenes) else { return }
        command.present(drawable)
        command.commit()
    }
}
