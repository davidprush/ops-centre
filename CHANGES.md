# Ops Centre S16.1 0.7.0: Real-Mac Install. CHANGES

- **Brief:** Ops Centre S16.1 Real-Mac Install, sha256 `f1e3376f…402a` (verified at Phase A start, 5:00 PM ET Nov 28).
- **Base:** S16 `v0.6.0` (`d80fe86`), copied read-only to `s16.1-real-mac-0.7.0/` (base commit `62df04f`; git history
  carried over, S16 evidence removed). SSHush base: 1.1.2 (zip, tag `v1.1.2` `b1cb2d8b` and wheel verified).
- **Go:** preflight STOP at 1:41 PM ET (SSHush 1.1.1 wrote a bare-name forced command); GO at 4:56 PM ET on SSHush 1.1.2,
  same single attempt. The run was interrupted once (5:46 PM ET) and resumed from saved state; the interruption was not a
  fix round.
- **Progress log:** `work/ops-s16.1-real-mac/PROGRESS.md`. Everything ran on BotMachine only: stub SSHush, real SSHush 1.1.2
  in a scratch HOME, a real-names loopback fixture (scratch sshd on 127.0.0.1 only) and throwaway HOMEs for the paste
  blocks. No other Mac was contacted, no LaunchAgent was loaded on BotMachine's real HOME (scratch labels only) and no
  real-Mac key or relocation operation was executed. The paste blocks are for David to run on AirHub, AlphaPro and
  AirClient.
- **Untouched:** huddy-theme 0.1.0 (wheel and sdist byte-identical to S8), the 22 earlier trees (S16 0.6.0 tree checked
  file by file against its sha256 list), the SSHush trees, the 32 earlier release files and the GrokProjects archive.

| package | version | change |
|---|---|---|
| huddy-theme | 0.1.0 | unchanged, byte-identical to S8 |
| ops-core | 0.7.0 | `ops_core.actgate`: the `ops-act` contract (only argv `ops-agent act --plan <sha256> --step <n>`; `ops-act-envelope/1` with the approved plan, its typed approval record and the operations; plan hash recomputed, phrase and approval age checked on the receiving Mac's clock; `move` and `move-back` plan kinds); the relocation engine binds an act-gated driver to the approved plan so every remote session carries the plan, its typed approval and the step; real-fleet plans refuse BotMachine as source or target; `move_back_plan` gives a real-fleet move-back its own body and phrase (`APPROVE MOVE BACK <role> <to> <sha8>`); keys: SSHush 1.1.2 `retire` and `copy-public` handoffs (phrases `APPROVE RETIRE <fp>`, `APPROVE COPY PUBLIC <fp>` taken from SSHush's own preview) |
| ops-agent | 0.7.0 | `ops-agent act` (the `ops-act` forced command `<HOME>/.local/bin/ops-agent act`: role files in `~/.config/ops-centre/roles/`, argv-only service verbs, paths confined to role data and `~/.ops-relocate`, tar stream inside the envelope, secret-pattern names refused on both ends, 0600 act journal); `ActSshDriver` (every remote change is one `ops-agent act` session, no shell script, no rsync); `relocate real-fleet-init` and `relocate move-back` with its own typed phrase; `opsact-check --mac` (reads `sshush mesh ops-act --json`: exit 0 ok / no-op, 10 needs approval, 4 no agent on that Mac, 3 refused); `launchd {write,load,unload,kill,uninstall,status} --which {agent,collector,both}` (only `net.secondbrain.ops-agent` / `net.secondbrain.ops-collector` are ever touched; `kill` boots out and disables them, the S16.1 form of `ops-agent disable`); `local-view --html [--last-seen] [--theme huddy|github-dark]` (the offline page Ops.app falls back to); ops-collector role file shipped |
| ops-collector | 0.7.0 | `run --real-fleet` / `plist --real-fleet`: the explicit opt-in for David's Macs; without it every endpoint must be loopback whatever the config says; Thunderbolt first, then Wi-Fi |
| ops-tui | 0.1.6 | dependency range only (`<0.8`); snapshots changed for the version text only |
| ops-web | 0.7.0 | Keys card: **Retire** and **Copy public key** enabled through SSHush 1.1.2's own preview and typed phrase (Copy public key puts one public line on the clipboard via SSHush; key text never shown); Relocation card reads the act fixture / real-fleet `relocation.json` ("live · ssh", backup, freeze, move history, anchor `#reloc`); markup trimmed to keep `/partial` under budget (role `data-class` dropped, input autofill/spellcheck set by the page script, duplicate input labels removed) |
| Ops.app | 0.7.0 | offline fallback: when ops-web does not answer, shows `ops-agent local-view --html` (OFFLINE banner, last seen in ET, nothing actionable) in the window's theme (`?theme=github-dark` passes `--theme github-dark`) |

## Paste blocks (`paste-blocks/`, 22 blocks + `PASTE-BLOCKS.md`, `CHECKLIST.md`, `test-blocks.zsh`)

Per Mac (AirHub, AlphaPro, AirClient): install, launchd, hostmap, opsact, smoke, kill, uninstall; plus `block-fleet-drill.zsh`
on AirHub. Each block is one `( set -e -o pipefail … )` subshell with the same pre-check (Thunderbolt Bridge, Ollama, swap
warn 512 MB / stop 1024 MB, right-Mac check), stages in a temp folder removed at exit and changes nothing when it stops.
The install checks the zip sha256, MANIFEST, Python 3.11-3.13, the Ops.app signature and any existing agent.toml, keeps
the previous `ops-agent` link for rollback and proves the forced-command path in a clean `zsh -f`. launchd is a dry run
unless `OPS_LOAD=1`. Host maps are written as 0600 templates and validated after David fills them (addresses never
printed). Kill and uninstall touch only the Ops Centre labels. The S16 blocks stay in `ops-centre-s16-0.6.0.zip`.

