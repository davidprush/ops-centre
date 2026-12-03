# Ops Centre 0.13.6: David's test checklist

All times are ET. You run every step yourself; Grok Bot ran nothing on AirHub, AlphaPro or AirClient. Swap is reported only.
**Order: AirHub first, then AlphaPro, then AirClient.**
Paste `paste-blocks/wrapper-ops-0.13.6.zsh` and type `APPROVE OPS 0.13.6 <first 8 of the zip sha>`.

## 1. AirHub
- [ ] Quit Ops.app (Cmd+Q). Paste the wrapper and approve.
- [ ] The plan shows `install ops_web-0.13.6` (plus `ops_tui-0.1.16` if the TUI is installed), and no collector install.
- [ ] The check step says `ops-web Host allowlist: 127.0.0.1 / localhost / [::1] only; a foreign Host header gets 421 (checked)`.
- [ ] Last line: `ops-0.13.6: PASS on airhub (ops-agent 0.11.1, ops-web 0.13.6 on 127.0.0.1:8090, ...)`.
- [ ] Optional, in Terminal: `curl -s -o /dev/null -w '%{http_code}\n' -H 'Host: evil.example' http://127.0.0.1:8090/` prints `421`;
      the same without `-H` prints `200`.
- [ ] Ops.app and the web page look exactly as before (HUDdy); the Backups, Dirlume and Drives tiles are unchanged.
- [ ] TUI (`ops-tui`), Library tab (key 4): the Backups line has no `ago` when there is no age, and the Dirlume tile and the Drives
      card match the web page.

## 2. AlphaPro
- [ ] Paste and approve. Same PASS line on 8091, no Ops Web.app.

## 3. AirClient
- [ ] Paste and approve (one phrase). Ops Web.app is kept as it is and macOS does not ask again. PASS on 8091.

## 4. Undo (optional)
- [ ] `export OPS_UNDO=1`, then paste and type `APPROVE OPS 0.13.6 UNDO`. You are back on exact 0.13.5:
      `ops-0.13.6: UNDO PASS (back to ops-agent 0.11.1 and Ops.app 0.11.3 on <mac>)`.
