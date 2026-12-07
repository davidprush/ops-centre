# Verify, Ops Centre 0.14.2 (Dec 7, 2026, ET)

- **Tree:** `s33-fixes-0.14.2`, branch release-0.14.2 from e1f8b6d (v0.14.1). Commits:
- 48962ba dist: ops-web 0.14.2 (wheel, sdist, sha256)
  - 6bbb689 Ops Centre 0.14.2 (item 16): cards keep their last good content and nothing moves after a reload or refresh; ops-web 0.14.2; block, harness and refresh-stability test
  - 0cd7af4 dist: ops-web 0.14.2 (wheel, sdist, sha256)
  - 5750db2 Ops Centre 0.14.2 (item 16): cards keep their last good content and nothing moves after a reload or refresh; ops-web 0.14.2; block, harness and refresh-stability test
  - 32073ed paste blocks (wrapper 0.14.2), docs, CHECKLIST-0.14.2, ALLOWLIST-ITEM16-0.14.2
  - 4d78ec7 dist: ops-web 0.14.2 (wheel, sdist, sha256)
  - 5ae00da Ops Centre 0.14.2 (item 16): cards keep their last good content and nothing moves after a reload or refresh; ops-web 0.14.2; block, harness and refresh-stability test
  Author David P. Rush <davidprush@gmail.com>, MIT, no remote, nothing pushed.
- **Zip:** `releases/ops-centre-s33-0.14.2.zip`, 425 files (MANIFEST.sha256), sha256 7621269acebcb8aed3ba16d024a69b2d35f7f3aaccc4c5b8903647cd4b886376.
  New in `dist/`: ops-web 0.14.2 only. Ops.app 0.12.2 and every other dist file byte-identical to 0.14.1 (codesign verified).
- **Block** `block-ops-0.14.2.zsh`: 640 lines, sha256 4ab16d8c5b66799511dad1495f76850a2b4784d586c4f5f444b6de2cb6687bd8, `!` 0, `#` lines
  0. **Wrapper** sha256 3851362e5d5afaf8f76173d2807b2fa27cd8f11a856a1202e87f723ab9e5fb4c.
- **Block harness** `test-blocks-s33-0.14.2.zsh` (sha256 bdede7498c449569c5798d1dd0aec2197d587435e0eab9d9e6e67450272433f2): 454 PASS, 0 FAIL, test-blocks-s33-0.14.2: 454 passed, 0 failed. Section 18: the shipped 0.14.1, then
  0.14.2, undo back to exactly 0.14.1, then 0.14.1's own undo.
- **Refresh-stability (ours):** 0.14.1 FAIL (2 reloads: lost 6–19 frames, worst 101–180 px). 0.14.2 PASS (20 reloads, 12/12 combos, 0 moved, 0 lost, CLS 0).
- **Final suite** (clean git archive, wheels, fresh Python 3.13 venv):
  - commit: 48962ba; files extracted: 2589
  - Python 3.13.18
  - ruff_rc=0
  - mypy_rc=0
  - huddy-theme | pytest: 88 passed in 0.16s
  - ops-core | pytest: 361 passed in 1.07s
  - ops-agent | pytest: 280 passed in 209.21s (0:03:29)
  - ops-collector | pytest: 132 passed in 53.84s
  - ops-tui | pytest: 58 passed, 1 deselected in 11.73s
  - ops-web | pytest: 578 passed, 4 skipped in 175.36s (0:02:55)
- **Harness run-all:** [notice] To update, run: /Users/Shared/GrokProjects/opscentre-harness/venvs/0.14.2-db761a75/bin/python -m pip install --upgrade pip / opscentre-harness opscentre-0.14.2: PASS (9 pass, 0 fail/error, 0 not-run)
- **Accepted-baseline gate:** [1580.4s] refresh-stability: FAIL refresh-stability: 24 combos, 24 failed, 0 errors / [1580.4s] FAIL  (125 differences, 107 UNMAPPED; 0 behaviour fails; 11 interaction fails) -> /Users/Shared/GrokProjects/ops-centre/work/ops-s33-0.14.2/baseline-gate-out/REPORT.md  [1580s]
- **Scans:**
  - prepush rc=0
  - head 48962ba new commits 7 identity ['David P. Rush <davidprush@gmail.com> | David P. Rush <davidprush@gmail.com>']
  - new_commits hits {'host-key-fingerprint': 7}
  - gitleaks tree/history/new/base 13 15 3 12
  - trufflehog tree/history/new {'verified': 0, 'unverified': 0} {'verified': 0, 'unverified': 0} {'verified': 0, 'unverified': 0}
  - licenses 8 8 8 [] largest blob 1665864
  - gitleaks zip rc=1
  - gitleaks zip findings 7 {('test-blocks.zsh', 'generic-api-key'): 1, ('test-blocks-s31-0.14.0.zsh', 'generic-api-key'): 1, ('test-blocks-s33-0.14.2.zsh', 'generic-api-key'): 3, ('test-blocks-s32-0.14.1.zsh', 'generic-api-key'): 2}
  - trufflehog zip verified 0 unverified 0
- **Evidence:** `docs/REVIEW-0.14.2.md`, `ALLOWLIST-ITEM16-0.14.2.json`, refresh results in `work/ops-s33-0.14.2/rs/`, gate report in `work/ops-s33-0.14.2/baseline-gate-out/`.
