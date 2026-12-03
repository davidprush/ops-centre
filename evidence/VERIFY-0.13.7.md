# Ops Centre 0.13.7: what was checked here (3 Dec 2026, ET; BotMachine only, no other Mac contacted)

Branch release-0.13.7 from ca30951 (v0.13.6, which was not touched). Annotated tag v0.13.7, no remote.

What moves: ops-agent 0.11.2, ops-collector 0.13.6, ops-web 0.13.7 and Ops.app 0.12.0. What stays byte-identical to
0.13.6: ops-core 0.11.0, huddy-theme 0.2.1 (all HUDdy files), Ops Web.app (the Local Network helper) and ops-tui 0.1.16.

**ops-tui is paused by David (3 Dec, 1:00 PM ET).** Item 1 is dropped. ops-tui's source, version and dist are
byte-identical to v0.13.6. The one change under its folder is a single test line that pins the ops-agent version
(0.11.1 → 0.11.2).

## Results
- **Final suite:** run from a clean `git archive` of f0f7a01 (1141 files; wheels built inside the archive) in a fresh
  Python 3.13 venv with the pinned [test] extras: pytest 8.4.2, syrupy 4.8.0, pytest-textual-snapshot 1.1.0, mypy 2.4.1.
  - ruff: all checks passed. mypy --strict: no issues in 105 source files.
  - pytest: huddy-theme 88, ops-core 347, ops-agent 241 (16 skipped, 2 failed), ops-collector 114, ops-tui 59, ops-web
    487 (7 skipped). Total **1336 passed, 23 skipped, 2 failed**.
  - The 23 skips are the known swap gate: the live relocation drills need host swap at 0.00 MB.
  - **The 2 failures are timing tests in `test_fast_sample.py`. The box's load average was 30-55 from other bots' jobs.**
    - On a retry of ops-agent, `test_one_shot_cpu_never_sleeps…` passed (242 passed, 16 skipped, 1 failed).
      `test_cold_and_warm_latency` failed again.
    - A side-by-side run under the same load, alternating three times, failed the same 0.25 s bar for both agents.
      The 0.11.1 agent (from the v0.13.6 wheel) had cold medians of 0.401, 0.403 and 0.401 s. The 0.11.2 agent had
      0.413, 0.419 and 0.418 s.
    - So the failure comes from the load, not the code. 0.11.2 costs about 15 ms per cold sample: it now reads the
      mount table for the drives fix.
    - The CPU probe code has not changed since ca30951.
  - The tag adds only this file to f0f7a01.
- **Harness** `test-blocks-s30-0.13.7.zsh` (sha256 887213054fe6011702695db0a46ce76f9711eabd20487a8a4a1e74e22c62b3e3,
  798 lines): **210 passed, 0 failed**, run from the extracted release zip. It covers:
  - upgrade paths from 0.12.3 and 0.13.0-0.13.6, then 0.13.6 → 0.13.7 and undo back to 0.13.6;
  - ops-app.json (8090 on AirHub, 8091 on AlphaPro and AirClient, absent after undo);
  - the Thunderbolt-first route in the collector and in the web mirror (no addresses printed);
  - the Local Network re-check after a late Allow;
  - the pre-check printed once, with no doubled slash in any path;
  - helper identity against the 0.13.6 zip.

  Earlier runs, on the zip before the harness-only fixes:
  - Run 1 had 207 passed and 3 failed:
    - an undo healthz was checked 2 s after the undo;
    - a stale tcc-prompts let the clicker allow at once;
    - tmcheck.py had been written by the retired section 9.
  - Run 2 had 207 passed and 3 failed: the fixture cache aged past stale-after under load.
  - All of these were fixed in the harness only (commits 8dee18c and 34b175a). The block did not change.
- **Release zip** `ops-centre-s30-0.13.7.zip`: sha256 53953e39faf884fa6c9c87450d4ed384120769f7cfb705bda41c18057b57cb46,
  6,860,336 bytes, 356 files plus MANIFEST.sha256. Every file in the zip except the MANIFEST is byte-identical to the
  tree. The zip leaves out tests, evidence/ and RESUME-NOTES.md, as in every earlier release.
- **Block** `block-ops-0.13.7.zsh`: sha256 39c2d27af4d833cbd40b4bc6e2aa9975a11551b41f99c04700b19cb021d936d5, 608 lines,
  no `!`.
- **Wrapper** `wrapper-ops-0.13.7.zsh`: sha256 11485db31d2744f4095a47dd841a5f06ae93ca20f7bc205e0db1d2285de8b7a8,
  17 lines. It pins the block sha and has no pre-check of its own (the block's prints once).
- **Scans:**
  - prepush_scan over ca30951..f0f7a01 (7 new commits, identity David P. Rush): gitleaks_new 0 (tree 7, history 9,
    the same as the base); trufflehog 0 verified and 0 unverified across tree, history and new commits; no new hits;
    licenses 8/8 MIT, David P. Rush.
  - Release zip: gitleaks 1, the known false positive in paste-blocks/test-blocks.zsh, as in 0.13.5 and 0.13.6.
    trufflehog 0/0.
- **Visual evidence:** in evidence/visual-0.13.7/ (INDEX.md, REVIEW.md; 378 files).
  - 84 page PNGs and 162 tile PNGs, HUDdy and Slate, at 1024, 1280 and 1440 px.
  - 0 mid-word breaks, 0 #ffffff, one heading style per page, 0 text below 4.5:1, no horizontal scroll, no clipping,
    0 misaligned cards.
  - Computer actions with a scratch fleet: 4 dry-run tags, 0 stray '·', one Preview plan per action.
  - The real Ops.app 0.12.0 was launched online (HUDdy and Slate) and offline (HUDdy local view).
  - A control run with 0.13.6's CSS shows 2-3 mid-word breaks per page and 2 heading styles: the faults David saw.
- **Swap:** the baseline was 1104.25 MB through harness3, then 1218.56 MB (+114 MB over the session, all jobs included).
  Every step check was at +0 MB against its own baseline. It never reached the +300 MB or 1536 MB halt lines.

## Not verified here
- Real Macs: AirHub, AlphaPro and AirClient are fixtures in the harness, so the real Thunderbolt bridge, the real
  Local Network prompt and the real SSD mount are untested.
- The 0.25 s agent latency bar on a quiet box: rerun `pytest packages/ops-agent/tests/test_fast_sample.py` when the
  load is low.
