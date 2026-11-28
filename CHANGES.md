# Ops Centre S16 0.6.0: SSHush Keys card. CHANGES

- **Brief:** `Ops-Brief-S16-SSHush-Keys-Card.md`, sha256 `8b42746f4d4d062303d37e7db522967a7b827fe536ab1853f46bc68cea6a7abd` (verified).
- **Base:** S15 `v0.5.0` (`5195de8`), copied read-only to `s16-sshush-keys-0.6.0/` (git history carried over, S15 evidence
  removed). `s15-gui-actions-0.5.0/`, `s4-sshush-1.1.0/`, the earlier work trees and the 26 existing release files were not
  modified (checked against sha256 lists taken before the work).
- **Decisions (David, option A, 10:23 ET):** Retire ships disabled; `n_keys` optional; Install / Remove state their whole-block
  scope. Copy public key stays disabled; no Ops-local clipboard helper; key text is never displayed.
- **Progress log:** `work/ops-s16-sshush-keys/PROGRESS.md`. Everything ran on BotMachine only (stub SSHush, real SSHush 1.1.0 in
  a scratch HOME, fake fleet); no other Mac was contacted and no real-Mac key operation was executed.

| package | version | change |
|---|---|---|
| huddy-theme | 0.1.0 | unchanged, wheel and sdist byte-identical to S8 (`ce859a8d…`, `b6ea4062…`) |
| ops-core | 0.6.0 | `ops_core.keys`: `sshush-keys/1` validation (key text refused before anything else, scrubber, schema, field allowlist, addresses refused in `installed_on`), `ops-keys/1` cache, SSHush handoff plans (`gk-…`, sha256-bound, typed phrase taken from SSHush's own preview, preview lines with key text withheld), 0600 scrubbed `keys-handoff.jsonl` journal (fingerprints only), real-state refusal; `keys.json` is a routine collector write (never expires a pending approval) |
| ops-agent | 0.6.0 | `ops-agent keys --sshush --sshush-state [--sshush-home] [--out]`: read-only collection of `sshush keys --json` into `keys.json` (atomic, 0600); David's real SSHush state / HOME refused (no opt-in flag set in this stage) |
| ops-collector | 0.1.5 | dependency range only (`ops-core<0.7`) |
| ops-tui | 0.1.5 | dependency range only (`<0.7`); snapshots changed for the version text only |
| ops-web | 0.6.0 | Keys card (purpose, type, fingerprint, created ET, age, passphrase, retired, rekey pending, installed on; retired rows muted, pending rows warn; keyboard row selection, `?krow=`); actions Create mesh / Create Ops, Rekey, Undo rekey, Install, Remove, each handed to SSHush through the S15 plan → typed approval → execute endpoints (CSRF, loopback); `--keys-sshush/--keys-state/--keys-home`; GET never runs SSHush |
| Ops.app | 0.6.0 | version only (same window, same signing) |

All five ops packages declare a `test` extra (`pytest>=8`, `pytest-asyncio>=0.23`, `pytest-textual-snapshot>=1.0`,
`types-jsonschema`, `ruff>=0.6`, `mypy>=1.10`); the final suite venv installs the wheels as `ops-x[test] @ file://…whl`.

## Deviations (SSHush 1.1.0 vs the brief)

- **Retire:** SSHush 1.1.0 has no retire verb (keys are only retired by `mesh rekey`). Retire ships **disabled** with the muted
  label `coming with SSHush 1.1.1`, like Copy public key: no handler, no command, no phrase. Tests prove it renders disabled
  with that exact label, `plan` for `keys-retire` answers 409, and there is no endpoint (`/api/actions/retire` 404,
  `/api/keys/retire` 405). Missing in SSHush: a `keys retire` verb with its own preview / phrase.
- **n_keys:** `sshush keys --json` (1.1.0) has no `n_keys`. It is optional in `ops_core.keys`; Ops counts `keys` itself and,
  when SSHush does send it, refuses a document whose `n_keys` disagrees.
- **Install / Remove scope:** SSHush `mesh authkeys install|remove --to H --via lan|tb` acts on this Mac's whole mesh key block
  on the target host, not on one key chosen by fingerprint. The card says so next to the actions and in every Install /
  Remove plan (`scope`). Missing in SSHush: per-key install / remove.
- **Undo rekey on the card:** SSHush reports a rekey id (`rekey_pending`) only while the new key is still missing on a host
  where the old key was installed, so Undo is offered on those rows only. Real SSHush evidence ran the undo with the id from
  SSHush's own rekey record.
- **Install / Remove evidence is stub-only:** real SSHush would SSH to the target host; the scratch fleet uses TEST-NET
  addresses and this stage contacts no other host. The real SSHush preview / phrase format they use (`APPROVE KEYS <host>
  <sha12>`) was confirmed from SSHush 1.1.0's source and the stub matches it.

## Keys card handoffs (evidence `evidence/keys-handoffs.json`, `evidence/keys-api.json`, `evidence/sshush-real.txt`)

Stub SSHush: Create Ops (`APPROVE NEW KEYS ops-read,ops-act,ops-models`), Rekey (`APPROVE REKEY mesh-tasks`), Undo rekey
(`APPROVE UNDO REKEY rk_0a1b2c3d4e5f`), Install (`APPROVE KEYS airclient <sha12>`), Remove (`APPROVE KEYS airhub <sha12>`): each
plan came from SSHush's own preview (no `--confirm` before approval), wrong phrase 409 (nothing changed), execute before
approval 409, approve 200, execute `done`. Journal 0600 in a 0700 folder, 23 events, fingerprints only, key text 0.

Real SSHush 1.1.0 (scratch 0700 HOME, seeded scratch mesh): Create Ops, Create mesh, Rekey mesh-sync and Undo rekey all `done`
through ops-web's KeysBackend with SSHush's own phrases; wrong phrase refused each time; card shows 7 validated rows; journal
0600, 16 events; key text in journal / plans / results / card 0; `ops-agent keys` collection ok (7 keys, 0600). SSHush's own
modularity tests: 3 passed with Ops absent and 3 passed again after the Ops venv, journal and cache were removed.

## ops-web guards

No CSRF token / wrong token / no session cookie / foreign `Origin` / foreign `Host` -> 403; GET on `/api/actions/plan` -> 405;
keys-retire / keys-copy-public plans -> 409 `coming with SSHush 1.1.1`; key text on `/`, `/partial`, `/api/state`, an open plan
and a selected row: 0; fingerprints shown: 7.

## Verification

| check | result |
|---|---|
| round 1 (attempt, dev venv) | ruff 1 (E501), mypy --strict 1 (union-attr), pytest 651 passed / 3 failed (docstring wording hit the ops-core source scan; the word for #ffffff in a CSS comment hit two zero-white tests) |
| round 2 (fix round 1) | ruff 0, mypy --strict 0 (74 files), pytest 654 passed / 0 failed, 16 snapshots |
| final suite (fresh Python 3.13 wheel venv, `[test]` extras) | ruff 0, mypy --strict 0 (74 files), pytest 654 passed / 0 failed (huddy-theme 59, ops-agent 143, ops-collector 20, ops-core 257, ops-tui 29, ops-web 146), 16 snapshots; pytest-asyncio 1.5.0, pytest-textual-snapshot 1.1.0, types-jsonschema installed through the extras |
| fix round 2 (doc only) | the first release zip failed one harness check (162 / 1) because this file quoted the forbidden Work-SSD path text in its own verification row; wording changed, no package code changed, dist sha256s identical |
| paste blocks (final zip) | 163 passed / 0 failed (harness and blocks taken from inside the final zip; `work/ops-s16-sshush-keys/test-blocks-final.log`); no Work-SSD or home-folder paths in any paste block |
| ops-web | GET / 30114 B, /partial 29416 B (< 30 KB; 30320 B with a keys plan open), FCP 72 ms (Ops.app), bound 127.0.0.1:8090 only, `0.0.0.0` refused (`ops-web 0.6.0 binds to loopback only`), #ffffff 0, planted secrets 0 |
| screenshots | 6 ops-web 1440x900 (rest, selected row + SSHush preview, retired / pending rows; HUDdy Soft Contrast + GitHub Dark) + Ops.app Keys card, all pixel checks PASS, #ffffff 0 px; selected row dark text on accent, 0 px lighter than the accent |
| Ops.app | 0.6.0, ad-hoc signature valid (arm64), main RSS 100624 KB (all processes 195776 KB) |

## Notes

- Keys actions run only against a stub or scratch SSHush state; David's real SSHush state and HOME are refused, and no flag to
  allow them exists in this stage. Copy public key and Retire wait for SSHush 1.1.1.
- SSHush stays 1.1.0 (untouched); ops-web talks to it only through its CLI.
- Ops leaves a bytecode cache folder under `~/Library/Caches/ops-centre` (existing ops-agent behaviour); SSHush's
  modularity tests pass with it present.

GO
