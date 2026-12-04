# Visual evidence 0.13.11

Captured on BotMachine, Dec 4 2026, from the committed round-f code (ops-web 0.13.11, ops-agent 0.11.3) with the
`review1311` fixture: AirHub Work mounted-writable, Models not-mounted; AlphaPro Work check-failed, Models not-mounted;
AirClient on an agent that still sends `absent`. Each server ran on a free loopback port and only its own PIDs were stopped.

| Folder | What it holds |
|---|---|
| `web/` | The page in HUDdy and GitHub Dark at 1024x768, 1280x800, 1440x900, 1680x1050 and 1920x1080, Computer actions off and on (20 views), plus the Models plan and Grok Bot pages at 1280x800 and 1440x900 (16 views). `shots/` (72 PNG, at rest and full page), `clips/`, `summary-actions-*.txt`, `analysis-actions-*.json`. |
| `app/` | The real Ops.app 0.12.0 (work copy, not installed) at 1440x900, HUDdy and HUDdy Slate, online and with actions: PNG plus a measure file each. |
| `appgeo/` | WKWebView geometry of the same app at 1440x900 (`appprobe`). |
| `states/review1311/` | The fixture the captures used. |
| `harness/` | Harness's `summary.txt` and `results.json` for this build (run `opscentre-0.13.11-r2`). |
| `tools/` | The capture and probe scripts, the agent run script and the pytest shuffle plugin. |

Actions "on" runs start `ops-web serve --actions-fleet <scratch fleet>` on the command line, which is dry-run mode, so the
fake-* stand-ins appear there on purpose (4 per view, with the dry-run pill). With actions off, and on David's Macs where
the fleet comes from the installed live config, they are hidden. See REVIEW.md for the numbers.
