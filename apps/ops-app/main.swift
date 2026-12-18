// Ops.app 0.12.0 - a thin native window around ops-web (read-only; offline local view). AppKit + WKWebView, ad-hoc signed on BotMachine.
// URL: --url <url> or OPS_WEB_URL, default http://127.0.0.1:8090/. Dark #080e19 from the first frame (no white flash),
// a dark retry page in the session theme while ops-web is not answering, Cmd+R reload, Cmd+Q quit, window frame remembered.
// --measure-out <file> writes one JSON line of paint / load timings after the first page load, and --snapshot-out <png>
// saves the web view's own rendering of that page (verification only; nothing is written without these flags).
// 0.7.0 (S16.1): when ops-web cannot be reached, the window shows this Mac's offline local view instead of the bare
// retry page: `~/.local/bin/ops-agent local-view --html --last-seen <ISO>` (or --agent <path>) renders the Mac's own
// agent sample with an "OFFLINE · last seen ..." banner and no actions. The last successful load time is kept in the
// app's defaults (key lastSeen). Without an agent the retry page stays.
// 0.10.0 (S19): the Grok Bot window is a second native NSWindow with its own WKWebView on <url>/grokbot (Window >
// Grok Bot, Shift+Cmd+G, or the page's "Grok Bot window" link, which never navigates the main window). It allows only
// the ops-web origin, offers an NSOpenPanel for the drop box's file chooser, and keeps no cookies on disk.
// --grokbot opens it at launch; with --measure-out / --snapshot-out the Grok Bot window is the one measured, and
// --windows-out <file> writes one JSON line listing the app's native windows (verification only).
// 0.12.2 (Ops Centre 0.14.1, item 12): ONE theme. The app keeps the last choice (its defaults, key theme; a --url
// ?theme= is a choice too) and every page load carries it; the page saves it and drops it from its address. A
// change on the page's switch comes back through the opsTheme message (from the ops-web origin only): the app saves
// it, ticks View > Theme and pushes it to the other window. A View > Theme pick is pushed into both pages
// (window.opsSetTheme), or reloads a page that cannot take it. --theme-flip <huddy|slate> (verification only)
// clicks the page's own switch, then a card, and measures after that navigation.
// 0.12.1 (Ops Centre 0.14.0): View > Theme is HUDdy (default) or Slate (opt-in); GitHub Dark is gone (an old
// ?theme=github-dark opens Slate).
// 0.11.0 (S24): View > Theme picks HUDdy (default), GitHub Dark or the opt-in HUDdy Slate for this session (it reloads
// both windows with ?theme=...); nothing is saved, so the next launch starts in the theme of --url (HUDdy by default).
// 0.11.1 (S25 0.12.2): the offline local view, the retry page and the window chrome follow the session theme,
// including Slate (`ops-agent local-view --theme slate`).
// 0.12.0 (Ops Centre 0.13.7): ops-web listens on 8090 on AirHub but on 8091 on AlphaPro and AirClient (where it serves
// the AirHub mirror), so the fixed 8090 default showed "OFFLINE · last seen never" there. The URL is now: --url, else
// OPS_WEB_URL, else ~/.config/ops-centre/ops-app.json {"url": "http://127.0.0.1:<port>/"} (written by the install
// block; loopback http only), else 8090. Without --url / OPS_WEB_URL, a failed load tries the other port (8090 <-> 8091)
// once before the offline local view, and keeps the port that answered. The offline view itself is ops-agent 0.11.2's
// HUDdy card (memory in GB, no bright banner).
import AppKit
import WebKit

let opsBackground = NSColor(srgbRed: 8.0 / 255.0, green: 14.0 / 255.0, blue: 25.0 / 255.0, alpha: 1.0)
let defaultURL = "http://127.0.0.1:8090/"
let knownThemes: Set<String> = ["huddy", "github-dark", "slate"]

func themeColor(_ theme: String) -> NSColor {
    switch theme {
    case "github-dark", "slate":  // 0.12.2 (item 14): Slate is GitHub Dark
        return NSColor(srgbRed: 13.0 / 255.0, green: 17.0 / 255.0, blue: 23.0 / 255.0, alpha: 1.0)
    default:
        return opsBackground
    }
}

