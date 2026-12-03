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

## 4. Drives card, Dirlume tile, Backups tile (after the PASS on each Mac; the page refreshes by itself)
- [ ] AirHub card, Drives: `SSD Work mounted <n> GB free` and `SSD Models mounted <n> GB free` (if a drive is unplugged the pill says `absent`).
- [ ] AlphaPro card, Drives: `SMB Work mounted <n> GB free` when the Work share is mounted (Finder > Connect to Server), else `absent`.
- [ ] AirClient card: no Drives row (it has none).
- [ ] Backups tile (AirHub's collector): `Last snapshot <age>`, `Tool Time Machine`. If the Check row says `no access`, give the
      collector's python Full Disk Access (System Settings > Privacy & Security > Full Disk Access), or put a restic status file
      in `backup_status_file`; `no backup` means Time Machine has not made one, `not mounted` means the backup disk is not attached.
- [ ] Dirlume tile: `Version 2.0.0-a4` (your fingerprint shows the pipx install on all three Macs; the tile reads it on AirHub, where the
      collector runs). If it stays `no data yet`, send me the tile text.
- [ ] AlphaPro Work: keep mounting it in Finder as an SMB share (Connect to Server). The agent reads the mount table, so a share shows as
      `SMB Work`; it shows `absent` while unmounted. Tick Remember in Keychain, and add the share to System Settings > General > Login Items
      so it comes back after a restart. Nothing else is needed.
