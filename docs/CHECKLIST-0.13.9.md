# Ops Centre 0.13.9: David's test checklist

All times are ET. You run every step yourself; Grok Bot ran nothing on AirHub, AlphaPro, AirClient or MediaServer. Swap is
reported only. ops-tui is paused: nothing in this release installs or changes it. **Order: AirHub first, then AlphaPro, then
AirClient.** Paste `paste-blocks/wrapper-ops-0.13.9.zsh` and type `APPROVE OPS 0.13.9 <first 8 of the zip sha>`.
Only ops-web moves (0.13.8 to 0.13.9); ops-agent 0.11.2, ops-collector 0.13.6 and Ops.app 0.12.0 stay as they are.

## 1. AirHub
- [ ] Quit Ops.app (Cmd+Q). Paste the wrapper and approve. The pre-check prints once, and no path shows `T//`.
- [ ] The plan installs only `ops_web-0.13.9` (Ops.app 0.12.0 is copied in again, the same build).
- [ ] Last line: `ops-0.13.9: PASS on airhub (ops-agent 0.11.2, ops-web 0.13.9 on 127.0.0.1:8090, page data live, Ops.app 0.12.0; ...)`.
- [ ] Short window: make a browser window about 1024x768 with Computer actions on. The first row of cards is fully visible
      (nothing covers it); the Computer actions panel is in the page right after the cards (scroll down to it), its buttons whole.
- [ ] Ops.app at its normal 1440x900 window, HUDdy and Slate: as in 0.13.8, the compact Computer actions bar sits whole at the
      bottom of the window while its place is below the edge, and settles under the cards when you scroll down.
- [ ] Window about 1280 px wide (then 1440 and 1680), HUDdy and Slate: every card's TB address (for example
      `tb.host-a.example.test`) and the "TB to …" path label show in full, with no "…". A long one wraps onto a second line
      after a dot or at a space, never inside a word.
- [ ] Still as in 0.13.8: amber "Key not installed" with an amber **Warn** alert row; full role names in the five cards; no name
      breaks inside a word at 1024 px; Work and Models SSD rows say mounted; MediaServer grey (Observe); header "Online now".

## 2. AlphaPro
- [ ] Paste and approve. PASS on 8091, no Ops Web.app. Ops.app still opens the live page (8091 from `ops-app.json`).
- [ ] The same checks as on AirHub: short window not covered, full host and path labels, Ops.app at 1440x900 unchanged.

## 3. AirClient
- [ ] Paste and approve (one phrase). Ops Web.app is kept and macOS does not ask again. PASS on 8091.
- [ ] The mirror still goes VIA THUNDERBOLT with the cables connected, and the "TB to …" label is shown in full.

## 4. Undo (optional)
- [ ] `export OPS_UNDO=1`, then paste and type `APPROVE OPS 0.13.9 UNDO`. You are back on exact 0.13.8:
      `ops-0.13.9: UNDO PASS (back to ops-agent 0.11.2 and Ops.app 0.12.0 on <mac>)`, and ops-web 0.13.8 answers again.
