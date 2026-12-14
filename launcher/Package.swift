// swift-tools-version: 5.9
import PackageDescription

let package = Package(name: "CSMac", platforms: [.macOS(.v13)], targets: [
    .executableTarget(name: "CSMac"),
    .testTarget(name: "CSMacTests", dependencies: ["CSMac"])
])
