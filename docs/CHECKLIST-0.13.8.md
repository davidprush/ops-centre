# Ops Centre 0.13.8: David's test checklist

All times are ET. You run every step yourself; Grok Bot ran nothing on AirHub, AlphaPro, AirClient or MediaServer. Swap is
reported only. ops-tui is paused: nothing in this release installs or changes it. **Order: AirHub first, then AlphaPro, then
AirClient.** Paste `paste-blocks/wrapper-ops-0.13.8.zsh` and type `APPROVE OPS 0.13.8 <first 8 of the zip sha>`.
Only ops-web moves (0.13.7 to 0.13.8); ops-agent 0.11.2, ops-collector 0.13.6 and Ops.app 0.12.0 stay as they are.

## 1. AirHub
- [ ] Quit Ops.app (Cmd+Q). Paste the wrapper and approve. The pre-check prints once, and no path shows `T//`.
- [ ] The plan installs only `ops_web-0.13.8` (Ops.app 0.12.0 is copied in again, the same build).
- [ ] Last line: `ops-0.13.8: PASS on airhub (ops-agent 0.11.2, ops-web 0.13.8 on 127.0.0.1:8090, page data live, Ops.app 0.12.0; ...)`.
- [ ] Web page / Ops.app at about 1024 px: no name breaks inside a word (BotMachine, MediaServer, Open btop).
- [ ] The Work and Models SSD rows say mounted (not absent).
- [ ] BotMachine shows amber "Key not installed" and "SSHush › Install on host", and the alerts feed row "ops-read key not
      installed there (SSHush › Install on host)" is amber too, tagged **Warn** (not a red **Red** tag). The Warn filter counts it.
- [ ] Ops.app at its normal 1440x900 window, HUDdy and Slate: the Computer actions buttons are never cut by the bottom of the
      window. While its own place is below the edge, the compact Computer actions bar sits whole at the bottom of the window
      (a soft shadow above it); scroll down and it settles in its place under the cards.
- [ ] Five cards across: the role "Second Brain Wikipedia library" is shown in full (it wraps onto a second line at a space),
      with no "…".
- [ ] MediaServer is grey (Observe), never red. Alerts from another day show their date. The header says "Online now".
- [ ] Research: LM Studio shows "up", a dash or "not used", and the card says Ollama is the default.

## 2. AlphaPro
- [ ] Paste and approve. PASS on 8091, no Ops Web.app. Ops.app still opens the live page (8091 from `ops-app.json`).
- [ ] The same three checks as on AirHub: amber Warn key row, whole Computer actions buttons, full role name.

## 3. AirClient
- [ ] Paste and approve (one phrase). Ops Web.app is kept and macOS does not ask again. PASS on 8091.
- [ ] The mirror still goes VIA THUNDERBOLT with the cables connected.

## 4. Undo (optional)
- [ ] `export OPS_UNDO=1`, then paste and type `APPROVE OPS 0.13.8 UNDO`. You are back on exact 0.13.7:
      `ops-0.13.8: UNDO PASS (back to ops-agent 0.11.2 and Ops.app 0.12.0 on <mac>)`, and ops-web 0.13.7 answers again.
