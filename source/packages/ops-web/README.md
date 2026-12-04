# ops-web 0.13.10

The read-only Ops Centre fleet page (Spec 2.1 stage S8). One HTML page in the infographic's layout, built from the
`ops-collector` 0.12.1 cache:

- five machine cards (AirHub, AlphaPro, AirClient, BotMachine, MediaServer observe-only) with model, health badge,
  LAN / Thunderbolt (or Ethernet) addresses from the host map, CPU / RAM / swap / temp bars, uptime, role chips (class
  glyph, health dot, lock on pinned roles), drives (Work, Models on AirHub), link-path badges (`VIA TB`,
  `VIA WI-FI`, `ETHERNET`) and onboarded app versions;
- the real cabling: AlphaPro to AirHub and AlphaPro to AirClient over Thunderbolt Bridge, no direct AirHub to
  AirClient link; BotMachine and MediaServer on Ethernet;
- live system status, alerts feed (All / Red / Warn filter links, red alerts marked in red), oversight (last check in
  ET, `n of 5 online`), and read-only Library, Backups, Minecraft (player count only) and Dirlume tiles;
- the planned computer-actions panel and relocation pipeline appear as idle, non-interactive placeholders (S13-S15);
- a calm **Collector offline / stale** banner with the last-known time in ET when the cache is missing, unreadable or
  old, and a "not answering" strip if ops-web itself stops while the page is open.

## Safety

- `GET` and `HEAD` only. Every other verb (POST, PUT, DELETE, PATCH, OPTIONS, TRACE, ...) gets `405` with
  `Allow: GET, HEAD`. No forms, buttons or drop targets; CSP `form-action 'none'`.
- Binds to `127.0.0.1:8090` by default and refuses any non-loopback address.
- Never writes to the collector's state folder. Everything shown (and `/api/state`) passes through the `ops_core`
  scrubber, inputs first, so no API key, private key block, `?key=` URL, token or password reaches HTML or JSON.

## Look

HUDdy Soft Contrast by default, GitHub Dark as the second theme (toggle in the header, remembered in the browser).
`/static/ops.css` starts with `huddy_theme.export.css_all()` from `huddy-theme` 0.2.0, byte for byte; the layout uses
only those variables (no colour literals, no `#ffffff`), and the selected toggle / filter uses dark text on the accent.

## Use

    ops-web                       # serve on http://127.0.0.1:8090/ (Ctrl-C stops)
    ops-web --port 8091 --state-dir ~/Library/Application\ Support/ops-centre --hostmap ~/.config/ops-centre/hostmap.json
    ops-web selftest              # ephemeral loopback port: GET/HEAD 200, mutating verbs 405
    ops-web render --theme github-dark > page.html
    ops-web plist                 # LaunchAgent text for net.secondbrain.ops-web (printed, not installed)

Routes: `/`, `/partial` (refresh fragment, ETag / 304, polled every 10 s), `/api/state`, `/healthz`, `/static/*`.

Budgets (Spec 2.1 section 12): first paint under 1 s locally, under 30 KB per refresh.
