# Ops Centre 0.13.1: David's test checklist (new items only)

All times ET. Every step is yours to run; nothing here was run on AirHub, AlphaPro or AirClient by Grok Bot. Swap is only
reported by the install block; it never stops on it. Order: AirHub, then AlphaPro, then AirClient (the other two read AirHub).

## 1. Install / update (any Mac)
- [ ] Quit Ops.app (Cmd+Q). Paste the wrapper (`paste-blocks/wrapper-ops-0.13.1.zsh`). On the approval prompt type
      `APPROVE OPS 0.13.1 <first 8 of the zip sha>`. It updates 0.13.0 (your hotfixed one too) or 0.12.3.
- [ ] AlphaPro / AirClient: the plan says whether AirHub's ops-web answers at `http://127.0.0.1:8090` (a NOTE if it does not).
- [ ] Waiting is normal: up to 30 s for ops-web, then up to 60 s for the first data. Last line is
      `ops-0.13.1: PASS on <mac> (... page data live, ...)`. A `STOP:` / `NOT answering` / `no data` ending is a FAIL: send me the
      output (the log tail in it is already redacted). A `WARN ... stale` line is a PASS: the install is fine, the collector is late.

## 2. The page has data (the 0.13.0 empty page)
- [ ] AirHub: open `http://127.0.0.1:8090/`: no `Collector offline`; the cards fill; Library, Backups and Models show.
- [ ] AlphaPro / AirClient: open `http://127.0.0.1:8091/`: the same fleet, no `Collector offline`. If AirHub is switched off the
      page turns stale and says `mirror: AirHub's ops-web did not answer the last fetch` (it never shows invented data).
- [ ] `Computer actions` is on (no `Actions are off`): a plan shows its paste block. Running it from the page is refused with
      a pointer to S31; that is intended.
- [ ] `curl -s 127.0.0.1:<port>/healthz` shows `"actions": "csrf-loopback"`, and on AlphaPro / AirClient `"mirror": "on"`.

## 3. Launcher buttons
- [ ] This Mac's card shows `btop` and `ops` buttons. Press one: a plan, then the phrase `open btop on <host>` (a wrong
      phrase is refused); Ghostty opens with btop (or `ops`).
- [ ] The other two Macs' cards show the buttons greyed with a hint to use the TUI (L / O).

## 4. Library tile
- [ ] With `/Users/<you>/SecondBrain` present, the Library tile shows its folder, note and file counts (AirHub's collector;
      the TUI Library tab says the same). Remove or rename it: the tile shows a muted `no data`.
- [ ] `library_dir = "off"` in `collector.toml` turns the tile off; a path there overrides the default.

## 5. Startup line
- [ ] `tail -3 ~/Library/Logs/ops-centre/ops-web.log` shows `listening ... (loopback only; the live parts are being prepared ...)`, then
      `live parts ready after N s: deploy, models, launchers, ...` (not `read-only, GET/HEAD only`).

## 7. Screenshot defects fixed in this release (new items)
- [ ] Alerts card: no negative or future ages (a skewed clock reads `just now`).
- [ ] Metrics / Models: swap of a few hundred MB is not flagged; from 1 GB it says `over 1 GB`.
- [ ] Models card: LM Studio down while Ollama is up reads `not used`, not a fault.
- [ ] Link strip: with both Thunderbolt segments up it reads `AirHub — AirClient via AlphaPro (Thunderbolt Bridge)`;
      if one is down, it says the bridge is not confirmed and the path uses Wi-Fi. No addresses appear.
- [ ] AirClient card still says `Via Wi-Fi` until AirHub's `hostmap.json` has a `thunderbolt_address` for airclient (your data
      change; the collector prefers it as soon as it is there). Known, not a regression.

## 8. Known open (reported, not changed here)
- [ ] Drives card, tiles, duplicate sections, BotMachine name, routes: see CHANGES. Live Computer actions wait for S31.

## 9. Undo (optional, any Mac)
- [ ] Paste with `OPS_UNDO=1`, type `APPROVE OPS 0.13.1 UNDO`: back to the 0.13.0 (or 0.12.3) state you updated from; the live
      config and LaunchAgent are put back byte for byte; the scratch fleet this run wrote is removed.
