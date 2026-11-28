# Ops Centre S16 0.6.0: SSHush Keys card

Stage S16 of the Ops Centre: `ops-web` 0.6.0 adds the **SSHush Keys card** after the tiles band. It shows one row per
key SSHush 1.1.0 reports (`sshush keys --json`, schema `sshush-keys/1`): purpose, type, SHA-256 fingerprint, comment,
created time (ET), passphrase yes/no, retired yes/no, installed-on member names, age and pending-rekey state.
**Never key text**: no public or private key, no `private_path` / `public_text`. Retired rows are muted and pending-rekey
rows warn. `ops-core` 0.6.0 validates and scrubs the document (anything failing either becomes `invalid-keys`, never raw
text); `ops-agent` 0.6.0 collects it read-only (`ops-agent keys`); `Ops.app` 0.6.0.
Built and verified on BotMachine only, against a stub / scratch SSHush state and the S15 fake fleet; no other Mac was
contacted.

| folder | what |
|---|---|
| `dist/` | wheels and sdists: ops-core 0.6.0, ops-agent 0.6.0, ops-web 0.6.0, ops-collector 0.1.5, ops-tui 0.1.5, plus huddy-theme 0.1.0 byte-identical to S8; each with a `.sha256` |
| `app/Ops.app` | ad-hoc signed macOS app 0.6.0 (arm64, macOS 14+) |
| `paste-blocks/` | `PASTE-BLOCKS.md`, `block-botmachine.zsh`, `block-airhub.zsh`, the three drill blocks, `block-disable.zsh`, the four S15 admin blocks (`block-action-rename.zsh`, `block-action-tb-ip.zsh`, `block-action-add-computer.zsh`, `block-action-remove-authkeys.zsh`), `test-blocks.zsh` |
| `docs/` | package READMEs (0.1.x text; S12-S16 additions are in `CHANGES.md`) |
| `source/` | sources (tests excluded from the release zip); `source/tools/stubsshush.py` is the test stub of the SSHush CLI |

Keys card actions (0.6.0):

- **Create** (mesh keys or Ops keys), **Rekey**, **Undo rekey**, **Install on host** and **Remove from host** each open
  **SSHush's own preview and typed approval** (`APPROVE NEW KEYS ...`, `APPROVE REKEY ...`, `APPROVE UNDO REKEY ...`,
  `APPROVE KEYS <host> <sha>`): ops-web runs the SSHush verb once without `--confirm` (SSHush prints its preview and
  the phrase, then stops), the typed phrase must match exactly, and only then the same verb runs with `--confirm`.
  Ops Centre never generates, installs or rewrites keys itself. Each handoff is journalled (mode 0600, scrubbed,
  fingerprints and the plan sha256 only) in `keys-handoff.jsonl`.
- **Install / Remove act on this Mac's whole mesh key block on the target host**, not on one key chosen by fingerprint
  (that is how `sshush mesh authkeys install|remove` works).
- **Copy public key** and **Retire** are shown disabled, labelled `coming with SSHush 1.1.1`: SSHush 1.1.0 has no CLI
  verb for either, so there is no handler, no phrase and no endpoint, and no Ops-local clipboard helper.
- Key actions are off unless ops-web is started with `--keys-sshush <sshush> --keys-state <scratch state>`; a state
  folder inside the real HOME (David's keys) is refused, and this stage never sets the opt-in.

Safety locks carried from 0.5.0: loopback-only bind; pages GET / HEAD; the six `POST /api/actions/*` endpoints need the
page's session cookie + `X-Ops-CSRF` token, a loopback `Host` / `Origin` and JSON (keys handoffs use the same endpoints:
`plan` with a `keys-*` kind, `approve` / `execute` / `cancel` with a `gk-` id); GUI machine actions only on the fake fleet
(`--actions-fleet`), real fleet ids refused; `nuzehub-server` live moves locked until S23; collector writes (now including
`keys.json`) never expire a pending approval.

Collect the keys record and start the page against a scratch SSHush state:

```
ops-agent keys --sshush "$SCRATCH/venv/bin/sshush" --sshush-state "$SCRATCH/state" --out "$OPS_STATE_DIR/keys.json"
ops-web serve --keys-sshush "$SCRATCH/venv/bin/sshush" --keys-state "$SCRATCH/state"      # http://127.0.0.1:8090/
```

See `CHANGES.md` for the S16 changes, deviations and verification, and `paste-blocks/PASTE-BLOCKS.md` for the blocks.
