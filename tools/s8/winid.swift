// Print "<window id> <width> <height>" for the first on-screen window owned by the named process (S8 evidence).
import CoreGraphics
import Foundation

let owner = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "Ops"
let info = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []
for w in info {
    guard (w[kCGWindowOwnerName as String] as? String) == owner, (w[kCGWindowLayer as String] as? Int) == 0,
          let num = w[kCGWindowNumber as String] as? Int,
          let b = w[kCGWindowBounds as String] as? [String: Any] else { continue }
    let width = (b["Width"] as? Double) ?? 0, height = (b["Height"] as? Double) ?? 0
    if width < 200 { continue }
    print("\(num) \(Int(width)) \(Int(height))")
    exit(0)
}
exit(1)
