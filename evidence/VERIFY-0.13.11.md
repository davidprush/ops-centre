# Verify, Ops Centre 0.13.11 (Dec 4, 2026, ET)

- **Tree:** `s30i-fixes-0.13.11`, branch release-0.13.11 from 2bb442e (v0.13.10). Commits:
  - 30675e4 Ops Centre 0.13.11: drive states, one TB source, link labels, Temp, launcher reasons, keys fit, Models, dry-run, Backups
  - 687e187 Drive model: canonical states plus UI labels; no sample is check-failed; agent survives a mount-table probe error
  - cc9f694 dist: ops-web 0.13.11, ops-agent 0.11.3, ops-core 0.11.1, ops-collector 0.13.7 wheels and sdists
  - 9b269ea paste blocks, harness, wrapper and docs for 0.13.11
  - 1e8e2cd Harness fixes: dry-run mode is the --actions-fleet flag, the panel fit leaves a positioned panel alone, plain bad-phrase tuple
  - d07aa95 dist: rebuilt after the round-f fixes (same versions)
  - cb7f77d evidence: visual-0.13.11 (2 themes x 5 sizes x actions off/on, pages, real Ops.app 1440x900, Harness r2 9/0/0); CHANGES round f
  - ccb9cff harness 0.13.11: the collector check and the dist checks against the 0.13.6-0.13.9 zips expect ops-agent 0.11.3, ops-collector 0.13.7, ops-core 0.11.1
  - 588523b Keep ops_web.view.drive_rows as in 0.13.10 for the paused ops-tui; the page uses drive_states
  - 24288e3 dist: rebuilt after round g (same versions)
  - 121f5cc harness: 0.13.11 keys-table CSS expectation matches the shipped rule; version wording (agent 0.11.3, collector 0.13.7)
  then this file; annotated tag `v0.13.11`. Author David P. Rush <davidprush@gmail.com>, MIT, no remote, nothing pushed.
- **Zip:** `releases/ops-centre-s30-0.13.11.zip`, 7,069,279 bytes, 376 files (MANIFEST.sha256), sha256 c329520086fc46e8a0a8f47748ab75644737534accf3d2b378ac4c6be132ffb8.
  Built from 121f5cc; the evidence and this file are outside the zip. New in `dist/`: ops-web 0.13.11, ops-agent 0.11.3,
  ops-collector 0.13.7, ops-core 0.11.1; every other dist file, Ops.app 0.12.0 and Ops Web.app are byte-identical to 0.13.10's.
- **Block** `paste-blocks/block-ops-0.13.11.zsh`: 614 lines, sha256 2aeecfd89bbf5c98023b9f38042f9d95efdfccc4049de7aa4429207bb9b9adc4, no `!`, no `#` lines in the subshell, opens
  `( set -e -o pipefail` / `cd ~`, staging `${TMPDIR:-/tmp}`. **Wrapper** `wrapper-ops-0.13.11.zsh`: 17 lines, sha256
  e41b755fd5b8bf9086a8d686505108b850314c18c57a7789c9a9b219b53aca78 (pins the block sha, host on two lines, `/bin/zsh -f`). Phrases: `APPROVE OPS 0.13.11 c3295200`; undo
  `export OPS_UNDO=1`, then `APPROVE OPS 0.13.11 UNDO` (back to exactly 0.13.10).
- **Block harness** `test-blocks-s30-0.13.11.zsh` (1138 lines, sha256 d5f6fc3806846a3c0d179ea048aaaad193b71854646ae6935dc2461700d67417) on the release zip: **346 passed, 0 failed**.
  Section 15 is the real path: the shipped 0.13.10 first, then 0.13.11, undo back to exactly 0.13.10, and the 0.13.10 undo
  still works. (The first candidate's run showed 2 stale 0.13.10 expectations inside the generated harness; fixed in ccb9cff. The run on candidate fed96885 (code 24288e3) gave 345 passed, 1 failed: one check expected a keys-table CSS
  rule text that was never shipped; the harness now expects the shipped rule, and its version wording says ops-agent 0.11.3 and
  ops-collector 0.13.7. That commit changes only the harness file, so the final suite and scans on 24288e3 still cover the code.)
- **Final suite** from a clean `git archive` of 24288e3, a fresh Python 3.13.18 venv with the pinned [test] extras: ruff clean,
  mypy --strict clean; huddy-theme 88 passed, ops-core 347 passed, ops-agent 269 passed, ops-collector 118 passed, ops-tui 58 passed, 1 deselected, ops-web 527 passed. ops-tui (paused, byte-identical) ran without
  `test_versions_and_about`, which pins the 0.13.10 versions of ops-core (0.11.0) and ops-agent (0.11.2). The first suite
  (on ccb9cff) found that ops-tui reads `ops_web.view.drive_rows`; 588523b keeps that function exactly as in 0.13.10 and the
  page uses `drive_states`.
- **Relocate test (ops-agent):** both bugs fixed (the `[:-1] + "0"` collision, and the apparent order dependence, which came
  from the wall-clock hash). Dev venv: 3 full runs in order and 3 shuffled (seeds 11, 22, 33), the file 6 more times in order
  and 8 shuffled (seeds 1-8), all passed; Harness check 9 ran it reverse and with two shuffled orders.
- **Harness** (`opscentre-harness bin/run-all`, read-only, in its own `bm-gate --exclusive`): `opscentre-harness opscentre-0.13.11-r3: PASS (9 pass, 0 fail/error, 0 not-run)`.
  Earlier runs on this tree: `opscentre-0.13.11` 6 pass / 3 fail (before round f), `opscentre-0.13.11-r2` 9 / 0.
- **Scans:**
  - head 24288e3 new commits 17 identity ['David P. Rush <davidprush@gmail.com> | David P. Rush <davidprush@gmail.com>']
  - new_commits hits {}
  - gitleaks tree/history/new/base 7 9 0 9
  - trufflehog tree/history/new {'verified': 0, 'unverified': 0} {'verified': 0, 'unverified': 0} {'verified': 0, 'unverified': 0}
  - licenses 8 8 8 [] largest blob 1665864
  - gitleaks zip rc=1
  - gitleaks zip findings 1 {('test-blocks.zsh', 'generic-api-key'): 1}
  - trufflehog zip verified 0 unverified 0
- **Evidence:** `evidence/visual-0.13.11/` (INDEX.md, REVIEW.md, Harness r2 copy in `harness/`, r3 copy in `harness/r3/`). Round g changed no page output (the card
  still renders the same rows; only the legacy helper for ops-tui came back).
- ops-tui unchanged at 0.1.16 (paused, excluded). HUDdy theme files and Ops Web.app byte-identical. Swap 0.00M at every step.

GO.
