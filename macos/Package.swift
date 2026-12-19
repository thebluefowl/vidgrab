// swift-tools-version:6.0
import PackageDescription

let package = Package(
    name: "Vidgrab",
    platforms: [.macOS(.v15)],
    targets: [
        .executableTarget(
            name: "Vidgrab",
            path: "Sources/Vidgrab",
            swiftSettings: [.swiftLanguageMode(.v5)]
        ),
    ]
)
