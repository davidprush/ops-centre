# Ops Centre S13 0.3.0: relocation engine (dry-run only) + Relocation Pipeline card. CHANGES

- **Brief:** `Ops-Brief-S13-Relocation-DryRun.md`, sha256 `dbe789b2dc0c434d47b2e22c8ca4fab70cf19a3e67f64998224c18257b18028a` (verified).
- **Base:** `s12-models-0.2.0/`, copied read-only to `s13-relocate-0.3.0/` (caches left out, evidence emptied). `s12-models-0.2.0/`,
  the earlier work trees and every existing release zip were not modified (checked against sha256 lists taken before the work).
- **Progress log:** `work/ops-s13-relocate/PROGRESS.md`. Everything ran on BotMachine only. The engine moved data only between
  isolated fake HOMEs of a loopback fake fleet; no other Mac was contacted.

| package | version | change |
|---|---|---|
| huddy-theme | 0.1.0 | unchanged, wheel and sdist byte-identical to S8 (`ce859a8d…`) |
| ops-core | 0.3.0 | relocation engine (`ops_core.relocate`), `ops-reloc-plan/1` and `ops-reloc-event/1` schemas |
| ops-agent | 0.3.0 | dry-run fake fleet (`ops_agent.relocfleet`), `ops-agent relocate …` |
| ops-collector | 0.1.2 | dependency range only (`ops-core>=0.1.1,<0.4`) |
| ops-tui | 0.1.2 | dependency range only (`ops-core` / `ops-agent` `<0.4`); snapshots changed for the version text only |
| ops-web | 0.3.0 | Relocation Pipeline card (replaces the S8 placeholder strip) |
| Ops.app | 0.3.0 | version only (same window, same signing) |

## New

### ops-core 0.3.0: the §5.8 relocation engine (backwards compatible with every 0.2.x caller)

- **Plan** (`ops-reloc-plan/1`): role, source, target, data paths, file and byte counts, secret-pattern files excluded
  (count only), requirement checks, client switches, estimated downtime and a SHA-256 over the plan (the hash, the
  approval phrase and the creation time are left out of the hash). Includes the SHA-256 of the source data tree.
- **Typed approval:** exactly `APPROVE MOVE <role> <target> <plan sha256[:8]>`, bound to the plan hash **and** the
  source-tree hash, valid 15 minutes. It expires when the plan changes, when the source data changes or when it is too old.
- **Eight steps, each with its own rollback:** 1 check target, 2 pre-sync, 3 stop source, 4 final sync + checksum,
  5 start on target, 6 health check (readiness + smoke), 7 switch clients, 8 freeze source. A failure or a step timeout
  at step k undoes steps k…1 in reverse and then verifies the rollback (source up, clients back, target clean). A link
  drop that stops the rollback reaching the target gives a red **needs attention** result: the source is restarted
  and the recovery steps are listed.
- **Hard locks:** a driver that is not dry-run is refused; every real fleet host id (AirHub, AlphaPro, AirClient,
  MediaServer, BotMachine) and every non-loopback address is refused; hosts must be named `fake-*` on loopback;
  `pinned-*` (and any non-service) roles and observe-only targets are refused; data outside the host HOME, or on the
  host's Work SSD mount for a role whose app does not declare `uses_work_ssd`, is refused (no app id is special-cased).
