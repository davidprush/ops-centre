# Ops Centre 0.13.2: David's test checklist (new items only)

All times ET. Every step is yours to run; nothing here was run on AirHub, AlphaPro or AirClient by Grok Bot. Swap is only
reported by the install block; it never stops on it. **Order: AirHub first, then AlphaPro, then AirClient** (AlphaPro and
AirClient copy the mirror key AirHub makes).

## 1. Install / update (any Mac)
- [ ] Quit Ops.app (Cmd+Q). Paste the wrapper (`paste-blocks/wrapper-ops-0.13.2.zsh`). On the approval prompt type
      `APPROVE OPS 0.13.2 <first 8 of the zip sha>`. It updates 0.13.1 (also the failed-mirror state), 0.13.0 or 0.12.3.
- [ ] AirHub: the plan has two extra lines (the mirror key and the one authorized_keys line; the host map step). The run prints
      `authorized_keys: one line added` and `mirror export: ... OK`.
- [ ] AlphaPro / AirClient: `AirHub answers the mirror key at airhub.local ... OK` (a NOTE if AirHub is not on 0.13.2 yet: do AirHub first).
      If the key cannot be copied you get `STOP: could not copy the read-only mirror key from AirHub` and nothing changes; check
      that this Mac can ssh to AirHub (set OPS_AIRHUB_USER / OPS_AIRHUB_HOST if your user or name differs).
- [ ] Last line `ops-0.13.2: PASS on <mac> (... page data live, Ops.app 0.11.3; ...)`; AlphaPro / AirClient also print `mirror path: thunderbolt` or `lan`.

## 2. The mirror (the 0.13.1 failure)
- [ ] AlphaPro / AirClient: `http://127.0.0.1:8091/` shows the fleet from AirHub, no `Collector offline`.
- [ ] Switch AirHub off or stop ssh: the page turns stale and says `mirror: AirHub did not answer over ssh (<reason>)`, no address in it.
- [ ] `cat ~/Library/Application\ Support/ops-centre/mirror/mirror.json`: `via` is `thunderbolt` with the bridge up, `lan` otherwise.
- [ ] AirHub: `grep -c ops-mirror-export ~/.ssh/authorized_keys` is 1, and it starts with `restrict,command=`. `lsof -nP -iTCP -sTCP:LISTEN | grep ops-web` shows only 127.0.0.1.

## 3. Host map and cards
- [ ] AirHub: the install printed `host map:` lines (no addresses). AirClient's card shows `Via Thunderbolt` once the bridge is up; BotMachine shows `botmachine.local`.
- [ ] AlphaPro card: no stray uptime line. BotMachine's card: the full name next to its badge.

## 4. Ops.app icon
- [ ] `open ~/Applications/Ops.app`: the Dock and Finder show the new icon (macOS 26: Light/Dark/Tinted/Clear follow the system). `codesign --verify --deep --strict ~/Applications/Ops.app` is silent. If Finder still shows the old glyph: `killall Dock Finder`.

## 5. Tiles and routes
- [ ] AirHub: the Minecraft tile shows `up` (version, player count) when the BotMachine server runs, `down` when it does not. `grep minecraft_server ~/.config/ops-centre/collector.toml` shows the one line the block added.
- [ ] Dirlume and Backups tiles say `no data yet` (no status file exists yet; nothing is invented).
- [ ] Models card: `Active route per app` lists Dirlume with its chosen model, or a dash when none is set.

## 6. Still open (reported, not changed)
- [ ] Drives card on AirHub (see CHANGES: diagnosis), Deploy for three Macs / the 1/6 themes (needs your wording). Live Computer actions wait for S31.

## 7. Undo (optional, any Mac)
- [ ] `OPS_UNDO=1`, type `APPROVE OPS 0.13.2 UNDO`: back to the state you updated from. AirHub: the authorized_keys line is removed (the file byte for byte), the key pair, exporter and host map copies are put back; AlphaPro / AirClient: the copied key is removed; Ops.app 0.11.2 returns.