struct RetryTokens {
    let bg, text, muted, panel, line, accent, onAccent, title: String
}

func retryTokens(_ theme: String) -> RetryTokens {
    switch theme {
    case "github-dark", "slate":  // 0.12.2 (item 14)
        return RetryTokens(bg: "#0d1117", text: "#e6edf3", muted: "#8b949e", panel: "#161b22",
                           line: "#30363d", accent: "#4493f8", onAccent: "#0d1117", title: "#e6edf3")
    default:
        return RetryTokens(bg: "#080e19", text: "#c2cfdc", muted: "#93a8bf", panel: "#0d192c",
                           line: "#275e6d", accent: "#5ee1ff", onAccent: "#080e19", title: "#d6e4f2")
    }
}

struct Options {
    var url: URL
    var autoPort: Bool = false
    var measureOut: String?
    var snapshotOut: String?
    var agentPath: String
    var grokbot: Bool
    var windowsOut: String?
    var themeFlip: String? = nil
}

func canonTheme(_ raw: String?) -> String? {
    guard let r = raw else { return nil }
    if r == "github-dark" { return "slate" }
    return (r == "huddy" || r == "slate") ? r : nil
}

func configuredURL() -> String? {
    let path = NSHomeDirectory() + "/.config/ops-centre/ops-app.json"
    guard let data = FileManager.default.contents(atPath: path),
          let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
          let u = obj["url"] as? String else { return nil }
    let ok = u.hasPrefix("http://127.0.0.1:") || u.hasPrefix("http://localhost:")
    return ok ? u : nil
}

func parseOptions() -> Options {
    let env = ProcessInfo.processInfo.environment["OPS_WEB_URL"]
    var explicit = env != nil
    var text = env ?? configuredURL() ?? defaultURL
    var measure: String? = nil
    var snapshot: String? = nil
    var agent = NSHomeDirectory() + "/.local/bin/ops-agent"
    var grokbot = false
    var windows: String? = nil
    var flip: String? = nil
    let args = Array(CommandLine.arguments.dropFirst())
    var i = 0
    while i < args.count {
        let a = args[i]
        if a == "--url", i + 1 < args.count { text = args[i + 1]; explicit = true; i += 2; continue }
        if a.hasPrefix("--url=") { text = String(a.dropFirst(6)); explicit = true; i += 1; continue }
        if a == "--measure-out", i + 1 < args.count { measure = args[i + 1]; i += 2; continue }
        if a == "--snapshot-out", i + 1 < args.count { snapshot = args[i + 1]; i += 2; continue }
        if a == "--agent", i + 1 < args.count { agent = args[i + 1]; i += 2; continue }
        if a == "--grokbot" { grokbot = true; i += 1; continue }
        if a == "--theme-flip", i + 1 < args.count { flip = canonTheme(args[i + 1]); i += 2; continue }
        if a == "--windows-out", i + 1 < args.count { windows = args[i + 1]; i += 2; continue }
        i += 1  // ignore anything else (for example -NS* defaults or -psn_ from Launch Services)
    }
    var url = URL(string: text) ?? URL(string: defaultURL)!
    if url.scheme != "http" && url.scheme != "https" { url = URL(string: defaultURL)! }
    return Options(url: url, autoPort: !explicit, measureOut: measure, snapshotOut: snapshot, agentPath: agent,
                   grokbot: grokbot, windowsOut: windows, themeFlip: flip)
}

func htmlEscape(_ s: String) -> String {
    return s.replacingOccurrences(of: "&", with: "&amp;").replacingOccurrences(of: "<", with: "&lt;")
        .replacingOccurrences(of: ">", with: "&gt;").replacingOccurrences(of: "\"", with: "&quot;")
}

