# Visual evidence, Ops Centre 0.13.9

Made on BotMachine with ops-web 0.13.9 (dev venv of the release tree) serving the `review` fixture (David's state: five
Macs, Thunderbolt addresses `tb.host-*.example.test`, "TB to …" path labels) on free loopback ports (checked with lsof
first; `port-check.txt` in each folder). Headless Chromium (chrome-headless-shell 1248) at device scale 1. Computer actions
"on" uses a scratch actions fleet (files only). Nothing touched any other Mac.

| Folder | What |
| --- | --- |
| `web/shots/` | `web-actions-{off,on}-{huddy,slate}-{1024x768,1280x800,1440x900,1680x1050,1920x1080}.png`: the window as it opens; `-full.png`: the whole page |
| `web/clips/` | `cards-…`, `actions-…`, `alerts-…`: the 5-column (3 at 1024) cards, the Computer actions panel and the alerts feed at each size |
| `web/summary-actions-{off,on}.txt`, `web/analysis-*.json` | the per-capture checks (below) |
| `geo/` | the scroll sweep (`geo139.mjs`): every 10 px from top to bottom, each theme and size, actions off and on |
| `app/` | the real Ops.app 0.12.0 window (1440x900 web view) online against ops-web 0.13.9, HUDdy and Slate, actions off and on; `compare-headless.txt` (against the headless 1440x900 captures) and `compare-0.13.8-app.txt` (against the 0.13.8 release's Ops.app windows) |
| `control/` | the same captures and sweep with 0.13.8's `ops.css` served instead (`ops-0.13.8.css`), to show the checks catch both faults |
| `states/review/` | the fixture |
| `tools/` | `cap139.mjs`, `geo139.mjs`, `cmpapp139.mjs` and the runners (`runcap139.zsh`, `rungeo139.zsh`, `runctl139.zsh`, `capapp139.zsh`, `cmp139.zsh`) |

Checks on every capture (`summary-*.txt`): card content under the Computer actions panel (rect overlap and
`elementFromPoint` hit-test on every visible card leaf), host and path labels (`.ip-val`, `.peers`: cut by any amount,
ellipsis style, "…", lines, line breaks between two letters or digits, inside the card), words split across lines,
pure-white (`#ffffff`) elements, contrast below 4.5:1, clipped text, horizontal scroll, page errors, and the 0.13.8 checks
(Computer actions buttons crossing the bottom edge, the key alert row, role names).
