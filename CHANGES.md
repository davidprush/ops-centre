# Ops Centre S15 0.5.0: GUI actions. CHANGES

- **Brief:** `Ops-Brief-S15-GUI-Actions.md`, sha256 `d86fa1a88bfbdfb90cb6a40cbd9b01c3f00bc933cad2b1d9479a8cfc12118c88` (verified).
- **Base:** `s14-relocate-live-0.4.0/`, copied read-only to `s15-gui-actions-0.5.0/` (git history carried over, S14 evidence removed).
  `s14-relocate-live-0.4.0/`, the earlier work trees and every existing release file were not modified (checked against sha256
  lists taken before the work).
- **Progress log:** `work/ops-s15-gui-actions/PROGRESS.md`. Everything ran on BotMachine only, against the fake fleet and scratch
  `sshd` instances on 127.0.0.1 with isolated fake HOMEs; no other Mac was contacted.

| package | version | change |
|---|---|---|
| huddy-theme | 0.1.0 | unchanged, wheel and sdist byte-identical to S8 (`ce859a8d…`, `b6ea4062…`) |
| ops-core | 0.5.0 | `ops_core.actions` (machine-action plans `ops-action-plan/1`, typed approvals `APPROVE <VERB> <machine> <sha8>` bound to the plan hash + fleet-slice hash, 15-minute TTL, real fleet ids refused without the opt-in); approval-expiry fix in `ops_core.relocate`; journal kind `action`, outcome `done` |
| ops-agent | 0.5.0 | `ops_agent.machineact` (rename, change IP, merge, remove, add; every action plan -> approve -> execute through the 0600 scrubbed relocation journal; admin steps as paste blocks; new machines observe-only until the first good sample) |
| ops-collector | 0.1.4 | dependency range only (`ops-core<0.6`) |
| ops-tui | 0.1.4 | dependency range only (`<0.6`); snapshots changed for the version text only |
| ops-web | 0.5.0 | drag-and-drop (mouse, touch, keyboard `m`) and an actions toolbar that open plans, approval card with the typed phrase, six CSRF-protected loopback-only `POST /api/actions/*` endpoints, `--actions-fleet`; pages stay GET / HEAD |
| Ops.app | 0.5.0 | version only (same window, same signing) |

## Fixes

- **Approval expiry (S14 carry-over):** a collector-app move approval now binds to an unhashed plan `binding` (the plan body
  without volatile fields + the source tree minus routine collector writes). A live collector cycle between approval and run no
  longer expires the approval; the frozen record keeps the stable tree, so move back checks it too. Every other role keeps the
  exact S14 binding. Regression test: real ssh + rsync, collector cycle between approve and execute -> `moved`, then `moved-back`.
- **Bind refusal text:** `ops-web: refusing to bind 0.0.0.0: ops-web 0.5.0 binds to loopback only (127.0.0.1 or ::1)` (the
  version now comes from `__version__`).

## Machine actions (fake fleet, evidence `evidence/machine-actions.txt`)

rename `done` (old name an alias for 7 days) · change IP `done` (new address tested by ping + ssh before the switch, old address
a fallback for 24 h) · remove `done` (polling stopped, history kept, SSHush authkeys paste block) · add `done` (observe-only, then
`active` after its first good sample) · merge `done` (3 roles -> fake-alphapro) · journal mode 0600, 79 events. GUI move
(drag): planned -> approved -> moved.

## ops-web guards (evidence `evidence/actions-api.json`)

No CSRF token / wrong token / no session cookie / foreign `Origin` / foreign `Host` -> 403; `text/plain` -> 415; GET, PUT,
DELETE, PATCH, OPTIONS on `/api/actions/plan` -> 405 (`Allow: POST`); POST on `/`, `/partial`, `/api/state` -> 405 read-only;
execute before approval -> 409; wrong phrase -> 409. Session cookie `HttpOnly; SameSite=Strict`, token 40 hex.

## Verification

| check | result |
|---|---|
| round 1 (dev venv) | ruff 1 error (F401), mypy --strict 0 (71 files), pytest 582 passed / 7 failed |
| round 2 (fix round 1) | ruff 0, mypy --strict 0 (71 files), pytest 589 passed / 0 failed |
| fix round 2 | GET / HEAD on `/api/actions/*` answer 405 (was 404); ops-web 125 passed |
| final suite (fresh Python 3.13 wheel venv) | ruff 0, mypy --strict 0 (71 files), pytest 589 passed / 0 failed (huddy-theme 59, ops-agent 134, ops-collector 20, ops-core 222, ops-tui 29, ops-web 125), 16 snapshots |
| fix round 3 (David approved, 00:30 ET) | only `block-action-rename.zsh`: HostName is `"$LOCAL".local` and the dry-run print concatenates `.local` outside the quoted string, so the block text no longer contains the forbidden `.local"`; no package code changed |
| paste blocks (final zip) | 163 passed / 0 failed (`work/ops-s15-gui-actions/test-blocks-final.log`) |
| ops-web | GET / 25840 B, /partial 25332 B (< 30 KB; 27143 B with a drag plan open), FCP 66 ms (Ops.app), 304 on If-None-Match, page routes PUT/DELETE/PATCH/OPTIONS/POST 405, bound 127.0.0.1:8090 only, `0.0.0.0` refused, #ffffff 0, planted secrets 0 |
| screenshots | 6 ops-web 1440x900 (drag plan, approval card, completed move; HUDdy Soft Contrast + GitHub Dark) + Ops.app drag plan, all pixel checks PASS, #ffffff 0 px; dark text on accent (`--on-accent` #080e19 / #0d1117) |
| Ops.app | 0.5.0, ad-hoc signature valid, main RSS 100656 KB (all processes 199568 KB) |

## Notes

- GUI actions run only against a fake / scratch fleet (`ops-web serve --actions-fleet <dir>`); real fleet ids are refused. The
  real-Mac admin steps are the four tested `block-action-*.zsh` paste blocks; LAN DHCP stays a router step.
- `nuzehub-server` live moves stay locked until S23; MediaServer stays observe-only.

GO
