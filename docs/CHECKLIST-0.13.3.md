# Ops Centre 0.13.3: David's test checklist (new items only)

All times ET. Every step is yours to run; nothing here was run on AirHub, AlphaPro or AirClient by Grok Bot. Swap is reported
only. **Order: AirClient first (the Mac that failed), then AlphaPro, then AirHub.**

## 1. AirClient (the failing Mac)
- [ ] Quit Ops.app (Cmd+Q). Paste the wrapper (`paste-blocks/wrapper-ops-0.13.3.zsh`), type `APPROVE OPS 0.13.3 <first 8 of the zip sha>`.
- [ ] The plan has the line `only if macOS Local Network blocks the background ops-web ...`.
- [ ] If it is blocked you see `step: Local Network`, the identity lines, `Ops Web.app 0.13.3: in ~/Applications`, then
      `System Settings: Privacy & Security > Local Network > Ops Web: switch it on`. **Click Allow** when macOS asks
      (`Ops Web would like to find and connect to devices on your local network`), or switch Ops Web on there.
- [ ] Last line `ops-0.13.3: PASS on airclient (...)`, and `http://127.0.0.1:8091/` shows the fleet.
- [ ] System Settings > Privacy & Security > Local Network lists **Ops Web**.
- [ ] If it STOPs after 90 s: switch Ops Web on (or send me the whole output; the identity lines tell me what macOS sees), then
      paste the wrapper again (no new approval when Ops Web.app is already in place).
- [ ] While blocked, the page banner says `Local Network is off for ops-web` and names the setting.

## 2. AlphaPro and AirHub
- [ ] Paste the wrapper, approve. AlphaPro: the PASS line as in 0.13.2, no `step: Local Network`, no Ops Web.app, `mirror path:` as before.
- [ ] AirHub: the same as 0.13.2 (no Local Network step, no helper app).

## 3. Undo (optional, any Mac)
- [ ] `OPS_UNDO=1`, type `APPROVE OPS 0.13.3 UNDO`: back to 0.13.2. AirClient: `Ops Web.app: removed from ~/Applications`.
