import Cocoa

enum Coverage {
    static func windows() -> [CGRect] {
        guard let list = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements],
                                                     kCGNullWindowID) as? [[String: Any]] else { return [] }
        return list.compactMap { entry in
            guard entry[kCGWindowLayer as String] as? Int == 0,
                  entry[kCGWindowOwnerPID as String] as? Int32 != getpid(),
                  (entry[kCGWindowAlpha as String] as? Double ?? 1) >= 0.99,
                  let rect = entry[kCGWindowBounds as String] as? NSDictionary else { return nil }
            return CGRect(dictionaryRepresentation: rect)
        }
    }

    static func covered(_ frame: CGRect, primaryHeight: CGFloat, scale: CGFloat, by windows: [CGRect]) -> Bool {
        // Quartz uses the top left of the primary display. AppKit uses its bottom left.
        let area = CGRect(x: frame.minX, y: primaryHeight - frame.maxY,
                          width: frame.width, height: frame.height)
        return windows.contains { $0.contains(area.insetBy(dx: 2 / scale, dy: 2 / scale)) }
    }
}