- **One move at a time** across the fleet (`move.lock`, created with `O_EXCL`); a second move is refused and journalled.
- **Journal:** JSONL `ops-reloc-event/1`, file mode 0600 in a 0700 folder, every event scrubbed and schema-checked.
- **Secrets:** files matching the secret patterns (any path component, case-insensitive, plus a role's own excludes) are
  never copied; a secret-pattern file that still reaches staging fails the step. Values never reach the journal or UI.
- **The source is never deleted:** step 8 freezes it; *Move back* restores it (target data is moved aside, not
  deleted); *Finalise* needs its own typed phrase and still keeps the source copy.
- **Batch merge:** one approval per role; the first failure rolls that role back and pauses the rest.

### ops-agent 0.3.0

- `ops_agent.relocfleet.FakeFleet`: fake hosts as isolated HOMEs on one Mac, reached over loopback only; rsync with
  `--files-from` and excludes (Python copy fallback), fake services with state files, a real loopback HTTP smoke check,
  and fault injection (fail, timeout, link-drop, link-blip, not-ready) per step and role. `dry_run` is always true.
- `ops-agent relocate {demo-fleet,plan,run,move-back,finalise,merge,status,export}`. Refusals exit 3.
  `export` writes the `ops-relocation-view/1` file the card reads.

### ops-web 0.3.0 and Ops.app 0.3.0

- **Relocation Pipeline card:** plan hash, a 6-stage strip (Check target, Stop on source, Sync data, Start on target,
  Health check, Switch clients; steps 2 + 4 are shown as one Sync stage, step 8 as the frozen-source badge) with timings
  and status, the rollback trace, the red recovery card (`role="alert"`), the recent moves (`?move=<id>`) and a journal
  summary. Read-only: GET / HEAD only, every other verb 405, bound to 127.0.0.1:8090. HUDdy Soft Contrast and GitHub Dark.

## §13 item 5 tests (dry-run fake fleet)

| test | result |
|---|---|
| success path, steps 1–8, checksum match, source frozen | pass |
| injected failure at each of steps 1–7, rollback verified | 7/7 pass |
| step timeout → rollback (steps 2, 4, 7; deterministic since S13.1) and health-check readiness timeout | 4/4 pass |
| link drop mid-move (steps 2, 4, 5) → source protected, needs attention; link blip → clean rollback | 4/4 pass |
| approval expiry: source tree changed, plan changed, too old / phrase not exact | 3/3 pass |
| refusals: pinned role, observe-only target, real Macs (5), real names / non-loopback addresses in the fleet, Work SSD and outside-HOME paths, concurrent move (lock), non-dry-run driver | 11/11 pass |
| secret-pattern exclusion, no value in target / journal / results / UI; leaked file in staging refused | 2/2 pass (+ web 1/1) |
| source never deleted + Move back; Finalise keeps the source | 2/2 pass |
| batch merge: failed role rolled back, the rest paused | 1/1 pass |
| CLI flow (plan, refusals exit 3, typed approval, rolled-back run, move) | 1/1 pass |

Plus 30 ops-core unit tests (patterns, selection, host rules, approval, journal, lock) and 9 ops-web card tests.

## Verification

| round | ruff | mypy --strict | pytest |
|---|---|---|---|
| attempt 1 (dev venv) | 11 errors | 1 error | 484 passed, 4 failed, 6 errors |
| fix round 1 | 2 errors | 0 (65 files) | 494 passed, 0 failed |
| fix round 2 | 0 | 0 (65 files) | 494 passed, 0 failed |
| **final suite, fresh wheel venv (Python 3.13)** | **0** | **0 (65 files)** | **494 passed, 0 failed** |

Final suite per package: huddy-theme 59, ops-core 203, ops-agent 98, ops-collector 20, ops-tui 29, ops-web 85
(16 TUI snapshots). Evidence (kept in the repo, not in the zip): six 1440×900 card screenshots (success, rolled back,
needs attention × both themes) and an Ops.app screenshot, each with 0 `#ffffff` pixels; `/partial` 21.9–22.6 KB;
Ops.app first contentful paint 63 ms, RSS 100 MB (196 MB with WebKit helpers); `codesign --verify --deep --strict` ok.
The paste blocks are tested against the final zip with `paste-blocks/test-blocks.zsh` (result in the progress log).

## Deviations and limits

- The Work SSD rule is generic: data on the host's configured Work SSD mount is refused unless the role's app declares
  `uses_work_ssd: true`; no path literal or app id is in the code.
- The card shows six stages plus the frozen badge, mapped from the eight engine steps.
- All five real host ids are refused, BotMachine included: S13 moves only between fake hosts.
- Secret patterns such as `*token*` and `*secret*` may also skip ordinary files with those words in the name.
- Dry-run only: nothing was moved on a real Mac; real-fleet moves are a later stage.

## S13.1 (test-only fix)

- `test_step_timeout_is_a_failure_and_rolls_back` no longer races real `rsync` against a 0.25 s wall-clock limit
  (it sometimes timed out at step 2 or 4 before the injected step). It now uses a generous 60 s step limit and an
  instant one-hour advance of the engine's monotonic clock at the end of the target step only, and also checks that
  every earlier step finished `ok`. Engine, packages and dists are unchanged (all 12 dist files byte-identical).
- Verified on BotMachine in a fresh wheel venv: 5 isolated reruns of the test, 15/15 pass; ruff 0, mypy --strict 0
  (65 files), pytest 494 passed, 0 failed; paste blocks re-run against the re-emitted zip.

GO
