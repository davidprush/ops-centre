# Ops Centre 0.13.5: David's test checklist

All times are ET. You run every step yourself; Grok Bot ran nothing on AirHub, AlphaPro or AirClient. Swap is reported only.
**Order: AirHub first (it runs the collector, so it is the Mac that needs this), then AlphaPro (optional), then AirClient (optional).**
Paste `paste-blocks/wrapper-ops-0.13.5.zsh` and type `APPROVE OPS 0.13.5 <first 8 of the zip sha>`.

## 1. AirHub (needs it)
- [ ] Quit Ops.app (Cmd+Q). Paste the wrapper and approve.
- [ ] The plan shows only `install ops_collector-0.13.5`. The check step says `ops-collector 0.13.5: installed (Time Machine: ...)`.
- [ ] Last line: `ops-0.13.5: PASS on airhub (ops-agent 0.11.1, ops-web 0.13.4 on 127.0.0.1:8090, ...)`.
- [ ] Backups tile, with the Time Machine disks attached: `Last snapshot <age>` shows the newest backup across your mounted disks.
- [ ] Backups tile, with every disk or share away: Check says `not mounted`, and nothing gets mounted (look in Finder and `/Volumes`).

## 2. AlphaPro (optional)
- [ ] Paste and approve. It updates only the unused ops-collector package there. You get the same PASS line on 8091, with no Ops Web.app.

## 3. AirClient (optional)
- [ ] Paste. It says `already 0.13.5 here, nothing to install` with no phrase, keeps Ops Web.app as it is, and macOS does not ask again.

## 4. Undo (optional)
- [ ] `OPS_UNDO=1`, then type `APPROVE OPS 0.13.5 UNDO`. You are back on exact 0.13.4: `ops-0.13.5: UNDO PASS (back to ops-agent 0.11.1 and Ops.app 0.11.3 on <mac>)`.
