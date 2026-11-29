# Ops Centre S19 0.10.0: Grok Bot window

Stage S19 of the Ops Centre: a separate **Grok Bot window** in Ops.app (Window > Grok Bot, Shift+Cmd+G, or the
"Grok Bot window" link in the page header) served by ops-web at `/grokbot`:

1. **Status** from `grokbot-status.json` in the drop box root: weekly usage, reset time in ET, cap state, the bot
   roster, top bots, the current stage, recent Pages and the file's age. A missing file shows "unavailable" and an old
   one (3 h, or no `written_at`) shows "stale"; nothing is invented. The cap thresholds (today 44 / 45) come from the
   file or the config.
2. **Drop box**: upload to `to-bots/` (including `research/`) and download from `from-bots/` to a folder David picks.
   Files over 25 MB are refused before any copy, date-first names are refused, folders 0750 / files 0640 / downloads
   0600 (`~/Downloads` by default; the Work drive and the desktop folder are refused as download targets), and
   secrets are redacted from names and previews.
3. **Open Grok Bot** (an honest message when the app is not installed) and recent **Page links** in the default
   browser.
4. **Wake**: on by default, sends the routine webhook with the key read from the Keychain (never printed); refused at
   or above the cap; no key means no call; can be turned off in the window.

The read-only web-view test (Grok Bot's web chat inside Ops.app) was **not clean**: it lands on a sign-in page, so the
window keeps items 1-4 and says so. See `docs/GROKBOT-WINDOW-CONTRACT.md` for the status-file and drop-box contract
for Brainstorm.

Built and verified on BotMachine only: scratch drop boxes, a stub `open`, a stub webhook on a throwaway loopback port,
throwaway HOMEs for the paste blocks. No other Mac was contacted; the live Ollama, LM Studio and GrokExchange were
never touched.

| folder | what |
|---|---|
| `dist/` | wheels and sdists: ops-core 0.10.0, ops-agent 0.10.0, ops-collector 0.10.0, ops-web 0.10.0, ops-tui 0.1.9, plus huddy-theme 0.1.0 byte-identical to S8; each with a `.sha256` |
| `app/Ops.app` | ad-hoc signed macOS app 0.10.0 (arm64, macOS 14+) with the separate Grok Bot window |
| `paste-blocks/` | `PASTE-BLOCKS.md`, `CHECKLIST.md`, 29 blocks (install, launchd, hostmap, opsact, smoke, deploy, research, kill, uninstall for each Mac, `block-fleet-drill.zsh`, and the optional `block-botmachine-grokexchange.zsh`) and `test-blocks.zsh` |
| `docs/` | package READMEs and `GROKBOT-WINDOW-CONTRACT.md` |
| `source/` | sources (tests excluded from the release zip) |

Safety locks carried from 0.9.0: loopback-only ops-web bind (127.0.0.1:8090 by default; `0.0.0.0` refused with a
message naming 0.10.0); pages GET / HEAD; every Grok Bot window action is a `POST` that needs the session cookie +
`X-Ops-CSRF` token and a loopback `Host` / `Origin`; key text never shown.

See `CHANGES.md` for the S19 changes, deviations and verification, and `paste-blocks/PASTE-BLOCKS.md` for the blocks.
