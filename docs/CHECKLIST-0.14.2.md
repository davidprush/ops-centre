# David test checklist 0.14.2 (item 16 only)

1. Paste the wrapper on AirHub, AlphaPro and AirClient (quit Ops.app first). Each ends with `ops-0.14.2: PASS on <mac>`.
2. On AirClient (cable out, card says UNDOCKED / VIA WI-FI), in Brave on 127.0.0.1:8091 and in Ops.app: reload 10 times
   and wait through two refreshes. Every card keeps its bars, ROLES, DRIVES and Ghostty launchers; nothing jumps.
3. Everything else looks and behaves exactly as 0.14.1 (theme, Slate colours, Wi-Fi labels, rows, panel).
4. Undo if needed: `export OPS_UNDO=1`, paste the wrapper, phrase `APPROVE OPS 0.14.2 UNDO` (back to 0.14.1).
