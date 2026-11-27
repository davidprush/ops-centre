# Ops.app 0.1.0

A thin native macOS window (AppKit + WKWebView) around `ops-web`. Built on BotMachine with `swiftc` from the Xcode
toolchain and ad-hoc signed (`codesign --force --deep --sign -`), per Decision 18.

- Window title `Ops Centre`; dark `#080e19` window and web view background from the first frame (the web view does not
  draw a white background), dark title bar.
- Opens `http://127.0.0.1:8090/` by default; `--url <url>` or `OPS_WEB_URL` override it (http / https only).
- If ops-web is not answering, shows a dark HUDdy retry page and retries every 5 s. Cmd+R reloads, Cmd+Q quits.
- Remembers the window frame (`OpsCentreMainWindow`). Uses a non-persistent web data store (no caches written).
- `--measure-out <file>` writes one JSON line of WebKit paint / load timings after the first load and `--snapshot-out <png>` saves the web view's own rendering (verification only).
- Budget: under 150 MB RSS per window.

Build: `zsh build-app.zsh <out dir>` (on BotMachine).
