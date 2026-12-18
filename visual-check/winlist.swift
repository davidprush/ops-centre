// On-screen windows (id, owner, size in points) for screencapture -l. Build: swiftc -O winlist.swift -o winlist
import CoreGraphics
import Foundation
let opts: CGWindowListOption = [.optionOnScreenOnly, .excludeDesktopElements]
guard let raw = CGWindowListCopyWindowInfo(opts, kCGNullWindowID) as? [[String: Any]] else { print("NIL"); exit(0) }
for w in raw {
  let owner = (w[kCGWindowOwnerName as String] as? String) ?? "?"
  let wid = w[kCGWindowNumber as String] ?? ""
  let pid = w[kCGWindowOwnerPID as String] ?? ""
  let b = w[kCGWindowBounds as String] as? [String: Any]
  print("id=\(wid) pid=\(pid) owner=\(owner.replacingOccurrences(of: " ", with: "_")) size=\(b?["Width"] ?? 0)x\(b?["Height"] ?? 0)")
}
