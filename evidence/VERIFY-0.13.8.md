# Ops Centre 0.13.8: what was checked here (3 Dec 2026, ET; BotMachine only, no other Mac contacted)

Branch release-0.13.8 from 088f765 (v0.13.7, which was not touched). Annotated tag v0.13.8, no remote.

What moves: ops-web 0.13.7 → 0.13.8, nothing else. Byte-identical to 0.13.7: ops-core 0.11.0, ops-agent 0.11.2,
ops-collector 0.13.6, huddy-theme 0.2.1 (all HUDdy files), ops-tui 0.1.16 (paused, excluded), Ops.app 0.12.0 and
Ops Web.app (the Local Network helper).

## Results
- **Final suite:** run from a clean `git archive` of 259c200 (1370 files; wheels built inside the archive) in a fresh
  Python 3.13 venv with the pinned [test] extras: pytest 8.4.2, syrupy 4.8.0, mypy 2.4.1.
  - ruff: all checks passed. mypy --strict: no issues in 105 source files.
  - pytest: huddy-theme 88, ops-core 347, ops-agent 242 (16 skipped, 1 failed), ops-collector 114, ops-tui 59, ops-web
    493 (7 skipped): 1343 passed, 23 skipped, 1 failed.
  - **The 1 failure was the timing test `test_cold_and_warm_latency`: cold median 0.2526 s against the 0.25 s bar, with
    the box's load average at about 21 from other bots' jobs.** The one retry of ops-agent in the same venv (load about 9)
    passed: 243 passed, 16 skipped. With it the total is **1344 passed, 23 skipped, 0 failed**. ops-agent is unchanged from
    0.13.7 (0.11.2, byte-identical wheel).
  - The 23 skips are the known swap gate: the live relocation drills need host swap at 0.00 MB.
  - An earlier run on 11a7e6b (same source; only three evidence tool lines differ) gave the same 1344 passed, 23 skipped,
    0 failed. The tag adds only this file to 259c200.
- **Harness** `test-blocks-s30-0.13.8.zsh` (sha256 4d381a958c2246c890bbfacbf6d8128d494b43fce5d411caf7a8425d7ffcae7c,
  883 lines): **244 passed, 0 failed** on the first run, from the extracted release zip. It covers:
  - every earlier upgrade path (0.12.3, 0.13.0-0.13.6), now ending on 0.13.8; the shipped 0.13.6 straight to 0.13.8;
  - section 12, David's real path: the shipped 0.13.7 on AirHub, AlphaPro and AirClient, then 0.13.8 (only `ops_web-0.13.8`
    installs: no ops-agent, ops-collector, ops-core, huddy-theme or ops-tui), the 0.13.8 stylesheet and the amber key alert
    served, a rerun with nothing to install, undo back to exact 0.13.7 (healthz 0.13.7, ops-app.json 8090/8091 put back),
    and the 0.13.7 undo still working afterwards;
  - the zip: only ops-web is new in dist against the shipped 0.13.7 zip, Ops.app 0.12.0 and Ops Web.app byte-identical.
- **Release zip** `ops-centre-s30-0.13.8.zip`: sha256 9bda903eb1f55e9e8ea0c1a252cd0039dc3e10f8eb5d50dae68c3371cd830fa3,
  6,905,804 bytes, 361 files plus MANIFEST.sha256 (built at 8dbbcfc; the later commits touch only evidence/, which the
  zip leaves out, with tests and RESUME-NOTES.md).
- **Block** `block-ops-0.13.8.zsh`: sha256 c497664126f6eb5cc7e61702f3992498ed9f385394b3b1ee7273c7f6ae6b72a2, 609 lines,
  no `!`, opens with `( set -e -o pipefail` then `cd ~`, staging in `${TMPDIR:-/tmp}` with the trailing `/` stripped.
- **Wrapper** `wrapper-ops-0.13.8.zsh`: sha256 d21ef4fff179d4cad89fbecf9e729e96eb074dfeb4b2029f3938417e8eb43f83,
  17 lines, pins the block sha, host built in two steps, `/bin/zsh -f`, no `!`.
- **Scans:** prepush_scan over 088f765..259c200 (4 new commits, identity David P. Rush): no new hits; gitleaks_new 0
  (tree 7, history 9, the same as the base); trufflehog 0 verified and 0 unverified across tree, history and new commits;
  licenses 8/8 MIT, David P. Rush. Release zip: gitleaks 1, the known false positive in paste-blocks/test-blocks.zsh (as
  in 0.13.5-0.13.7); trufflehog 0/0. (A first scan flagged a home-folder path in three evidence scripts; they now read it
  from `$HOME`, and the unpushed evidence commit was redone.)
- **Visual evidence:** evidence/visual-0.13.8/ (INDEX.md, REVIEW.md; 222 files).
  - Fix 1: the key-not-installed row is `alert warn` / **Warn** on all 40 captures, though the state stores it red.
  - Fix 2: geometry sweep, 0 buttons crossing the bottom edge over 2,438 scroll positions (HUDdy and Slate, 1024/1280/1440,
    actions off and on); the first try (button row only sticky) had 200. The real Ops.app window (1440x900) matches the
    headless capture (mean difference 2.9-3.4 of 255).
  - Fix 3: "Second Brain Wikipedia library" in full on two lines at five columns, 0 cut names; the 0.13.7-CSS control
    cuts it at 1280, 1440 and 1680.
  - 0 mid-word breaks, 0 #ffffff, 0 text below 4.5:1, no horizontal scroll, no clipping, 0 page errors.
- **Swap:** baseline 1218.56 MB at the start; 1296.12 MB from the harness onwards (+77.6 MB, all jobs on the box
  included). Never near the +300 MB or 1536 MB halt lines.

## Not verified here
- Real Macs: AirHub, AlphaPro and AirClient are fixtures in the harness. The look on David's own fleet data is
  modelled by the `review` state.
