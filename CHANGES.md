# Ops Centre S17 0.8.0: Deploy card. CHANGES

- **Brief:** `Ops-Brief-S17-Deploy-Card.md`, sha256 `a2252505…e843` (verified at the start, 12:46 PM ET Nov 29).
- **Base:** S16.1 `v0.7.0` (`d1c1218`), copied read-only to `s17-deploy-card-0.8.0/` (base commit `97e97b6`; git
  history carried over, S16.1 evidence removed).
- **Run:** started 12:46 PM ET Nov 29 (start condition waived by David; up to 3 builders at once, NuzeHub Server 1.2.1
  and Second Brain 1.6.1 building in parallel and never touched). Interrupted once by infrastructure (~1:31 PM ET) and
  resumed from saved state; the interruption was not a fix round. Swap read 0.00M at every reading; weekly usage
  26.5% at the start, under 44% at every phase / fix-round gate.
- **Progress log:** `work/ops-s17-deploy-card/PROGRESS.md`. Everything ran on BotMachine only: the scratch deploy fleet
  (stub `brew` / `defaults` / `killall` in scratch HOMEs), throwaway HOMEs for the paste blocks, loopback test servers on
  checked-free ports (18917, 18918, 18927, 18928; pytest uses OS-picked ports). No other Mac was contacted; BotMachine's
  real Homebrew and real preferences were never changed; no `--real-fleet`.
- **Untouched:** huddy-theme 0.1.0 (wheel `ce859a8d…` and sdist `b6ea4062…` byte-identical), SSHush 1.1.2, every earlier
  tree and release file.

