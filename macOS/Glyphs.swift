import Cocoa

enum Glyphs {
    static let width = 1024, height = 512
    static let kana = "アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲン"
    static let marks = "日月田目山川千十下上下大木天口力正水火士米中工王人耳光文字本入"
    static let latin = "012345678901234567890123456789ZXNORMSTUA+=:<>-#/|"

    static func raster(japanese: Bool = true) -> [UInt8] {
        let symbols = Array((kana + latin + marks + "イオネリロ").prefix(128))
        let fallback = Array(latin)
        let font = CTFontCreateWithName("Menlo" as CFString, 130, nil)
        let jp = CTFontCreateWithName("HiraginoSans-W5" as CFString, 128, nil)
        let context = CGContext(data: nil, width: width, height: height, bitsPerComponent: 8,
                                bytesPerRow: width, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: 0)!
        context.setFillColor(gray: 1, alpha: 1)
        for (index, symbol) in symbols.enumerated() {
            var char = symbol
            var face = char.isASCII ? font : jp
            var code = String(char).utf16.first!
            var glyph: CGGlyph = 0
            if (!japanese && !char.isASCII) || !CTFontGetGlyphsForCharacters(face, &code, &glyph, 1) {
                char = fallback[index % fallback.count]
                code = String(char).utf16.first!
                face = font
                CTFontGetGlyphsForCharacters(face, &code, &glyph, 1)
            }
            guard let path = CTFontCreatePathForGlyph(face, glyph, nil) else { continue }
            let box = path.boundingBoxOfPath
            let w = "10".contains(char) ? 14 : max(4, min(19, box.width * (char.isASCII ? 0.245 : 0.172)))
            let h = char.isNumber ? 26 : max(4, min(28, box.height * (char.isASCII ? 0.308 : 0.240)))
            context.saveGState()
            context.translateBy(x: CGFloat(index % 16 * 64 + 32), y: CGFloat(height - index / 16 * 64 - 32))
            context.scaleBy(x: (marks.contains(char) ? w : -w) / box.width, y: h / box.height)
            context.translateBy(x: -box.midX, y: -box.midY)
            context.addPath(path)
            context.fillPath()
            context.restoreGState()
        }
        return Array(UnsafeBufferPointer(start: context.data!.assumingMemoryBound(to: UInt8.self), count: width * height))
    }

    // Transpose after each horizontal pass so the next pass blurs vertically.
    static func blur(_ source: [UInt8], radius: Int) -> [UInt8] {
        var a = source, b = source
        for _ in 0..<3 {
            for (w,h) in [(width,height), (height,width)] {
                for row in 0..<h {
                    let offset = row * w
                    var sum = a[offset..<(offset + radius)].reduce(0) { $0 + Int($1) }
                    for x in 0..<w {
                        if x + radius < w { sum += Int(a[offset + x + radius]) }
                        if x > radius { sum -= Int(a[offset + x - radius - 1]) }
                        b[x * h + row] = UInt8((sum + radius) / (2 * radius + 1))
                    }
                }
                swap(&a, &b)
            }
        }
        return a
    }

    static func pixels() -> [UInt8] {
        let source = raster()
        var pixels = [UInt8](repeating: 0, count: source.count * 4)
        for (channel, radius) in [0,1,3,7].enumerated() {
            let data = radius == 0 ? source : blur(source, radius: radius)
            for i in source.indices { pixels[i * 4 + channel] = data[i] }
        }
        return pixels
    }
}
