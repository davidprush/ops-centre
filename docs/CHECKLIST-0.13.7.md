# Ops Centre 0.13.7: David's test checklist

All times are ET. You run every step yourself; Grok Bot ran nothing on AirHub, AlphaPro, AirClient or MediaServer. Swap is
reported only. ops-tui is paused: nothing in this release installs or changes it. **Order: AirHub first, then AlphaPro, then
AirClient.** Paste `paste-blocks/wrapper-ops-0.13.7.zsh` and type `APPROVE OPS 0.13.7 <first 8 of the zip sha>`.

## 1. AirHub
- [ ] Quit Ops.app (Cmd+Q). Paste the wrapper and approve. The pre-check prints once, and no path shows `T//`.
- [ ] The plan installs `ops_agent-0.11.2`, `ops_collector-0.13.6` and `ops_web-0.13.7`; Ops.app 0.12.0.
- [ ] Last line: `ops-0.13.7: PASS on airhub (ops-agent 0.11.2, ops-web 0.13.7 on 127.0.0.1:8090, page data live, Ops.app 0.12.0; ...)`.
- [ ] Web page / Ops.app at about 1024 px: no name breaks inside a word (BotMachine, MediaServer, Open btop).
- [ ] The Work and Models SSD rows say mounted (not absent).
- [ ] BotMachine shows amber "Key not installed" and "SSHush › Install on host" (not a red KEY REFUSED).
- [ ] MediaServer is grey (Observe), never red. Alerts from another day show their date. The header says "Online now".
- [ ] The Dirlume tile shows a one-line reason instead of dashes. Computer actions: `fake-*` names carry "dry-run", no floating
      "Preview plan", no stray "·". Models: the heading matches the others and the BotMachine column is not clipped.
- [ ] Research: LM Studio shows "up", a dash or "not used", and the card says Ollama is the default.

## 2. AlphaPro
- [ ] Paste and approve. PASS on 8091, no Ops Web.app.
- [ ] Open Ops.app: it shows the live page (it reads 8091 from `~/.config/ops-centre/ops-app.json`), not "OFFLINE · last seen
      never". With ops-web stopped, the offline view is the HUDdy card with Memory as e.g. `17.2 / 24 GB`.

## 3. AirClient
- [ ] Paste and approve (one phrase). Ops Web.app is kept and macOS does not ask again. PASS on 8091.
- [ ] If macOS asks for Local Network and you click Allow late, the block says "re-checking after Allow" and PASSes instead of
      stopping.
- [ ] With the Thunderbolt cables connected, AirClient's mirror goes VIA THUNDERBOLT (through AlphaPro's bridge); only with the
      cables out does it show VIA WI-FI.

## 4. Undo (optional)
- [ ] `export OPS_UNDO=1`, then paste and type `APPROVE OPS 0.13.7 UNDO`. You are back on exact 0.13.6:
      `ops-0.13.7: UNDO PASS (back to ops-agent 0.11.1 and Ops.app 0.11.3 on <mac>)`.
