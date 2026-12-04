# Verify, Ops Centre 0.13.9 (Dec 3, 2026, ET)

- **Tree:** `s30g-fixes-0.13.9`, branch release-0.13.9 from b081a3f (v0.13.8). Commits: 5a716f7 (ops-web 0.13.9 code and
  tests), 1b363c3 (docs, block, wrapper, harness), 4cc5f20 (dist: ops-web 0.13.9), 1dd5342 (evidence/visual-0.13.9), then this
  file; annotated tag `v0.13.9`. Author David P. Rush <davidprush@gmail.com>, MIT, no remote, nothing pushed.
- **Zip:** `releases/ops-centre-s30-0.13.9.zip`, 6,951,901 bytes, 366 files (MANIFEST.sha256),
  sha256 3a0f2ae649a954e38700b9fb68192667dcddda0ffb6eacb36cbe0dc0be8837eb. Only ops-web 0.13.9 is new in `dist/`; every other dist
  file, Ops.app 0.12.0 and Ops Web.app are byte-identical to 0.13.8's (harness).
- **Block** `paste-blocks/block-ops-0.13.9.zsh`: 610 lines, sha256 d1d76835d3b6fed214cf0cd095a0ce6caf3f3b67d94043748fd94c254335eb88, no `!`,
  opens `( set -e -o pipefail` / `cd ~`, staging `${TMPDIR:-/tmp}` with the trailing slash stripped. **Wrapper**
  `wrapper-ops-0.13.9.zsh`: 17 lines, sha256 f22a5f0c7d427cdd0f0d1a493a6c6a636cdddfc05a77b1658d7f8f5618f75d65 (pins the block sha;
  host built in two steps; `/bin/zsh -f`). Phrases: `APPROVE OPS 0.13.9 3a0f2ae6`; undo `export OPS_UNDO=1`, then
  `APPROVE OPS 0.13.9 UNDO` (back to exactly 0.13.8).
- **Harness** `test-blocks-s30-0.13.9.zsh` (968 lines, sha256 68fb3f4d60c93a7908e778afcbfe0edda01ff3e1664afa7aab97f44299a8ca6e) on the
  release zip: **278 passed, 0 failed**. Section 13 is the real path: the shipped 0.13.8 first, then 0.13.9 (only ops-web
  moves), the 0.13.9 stylesheet and `<wbr>` labels served, undo back to exactly 0.13.8, and the 0.13.8 undo still works.
  Two earlier runs (19:00 and 19:36 ET) each ended 277/1. The single failure both times was "real launchd disabled map
  byte-identical": the macOS entry `com.apple.FolderActionsDispatcher` read enabled at one end of the run and disabled at
  the other. The map kept 48 entries and no label was added. The harness stubs launchctl, and right after each run the map
  was identical to the baseline again. In the third run a read-only watcher sampled that entry every 5 s (311 samples, all
  disabled), and that run passed 278/0.
- **Final suite** from a clean `git archive` of 1dd5342, a fresh Python 3.13.18 venv with the pinned [test] extras: ruff clean,
  mypy --strict clean; huddy-theme 88, ops-core 347, ops-agent 259, ops-collector 114, ops-tui 59, ops-web 505: **1372
  passed, 0 skipped, 0 failed** after one retry. The first run failed only `test_cold_and_warm_latency` (median 0.271 s >
  0.25 s at load about 20). The retry passed at load 14.6. Swap was 0.00M, so the 21 live relocation drills ran, and nothing
  was skipped (0.13.8: 1344/23/0).
- **Scans:** prepush_scan b081a3f..1dd5342 (4 new commits, identity David P. Rush): no new hits; gitleaks new 0 (tree 7, history
  9, as the base); trufflehog 0 verified / 0 unverified (tree, history, new); licenses 8/8 MIT, David P. Rush. Release zip:
  gitleaks 1, the known false positive in paste-blocks/test-blocks.zsh; trufflehog 0/0.
- **Evidence:** `evidence/visual-0.13.9/` (INDEX.md, REVIEW.md).
- **Reboot:** BotMachine was restarted at 7:30 PM ET on David's instruction while the scans were running. After it came
  back: git fsck clean (only dangling commits from a local amend), status clean, no index.lock. The 0.13.8 and older Ops
  trees and all 166 release files are unchanged. The scans, harness and suite were rerun. The swap baseline was reset to
  0.00M; swap stayed at 0.00M (+0M) at every step after the reboot (before it: 1296.12M, +0M at every step).
- ops-tui: unchanged at 0.1.16 (paused, excluded). HUDdy theme files and Ops Web.app byte-identical. launchd map 48 entries.

GO.
