# Ops Centre 0.14.2 handover (item 16)

Release: `releases/ops-centre-s33-0.14.2.zip` (+ `.sha256`), tag `v0.14.2`, branch `release-0.14.2` (from v0.14.1; not
pushed). Brief: David's item 16 (Dec 7, 5:38 AM ET). MIT, David P. Rush. 0.14.1 is the accepted baseline; nothing else
changed on purpose.

## Versions

ops-web 0.14.2 only. Unchanged: ops-agent 0.11.4, Ops.app 0.12.2, ops-core 0.11.2, ops-collector 0.13.8, huddy-theme
0.2.1, ops-tui 0.1.16 (paused), Ops Web.app.

## What changed (detail: CHANGES.md, docs/REVIEW-0.14.2.md)

16. On a Mac that mirrors AirHub (AirClient, cable out), the five Mac cards keep their bars, roles, drives and launchers
    through a reload and every refresh, and nothing on the page moves after it first appears. Root causes (already in
    0.14.0; the mirror arrived in 0.13.2): a partial or late export deleted cache files and a thin `fleet.json` (an
    online Mac's sample down to its uptime, its apps gone, or a Mac missing) went straight onto the cards; they shrank
    and everything below jumped. 0.14.1 added a one-off jump after a reload (the actions panel was placed 120 ms after
    first paint). Fix: the mirror keeps a missing file or sample for 3 fetches; the cache reader keeps each Mac's last
    complete entry for 90 s; align and fit run before the next paint; first paint waits for ops.js (`blocking="render"`).

## Verification

evidence/VERIFY-0.14.2.md: final suite from wheels, block harness (section 18: 0.14.1 -> 0.14.2 -> undo), our
20-reload refresh-stability test (PASS; 0.14.1 FAIL), Harness run-all (9/0), accepted-baseline gate (FAIL; see caveats),
scans. Three candidate zips were built; only the third is released (REVIEW says why).

## Install

PASTE-BLOCKS-0.14.2.md / CHECKLIST-0.14.2.md: one universal wrapper, sha-pinned. Phrase `APPROVE OPS 0.14.2 <zip sha8>`.
Undo back to 0.14.1 (`OPS_UNDO=1`, `APPROVE OPS 0.14.2 UNDO`).

## Rules kept

bm-gate for builds and tests; MediaServer untouched; no `sshush mesh authkeys install --to botmachine`; BotMachine's
authorized_keys untouched; accepted-baseline/ only read; no push; released trees and zips untouched (`cp -n`).

## Caveats (for Brainstorm)

- The exact AirClient “Roles missing” field set was not reproduced: the server always renders the Roles block. The
  matching mechanism is a thin or partial cache (header, LAN/TB, VIA/uptime left; bars, apps, drives gone).
- Baseline gate (candidate, ITEM-16 allowlist only; allowlist-0.14.1.json unchanged): FAIL. Tokens, behaviours and
  frozen tests are clean. 84 unmapped PAGE diffs are the footnote version string (the allowlist named `monitor`, which
  does not include the footnote). One view only (base / fleet / HUDdy / 1024x768) lost the Keys “select a key first”
  line; the same screen in Slate and the keys-row screen at 1024 are clean (likely a capture race). 11 “Pull model”
  scrollIntoView timeouts on the items / Slate pass. The gate's own REFRESH-STABILITY failed 24/24: its judge names
  sections by first class, so Deploy, Keys and Research all appear as `section.keys` and every sample flags
  SECTION_SHIFT keys (same artefact as the 0.14.1 rejudge). accepted-baseline/ was not edited. Our own 20-reload test
  (Chromium + WebKit, 3 sizes, both themes, AirClient mirror fixture) PASSES.
- Brainstorm's low findings (404 page, asymmetric VIA TB, “not installed” on offline cells) were left alone.
