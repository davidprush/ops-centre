# Review 0.13.11 (measured, not eyeballed)

## Page (web/, 20 card views + 16 page views)

- Card content covered by the Computer actions panel: 0 hits, 0 cards (169 or 123 elements checked per view).
- White (#ffffff) backgrounds or text: none in any view (`whites={}/{}`). No sideways scroll, no mid-word breaks, no
  clipped text on the Models plan and Grok Bot pages.
- Keys table overflow (keysOver): 0 px in every view, 1024 to 1920 (0.13.10: 418 / 162 / 2 px at 1024 / 1280 / 1440).
- Link-strip labels: segment overlap 0, note overlap 0, label cut 0.
- Temp rows: 0. Drive chips reading "absent": 0. Drive labels in the fixture views: mounted, not mounted, check failed (read-only is
  covered by the tests and Harness check 1).
- Panel at 1440x900, actions on: top at 909 px in a 900 px window (wholly below the fold, peek -9, peekBad false; 0.13.10:
  23 px slice and 1 item cut). Actions off: pinned, 72 px, whole.
- fake-* stand-ins: 0 with actions off; 4 per view with actions on (dry-run mode, the `--actions-fleet` flag).

## Real Ops.app 0.12.0 at 1440x900 (app/, appgeo/)

- Actions off: the panel is pinned (sticky), top 828, 72 px tall, cards end at 777: whole and over no card.
- Actions on: the panel follows the cards (relative), top 909 in a 900 px view: no slice at the bottom edge.
- Same in HUDdy and HUDdy Slate.

## Harness (opscentre-harness bin/run-all, read-only, via bm-gate --exclusive)

- `opscentre-0.13.11-r2`: PASS, 9 pass, 0 fail/error, 0 not-run (drives, Thunderbolt single source, strip labels, keys fit,
  swap guard 300, dry-run hidden/shown, panel peek with its injected-fault controls, 1280 wraps, relocate phrase plus
  reverse and shuffled orders).
- The first run on this tree (`opscentre-0.13.11`, before round f) was 6 pass, 3 fail/error (6 dry-run mode, 7 peek
  control, 9 tuple shape); round f fixed all three.
