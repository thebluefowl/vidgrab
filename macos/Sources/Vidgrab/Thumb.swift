import AppKit
import ImageIO
import SwiftUI

@MainActor
final class ThumbCache {
    static let shared = ThumbCache()
    private let cache = NSCache<NSString, NSImage>()
    func image(_ src: String) async -> NSImage? {
        if let i = cache.object(forKey: src as NSString) { return i }
        guard let u = URL(string: src) else { return nil }
        let img: NSImage? = await Task.detached {
            guard let (d, _) = try? await URLSession.shared.data(from: u),
                  let s = CGImageSourceCreateWithData(d as CFData, nil),
                  let cg = CGImageSourceCreateThumbnailAtIndex(s, 0, [
                      kCGImageSourceCreateThumbnailFromImageAlways: true,
                      kCGImageSourceCreateThumbnailWithTransform: true,
                      kCGImageSourceThumbnailMaxPixelSize: 720] as CFDictionary) else { return nil }
            return NSImage(cgImage: cg, size: .zero)
        }.value
        if let img { cache.setObject(img, forKey: src as NSString) }
        return img
    }
}

struct Thumb: View {
    let url: String, src: String
    var radius: CGFloat = 5
    @State private var image: NSImage?
    var body: some View {
        ZStack {
            Rectangle().fill(swatch(url))
            if let image { Image(nsImage: image).resizable().scaledToFill() }
        }
        .clipShape(RoundedRectangle(cornerRadius: radius, style: .continuous))
        .task(id: src) { image = src.isEmpty ? nil : await ThumbCache.shared.image(src) }
    }
}