func retryPage(_ url: String, _ reason: String, _ theme: String = "huddy") -> String {
    let c = retryTokens(theme)
    return """
    <!DOCTYPE html><html lang="en" data-theme="\(theme)"><head><meta charset="utf-8"><meta name="color-scheme" content="dark">
    <title>Ops Centre</title><style>
    html,body{margin:0;height:100%;background:\(c.bg);color:\(c.text);font:14px -apple-system,"SF Pro Text",sans-serif}
    .wrap{display:flex;align-items:center;justify-content:center;height:100%}
    .panel{max-width:560px;padding:26px 30px;border:1px solid \(c.line);border-radius:14px;background:\(c.panel)}
    .k{font:12px "SF Mono",Menlo,monospace;letter-spacing:.16em;text-transform:uppercase;color:\(c.accent);margin-bottom:10px}
    h1{margin:0 0 8px;font-size:22px;color:\(c.title);font-weight:600}
    p{margin:6px 0;color:\(c.muted);line-height:1.5}
    code{font:12px "SF Mono",Menlo,monospace;color:\(c.text)}
    .tag{display:inline-block;margin-top:12px;padding:3px 9px;border-radius:6px;background:\(c.accent);color:\(c.onAccent);
    font:600 11px "SF Mono",Menlo,monospace;letter-spacing:.08em;text-transform:uppercase}
    </style></head><body><div class="wrap"><div class="panel">
    <div class="k">Operations Centre &middot; Offline</div>
    <h1>ops-web is not answering</h1>
    <p>Nothing is wrong with your Macs; this window just cannot reach <code>\(htmlEscape(url))</code>.</p>
    <p>Retrying every 5 seconds. Press Cmd+R to retry now.</p>
    <p><code>\(htmlEscape(reason))</code></p>
    <span class="tag">Read-only</span>
    </div></div></body></html>
    """
}

@MainActor
final class AppDelegate: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandler {
    var options: Options
    var theme = "huddy"  // 0.12.2: the one theme (see the header)
    var flipStage = 0
    var window: NSWindow!
    var web: WKWebView!
    var retryTimer: Timer?
    var showingRetry = false
    var measured = false
    var gbWindow: NSWindow?
    var gbWeb: WKWebView?
    var gbRetry: Timer?