## Deviations

- **Live LaunchAgent proof is on scratch labels:** bootstrap / bootout / disable of a real LaunchAgent is proven by the
  ops-agent suite with a scratch label (`.s161test-…`) and a scratch plist folder; the blocks are harness-tested in dry run,
  and kill / uninstall run live on scratch labels. Nothing was loaded on BotMachine's real HOME (hard rule).
- **No ops-web LaunchAgent:** the brief's two labels are the agent (every Mac) and the collector (AirHub). The AirHub smoke
  block prints the exact ops-web start line on the collector cache (`ops-web serve --state-dir "$HOME/Library/Application
  Support/ops-centre/collector"`).
- **"Live-fleet plan card":** ops-web GUI actions stay fake-fleet only (S15 lock). The live-fleet card is evidenced by the
  `relocation.json` exported from the real-names act fixture plus a pending typed-approval card
  (`ops-web-live-fleet-relocation-plan-*.png`); the card reads "live · ssh".
- **S16 blocks removed from the 0.7.0 zip** (they remain in the S16 zip).
- **pip from PyPI:** the install block resolves third-party dependencies from PyPI (no `--no-index`); the Ops wheels come
  from the verified zip.

## Verification

- **Rounds:** one attempt (checks 1: 746 passed / 4 failed), fix round 1 (750 / 0), fix round 2 for two Phase C evidence
  findings (offline page background not the exact HUDdy token; `/partial` headroom 1,366 B with the Retire plan and the
  relocation view open): 751 / 0. Both fix rounds are used.
- **Final suite** (fresh Python 3.13 venv from the `dist/` wheels with their `[test]` extra): ruff 0, mypy --strict 0
  (81 files), 16 TUI snapshots, **pytest 751 passed / 0 failed** (huddy-theme 59, ops-agent 201, ops-collector 23,
  ops-core 290, ops-tui 29, ops-web 149). Wheels: ops-core `e3cf7510…`, ops-agent `e7b6492e…`, ops-collector
  `798055df…`, ops-web `074b1922…`, ops-tui `6872b7b6…`, huddy-theme `ce859a8d…` (S8).
- **Paste blocks:** 22 blocks, `zsh -n` clean; `test-blocks.zsh` against the candidate zip 371 passed / 0 failed (static
  checks, live installs in throwaway HOMEs, forced-command path in a clean `zsh -f`, fake-sshush ops-act exits 4 / 3 / 0,
  fixture fleet drill, kill / uninstall on scratch labels with only those labels changed).
- **ops-act gate** (pytest + fixture): only the exact argv is accepted; wrong phrase, stale approval, altered plan and
  steps outside the plan are refused; `opsact-check` exits 0 / 10 / 4 / 3 as documented.
- **launchd** (pytest, scratch label and plist folder): plist lint, dry-run launchctl words, bootstrap, bootout
  and kill (disabled across logins) with a sibling scratch job left loaded; uninstall runs live in the blocks harness on
  scratch labels. Labels outside `net.secondbrain.ops-(agent|collector)` are refused.
- **`--real-fleet` drill** (`evidence/real-fleet-drill.json`, real-names loopback fixture, scratch sshd on 127.0.0.1):
  plan ok; wrong phrase rc 3; Thunderbolt move `moved`, downtime 3.138 s, backup matches plan (13 files); move-back
  without its phrase rc 3; move-back `moved-back`, downtime 1.465 s; Wi-Fi fallback after the Thunderbolt sshd stopped
  `moved`, downtime 3.471 s (23 Wi-Fi sessions); finalise wrong phrase rc 3; journal 0600, 48 events; act journal on
  alphapro 51 lines, 0600; planted secrets 0; private addresses 0; scratch sshd left 0.
- **ops-web guards:** bind 0.0.0.0 refused (rc 2); bind 127.0.0.1; PUT / DELETE / PATCH 405; CSRF / cookie / Origin /
  Host guards 403 (pytest); `#ffffff` 0; key text 0; private addresses / `.local` names 0; fingerprints shown 7.
- **Payload:** `/` 28,310 B; `/partial` 27,301 B; `/partial` with the Retire plan and the relocation view open 28,479 B
  (limit 30,720 B, headroom 2,241 B).
- **Keys:** stub SSHush 1.1.2 handoffs incl. Retire and Copy public key; real SSHush 1.1.2 (scratch HOME): Create Ops,
  Create mesh, Rekey, Undo rekey, Copy public key (clipboard stand-in: 1 public line, no private material) and Retire
  (undo shown `sshush undo apply chg_…`) all `done` with SSHush's own phrases; wrong phrase refused each time; key text 0;
  SSHush modularity 3 passed with Ops absent and 3 passed after Ops was removed.
- **Ops.app 0.7.0:** codesign valid (ad-hoc, arm64); FCP 73 ms; main RSS 100,960 KB (HUDdy) / 102,464 KB (GitHub Dark),
  under 150 MB; offline local view 1,335 B, OFFLINE banner, no forms / buttons / scripts / links.
- **Screenshots** (`evidence/`, 1440x900, both themes, all pixel checks pass, 0 `#ffffff` pixels): scratch fleet, Keys
  selected row with Retire plan, live-fleet relocation plan, retired row, Copy public key done, Ops.app scratch fleet,
  Ops.app offline fallback.
- **Integrity:** 22 earlier trees match, 32 earlier release files OK, 278 S16 base files OK, huddy-theme wheel and sdist
  OK. Swap 0.00M at every reading.

GO
