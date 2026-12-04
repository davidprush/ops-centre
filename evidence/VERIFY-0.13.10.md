# Verify, Ops Centre 0.13.10 (Dec 3, 2026, ET)

- **Tree:** `s30h-fixes-0.13.10`, branch release-0.13.10 from 0f11715 (v0.13.9). Commits: 84373ea (ops-web 0.13.10 code and
  tests), b3ee824 (docs, block, wrapper, harness), 7385725 (dist), cb9da1b (the panel fit also runs on a short timer; test),
  0d8000e (dist rebuilt), 27d55f2 (evidence/visual-0.13.10), then this file; annotated tag `v0.13.10`. Author David P. Rush
  <davidprush@gmail.com>, MIT, no remote, nothing pushed.
- **Zip:** `releases/ops-centre-s30-0.13.10.zip`, 7,000,825 bytes, 371 files (MANIFEST.sha256),
  sha256 88a79e70a064a6a7472c913c9e086d4463dd6303cee209a334b3e7be0de6abbb. Only ops-web 0.13.10 is new in `dist/`; every other dist
  file, Ops.app 0.12.0 and Ops Web.app are byte-identical to 0.13.9's (harness). Built from 0d8000e; the evidence commit and
  this file are outside the zip, and its MANIFEST matches the tag.
- **Block** `paste-blocks/block-ops-0.13.10.zsh`: 611 lines, sha256 6a5ed0df723b41ad51eb35d6b4b18d499d30ea60206027462ccd36aca3481136, no `!`,
  opens `( set -e -o pipefail` / `cd ~`, staging `${TMPDIR:-/tmp}` with the trailing slash stripped. **Wrapper**
  `wrapper-ops-0.13.10.zsh`: 17 lines, sha256 06df8de7a0006ef2a675b5225b187029d09965875528dece5a1bc2e266fedc6d (pins the block sha;
  host built in two steps; `/bin/zsh -f`). Phrases: `APPROVE OPS 0.13.10 88a79e70`; undo `export OPS_UNDO=1`, then
  `APPROVE OPS 0.13.10 UNDO` (back to exactly 0.13.9).
- **Harness** `test-blocks-s30-0.13.10.zsh` (1053 lines, sha256 6f13dec946730a166cd76170d4969cbe396349ce75e1ed6313353f5a1fac948c) on the
  release zip: **312 passed, 0 failed**. Section 14 is the real path: the shipped 0.13.9 first, then 0.13.10 (only ops-web
  moves, the 0.13.10 stylesheet and script served), undo back to exactly 0.13.9, and the 0.13.9 undo still works. (The same
  harness also passed 312/0 on the first candidate, before the timer change.)
- **Final suite** from a clean `git archive` of 27d55f2, a fresh Python 3.13.18 venv with the pinned [test] extras (pytest 8.4.2,
  syrupy 4.8.0, pytest-textual-snapshot 1.1.0): ruff clean, mypy --strict clean; huddy-theme 88, ops-core 347, ops-agent 259,
  ops-collector 114, ops-tui 59, ops-web 511: **1378 passed, 0 skipped, 0 failed**. ops-agent passed on the third full run.
  In the first two full runs (load about 10 to 20, swap 0.00M) one test failed:
  `test_relocate_act_live.py::test_move_and_typed_move_back_over_thunderbolt`, where a bad move-back phrase was not refused.
  The same test passed alone and with its file, and the third full ops-agent run in the same venv passed 259/0.
  ops-agent and ops-core code and tests are unchanged since 0.13.9, which passed this test. A likely cause is that one of the
  test's "bad" phrases (`phrase[:-1] + "0"`) is the real phrase whenever its sha8 ends in 0. This is reported as open, not fixed
  (outside this round's ops-web scope). The latency test passed the first time.
- **Scans:** prepush_scan 0f11715..27d55f2 (6 new commits, identity David P. Rush): no new hits; gitleaks new 0 (tree 7,
  history 9, as the base); trufflehog 0 verified / 0 unverified (tree, history, new); licenses 8/8 MIT, David P. Rush. Release
  zip: gitleaks 1, the known false positive in paste-blocks/test-blocks.zsh; trufflehog 0/0.
- **Evidence:** `evidence/visual-0.13.10/` (INDEX.md, REVIEW.md). Card content under the panel: 0 at 1024x768, 1280x800,
  1440x900, 1680x1050 and 1920x1080, HUDdy and Slate, actions off and on, at rest and over the whole scroll. Control with 0.13.9's
  stylesheet: 78 hits (1440x900, actions on). The real Ops.app at 1440x900: actions off is pixel-identical to 0.13.9, and
  actions on has the panel after the cards.
- **Found while testing:** the first build pinned nothing in a background Ops.app window, because a hidden WKWebView gets no
  animation frames. cb9da1b runs the same check on a 120 ms timer as well. Ops.app then pinned as designed (evidence `appgeo/`).
- Swap 0.00M (+0M) at every step. No reboot this round (up since 7:30 PM ET). ops-tui: unchanged at 0.1.16 (paused,
  excluded). HUDdy theme files and Ops Web.app byte-identical. launchd map 48 entries.

GO.