| package | version | change |
|---|---|---|
| huddy-theme | 0.1.0 | unchanged, byte-identical to S8 |
| ops-core | 0.8.0 | `ops_core.deploy`: `ops-deploy-inventory/1` and `ops-deploy-fleet/1` documents (refused, never shown, when they carry secret-like or private values); Brewfile parse / render; plans with sha256 and a phrase bound to it (`APPROVE BREWFILE`, `APPROVE BREW DIFF`, `APPROVE BREW INSTALL`, `APPROVE BREW CLEANUP`, `APPROVE SETTINGS`, `APPROVE THEMES`, `APPROVE UNDO`); `check_approval` (sha and phrase intact, preview-only refused, one ack per settings item, also for the Undo of a settings plan); `check_ops` (per-kind operation allowlist: a forged or mixed plan is refused, e.g. a cleanup uninstall inside an install plan); Undo plans with readable labels; settings allowlist (Dock, Finder, keyboard, trackpad, screenshots under `~/Pictures`, clock, Ghostty / btop theme) and the manual-only list (Full Disk Access, Screen Recording, FileVault, Firewall, Login Items); the vendored HUDdy Themes 1.1 pack (byte-for-byte, stored as `<name>.pack`, checked against `PACK.sha256`; not regenerated) and theme targets; example profiles `Brewfile.core`, `Brewfile.alphapro`, `settings-core.toml` |
| ops-agent | 0.8.0 | `ops_agent.deploy.DeployHost`: inventory (Homebrew via SSHush's brew module when available; settings via `defaults export <domain> -`; theme file hashes), dry runs (`brew bundle check`, `brew bundle cleanup` without `--force`, hash diff), apply with live output after an undo record (0600 in 0700) and a scrubbed 0600 journal, Undo; a cleanup whose dry run changed since the plan is refused ("preview again"); `ops-agent deploy {demo-fleet,inventory,plan,apply,undo-plan}` (`--fleet` scratch fleet, `--local` this Mac; imports kept off the sample hot path); `ops_agent.deploystub` (offline stub `brew` / `defaults` / `killall`) and `ops_agent.deployfix` (the scratch deploy fleet); the add-agent preview now names the wheels from the installed version (it said 0.7.0) |
| ops-collector | 0.8.0 | version only |
| ops-tui | 0.1.7 | dependency range only; snapshots changed for the version text only |
| ops-web | 0.8.0 | **Deploy card** in the tools band (`#deploy`): table at rest (Mac, Homebrew, Missing, Settings differ, Themes current, Checked in ET), row selection (`?drow=`, click / Enter), detail with Make Brewfile, Diff with, Install missing, Cleanup plan, Settings, Bring themes to current, Preview on <live Mac>; plan card with the dry run, per-item ack checkboxes, typed phrase, Execute (background thread, live output refreshed every second), Undo; live-fleet preview is preview only; observe-only MediaServer has no write verbs. New `POST /api/actions/ack` and `/undo` (Deploy plans only, else 404; Deploy off -> 503), every mutating verb CSRF + loopback gated. **/partial headroom:** the legend moved to the page shell (`#ops-root { display: contents; }`), the hidden action fields and the Keys host fields are built by the page script; same look |
| Ops.app | 0.8.0 | version only (ad-hoc signed, arm64) |

## Paste blocks (`paste-blocks/`, 25 blocks + `PASTE-BLOCKS.md`, `CHECKLIST.md`, `test-blocks.zsh`)

The S16.1 blocks for 0.8.0 (install into `venv-s17`, launchd, hostmap, opsact, smoke, kill, uninstall per Mac, fleet
drill) plus **`block-<mac>-deploy.zsh`** for AirHub, AlphaPro and AirClient, which David runs himself: the same
pre-check (`cd ~` first, Thunderbolt Bridge, Ollama, swap) inside `( set -e -o pipefail … )`, staging in
`${TMPDIR:-/tmp}`; first paste = read-only inventory + dry-run plan + phrase (nothing changes, plan saved 0600);
`OPS_TYPED='<phrase>'` (settings: plus `OPS_ACK=<every item id>`) applies exactly the saved plan and stops if the Mac
changed since the dry run; `OPS_DEPLOY_UNDO=1` dry-runs and then applies the Undo with its own phrase; cleanup is its own
plan; rerun with nothing to do says so. The 0.8.0 install over a 0.7.0 install keeps `venv-s161` and its link for
rollback; a rerun never records its own link as the rollback (the S16.1 rerun could leave a dangling link after
uninstall).

## Deviations

- **Collection path:** the Deploy inventory is read by ops-web's DeployBackend (scratch fleet) and by `ops-agent deploy
  inventory` (`--local`, the paste block); the ops-machine sample and the collector are unchanged (version only). There
  is no David-local `--deploy-inventory` reader in ops-web yet; the live-fleet preview uses the scratch stand-in
  inventory under the live Mac's name and is preview only.
- **Settings read with `defaults export <domain> -`** (one call per domain, parsed with plistlib) instead of one
  `defaults read` per key: same values, far fewer process starts.
- **Screenshot (2):** with a plan open the plan card replaces the card body (keeps `/partial` in budget), so "selected
  row with a plan and per-item acks" is two shots: `ops-web-deploy-selected-row-*` (selected row, dark text on the
  accent, pixel-checked) and `ops-web-deploy-selected-settings-plan-acks-*` (that row's settings plan, 8 of 9 acked).
- **Paste-block scratch labels** stay in the `.s161test-xxxx` form, the only scratch form `ops-agent launchd` accepts.
- **Version pin follow-through outside Deploy:** the add-agent preview's wheel names (machineact) now follow the
  installed version; the S16.1 carry-forwards were otherwise not touched.
- **pip from PyPI:** the install block resolves third-party dependencies from PyPI; the Ops wheels come from the zip.

## Verification

- **Rounds:** one attempt (dev check 1: 799 passed / 18 failed: TUI snapshot version text, a sample hot-path import, a
  word scan in ops-core), fix round 1 (141 targeted / 1 failed: vendored pack text scanned as source), fix round 2 (ruff
  0, mypy 0, **817 passed / 0 failed**; evidence; paste-block harness 433 / 0 after two harness-only corrections). Both
  fix rounds are used.
- **Final suite** (fresh Python 3.13 venv from the `dist/` wheels with their `[test]` extra, run on the exact tree that
  was then committed and tagged): ruff 0, mypy --strict 0 (87 files), 16 TUI snapshots, **pytest 816 passed, 1 skipped,
  0 failed** of 817 collected (huddy-theme 59, ops-agent 219, ops-collector 23, ops-core 319, ops-tui 29, ops-web 168).
  The skip is `test_deploy.py:56`, which needs an SSHush 1.1.2 python (`OPS_SSHUSH_PYTHON`) that the fresh wheel venv
  does not set; it passed in fix round 2. Wheel hashes: `dist/*.sha256`.
- **New tests** (`test_core_deploy.py` 29, `test_deploy.py` 18, `test_deploy_web.py` 19) fail on the 0.7.0 wheels (3
  collection errors: no `ops_core.deploy` / `ops_agent.deploy`) and pass on 0.8.0 (`evidence/new-tests-on-0.7.0.txt`).
- **HTTP:** `/partial` at rest 25,490 B; largest with a Deploy row or plan open 27,366 B (limit 30,720 B, headroom
  3,354 B; S16.1: 28,667 B); same look (`evidence/partial-recovery-ab.txt`: max channel delta 1); plan, ack, approve,
  execute, cancel, undo all 403 without CSRF / cookie or with a foreign Origin / Host, 405 on GET; `0.0.0.0` refused
  naming 0.8.0; no `#ffffff`.
- **Ops.app 0.8.0:** ad-hoc signed arm64, codesign verify ok; FCP 72 ms; main RSS ~101 MB (< 150 MB).
- **Paste blocks:** `test-blocks.zsh` 433 passed / 0 failed against the release zip: fresh install, rerun, upgrade from
  the 0.7.0 zip with rollback, and the Deploy block on stubs (dry run, wrong phrase, install, rerun, cleanup plan,
  settings acks + Undo, stale-plan stop, themes + Undo).

GO
