// Render an HTML/SVG file to PNG with WebKit (offscreen window, no network needed).
// Build: swiftc -O svgshot.swift -o svgshot      Usage: svgshot <file.html> <out.png> <width> <height>
import AppKit
import WebKit

let args = CommandLine.arguments
guard args.count == 5, let w = Double(args[3]), let h = Double(args[4]) else {
  FileHandle.standardError.write("usage: svgshot <file.html> <out.png> <width> <height>\n".data(using: .utf8)!)
  exit(2)
}
let input = URL(fileURLWithPath: args[1])
let output = URL(fileURLWithPath: args[2])

class Shot: NSObject, WKNavigationDelegate {
  let view: WKWebView
  let window: NSWindow
  init(width: Double, height: Double) {
    let frame = NSRect(x: -10000, y: -10000, width: width, height: height)
    window = NSWindow(contentRect: frame, styleMask: [.borderless], backing: .buffered, defer: false)
    view = WKWebView(frame: NSRect(x: 0, y: 0, width: width, height: height))
    super.init()
    window.contentView = view
    window.orderBack(nil)
    view.navigationDelegate = self
  }
  func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) {
      let cfg = WKSnapshotConfiguration()
      webView.takeSnapshot(with: cfg) { image, error in
        guard let image = image, let tiff = image.tiffRepresentation, let rep = NSBitmapImageRep(data: tiff),
              let png = rep.representation(using: .png, properties: [:]) else {
          FileHandle.standardError.write("snapshot failed: \(String(describing: error))\n".data(using: .utf8)!)
          exit(1)
        }
        try? png.write(to: output)
        exit(0)
      }
    }
  }
}

let app = NSApplication.shared
app.setActivationPolicy(.prohibited)
let shot = Shot(width: w, height: h)
shot.view.loadFileURL(input, allowingReadAccessTo: input.deletingLastPathComponent())
DispatchQueue.main.asyncAfter(deadline: .now() + 30) { FileHandle.standardError.write("timeout\n".data(using: .utf8)!); exit(1) }
app.run()
