# Review, Ops Centre 0.14.2 (item 16) — 7 Dec 2026, ET

0.14.1 is the accepted baseline, installed on all three Macs. This release changes ops-web only (0.14.2). Nothing else
(visual, wording, palette or behaviour) was in scope.

## Root cause

The empty-card flash was already in 0.14.0 (the AirClient mirror has existed since 0.13.2). `Mirror.fetch_once` copied
each `ops-cache-export/1` exactly: a file missing from a partial export was unlinked (health, tiles, host map), and a
thin or incomplete `fleet.json` (an online Mac with no sample, a sample down to its uptime and its apps gone, or a Mac
missing from `hosts`) was written through at once. For one mirror cycle the cards lost address rows, bars, apps and
drive states, shrank by about 100 px, and everything below them jumped, then jumped back when the next export was whole.
The same thin `fleet.json` can also be written straight into the cache (Brainstorm's refresh harness does this), so a
mirror-only hold is not enough: the cache reader has to keep the last complete entry too.

A second, 0.14.1-only jump: after a reload the Computer actions panel moved about 32 px once (Chromium, 1440x900, CLS
0.0024). Item 1's fit now measures `.flm`, so the panel is unpinned and peek-shifted *after* first paint, because
`align()` and `fit()` ran on `rAF` + a 120 ms timer. `blocking="render"` alone does not run that 120 ms work before
paint, and WebKit ignores the attribute.

The server always emits the Roles block, so the exact “Roles missing” field set was not reproduced; the thin-sample
path matches what David saw (header, LAN/TB, VIA/uptime left).

## Fix (strictly scoped)

- `mirror.py`: keep a missing cache file, and a missing sample or Mac, for up to `KEEP_FETCHES` (3) fetches.
- `state.py`: keep each Mac's last complete online entry through a thin or missing one for `HOLD_S` (90 s); fresh fields
  are laid over it; after that the file is shown as it is.
- `ops.js`: `align()` and `fit()` run synchronously when the script loads and again immediately after each `/partial`
  swap. `soon()` stays for resize, load, and a background Ops.app window.
- `render.py`: first paint waits for ops.js (`defer blocking="render"` in the head).

## Refresh-stability numbers

Permanent test: `tests/test_refresh_stability_s33.py` + `visual-check/refresh-stability.mjs`. Playwright Chromium and
WebKit, 1440x900 / 1280x800 / 1024x768, HUDdy and Slate (12 combos). AirClient mirror fixture; fake AirHub whose data
changes every cycle and whose answers are slow, partial, thin and late. 20 reloads, 5 ticks each, post-paint frame
sampling. Thresholds: every bbox within 1 px, no card body empty once it has had data, CLS 0 after first paint.

| build | reloads | unit tests | browser | lost frames / combo | worst move | CLS | verdict |
|---|---|---|---|---|---|---|---|
| 0.14.0 (smoke, 1 reload) | 1 | fail | fail | up to 8 | 180 px | 0 | FAIL (all 3 tests) |
| 0.14.1 (focused, 2 reloads) | 2 | 3 fail | fail | 6–19 | 101–180 px | 0 | FAIL (4 tests) |
| 0.14.2 (this release, 20 reloads) | 20 | 3 pass | pass | 0 | 0 px | 0 | PASS (4 tests, 12/12 combos, 765 s) |

0.14.2 results: `work/ops-s33-0.14.2/rs/final-142-defer.json`. Every combo: 20 reloads, 5 ticks, 0 moved, 0 lost, CLS 0.

## Three candidate builds (only the third is released)

1. `a44ff3cc…` (06:27 ET). First exclusive chain. 20-reload FAIL: 8/12 combos clean, 4 combos had 1–2 moved frames
   (25–49 px, 0 lost, CLS 0) — the delayed align/fit jump, not empty cards.
2. `3035ca7e…` (07:33 ET). Sync align/fit, and ops.js moved to the end of the body (no `defer`). 5-reload PASS, but the
   final suite (and the frozen 0.14.0 budget test) requires `"defer"` in the page. Not released.
3. `7621269acebcb8ae…` (08:32 ET). `defer blocking="render"` restored in the head; sync align/fit kept. 20-reload PASS
   on this tree. This is the published zip.

## Other tests (on the released zip)

- Block harness `test-blocks-s33-0.14.2.zsh`: 454 PASS, 0 FAIL.
- Final suite (fresh venv, wheels from a git archive): ruff 0, mypy 0. pytest: huddy-theme 88, ops-core 361, ops-agent
  280, ops-collector 132, ops-tui 58 (1 deselected), ops-web 578 passed + 4 skipped.
- Harness run-all `opscentre-0.14.2`: PASS (9 pass, 0 fail/error, 0 not-run).
- Scans: prepush rc=0, identity David P. Rush, trufflehog 0/0, gitleaks zip findings 7 (generic-api-key in historical
  `test-blocks*.zsh`, same class as 0.14.1).

## Accepted-baseline gate (candidate)

`--allowlist work/ops-s33-0.14.2/ALLOWLIST-ITEM16-0.14.2.json` (separate file). `allowlist/allowlist-0.14.1.json` was
not edited (sha 2cd3dd0b64f12ec5…). `--out` in the work dir. Verdict: FAIL (1580 s). See HANDOVER caveats: footnote
version string unmapped (wrong section name in the ITEM-16 file), one likely capture-race view, 11 Pull-model
scroll timeouts, and the gate's refresh judge `section.keys` artefact (24/24). Tokens 0 changed; 20/20 behaviours PASS;
14 frozen version-pin fails, all allowlisted. accepted-baseline/ was not edited.

## Files that changed (ops-web only, plus docs and paste blocks)

`mirror.py`, `state.py`, `render.py`, `static/ops.js`, `__init__.py`, `pyproject.toml`, version-pin tests, new
`test_refresh_stability_s33.py`, `visual-check/refresh-stability.mjs`, CHANGES, README, CHECKLIST / PASTE-BLOCKS /
ALLOWLIST-ITEM16, `block-ops-0.14.2.zsh`, `wrapper-ops-0.14.2.zsh`, `test-blocks-s33-0.14.2.zsh`.
