import CoreGraphics
import Foundation

/// The GTA VI map cursor has four light arcs, separated by four diagonal gaps.
enum MapCursorDetector {
    static func locate(in image: CGImage) -> CGPoint? {
        let scale = min(1, 1280 / Double(max(image.width, image.height)))
        let width = max(1, Int(Double(image.width) * scale))
        let height = max(1, Int(Double(image.height) * scale))
        var pixels = [UInt8](repeating: 0, count: width * height * 4)
        let rendered = pixels.withUnsafeMutableBytes { buffer -> Bool in
            guard let context = CGContext(data: buffer.baseAddress, width: width, height: height,
                                          bitsPerComponent: 8, bytesPerRow: width * 4,
                                          space: CGColorSpaceCreateDeviceRGB(),
                                          bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else {
                return false
            }
            context.interpolationQuality = .medium
            context.draw(image, in: CGRect(x: 0, y: 0, width: width, height: height))
            return true
        }
        guard rendered, width > 1, height > 1 else { return nil }
        for threshold in [UInt8(174), 143, 120] {
            var mask = [UInt8](repeating: 0, count: width * height)
            for index in mask.indices {
                let offset = index * 4
                let red = pixels[offset]
                let green = pixels[offset + 1]
                let blue = pixels[offset + 2]
                let low = min(red, green, blue)
                if low >= threshold, max(red, green, blue) - low <= 48 {
                    mask[index] = 1
                }
            }
            let raster = Raster(mask: mask, width: width, height: height)
            switch raster.cursor() {
            case .found(let center):
                return CGPoint(x: center.x / Double(width - 1), y: center.y / Double(height - 1))
            case .ambiguous:
                return nil
            case .missing:
                continue
            }
        }
        return nil
    }

    private enum Detection {
        case found(Point)
        case missing
        case ambiguous
    }

    private struct Point {
        let x: Double
        let y: Double

        static func + (a: Point, b: Point) -> Point { Point(x: a.x + b.x, y: a.y + b.y) }
        static func - (a: Point, b: Point) -> Point { Point(x: a.x - b.x, y: a.y - b.y) }
        static func * (p: Point, scale: Double) -> Point { Point(x: p.x * scale, y: p.y * scale) }
        var length: Double { hypot(x, y) }
    }

    private struct Arc {
        let center: Point
        let count: Int
        let xx: Double
        let xy: Double
        let yy: Double

        func isTangent(to radial: Point) -> Bool {
            let radius = radial.length
            let x = radial.x / radius
            let y = radial.y / radius
            let across = xx * x * x + 2 * xy * x * y + yy * y * y
            let along = xx + yy - across
            let spread = sqrt(max(0, along)) / radius
            return along >= across * 1.3 && (0.17...0.46).contains(spread)
        }
    }

    private struct Diameter {
        let first: Int
        let second: Int
        let center: Point
        let axis: Point
    }

    private struct Cell: Hashable {
        let x: Int
        let y: Int

        init(_ point: Point) {
            x = Int(point.x / 4)
            y = Int(point.y / 4)
        }

        init(x: Int, y: Int) {
            self.x = x
            self.y = y
        }
    }

    private struct Raster {
        let mask: [UInt8]
        let width: Int
        let height: Int

        func cursor() -> Detection {
            let arcs = components().sorted { $0.center.y < $1.center.y }
            guard arcs.count >= 4, arcs.count <= 900 else { return .missing }
            var diameters: [Cell: [Diameter]] = [:]
            var candidates: [(center: Point, radius: Double, score: Double)] = []
            for (index, first) in arcs.enumerated() {
                for secondIndex in arcs.indices.dropFirst(index + 1) {
                    let second = arcs[secondIndex]
                    let delta = second.center - first.center
                    if delta.y > 100 { break }
                    let distance = delta.length
                    guard (10...100).contains(distance),
                          max(first.count, second.count) <= 3 * min(first.count, second.count),
                          first.isTangent(to: delta * 0.5), second.isTangent(to: delta * 0.5) else {
                        continue
                    }
                    let center = (first.center + second.center) * 0.5
                    let diameter = Diameter(first: index, second: secondIndex, center: center, axis: delta * 0.522)
                    let cell = Cell(center)
                    for y in (cell.y - 1)...(cell.y + 1) {
                        for x in (cell.x - 1)...(cell.x + 1) {
                            for other in diameters[Cell(x: x, y: y)] ?? [] {
                                guard other.first != index, other.second != index,
                                      other.first != secondIndex, other.second != secondIndex,
                                      let match = score(diameter, other) else { continue }
                                candidates.append(match)
                            }
                        }
                    }
                    diameters[cell, default: []].append(diameter)
                }
            }
            guard let best = candidates.max(by: { $0.score < $1.score }) else { return .missing }
            let ambiguous = candidates.contains {
                ($0.center - best.center).length > max(best.radius, $0.radius)
                    && $0.score >= best.score - 0.10
            }
            return ambiguous ? .ambiguous : .found(best.center)
        }

        private func score(_ a: Diameter, _ b: Diameter) -> (center: Point, radius: Double, score: Double)? {
            let long = max(a.axis.length, b.axis.length)
            let short = min(a.axis.length, b.axis.length)
            let separation = (a.center - b.center).length
            let sine = abs(a.axis.x * b.axis.y - a.axis.y * b.axis.x) / (long * short)
            guard short >= long * 0.55, sine >= 0.76, separation <= max(2.2, short * 0.16) else {
                return nil
            }
            let center = (a.center + b.center) * 0.5
            var arcs = [Int](repeating: 0, count: 4)
            var gaps = 0
            var interior = 0
            var exterior = 0
            for sector in 0..<4 {
                for angle in [-20.0, -10, 0, 10, 20, 38, 45, 52] {
                    let theta = (Double(sector * 90) + angle) * .pi / 180
                    let radial = a.axis * cos(theta) + b.axis * sin(theta)
                    let hit = [0.93, 1.0, 1.07].contains { isLight(center + radial * $0) }
                    if angle <= 20 {
                        if hit { arcs[sector] += 1 }
                        if isLight(center + radial * 0.66) { interior += 1 }
                        if isLight(center + radial * 1.29) { exterior += 1 }
                    } else if hit {
                        gaps += 1
                    }
                }
            }
            let hits = arcs.reduce(0, +)
            guard arcs.allSatisfy({ $0 >= 3 }), hits >= 15,
                  gaps <= 5, interior <= 6, exterior <= 7 else { return nil }
            let quality = Double(hits) / 20 - Double(gaps) / 15
                - Double(interior + exterior) / 40 - separation / (short * 4)
            guard quality >= 0.52 else { return nil }
            return (center, long, quality)
        }

        private func isLight(_ point: Point) -> Bool {
            let x = Int(point.x.rounded())
            let y = Int(point.y.rounded())
            return x >= 0 && x < width && y >= 0 && y < height && mask[y * width + x] != 0
        }

        private func components() -> [Arc] {
            var remaining = mask
            var members: [Int] = []
            var arcs: [Arc] = []
            for seed in remaining.indices where remaining[seed] != 0 {
                remaining[seed] = 0
                members.removeAll(keepingCapacity: true)
                members.append(seed)
                var next = 0
                var sx = 0.0, sy = 0.0, sxx = 0.0, sxy = 0.0, syy = 0.0
                while next < members.count {
                    let index = members[next]
                    next += 1
                    let x = index % width
                    let y = index / width
                    if next <= 400 {
                        let dx = Double(x), dy = Double(y)
                        sx += dx
                        sy += dy
                        sxx += dx * dx
                        sxy += dx * dy
                        syy += dy * dy
                    }
                    for row in max(0, y - 1)...min(height - 1, y + 1) {
                        for column in max(0, x - 1)...min(width - 1, x + 1) {
                            let neighbor = row * width + column
                            if remaining[neighbor] != 0 {
                                remaining[neighbor] = 0
                                members.append(neighbor)
                            }
                        }
                    }
                }
                guard (4...400).contains(members.count) else { continue }
                let count = Double(members.count)
                let center = Point(x: sx / count, y: sy / count)
                let xx = sxx / count - center.x * center.x
                let xy = sxy / count - center.x * center.y
                let yy = syy / count - center.y * center.y
                guard (1.4...245).contains(xx + yy) else { continue }
                arcs.append(Arc(center: center, count: members.count, xx: xx, xy: xy, yy: yy))
            }
            return arcs
        }
    }
}
