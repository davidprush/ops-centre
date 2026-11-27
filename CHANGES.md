# Ops Centre S14 0.4.0: relocation live driver + collector & replica drills. CHANGES

- **Brief:** `Ops-Brief-S14-Relocation-Live-And-Drills.md`, sha256 `d5bbdd66569c9e9645800339df00a8186193d77be7a3246a33eb90c1029259ba` (verified).
- **Base:** `s13-relocate-0.3.0/`, copied read-only to `s14-relocate-live-0.4.0/` (caches left out, evidence emptied). `s13-relocate-0.3.0/`,
  the earlier work trees and every existing release zip were not modified (checked against sha256 lists taken before the work).
- **Progress log:** `work/ops-s14-relocate-live/PROGRESS.md`. Everything ran on BotMachine only. The live driver was exercised over real
  ssh + rsync against scratch `sshd` instances on 127.0.0.1 with isolated fake HOMEs; no other Mac was contacted.

| package | version | change |
|---|---|---|
| huddy-theme | 0.1.0 | unchanged, wheel and sdist byte-identical to S8 (`ce859a8d…`, `b6ea4062…`) |
| ops-core | 0.4.0 | live-driver hooks in `ops_core.relocate` (filesystem layer, pre-move backup + checksum, live role gate, `nuzehub-server` lock until S23, injectable step clock, `observed` plan field), `ops_core.replica`, `ops-replica-plan/1` schema |
| ops-agent | 0.4.0 | `ops_agent.relocssh.LiveSshDriver` (ssh BatchMode / IdentitiesOnly / ConnectTimeout 3, pinned known_hosts, `rsync -az --itemize-changes` with the secret `--exclude` list), `opsvc` host helper, `ops_agent.relocdrill`, `relocate drill-collector / drill-replica / drill-all / drill-rollback / replica-plan / replica-run`, `--real-fleet` opt-in |
| ops-collector | 0.1.3 | dependency range only (`ops-core<0.5`) |
| ops-tui | 0.1.3 | dependency range only (`<0.5`); snapshots changed for the version text only |
| ops-web | 0.4.0 | Relocation card: live / drill header, downtime in ms, backup badge, frozen 7-day window, move-back state, round trip; Library tile: replica added / removed |
| Ops.app | 0.4.0 | version only (same window, same signing) |

## Drills (real sshd + rsync on 127.0.0.1, evidence run 2026-11-27 ~18:03 ET)

- **Drill 1 (ops-collector fake-airhub -> fake-alphapro -> back):** forward `moved`, measured downtime 3337.5 ms, checksum match,
  pre-move backup 5 files matching the plan; move back `moved-back`, downtime 1831.1 ms; source ready + smoke ok after; journal mode
  0600, 23 events, all `ops-reloc-event/1`, 0 secret fragments; 4 secret files excluded, 0 on the target.
- **Drill 2 (wikipedia-replica on fake-alphapro):** `replica-added`, checksum match, 13 files, 4 secret files excluded, 0 on the
  replica; `replica-removed` (set aside, never deleted); primary fingerprint identical at all 4 checks; journal 0600, 0 fragments.
- **Kill-switch drill:** injected failure at step 5 -> `rolled-back` (source up, placed, target clean); real link drop (target sshd
  stopped) -> `needs-attention` with the source protected and a recovery card; sshd restarted and reachable again.
- **Refusals:** live `nuzehub-server` refused ("locked until S23"), live `wikipedia-replica` move refused (not a live role), real
  fleet ids refused without `--real-fleet`, fault injection / link drops refused on a real fleet.

## Verification

| check | result |
|---|---|
| round 1 (dev venv) | ruff 8 errors, mypy 5 errors, pytest 525 passed / 0 failed |
| round 2 (fix round 1) | ruff 0, mypy --strict 0 (68 files), pytest 525 passed / 0 failed |
| final suite (fresh Python 3.13 wheel venv) | ruff 0, mypy --strict 0, pytest 525 passed / 0 failed (huddy-theme 59, ops-agent 114, ops-collector 20, ops-core 211, ops-tui 29, ops-web 92), 16 snapshots |
| paste blocks (final zip) | run 1: 100 passed / 1 failed (harness wording: version line unlabeled); fix round 2 labels it; run 2 against this final zip is recorded in `work/ops-s14-relocate-live/PROGRESS.md` (`test-blocks-final.log`) |
| ops-web | GET / 22827 B, /partial 22202 B (< 30 KB), FCP 54 ms, 304 on If-None-Match, POST/PUT/DELETE/PATCH/OPTIONS 405, bound 127.0.0.1:8090 only, `0.0.0.0` refused, #ffffff 0, planted secrets 0 |
| screenshots | 6 ops-web 1440x900 (round trip, forward leg, replica status; HUDdy Soft Contrast + GitHub Dark) + Ops.app, all pixel checks PASS, #ffffff 0 px |
| Ops.app | `codesign --verify --deep --strict` ok, ad-hoc, arm64, 0.4.0; main RSS 100544 KB (< 150 MB) |
| swap | 0.00M at every reading |

## Known limits / deviations

- The drill paste blocks run the same loopback scratch-sshd drill on a real Mac; a true cross-Mac move needs the ops-act key's
  forced command widened (S3 keeps it refuse-only). `--real-fleet` is wired but only its refusal logic is tested.
- The `launchd` backend of `opsvc` is syntax-checked only; the drills use the `process` backend.
- The live driver refuses paths with spaces or quotes; a live approval binds to the source tree, so a collector write between
  plan and run expires it (plan again).
- Live plans keep measured disk / RAM figures in an unhashed `observed` field; the approval binds to each check's verdict.

GO
