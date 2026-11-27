// S8 evidence helper: render a URL in an off-screen WKWebView (the same engine as Ops.app) and save a 1x PNG.
// Usage: webshot <url> <width> <height> <out.png>
import AppKit
import WebKit

final class Shot: NSObject, WKNavigationDelegate {
    let url: URL, w: CGFloat, h: CGFloat, out: String
    var window: NSWindow?
    var web: WKWebView?

    init(url: URL, w: CGFloat, h: CGFloat, out: String) {
        self.url = url; self.w = w; self.h = h; self.out = out
    }

    @MainActor func start() {
        let rect = NSRect(x: -20000, y: -20000, width: w, height: h)
        let win = NSWindow(contentRect: rect, styleMask: [.borderless], backing: .buffered, defer: false)
        let cfg = WKWebViewConfiguration()
        cfg.websiteDataStore = .nonPersistent()
        let web = WKWebView(frame: NSRect(x: 0, y: 0, width: w, height: h), configuration: cfg)
        web.navigationDelegate = self
        win.contentView = web
        win.orderBack(nil)
        self.window = win; self.web = web
        web.load(URLRequest(url: url))
        Timer.scheduledTimer(withTimeInterval: 20, repeats: false) { _ in
            FileHandle.standardError.write("webshot: timeout\n".data(using: .utf8)!); exit(3)
        }
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) { self.snap() }
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) { fail(error) }
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        fail(error)
    }

    func fail(_ error: Error) {
        FileHandle.standardError.write("webshot: \(error.localizedDescription)\n".data(using: .utf8)!); exit(2)
    }

    @MainActor func snap() {
        let conf = WKSnapshotConfiguration()
        conf.rect = NSRect(x: 0, y: 0, width: w, height: h)
        conf.snapshotWidth = NSNumber(value: Double(w))
        web?.takeSnapshot(with: conf) { image, error in
            guard let image else { self.fail(error ?? NSError(domain: "webshot", code: 1)); return }
            let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: Int(self.w), pixelsHigh: Int(self.h),
                                       bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
                                       colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
            rep.size = NSSize(width: self.w, height: self.h)
            NSGraphicsContext.saveGraphicsState()
            let ctx = NSGraphicsContext(bitmapImageRep: rep)!
            ctx.imageInterpolation = .none
            NSGraphicsContext.current = ctx
            image.draw(in: NSRect(x: 0, y: 0, width: self.w, height: self.h), from: .zero, operation: .copy, fraction: 1)
            NSGraphicsContext.restoreGraphicsState()
            let png = rep.representation(using: .png, properties: [:])!
            try? png.write(to: URL(fileURLWithPath: self.out))
            print("webshot \(self.out) \(Int(self.w))x\(Int(self.h))")
            exit(0)
        }
    }
}

let args = CommandLine.arguments
guard args.count == 5, let url = URL(string: args[1]), let w = Double(args[2]), let h = Double(args[3]) else {
    FileHandle.standardError.write("usage: webshot <url> <width> <height> <out.png>\n".data(using: .utf8)!); exit(64)
}
MainActor.assumeIsolated {
    let app = NSApplication.shared
    app.setActivationPolicy(.prohibited)
    let shot = Shot(url: url, w: CGFloat(w), h: CGFloat(h), out: args[4])
    shot.start()
    withExtendedLifetime(shot) { app.run() }
}
