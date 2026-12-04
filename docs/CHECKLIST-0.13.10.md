# Ops Centre 0.13.10: David's test checklist

All times are ET. You run every step yourself; Grok Bot ran nothing on AirHub, AlphaPro, AirClient or MediaServer. Swap is
reported only. ops-tui is paused: nothing in this release installs or changes it. **Order: AirHub first, then AlphaPro, then
AirClient.** Paste `paste-blocks/wrapper-ops-0.13.10.zsh` and type `APPROVE OPS 0.13.10 <first 8 of the zip sha>`.
Only ops-web moves (0.13.9 to 0.13.10); ops-agent 0.11.2, ops-collector 0.13.6 and Ops.app 0.12.0 stay as they are.

## 1. AirHub
- [ ] Quit Ops.app (Cmd+Q). Paste the wrapper and approve. The pre-check prints once, and no path shows `T//`.
- [ ] The plan installs only `ops_web-0.13.10` (Ops.app 0.12.0 is copied in again, the same build).
- [ ] Last line: `ops-0.13.10: PASS on airhub (ops-agent 0.11.2, ops-web 0.13.10 on 127.0.0.1:8090, page data live, Ops.app 0.12.0; ...)`.
- [ ] Ops.app at its normal 1440x900 window, HUDdy and Slate, Computer actions on: every card is whole (drive rows, app rows,
      roles); nothing sits over them. The Computer actions panel is in the page after the cards: scroll down to it, all five
      buttons whole.
- [ ] The same window with Computer actions off: the compact Computer actions bar sits whole at the bottom of the window,
      below the cards (as in 0.13.9), and covers nothing.
- [ ] A browser window at 1280x800, 1680x1050 and 1920x1080: no card content under the panel; at 1680 and wider it is the side
      panel.
- [ ] At 1280 the TB addresses and "TB to …" labels still show in full, wrapping after a dot or at a space (as in 0.13.9).

## 2. AlphaPro
- [ ] Paste and approve. PASS on 8091, no Ops Web.app. Ops.app still opens the live page (8091 from `ops-app.json`).
- [ ] The same checks as on AirHub.

## 3. AirClient
- [ ] Paste and approve (one phrase). Ops Web.app is kept and macOS does not ask again. PASS on 8091.
- [ ] The mirror still goes VIA THUNDERBOLT with the cables connected.

## 4. Undo (optional)
- [ ] `export OPS_UNDO=1`, then paste and type `APPROVE OPS 0.13.10 UNDO`. You are back on exact 0.13.9:
      `ops-0.13.10: UNDO PASS (back to ops-agent 0.11.2 and Ops.app 0.12.0 on <mac>)`, and ops-web 0.13.9 answers again.
