# Verify, Ops Centre 0.14.1 (Dec 7, 2026, ET)

- **Tree:** `s32-fixes-0.14.1`, branch release-0.14.1 from 743d8ab (v0.14.0). Commits:
- 87eb582 allowlist: map item 5/7/10/2 control inventory, card-height cascade and page growth (gate gaps, no code change)
  - 005c433 paste blocks (wrapper 0.14.1), docs, CHECKLIST-0.14.1, ALLOWLIST-0.14.1
  - 2f575c1 dist: ops-web 0.14.1, ops-agent 0.11.4 (wheels, sdists, sha256)
  - 0411da5 Ops Centre 0.14.1 (O1.1): the 14 approved fixes; ops-web 0.14.1, ops-agent 0.11.4, Ops.app 0.12.2; block, harness and tests
  - 8fa9b2c paste blocks (wrapper 0.14.1), docs, CHECKLIST-0.14.1, ALLOWLIST-0.14.1
  - f88b7de dist: ops-web 0.14.1, ops-agent 0.11.4 (wheels, sdists, sha256)
  - cfba1b4 Ops Centre 0.14.1 (O1.1): the 14 approved fixes; ops-web 0.14.1, ops-agent 0.11.4, Ops.app 0.12.2; block, harness and tests
  - 200dcdf dist: ops-web 0.14.1, ops-agent 0.11.4 (wheels, sdists, sha256)
  - cad1342 Ops Centre 0.14.1 (O1.1): the 14 approved fixes; ops-web 0.14.1, ops-agent 0.11.4, Ops.app 0.12.2; block, harness and tests
  - ca51fd9 paste blocks (wrapper 0.14.1), docs, CHECKLIST-0.14.1, ALLOWLIST-0.14.1
  - 7163fc5 dist: ops-web 0.14.1, ops-agent 0.11.4 (wheels, sdists, sha256)
  - dd2789b Ops Centre 0.14.1 (O1.1): the 14 approved fixes; ops-web 0.14.1, ops-agent 0.11.4, Ops.app 0.12.2; block, harness and tests
  - 7ead6b6 paste blocks (wrapper 0.14.1), docs, CHECKLIST-0.14.1, ALLOWLIST-0.14.1
  - 33469dc dist: ops-web 0.14.1, ops-agent 0.11.4 (wheels, sdists, sha256)
  - dfc6104 Ops Centre 0.14.1 (O1.1): the 14 approved fixes; ops-web 0.14.1, ops-agent 0.11.4, Ops.app 0.12.2; block, harness and tests
  Author David P. Rush <davidprush@gmail.com>, MIT, no remote, nothing pushed.
- **Zip:** `releases/ops-centre-s32-0.14.1.zip`, 417 files (MANIFEST.sha256), sha256 d86a5d21fb5c1a96f7edbcd713f9f388f3186c7ffd3b8e1ed96217c51083d2ed.
  New in `dist/`: ops-web 0.14.1, ops-agent 0.11.4; app/Ops.app 0.12.2 (icon byte-identical, codesign verified).
- **Block** `block-ops-0.14.1.zsh`: 639 lines, sha256 5bff40e5e449e760eb5d25c7b48105a5c47cbdd78fdc70455fae9d3e4691c4f8, `!` 0, `#` lines
  0. **Wrapper** sha256 90ef21f1ee0c77f10245b5e1799a1512f3a0c132857be7be80dd98710b933b4a.
- **Block harness** `test-blocks-s32-0.14.1.zsh` (sha256 70c5ee3d13a6f857f2880940ed2fe5d74d2aa60996c29e6be318ba67fe98c7fc): **test-blocks-s32-0.14.1: 417 passed, 0 failed**. Section 17: the shipped 0.14.0, then
  0.14.1, undo back to exactly 0.14.0, then 0.14.0's own undo.
- **Final suite** (clean git archive, wheels, fresh Python 3.13 venv):
  - commit: 005c433; files extracted: 2455
  - Python 3.13.18
  - ruff_rc=0
  - mypy_rc=0
  - huddy-theme | pytest: 88 passed in 0.16s
  - ops-core | pytest: 361 passed in 1.09s
  - ops-agent | pytest: 280 passed in 204.52s (0:03:24)
  - ops-collector | pytest: 132 passed in 54.27s
  - ops-tui | pytest: 58 passed, 1 deselected in 11.77s
  - ops-web | pytest: 575 passed, 3 skipped in 174.85s (0:02:54)
- **Harness run-all:** [notice] To update, run: /Users/Shared/GrokProjects/opscentre-harness/venvs/0.14.1-9b1f1fb1/bin/python -m pip install --upgrade pip / opscentre-harness opscentre-0.14.1: PASS (9 pass, 0 fail/error, 0 not-run)
- **Accepted-baseline gate:** [ 519.2s] PASS  (2864 differences, 0 UNMAPPED; 0 behaviour fails; 0 interaction fails) -> /Users/Shared/GrokProjects/ops-centre/work/ops-s32-0.14.1/baseline-gate-out/REPORT.md  [519s]
- **Scans:**
  - prepush rc=0
  - head 005c433 new commits 14 identity ['David P. Rush <davidprush@gmail.com> | David P. Rush <davidprush@gmail.com>']
  - new_commits hits {'mac-address': 16, 'host-key-fingerprint': 4}
  - gitleaks tree/history/new/base 10 12 2 10
  - trufflehog tree/history/new {'verified': 0, 'unverified': 0} {'verified': 0, 'unverified': 0} {'verified': 0, 'unverified': 0}
  - licenses 8 8 8 [] largest blob 1665864
  - gitleaks zip rc=1
  - gitleaks zip findings 4 {('test-blocks.zsh', 'generic-api-key'): 1, ('test-blocks-s31-0.14.0.zsh', 'generic-api-key'): 1, ('test-blocks-s32-0.14.1.zsh', 'generic-api-key'): 2}
  - trufflehog zip verified 0 unverified 0
- **Evidence:** `evidence/visual-0.14.1/` (REVIEW.md, drift JSON, text diff, theme click-through logs, crops).