    init(options: Options) {
        self.options = options
        super.init()
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        let fromURL = canonTheme(URLComponents(url: options.url, resolvingAgainstBaseURL: false)?.queryItems?
            .first { $0.name == "theme" }?.value)
        theme = fromURL ?? canonTheme(UserDefaults.standard.string(forKey: "theme")) ?? "huddy"
        UserDefaults.standard.set(theme, forKey: "theme")
        buildMenu()
        let config = WKWebViewConfiguration()
        config.websiteDataStore = WKWebsiteDataStore.nonPersistent()
        config.userContentController.add(self, name: "opsTheme")
        web = WKWebView(frame: NSRect(x: 0, y: 0, width: 1440, height: 900), configuration: config)
        web.setValue(false, forKey: "drawsBackground")
        web.underPageBackgroundColor = opsBackground
        web.navigationDelegate = self
        web.uiDelegate = self
        web.allowsBackForwardNavigationGestures = false
        web.autoresizingMask = [.width, .height]

        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1440, height: 900),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        window.title = "Ops Centre"
        window.appearance = NSAppearance(named: .darkAqua)
        window.backgroundColor = opsBackground
        window.titlebarAppearsTransparent = true
        window.isReleasedWhenClosed = false
        window.minSize = NSSize(width: 720, height: 480)
        let host = NSView(frame: window.contentRect(forFrameRect: window.frame))
        host.wantsLayer = true
        host.layer?.backgroundColor = opsBackground.cgColor
        web.frame = host.bounds
        host.addSubview(web)
        window.contentView = host
        window.center()
        window.setFrameAutosaveName("OpsCentreMainWindow")
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        applyChrome()
        load()
        if options.grokbot { openGrokBot(nil) }
    }

    // ---- S19: the Grok Bot window (its own NSWindow + WKWebView) ----
    var grokbotURL: URL {
        var c = URLComponents(url: options.url, resolvingAgainstBaseURL: false)!
        c.path = "/grokbot"
        c.queryItems = [URLQueryItem(name: "theme", value: theme)]
        return c.url!
    }

    func sameOrigin(_ u: URL?) -> Bool {
        guard let u else { return false }
        return u.scheme == options.url.scheme && u.host == options.url.host && u.port == options.url.port
    }

    @objc func openGrokBot(_ sender: Any?) {
        if let w = gbWindow {
            w.makeKeyAndOrderFront(nil)
            return
        }
        let config = WKWebViewConfiguration()
        config.websiteDataStore = WKWebsiteDataStore.nonPersistent()
        config.userContentController.add(self, name: "opsTheme")
        let gw = WKWebView(frame: NSRect(x: 0, y: 0, width: 1440, height: 900), configuration: config)
        gw.setValue(false, forKey: "drawsBackground")
        gw.underPageBackgroundColor = opsBackground
        gw.navigationDelegate = self
        gw.uiDelegate = self
        gw.allowsBackForwardNavigationGestures = false
        gw.autoresizingMask = [.width, .height]
        let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1440, height: 900),
                         styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        w.title = "Grok Bot \u{00B7} Ops Centre"
        w.appearance = NSAppearance(named: .darkAqua)
        w.backgroundColor = opsBackground
        w.titlebarAppearsTransparent = true
        w.isReleasedWhenClosed = false
        w.minSize = NSSize(width: 720, height: 480)
        let host = NSView(frame: w.contentRect(forFrameRect: w.frame))
        host.wantsLayer = true
        host.layer?.backgroundColor = opsBackground.cgColor
        gw.frame = host.bounds
        host.addSubview(gw)
        w.contentView = host
        w.center()
        w.setFrameAutosaveName("OpsCentreGrokBotWindow")
        NotificationCenter.default.addObserver(forName: NSWindow.willCloseNotification, object: w, queue: .main) {
            [weak self] _ in MainActor.assumeIsolated { self?.closedGrokBot() }
        }
        gbWindow = w
        gbWeb = gw
        applyChrome()
        w.makeKeyAndOrderFront(nil)
        gw.load(URLRequest(url: grokbotURL, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 5))
    }

    func closedGrokBot() {
        gbRetry?.invalidate()
        gbRetry = nil
        gbWeb?.navigationDelegate = nil
        gbWeb?.uiDelegate = nil
        gbWindow = nil
        gbWeb = nil
    }

    // A target=_blank link (the page's "Grok Bot window" entry) asks for a new web view: open the native window.
    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                 for navigationAction: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let u = navigationAction.request.url, sameOrigin(u), u.path == "/grokbot" { openGrokBot(nil) }
        return nil
    }

    func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction,
                 decisionHandler: @escaping @MainActor (WKNavigationActionPolicy) -> Void) {
        let u = navigationAction.request.url
        if webView === web, navigationAction.navigationType == .linkActivated, sameOrigin(u), u?.path == "/grokbot" {
            openGrokBot(nil)
            decisionHandler(.cancel)
            return
        }
        if webView === gbWeb, let u, u.scheme == "http" || u.scheme == "https", !sameOrigin(u) {
            decisionHandler(.cancel)  // the Grok Bot window stays on ops-web; Page links open via ops-web's `open`
            return
        }
        decisionHandler(.allow)
    }

    // The drop box's "press Enter to choose" file input.
    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping @MainActor ([URL]?) -> Void) {
        let panel = NSOpenPanel()
        panel.canChooseFiles = true
        panel.canChooseDirectories = false
        panel.allowsMultipleSelection = false
        panel.begin { r in MainActor.assumeIsolated { completionHandler(r == .OK ? panel.urls : nil) } }
    }

    func gbFailed(_ error: Error) {
        gbWeb?.loadHTMLString(retryPage(grokbotURL.absoluteString, error.localizedDescription, currentTheme), baseURL: nil)
        gbRetry?.invalidate()
        gbRetry = Timer.scheduledTimer(withTimeInterval: 5.0, repeats: false) { [weak self] _ in
            MainActor.assumeIsolated {
                guard let self, let gw = self.gbWeb else { return }
                gw.load(URLRequest(url: self.grokbotURL, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 5))
            }
        }
    }

    func writeWindows(_ out: String) {
        let list = NSApp.windows.filter { $0.isVisible }.map { w -> [String: Any] in
            ["title": w.title, "number": w.windowNumber, "width": Int(w.frame.width), "height": Int(w.frame.height),
             "web_view": (w.contentView?.subviews.first is WKWebView)]
        }
        let doc: [String: Any] = ["pid": Int(ProcessInfo.processInfo.processIdentifier), "windows": list]
        if let data = try? JSONSerialization.data(withJSONObject: doc, options: [.sortedKeys]),
           let line = String(data: data, encoding: .utf8) {
            try? (line + "\n").write(toFile: out, atomically: true, encoding: .utf8)
        }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { return true }

    func buildMenu() {
        let main = NSMenu()
        let appItem = NSMenuItem()
        main.addItem(appItem)
        let appMenu = NSMenu(title: "Ops Centre")
        appMenu.addItem(withTitle: "About Ops Centre",
                        action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: "")
        appMenu.addItem(NSMenuItem.separator())
        appMenu.addItem(withTitle: "Hide Ops Centre", action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
        appMenu.addItem(withTitle: "Quit Ops Centre", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = appMenu

        let editItem = NSMenuItem()
        main.addItem(editItem)
        let editMenu = NSMenu(title: "Edit")
        editMenu.addItem(withTitle: "Copy", action: #selector(NSText.copy(_:)), keyEquivalent: "c")
        editMenu.addItem(withTitle: "Select All", action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")
        editItem.submenu = editMenu

        let viewItem = NSMenuItem()
        main.addItem(viewItem)
        let viewMenu = NSMenu(title: "View")
        let reload = NSMenuItem(title: "Reload", action: #selector(reloadPage(_:)), keyEquivalent: "r")
        reload.target = self
        viewMenu.addItem(reload)
        viewMenu.addItem(NSMenuItem.separator())
        let themeItem = NSMenuItem(title: "Theme", action: nil, keyEquivalent: "")
        let themeMenu = NSMenu(title: "Theme")
        for (tid, label) in [("huddy", "HUDdy (default)"), ("slate", "Slate (opt-in)")] {
            let it = NSMenuItem(title: label, action: #selector(pickTheme(_:)), keyEquivalent: "")
            it.representedObject = tid
            it.target = self
            themeMenu.addItem(it)
        }
        themeItem.submenu = themeMenu
        viewMenu.addItem(themeItem)
        viewItem.submenu = viewMenu

        let winItem = NSMenuItem()
        main.addItem(winItem)
        let winMenu = NSMenu(title: "Window")
        winMenu.addItem(withTitle: "Minimize", action: #selector(NSWindow.performMiniaturize(_:)), keyEquivalent: "m")
        winMenu.addItem(withTitle: "Close", action: #selector(NSWindow.performClose(_:)), keyEquivalent: "w")
        winMenu.addItem(NSMenuItem.separator())
        let gb = NSMenuItem(title: "Grok Bot", action: #selector(openGrokBot(_:)), keyEquivalent: "g")
        gb.keyEquivalentModifierMask = [.command, .shift]
        gb.target = self
        winMenu.addItem(gb)
        winItem.submenu = winMenu
        NSApp.windowsMenu = winMenu
        NSApp.mainMenu = main
    }

    func load() {
        retryTimer?.invalidate()
        retryTimer = nil
        showingRetry = false
        web.load(URLRequest(url: pageURL, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 5))
    }

    @objc func reloadPage(_ sender: Any?) { load() }

    // ---- S24: View > Theme (session only) ----
    var currentTheme: String { return theme }  // 0.12.2: the one theme, not the launch URL's

    /// The page address with the current theme (always explicit, so the page saves this one).
    var pageURL: URL {
        var c = URLComponents(url: options.url, resolvingAgainstBaseURL: false)!
        c.queryItems = (c.queryItems ?? []).filter { $0.name != "theme" } + [URLQueryItem(name: "theme", value: theme)]
        return c.url ?? options.url
    }

    func chooseTheme(_ t: String, from source: WKWebView?) {
        theme = t
        UserDefaults.standard.set(t, forKey: "theme")
        applyChrome()
        for wv in [web, gbWeb] {
            guard let w = wv, w !== source else { continue }
            w.evaluateJavaScript("window.opsSetTheme ? window.opsSetTheme('\(t)') === true : false") { [weak self] r, _ in
                guard let self = self, (r as? Bool) != true else { return }
                if w === self.web { self.load() } else { w.load(URLRequest(url: self.grokbotURL)) }
            }
        }
    }

    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) {
        let o = message.frameInfo.securityOrigin
        let want = options.url.port ?? (options.url.scheme == "https" ? 443 : 80)
        guard message.name == "opsTheme", o.host == options.url.host, o.port == want,
              let t = canonTheme(message.body as? String) else { return }
        if t != theme { chooseTheme(t, from: message.webView) }
    }

    func applyChrome() {
        let color = themeColor(currentTheme)
        window?.backgroundColor = color
        window?.contentView?.layer?.backgroundColor = color.cgColor
        web?.underPageBackgroundColor = color
        gbWindow?.backgroundColor = color
        gbWindow?.contentView?.layer?.backgroundColor = color.cgColor
        gbWeb?.underPageBackgroundColor = color
    }

    @objc func pickTheme(_ sender: NSMenuItem) {
        guard let tid = canonTheme(sender.representedObject as? String) else { return }
        chooseTheme(tid, from: nil)  // 0.12.2: into both pages; a page that cannot take it reloads
    }

    @objc func validateMenuItem(_ item: NSMenuItem) -> Bool {
        if item.action == #selector(pickTheme(_:)) {
            item.state = (item.representedObject as? String) == currentTheme ? .on : .off
        }
        return true
    }

    var triedOtherPort = false

    // 0.12.0: 8090 (AirHub) <-> 8091 (AlphaPro, AirClient) once per failed load, when the URL was not given explicitly
    func tryOtherPort() -> Bool {
        guard options.autoPort, !triedOtherPort,
              var c = URLComponents(url: options.url, resolvingAgainstBaseURL: false),
              c.host == "127.0.0.1" || c.host == "localhost" else { return false }
        let port = c.port ?? 80
        guard port == 8090 || port == 8091 else { return false }
        c.port = port == 8090 ? 8091 : 8090
        guard let u = c.url else { return false }
        triedOtherPort = true
        options.url = u
        web.load(URLRequest(url: u, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 5))
        return true
    }

    func showRetry(_ error: Error) {
        if showingRetry { return }
        if tryOtherPort() { return }
        showingRetry = true
        let theme = currentTheme
        let fallback = retryPage(options.url.absoluteString, error.localizedDescription, theme)
        let agent = options.agentPath
        let seen = UserDefaults.standard.string(forKey: "lastSeen") ?? ""
        if FileManager.default.isExecutableFile(atPath: agent) {
            let proc = Process()
            proc.executableURL = URL(fileURLWithPath: agent)
            proc.arguments = ["local-view", "--html"] + (seen.isEmpty ? [] : ["--last-seen", seen])
                + (theme == "huddy" ? [] : ["--theme", theme])
            proc.environment = ["PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": NSHomeDirectory(), "LANG": "C.UTF-8"]
            let pipe = Pipe()
            proc.standardOutput = pipe
            proc.standardError = FileHandle.nullDevice
            proc.standardInput = FileHandle.nullDevice
            proc.terminationHandler = { p in
                let data = pipe.fileHandleForReading.readDataToEndOfFile()
                let html = String(data: data, encoding: .utf8) ?? ""
                let ok = p.terminationStatus == 0 && html.contains("OFFLINE")
                DispatchQueue.main.async { [weak self] in
                    guard let self, self.showingRetry else { return }
                    self.web.loadHTMLString(ok ? html : fallback, baseURL: nil)
                }
            }
            if (try? proc.run()) == nil { web.loadHTMLString(fallback, baseURL: nil) }
        } else {
            web.loadHTMLString(fallback, baseURL: nil)
        }
        retryTimer?.invalidate()
        retryTimer = Timer.scheduledTimer(timeInterval: 5.0, target: self, selector: #selector(retryTick(_:)),
                                          userInfo: nil, repeats: false)
    }

    @objc func retryTick(_ timer: Timer) { triedOtherPort = false; load() }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        if webView === gbWeb { gbFailed(error) } else { showRetry(error) }
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        if webView === gbWeb { gbFailed(error) } else { showRetry(error) }
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        if webView === gbWeb {
            if options.grokbot && (options.measureOut != nil || options.snapshotOut != nil || options.windowsOut != nil)
                && !measured {
                measured = true
                perform(#selector(measureNow(_:)), with: "page", afterDelay: 2.0)
            }
            return
        }
        if options.grokbot && !showingRetry { return }  // the Grok Bot window is the one measured
        if !showingRetry {
            let fmt = ISO8601DateFormatter()
            UserDefaults.standard.set(fmt.string(from: Date()), forKey: "lastSeen")
        }
        if let f = options.themeFlip, !showingRetry, flipStage < 2 {  // 0.12.2: verification only
            if flipStage == 0 {
                flipStage = 1
                webView.evaluateJavaScript("(function(){var a=document.querySelector('[data-theme-set=\"\(f)\"]');"
                    + "if(a){a.click();}return !!a;})()") { _, _ in }
                DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) { [weak self] in
                    self?.flipStage = 2
                    self?.web.evaluateJavaScript("(function(){var c=document.querySelector('.card[data-host]');"
                        + "if(c){c.click();}return !!c;})()") { _, _ in }
                }
            }
            return
        }
        if (options.measureOut != nil || options.snapshotOut != nil || options.windowsOut != nil) && !measured {
            measured = true
            perform(#selector(measureNow(_:)), with: showingRetry ? "retry" : "page", afterDelay: 2.0)
        }
    }

    @objc func measureNow(_ what: Any?) {
        if let path = options.measureOut, (what as? String) == "page" { measure(path) }
        if let path = options.snapshotOut { snapshot(path) }
        if let path = options.windowsOut { writeWindows(path) }
    }

    var target: WKWebView { return (options.grokbot ? gbWeb : nil) ?? web }

    func snapshot(_ out: String) {
        target.takeSnapshot(with: nil) { image, _ in
            guard let image, let tiff = image.tiffRepresentation, let rep = NSBitmapImageRep(data: tiff),
                  let png = rep.representation(using: .png, properties: [:]) else { return }
            try? png.write(to: URL(fileURLWithPath: out))
        }
    }

    func measure(_ out: String) {
        let js = """
        (function(){var p=function(n){var e=performance.getEntriesByName(n)[0];return e?Math.round(e.startTime):null;};
        var nav=performance.getEntriesByType('navigation')[0]||{};
        return JSON.stringify({fcp_ms:p('first-contentful-paint'),fp_ms:p('first-paint'),
        response_end_ms:nav.responseEnd?Math.round(nav.responseEnd):null,
        dcl_ms:nav.domContentLoadedEventEnd?Math.round(nav.domContentLoadedEventEnd):null,
        load_ms:nav.loadEventEnd?Math.round(nav.loadEventEnd):null,
        cards:document.querySelectorAll('article.card').length,grokbot_rows:document.querySelectorAll('tr.grow').length,
        theme:document.documentElement.getAttribute('data-theme'),app_theme:'\(theme)',
        saved_theme:(function(){try{return localStorage.getItem('ops-web-theme');}catch(e){return null;}})(),
        current_switch:(document.querySelector('[data-theme-set][aria-current]')||{getAttribute:function(){return null;}}).getAttribute('data-theme-set'),
        title:document.title,url:location.href});})()
        """
        target.evaluateJavaScript(js) { result, error in
            let line = (result as? String) ?? "{\"error\":\"\(error.map { String(describing: $0) } ?? "no result")\"}"
            try? (line + "\n").write(toFile: out, atomically: true, encoding: .utf8)
        }
    }
}

MainActor.assumeIsolated {
    let app = NSApplication.shared
    app.setActivationPolicy(.regular)
    let delegate = AppDelegate(options: parseOptions())
    app.delegate = delegate
    withExtendedLifetime(delegate) { app.run() }
}
