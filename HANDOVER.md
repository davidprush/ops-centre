# Ops Centre 0.14.0 handover

Release: `releases/ops-centre-s31-0.14.0.zip` (+ `.sha256`), tag `v0.14.0`, branch `release-0.14.0` (from v0.13.11;
not pushed). Brief: Brainstorm's batch of 17 defects, David's go-ahead Dec 5, 10:45 AM ET. MIT, David P. Rush.

## Versions

ops-web 0.14.0, ops-collector 0.13.8, ops-core 0.11.2, Ops.app 0.12.1. Unchanged: ops-agent 0.11.3, huddy-theme 0.2.1,
ops-tui 0.1.16 (paused; only its test counts and snapshots follow the collector's new current-state link alert),
Ops Web.app.

## What changed (detail: CHANGES.md)

- D1/D2: real-fleet BotMachine is read as `grokbot@botmachine.local` with the ops-read key through the forced
  `ops-agent read-only` command; BotMachine's host key is pinned (`ops_collector.hostpin`, expected fingerprint
  SHA256:NSSnL1xOOJ1eUHxhMaVSJ5vOxU468zCk7hWJuebQdmU); a refusal is sticky for 10 minutes only; key and stale alerts
  clear after a fresh read. Fix text points to the ops-read installer; Install on host refuses BotMachine.
- D3/D4: card, Live status, header and Oversight read one status; link alerts, link strip, TB row and chip read the
  current link state.
- D5/D6: `ops_core.swaplimits` (amber 1 GB, red 4 GB, model guard 300 MB, one format, 4 GB bar scale).
- D7-D12: Keys re-read after 5 min with dates; BotMachine rows for ops-read/act/models; Dirlume Work SSD and index;
  default route only installed models on Macs that answered; "Use on <Mac>"; Deploy names stale themes.
- D13-D17: no launcher rows on other Macs' cards; no lone dashes or dash columns; Library one fact per row; Grok Bot
  button in the header tool row; theme switch HUDdy | Slate (`github-dark` aliases to Slate).
- Review R1-R3 (evidence/visual-0.14.0/REVIEW.md): Keys "checked" is the read time; Research swap in the one
  format; a failed health read is not an app called "unknown".
- Review R4-R5 / Harness checks 8 and 9: a failed-health Apps row wraps in full (only that row); the fingerprint
  short form stays on one line from 1280 px, as in 0.13.11; the zip ships ops-agent tests so check 9 can run.

## Verification

evidence/VERIFY-0.14.0.md: final suite from wheels, block harness, Harness run-all, scans, screenshots.
The live D1 check (the collector reaching BotMachine's ops-agent with David's ops-read key) runs on AirHub in the
block's "collector check" step: the ops-read private key lives only on David's Macs.

## Install

PASTE-BLOCKS-0.14.0.md / CHECKLIST-0.14.0.md: one universal wrapper (AirHub, AlphaPro, AirClient), sha-pinned.
Undo: the block prints its undo (back to ops-agent 0.11.3 and Ops.app 0.12.0).

## Rules kept

bm-gate for all builds/tests; MediaServer untouched; no `sshush mesh authkeys install --to botmachine`; BotMachine's
authorized_keys untouched; no push; released trees and zips never modified (new files with `cp -n`).

## Next

Idle. Open: David's paste on AirHub, AlphaPro, AirClient and the screenshots listed in CHECKLIST-0.14.0.md.
