# Verify, Ops Centre 0.14.0 (Dec 5, 2026, ET)

- **Tree:** `s31-fixes-0.14.0`, branch release-0.14.0 from c26b8cd (v0.13.11). Commits:
- c100530 dist: ops-web 0.14.0, ops-core 0.11.2, ops-collector 0.13.8 (wheels, sdists, sha256)
  - 8188c0f ops-web: fingerprint cell drops its break opportunity from 1280 px (one line, as 0.13.11)
  - 7bbeac5 dist: ops-web 0.14.0, ops-core 0.11.2, ops-collector 0.13.8 (wheels, sdists, sha256)
  - d0481ba ops-web render.py: split the afail line (ruff E501)
  - 63426c6 dist: ops-web 0.14.0, ops-core 0.11.2, ops-collector 0.13.8 (wheels, sdists, sha256)
  - 8155c73 CHANGES: R4 and R5 (check 8, check 9)
  - ef65104 ops-web 0.14.0 r2 (Harness check 8): a failed health read wraps in full; the fingerprint cell stays on one line from 1280 px; ship ops-agent tests in the release zip (check 9)
  - 3dec6ed paste blocks: block harness pass 2 fixes (hostpin --host=, collector line keeps the Time Machine wording, icon check on Ops.app 0.12.1); wrapper and docs
  - 5e29b09 docs and paste blocks: 0.14.0 wrapper, CHANGES, README, checklist, block harness
  - 90ca593 dist: ops-web 0.14.0, ops-core 0.11.2, ops-collector 0.13.8 (wheels, sdists, sha256)
  - f6b47a4 Ops Centre 0.14.0: close the 17 Brainstorm defects (BotMachine ops-read login and stale alerts, one status source, swap limits, keys/deploy refresh, models route, themes, layout) and review fixes R1-R3
  then the evidence commit; annotated tag `v0.14.0`. Author and committer David P. Rush <davidprush@gmail.com>, MIT, no
  remote, nothing pushed.
- **Zip:** `releases/ops-centre-s31-0.14.0.zip`, 7233151 bytes, 404 files (MANIFEST.sha256), sha256 70eb9d7e358d1b5aa585b2a880f9d731988ba70762430a732cb6e80e0c456418.
  New in `dist/`: ops-web 0.14.0, ops-core 0.11.2, ops-collector 0.13.8; app/Ops.app is 0.12.1 (AppIcon.icns and
  Assets.car byte-identical to 0.12.0, codesign verified); every other dist file and Ops Web.app as in 0.13.11.
- **Block** `paste-blocks/block-ops-0.14.0.zsh`: 638 lines, sha256 e4607cac0fe777fc94e78634e5f196af0d505fe77e53664caab6ccec0f6fc93d, `!` count 0,
  `#` lines 0; opens `( set -e -o pipefail` / `cd ~`, stages in `${TMPDIR:-/tmp}` without the trailing slash.
  **Wrapper** `wrapper-ops-0.14.0.zsh`: sha256 f51abb1669287b626b68c53603ab7910fc784690286c650fd7104ea891b41080 (pins the block sha, host on two lines, `/bin/zsh -f`).
  Phrases: `APPROVE OPS 0.14.0 <first 8 of the zip sha>`; undo `export OPS_UNDO=1`, then `APPROVE OPS 0.14.0 UNDO`.
- **Block harness** `test-blocks-s31-0.14.0.zsh` (sha256 e2bdb1f83842e5276fd29f6105488c5ec2b01bf56811286451f703e011761829) on the release zip: **test-blocks-s31-0.14.0: 381 passed, 0 failed**.
  Section 16 is David's real path: the shipped 0.13.11 first, then 0.14.0, undo back to 0.13.11, and 0.13.11's own undo.
  The first candidate gave test-blocks-s31-0.14.0: 378 passed, 3 failed: the hostpin line's `--host "$...` read as a host variable to the
  no-wildcard-bind check (now `--host=...`), the collector line had lost the Time Machine wording the check looks for,
  and the AirHub icon check still expected Ops.app 0.12.0. Fixed in the block and its generators; no code change.
- **Final suite** from a clean `git archive`, wheels built there, fresh Python 3.13 venv with the pinned [test] extras
  (ops-tui runs without `test_versions_and_about`, which pins older package versions; ops-tui 0.1.16 is paused):
  - commit: c100530; files extracted: 2249
  - Python 3.13.18
  - ruff_rc=0
  - mypy_rc=0
  - huddy-theme | pytest: 88 passed in 0.16s
  - ops-core | pytest: 361 passed in 1.16s
  - ops-agent | pytest: 269 passed in 204.72s (0:03:24)
  - ops-collector | pytest: 132 passed in 54.42s
  - ops-tui | pytest: 58 passed, 1 deselected in 11.74s
  - ops-web | pytest: 553 passed in 173.72s (0:02:53)
- **Defect 1 against the real BotMachine:** on BotMachine as grokbot, the collector tests drive the real /usr/bin/ssh,
  /usr/sbin/sshd (scratch members on 127.0.0.1, BotMachine's own authorized_keys untouched) and ssh-keyscan, through a
  forced `ops-agent read-only` like BotMachine's ops-read line (`test_check_reaches_botmachine_as_grokbot_through_the_forced_command`)
  and `ssh-keyscan` for the host-key pin; the captured BotMachine replies (`tests/fixtures`) are real. The live read
  with David's ops-read key happens on AirHub in the block's `collector check` step (the private key is only on David's
  Macs); stale key and link alerts clear after the first fresh read (`test_stale_key_alert_clears_after_a_fresh_success`).
- **Harness** (`opscentre-harness bin/run-all`, own `bm-gate --exclusive`): [notice] To update, run: /Users/Shared/GrokProjects/opscentre-harness/venvs/0.14.0-fa854e47/bin/python -m pip install --upgrade pip / opscentre-harness opscentre-0.14.0: PASS (9 pass, 0 fail/error, 0 not-run)
- **Scans:**
  - prepush rc=0
  - head c100530 new commits 11 identity ['David P. Rush <davidprush@gmail.com> | David P. Rush <davidprush@gmail.com>']
  - new_commits hits {'path-/Users/grokbot': 2, 'host-key-fingerprint': 7}
  - gitleaks tree/history/new/base 8 10 1 9
  - trufflehog tree/history/new {'verified': 0, 'unverified': 0} {'verified': 0, 'unverified': 0} {'verified': 0, 'unverified': 0}
  - licenses 8 8 8 [] largest blob 1665864
  - gitleaks zip rc=1
  - gitleaks zip findings 2 {('test-blocks.zsh', 'generic-api-key'): 1, ('test-blocks-s31-0.14.0.zsh', 'generic-api-key'): 1}
  - trufflehog zip verified 0 unverified 0
- **Evidence:** `evidence/visual-0.14.0/` (web 3 sizes x HUDdy/Slate x actions off/on, top and full page, Models plan and
  Grok Bot pages, real Ops.app 0.12.1 at 1440x900 in `app/`, the first pass in `first-pass/`, REVIEW.md with 8 findings and the drift check,
  all fixed). Swap 0.00M at every step (PROGRESS.md).
