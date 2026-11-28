# Ops Centre S15 0.5.0: GUI actions

Stage S15 of the Ops Centre: `ops-web` 0.5.0 turns the fleet page into a **plan -> approve -> execute** surface.
Drag a role chip onto another machine card to plan a move, or use the actions toolbar to **Rename**, **Change IP**,
**Merge**, **Remove** or **Add** a computer. Every action goes through the relocation engine's mode-0600 scrubbed
journal (`ops-core` / `ops-agent` 0.5.0) after a typed approval bound to the plan hash; `Ops.app` 0.5.0.
Built and verified on BotMachine only, against the fake fleet and scratch `sshd` instances on 127.0.0.1 with isolated
fake HOMEs.

| folder | what |
|---|---|
| `dist/` | wheels and sdists: ops-core 0.5.0, ops-agent 0.5.0, ops-web 0.5.0, ops-collector 0.1.4, ops-tui 0.1.4, plus huddy-theme 0.1.0 byte-identical to S8; each with a `.sha256` |
| `app/Ops.app` | ad-hoc signed macOS app 0.5.0 (arm64, macOS 14+) |
| `paste-blocks/` | `PASTE-BLOCKS.md`, `block-botmachine.zsh`, `block-airhub.zsh`, the three drill blocks, `block-disable.zsh`, the four S15 admin blocks (`block-action-rename.zsh`, `block-action-tb-ip.zsh`, `block-action-add-computer.zsh`, `block-action-remove-authkeys.zsh`), `test-blocks.zsh` |
| `docs/` | package READMEs (0.1.x text; S12-S15 additions are in `CHANGES.md`) |
| `source/` | sources (tests excluded from the release zip) |

Safety locks in 0.5.0:

- ops-web binds to loopback only. Pages stay GET / HEAD; the six `POST /api/actions/{plan,approve,execute,cancel,
  move-back,finalise}` endpoints need the page's session cookie + `X-Ops-CSRF` token, a loopback `Host` and (when sent)
  a loopback `Origin`, and JSON; anything else is 403 / 405 / 415.
- GUI actions run against the fake fleet given with `ops-web --actions-fleet <dir>`; real fleet ids are refused.
  Typed approvals (`APPROVE MOVE|RENAME|CHANGE-IP|MERGE|REMOVE|ADD <machine> <sha8>`) bind to the plan hash and a
  fleet-slice hash and expire after 15 minutes. One action at a time fleet-wide.
- Admin steps that need a password or another Mac are paste blocks David runs when ready (rename `scutil`,
  Thunderbolt Bridge `networksetup`, add-computer `ops-agent` install, remove-computer SSHush `authkeys`); LAN DHCP stays
  a router step. Nothing stores or asks for an admin password.
- `nuzehub-server` live moves stay **locked until S23**; MediaServer stays observe-only; a new computer stays
  observe-only until its first good sample.
- Approval-expiry fix: a collector-app move approval binds to the plan body and the source tree minus routine collector
  writes, so a live collector writing its cache no longer expires an approval; every other role keeps the S14 binding.

Start the GUI against a fake fleet:

```
python -c 'import sys, pathlib; from ops_agent.relocfleet import make_fleet; make_fleet(pathlib.Path(sys.argv[1]))' "${TMPDIR:-/tmp}/ops-fleet"
ops-web serve --actions-fleet "${TMPDIR:-/tmp}/ops-fleet"      # http://127.0.0.1:8090/
```

See `CHANGES.md` for the S15 changes and verification, and `paste-blocks/PASTE-BLOCKS.md` for the blocks.
