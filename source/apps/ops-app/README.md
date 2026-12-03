# Ops.app 0.12.0

A thin native macOS window (AppKit + WKWebView) around `ops-web`. Built on BotMachine with `swiftc` from the Xcode
toolchain and ad-hoc signed (`codesign --force --deep --sign -`), per Decision 18.

- Window title `Ops Centre`; dark `#080e19` window and web view background from the first frame (the web view does not
  draw a white background), dark title bar.
- Opens `http://127.0.0.1:8090/` by default; `--url <url>` or `OPS_WEB_URL` override it (http / https only).
- If ops-web is not answering, shows a dark HUDdy retry page and retries every 5 s. Cmd+R reloads, Cmd+Q quits.
- Remembers the window frame (`OpsCentreMainWindow`). Uses a non-persistent web data store (no caches written).
- `--measure-out <file>` writes one JSON line of WebKit paint / load timings after the first load and `--snapshot-out <png>` saves the web view's own rendering (verification only).
- Budget: under 150 MB RSS per window.

- 0.11.0 (S24): **View > Theme** (HUDdy (default) / GitHub Dark / HUDdy Slate (opt-in)) for this session only; it
  reloads both windows with `?theme=`. With no theme picked the app looks exactly as 0.10.0.
- 0.11.1 (S25 0.12.2): when ops-web is not answering, the retry page, the window chrome and the offline local view
  follow the session theme, including HUDdy Slate (`ops-agent local-view --theme slate`, ops-agent 0.10.3). HUDdy
  stays the default.
- 0.12.0 (Ops Centre 0.13.7): finds ops-web on this Mac's own port (`~/.config/ops-centre/ops-app.json` from the install block, else 8090 then 8091), so AlphaPro and AirClient (ops-web on 8091, the AirHub mirror) no longer show the offline view; the offline view is ops-agent 0.11.2's HUDdy card.
- 0.11.3 (S29 0.13.2): the approved icon (AppIcon.icns for macOS 14+, Assets.car for the macOS 26 Light/Dark/Tinted/Clear looks), CFBundleIconFile and CFBundleIconName = AppIcon; sealed by the ad-hoc signature; no behaviour change.
- 0.11.2 (S26 0.12.3): the copyright string names the holder (`Copyright (c) 2026 David P. Rush`); no behaviour change.

Build: `zsh build-app.zsh <out dir>` (on BotMachine).
