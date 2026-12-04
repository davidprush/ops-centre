# Visual evidence, ops-web 0.13.10

Captured on BotMachine with ops-web 0.13.10 (dev venv of the release tree) on free loopback ports (port checks in each
folder), "review" fixture, Computer actions off and on (a scratch make_fleet, files only). Headless chrome-headless-shell
(Playwright) for the browser views; the real Ops.app 0.12.0 (a copy of the release's app, not installed) for the window.

- `web/`: `cap1310.mjs`, HUDdy and Slate at 1024x768, 1280x800, 1440x900, 1680x1050 and 1920x1080, actions off and on: window and
  full-page shots of the fleet page, every tile and view (`clips/`), the models plan and Grok Bot pages at 1440x900 and 1280x800;
  `summary-actions-*.txt` (one line per view), `analysis-actions-*.json`.
- `geo/`: `geo1310.mjs`, the same 20 views swept over the whole scroll range in 10 px steps: card content under the panel
  (rect overlap plus hit-test) and the Computer actions buttons against the window edge, at rest and at every step.
- `app/`: the real Ops.app window (1440x900) online, HUDdy and Slate, actions off and on; `compare-*.txt` against the
  headless capture and against the 0.13.9 release's Ops.app windows.
- `appgeo/`: the same Ops.app windows with their WKWebView geometry (window height, card bottom, panel top and height, pinned
  or not, button rows), read through Ops.app's own `--measure-out` (`appprobe.py`, a loopback proxy that adds one read-only
  script to the page; evidence only, not shipped).
- `control/`: the same captures and sweep with 0.13.9's stylesheet (`git show v0.13.9:.../ops.css`), the fault this release fixes.
- `states/review/`: the fixture. `tools/`: every script used.
- REVIEW.md: the findings.
