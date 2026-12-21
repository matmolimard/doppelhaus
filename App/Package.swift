// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "DoppelHaus",
    platforms: [.macOS(.v14)],
    targets: [
        .executableTarget(name: "DoppelHaus", path: "Sources/DoppelHaus")
    ]
)
