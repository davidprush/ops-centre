# Ops Centre 0.13.4: David's test checklist

All times ET. Every step is yours to run; nothing here was run on AirHub, AlphaPro or AirClient by Grok Bot. Swap is reported
only. **Order: AirClient first (the Mac that failed), then AlphaPro, then AirHub.** Paste `paste-blocks/wrapper-ops-0.13.4.zsh`, type
`APPROVE OPS 0.13.4 <first 8 of the zip sha>`.

## 1. AirClient
- [ ] Quit Ops.app (Cmd+Q), paste the wrapper, approve.
- [ ] If 0.13.3 is already on it (the likely case): the output says `Ops Web.app: already in ~/Applications and identical to the one in
      the zip, kept`, `registered with Launch Services (lsregister -f)`, and `ops-web LaunchAgent: loaded on 127.0.0.1:8091 (through Ops Web.app,
      as before)`. If you had already clicked Allow for Ops Web, macOS does not ask again.
- [ ] If it is still blocked you see `step: Local Network`, then `System Settings: Privacy & Security > Local Network > Ops Web: switch it on`.
      **Click Allow** when macOS asks, or switch Ops Web on there. Wait for the PASS (up to 90 s).
- [ ] Last line `ops-0.13.4: PASS on airclient (...)`; `http://127.0.0.1:8091/` shows the fleet.
- [ ] System Settings > Privacy & Security > Local Network lists **Ops Web** (this is the point of defect 3: Launch Services must know the app).
- [ ] Read-only check that Launch Services knows it: `/usr/bin/mdfind "kMDItemCFBundleIdentifier == 'net.secondbrain.ops-web-helper'"`
      prints the path of Ops Web.app.
- [ ] If it STOPs after 90 s: switch Ops Web on (or send me the whole output, identity lines included), then paste the wrapper again.

## 2. AlphaPro and AirHub
- [ ] Paste, approve. The PASS line as before; no `step: Local Network`; no Ops Web.app on a Mac whose mirror is not blocked.

## 3. Tiles (after the PASS; the page refreshes by itself)
- [ ] Dirlume tile: `Version 2.0.0-a4` (the suffix is kept now).
- [ ] Backups tile with the Time Machine disk attached: `Last snapshot <age>`, `Tool Time Machine`.
- [ ] Backups tile with the disk or share away: Check `not mounted`, and **nothing gets mounted** (look in Finder and `/Volumes`
      a few minutes after the collector's next run; no Time Machine share appears by itself).
- [ ] Check `no access`: give the collector's python Full Disk Access (System Settings > Privacy & Security > Full Disk Access). `no destination`:
      Time Machine has no backup destination set.
- [ ] Drives card: AirHub shows SSD Work and SSD Models; AlphaPro shows SMB Work (mounted in Finder as an SMB share) or `absent`.

## 4. Undo (optional)
- [ ] `OPS_UNDO=1`, type `APPROVE OPS 0.13.4 UNDO`: back to 0.13.3 (or 0.13.2). On a Mac where this run created Ops Web.app, the output says
      `Ops Web.app: unregistered from Launch Services and removed`; a helper that 0.13.3 had installed stays. macOS may keep an old `Ops Web` row
      in the Local Network list; it is harmless and goes when you remove it there.
