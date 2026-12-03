# Visual evidence: Ops Centre 0.13.7

Captured on BotMachine on 3 Dec 2026 with ops-web 0.13.7 serving made-up state folders (`states/`) on loopback
ports that were checked free first. The browser was chrome-headless-shell (Playwright) at device scale 1. No other
Mac was contacted. ops-tui is paused for 0.13.7 (David, 3 Dec 1:00 PM ET), so there are no TUI captures.

| Folder | What it holds |
|---|---|
| `web/shots/` | Every page (fleet, grokbot, models-plan) for states review, full and empty, HUDdy and Slate, at 1024x768, 1280x800 and 1440x900: 84 PNGs |
| `web/tiles/` | Every tile (Drives, SSD, Computer actions, Models, Library, Backups, Minecraft, Dirlume, Research and the others the finder sees), per state, theme and width: 162 PNGs |
| `web/actions/` | Computer actions with a scratch actions fleet (fake-* hosts): at rest, then with a machine selected and each action picked, HUDdy and Slate at the three widths, plus `actions-checks.txt` |
| `web/summary-*.txt`, `web/analysis-*.json` | Per-capture automated checks (see below) |
| `app/opsapp-*.png` | The real Ops.app 0.12.0 bundle (built here, not installed) on BotMachine's console: online HUDdy, online Slate, offline (local view) at 1440x900 |
| `app/localview-*` | The Ops.app offline local view HTML, rendered at the three widths in both themes, plus `localview-checks.txt` |
| `control/` | The same review capture with 0.13.6's `ops.css`: shows the checks catch what David saw (mid-word breaks, two heading styles) |
| `states/` | The made-up state folders the captures used |
| `tools/` | The capture and check scripts (mkstate137.py, cap137.mjs, capact137.mjs, capctl137.*, capapp137.zsh, caplv137.mjs, pixscan137.mjs, runweb137.zsh, runact137.zsh) |

Checks recorded for every capture: HTTP status, mid-word breaks (a word split across two lines), pure `#ffffff`
text or backgrounds, distinct H2 font sets, contrast below 4.5:1 and 3:1, horizontal scroll, text clipped or off the
right edge, inconsistent card spacing, misaligned card edges, and page errors.

See `REVIEW.md` for the findings.
