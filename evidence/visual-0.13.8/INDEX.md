# Visual evidence: Ops Centre 0.13.8

Captured on BotMachine on 3 Dec 2026 with ops-web 0.13.8 (the release tree's dev venv) serving the made-up `review` state
(David's state as data, including the key-not-installed alert stored **red** by an older collector) on loopback ports that
were checked free first. The browser was chrome-headless-shell (Playwright) at device scale 1. The real Ops.app 0.12.0
bundle (a copy of the one in the zip, not installed) was launched on BotMachine's console. No other Mac was contacted.
ops-tui is paused, so there are no TUI captures.

| Folder | What it holds |
|---|---|
| `web/shots/` | The fleet page, HUDdy and Slate, at 1440x900, 1280x800 and 1024x768 (plus 1680x1050 and 1920x1080, where the cards sit beside the side panel), Computer actions off and on (scratch `make_fleet`, files only): the window as it opens and the whole page (`-full`) |
| `web/clips/` | The alerts feed (`alerts-*`), the cards (`cards-*`) and Computer actions (`actions-*`) for each of those |
| `web/summary-*.txt`, `web/analysis-*.json` | Per-capture checks (see below) |
| `geo/` | Fix 2's geometry sweep with 0.13.8 (every 10 px of scroll, top to bottom; HUDdy and Slate at 1024 / 1280 / 1440; actions off and on) |
| `geo-control-first-try/` | The same sweep with the first try (only the button row sticky): it finds the cut |
| `app/` | The real Ops.app window (1440x900) online in HUDdy and Slate, actions off and on; `compare-headless.txt` compares each with the headless capture of the same page and size |
| `control/` | The same captures with 0.13.7's `ops.css` served in its place: the role name is cut with an ellipsis at five columns |
| `states/` | The `review` state folder the captures used |
| `tools/` | The scripts (cap138.mjs, geo138.mjs, cmpapp138.mjs, runcap138.zsh, rungeo138.zsh, runctl138.zsh, capapp138.zsh) |

Checks recorded for every capture, on the window as it opens and on the whole page: HTTP status, the key-not-installed
alert row's class and tag, mid-word breaks (a word of 4+ letters split across lines), pure `#ffffff` text, backgrounds,
borders or SVG paint, contrast below 4.5:1, horizontal scroll, clipped text, every role name (full text, cut or not,
lines), the card grid's column count, the Computer actions panel's position and box, and every Computer actions button
against the window's bottom edge (crossing it, or wholly below it). See `REVIEW.md` for the findings.
