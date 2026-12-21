// Rend icone/doppelhaus.svg aux tailles d'une icône macOS, fond transparent : swift icone/fabriquer.swift <svg> <dossier.iconset>
import AppKit
let a = CommandLine.arguments
guard a.count == 3, let svg = NSImage(contentsOf: URL(fileURLWithPath: a[1])) else { fputs("SVG illisible\n", stderr); exit(1) }
let sortie = URL(fileURLWithPath: a[2])
try? FileManager.default.createDirectory(at: sortie, withIntermediateDirectories: true)
for base in [16, 32, 128, 256, 512] { for echelle in [1, 2] {
    let px = base * echelle
    guard let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: px, pixelsHigh: px, bitsPerSample: 8, samplesPerPixel: 4,
                                     hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0) else { exit(1) }
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
    NSColor.clear.set(); NSRect(x: 0, y: 0, width: px, height: px).fill()
    svg.draw(in: NSRect(x: 0, y: 0, width: px, height: px))
    NSGraphicsContext.restoreGraphicsState()
    let nom = "icon_\(base)x\(base)" + (echelle == 2 ? "@2x" : "") + ".png"
    try! rep.representation(using: .png, properties: [:])!.write(to: sortie.appendingPathComponent(nom))
} }
